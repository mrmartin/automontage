"""Water quality of the Morava and Dyje basin: stations, state today, trends, C-Q, temperature, nutrient sources.

Steps, from the repository root (python -I voda/health/quality.py <step> ...), in this order:
    download     ČHMÚ open data (only objects inside the model units) and the Zenodo record of plant discharges
    parse        surface-water and groundwater samples -> data/raw/quality/parsed
    parse_temp   daily water temperature
    vhb          tables 21 and 22 of the Povodí Moravy balance reports held in data/raw/pm/vhb (state 2019-2025)
    stations stats cq today groundwater temperature sources key
Results: data/health/quality (see README.md there).
"""
from __future__ import annotations

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/quality"
OUT = ROOT / "data/health/quality"
BASE = "https://opendata.chmi.cz/hydrology"
UA = {"User-Agent": "voda-morava-research/0.1"}


# ---------------------------------------------------------------- download
def _meta(path: Path) -> pd.DataFrame:
    d = json.loads(path.read_text())["data"]["data"]
    return pd.DataFrame(d["values"], columns=d["header"].split(","))


def _inside(d: pd.DataFrame) -> pd.DataFrame:
    """Objects inside the model units, with uid."""
    import geopandas as gpd
    u = gpd.read_file(ROOT / "data/model/units.gpkg")[["uid", "geometry"]]
    g = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.GEOGR2.astype(float), d.GEOGR1.astype(float)), crs=4326)
    j = gpd.sjoin(g.to_crs(3035), u, predicate="within").drop(columns="index_right")
    return j


def _get(url: str, tries: int = 6) -> bytes:
    import requests
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=120)
            if r.status_code == 200:
                return r.content
            if r.status_code == 404:
                return b""
        except requests.RequestException:
            pass
        time.sleep(2 ** i)
    raise RuntimeError(url)


def _list(url: str) -> list[str]:
    return re.findall(r'href="([^"/]+\.json)"', _get(url).decode())


def _daily(raw: bytes) -> list[tuple]:
    """Sub-daily water temperature -> daily mean, maximum, number of values."""
    ts = json.loads(raw)["tsList"][0]["tsData"]["data"]["values"]
    if not ts:
        return []
    d = pd.DataFrame(ts, columns=["dt", "v"]).dropna()
    d = d[(d.v > -1) & (d.v < 40)]
    g = d.groupby(d.dt.str[:10]).v.agg(["mean", "max", "min", "count"])
    return [(i, round(r["mean"], 2), r["max"], r["min"], int(r["count"])) for i, r in g.iterrows()]


def download() -> None:
    for sub, src in [("sw_meta", "surface_water_quality/metadata/water"), ("gw_meta", "groundwater_quality/metadata"),
                     ("temp_meta", "historical/metadata")]:
        (RAW / sub).mkdir(parents=True, exist_ok=True)
        for m in ("meta1.json", "meta2.json"):
            if not (RAW / sub / m).exists():
                (RAW / sub / m).write_bytes(_get(f"{BASE}/{src}/{m}"))
    jobs = []
    sel = {k: set(_inside(_meta(RAW / k / "meta1.json")).DBC) for k in ("sw_meta", "gw_meta", "temp_meta")}
    for sub, src, key, pick in [
            ("sw_water", "surface_water_quality/data/water", "sw_meta", lambda f: f[8:-5]),
            ("gw_data", "groundwater_quality/data", "gw_meta", lambda f: f[8:-5]),
            ("temp_morning", "historical/data/morning_temperature", "temp_meta", lambda f: f.split("_")[1][8:]),
            ("temp_measured", "historical/data/measured_temperature", "temp_meta", lambda f: f.split("_")[1][8:])]:
        (RAW / sub).mkdir(parents=True, exist_ok=True)
        names = [f for f in _list(f"{BASE}/{src}/") if pick(f) in sel[key]]
        print(sub, len(names), "files", flush=True)
        jobs += [(sub, f, f"{BASE}/{src}/{f}") for f in names]

    z = RAW / "zenodo_4915815/GWF.csv"
    if not z.exists():
        z.parent.mkdir(parents=True, exist_ok=True)
        z.write_bytes(_get("https://zenodo.org/api/records/4915815/files/GWF_WWTPs_CR_2002-18_public.csv/content"))

    def one(job):
        sub, f, url = job
        dest = RAW / sub / f
        if dest.exists():
            return
        b = _get(url)
        if sub == "temp_measured":          # 10-minute data: only the daily summary is kept
            dest.write_text(json.dumps(_daily(b)))
        else:
            dest.write_bytes(b)
    with ThreadPoolExecutor(4) as ex:
        for n, _ in enumerate(ex.map(one, jobs), 1):
            if n % 500 == 0:
                print(n, "/", len(jobs), flush=True)
    print("done", len(jobs), flush=True)

# ---------------------------------------------------------------- parse
# determinand -> [(ČHMÚ code, factor to the unit used here)], first available wins
PAR = {
    "tp": [("CC0055", 1.0)], "po4p": [("CC0065", 1.0), ("CC0070", 0.3261)],
    "no3n": [("CC0030", 1.0), ("CC0045", 0.2259)], "nh4n": [("CC0020", 1.0), ("CC0035", 0.7765)],
    "no2n": [("CC0025", 1.0), ("CC0040", 0.3045)], "tn": [("CC0000", 1.0)], "bod5": [("CA0020", 1.0), ("CA0021", 1.0)],
    "o2": [("CA0000", 1.0)], "o2sat": [("CA0005", 1.0)], "chla": [("IC0000", 1.0), ("IC0001", 1.0), ("IC0005", 1.0)],
    "cond": [("BA0010", 1.0), ("BA0015", 1.0)], "ph": [("BA0000", 1.0), ("BA0005", 1.0)], "temp": [("BA0035", 1.0)],
    "tss": [("BA0055", 1.0)],
}
# plausible range; values outside are dropped as typing errors
RANGE = {"tp": (0, 50), "po4p": (0, 40), "no3n": (0, 300), "nh4n": (0, 300), "no2n": (0, 20), "tn": (0, 300), "bod5": (0, 2000),
         "o2": (0, 30), "o2sat": (0, 300), "chla": (0, 1000), "cond": (1, 3000), "ph": (2, 13), "temp": (-0.5, 38), "tss": (0, 50000)}


def _samples(folder: Path, codes: dict[str, str] | None) -> pd.DataFrame:
    rows = []
    for f in sorted(folder.glob("*.json")):
        d = json.loads(f.read_text())
        sid = f.stem[8:]
        for s in d.get("sampleList", []):
            if s.get("matrix", "Water") != "Water":
                continue
            for code, val, unit, asp in s["data"]["values"]:
                if val is None or (codes is not None and code not in codes):
                    continue
                rows.append((sid, s["dt"][:10], code, float(val), asp == "<", unit))
    return pd.DataFrame(rows, columns=["id", "date", "code", "val", "below", "unit"])


def _wide(long: pd.DataFrame) -> pd.DataFrame:
    """One row per object and day; below the limit of determination -> half of it (as in the official method)."""
    d = long[~long.val.isna()].copy()
    d.loc[d.below, "val"] /= 2
    w = d.pivot_table(index=["id", "date"], columns="code", values="val", aggfunc="mean")
    out = pd.DataFrame(index=w.index)
    for name, opts in PAR.items():
        s = pd.Series(np.nan, index=w.index)
        for code, fac in opts:
            if code in w:
                s = s.fillna(w[code] * fac)
        lo, hi = RANGE[name]
        out[name] = s.where((s >= lo) & (s <= hi))
    return out.reset_index()


def parse() -> None:
    P = RAW / "parsed"
    P.mkdir(exist_ok=True)
    codes = {c for v in PAR.values() for c, _ in v}
    for sub, name in (("sw_water", "sw"), ("gw_data", "gw")):
        w = _wide(_samples(RAW / sub, codes))
        w["date"] = pd.to_datetime(w.date)
        w.to_parquet(P / f"{name}_wide.parquet")
        print(name, w.shape, w.date.min(), w.date.max(), w.notna().sum().to_dict(), flush=True)
    # groundwater organics: every substance in ug/l or ng/l, kept long for the pesticide summary
    g = _samples(RAW / "gw_data", None)
    g = g[g.code.str[0].eq("F")]
    g["date"] = pd.to_datetime(g.date)
    g.to_parquet(P / "gw_organics.parquet")
    s = _samples(RAW / "sw_water", None)
    s = s[s.code.str[0].eq("F")]
    s["date"] = pd.to_datetime(s.date)
    s.to_parquet(P / "sw_organics.parquet")
    print("organics", len(g), len(s))


def parse_temp() -> None:
    """Daily water temperature: morning readings (OT7) and automatic gauges (OT, daily mean and maximum)."""
    rows = []
    for f in sorted((RAW / "temp_morning").glob("*.json")):
        try:
            ts = json.loads(f.read_text())["tsList"][0]["tsData"]["data"]["values"]
        except (KeyError, IndexError, ValueError):
            continue
        rows += [(f.name.split("_")[1], t[:10], v) for t, v in ts if v is not None]
    m = pd.DataFrame(rows, columns=["id", "date", "t"])
    m["date"] = pd.to_datetime(m.date)
    m = m[(m.t > -1) & (m.t < 35)]
    m.to_parquet(RAW / "parsed/temp_morning.parquet")
    rows = []
    for f in sorted((RAW / "temp_measured").glob("*.json")):
        rows += [(f.name.split("_")[1], *r) for r in json.loads(f.read_text())]
    a = pd.DataFrame(rows, columns=["id", "date", "mean", "max", "min", "n"])
    a["date"] = pd.to_datetime(a.date)
    a.to_parquet(RAW / "parsed/temp_auto.parquet")
    print("morning", m.shape, m.id.nunique(), m.date.min(), m.date.max(), "auto", a.shape, a.id.nunique())


