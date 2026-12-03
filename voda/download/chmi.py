"""ČHMÚ open data (opendata.chmi.cz): hydrology, groundwater, climate, GIS layers.

Usage:  python -m voda.download.chmi [group ...]
Groups: meta gis hydro natural gw climate char products hourly yearbooks  (default: all but hourly)

Everything is written under data/raw/chmi/ mirroring the server tree.
Selection: surface stations whose hydrological order number (HLGP4) starts with
"4-" (Morava, Dyje and the Czech tributaries of the Váh); groundwater objects and
climate stations inside the bounding box of the basin plus a buffer.
"""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

from ._http import fetch, fetch_many, get, listdir

BASE = "https://opendata.chmi.cz"
RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "chmi"

# basin bounding box (lon_min, lat_min, lon_max, lat_max), CZ part of Morava+Dyje
BBOX = (14.95, 48.55, 18.60, 50.30)
CLIM_BUF = 0.35  # degrees, so that interpolation has neighbours across the divide

H = f"{BASE}/hydrology"
C = f"{BASE}/meteorology/climate/historical_csv"


def _mirror(url: str) -> Path:
    return RAW / url.replace(BASE + "/", "")


def _dl_dir(url: str, keep=lambda n: True, label="", workers=12):
    names = [n for n in listdir(url) if not n.endswith("/") and keep(n)]
    jobs = [(url + n, _mirror(url + n)) for n in names]
    return fetch_many(jobs, workers=workers, label=label or url[len(BASE):])


def _table(path: Path):
    d = json.loads(path.read_text())["data"]["data"]
    hdr = d["header"].split(",")
    return [dict(zip(hdr, r)) for r in d["values"]]


def meta():
    for sub in ("historical/metadata/", "groundwater/historical/metadata/", "read_me/",
                "characteristic/metadata/hydrological_characteristic/",
                "characteristic/metadata/annual_peakflow/",
                "characteristic/metadata/discharge_rating_curve/",
                "recent/metadata/", "now/metadata/"):
        try:
            _dl_dir(f"{H}/{sub}", label=sub)
        except Exception as e:  # noqa: BLE001
            print("skip", sub, e)
    fetch(f"{H}/hydrologicka_data_now_a_recent_popis.pdf", _mirror(f"{H}/hydrologicka_data_now_a_recent_popis.pdf"))
    _dl_dir(f"{C}/metadata/", label="clim-meta")
    fetch(f"{BASE}/meteorology/climate/Klimatologicka_data_popis.pdf",
          _mirror(f"{BASE}/meteorology/climate/Klimatologicka_data_popis.pdf"))


def gis():
    _dl_dir(f"{H}/product/data/gis_layer/", label="gis", workers=3)
    _dl_dir(f"{H}/product/metadata/gis_layer/", label="gis-meta")


def surface_ids() -> set[str]:
    p = _mirror(f"{H}/historical/metadata/meta1.json")
    if not p.exists():
        meta()
    return {r["objID"] for r in _table(p) if (r.get("HLGP4") or "").startswith("4-")}


def _in_bbox(lon, lat, buf=0.0):
    return BBOX[0] - buf <= lon <= BBOX[2] + buf and BBOX[1] - buf <= lat <= BBOX[3] + buf


def gw_ids() -> set[str]:
    p = _mirror(f"{H}/groundwater/historical/metadata/meta1.json")
    if not p.exists():
        meta()
    return {r["objID"] for r in _table(p) if _in_bbox(float(r["GEOGR2"]), float(r["GEOGR1"]), 0.05)}


def clim_ids() -> set[str]:
    p = _mirror(f"{C}/metadata/meta1.csv")
    if not p.exists():
        meta()
    ids = set()
    for r in csv.DictReader(io.StringIO(p.read_text(encoding="utf-8"))):
        try:
            if _in_bbox(float(r["GEOGR1"]), float(r["GEOGR2"]), CLIM_BUF):
                ids.add(r["WSI"])
        except (ValueError, KeyError):
            pass
    return ids


def _station_of(name: str) -> str:  # H_0-203-1-421500_DQ_2024.json -> 0-203-1-421500
    return name.split("_")[1]


def hydro(folders=("daily", "monthly", "monthly_max")):
    ids = surface_ids()
    print("surface stations:", len(ids))
    for f in folders:
        _dl_dir(f"{H}/historical/data/{f}/", keep=lambda n: _station_of(n) in ids, label=f, workers=16)


def natural():
    hydro(("natural",))


def hourly():
    hydro(("hourly", "morning_water_level", "flowmeter"))


def gw():
    ids = gw_ids()
    print("groundwater objects:", len(ids))
    _dl_dir(f"{H}/groundwater/historical/data/", keep=lambda n: _station_of(n) in ids, label="gw", workers=16)
    _dl_dir(f"{H}/groundwater/characteristic/data/",
            keep=lambda n: n.replace("GCHAR_", "").replace(".json", "") in ids, label="gw-char")
    try:
        _dl_dir(f"{H}/groundwater/characteristic/metadata/", label="gw-char-meta")
    except Exception as e:  # noqa: BLE001
        print(e)


def char():
    ids = surface_ids()
    for sub in ("hydrological_characteristic", "annual_peakflow"):
        url = f"{H}/characteristic/data/{sub}/"
        _dl_dir(url, keep=lambda n: any(i in n for i in ids), label=sub)
    _dl_dir(f"{H}/product/data/characteristic/", label="waterbody-Qa")
    _dl_dir(f"{H}/product/metadata/characteristic/", label="waterbody-Qa-meta")


def products():
    _dl_dir(f"{H}/product/data/report/", label="report")
    _dl_dir(f"{H}/product/metadata/report/", label="report-meta")
    _dl_dir(f"{H}/product/data/groundwater/", label="gw-product")
    _dl_dir(f"{H}/product/metadata/groundwater/", label="gw-product-meta")
    for sub in ("precipitation", "temperature"):
        _dl_dir(f"{BASE}/meteorology/products/regional_averages/{sub}/", label=f"regavg-{sub}")
    fetch(f"{BASE}/meteorology/products/regional_averages/List_of_regions.csv",
          _mirror(f"{BASE}/meteorology/products/regional_averages/List_of_regions.csv"))


def yearbooks():
    _dl_dir(f"{H}/product/data/hydrological_yearbook/", label="yearbooks", workers=4)


CLIM_FOLDERS = ("precipitation", "temperature", "snow", "humidity", "wind", "sunshine", "radiation",
                "evaporation", "air_pressure")
SKIP_ELEMENTS = ("API30", "TPM", "TMInoc")


def climate():
    ids = clim_ids()
    print("climate stations in bbox:", len(ids))

    def keep(n):  # dly-0-20000-0-11723-SRA.csv
        core = n[len("dly-"):-len(".csv")]
        wsi, el = core.rsplit("-", 1)
        return wsi in ids and el not in SKIP_ELEMENTS

    for f in CLIM_FOLDERS:
        _dl_dir(f"{C}/data/daily/{f}/", keep=keep, label=f"clim-{f}", workers=12)


GROUPS = dict(meta=meta, gis=gis, hydro=hydro, natural=natural, gw=gw, climate=climate, char=char,
              products=products, hourly=hourly, yearbooks=yearbooks)

if __name__ == "__main__":
    todo = sys.argv[1:] or ["meta", "gis", "hydro", "natural", "char", "products", "gw", "climate", "yearbooks"]
    for g in todo:
        print(f"=== {g} ===", flush=True)
        GROUPS[g]()
