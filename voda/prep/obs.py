"""Parse raw ČHMÚ downloads into tidy parquet tables under data/interim/obs/.

    python -m voda.prep.obs [q|qnat|gw|clim|meta|char ...]

Outputs
  stations_q.parquet      surface gauges (id, name, river, lon, lat, area_km2, chp)
  q_daily.parquet         wide: index date, columns station id, m3/s (float32)
  qnat_monthly.parquet    long: station, date, QNEX, QNEY (naturalised monthly flow)
  q_char.parquet          Qa, Pa and m-day flows 1991-2020 per station
  stations_gw.parquet     groundwater objects (id, name, type, lon, lat, alt)
  gw.parquet              long: obj, date, value, var (HT level m a.s.l. / Q spring yield l/s), step
  stations_clim.parquet   climate stations (WSI, name, lon, lat, elev, begin, end)
  clim_<EL>.parquet       wide: index date, columns WSI (float32); EL in SRA,T,TMA,TMI,SCE,SVH,SNO,H,F,SSV,E,P,VY,RGLB_D
"""
from __future__ import annotations

import csv
import io
import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "chmi"
OUT = ROOT / "data" / "interim" / "obs"
HYD = RAW / "hydrology"
CLIM = RAW / "meteorology" / "climate" / "historical_csv"


def _table(path: Path) -> pd.DataFrame:
    d = json.loads(path.read_text())["data"]["data"]
    return pd.DataFrame(d["values"], columns=d["header"].split(","))


def _series(path: Path) -> dict[str, list]:
    """{tsConID: [[date, val], ...]} for one station-year file."""
    try:
        j = json.loads(path.read_bytes())
    except Exception:  # noqa: BLE001
        return {}
    return {ts["tsConID"]: ts["tsData"]["data"]["values"] for ts in j.get("tsList", [])}


def meta():
    OUT.mkdir(parents=True, exist_ok=True)
    m = _table(HYD / "historical/metadata/meta1.json")
    m = m.rename(columns={"objID": "id", "STATION_NAME": "name", "STREAM_NAME": "river", "GEOGR1": "lat",
                          "GEOGR2": "lon", "PLO_STA": "area_km2", "HLGP4": "chp", "DRYQ": "q_dry_m3s"})
    m = m[m.chp.fillna("").str.startswith("4-")]
    keep = ["id", "DBC", "name", "river", "lon", "lat", "area_km2", "chp", "q_dry_m3s", "SPA1Q", "SPA2Q", "SPA3Q", "SPA4Q"]
    m[keep].to_parquet(OUT / "stations_q.parquet", index=False)
    g = _table(HYD / "groundwater/historical/metadata/meta1.json")
    g = g.rename(columns={"objID": "id", "OBJECT_NAME": "name", "OBJECT_TYPE": "type", "GEOGR1": "lat",
                          "GEOGR2": "lon", "ALTITUDE": "alt"})
    g.to_parquet(OUT / "stations_gw.parquet", index=False)
    c = pd.read_csv(CLIM / "metadata/meta1.csv", index_col=False)
    c = c.rename(columns={"GEOGR1": "lon", "GEOGR2": "lat", "ELEVATION": "elev", "FULL_NAME": "name"})
    c["BEGIN_DATE"] = pd.to_datetime(c.BEGIN_DATE.str[:10], errors="coerce")
    c["END_DATE"] = pd.to_datetime(c.END_DATE.str[:10].replace("3999-12-31", "2100-01-01"), errors="coerce")
    # a station can move: keep the last position, earliest begin
    c = c.sort_values(["WSI", "BEGIN_DATE"])
    agg = c.groupby("WSI").agg(name=("name", "last"), lon=("lon", "last"), lat=("lat", "last"), elev=("elev", "last"),
                               begin=("BEGIN_DATE", "min"), end=("END_DATE", "max"),
                               lon_sd=("lon", "std"), lat_sd=("lat", "std"), elev_min=("elev", "min"), elev_max=("elev", "max"))
    agg.reset_index().to_parquet(OUT / "stations_clim.parquet", index=False)
    print("meta:", len(m), "gauges,", len(g), "gw objects,", len(agg), "climate stations")