# ---------------------------------------------------------------- Povodí Moravy balance reports (already held)
VHB = {2020: "vhb2020-povodi-moravy-vysledkova-cast-a-grafy", 2021: "vhb2021-povodi-moravy-vysledkova-cast-tabulky-a-grafy",
       2022: "vhb2022-tabulky", 2023: "vhb2023-tabulky", 2024: "vhb2024-tabulky", 2025: "HVB2025_tabulky"}
IND = ["bod5", "cod", "nh4n", "no3n", "tp", "cond", "ph", "temp"]   # order of the tables
# Limits of nařízení vlády 401/2015 Sb., annex 3, table 1a (annual mean; temperature: maximum). The text of the decree
# was not reachable; the values are confirmed by the pass/fail columns of the balance reports (vhb_limits_check.csv).
NV = {"bod5": 3.8, "cod": 26.0, "nh4n": 0.23, "no3n": 5.4, "tp": 0.15}


def vhb() -> None:
    """Tables 21 (every monitored stream, two-year mean) and 22 (closing profiles) of the balance reports."""
    import pymupdf
    num = re.compile(r"^<?[\d\s]+(,\d+)?$")
    rows, prof, log = [], [], []
    for year, name in VHB.items():
        doc = pymupdf.open(ROOT / f"data/raw/pm/vhb/{name}.pdf")
        part, k, last = None, -1, ""
        for page in doc:
            t = [x.strip() for x in page.get_text().split("\n") if x.strip()]
            head = " ".join(t[:14]) + " " + " ".join(t[-6:])
            m = re.search(r"(Morava|Dyje) - Tabulka (21|22)/(\d+)", " ".join(t))
            if not m:
                continue
            if m.group(2) == "21":
                if m.group(1) != part:
                    part, k, last = m.group(1), 0, ""
                i = 0
                while i < len(t):
                    mc = re.match(r"^(4-\d\d-\d\d-\d{4}[-\d]*|4-\d\d-\d\d-\d{2})(?!\d)", t[i])
                    if mc and i + 9 < len(t):
                        chp = mc.group(1)
                        rest = t[i][mc.end():].strip()
                        j = i + 1
                        nm = rest
                        while j < len(t) and not re.match(r"^<?\s*[\d*]", t[j]):
                            nm = (nm + " " + t[j]).strip()
                            j += 1
                        v = []
                        while j < len(t) and len(v) < 14 and re.match(r"^<?\s*[\d\s,*.]+$", t[j]) and not re.match(r"^4-\d\d-", t[j]):
                            v += t[j].split() if len(t[j].split()) > 1 and "<" not in t[j] else [t[j].replace(" ", "")]
                            j += 1
                        rows.append((year, part, k, chp, nm, *(v + [None] * 14)[:14]))
                        i = j
                        continue
                    if t[i].startswith("celkem"):
                        k += 1
                    i += 1
            else:
                prof.append((year, m.group(1), m.group(3), "|".join(t)))
        doc.close()
    d = pd.DataFrame(rows, columns=["year", "part", "k", "chp", "stream", "mean_max", "mean_min", "c90_min", "c90_max", "c90nv_min",
                                    "c90nv_max", "n", "ok", "fail", "c1", "c2", "c3", "c4", "c5"])
    val = lambda c: pd.to_numeric(c.astype(str).str.replace(" ", "").str.replace(",", ".").str.replace("<", ""), errors="coerce")
    for c in d.columns[5:]:
        d[c] = val(d[c])
    d["ind"] = d.k.map(dict(enumerate(IND)))
    d["stream"] = d.stream.str.replace(r"\s+", " ", regex=True).str.strip()
    full = d[d.chp.str.len() >= 16].groupby(["part", "stream"]).chp.agg(lambda x: x.mode()[0])    # 2024 prints cut codes
    d["chp"] = [c if len(c) >= 16 else full.get((p, s), c) for c, p, s in zip(d.chp, d.part, d.stream)]
    print(d.groupby(["year", "part", "ind"]).size().unstack())
    one = d[(d.n == 1) & d.ind.isin(list(NV))]
    chk = [{"indicator": i, "limit": NV[i], "highest_mean_passed": g[g.ok == 1].mean_max.max(), "lowest_mean_failed": g[g.ok == 0].mean_max.min(),
            "stream_years": len(g), "share_consistent": ((g.mean_max <= NV[i]) == (g.ok == 1)).mean().round(3)} for i, g in one.groupby("ind")]
    pd.DataFrame(chk).to_csv(OUT / "vhb_limits_check.csv", index=False)
    print(pd.DataFrame(chk))
    d.drop(columns="k").to_parquet(RAW / "parsed/vhb21.parquet")
    # table 22: indicator | unit | chp | stream | closing profile | values
    out = []
    for year, part, _, text in prof:
        t = text.split("|")
        for i, x in enumerate(t):
            if re.match(r"^4-\d\d-\d\d-\d{4}", x) and i >= 1 and i + 4 < len(t):
                name = t[i - 1] if t[i - 1].startswith("pH") else t[i - 2]
                v = [float(y.replace(",", ".").replace("<", "").replace(" ", "")) if re.match(r"^<?\s*[\d., ]+$", y) else np.nan for y in t[i + 3:i + 9]]
                out.append((year, part, x, t[i + 1], t[i + 2], name, *v))
    q = pd.DataFrame(out, columns=["year", "part", "chp", "stream", "profile", "indicator", "mean_min", "mean_max", "c90_min", "c90_max", "c90nv_min", "c90nv_max"])
    q.to_parquet(RAW / "parsed/vhb22.parquet")
    print(q.groupby(["profile", "year"]).size().unstack())


# ---------------------------------------------------------------- stations
def _norm(x) -> str:
    import unicodedata
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"\(.*?\)|potok|reka|ricka\b|\bp\.", " ", x)
    return re.sub(r"[^a-z]", "", x)


def _snap(st: pd.DataFrame, name_col: str) -> pd.DataFrame:
    """Nearest reach of the same name within 1 km, else the largest reach within 200 m (upstream area at the station)."""
    import geopandas as gpd
    r = gpd.read_file(ROOT / "data/model/reaches.gpkg", columns=["rid", "uid", "name", "up_area_km2", "length_m"])[
        ["rid", "uid", "name", "up_area_km2", "geometry"]]
    r["nn"] = r.name.fillna("").map(_norm)
    idx = r.sindex
    res = []
    for _, s in st.iterrows():
        near = r.iloc[idx.query(s.geometry.buffer(1000), predicate="intersects")].copy()
        near["dist"] = near.distance(s.geometry)
        nn = _norm(s[name_col])
        same = near[(near.nn == nn) & (nn != "")]
        how = "name"
        if same.empty:
            same, how = near[near.dist < 200], "largest within 200 m"
            same = same[same.up_area_km2 == same.up_area_km2.max()] if len(same) else same
        if same.empty:
            res.append((np.nan, np.nan, np.nan, np.nan, "none"))
            continue
        b = same.sort_values(["dist", "up_area_km2"], ascending=[True, False]).iloc[0]
        res.append((b.rid, b.uid, b.up_area_km2, round(b.dist), how))
    st = st.copy()
    st[["rid", "uid_reach", "area_up_km2", "snap_m", "snap_how"]] = res
    return st


def stations() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    w = pd.read_parquet(RAW / "parsed/sw_wide.parquet")
    st = _inside(_meta(RAW / "sw_meta/meta1.json"))
    st = _snap(st, "STREAM_NAME")
    n = w.groupby("id").agg(samples=("date", "size"), first=("date", "min"), last=("date", "max"))
    n["years"] = w.groupby("id").date.apply(lambda d: d.dt.year.nunique())
    n["n_tp"] = w.groupby("id").tp.count()
    st = st.merge(n, left_on="DBC", right_index=True, how="left")
    # gauge on the same river: nearest upstream area within a factor 1.35 and 12 km
    g = pd.read_parquet(ROOT / "data/model/gauges.parquet")
    import geopandas as gpd
    gg = gpd.GeoDataFrame(g, geometry=gpd.points_from_xy(g.lon, g.lat), crs=4326).to_crs(3035)
    gg["nn"] = gg.river.map(_norm)
    q = pd.read_parquet(ROOT / "data/interim/obs/q_daily.parquet")
    have = {c: q[c].dropna().index for c in q}
    out = []
    for _, s in st.iterrows():
        c = gg[gg.id.isin(have)].copy()
        c["d"] = c.distance(s.geometry)
        c["ratio"] = s.area_up_km2 / c.area_km2
        c = c[(c.nn == _norm(s.STREAM_NAME)) & c.ratio.between(1 / 1.35, 1.35) & (c.d < 25000)]
        if pd.notna(s["last"]):
            lo = max(s["first"], pd.Timestamp("1990-01-01")) if s["last"] > pd.Timestamp("1995-01-01") else s["first"]
            c = c[np.array([((have[i] >= lo) & (have[i] <= s["last"])).sum() > 1200 for i in c.id], dtype=bool)]
        c["score"] = np.abs(np.log(c.ratio)) * 20 + c.d / 1000
        out.append((c.sort_values("score").iloc[0][["id", "ratio", "d"]].tolist() if len(c) else [None, np.nan, np.nan]))
    st[["gauge_id", "area_ratio", "gauge_dist_m"]] = out
    t = st.rename(columns={"DBC": "id", "PROFILE_NAME": "name", "STREAM_NAME": "river", "GEOGR1": "lat", "GEOGR2": "lon"})
    t = t[["id", "name", "river", "lon", "lat", "uid", "rid", "area_up_km2", "snap_m", "snap_how", "samples", "years", "n_tp", "first", "last",
           "gauge_id", "area_ratio", "gauge_dist_m"]].sort_values("id")
    for c in ("rid", "gauge_dist_m", "snap_m"):
        t[c] = t[c].astype(float).round().astype("Int64")
    t["area_up_km2"] = t.area_up_km2.astype(float).round(1)
    t["area_ratio"] = t.area_ratio.astype(float).round(2)
    t.to_csv(OUT / "stations.csv", index=False)
    print(len(t), t.snap_how.value_counts().to_dict(), "with gauge", t.gauge_id.notna().sum(), "with P", (t.n_tp > 0).sum())


