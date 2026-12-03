"""LamaH-CE (Klingler et al. 2021, ESSD) daily package: download, selective extract, parse.

Usage:  python -m voda.download.lamah [download] [extract] [parse]   (default: all)

Source: Zenodo record 5153305 (concept DOI 10.5281/zenodo.4525244), CC-BY-4.0.
Only the DAILY tarball (2_LamaH-CE_daily.tar.gz, 1.48 GB) is fetched; it is kept.

extract: pulls from the tarball (streamed, no shell `tar`) only
  * all attribute tables, info/readme files, all shapefiles (gauges, catchments A/B/C,
    stream network)
  * per-gauge daily runoff (D_gauges/2_timeseries/daily) and catchment-mean daily
    ERA5-Land forcings (A_basins_total_upstrm, B_basins_intermediate_all,
    C_basins_intermediate_lowimp /2_timeseries/daily) for gauges inside the region bbox
    (lon 14.7-18.7, lat 48.2-50.4).
parse: writes data/interim/foreign/lamah_{stations,q_daily,forcing_daily}.parquet
  and data/raw/lamah/thaya_march_gauges.csv (gauges in the Thaya/March system).
Downloaded files are untrusted data; this module only reads them as text/CSV/shapefile.
"""
from __future__ import annotations

import hashlib
import io
import re
import sys
import tarfile
from pathlib import Path

from ._http import fetch

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "lamah"
OUT = ROOT / "data" / "interim" / "foreign"
URL = "https://zenodo.org/api/records/5153305/files/2_LamaH-CE_daily.tar.gz/content"
MD5 = "69fd2733e969513403f923ecc5eaa3dc"
TARBALL = RAW / "2_LamaH-CE_daily.tar.gz"
EXTRACT = RAW / "extract"
BBOX = (14.7, 48.2, 18.7, 50.4)


def download():
    st = fetch(URL, TARBALL, timeout=600, retries=8, min_bytes=1_400_000_000)
    print("tarball", st)
    if st == "ok":
        h = hashlib.md5()
        with open(TARBALL, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 24), b""):
                h.update(chunk)
        print("md5", h.hexdigest(), "OK" if h.hexdigest() == MD5 else "MISMATCH (expected %s)" % MD5)


def _safe_target(name: str) -> Path | None:
    p = Path(name)
    if p.is_absolute() or ".." in p.parts:
        return None
    return EXTRACT / p


_TS = re.compile(r"(?:^|/)ID_(\d+)\.csv$")


def _wanted_ts(name: str, ids: set[int]) -> bool:
    m = _TS.search(name)
    return bool(m) and "daily" in name and int(m.group(1)) in ids


def _is_meta(name: str) -> bool:
    low = name.lower()
    if "/2_timeseries/" in low:
        return False
    return low.endswith((".csv", ".txt", ".pdf", ".shp", ".shx", ".dbf", ".prj", ".cpg", ".xml", ".md"))


def _gauge_ids_in_bbox() -> set[int]:
    import pandas as pd
    f = next(EXTRACT.rglob("D_gauges/1_attributes/Gauge_attributes.csv"))
    g = pd.read_csv(f, sep=";")
    lon, lat = g["lon"], g["lat"]
    m = (lon >= BBOX[0]) & (lon <= BBOX[2]) & (lat >= BBOX[1]) & (lat <= BBOX[3])
    return set(g.loc[m, "ID"].astype(int))


def _pass(select):
    n = 0
    with tarfile.open(TARBALL, "r|gz") as tf:
        for m in tf:
            if not m.isfile() or not select(m.name):
                continue
            t = _safe_target(m.name)
            if t is None:
                continue
            if t.exists() and t.stat().st_size == m.size:
                continue
            t.parent.mkdir(parents=True, exist_ok=True)
            with tf.extractfile(m) as src, open(t, "wb") as dst:
                dst.write(src.read())
            n += 1
    return n