def _wide_from_year_files(folder: Path, con: str) -> pd.DataFrame:
    by_station = defaultdict(list)
    for p in sorted(folder.glob("H_*.json")):
        by_station[p.name.split("_")[1]].append(p)
    cols = {}
    for sid, files in by_station.items():
        d, v = [], []
        for p in files:
            for row in _series(p).get(con, []):
                d.append(row[0][:10])
                v.append(row[1])
        if d:
            s = pd.Series(v, index=pd.to_datetime(d), dtype="float32")
            cols[sid] = s[~s.index.duplicated()]
    return pd.DataFrame(cols).sort_index()


def q():
    df = _wide_from_year_files(HYD / "historical/data/daily", "QD")
    df.index.name = "date"
    df.to_parquet(OUT / "q_daily.parquet")
    print("q_daily", df.shape, df.index.min(), df.index.max(), "station-years:", int(df.notna().sum().sum() / 365.25))
    h = _wide_from_year_files(HYD / "historical/data/daily", "HD")
    h.index.name = "date"
    h.to_parquet(OUT / "h_daily.parquet")


def qnat():
    rows = []
    for p in sorted((HYD / "historical/data/natural").glob("H_*.json")):
        sid = p.name.split("_")[1]
        for con, vals in _series(p).items():
            rows += [(sid, r[0][:10], con, r[1]) for r in vals]
    df = pd.DataFrame(rows, columns=["station", "date", "var", "value"])
    df["date"] = pd.to_datetime(df.date)
    df = df.pivot_table(index=["station", "date"], columns="var", values="value").reset_index()
    df.to_parquet(OUT / "qnat_monthly.parquet", index=False)
    print("qnat", df.shape, df.station.nunique(), "stations")


def char():
    rows = []
    for p in sorted((HYD / "characteristic/data/hydrological_characteristic").glob("CHAR_*.json")):
        j = json.loads(p.read_bytes())
        for ch in j.get("charList", []):
            r = {"id": j["objID"], "type": ch.get("charType"), "period": ch.get("referencePeriod"),
                 "Pa_mm": ch.get("Pa"), "Qa": ch.get("Qa")}
            for m_, qv in ch["charData"]["data"]["values"]:
                r[f"Q{m_}d"] = qv
            rows.append(r)
    pd.DataFrame(rows).to_parquet(OUT / "q_char.parquet", index=False)
    rows = []
    for p in sorted((HYD / "characteristic/data/annual_peakflow").glob("APH_*.json")):
        j = json.loads(p.read_bytes())
        try:
            for ts in j.get("tsList", j.get("charList", [])):
                d = ts.get("tsData", ts.get("charData"))["data"]
                hdr = d["header"].split(",")
                rows += [dict(zip(hdr, v), id=j["objID"]) for v in d["values"]]
        except Exception as e:  # noqa: BLE001
            print("peakflow parse", p.name, e)
            break
    if rows:
        pd.DataFrame(rows).astype(str).to_parquet(OUT / "q_peaks.parquet", index=False)
    print("char done", len(rows))


def gw():
    rows = []
    for p in sorted((HYD / "groundwater/historical/data").glob("H_*.json")):
        parts = p.stem.split("_")
        sid, step = parts[1], parts[2]
        for con, vals in _series(p).items():
            rows += [(sid, r[0][:10], con, step, r[1]) for r in vals]
    df = pd.DataFrame(rows, columns=["obj", "date", "var", "step", "value"])
    df["date"] = pd.to_datetime(df.date)
    df["value"] = df.value.astype("float32")
    for c in ("obj", "var", "step"):
        df[c] = df[c].astype("category")
    df.to_parquet(OUT / "gw.parquet", index=False)
    print("gw", df.shape, df.obj.nunique(), "objects", df["var"].value_counts().to_dict())