# ---------------------------------------------------------------- statistics
SEAS = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}


def _theil(x, y):
    from scipy.stats import kendalltau, theilslopes
    s, _, lo, hi = theilslopes(y, x, 0.9)
    return s * 10, lo * 10, hi * 10, kendalltau(x, y).pvalue


def stats() -> None:
    w = pd.read_parquet(RAW / "parsed/sw_wide.parquet")
    long = w.melt(["id", "date"], var_name="ind", value_name="v").dropna()
    long["year"], long["m"] = long.date.dt.year, long.date.dt.month
    a = long.groupby(["id", "ind", "year"]).v
    y = pd.DataFrame({"n": a.size(), "mean": a.mean(), "median": a.median(), "p10": a.quantile(.1), "p90": a.quantile(.9), "min": a.min(), "max": a.max()})
    ja = long[long.m.isin([7, 8])].groupby(["id", "ind", "year"]).v
    y["n_ja"], y["mean_ja"] = ja.size(), ja.mean()
    y["n_ja"] = y.n_ja.fillna(0).astype(int)
    y = y.reset_index()
    y.round(3).to_parquet(OUT / "sw_yearly.parquet", index=False)
    long["season"], long["period"] = long.m.map(SEAS), (long.year // 10 * 10).astype(str) + "s"
    b = long.groupby(["id", "ind", "period", "season"]).v
    pd.DataFrame({"n": b.size(), "mean": b.mean(), "median": b.median(), "p90": b.quantile(.9)}).round(3).reset_index().to_parquet(
        OUT / "sw_seasonal.parquet", index=False)

    # basin course: median over stations of the yearly means, stations with at least 6 samples in the year
    ok = y[y.n >= 6]
    c = ok.groupby(["ind", "year"])["mean"].agg(stations="size", p25=lambda x: x.quantile(.25), median="median", p75=lambda x: x.quantile(.75))
    c.round(3).reset_index().to_csv(OUT / "sw_basin_yearly.csv", index=False)

    # trends per station: full record, and by decade
    tr = []
    for (i, ind), g in ok.groupby(["id", "ind"]):
        for name, lo, hi, need in (("all", 1963, 2008, 15), ("1963-1979", 1963, 1979, 8), ("1980-1989", 1980, 1989, 7), ("1990-1999", 1990, 1999, 7), ("1999-2008", 1999, 2008, 7)):
            h = g[g.year.between(lo, hi)]
            if len(h) >= need:
                s, l, u, p = _theil(h.year, h["mean"])
                tr.append((i, ind, name, len(h), h.year.min(), h.year.max(), h["mean"].median(), s, l, u, p))
    t = pd.DataFrame(tr, columns=["id", "ind", "period", "years", "from", "to", "median_of_years", "slope_per_decade", "lo90", "hi90", "p"])
    t.round(4).to_csv(OUT / "sw_trends.csv", index=False)
    sm = t.groupby(["ind", "period"]).apply(lambda g: pd.Series({
        "stations": len(g), "median_slope_per_decade": g.slope_per_decade.median(), "median_pct_per_decade": (100 * g.slope_per_decade / g.median_of_years).median(),
        "share_falling_sig": ((g.p < .1) & (g.slope_per_decade < 0)).mean(), "share_rising_sig": ((g.p < .1) & (g.slope_per_decade > 0)).mean()}), include_groups=False)
    sm.round(3).reset_index().to_csv(OUT / "sw_trend_summary.csv", index=False)
    print(sm.loc[["tp", "po4p", "no3n", "nh4n", "bod5", "o2", "temp", "cond"]].round(3).to_string())


# ---------------------------------------------------------------- concentration and discharge
def _cq_fit(q, c):
    """ln C on ln(Q/median Q): one slope, and a broken line with the knot at the median flow."""
    x, y = np.log(q / np.median(q)), np.log(c)
    X1 = np.c_[np.ones(len(x)), x]
    b, r = np.linalg.lstsq(X1, y, rcond=None)[0], None
    r = y - X1 @ b
    se = np.sqrt(r @ r / (len(x) - 2) / ((x - x.mean()) ** 2).sum())
    X2 = np.c_[np.ones(len(x)), np.minimum(x, 0), np.maximum(x, 0)]
    b2 = np.linalg.lstsq(X2, y, rcond=None)[0]
    r2 = y - X2 @ b2
    return b[1], se, 1 - r.var() / y.var() if y.var() > 0 else np.nan, b2, np.exp(r2).mean()


def cq() -> None:
    w = pd.read_parquet(RAW / "parsed/sw_wide.parquet")
    st = pd.read_csv(OUT / "stations.csv").dropna(subset=["gauge_id"]).set_index("id")
    q = pd.read_parquet(ROOT / "data/interim/obs/q_daily.parquet")
    q.index = pd.to_datetime(q.index)
    rows = []
    for i, s in st.iterrows():
        qd = q[s.gauge_id] * s.area_ratio
        d = w[w.id == i].set_index("date")
        for ind in ("tp", "po4p", "no3n", "nh4n", "tss", "bod5"):
            for lo, hi in ((1990, 1998), (1999, 2008)):
                c = d.loc[str(lo):str(hi), ind].dropna()
                j = pd.concat([c, qd.rename("q")], axis=1, join="inner").dropna()
                j = j[(j.q > 0) & (j[ind] > 0)]
                if len(j) < 40:
                    continue
                e, se, r2, b2, smear = _cq_fit(j.q.values, j[ind].values)
                full = qd.loc[str(lo):str(hi)].dropna()
                full = full[full > 0]
                x = np.log(full / np.median(j.q))
                conc = np.exp(b2[0] + b2[1] * np.minimum(x, 0) + b2[2] * np.maximum(x, 0)) * smear
                conc = np.minimum(conc, 1.5 * j[ind].max())               # no extrapolation far above the measured range
                load = conc * full * 86.4                                  # kg/day
                top = full >= full.quantile(.9)
                kind = "dilution" if e + 1.64 * se < 0 else "mobilisation" if e - 1.64 * se > 0 else "neutral"
                rows.append((i, s["name"], s.river, s.gauge_id, round(s.area_up_km2, 1), ind, f"{lo}-{hi}", len(j), e, se, r2, b2[1], b2[2], kind,
                             j[ind].mean(), full.mean(), load.mean() * 365.25 / 1000, load.mean() * 365.25 / s.area_up_km2 / 100,
                             load[top].sum() / load.sum(), full[top].sum() / full.sum(), j.q.max() / full.quantile(.99)))
    r = pd.DataFrame(rows, columns=["id", "name", "river", "gauge_id", "area_up_km2", "ind", "period", "n", "exponent", "se", "r2", "exp_low_flow",
                                    "exp_high_flow", "type", "mean_mg_l", "q_mean_m3s", "load_t_yr", "yield_kg_ha_yr", "load_share_top10pct_days",
                                    "water_share_top10pct_days", "highest_sampled_flow_vs_q99"])
    r.round(3).to_csv(OUT / "cq_loads.csv", index=False)
    g = r.groupby(["ind", "period"])
    sm = g.agg(stations=("id", "size"), exponent=("exponent", "median"), exp_low=("exp_low_flow", "median"), exp_high=("exp_high_flow", "median"),
               load_top10=("load_share_top10pct_days", "median"), water_top10=("water_share_top10pct_days", "median"), yield_kg_ha=("yield_kg_ha_yr", "median"),
               r2=("r2", "median"))
    for k in ("dilution", "neutral", "mobilisation"):
        sm[k] = g.type.apply(lambda x: (x == k).mean())
    sm.round(3).reset_index().to_csv(OUT / "cq_summary.csv", index=False)
    print(sm.round(2).to_string())
    print(r[r.name.isin(["Lanžhot", "Pohansko"]) & r.river.isin(["Morava", "Dyje"])].round(2).to_string())


# ---------------------------------------------------------------- state today (balance reports) and the type limits
# Boundary good/moderate by altitude class of the water body type (X-B-C-D), Rosendorf et al. 2011, table 3:
# yearly maximum and median temperature, minimum O2 saturation, medians of BOD5, TP, PO4-P, NO3-N (and yearly maximum), NH4-N
TYPE_LIMITS = pd.DataFrame(
    [[1, 23, 13, 75, 2.5, .07, .05, 3.8, 5.6, .15], [2, 21.5, 12, 80, 2.2, .05, .035, 3.2, 5.6, .10],
     [3, 20, 11, 80, 1.7, .045, .03, 2.3, 4.6, .08], [4, 18, 10, 80, 1.5, .03, .02, 1.0, 1.4, np.nan]],
    columns=["alt_class", "temp_max", "temp_med", "o2sat_min", "bod5", "tp", "po4p", "no3n", "no3n_max", "nh4n"]).set_index("alt_class")


def _unit_types() -> pd.Series:
    """Altitude class (second digit of the type) of the nearest water body of the DIBAVOD layer B05, per unit."""
    import geopandas as gpd
    f = next((ROOT / "data/raw/dibavod").glob("dib_B05*/**/*.shp"))
    b = gpd.read_file(f).to_crs(3035)[["UPOV_ID", "TYP_UPOV", "geometry"]]
    b = b[b.TYP_UPOV.notna()]
    u = pd.read_parquet(ROOT / "data/model/units.parquet")
    g = gpd.GeoDataFrame(u[["uid", "elev"]] if "elev" in u else u[["uid"]], geometry=gpd.points_from_xy(u.x, u.y), crs=3035)
    j = gpd.sjoin_nearest(g, b, max_distance=15000).drop_duplicates("uid").set_index("uid")
    return j.TYP_UPOV.astype(str).str[1].astype(int).rename("alt_class").reindex(u.uid)


def _chp_uid(chp: pd.Series) -> pd.Series:
    u = pd.read_parquet(ROOT / "data/model/units.parquet").sort_values("area_up_km2")
    full, part = dict(zip(u.chp.str[:17], u.uid)), dict(zip(u.chp.str[:12], u.uid))
    return chp.map(lambda c: full.get(c[:17], part.get(c[:12]) if len(c) >= 12 else None)).astype("Int64")


def _stream_km(uid: pd.Series, stream: pd.Series) -> pd.Series:
    """Length of the named stream (all reaches of that stream identifier) through the unit of the profile; blank if no name fits."""
    r = pd.read_parquet(ROOT / "data/model/reaches.parquet", columns=["tok_id", "name", "uid", "length_m"])
    r = r[r.tok_id.astype(str) != "-1"]
    r["nn"] = r.name.fillna("").map(_norm)
    km = r.groupby("tok_id").length_m.sum() / 1000
    out = []
    for u, s in zip(uid, stream):
        x = r[r.uid == u] if pd.notna(u) else r.iloc[:0]
        want = {_norm(s)} | {_norm(z) for z in re.findall(r"\((.*?)\)?$", s)} - {""}
        t = x[x.nn.isin(want)].groupby("tok_id").length_m.sum()
        out.append(round(km[t.idxmax()], 1) if len(t) else np.nan)
    return pd.Series(out, index=uid.index)


def today() -> None:
    v = pd.read_parquet(RAW / "parsed/vhb21.parquet")
    k = v.drop_duplicates(["part", "stream", "chp"])[["part", "stream", "chp"]].reset_index(drop=True)
    k["uid"] = _chp_uid(k.chp)
    k["stream_km"] = _stream_km(k.uid, k.stream)
    u = pd.read_parquet(ROOT / "data/model/units.parquet").set_index("uid")
    k["area_up_km2"] = k.uid.map(u.area_up_km2)
    k["alt_class"] = k.uid.map(_unit_types()).astype("Int64")
    v = v.merge(k, on=["part", "stream", "chp"])
    v["report"] = (v.year - 1).astype(str) + "-" + v.year.astype(str).str[2:]
    keep = ["report", "part", "stream", "chp", "uid", "area_up_km2", "stream_km", "alt_class", "ind", "mean_min", "mean_max", "c90_max", "n", "ok", "fail"]
    v[keep].round(3).to_parquet(OUT / "streams_2020_2025.parquet", index=False)

    # share of profiles, streams and stream km over the limits of the decree
    rows = []
    for (rep, ind), g in v[v.ind.isin(list(NV))].groupby(["report", "ind"]):
        f = g.fail / g.n
        rows.append((rep, ind, int(g.n.sum()), int(g.fail.sum()), g.fail.sum() / g.n.sum(), len(g), (g.fail > 0).mean(), g.stream_km.sum(),
                     (g.stream_km * f).sum(), (g.stream_km * f).sum() / g.stream_km[f.notna()].sum()))   # km without a matched name are left out
    c = pd.DataFrame(rows, columns=["report", "ind", "profiles", "profiles_over", "share_profiles_over", "streams", "share_streams_over", "km_streams",
                                    "km_over", "share_km_over"])
    c.round(3).to_csv(OUT / "limits_decree_2020_2025.csv", index=False)
    print(c[c.report == "2024-25"].round(2).to_string())

    # type limits (good ecological state): medians estimated from the published means with the median/mean ratio of 2004-2008
    y = pd.read_parquet(OUT / "sw_yearly.parquet")
    y = y[(y.year >= 2004) & (y.n >= 10)]
    st = pd.read_csv(OUT / "stations.csv").set_index("id")
    y["alt_class"] = y.id.map(st.uid).map(_unit_types())
    ratio = y.assign(r=y["median"] / y["mean"]).groupby("ind").r.median()
    rows, det = [], []
    for ind in ("tp", "no3n", "nh4n", "bod5"):
        lim = y.alt_class.map(TYPE_LIMITS[ind])
        g = y[(y.ind == ind) & lim.notna()]
        s = g.groupby("id").agg(m=("median", "median"), a=("alt_class", "first"))
        rows.append(("2004-2008 measured medians", ind, len(s), (s.m > s.a.map(TYPE_LIMITS[ind])).mean(), np.nan))
        for rep in sorted(v.report.unique()):
            h = v[(v.ind == ind) & (v.report == rep) & v.alt_class.notna()]
            lim = h.alt_class.astype(int).map(TYPE_LIMITS[ind])
            over = h.mean_max * ratio[ind] > lim
            rows.append((rep + " mean x median/mean ratio", ind, len(h), over.mean(), (h.stream_km * over).sum() / h.stream_km.sum()))
    for ind, stat, lim, up in (("o2sat", "min", "o2sat_min", False), ("temp", "max", "temp_max", True), ("po4p", "median", "po4p", True)):
        g = y[y.ind == ind].groupby("id").agg(m=(stat, "median"), a=("alt_class", "first")).dropna()
        L = g.a.map(TYPE_LIMITS[lim])
        rows.append(("2004-2008 measured " + stat, ind, len(g), ((g.m > L) if up else (g.m < L)).mean(), np.nan))
    for rep in sorted(v.report.unique()):          # temperature: published 90th percentile already above the limit for the maximum
        h = v[(v.ind == "temp") & (v.report == rep) & v.alt_class.notna()]
        over = h.c90_max > h.alt_class.astype(int).map(TYPE_LIMITS.temp_max)
        rows.append((rep + " 90th percentile over the limit for the maximum", "temp", len(h), over.mean(), (h.stream_km * over).sum() / h.stream_km.sum()))
    t = pd.DataFrame(rows, columns=["data", "ind", "sites", "share_over_type_limit", "share_km_over"])
    t.round(3).to_csv(OUT / "limits_type.csv", index=False)
    TYPE_LIMITS.reset_index().to_csv(OUT / "type_limits.csv", index=False)
    print(ratio.round(2).to_dict())
    print(t.round(2).to_string())

    # closing profiles
    q = pd.read_parquet(RAW / "parsed/vhb22.parquet")
    q["report"] = (q.year - 1).astype(str) + "-" + q.year.astype(str).str[2:]
    q.drop(columns=["mean_min", "c90_min", "c90nv_min"]).rename(columns={"mean_max": "mean", "c90_max": "c90"})[
        ["report", "stream", "profile", "chp", "indicator", "mean", "c90"]].to_csv(OUT / "closing_profiles_2020_2025.csv", index=False)
    _compliance_text()


def _compliance_text() -> None:
    """Shares of profiles within the decree, two-year windows 2013-14 to 2024-25, from the text parts of the reports."""
    import subprocess
    names = {"BSK5": "bod5", "CHSKCr": "cod", "N-NO3": "no3n", "N-NH4": "nh4n", "Celkový fosfor": "tp", "Teplota vody": "temp"}
    rows = []
    for f in sorted((ROOT / "data/raw/pm/vhb").glob("*.pdf")):
        m = re.search(r"(20\d\d)", f.name[10:] if f.name.startswith("2016-10") else f.name)
        if "tabulky" in f.name or "graf" in f.name:
            continue
        txt = subprocess.run(["pdftotext", "-layout", str(f), "-"], capture_output=True, text=True).stdout
        seen = {}
        for line in txt.splitlines():
            for n, ind in names.items():
                x = re.match(rf"^\s*{re.escape(n)}\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$", line)
                if x and seen.get(ind, 0) < 2:
                    a = list(map(int, x.groups()))
                    if abs(100 * a[1] / a[0] - a[2]) > 1.5:
                        continue
                    seen[ind] = seen.get(ind, 0) + 1
                    rows.append((int(m.group(1)), "Morava" if seen[ind] == 1 else "Dyje", ind, a[0], a[1], a[3], a[4]))
    c = pd.DataFrame(rows, columns=["report_year", "part", "ind", "streams", "streams_ok", "profiles", "profiles_ok"])
    c.to_csv(OUT / "decree_compliance_2014_2025.csv", index=False)
    s = c.groupby(["ind", "report_year"])[["profiles", "profiles_ok"]].sum()
    print((1 - s.profiles_ok / s.profiles).unstack().round(2).to_string())


# ---------------------------------------------------------------- groundwater
# pesticides and their breakdown products among the measured organic substances: name patterns
PEST = ("chloridazon|metazachlor|acetochlor|metolachlor|alachlor|chlorothalonil|dimethachlor|bentazon|atrazin|simazin|pethoxamid|metribuzin|clopyralid|"
        "dimethenamid|quinmerac|hexazinon|chlorotoluron|imazethapyr|terbuth?ylazin|terbutryn|prometryn|glyfos|AMPA|mecoprop|MCP|2,4-D|dichlorbenzamid|isoproturon|"
        "linuron|diuron|flufenacet|propachlor|cyanazin|kyanazin|tebukonazol|azoxystrobin|epoxikonazol|propikonazol|metalaxyl|karbendazim|nikosulfuron|"
        "clothianidin|imidaklopr|imidacloprid|thiacloprid|acetamiprid|HCH|DDT|DDE|DDD|aldrin|endrin|heptachlor|endosulfan|lenacil|ethofumesat|metamitron|"
        "fluopicolid|boskalid|pendimethalin|trifluralin|dicamba|fluroxypyr|triallat|fenpropi|prochloraz|chlorpyrifos|metobromuron|chlorsulfuron|sulfuron|"
        "dimoxystrobin|cyprokonazol|pikloram|picloram|klomazon|clomazone|1,2,4-triazol|thiameth|metsulfuron|desphenyl")


def groundwater() -> None:
    w = pd.read_parquet(RAW / "parsed/gw_wide.parquet")
    st = _inside(_meta(RAW / "gw_meta/meta1.json"))
    st = pd.DataFrame(st.drop(columns="geometry")).rename(columns={"DBC": "id", "OBJECT_NAME": "name", "OBJECT_TYPE": "type", "GEOGR1": "lat", "GEOGR2": "lon"})
    w["no3"], w["year"] = w.no3n / .2259, w.date.dt.year
    w["nh4"], w["po4"] = w.nh4n / .7765, w.po4p / .3261
    y = w.groupby(["id", "year"])[["no3", "nh4", "po4", "cond", "o2", "temp"]].mean().reset_index()
    y.round(3).to_parquet(OUT / "gw_yearly.parquet", index=False)

    # nitrate trend per object since 1991 (at least 8 years) and object table
    rows = []
    for i, g in y.dropna(subset=["no3"]).groupby("id"):
        r = {"id": i, "years": len(g), "first": g.year.min(), "last": g.year.max(), "no3_last5": g[g.year >= 2021].no3.mean()}
        h = g[g.year >= 1991]
        if len(h) >= 8 and h.year.max() - h.year.min() >= 10:
            r["no3_trend_per_decade"], _, _, r["no3_trend_p"] = _theil(h.year, h.no3)
        rows.append(r)
    o = st[["id", "name", "type", "lon", "lat", "ALTITUDE", "uid"]].merge(pd.DataFrame(rows), on="id", how="left")

    g = pd.read_parquet(RAW / "parsed/gw_organics.parquet")
    nm = dict((a, b) for a, b, *_ in json.loads((RAW / "gw_meta/meta2.json").read_text())["data"]["data"]["values"])
    g["name"] = g.code.map(nm).fillna("")
    g = g[g.name.str.contains(PEST, case=False, regex=True)]
    g["ug"] = g.val * g.unit.map({"NG_L": 1e-3, "UG_L": 1.0, "MG_L": 1e3})
    g["det"] = np.where(g.below, 0.0, g.ug)
    a = g[g.date >= "2021"]
    m = a.groupby(["id", "date"]).agg(n=("code", "nunique"), total=("det", "sum"), top=("det", "max")).reset_index()
    m = m[m.n >= 20].groupby("id").agg(pest_samples=("n", "size"), pest_sum_mean=("total", "mean"), pest_max_single=("top", "max"))
    o = o.merge(m, left_on="id", right_index=True, how="left")
    o.round(3).sort_values("id").to_csv(OUT / "gw_objects.csv", index=False)
    sub = a.groupby("name").agg(objects=("id", "nunique"), objects_over_01=("id", lambda x: x[a.loc[x.index, "det"] > .1].nunique()), max_ug_l=("det", "max"))
    sub["share_over"] = sub.objects_over_01 / sub.objects
    sub[sub.objects_over_01 > 0].sort_values("objects_over_01", ascending=False).round(3).reset_index().to_csv(OUT / "gw_pesticides.csv", index=False)

    y["type"] = y.id.map(st.set_index("id").type)
    p = y.dropna(subset=["no3"]).assign(period=lambda d: (d.year // 5 * 5).clip(lower=1980))
    p = p[p.year >= 1985].groupby(["period", "id"]).no3.mean().reset_index()
    s = p.groupby("period").no3.agg(objects="size", median="median", mean="mean", over50=lambda x: (x > 50).mean(), over25=lambda x: (x > 25).mean())
    panel = p.pivot(index="id", columns="period", values="no3").loc[:, 1990:].dropna()
    s["panel_objects"] = len(panel)
    s["panel_over50"], s["panel_over25"], s["panel_median"] = (panel > 50).mean(), (panel > 25).mean(), panel.median()
    s.round(3).reset_index().to_csv(OUT / "gw_nitrate_periods.csv", index=False)
    now = o.dropna(subset=["no3_last5"])
    print(s.round(2).to_string())
    print("2021-25 objects", len(now), "over50", (now.no3_last5 > 50).mean().round(3), "over25", (now.no3_last5 > 25).mean().round(3), "median", now.no3_last5.median())
    print(now.groupby("type").no3_last5.agg(["size", "median", lambda x: (x > 50).mean(), lambda x: (x > 25).mean()]).round(2))
    t = o.dropna(subset=["no3_trend_per_decade"])
    print("trend", len(t), t.no3_trend_per_decade.median(), "falling", ((t.no3_trend_p < .1) & (t.no3_trend_per_decade < 0)).mean(), "rising", ((t.no3_trend_p < .1) & (t.no3_trend_per_decade > 0)).mean())
    pp = o.dropna(subset=["pest_samples"])
    print("pesticides", len(pp), "single>0.1", (pp.pest_max_single > .1).mean(), "sum>0.5", (pp.pest_sum_mean > .5).mean(), pp.pest_sum_mean.median())
    print(sub.sort_values("objects_over_01", ascending=False).head(12).round(2).to_string())


# ---------------------------------------------------------------- nutrient sources
# Discharges reported for the water balance in the area of Povodí Moravy, t/yr (inorganic N, total P). 2002-2018: summed here from
# the Zenodo record 4915815 (numbers starting with 5). 2014, 2017, 2019-2021, 2024, 2025: table 5.1.1 of the ministry's yearly
# report ("Modrá zpráva"), copied by hand: (year, produced N, produced P, discharged N, discharged P)
MODRA = [(2010, 6864, 1378, 2585, 245), (2014, 7190, 1505, 2003, 218), (2017, 7584, 1638, 2019, 191), (2019, 8074, 1821, 2200, 191),
         (2020, 8176, 1866, 2330, 221), (2021, 8474, 1827, 2355, 214), (2024, 8544, 1818, 2349, 228), (2025, 8438, 1786, 2276, 215)]
# Largest treatment plants 2025, t/yr (N inorganic, P), balance report 2025, table 9; place = municipality of the plant, river
PLANTS = [("Brno-Modřice", "Modřice", "Svratka", 231.83, 19.98), ("Olomouc", "Olomouc", "Morava", 97.19, 10.51), ("Zubří", "Zubří", "Rožnovská Bečva", 39.32, 6.15),
          ("Prostějov (Kralice)", "Kralice na Hané", "Valová", 16.45, 3.81), ("Otrokovice", "Otrokovice", "Morava", 12.18, 1.43),
          ("Uherské Hradiště", "Uherské Hradiště", "Morava", 10.63, 1.34), ("Kroměříž", "Kroměříž", "Morava", 19.05, 0.95), ("Litovel", "Litovel", "Morava", 8.28, 0.85)]
DUKOVANY = (353.54, 5.21)      # power plant blow-down: mostly river water concentrated by evaporation, left out of the sources
SERVED = {"Brno-Modřice": ["Brno"], "Olomouc": ["Olomouc"], "Zubří": ["Zubří", "Rožnov pod Radhoštěm"], "Prostějov (Kralice)": ["Prostějov", "Kralice na Hané"],
          "Otrokovice": ["Otrokovice"], "Uherské Hradiště": ["Uherské Hradiště", "Staré Město", "Kunovice"], "Kroměříž": ["Kroměříž"], "Litovel": ["Litovel"]}
# share of people on sewers by region: 2023 and 2025 (yearly report 2023, 2025); the jump is mostly a change of the data source
SEWER = {"CZ064": (.912, .983), "CZ071": (.871, .938), "CZ072": (.964, .989), "CZ063": (.863, .873), "CZ053": (.772, .836), "CZ080": (.840, .877), "CZ031": (.856, .850)}
# assumptions (low, central, high)
P_CAP, N_CAP = (1.37, 1.6, 2.0), (9.0, 11.0, 12.0)      # g per person and day in raw sewage
DELIVERY_NOPLANT = (.15, .35, .60)                      # share of it reaching a stream from people without a sewer
SED_KG_HA, SED_P = (76, 141, 206), (.54, .78, 1.04)     # suspended sediment yield, kg/ha/yr; g P per kg
EVENT_SHARE = .67                                       # share of the sediment load in the highest 10 % of flow days (cq_summary.csv)


def _upstream(u: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Sum of the columns over the catchment of every unit."""
    A, pos = u[cols].to_numpy(float).copy(), {i: k for k, i in enumerate(u.index)}
    for i in u.sort_values("area_up_km2").index:
        d = u.down[i]
        if d in pos:
            A[pos[d]] += A[pos[i]]
    return pd.DataFrame(A, index=u.index, columns=cols)


def _fit(X, y, start, boot=300):
    from scipy.optimize import least_squares
    def run(i):
        g = lambda b: np.log(X[i] @ np.exp(b) + 1e-4) - np.log(y[i])
        return np.exp(least_squares(g, np.log(start), loss="soft_l1", f_scale=.5).x)
    rng = np.random.default_rng(1)
    b = run(np.arange(len(y)))
    B = np.array([run(rng.integers(0, len(y), len(y))) for _ in range(boot)])
    return b, np.percentile(B, 5, axis=0), np.percentile(B, 95, axis=0), np.corrcoef(np.log(X @ b), np.log(y))[0, 1] ** 2


def sources() -> None:
    import geopandas as gpd
    # yearly point discharges
    z = pd.read_csv(RAW / "zenodo_4915815/GWF.csv", sep=";", encoding="cp1250", low_memory=False)
    z = z[z.ICOC // 100000 == 5]
    a = z.groupby("ROK")[["NANORG_PRO_L", "P_CELK_PRO_L", "N_ANORG_L", "P_CELK_L", "N_NH4_L", "BSK_L"]].sum() / 1000
    a.columns = ["n_produced", "p_produced", "n_discharged", "p_discharged", "nh4n_discharged", "bod5_discharged"]
    a = a.reset_index().rename(columns={"ROK": "year"}).assign(source="Zenodo 4915815, summed")
    m = pd.DataFrame(MODRA, columns=["year", "n_produced", "p_produced", "n_discharged", "p_discharged"]).assign(source="Modrá zpráva, table 5.1.1")
    pd.concat([a, m]).round(1).to_csv(OUT / "point_loads_yearly.csv", index=False)

    u = pd.read_parquet(ROOT / "data/model/units.parquet").set_index("uid").join(pd.read_parquet(ROOT / "data/model/unit_attrs.parquet").set_index("uid"))
    p = pd.read_parquet(ROOT / "data/human/population/population_units.parquet")
    u["pop"], u["pop_cz"] = (p[p.year == 2025].set_index("uid")[c] for c in ("pop", "pop_cz"))
    r = pd.read_parquet(ROOT / "data/model/reaches.parquet", columns=["rid", "uid", "name", "up_area_km2"])
    r["q"] = r.rid.map(pd.read_parquet(ROOT / "data/results/reach_stats_hist.parquet")["2011-2025:q_mean"])
    r["q330"] = r.rid.map(pd.read_parquet(ROOT / "data/results/reach_stats_hist.parquet")["2011-2025:q330"])
    u["q330"] = r.groupby("uid").q330.max()                                          # flow exceeded on 330 days of the year
    u["q"] = r.groupby("uid").q.max().clip(lower=0)                                  # modelled mean flow 2011-2025 at the outlet
    u["crop"], u["grass"] = (u.f_crop + u.f_crop_drained) * u.area_km2, u.f_grass * u.area_km2      # f_crop leaves out the tile-drained fields
    u["rest"] = u.area_km2 - u.crop - u.grass
    U = _upstream(u, ["pop", "crop", "grass", "rest"]).join(u[["q", "area_up_km2"]])
    U["q"] = U.q.clip(lower=U.area_up_km2 * .0008)
    qin = pd.Series(0.0, index=u.index).add(u[u.down >= 0].groupby("down").q.sum(), fill_value=0).reindex(u.index)
    u["q_loc"] = (u.q - qin).clip(lower=u.area_km2 * .0005, upper=u.area_km2 * .025)   # own runoff of the unit, m3/s
    u["q_loc"] *= u.q[u.down < 0].sum() / u.q_loc.sum()

    # what the measured streams say: C = sewage per person / flow + concentration of the water from arable land, grass, other land
    v = pd.read_parquet(OUT / "streams_2020_2025.parquet")
    v = v[(v.n == 1) & v.uid.notna() & v.report.isin(["2020-21", "2022-23", "2024-25"])]      # windows that do not overlap
    alias = lambda t: ({_norm(t)} | {_norm(x) for x in re.findall(r"\((.*?)\)?$", str(t))}) - {""}
    v = v[[bool(alias(s) & alias(u.river[i])) for s, i in zip(v.stream, v.uid)]]
    v = v[v.uid.map(U.area_up_km2) < 1500]
    coef = []
    for ind, start in (("tp", [.2, .2, .08, .02]), ("no3n", [.3, 9, 3, .6]), ("nh4n", [.2, .1, .05, .02])):
        c = v[v.ind == ind].groupby("uid").mean_max.mean().clip(lower=.01)
        d = U.loc[c.index]
        X = np.c_[d["pop"] * 365.25 / 1e6 / d.q / 31.5576, d.crop / d.area_up_km2, d.grass / d.area_up_km2, d.rest / d.area_up_km2]
        b, lo, hi, r2 = _fit(X, c.values, start)
        sh = ((X * b) / (X @ b)[:, None]).mean(0)
        for k, n in enumerate(["people, g per person and day", "arable, mg/l", "grass, mg/l", "forest and other, mg/l"]):
            coef.append((ind, n, b[k], lo[k], hi[k], sh[k], r2, np.exp(np.std(np.log(X @ b) - np.log(c.values))), len(c)))
        U[f"{ind}_pred"] = np.c_[U["pop"] * 365.25 / 1e6 / U.q / 31.5576, U.crop / U.area_up_km2, U.grass / U.area_up_km2, U.rest / U.area_up_km2] @ b
        if ind == "tp":
            sew_l = U["pop"] * 365.25 / 1e6 / 31.5576 * b[0]                         # g/s of phosphorus from people
            U["tp_sewage_share"] = sew_l / U.q / U.tp_pred
            land = U.tp_pred - sew_l / U.q
            q3 = u.q330.clip(lower=U.area_up_km2 * .0001)
            U["tp_pred_q330"] = sew_l / q3 + land                                    # same discharge, low flow
            U["tp_sewage_share_q330"] = sew_l / q3 / U.tp_pred_q330
    coef = pd.DataFrame(coef, columns=["ind", "term", "value", "lo90", "hi90", "mean_share_of_concentration", "r2_log", "typical_error_factor", "streams"])
    coef.round(3).to_csv(OUT / "stream_regression.csv", index=False)
    print(coef.round(3).to_string())
    K = coef.set_index(["ind", "term"])

    # municipality of each unit (nearest point), region, connection to sewers
    mun = pd.read_csv(ROOT / "data/human/population/municipality_population.csv")
    gm = gpd.GeoDataFrame(mun, geometry=gpd.points_from_xy(mun.lon, mun.lat), crs=4326).to_crs(3035)
    gu = gpd.GeoDataFrame(u[["area_km2"]], geometry=gpd.points_from_xy(u.x, u.y), crs=3035)
    j = gpd.sjoin_nearest(gu, gm[["name", "lau1", "j2025", "geometry"]]).groupby(level=0).first()
    u["mun"], u["mun_pop"], u["region"] = j.name, j.j2025, j.lau1.str[:5]
    sew = u.region.map(SEWER).map(lambda x: x if isinstance(x, tuple) else (.85, .90))
    conn = {"low": sew.str[1], "central": (sew.str[0] + sew.str[1]) / 2, "high": sew.str[0]}   # low, high refer to the load without a plant
    pop = u["pop"]

    # treated and other reported discharges: big plants at their place, the rest by connected people with the effluent
    # strength of the size class (median P 2.6, 1.4, 1.0, 0.5 mg/l of the reported plants 2018)
    n_big, p_big = pd.Series(0.0, index=u.index), pd.Series(0.0, index=u.index)
    served = pd.Series(False, index=u.index)
    for name, town, river, nn, pp in PLANTS:
        t = gm[gm.name == town]
        t = t[t.share_in_basin > 0].iloc[0]
        c = u[u.river.fillna("").map(_norm).str.startswith(_norm(river))]
        uid = np.hypot(c.x - t.geometry.x, c.y - t.geometry.y).idxmin()
        n_big[uid] += nn
        p_big[uid] += pp
        served |= u.mun.isin(SERVED[name])
    strength = np.select([u.mun_pop < 1000, u.mun_pop < 5000, u.mun_pop < 20000], [2.6, 1.4, 1.0], .5)
    w = pop * conn["central"] * strength * ~served
    wn = pop * conn["central"] * np.select([u.mun_pop < 1000, u.mun_pop < 5000], [15.4, 11.6], 8.0) * ~served
    cz = (u.pop_cz / pop.clip(lower=1e-9)).clip(0, 1)
    totN, totP = MODRA[-1][3] - DUKOVANY[0], MODRA[-1][4] - DUKOVANY[1]
    o = pd.DataFrame(index=u.index)
    o["p_plants"] = p_big + w * (totP - p_big.sum()) / (w * cz).sum()                 # abroad at the same rate per person
    o["n_plants"] = n_big + wn * (totN - n_big.sum()) / (wn * cz).sum()
    fac = 365.25 / 1e6
    lohi = {}
    slope = np.minimum(u.slope, .3)                                                  # erosion by arable area and slope
    ero = u.crop * (slope / slope.mean()) ** 1.0
    for k, lab in enumerate(("low", "central", "high")):
        t = {"no_plant": (pop * (1 - conn[lab]) * P_CAP[k] * DELIVERY_NOPLANT[k] * fac, pop * (1 - conn[lab]) * N_CAP[k] * DELIVERY_NOPLANT[k] * fac)}
        col = ("lo90", "value", "hi90")[k]
        for term, area in (("arable", "crop"), ("grass", "grass"), ("forest and other", "rest")):
            q = u.q_loc * u[area] / u.area_km2 * 31.5576
            t[term] = (q * K.loc[("tp", term + ", mg/l"), col], q * (K.loc[("no3n", term + ", mg/l"), col] + K.loc[("nh4n", term + ", mg/l"), col]))
        e = SED_KG_HA[k] * SED_P[k] * EVENT_SHARE * u.area_km2.sum() * 100 / 1e6
        t["erosion in high flow"] = (ero / ero.sum() * e, 0 * ero)
        lohi[lab] = t
    for n, c in (("no_plant", "no_plant"), ("arable", "arable"), ("grass", "grass"), ("forest and other", "forest_other"), ("erosion in high flow", "erosion")):
        o["p_" + c] = lohi["central"][n][0]
        if c != "erosion":
            o["n_" + c] = lohi["central"][n][1]
    o["p_total"], o["n_total"] = o.filter(like="p_").sum(axis=1), o.filter(like="n_").sum(axis=1)

    tot = []
    for n in ["reported discharges (treatment plants, industry)", "no_plant", "arable", "grass", "forest and other", "erosion in high flow"]:
        if n.startswith("rep"):
            x = {"p": (o.p_plants.sum() * .9, o.p_plants.sum(), o.p_plants.sum() * 1.2), "n": (o.n_plants.sum() * .9, o.n_plants.sum(), o.n_plants.sum() * 1.2)}
        else:
            x = {e: tuple(lohi[l][n][i].sum() for l in ("low", "central", "high")) for i, e in enumerate("pn")}
        tot.append((n.replace("no_plant", "people without a sewer"), *x["p"], *x["n"]))
    t = pd.DataFrame(tot, columns=["source", "p_low", "p_central", "p_high", "n_low", "n_central", "n_high"])
    t["p_share"], t["n_share"] = t.p_central / t.p_central.sum(), t.n_central / t.n_central.sum()
    t.round(3).to_csv(OUT / "sources_basin.csv", index=False)
    print(t.round(2).to_string())
    print("sum P", t.p_central.sum(), "N", t.n_central.sum(), "runoff m3/s", u.q_loc.sum())

    # load measured at the two closing profiles, 2020-2025: mean concentration x mean flow x (load / simple product) of 1999-2008
    cp = pd.read_csv(OUT / "closing_profiles_2020_2025.csv")
    cq_ = pd.read_csv(OUT / "cq_loads.csv")
    q = pd.read_parquet(ROOT / "data/interim/obs/q_daily.parquet")
    q.index = pd.to_datetime(q.index)
    rows = []
    for prof, sid in (("Lanžhot", "PMO_401"), ("Pohansko", "PMO_402")):
        for lab, ind in (("Celkový fosfor", "tp"), ("N-NO3", "no3n"), ("N-NH4", "nh4n")):
            h = cq_[(cq_.id == sid) & (cq_.ind == ind) & (cq_.period == "1999-2008")].iloc[0]
            f = h.load_t_yr / (h.mean_mg_l * h.q_mean_m3s * 31.5576)
            for rep, c in cp[(cp.profile == prof) & (cp.indicator == lab)].set_index("report")["mean"].items():
                y = int(rep[:4])
                qm = q.loc[str(y):str(y + 1), h.gauge_id].mean()
                rows.append((prof, ind, rep, c, qm, f, c * qm * 31.5576 * f))
            rows.append((prof, ind, "1999-2008", h.mean_mg_l, h.q_mean_m3s, f, h.load_t_yr))
    ld = pd.DataFrame(rows, columns=["profile", "ind", "period", "mean_mg_l", "q_m3s", "load_factor", "load_t_yr"])
    ld.round(2).to_csv(OUT / "loads_closing_profiles.csv", index=False)
    print(ld.pivot_table(index=["ind", "profile"], columns="period", values="load_t_yr").round(0).to_string())

    o = o.join(U[["tp_pred", "tp_sewage_share", "tp_pred_q330", "tp_sewage_share_q330", "no3n_pred", "nh4n_pred"]]).join(u[["pop"]])
    s = pd.read_parquet(OUT / "streams_2020_2025.parquet")
    s = s[(s.n == 1) & s.uid.notna() & (s.report == "2024-25")]
    s = s[[bool(alias(a) & alias(u.river[i])) for a, i in zip(s.stream, s.uid)]]
    for ind in ("tp", "no3n", "nh4n", "bod5"):
        o[f"{ind}_measured_2024_25"] = s[s.ind == ind].groupby("uid").mean_max.max()
    gw = pd.read_csv(OUT / "gw_objects.csv")
    o["gw_no3_mg_l_2021_25"] = gw.groupby("uid").no3_last5.mean()
    o["gw_objects"] = gw[gw.no3_last5.notna()].groupby("uid").size()
    o["alt_class"] = _unit_types()
    o.reset_index().rename(columns={"index": "uid"}).round(4).to_csv(OUT / "units_quality.csv", index=False)
    print(o.describe().round(3).T.to_string())


# ---------------------------------------------------------------- water temperature
# gauges whose water comes mostly from a large reservoir built or changed during the record (cold bottom outflow)
DAM = {"434000", "435000", "437000", "445000", "448000", "448900", "381000", "473000", "474000", "469500", "478000", "479000", "480500", "482000", "383000"}


def temperature() -> None:
    """Morning readings (to about 2010) and automatic gauges (from about 2004): yearly values, trends, warm days."""
    g = pd.read_parquet(ROOT / "data/model/gauges.parquet").set_index("id")
    m = pd.read_parquet(RAW / "parsed/temp_morning.parquet").rename(columns={"t": "morning"})
    a = pd.read_parquet(RAW / "parsed/temp_auto.parquet")
    a = a[(a.n >= 20) & a["mean"].between(-.5, 32) & (a["max"] < 34) & (a["max"] - a["min"] < 15)]
    # the automatic daily minimum stands for the morning reading; offset from days with both, basin median
    b = m.merge(a, on=["id", "date"])
    off = (b["min"] - b.morning)
    per = off.groupby(b.id).agg(["size", "median"])
    print("overlap", len(b), "days,", b.id.nunique(), "gauges; automatic minimum minus morning reading: median", round(off.median(), 2), "per gauge", per["median"].describe().round(2).to_dict())
    d = pd.concat([m.assign(src="morning"), a.rename(columns={"min": "morning"})[["id", "date", "morning"]].assign(src="auto")])
    d = d.sort_values("src").drop_duplicates(["id", "date"], keep="last")                  # manual reading first where both exist
    d["year"], d["mon"] = d.date.dt.year, d.date.dt.month
    mm = d.groupby(["id", "year", "mon"]).agg(t=("morning", "mean"), n=("morning", "size"), auto=("src", lambda x: (x == "auto").mean())).reset_index()
    mm = mm[mm.n >= 20]
    y = mm.groupby(["id", "year"]).agg(annual=("t", "mean"), months=("t", "size"), auto=("auto", "mean"))
    y.loc[y.months < 12, "annual"] = np.nan
    ja = mm[mm.mon.isin([7, 8])].groupby(["id", "year"]).t.agg(["mean", "size"])
    y["jul_aug"] = ja["mean"].where(ja["size"] == 2)
    a["year"] = a.date.dt.year
    w = a[a.date.dt.month.isin([6, 7, 8, 9])]
    k = w.groupby(["id", "year"]).agg(summer_days=("max", "size"), max_day=("max", "max"), days_mean_over_20=("mean", lambda x: (x > 20).sum()),
                                      days_max_over_215=("max", lambda x: (x > 21.5).sum()), days_max_over_25=("max", lambda x: (x > 25).sum()),
                                      days_max_over_28=("max", lambda x: (x > 28).sum()))
    y = y.join(k, how="outer").reset_index()
    y.round(2).to_csv(OUT / "temperature_yearly.csv", index=False)

    rows = []
    for i, h in y.groupby("id"):
        for name, lo, hi, need in (("1961-2010", 1961, 2010, 25), ("1961-2025", 1961, 2025, 25), ("1961-1990", 1961, 1990, 18), ("1981-2010", 1981, 2010, 18)):
            for v in ("annual", "jul_aug"):
                x = h[h.year.between(lo, hi)].dropna(subset=[v])
                if len(x) >= need:
                    s, l, u, p = _theil(x.year, x[v])
                    rows.append((i, name, v, len(x), int(x.year.min()), int(x.year.max()), x[v].mean(), s, l, u, p, (x.auto > .5).mean()))
    t = pd.DataFrame(rows, columns=["id", "period", "var", "years", "from", "to", "mean_C", "C_per_decade", "lo90", "hi90", "p", "share_auto_years"])
    t["name"], t["river"], t["uid"], t["area_km2"] = (t.id.map(g[c]) for c in ("name", "river", "uid", "area_km2"))
    t.round(3).to_csv(OUT / "temperature_trends.csv", index=False)
    # change of the July-August mean, manual morning readings 1961-1990 against the automatic daily minimum 2021-2025. The daily
    # minimum is never above the reading of 7 a.m., so the difference is a lower estimate.
    c = pd.DataFrame({"jul_aug_1961_1990": y[y.year.between(1961, 1990)].groupby("id").jul_aug.mean().where(y[y.year.between(1961, 1990)].groupby("id").jul_aug.count() >= 10),
                      "jul_aug_2021_2025": y[y.year.between(2021, 2025)].groupby("id").jul_aug.mean().where(y[y.year.between(2021, 2025)].groupby("id").jul_aug.count() >= 3)}).dropna()
    c["change_C"] = c.jul_aug_2021_2025 - c.jul_aug_1961_1990
    c["name"], c["river"], c["area_km2"] = (c.index.map(g[x]) for x in ("name", "river", "area_km2"))
    c["dam_upstream"] = c.index.str[-6:].isin(DAM)
    c.round(2).reset_index().to_csv(OUT / "temperature_change.csv", index=False)
    print(c.round(2).to_string())
    print("without dams", c[~c.dam_upstream].change_C.describe().round(2).to_dict())
    t = t[~t.id.str[-6:].isin(DAM)]
    print("share of automatic years by period", t.groupby("period").share_auto_years.mean().round(2).to_dict())
    s = t.groupby(["period", "var"]).agg(gauges=("id", "size"), median_C_per_decade=("C_per_decade", "median"), p25=("C_per_decade", lambda x: x.quantile(.25)),
                                         p75=("C_per_decade", lambda x: x.quantile(.75)), share_rising_sig=("p", lambda x: ((x < .1) & (t.loc[x.index, "C_per_decade"] > 0)).mean()))
    s.round(3).reset_index().to_csv(OUT / "temperature_summary.csv", index=False)
    print(s.round(2).to_string())
    # last five years: gauges against the type limits for the yearly maximum
    alt = _unit_types()
    n = y[y.year.between(2021, 2025) & (y.summer_days >= 90)].groupby("id").agg(years=("year", "size"), max_day=("max_day", "median"), jul_aug_morning=("jul_aug", "mean"),
        days20=("days_mean_over_20", "mean"), days215=("days_max_over_215", "mean"), days25=("days_max_over_25", "mean"), days28=("days_max_over_28", "mean")).reset_index()
    for c in ("name", "river", "uid", "area_km2", "lon", "lat"):
        n[c] = n.id.map(g[c])
    n["alt_class"] = n.uid.map(alt)
    n["type_limit"] = n.alt_class.map(TYPE_LIMITS.temp_max)
    n["over_type_limit"] = n.max_day > n.type_limit
    n["dam_upstream"] = n.id.str[-6:].isin(DAM)
    n.round(2).to_csv(OUT / "temperature_now.csv", index=False)
    print(n.round(1).drop(columns=["lon", "lat"]).to_string())


# ---------------------------------------------------------------- key figures
def key() -> None:
    """Few numbers for the health story, each with its source and kind (measured, derived)."""
    k = []
    c = pd.read_csv(OUT / "limits_decree_2020_2025.csv")
    v = pd.read_parquet(OUT / "streams_2020_2025.parquet")
    five = [r for r in sorted(c.report.unique()) if r >= "2020-21"]
    for ind in ("tp", "no3n", "nh4n", "bod5", "cod"):
        x = c[(c.ind == ind) & c.report.isin(five)]
        z = x[x.report == "2024-25"].iloc[0]
        k.append((f"{ind}: share of river profiles over the decree limit {NV[ind]} mg/l, 2024-25", z.share_profiles_over, "share", "measured", f"{int(z.profiles_over)} of {int(z.profiles)} profiles"))
        k.append((f"{ind}: the same, mean of five two-year windows 2020-21 to 2024-25", x.share_profiles_over.mean(), "share", "measured", f"range {x.share_profiles_over.min():.2f}-{x.share_profiles_over.max():.2f}"))
        k.append((f"{ind}: km of monitored streams over the limit, 2024-25", z.km_over, "km", "derived", f"of {z.km_streams:.0f} km of monitored streams"))
    h = v[(v.ind == "tp") & v.report.isin(five)].assign(o=lambda d: d.fail > 0).groupby(["part", "stream"]).o.agg(["mean", "size"])
    h = h[h["size"] >= 4]
    k.append(("tp: streams over the limit in every window since 2020-21", (h["mean"] == 1).mean(), "share", "measured", f"{len(h)} streams with 4-5 windows"))
    k.append(("tp: streams never over the limit since 2020-21", (h["mean"] == 0).mean(), "share", "measured", ""))
    t = pd.read_csv(OUT / "limits_type.csv")
    for ind in ("tp", "no3n", "nh4n", "bod5"):
        z = t[(t.ind == ind) & t.data.str.startswith("2024-25")].iloc[0]
        k.append((f"{ind}: share of streams over the limit of good state by type, 2024-25", z.share_over_type_limit, "share", "derived", "worst profile of the stream; median estimated from the mean"))
    z = t[(t.ind == "o2sat")].iloc[0]
    k.append(("oxygen: share of stations whose yearly minimum saturation is under the type limit, 2004-2008 (no open data later)", z.share_over_type_limit, "share", "measured", f"{int(z.sites)} stations"))
    n = pd.read_csv(OUT / "temperature_now.csv")
    n = n[n.years >= 3]
    k.append(("temperature: gauges whose yearly maximum is over the type limit, 2021-2025", n.over_type_limit.mean(), "share", "measured", f"{int(n.over_type_limit.sum())} of {len(n)} gauges"))
    lo = n[(n.area_km2 > 1000) & ~n.dam_upstream]
    k.append(("temperature: days a year with a daily mean over 20 degrees, large rivers, 2021-2025", lo.days20.mean(), "days", "measured", f"{len(lo)} gauges over 1000 km2, not below dams"))
    ch = pd.read_csv(OUT / "temperature_change.csv")
    ch = ch[~ch.dam_upstream]
    k.append(("temperature: July-August morning, 2021-2025 minus 1961-1990", ch.change_C.mean(), "C", "derived", f"{len(ch)} gauges, {ch.change_C.min():.1f}-{ch.change_C.max():.1f}; lower estimate"))
    # drought and phosphorus: share of profiles over the limit against the flow of the two years
    d = pd.read_csv(OUT / "decree_compliance_2014_2025.csv")
    q = pd.read_parquet(ROOT / "data/interim/obs/q_daily.parquet")
    q.index = pd.to_datetime(q.index)
    q = q["0-203-1-421500"] + q["0-203-1-480500"]
    f = q.groupby(q.index.year).mean()
    rows = []
    for ind, g in d.groupby("ind"):
        s = g.groupby("report_year")[["profiles", "profiles_ok"]].sum()
        over = 1 - s.profiles_ok / s.profiles
        flow = pd.Series({y: (f[y] + f[y - 1]) / 2 for y in over.index})
        rows += [(ind, y, over[y], flow[y]) for y in over.index]
        if ind in ("tp", "nh4n", "no3n"):
            k.append((f"{ind}: correlation of the share of profiles over the limit with the flow of the same two years, 2014-2025", over.corr(flow, method="spearman"), "Spearman r", "derived", f"{len(over)} windows"))
    pd.DataFrame(rows, columns=["ind", "report_year", "share_profiles_over", "flow_two_years_m3s"]).round(3).to_csv(OUT / "limits_and_flow.csv", index=False)
    u = pd.read_csv(OUT / "units_quality.csv")
    k.append(("tp: share of the concentration in streams that comes from people, mean over units, mean flow", u.tp_sewage_share.mean(), "share", "derived", "stream regression"))
    k.append(("tp: the same at the flow exceeded on 330 days a year", u.tp_sewage_share_q330.mean(), "share", "derived", "stream regression, modelled flow"))
    land = u.tp_pred * (1 - u.tp_sewage_share)
    k.append(("tp: units whose predicted concentration is over the limit of good state by type", (u.tp_pred > u.alt_class.map(TYPE_LIMITS.tp)).mean(), "share", "derived", "typical error of a prediction: factor 2"))
    k.append(("tp: units still over it with no phosphorus from people at all", (land > u.alt_class.map(TYPE_LIMITS.tp)).mean(), "share", "derived", "typical error of a prediction: factor 2"))
    k.append(("tp: units over the decree limit 0.15 mg/l, predicted", (u.tp_pred > .15).mean(), "share", "derived", ""))
    k.append(("tp: units over 0.15 mg/l with no phosphorus from people", (land > .15).mean(), "share", "derived", ""))
    k = pd.DataFrame(k, columns=["figure", "value", "unit", "kind", "note"])
    k["value"] = k.value.astype(float).round(3)
    k.to_csv(OUT / "key_figures.csv", index=False)
    print(k.to_string())



if __name__ == "__main__":
    for step in sys.argv[1:]:
        globals()[step]()
