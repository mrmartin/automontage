"""eHYD (Hydrographischer Dienst Österreich, https://ehyd.gv.at): station data in the region.

Usage:  python -m voda.download.ehyd [lists] [data] [parse]   (default: all)

Endpoints (found in the eHYD Angular app, main-*.js, base "services/"):
  station list (GeoJSON, EPSG:3857):  https://ehyd.gv.at/services/Messstellen/json?filter=<cat>
        cat = owf (surface water), nlv (precip/air temp/snow), gw (groundwater), qu (springs)
        each feature: properties.hzbnr01, minyear, maxyear, fjson = JSON list of files
        (file name, filenr, period, size)
  per-station file:   https://ehyd.gv.at/services/MessstellenExtraData/<cat>?id=<HZBNR>&file=<filenr>
        (the filenr differs between stations -> always taken from fjson)
  station info JSON:  https://ehyd.gv.at/services/Messstellen/info?hzbnr=<HZBNR>
  bulk zip per Land:  https://ehyd.gv.at/services/AreaSelection/download?cat=<cat>&reg=<0..9>
        (not used; per-station files carry the same content)
The legacy "https://ehyd.gv.at/eHYD/MessstellenExtraData/..." path now returns 404.

Selection: all stations whose point lies in the bbox lon 14.7-18.7, lat 48.2-50.4.
All files are downloaded except N-5Minutensummen (~200 MB, not needed for a daily model).
Raw files: data/raw/ehyd/<cat>/<HZBNR>/<file name>.
Parsed:    data/interim/foreign/ehyd_stations.parquet and ehyd_<variable>.parquet
CSV format: ISO-8859-1, ';' separated, decimal comma, header block ending in "Werte:",
then "dd.mm.yyyy HH:MM:SS ; value [; flag]"; "Lücke" = gap (value valid until next timestamp).
"""
from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

from ._http import fetch, fetch_many

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "ehyd"
OUT = ROOT / "data" / "interim" / "foreign"
BASE = "https://ehyd.gv.at/services"
CATS = ("owf", "nlv", "gw", "qu")
BBOX = (14.7, 48.2, 18.7, 50.4)
SKIP_FILES = ("N-5Minutensummen",)

# file-name prefix -> (variable, unit)
VARS = {
    "Q-Tagesmittel": ("q_daily", "m3/s"),
    "W-Tagesmittel": ("w_daily", "cm"),
    "N-Tagessummen": ("p_daily", "mm"),
    "NS-Tagessummen": ("snow_new_daily", "cm"),
    "SH-Tageswerte": ("snow_depth_daily", "cm"),
    "LT-Tageswerte": ("t_daily", "degC"),
    "Grundwasserstand-Monatsmittel": ("gw_level", "m a.s.l."),
    "Quellschüttung-Tagesmittel": ("spring_q_daily", "l/s"),
}


def _list_path(cat: str) -> Path:
    return RAW / f"messstellen_{cat}.geojson"


def lists(force: bool = False):
    for cat in CATS:
        p = _list_path(cat)
        if force and p.exists():
            p.unlink()
        print(cat, fetch(f"{BASE}/Messstellen/json?filter={cat}", p, min_bytes=1000))


def stations_in_bbox():
    """[(cat, hzbnr, lon, lat, minyear, maxyear, files)]"""
    from pyproj import Transformer
    tr = Transformer.from_crs(3857, 4326, always_xy=True)
    out = []
    for cat in CATS:
        d = json.loads(_list_path(cat).read_text(encoding="utf-8"))
        for f in d["features"]:
            x, y = f["geometry"]["coordinates"][:2]
            lon, lat = tr.transform(x, y)
            if not (BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]):
                continue
            p = f["properties"]
            files = json.loads(p.get("fjson") or "[]")
            out.append((cat, str(p["hzbnr01"]), lon, lat, p.get("minyear"), p.get("maxyear"), files))
    return out


def data():
    jobs = []
    for cat, hz, *_r, files in stations_in_bbox():
        for e in files:
            if not e.get("ffound", 1) or any(e["file"].startswith(s) for s in SKIP_FILES):
                continue
            url = f"{BASE}/MessstellenExtraData/{cat}?id={hz}&file={e['filenr']}"
            jobs.append((url, RAW / cat / hz / e["file"]))
    print(len(jobs), "files")
    fetch_many(jobs, workers=6, label="ehyd")