def extract():
    EXTRACT.mkdir(parents=True, exist_ok=True)
    have_attr = list(EXTRACT.rglob("Gauge_attributes.csv"))
    if not have_attr:
        print("pass 1 (attributes, shapefiles):", _pass(_is_meta), "files")
    ids = _gauge_ids_in_bbox()
    print(len(ids), "gauges in bbox")
    print("pass 2 (timeseries):", _pass(lambda n: _wanted_ts(n, ids)), "files")


def _read_ts(f: Path):
    import pandas as pd
    d = pd.read_csv(f, sep=";")
    d["date"] = pd.to_datetime(dict(year=d.pop("YYYY"), month=d.pop("MM"), day=d.pop("DD")))
    for c in ("hh", "mm", "DOY"):
        d.pop(c) if c in d else None
    return d


def parse():
    import numpy as np
    import pandas as pd
    OUT.mkdir(parents=True, exist_ok=True)
    g = pd.read_csv(next(EXTRACT.rglob("D_gauges/1_attributes/Gauge_attributes.csv")), sep=";")
    ids = _gauge_ids_in_bbox()
    sel = g[g["ID"].isin(ids)].copy()
    # Thaya/March system: gauges on rivers draining to the March above Devin
    pat = re.compile(r"thaya|dyje|march|morava|pulkau|fugnitz|zaya|wei(ss|ß)enbach|weidenbach|russbach|rußbach|"
                     r"jihlava|svratka|ivančice|bečva|hornad|myjava|lainsitz|kamp", re.I)
    sel["thaya_march_name_match"] = sel["river"].astype(str).str.contains(pat) | sel["name"].astype(str).str.contains(pat)
    sel.to_csv(RAW / "gauges_in_bbox.csv", index=False)
    st = pd.DataFrame({
        "id": "lamah_" + sel["ID"].astype(str), "source": "LamaH-CE", "name": sel["name"], "river": sel["river"],
        "lon": sel["lon"], "lat": sel["lat"], "catchment_area_km2": sel["area_gov"].astype("float32"),
        "variable": "q_daily", "start": pd.to_datetime(sel["obsbeg_day"].astype(str), errors="coerce", format="%Y"),
        "end": pd.to_datetime(sel["obsend_day"].astype(str), errors="coerce", format="%Y"),
    })
    st.to_parquet(OUT / "lamah_stations.parquet", index=False)
    qs, fs = [], []
    for gid in sorted(ids):
        for f in EXTRACT.rglob(f"D_gauges/2_timeseries/daily/ID_{gid}.csv"):
            d = _read_ts(f)
            d = d[d["qobs"] >= 0] if "qobs" in d else d
            qs.append(pd.DataFrame({"station_id": f"lamah_{gid}", "date": d["date"], "value": d["qobs"].astype("float32")}))
        for basin in ("A_basins_total_upstrm", "B_basins_intermediate_all", "C_basins_intermediate_lowimp"):
            for f in EXTRACT.rglob(f"{basin}/2_timeseries/daily/ID_{gid}.csv"):
                d = _read_ts(f)
                d.insert(0, "basin_type", basin[0])
                d.insert(0, "station_id", f"lamah_{gid}")
                fs.append(d)
    if qs:
        q = pd.concat(qs, ignore_index=True)
        q.to_parquet(OUT / "lamah_q_daily.parquet", index=False)
        print("lamah q rows", len(q), q.station_id.nunique(), "gauges")
    if fs:
        fo = pd.concat(fs, ignore_index=True)
        for c in fo.columns:
            if c not in ("station_id", "basin_type", "date"):
                fo[c] = fo[c].astype("float32")
        fo["basin_type"] = fo["basin_type"].astype("category")
        fo.to_parquet(OUT / "lamah_forcing_daily.parquet", index=False)
        print("lamah forcing rows", len(fo))


def main(argv):
    steps = argv or ["download", "extract", "parse"]
    for s in steps:
        {"download": download, "extract": extract, "parse": parse}[s]()


if __name__ == "__main__":
    main(sys.argv[1:])