def gw_monthly():
    """Monthly means per object: water level (m a.s.l.) for boreholes, yield (l/s) for springs.

    Writes gw_monthly.parquet (month x object) and gw_monthly_meta.parquet (object, variable, n months).
    """
    files = sorted((HYD / "groundwater/historical/data").glob("H_*.json"))
    by_obj: dict[str, list] = {}
    for p in files:
        by_obj.setdefault(p.stem.split("_")[1], []).append(p)
    cols, meta = {}, []
    for sid, ps in by_obj.items():
        acc: dict[str, list] = {}
        for p in ps:
            try:
                ser = _series(p)
            except Exception:  # noqa: BLE001
                continue
            for con, vals in ser.items():
                kind = "level" if con.startswith("H") else "yield" if con.startswith("Y") else None
                if kind is None or not vals:
                    continue
                x = pd.Series([v[1] for v in vals], index=pd.to_datetime([v[0][:10] for v in vals]), dtype="float64")
                acc.setdefault(kind, []).append(x.resample("MS").mean())
        for kind in ("level", "yield"):
            if kind in acc:
                x = pd.concat(acc[kind]).groupby(level=0).mean().dropna()
                if len(x) >= 24:
                    cols[sid] = x.astype("float32")
                    meta.append((sid, kind, len(x), x.index.min(), x.index.max()))
                break
    df = pd.DataFrame(cols).sort_index()
    df.to_parquet(OUT / "gw_monthly.parquet")
    pd.DataFrame(meta, columns=["id", "var", "months", "first", "last"]).to_parquet(OUT / "gw_monthly_meta.parquet", index=False)
    print("gw_monthly", df.shape, pd.DataFrame(meta)[1].value_counts().to_dict())


CLIM_ELEMENTS = {  # element -> (folder, preferred TIMEFUNC order)
    "SRA": "precipitation", "T": "temperature", "TMA": "temperature", "TMI": "temperature",
    "SCE": "snow", "SVH": "snow", "SNO": "snow", "H": "humidity", "E": "humidity", "F": "wind",
    "SSV": "sunshine", "RGLB_D": "radiation", "VY": "evaporation", "P": "air_pressure",
}


NEED_AVG = {"T", "H", "F", "E", "P"}   # for these a single-term reading is not a daily mean


def _read_clim(path: str):
    wsi = Path(path).name[len("dly-"):].rsplit("-", 1)[0]
    try:
        df = pd.read_csv(path, usecols=["TIMEFUNC", "DT", "VALUE", "QUALITY"], index_col=False,
                         dtype={"TIMEFUNC": str, "DT": str, "VALUE": "float32", "QUALITY": "float32"})
    except Exception as e:  # noqa: BLE001
        return wsi, None, str(e)
    if df.empty:
        return wsi, None, "empty"
    # prefer the daily mean / standard-term function when several exist
    tf = df.TIMEFUNC.value_counts()
    best = "AVG" if "AVG" in tf.index else tf.index[0]
    el = Path(path).stem.rsplit("-", 1)[1]
    if el in NEED_AVG and best != "AVG":
        return wsi, None, "no daily mean"
    df = df[(df.TIMEFUNC == best) & ~(df.QUALITY >= 2)]
    s = pd.Series(df.VALUE.values, index=pd.to_datetime(df.DT.str[:10]))
    s = s[~s.index.duplicated()]
    return wsi, s, best


def clim(elements=None):
    for el, folder in CLIM_ELEMENTS.items():
        if elements and el not in elements:
            continue
        files = sorted(str(p) for p in (CLIM / "data/daily" / folder).glob(f"dly-*-{el}.csv"))
        if not files:
            print("no files for", el)
            continue
        cols, tfs = {}, defaultdict(int)
        with ProcessPoolExecutor(3) as ex:
            for wsi, s, tf in ex.map(_read_clim, files, chunksize=8):
                if s is not None and len(s):
                    cols[wsi] = s
                    tfs[tf] += 1
        df = pd.DataFrame(cols).sort_index().astype("float32")
        df.index.name = "date"
        df.to_parquet(OUT / f"clim_{el}.parquet")
        print(el, df.shape, df.index.min().date(), df.index.max().date(), dict(tfs), flush=True)


GROUPS = dict(meta=meta, q=q, qnat=qnat, char=char, gw=gw, gw_monthly=gw_monthly, clim=clim)

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for g in (sys.argv[1:] or list(GROUPS)):
        GROUPS[g]()