# ---------------------------------------------------------------- parsing
_ROW = re.compile(r"^\s*(\d{2})\.(\d{2})\.(\d{4})\s+(\d{2}):(\d{2}):(\d{2})\s*;\s*([^;]*)")


def read_series(path: Path):
    """Return DataFrame(date, value) from an eHYD time-series CSV (gaps dropped)."""
    import pandas as pd
    txt = path.read_bytes().decode("iso-8859-1")
    i = txt.find("\nWerte:")
    body = txt[i + 7:] if i >= 0 else txt
    dates, vals = [], []
    for line in body.splitlines():
        m = _ROW.match(line)
        if not m:
            continue
        v = m.group(7).strip()
        if not v or v.startswith("L"):  # "Lücke"
            continue
        try:
            val = float(v.replace(",", "."))
        except ValueError:
            continue
        dd, mm, yy, hh, mi = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
        if hh == "23" and mi == "59":  # end-of-series marker "31.12.yyyy 23:59:55"
            continue
        dates.append(f"{yy}-{mm}-{dd}")
        vals.append(val)
    df = pd.DataFrame({"date": pd.to_datetime(dates, format="%Y-%m-%d"), "value": pd.Series(vals, dtype="float32")})
    return df.drop_duplicates("date", keep="last")


def _header(path: Path) -> dict:
    txt = path.read_bytes().decode("iso-8859-1")
    h = {}
    for line in txt.splitlines()[:40]:
        if ":" in line and not line.startswith(" "):
            k, _, v = line.partition(":")
            h[k.strip()] = v.strip().lstrip(";").strip()
    return h


def _area(path: Path):
    for line in path.read_bytes().decode("iso-8859-1").splitlines()[:30]:
        if line.startswith("orogr.Einzugsgebiet"):
            v = line.split(";")[-1].strip().replace(".", "").replace(",", ".") if "," in line else line.split(";")[-1].strip()
            try:
                return float(v)
            except ValueError:
                return None
    return None


def parse():
    import pandas as pd
    OUT.mkdir(parents=True, exist_ok=True)
    rows, series = [], {v: [] for v, _ in VARS.values()}
    for cat, hz, lon, lat, *_r, files in stations_in_bbox():
        d = RAW / cat / hz
        stamm = next(iter(d.glob("Stammdaten*")), None) if d.exists() else None
        meta = _header(stamm) if stamm else {}
        area = _area(stamm) if (stamm and cat == "owf") else None
        for e in files:
            prefix = re.sub(r"-\d+\.(csv|txt)$", "", e["file"])
            if prefix not in VARS:
                continue
            f = d / e["file"]
            if not f.exists():
                continue
            var, _unit = VARS[prefix]
            s = read_series(f)
            if s.empty:
                continue
            sid = f"ehyd_{hz}"
            s.insert(0, "station_id", sid)
            series[var].append(s)
            rows.append(dict(id=sid, source="eHYD", name=meta.get("Messstelle"), river=meta.get("Gewässer"),
                             lon=lon, lat=lat, catchment_area_km2=area, variable=var,
                             start=s["date"].min(), end=s["date"].max(), category=cat))
    st = pd.DataFrame(rows)
    st["catchment_area_km2"] = st["catchment_area_km2"].astype("float32")
    st.to_parquet(OUT / "ehyd_stations.parquet", index=False)
    for var, parts in series.items():
        if parts:
            df = pd.concat(parts, ignore_index=True)
            df["station_id"] = df["station_id"].astype("string")
            df.to_parquet(OUT / f"ehyd_{var}.parquet", index=False)
            print(var, df.station_id.nunique(), "stations", len(df), "rows", df.date.min().date(), df.date.max().date())


def main(argv):
    steps = argv or ["lists", "data", "parse"]
    for s in steps:
        {"lists": lists, "data": data, "parse": parse}[s]()


if __name__ == "__main__":
    main(sys.argv[1:])
