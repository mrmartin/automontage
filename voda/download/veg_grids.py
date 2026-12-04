"""Gridded vegetation (LAI / NDVI), forest-loss and land-cover history for the Morava + Dyje basin.

Usage:  python -m voda.download.veg_grids [step ...]
Steps (default: all, in this order):
    lai4g      GIMMS LAI4g V1.2 (AVHRR 1982-2003 + MODIS-consolidated 2004-2020), 1/12 deg, half-monthly
    lai4g_avhrr  GIMMS LAI4g V1.2 AVHRR-only version 1982-2015 (no MODIS consolidation), for splice checks
    pkundvi    PKU GIMMS NDVI V1.2 (AVHRR 1982-2003 + MODIS-consolidated 2004-2022), 1/12 deg, half-monthly
    noaacdr    NOAA CDR AVHRR (1981-2013) / VIIRS (2014-) LAI + QA, 0.05 deg daily (AWS open data, HTTP range reads)
    globmap    GLOBMAP LAI V3 (AVHRR 1981-2000, MODIS 2001-2023), 8 km, half-monthly / 8-day
    muses      MUSES (GLASS-algorithm) MODIS LAI, 1 km sinusoidal, monthly 2000-2019
    gfc        Hansen/UMD Global Forest Change -> 0.01 deg (~1 km) tree cover 2000 + annual loss fractions
    hilda      HILDA+ v2b land use/cover 1960-2020, 0.01 deg, annual (Zenodo harmonised product)
    clc        CORINE Land Cover accounting layers 2000/2006/2012/2018, 100 m EPSG:3035 (LAMASUS redistribution)
    forest_stats  Czech forest statistics parsed from the MZe annual forest reports (Zelená zpráva) -> forest_stats.csv
    summary    sanity tables (box means by decade, forest loss shares) -> data/veg/summary_*.csv

Layout
    data/raw/veg/<source>/      raw downloads (git-ignored); global archives are deleted once the box is cut
    data/veg/*.nc|*.tif|*.csv   cropped products (BOX below), NetCDF4 zlib, CF-style coordinates

External tools: `unar` (RAR archives of GLOBMAP and MUSES) and `pdftotext` (poppler; forest reports).
All downloads use the generic User-Agent of voda.download._http.  Downloaded files are parsed as data
only (GeoTIFF/NetCDF/HDF4 bytes, never executed).  Only public, anonymous sources are used.
"""
from __future__ import annotations

import calendar
import io
import datetime as dt
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from ._http import UA, fetch, get, session

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "veg"
OUT = ROOT / "data" / "veg"
BOX = (14.4, 47.8, 18.7, 50.5)  # lon_min, lat_min, lon_max, lat_max (WGS84)
TODAY = dt.date.today().isoformat()
ZEN = "https://zenodo.org/api/records/{rec}/files/{name}/content"
UA_STR = UA["User-Agent"]

GDAL_ENV = dict(
    GDAL_HTTP_USERAGENT=UA_STR,
    GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
    CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,/content",
    GDAL_HTTP_MAX_RETRY="5",
    GDAL_HTTP_RETRY_DELAY="5",
    GDAL_CACHEMAX=512,
    GDAL_NUM_THREADS="2",
)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# --------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------
def box_window(transform, box=BOX):
    """Row/col slice of all pixels of a north-up regular grid that overlap the box."""
    x0, dx, y0, dy = transform.c, transform.a, transform.f, transform.e
    c0 = int(math.floor((box[0] - x0) / dx + 1e-3))
    c1 = int(math.ceil((box[2] - x0) / dx - 1e-3))
    r0 = int(math.floor((y0 - box[3]) / -dy + 1e-3))
    r1 = int(math.ceil((y0 - box[1]) / -dy - 1e-3))
    lon = x0 + (np.arange(c0, c1) + 0.5) * dx
    lat = y0 + (np.arange(r0, r1) + 0.5) * dy
    return slice(r0, r1), slice(c0, c1), lat, lon


def zen_files(rec: str) -> dict:
    r = get(f"https://zenodo.org/api/records/{rec}")
    r.raise_for_status()
    d = r.json()
    return {f["key"]: f["size"] for f in d["files"]}, d["metadata"]


def fetch_checked(url: str, dest: Path, size: int | None = None) -> Path:
    if dest.exists() and size and dest.stat().st_size != size:
        dest.unlink()
    st = fetch(url, dest, timeout=600, min_bytes=1)
    log("  fetch", dest.name, st)
    if st.startswith("fail"):
        raise RuntimeError(f"{url}: {st}")
    if size and dest.stat().st_size != size:
        dest.unlink()
        raise RuntimeError(f"{url}: size mismatch")
    return dest


def half_month_bounds(y: int, m: int, h: int):
    nd = calendar.monthrange(y, m)[1]
    a = dt.datetime(y, m, 1) if h == 1 else dt.datetime(y, m, 16)
    b = dt.datetime(y, m, 16) if h == 1 else dt.datetime(y, m, nd) + dt.timedelta(days=1)
    return a, b


def write_nc(path: Path, data_vars: dict, coords: dict, gattrs: dict, dims_time="time"):
    """data_vars: name -> (dims, array, attrs, encoding).  Writes atomically, zlib level 5."""
    import xarray as xr

    ds = xr.Dataset(
        {k: (v[0], v[1], v[2]) for k, v in data_vars.items()},
        coords={k: (v[0], v[1], v[2]) for k, v in coords.items()},
        attrs=gattrs,
    )
    enc = {}
    for k, v in data_vars.items():
        e = dict(zlib=True, complevel=5, shuffle=True)
        e.update(v[3] or {})
        enc[k] = e
    for k in coords:
        if k == "time":
            enc[k] = dict(units="days since 1970-01-01", calendar="proleptic_gregorian", dtype="float64")
        elif k == "time_bnds":
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".nc.part")
    ds.to_netcdf(tmp, encoding=enc, engine="netcdf4", format="NETCDF4")
    os.replace(tmp, path)
    log("  wrote", path.relative_to(ROOT), f"{path.stat().st_size / 2**20:.1f} MB")


def latlon_coords(lat, lon):
    return {
        "lat": (("lat",), np.round(lat, 6), dict(standard_name="latitude", units="degrees_north", axis="Y")),
        "lon": (("lon",), np.round(lon, 6), dict(standard_name="longitude", units="degrees_east", axis="X")),
    }


def time_coords(t0, t1):
    """Centre time + bounds (CF)."""
    t0 = np.array(t0, dtype="datetime64[s]")
    t1 = np.array(t1, dtype="datetime64[s]")
    tc = t0 + (t1 - t0) / 2
    return {
        "time": (("time",), tc, dict(standard_name="time", axis="T", bounds="time_bnds")),
        "time_bnds": (("time", "nv"), np.stack([t0, t1], 1), {}),
    }


def base_gattrs(**kw):
    g = dict(
        Conventions="CF-1.8",
        institution="voda (Morava/Dyje hydrological model) data preparation",
        history=f"{TODAY}: cropped to lon {BOX[0]}-{BOX[2]}E, lat {BOX[1]}-{BOX[3]}N by "
                f"python -m voda.download.veg_grids (pixels overlapping the box, native grid, no resampling)",
        geospatial_lon_min=BOX[0], geospatial_lon_max=BOX[2],
        geospatial_lat_min=BOX[1], geospatial_lat_max=BOX[3],
    )
    g.update(kw)
    return g


# --------------------------------------------------------------------------------------------
# 1. GIMMS LAI4g and PKU GIMMS NDVI (same structure: zip of global 1/12-degree GeoTIFFs,
#    band 1 = value*1000 (uint16, 65535 fill), band 2 = QC)
# --------------------------------------------------------------------------------------------
GIMMS = {
    "lai4g": dict(
        rec="8281930",
        zips=[f"GIMMS_LAI4g_AVHRR_MODIS_consolidated_{a}_{b}.zip"
              for a, b in [(1982, 1990), (1991, 2000), (2001, 2010), (2011, 2020)]],
        rx=r"GIMMS_LAI4g_V1\.2_(\d{4})(\d{2})(\d{2})\.tif$",
        var="LAI", out="lai_gimms4g.nc", vmax=7000,
        attrs=dict(long_name="leaf area index (one-sided green leaf area per unit ground area)",
                   standard_name="leaf_area_index", units="m2 m-2"),
        qc_desc=("QC 1982-2003 (two digits): first digit = consolidation method "
                 "(1 random forest, 2-4 linear functions, 5 difference matching), second digit = QC of "
                 "GIMMS LAI before consolidation (0 good, 1 spline interpolation, 2 possible snow/cloud). "
                 "The product readme states QC coverage 1982-2003; the files nevertheless carry codes in "
                 "2004-2020 (MODIS-based values), which should not be interpreted as AVHRR quality. "
                 "-1 = no QC (fill 65535)."),
        gattrs=dict(
            title="GIMMS LAI4g V1.2 (AVHRR-MODIS consolidated), Morava/Dyje box",
            source="https://doi.org/10.5281/zenodo.8281930 (files GIMMS_LAI4g_AVHRR_MODIS_consolidated_*.zip)",
            product_version="V1.2 (2023-08-25)",
            references="Cao, S., Li, M., Zhu, Z., et al. (2023) Spatiotemporally consistent global dataset of "
                       "the GIMMS leaf area index (GIMMS LAI4g) from 1982 to 2020. Earth Syst. Sci. Data 15, "
                       "4877-4899, https://doi.org/10.5194/essd-15-4877-2023",
            license="CC-BY-4.0",
            time_coverage="1982-01 to 2020-12, half-monthly (days 1-15, 16-end)",
            sensor_note="1982-2003 AVHRR (GIMMS NDVI3g-based BPNN LAI, NOAA-7..NOAA-17 sequence); "
                        "2004-2020 reprocessed MODIS C6 LAI consolidated to the AVHRR record "
                        "(pixel-wise random-forest/linear matching)",
        ),
    ),
    "pkundvi": dict(
        rec="8253971",
        zips=[f"PKU_GIMMS_NDVI_AVHRR_MODIS_consolidated_{a}_{b}.zip"
              for a, b in [(1982, 1990), (1991, 2000), (2001, 2010), (2011, 2022)]],
        rx=r"PKU_GIMMS_NDVI_V1\.2_(\d{4})(\d{2})(\d{2})\.tif$",
        var="NDVI", out="ndvi_pkugimms.nc", vmax=1000,
        attrs=dict(long_name="normalized difference vegetation index", units="1"),
        qc_desc=("QC (three digits): 1st = consolidation method (1 random forest, 2-4 linear, 5 difference "
                 "matching, 9 n/a 2003-2022); 2nd = GIMMS NDVI QC before consolidation (0 good, 1 spline "
                 "interpolation, 2 possible snow/cloud, 9 n/a); 3rd = MODIS NDVI QC (0 good, 1 marginal, "
                 "2 snow/ice, 3 cloudy, 4 estimated from MODIS historic series, 9 n/a 1982-2002)."),
        gattrs=dict(
            title="PKU GIMMS NDVI V1.2 (AVHRR-MODIS consolidated), Morava/Dyje box",
            source="https://doi.org/10.5281/zenodo.8253971 (files PKU_GIMMS_NDVI_AVHRR_MODIS_consolidated_*.zip)",
            product_version="V1.2 (2023-08-17)",
            references="Li, M., Cao, S., Zhu, Z., et al. (2023) Spatiotemporally consistent global dataset of "
                       "the GIMMS Normalized Difference Vegetation Index (PKU GIMMS NDVI) from 1982 to 2022. "
                       "Earth Syst. Sci. Data 15, 4181-4203, https://doi.org/10.5194/essd-15-4181-2023",
            license="CC-BY-4.0",
            time_coverage="1982-01 to 2022-12, half-monthly (days 1-15, 16-end)",
            sensor_note="1982-2002 AVHRR GIMMS NDVI (Landsat-calibrated, NOAA-7..NOAA-16); 2003-2022 MODIS "
                        "NDVI (Terra/Aqua) consolidated to the AVHRR record",
        ),
    ),
}


GIMMS["lai4g_avhrr"] = dict(
    GIMMS["lai4g"],
    zips=[f"GIMMS_LAI4g_AVHRR_solely_{a}_{b}.zip" for a, b in [(1982, 1990), (1991, 2000), (2001, 2010),
                                                               (2011, 2015)]],
    out="lai_gimms4g_avhrronly.nc",
    rx=r"GIMMS_LAI4g\(AVHRR\)_V1\.2_(\d{4})(\d{2})(\d{2})\.tif$",
    qc_desc="QC inherited from GIMMS NDVI3g: 0 good quality, 1 spline interpolation, 2 possible snow/cloud cover.",
    gattrs=dict(GIMMS["lai4g"]["gattrs"],
                title="GIMMS LAI4g V1.2, AVHRR-only version (no MODIS consolidation), Morava/Dyje box",
                source="https://doi.org/10.5281/zenodo.8281930 (files GIMMS_LAI4g_AVHRR_solely_*.zip)",
                time_coverage="1982-01 to 2015-12, half-monthly (days 1-15, 16-end)",
                sensor_note="AVHRR only (GIMMS NDVI3g-based BPNN LAI), NOAA-7..NOAA-19; not consolidated with MODIS"),
)


def _gimms(key: str):
    import rasterio
    from rasterio.io import MemoryFile

    cfg = GIMMS[key]
    out = OUT / cfg["out"]
    if out.exists():
        log(key, "exists", out.name)
        return
    sizes, _ = zen_files(cfg["rec"])
    d = RAW / key
    cache = d / "box_cache"
    cache.mkdir(parents=True, exist_ok=True)
    for zn in cfg["zips"]:
        done = cache / (zn + ".npz")
        if done.exists():
            continue
        zp = fetch_checked(ZEN.format(rec=cfg["rec"], name=zn), d / zn, sizes.get(zn))
        vals, qcs, keys = [], [], []
        win = None
        with zipfile.ZipFile(zp) as z:
            for m in sorted(n for n in z.namelist() if re.search(cfg["rx"], n)):
                y, mo, h = map(int, re.search(cfg["rx"], m).groups())
                with MemoryFile(z.read(m)) as mf, mf.open() as s:
                    if win is None:
                        rs, cs, lat, lon = box_window(s.transform)
                        win = ((rs.start, rs.stop), (cs.start, cs.stop))
                    a = s.read(window=win)
                vals.append(a[0])
                qcs.append(a[1])
                keys.append((y, mo, h))
        np.savez_compressed(done, val=np.array(vals), qc=np.array(qcs), keys=np.array(keys), lat=lat, lon=lon)
        log(key, zn, "->", len(keys), "steps; deleting global zip")
        zp.unlink()
    # assemble
    V, Q, K = [], [], []
    for zn in cfg["zips"]:
        z = np.load(cache / (zn + ".npz"))
        V.append(z["val"]); Q.append(z["qc"]); K.append(z["keys"]); lat, lon = z["lat"], z["lon"]
    V = np.concatenate(V).astype("float32")
    Q = np.concatenate(Q).astype("int32")
    K = np.concatenate(K)
    o = np.lexsort((K[:, 2], K[:, 1], K[:, 0]))
    V, Q, K = V[o], Q[o], K[o]
    bad = (V == 65535) | (V > cfg["vmax"])
    V = np.where(bad, np.nan, V * 0.001).astype("float32")
    Q = np.where(Q == 65535, -1, Q).astype("int16")
    b = [half_month_bounds(*k) for k in K]
    attrs = dict(cfg["attrs"])
    attrs.update(valid_range_original="0-%d (x0.001)" % cfg["vmax"],
                 quality_handling="no pixels removed: product is gap-filled/consolidated; original fill 65535 "
                                  "(non-vegetated or missing) -> _FillValue; QC kept in variable 'QC'",
                 ancillary_variables="QC")
    data = {
        cfg["var"]: (("time", "lat", "lon"), V, attrs,
                     dict(dtype="int16", scale_factor=0.001, add_offset=0.0, _FillValue=-32768)),
        "QC": (("time", "lat", "lon"), Q, dict(long_name="quality control code of the source product",
                                                comment=cfg["qc_desc"], missing_value_meaning="-1 = no QC"),
               dict(dtype="int16", _FillValue=-32768)),
    }
    coords = {**time_coords([x[0] for x in b], [x[1] for x in b]), **latlon_coords(lat, lon)}
    g = base_gattrs(**cfg["gattrs"], spatial_resolution="1/12 degree (0.0833 deg), WGS84 lat/lon")
    write_nc(out, data, coords, g)


def lai4g():
    _gimms("lai4g")


def pkundvi():
    _gimms("pkundvi")


def lai4g_avhrr():
    _gimms("lai4g_avhrr")


# --------------------------------------------------------------------------------------------
# 2. NOAA CDR AVHRR/VIIRS LAI & FAPAR (AWS open data bucket, one global NetCDF4 per day,
#    chunks 1200x2400 -> remote HDF5 range reads fetch ~1/9 of each variable)
# --------------------------------------------------------------------------------------------
CDR_BUCKET = "https://noaa-cdr-leaf-area-index-fapar-pds.s3.amazonaws.com"


def _s3_list(bucket: str, prefix: str) -> list[tuple[str, int]]:
    out, token = [], None
    while True:
        url = f"{bucket}/?list-type=2&prefix={prefix}" + (f"&continuation-token={token}" if token else "")
        x = get(url).text
        out += [(k, int(s)) for k, s in re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", x)]
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", x)
        if not m:
            return out
        from urllib.parse import quote
        token = quote(m.group(1), safe="")


class _RangeFile(io.RawIOBase):
    """Read-only, seekable file over HTTP range requests (block cache), for h5py."""

    def __init__(self, url: str, bs: int = 512 * 1024):
        self.url, self.bs, self.pos, self.cache = url, bs, 0, {}
        r = session().head(url, timeout=60)
        r.raise_for_status()
        self.size = int(r.headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else (self.pos + off if whence == 1 else self.size + off)
        return self.pos

    def tell(self):
        return self.pos

    def _blk(self, i):
        if i not in self.cache:
            a = i * self.bs
            b = min(self.size, a + self.bs) - 1
            r = session().get(self.url, headers={"Range": f"bytes={a}-{b}"}, timeout=120)
            if r.status_code != 206:
                raise IOError(f"range read {r.status_code}")
            self.cache[i] = r.content
        return self.cache[i]

    def readinto(self, buf):
        n = min(len(buf), self.size - self.pos)
        if n <= 0:
            return 0
        out, p = bytearray(), self.pos
        while len(out) < n:
            i = p // self.bs
            o = p - i * self.bs
            d = self._blk(i)[o:o + n - len(out)]
            out += d
            p += len(d)
        buf[:n] = out
        self.pos = p
        return n


def _cdr_read(url: str):
    """LAI and QA of the box from one daily global CDR file (HDF5 chunk reads via HTTP ranges)."""
    import h5py

    err = None
    for i in range(5):
        try:
            with h5py.File(io.BufferedReader(_RangeFile(url), 1 << 16), "r") as h:
                lat = h["latitude"][:]
                lon = h["longitude"][:]
                r = np.where((lat - 0.025 < BOX[3]) & (lat + 0.025 > BOX[1]))[0]
                c = np.where((lon + 0.025 > BOX[0]) & (lon - 0.025 < BOX[2]))[0]
                rs, cs = slice(r[0], r[-1] + 1), slice(c[0], c[-1] + 1)
                return h["LAI"][0, rs, cs], h["QA"][0, rs, cs], lat[rs], lon[cs]
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 + 3 * i)
    raise RuntimeError(f"{url}: {err}")


def noaacdr(years=None):
    out = OUT / "lai_noaacdr.nc"
    if out.exists():
        log("noaacdr exists")
        return
    d = RAW / "noaacdr" / "box_cache"
    d.mkdir(parents=True, exist_ok=True)
    y_end = dt.date.today().year
    years = years or list(range(1981, y_end + 1))
    for y in years:
        done = d / f"{y}.npz"
        if done.exists() and y < y_end - 1:
            continue
        keys = [k for k, _ in _s3_list(CDR_BUCKET, f"data/{y}/") if k.endswith(".nc")]
        # one file per day expected; if several (reprocessing), keep the latest creation stamp
        byday = {}
        for k in sorted(keys):
            m = re.search(r"_(\d{8})_c(\d{14})\.nc$", k)
            if m:
                byday[m.group(1)] = k
        days = sorted(byday)
        if done.exists() and len(np.load(done)["days"]) == len(days):
            continue
        log("noaacdr", y, len(days), "days")
        with ThreadPoolExecutor(8) as ex:
            res = list(ex.map(lambda k: _cdr_read(f"{CDR_BUCKET}/{k}"), [byday[x] for x in days]))
        lat, lon = res[0][2], res[0][3]
        sats = [re.search(r"_(NOAA-\d+|S-NPP|NOAA-20|NOAA-21)_", byday[x]).group(1) for x in days]
        np.savez_compressed(done, lai=np.stack([r[0] for r in res]), qa=np.stack([r[1] for r in res]),
                            days=np.array(days), sats=np.array(sats),
                            files=np.array([byday[x] for x in days]), lat=lat, lon=lon)
    # assemble daily + monthly composites (FAPAR is not extracted: halves the decompression work)
    L, Q, D, S = [], [], [], []
    for f in sorted(d.glob("*.npz")):
        z = np.load(f)
        L.append(z["lai"]); Q.append(z["qa"]); D += list(z["days"]); S += list(z["sats"])
        lat, lon = z["lat"], z["lon"]
    L = np.concatenate(L); Q = np.concatenate(Q)
    # trim float32 edge effects: keep cells that overlap the box by more than 1e-4 degree
    kr = (lat - 0.025 < BOX[3] - 1e-4) & (lat + 0.025 > BOX[1] + 1e-4)
    kc = (lon + 0.025 > BOX[0] + 1e-4) & (lon - 0.025 < BOX[2] - 1e-4)
    L, Q, lat, lon = L[:, kr][:, :, kc], Q[:, kr][:, :, kc], lat[kr], lon[kc]
    t0 = np.array([np.datetime64(f"{x[:4]}-{x[4:6]}-{x[6:]}") for x in D]).astype("datetime64[s]")
    good = (Q & 3) == 0
    lai = np.where((L < 0) | (L > 7000), np.nan, L * 0.001).astype("float32")
    sat_names = sorted(set(S), key=lambda s: D[S.index(s)])
    sat_idx = np.array([sat_names.index(s) for s in S], "int8")
    # monthly composites of QA-OK observations
    ym = np.array([int(x[:6]) for x in D])
    months = np.unique(ym)
    ml = np.full((len(months),) + lai.shape[1:], np.nan, "float32")
    mn = np.zeros(ml.shape, "int16")
    for i, m in enumerate(months):
        s = ym == m
        g = good[s] & np.isfinite(lai[s])
        n = g.sum(0)
        with np.errstate(invalid="ignore"):
            ml[i] = np.where(n > 0, np.where(g, lai[s], 0).sum(0) / n, np.nan)
        mn[i] = n
    m0 = [dt.datetime(m // 100, m % 100, 1) for m in months]
    m1 = [dt.datetime(m // 100 + (m % 100 == 12), m % 100 % 12 + 1, 1) for m in months]
    qa_comment = ("QA bits (uint16), from the source file: bits 0-1 quality (0 OK, 1 input flagged cloudy, "
                  "2 invalid input, 3 output out of range); bits 2-5 associated class (QA & 60: 4 needleleaf "
                  "forest, 8 broadleaf forest, 12 shrublands, 16 grasslands/croplands/non-vegetated, 20 evergreen "
                  "broadleaf forest, 24 water); bit 6 BRDF corrected (64 = yes); bits 7-8 domain test (0 in "
                  "domain, 128 not in domain, 256 not tested water/cloud).")
    g = base_gattrs(
        title="NOAA Climate Data Record of AVHRR (1981-2013) and VIIRS (2014-) Leaf Area Index, Morava/Dyje box",
        source=f"{CDR_BUCKET}/data/<year>/ (NOAA Open Data Dissemination on AWS; anonymous HTTP range reads). "
               "Product pages: AVHRR LAI/FAPAR CDR v5 https://doi.org/10.7289/V5TT4P69 ; VIIRS LAI/FAPAR CDR v1 "
               "(NCEI)",
        product_version="AVHRR-Land v005 (AVH15C1, NOAA-7..NOAA-19) to 2013; VIIRS-Land v001 (NPP15C1 S-NPP, "
                        "then JP115C1 NOAA-20) from 2014 - see variable 'satellite'",
        references="Claverie, M., Matthews, J.L., Vermote, E.F., Justice, C.O. (2016) A 30+ year AVHRR LAI and "
                   "FAPAR climate data record: algorithm description and validation. Remote Sens. 8, 263. "
                   "Vermote, E. and NOAA CDR Program (2019): NOAA CDR of AVHRR LAI and FAPAR, Version 5, "
                   "NOAA NCEI, https://doi.org/10.7289/V5TT4P69",
        license="NOAA CDR open data, no restrictions (US Government work); cite as requested by NOAA NCEI",
        time_coverage=f"{D[0]} to {D[-1]}, daily; monthly composites in lai_noaacdr_monthly.nc",
        spatial_resolution="0.05 degree, WGS84 lat/lon",
        satellites=", ".join(f"{i}={s}" for i, s in enumerate(sat_names)),
    )
    coords = {**time_coords(t0, t0 + np.timedelta64(1, "D")), **latlon_coords(lat, lon)}
    data = {
        "LAI": (("time", "lat", "lon"), lai,
                dict(long_name="leaf area index, daily, all retrievals (not QA-filtered)",
                     standard_name="leaf_area_index", units="m2 m-2", ancillary_variables="QA",
                     quality_handling="only fill (-100) and values outside 0-7000 (x0.001) removed; use QA bits "
                                      "0-1 == 0 for clear-sky retrievals (as in lai_noaacdr_monthly.nc)"),
                dict(dtype="int16", scale_factor=0.001, add_offset=0.0, _FillValue=-100)),
        "QA": (("time", "lat", "lon"), Q.astype("uint16"), dict(long_name="QA bit field", comment=qa_comment), {}),
        "satellite": (("time",), sat_idx, dict(long_name="satellite index", flag_values=np.arange(len(sat_names),
                      dtype="int8"), flag_meanings=" ".join(sat_names)), {}),
    }
    write_nc(out, data, coords, g)
    coords = {**time_coords(m0, m1), **latlon_coords(lat, lon)}
    data = {
        "LAI": (("time", "lat", "lon"), ml,
                dict(long_name="monthly mean leaf area index of QA-OK days", standard_name="leaf_area_index",
                     units="m2 m-2", quality_handling="mean over days with QA bits 0-1 == 0 (not cloudy, valid "
                     "input, output in range) and LAI in 0-7; NaN where no such day", cell_methods="time: mean"),
                dict(dtype="int16", scale_factor=0.001, add_offset=0.0, _FillValue=-100)),
        "n_obs": (("time", "lat", "lon"), mn, dict(long_name="number of QA-OK daily LAI retrievals in month",
                                                    units="1"), {}),
    }
    g = dict(g, title=g["title"] + " (monthly composites of QA-OK days)")
    write_nc(OUT / "lai_noaacdr_monthly.nc", data, coords, g)


# --------------------------------------------------------------------------------------------
# 3. GLOBMAP LAI V3 (Zenodo 12698637, RAR archives of GeoTIFFs)
# --------------------------------------------------------------------------------------------
GLOBMAP_REC = "12698637"
GLOBMAP_RARS = ["1981-1990_TIFF.rar", "1991-2000_TIFF.rar", "2001-2005_TIFF.rar", "2006-2010_TIFF.rar",
                "2011-2015_TIFF.rar", "2016-2020_TIFF.rar", "2021-2023_TIFF.rar"]


def _unar(rar: Path, dest: Path, tolerate=False) -> set[str]:
    """Unpack a RAR archive with unar; returns the base names of members unar reported as failed."""
    if not shutil.which("unar"):
        raise RuntimeError("needs the 'unar' tool to unpack RAR archives (apt-get install unar)")
    dest.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(["unar", "-q", "-f", "-D", "-o", str(dest), str(rar)], capture_output=True, text=True)
    failed = {Path(m).name for m in re.findall(r"^\s*(\S+)\s+\(\d+ B\)\.\.\. Failed!", p.stdout + p.stderr, re.M)}
    if p.returncode != 0 and not (tolerate and failed):
        raise RuntimeError(f"unar failed on {rar.name}: {(p.stdout + p.stderr)[-500:]}")
    return failed


def globmap():
    import rasterio

    out = OUT / "lai_globmap.nc"
    if out.exists():
        log("globmap exists")
        return
    sizes, _ = zen_files(GLOBMAP_REC)
    d = RAW / "globmap"
    cache = d / "box_cache"
    cache.mkdir(parents=True, exist_ok=True)
    for rn in GLOBMAP_RARS:
        done = cache / (rn + ".npz")
        if done.exists():
            continue
        rp = fetch_checked(ZEN.format(rec=GLOBMAP_REC, name=rn), d / rn, sizes.get(rn))
        x = d / "x"
        shutil.rmtree(x, ignore_errors=True)
        # unar 1.10 cannot fully decode some members of these RAR5 archives ("Attempted to read more data
        # than was available"); the output it writes before failing is the correct leading part of the
        # file.  The GeoTIFFs are uncompressed, row-major int16 starting at byte 8 with the IFD at the end,
        # so the box rows can be recovered from a truncated member if they lie before the truncation.
        # This layout is verified on every intact member (raw read == GDAL read), and each recovered member
        # must reproduce the zero (sea) mask of the reference member over all decoded rows.
        failed = _unar(rp, x, tolerate=True)
        files = sorted(x.rglob("*.tif"))
        ref = next(f for f in files if f.name not in failed)
        with rasterio.open(ref) as s:
            rs, cs, lat, lon = box_window(s.transform)
            W, H = s.width, s.height
            full_size = ref.stat().st_size
            refimg = s.read(1)
            prof = dict(crs=str(s.crs), transform=tuple(s.transform)[:6], dtype=s.dtypes[0], nodata=s.nodata,
                        scale=s.scales[0], tags=str(s.tags()), width=W, height=H)
        assert prof["dtype"] == "int16"

        def raw_rows(path, nrows=None):
            b = path.read_bytes()
            n = (len(b) - 8) // (W * 2) if nrows is None else nrows
            n = min(n, H)
            return np.frombuffer(b[8:8 + n * W * 2], "<i2").reshape(n, W)

        assert (raw_rows(ref, H) == refimg).all(), "unexpected GeoTIFF layout"
        # pass 1: intact members (GDAL read, cross-checked against the raw layout) and the zero masks
        always0 = np.ones((H, W), bool)
        never0 = np.ones((H, W), bool)
        neg_codes = set()  # negative flag values present in intact members (-100, -20 in V3)
        got = {}
        for f in files:
            if f.name in failed:
                continue
            if f.stat().st_size != full_size:
                raise RuntimeError(f"size mismatch {f.name}")
            with rasterio.open(f) as s:
                img = s.read(1)
            assert (raw_rows(f)[rs, cs] == img[rs, cs]).all()
            always0 &= img == 0
            never0 &= img != 0
            neg_codes |= set(np.unique(img[img < 0]).tolist())
            got[f.name] = (img[rs, cs].copy(), False)
        # pass 2: members unar could only partly decode; accept the leading part only if it reproduces the
        # permanent zero (sea) and non-zero (vegetated land) pixels of the intact members of this archive
        for f in files:
            if f.name not in failed:
                continue
            r = raw_rows(f)
            n = r.shape[0]
            if n < rs.stop:
                log("globmap: truncated member does not cover the box, skipped:", f.name)
                continue
            a0 = (r[always0[:n]] == 0).mean()
            a1 = (r[never0[:n]] != 0).mean()
            if a0 < 0.999 or a1 < 0.995 or r.max() > 1000 or not set(np.unique(r[r < 0]).tolist()) <= neg_codes:
                log(f"globmap: recovered member fails mask check ({a0:.5f}, {a1:.5f}), skipped:", f.name)
                continue
            got[f.name] = (r[rs, cs].copy(), True)
        names = sorted(got)  # chronological (A<year><doy>)
        # pass 3: a recovered member must also agree with its nearest intact neighbours in time inside the box
        for i, n in enumerate(names):
            if not got[n][1]:
                continue
            prv = next((got[m][0] for m in names[i - 1::-1] if not got[m][1]), None) if i else None
            nxt = next((got[m][0] for m in names[i + 1:] if not got[m][1]), None)
            nb = [q for q in (prv, nxt) if q is not None]
            ref_box = np.mean(nb, 0)
            land = ref_box > 0
            c = np.corrcoef(got[n][0][land].astype(float), ref_box[land])[0, 1] if land.sum() > 10 else 1.0
            if not c >= 0.8:
                log(f"globmap: recovered member disagrees with neighbours (r={c:.3f}), skipped:", n)
                del got[n]
        names = sorted(got)
        vals = [got[n][0] for n in names]
        recovered = [got[n][1] for n in names]
        np.savez_compressed(done, val=np.array(vals), names=np.array(names), lat=lat, lon=lon,
                            recovered=np.array(recovered), prof=np.array(str(prof)))
        log("globmap", rn, len(names), "files", names[0], names[-1], "recovered from truncated:",
            sum(recovered), "of", len(failed), "failed")
        shutil.rmtree(x)
    V, N, R = [], [], []
    for rn in GLOBMAP_RARS:
        z = np.load(cache / (rn + ".npz"))
        V.append(z["val"]); N += list(z["names"]); R += list(z["recovered"]); lat, lon = z["lat"], z["lon"]
    V = np.concatenate(V)
    t0, t1 = [], []
    for n in N:
        # GlobMapLAIV3.A<year><doy>: doy = first day of the compositing period; half-monthly (1st/16th of the
        # month) for the AVHRR years 1981-2000, 8-day MODIS periods from 2001
        m = re.search(r"\.A(\d{4})(\d{3})\.", n)
        y, k = int(m.group(1)), int(m.group(2))
        a = dt.datetime(y, 1, 1) + dt.timedelta(days=k - 1)
        if y <= 2000:
            if a.day not in (1, 16):
                raise ValueError(f"unexpected AVHRR-period start {n}")
            a, b = half_month_bounds(y, a.month, 1 if a.day == 1 else 2)
        else:
            b = min(a + dt.timedelta(days=8), dt.datetime(y + 1, 1, 1))
        t0.append(a); t1.append(b)
    o = np.argsort(np.array(t0, dtype="datetime64[s]"))
    V = V[o]; N = [N[i] for i in o]; R = [R[i] for i in o]; t0 = [t0[i] for i in o]; t1 = [t1[i] for i in o]
    lai = np.where((V < 0) | (V > 1000), np.nan, V * 0.01).astype("float32")
    coords = {**time_coords(t0, t1), **latlon_coords(lat, lon)}
    data = {
        "LAI": (("time", "lat", "lon"), lai,
                dict(long_name="leaf area index", standard_name="leaf_area_index", units="m2 m-2",
                     quality_handling="values outside 0-1000 (x0.01) set to fill (non-vegetated/water/missing); "
                                      "no QC layer in the TIFF distribution"),
                dict(dtype="int16", scale_factor=0.01, add_offset=0.0, _FillValue=-32768)),
        "source_file": (("time",), np.array(N, dtype=object), {}, {}),
        "recovered": (("time",), np.array(R, "int8"),
                      dict(long_name="1 = box rows recovered from a member that unar could only partly decode "
                                     "(verified: uncompressed layout, sea-mask agreement >= 0.999 with an intact "
                                     "member)", flag_values=np.array([0, 1], "int8"),
                           flag_meanings="intact recovered_leading_part"), {}),
    }
    g = base_gattrs(
        title="GLOBMAP global Leaf Area Index V3 (AVHRR 1981-2000, MODIS 2001-2023), Morava/Dyje box",
        source=f"https://doi.org/10.5281/zenodo.{GLOBMAP_REC} (files *_TIFF.rar)",
        product_version="3.0 (2024-07-09)",
        references="Liu, Y., Liu, R., Chen, J.M. (2012) Retrospective retrieval of long-term consistent global "
                   "leaf area index (1981-2011) from combined AVHRR and MODIS data. J. Geophys. Res. 117, G04003. "
                   "Liu, Y., Liu, R., Chen, J.M. (2024) GLOBMAP global Leaf Area Index since 1981, Zenodo, "
                   "https://doi.org/10.5281/zenodo.12698637",
        license="CC-BY-4.0",
        time_coverage="1981-07 to 2023-12; half-monthly (AVHRR, 1981-2000) then 8-day (MODIS, 2001-)",
        spatial_resolution="8 km (0.0727 deg) WGS84 lat/lon",
        sensor_note="AVHRR GIMMS NDVI-based LAI 1981-2000 calibrated to MODIS-era LAI via pixel-wise "
                    "SR-LAI relationships derived in the 2000-2006 overlap; MODIS (MOD09A1 C6 land surface "
                    "reflectance, GLOBCARBON algorithm) 2001-",
        unpacking_note="unar 1.10 could not fully decode some RAR5 members (truncated output). Box rows of such "
                       "members were used only when (1) the uncompressed row-major layout was verified on intact "
                       "members, (2) the decoded part reproduces the permanent zero/non-zero pixel masks of the "
                       "intact members of the archive (>= 99.9 % / 99.5 %), (3) the box correlates (r >= 0.8) "
                       "with the nearest intact time steps; see variable 'recovered'",
    )
    write_nc(out, data, coords, g)
    for rn in GLOBMAP_RARS:  # global archives are kept until the product is written, then removed
        (d / rn).unlink(missing_ok=True)


# --------------------------------------------------------------------------------------------
# 4. MUSES LAI 1 km monthly (MODIS, GLASS GRNN algorithm), sinusoidal tiles in RAR'd HDF4 files
# --------------------------------------------------------------------------------------------
MUSES_REC = {2000: "7892130", 2001: "7892048", 2002: "7890996", 2003: "7890450", 2004: "7890143",
             2005: "7889391", 2006: "7885495", 2007: "7885256", 2008: "7884975", 2009: "7884884",
             2010: "7884827", 2011: "7883480", 2012: "7883313", 2013: "7882580", 2014: "7882306",
             2015: "7882236", 2016: "7882206", 2017: "7880907", 2018: "7880588", 2019: "7880371"}
MODIS_TILES = ["H18V03", "H18V04", "H19V03", "H19V04"]
R_SIN = 6371007.181
T_SIN = 1111950.5196666666  # tile size (m)
PIX_1KM = T_SIN / 1200


def hdf4_single_sds(path: Path, strict: bool = True):
    """Minimal reader for HDF4 files holding one deflate-compressed int16 SDS (MUSES/GLASS layout).

    Parses the data-descriptor blocks, the number-type and dimension records and inflates the
    DFTAG_COMPRESSED element (zlib verifies the stream with its Adler-32 checksum).  Raises if the
    layout is anything else (no silent guessing).  strict=False accepts a file whose tail (metadata
    after the data element) is missing, as long as the compressed stream itself is complete."""
    b = path.read_bytes()
    if b[:4] != b"\x0e\x03\x13\x01":
        raise ValueError("not HDF4")
    off, dds = 4, []
    while off:
        if off + 6 > len(b):
            if strict:
                raise ValueError("truncated DD chain")
            break
        n, nxt = struct.unpack(">hi", b[off:off + 6])
        p = off + 6
        for _ in range(n):
            tag, ref, o, ln = struct.unpack(">HHii", b[p:p + 12])
            p += 12
            if tag != 1:
                dds.append((tag, ref, o, ln))
        off = nxt
    comp = [x for x in dds if x[0] == 40]
    nt = [x for x in dds if x[0] == 106]
    sdd = [x for x in dds if x[0] == 701]
    if len(comp) != 1:
        raise ValueError(f"unexpected HDF4 layout in {path.name}")
    shape = (1200, 1200)
    if sdd and sdd[0][2] + sdd[0][3] <= len(b):
        _, _, o, ln = sdd[0]
        rank = struct.unpack(">h", b[o:o + 2])[0]
        shape = struct.unpack(">" + "i" * rank, b[o + 2:o + 2 + 4 * rank])
    elif strict:
        raise ValueError("missing SDD")
    if nt and nt[0][2] + 4 <= len(b):
        t = b[nt[0][2]:nt[0][2] + 4]
        if t[1] != 22 or t[3] != 1:  # DFNT_INT16, big-endian
            raise ValueError(f"unexpected number type {t!r}")
    elif strict:
        raise ValueError("missing number type")
    _, _, o, ln = comp[0]
    if o + ln > len(b):
        raise ValueError("compressed SDS truncated")
    a = np.frombuffer(zlib.decompress(b[o:o + ln]), ">i2").reshape(shape)
    meta = "".join(b[x[2]:x[2] + x[3]].decode("latin1") for x in dds if x[0] == 1963 and x[3] > 200)
    return a.astype("int16"), meta


def muses():
    out = OUT / "lai_muses_1km.nc"
    if out.exists():
        log("muses exists")
        return
    d = RAW / "muses_lai"
    cache = d / "box_cache"
    cache.mkdir(parents=True, exist_ok=True)
    # sinusoidal rectangle enclosing the box
    xs = [R_SIN * math.radians(lo) * math.cos(math.radians(la)) for lo in BOX[0::2] for la in BOX[1::2]]
    ys = [R_SIN * math.radians(la) for la in BOX[1::2]]
    X0 = -20015109.354
    Y0 = 10007554.677
    c0 = int(math.floor((min(xs) - X0) / PIX_1KM))
    c1 = int(math.ceil((max(xs) - X0) / PIX_1KM))
    r0 = int(math.floor((Y0 - max(ys)) / PIX_1KM))
    r1 = int(math.ceil((Y0 - min(ys)) / PIX_1KM))
    for y, rec in MUSES_REC.items():
        done = cache / f"{y}.npz"
        if done.exists():
            continue
        sizes, _ = zen_files(rec)
        mos = {}
        skipped, recovered = [], []
        for t in MODIS_TILES:
            name = next(k for k in sizes if k.upper() == f"{t}.RAR")
            rp = fetch_checked(ZEN.format(rec=rec, name=name), d / f"{t}_{y}.rar", sizes[name])
            x = d / "x"
            shutil.rmtree(x, ignore_errors=True)
            # unar 1.10 fails on a few RAR5 members; their leading part is kept only if the complete
            # zlib stream of the SDS (Adler-32 checked) is inside it
            failed = _unar(rp, x, tolerate=True)
            h, v = int(t[1:3]), int(t[4:6])
            for f in sorted(x.rglob("*.HDF")):
                mo = int(re.search(r"\.A\d{4}(\d{2})\.", f.name).group(1))
                strict = f.name not in failed
                try:
                    a, meta = hdf4_single_sds(f, strict=strict)
                except (ValueError, zlib.error, struct.error) as e:
                    log("muses: member skipped:", f.name, repr(e)[:80])
                    skipped.append(f.name)
                    continue
                if strict and "GCTP_SNSOID" not in meta:
                    raise ValueError("unexpected projection in " + f.name)
                if not strict:
                    recovered.append(f.name)
                if mo not in mos:
                    mos[mo] = np.full((r1 - r0, c1 - c0), -1, "int16")
                gr0, gc0 = v * 1200, h * 1200  # global row/col of tile origin
                rr = slice(max(r0, gr0), min(r1, gr0 + 1200))
                cc = slice(max(c0, gc0), min(c1, gc0 + 1200))
                if rr.start < rr.stop and cc.start < cc.stop:
                    mos[mo][rr.start - r0:rr.stop - r0, cc.start - c0:cc.stop - c0] = \
                        a[rr.start - gr0:rr.stop - gr0, cc.start - gc0:cc.stop - gc0]
            shutil.rmtree(x)
            rp.unlink()
        ms = sorted(mos)
        np.savez_compressed(done, val=np.stack([mos[m] for m in ms]), months=np.array(ms),
                            skipped=np.array(skipped, dtype=str), recovered=np.array(recovered, dtype=str))
        log("muses", y, "months", ms[0], "-", ms[-1], "recovered:", recovered, "skipped:", skipped)
    V, T0, T1, REC, SKP = [], [], [], [], []
    for y in MUSES_REC:
        z = np.load(cache / f"{y}.npz")
        V.append(z["val"])
        REC += [str(x) for x in z.get("recovered", [])]
        SKP += [str(x) for x in z.get("skipped", [])]
        for m in z["months"]:
            T0.append(dt.datetime(y, int(m), 1))
            T1.append(dt.datetime(y + (m == 12), int(m) % 12 + 1, 1))
    V = np.concatenate(V)
    lai = np.where((V < 0) | (V > 1000), np.nan, V * 0.01).astype("float32")
    water = (V == 2000).any(0)
    x = X0 + (np.arange(c0, c1) + 0.5) * PIX_1KM
    yv = Y0 - (np.arange(r0, r1) + 0.5) * PIX_1KM
    XX, YY = np.meshgrid(x, yv)
    LAT = np.degrees(YY / R_SIN)
    LON = np.degrees(XX / (R_SIN * np.cos(np.radians(LAT))))
    coords = {
        **time_coords(T0, T1),
        "y": (("y",), yv, dict(standard_name="projection_y_coordinate", units="m", axis="Y")),
        "x": (("x",), x, dict(standard_name="projection_x_coordinate", units="m", axis="X")),
        "lat": (("y", "x"), LAT.astype("float32"), dict(standard_name="latitude", units="degrees_north")),
        "lon": (("y", "x"), LON.astype("float32"), dict(standard_name="longitude", units="degrees_east")),
    }
    data = {
        "LAI": (("time", "y", "x"), lai,
                dict(long_name="leaf area index, monthly", standard_name="leaf_area_index", units="m2 m-2",
                     grid_mapping="sinusoidal", coordinates="lat lon",
                     quality_handling="product is spatially complete and temporally smoothed (no QC layer); "
                                      "only fill/water code 2000 and values outside 0-1000 (x0.01) removed"),
                dict(dtype="int16", scale_factor=0.01, add_offset=0.0, _FillValue=-32768)),
        "water": (("y", "x"), water.astype("int8"), dict(long_name="pixel flagged as water (code 2000)",
                                                          coordinates="lat lon"), {}),
        "sinusoidal": ((), np.int32(0), dict(grid_mapping_name="sinusoidal", longitude_of_central_meridian=0.0,
                                             false_easting=0.0, false_northing=0.0, earth_radius=R_SIN), {}),
    }
    g = base_gattrs(
        title="MUSES (GLASS-algorithm) MODIS Leaf Area Index, 1 km monthly, Morava/Dyje box",
        source="Zenodo MUSES LAI Monthly Global 1km SIN Grid, one record per year: "
               + ", ".join(f"{y}: https://doi.org/10.5281/zenodo.{r}" for y, r in MUSES_REC.items())
               + " (tiles H18V03 H18V04 H19V03 H19V04); https://muses.bnu.edu.cn/",
        product_version="MUSES LAI1KM C05 (file tag), monthly",
        references="Xiao, Z., Liang, S., Wang, J., et al. (2014) Use of general regression neural networks for "
                   "generating the GLASS leaf area index product from time-series MODIS surface reflectance. "
                   "IEEE TGRS 52, 209-223. Xiao, Z., Liang, S., Wang, J., et al. (2016) Long-time-series global "
                   "land surface satellite leaf area index product derived from MODIS and AVHRR surface "
                   "reflectance. IEEE TGRS 54, 5301-5318.",
        license="CC-BY-4.0",
        time_coverage=f"{T0[0]:%Y-%m} to {T0[-1]:%Y-%m}, monthly (the 2000 Zenodo record holds July-December)",
        unpacking_note="unar 1.10 could not fully decode some RAR5 members; members whose complete zlib "
                       "stream (Adler-32 verified) was in the decoded part were used: " + (", ".join(REC) or "none")
                       + "; members skipped (tile area left as fill for that month): " + (", ".join(SKP) or "none"),
        spatial_resolution="926.6 m MODIS sinusoidal grid (native, no resampling); rectangle in x/y enclosing "
                           "the lon/lat box; 2-D lat/lon of pixel centres given",
    )
    write_nc(out, data, coords, g)


# --------------------------------------------------------------------------------------------
# 5. Hansen GFC -> 0.01 degree
# --------------------------------------------------------------------------------------------
GFC_VERSIONS = ["GFC-2025-v1.13", "GFC-2024-v1.12"]
GFC_RAW = ROOT / "data" / "raw" / "grids" / "hansen_gfc"  # shared with voda.download.grids


def gfc():
    import rasterio
    from rasterio.windows import Window

    out = OUT / "forest_gfc_1km.nc"
    if out.exists():
        log("gfc exists")
        return
    ver = None
    for v in GFC_VERSIONS:
        if all((GFC_RAW / f"Hansen_{v}_{l}_{t}.tif").exists() for l in ("lossyear", "treecover2000")
               for t in ("50N_010E", "60N_010E")):
            ver = v
            break
    if ver is None:
        for v in GFC_VERSIONS:
            u = f"https://storage.googleapis.com/earthenginepartners-hansen/{v}/Hansen_{v}_lossyear_50N_010E.tif"
            if get(u, stream=True).status_code == 200:
                ver = v
                break
        for l in ("lossyear", "treecover2000"):
            for t in ("50N_010E", "60N_010E"):
                n = f"Hansen_{ver}_{l}_{t}.tif"
                fetch_checked(f"https://storage.googleapis.com/earthenginepartners-hansen/{ver}/{n}", GFC_RAW / n)
    nyear = int(ver[4:8]) - 2000
    res, f = 0.01, 40  # 1 arc-second pixels: 40 x 40 per 0.01 degree cell
    lon = np.round(np.arange(BOX[0] + res / 2, BOX[2], res), 6)
    lat = np.round(np.arange(BOX[3] - res / 2, BOX[1], -res), 6)
    ny, nx = len(lat), len(lon)
    tc = np.zeros((ny, nx), "float64")
    loss_a = np.zeros((nyear + 1, ny, nx), "float64")
    loss_c = np.zeros((nyear + 1, ny, nx), "float64")
    for tile, top in (("60N_010E", 60.0), ("50N_010E", 50.0)):
        with rasterio.open(GFC_RAW / f"Hansen_{ver}_lossyear_{tile}.tif") as sl, \
                rasterio.open(GFC_RAW / f"Hansen_{ver}_treecover2000_{tile}.tif") as st:
            T = sl.transform
            assert abs(T.a - 0.00025) < 1e-9 and abs(T.c - 10.0) < 1e-9 and abs(T.f - top) < 1e-9
            for iy in range(ny):
                la1 = lat[iy] + res / 2
                if not (top - 10 + 1e-9 < la1 <= top + 1e-9):
                    continue
                r = int(round((top - la1) / 0.00025))
                c = int(round((BOX[0] - 10.0) / 0.00025))
                w = Window(c, r, nx * f, f)
                ly = sl.read(1, window=w).reshape(f, nx, f).transpose(1, 0, 2).reshape(nx, f * f)
                tv = st.read(1, window=w).reshape(f, nx, f).transpose(1, 0, 2).reshape(nx, f * f)
                tvf = tv.astype("float64") / 100.0
                tc[iy] = tvf.mean(1)
                idx = (np.arange(nx)[:, None] * (nyear + 1) + ly).ravel()
                loss_a[:, iy, :] = np.bincount(idx, minlength=nx * (nyear + 1)).reshape(nx, nyear + 1).T / (f * f)
                loss_c[:, iy, :] = np.bincount(idx, weights=tvf.ravel(),
                                               minlength=nx * (nyear + 1)).reshape(nx, nyear + 1).T / (f * f)
    years = np.arange(2001, 2001 + nyear)
    t0 = [dt.datetime(int(y), 1, 1) for y in years]
    t1 = [dt.datetime(int(y) + 1, 1, 1) for y in years]
    coords = {**time_coords(t0, t1), **latlon_coords(lat, lon)}
    coords["year"] = (("time",), years.astype("int16"), dict(long_name="loss year"))
    data = {
        "treecover2000": (("lat", "lon"), tc.astype("float32"),
                          dict(long_name="tree canopy cover fraction in 2000 (vegetation taller than 5 m), cell "
                                         "mean of 1-arcsec treecover2000/100", units="1"),
                          dict(dtype="float32")),
        "loss_area_frac": (("time", "lat", "lon"), loss_a[1:].astype("float32"),
                           dict(long_name="fraction of cell area (1-arcsec pixels) with stand-replacing tree "
                                          "cover loss first detected in this year", units="1"),
                           dict(dtype="float32")),
        "loss_canopy_frac": (("time", "lat", "lon"), loss_c[1:].astype("float32"),
                             dict(long_name="2000 canopy cover lost in this year as fraction of cell area "
                                            "(sum over lost pixels of treecover2000/100, divided by pixel count); "
                                            "divide by treecover2000 for the share of 2000 canopy lost", units="1"),
                             dict(dtype="float32")),
        "loss_area_frac_total": (("lat", "lon"), loss_a[1:].sum(0).astype("float32"),
                                 dict(long_name="fraction of cell area with loss in any year 2001-%d" % years[-1],
                                      units="1"), dict(dtype="float32")),
    }
    g = base_gattrs(
        title=f"Hansen/UMD/Google/USGS/NASA Global Forest Change {ver}, aggregated to 0.01 degree, Morava/Dyje box",
        source=f"https://storage.googleapis.com/earthenginepartners-hansen/{ver}/ (tiles 50N_010E, 60N_010E; "
               "layers treecover2000, lossyear)",
        product_version=ver,
        references="Hansen, M.C., Potapov, P.V., Moore, R., et al. (2013) High-resolution global maps of "
                   "21st-century forest cover change. Science 342, 850-853. Data: Hansen/UMD/Google/USGS/NASA.",
        license="CC-BY-4.0",
        time_coverage=f"tree cover 2000; loss years 2001-{years[-1]}",
        spatial_resolution="0.01 degree cells, each the exact mean of 40 x 40 source pixels (1 arc-second)",
        processing="exact block aggregation (no resampling); all source pixels including water count in the "
                   "denominator; 'loss' = stand-replacing disturbance (clear-cut, salvage felling, windthrow, "
                   "dieback), not net change; gain not included",
    )
    write_nc(out, data, coords, g)


# --------------------------------------------------------------------------------------------
# 6. HILDA+ v2b (harmonised Zenodo product, 0.01 degree, bands 1960..2100; read box remotely)
# --------------------------------------------------------------------------------------------
HILDA_REC = "15017066"
HILDA_FILE = "SSP2_RCP45_global-f.tif"  # bands 1960-2020 are HILDA+ v2b history (identical in all files)
HILDA_CLASSES = {0: "ocean", 11: "urban", 22: "cropland", 33: "pasture/rangeland", 441: "managed forest",
                 442: "unmanaged forest", 55: "unmanaged grass/shrubland", 66: "sparse/no vegetation",
                 77: "water"}


def hilda():
    import rasterio

    out = OUT / "hildaplus_v2b_1960_2020_lulc.nc"
    if out.exists():
        log("hilda exists")
        return
    cache = RAW / "hilda" / "box_all_bands.npz"
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.exists():
        url = "/vsicurl/" + ZEN.format(rec=HILDA_REC, name=HILDA_FILE)
        with rasterio.Env(**GDAL_ENV), rasterio.open(url) as s:
            rs, cs, lat, lon = box_window(s.transform)
            a = s.read(window=((rs.start, rs.stop), (cs.start, cs.stop)))
            years = np.array([int(x) for x in s.descriptions])
        np.savez_compressed(cache, a=a, lat=lat, lon=lon, years=years)
    z = np.load(cache)
    a, lat, lon, years = z["a"], z["lat"], z["lon"], z["years"]
    k = years <= 2020
    a, years = a[k], years[k]
    codes = np.where(np.isfinite(a), a, -1).astype("int16")
    t0 = [dt.datetime(int(y), 1, 1) for y in years]
    t1 = [dt.datetime(int(y) + 1, 1, 1) for y in years]
    coords = {**time_coords(t0, t1), **latlon_coords(np.round(lat, 4), np.round(lon, 4))}
    cl = sorted(HILDA_CLASSES)
    data = {"lulc": (("time", "lat", "lon"), codes,
                     dict(long_name="HILDA+ v2b land use / land cover class", flag_values=np.array(cl, "int16"),
                          flag_meanings=" ".join(HILDA_CLASSES[c].replace("/", "_or_").replace(" ", "_")
                                                 for c in cl)),
                     dict(dtype="int16", _FillValue=-1))}
    g = base_gattrs(
        title="HILDA+ version 2b historic land use/land cover 1960-2020 (from the harmonised LULC maps 1960-2100), "
              "Morava/Dyje box",
        source=f"https://doi.org/10.5281/zenodo.{HILDA_REC} file {HILDA_FILE}, bands 1960-2020 (= HILDA+ v2b "
               "history, identical in every scenario file); HILDA+ v1.0: https://doi.org/10.1594/PANGAEA.921846",
        product_version="HILDA+ v2b history as distributed in Zenodo 15017066 (2025-03-13)",
        references="Winkler, K., Fuchs, R., Rounsevell, M., Herold, M. (2021) Global land use changes are four "
                   "times greater than previously estimated. Nat. Commun. 12, 2501. Harmonised product: "
                   "'High resolution land use maps from 1960 to 2100' (Zenodo 15017066).",
        license="CC-BY-4.0",
        time_coverage="1960-2020, annual",
        spatial_resolution="0.01 degree WGS84 (file transform as published; centres rounded to 1e-4 deg)",
    )
    write_nc(out, data, coords, g)


# --------------------------------------------------------------------------------------------
# 7. CORINE Land Cover accounting layers (LAMASUS redistribution, Zenodo 12696960)
# --------------------------------------------------------------------------------------------
CLC_REC = "12696960"
CLC_CODES = [111, 112, 121, 122, 123, 124, 131, 132, 133, 141, 142, 211, 212, 213, 221, 222, 223, 231, 241,
             242, 243, 244, 311, 312, 313, 321, 322, 323, 324, 331, 332, 333, 334, 335, 411, 412, 421, 422,
             423, 511, 512, 521, 522, 523]
CLC_LABELS = [
    "Continuous urban fabric", "Discontinuous urban fabric", "Industrial or commercial units",
    "Road and rail networks and associated land", "Port areas", "Airports", "Mineral extraction sites",
    "Dump sites", "Construction sites", "Green urban areas", "Sport and leisure facilities",
    "Non-irrigated arable land", "Permanently irrigated land", "Rice fields", "Vineyards",
    "Fruit trees and berry plantations", "Olive groves", "Pastures",
    "Annual crops associated with permanent crops", "Complex cultivation patterns",
    "Land principally occupied by agriculture with significant areas of natural vegetation",
    "Agro-forestry areas", "Broad-leaved forest", "Coniferous forest", "Mixed forest", "Natural grasslands",
    "Moors and heathland", "Sclerophyllous vegetation", "Transitional woodland-shrub",
    "Beaches - dunes - sands", "Bare rocks", "Sparsely vegetated areas", "Burnt areas",
    "Glaciers and perpetual snow", "Inland marshes", "Peat bogs", "Salt marshes", "Salines",
    "Intertidal flats", "Water courses", "Water bodies", "Coastal lagoons", "Estuaries", "Sea and ocean"]


def clc(years=(2000, 2006, 2012, 2018)):
    import rasterio
    from rasterio.warp import transform_bounds

    import csv
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "clc_legend.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["grid_code", "clc_code", "level1", "label"])
        l1 = {1: "Artificial surfaces", 2: "Agricultural areas", 3: "Forest and semi natural areas",
              4: "Wetlands", 5: "Water bodies"}
        for i, (c, lab) in enumerate(zip(CLC_CODES, CLC_LABELS), 1):
            w.writerow([i, c, l1[c // 100], lab])
        w.writerow([48, "", "", "No data (inside CLC area)"])
        w.writerow([255, "", "", "outside CLC coverage / nodata"])
    b = transform_bounds("EPSG:4326", "EPSG:3035", *BOX, densify_pts=101)
    b = (math.floor(b[0] / 100) * 100, math.floor(b[1] / 100) * 100,
         math.ceil(b[2] / 100) * 100, math.ceil(b[3] / 100) * 100)
    for y in years:
        out = OUT / f"clc_{y}.tif"
        if out.exists():
            continue
        url = "/vsicurl/" + ZEN.format(rec=CLC_REC, name=f"CLC_Annual_TS_{y}.tif")
        with rasterio.Env(**GDAL_ENV), rasterio.open(url) as s:
            T = s.transform
            c0 = int(round((b[0] - T.c) / 100)); c1 = int(round((b[2] - T.c) / 100))
            r0 = int(round((T.f - b[3]) / 100)); r1 = int(round((T.f - b[1]) / 100))
            a = s.read(1, window=((r0, r1), (c0, c1)))
            prof = s.profile
        prof.update(driver="GTiff", width=a.shape[1], height=a.shape[0], tiled=True, blockxsize=512,
                    blockysize=512, compress="deflate", predictor=1,
                    transform=rasterio.transform.from_origin(b[0], b[3], 100, 100))
        tmp = out.with_suffix(".tif.part")
        with rasterio.open(tmp, "w", **prof) as d:
            d.write(a, 1)
            d.update_tags(source=f"https://doi.org/10.5281/zenodo.{CLC_REC} CLC_Annual_TS_{y}.tif "
                                 "(CLC accounting layer redistributed by the LAMASUS project)",
                          values="CLC raster grid codes 1-44 (see clc_legend.csv), 48 = no data, 255 = outside",
                          licence="Copernicus Land Monitoring Service data policy (free, full and open; "
                                  "attribution 'European Union, Copernicus Land Monitoring Service, EEA'); "
                                  "LAMASUS package CC-BY-4.0",
                          processing=f"window cut {TODAY} to EPSG:3035 bounds {b} (box {BOX} transformed, "
                                     "snapped outward to 100 m); no resampling")
        os.replace(tmp, out)
        log("clc", y, out.name, a.shape, f"{out.stat().st_size / 2**20:.1f} MB")


# --------------------------------------------------------------------------------------------
# 8. Czech forest statistics from the MZe "Zpráva o stavu lesa a lesního hospodářství ČR" (Zelená zpráva)
#    (ČSÚ, ÚHÚL and VÚLHM web servers are not reachable from this machine; MZe is)
# --------------------------------------------------------------------------------------------
MZE = "https://mze.gov.cz"
ZZ_INDEX = MZE + "/public/portal/mze/publikace/zprava-o-stavu-lesa-a-lesniho-hospodarstvi-cr"
KRAJE = ["Hlavní město Praha", "Středočeský", "Jihočeský", "Plzeňský", "Karlovarský", "Ústecký", "Liberecký",
         "Královéhradecký", "Pardubický", "Vysočina", "Jihomoravský", "Olomoucký", "Zlínský", "Moravskoslezský",
         "Česká republika"]


def _pdftext(pdf: Path, layout=True, page=None) -> str:
    if not shutil.which("pdftotext"):
        raise RuntimeError("needs pdftotext (poppler-utils)")
    cmd = ["pdftotext"] + (["-layout"] if layout else []) + (["-f", str(page), "-l", str(page)] if page else [])
    return subprocess.run(cmd + [str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def _num(x: str) -> float:
    return float(x.replace("\xa0", "").replace(" ", "").replace(",", "."))


def _zz_reports(d: Path) -> list[dict]:
    """Download every report PDF linked from the MZe index (full versions preferred)."""
    html = get(ZZ_INDEX).text
    pages = sorted(set(re.findall(r'href="(/public/portal/mze/publikace/zprava-o-stavu-lesa-a-lesniho-hospodarstvi-cr/'
                                  r'[^"#?]+)"', html)))
    reps = []
    for pg in pages:
        h = get(MZE + pg).text
        m = re.search(r"<title>([^<|]+)", h)
        title = m.group(1).strip() if m else pg
        ym = re.search(r"(19|20)\d{2}", title)
        if not ym:
            continue
        year = int(ym.group(0))
        links = sorted(set(re.findall(r'href="(/public/portal/mze/-[aq]\d+---[^"]+)"', h)))
        for i, ln in enumerate(links):
            url = MZE + ln.replace("&amp;", "&")
            dest = d / f"zz{year}_{i}.pdf"
            if not dest.exists():
                st = fetch(url, dest, timeout=300)
                if st.startswith("fail"):
                    continue
            if dest.read_bytes()[:5] != b"%PDF-":
                dest.unlink()
                continue
            reps.append(dict(year=year, title=title, page=MZE + pg, url=url, pdf=dest,
                             short="strucna" in ln or "stru" in ln.lower(), size=dest.stat().st_size))
    return reps


def forest_stats():
    import csv

    d = RAW / "forest_stats"
    d.mkdir(parents=True, exist_ok=True)
    reps = _zz_reports(d)
    log("forest_stats:", len(reps), "report PDFs:", sorted({r["year"] for r in reps}))
    rows = []

    def add(**kw):
        rows.append(kw)

    # keep the largest (full) PDF per report year
    best = {}
    for r in reps:
        if r["year"] not in best or r["size"] > best[r["year"]]["size"]:
            best[r["year"]] = r
    for year, r in sorted(best.items()):
        txt = _pdftext(r["pdf"])
        prov = dict(source_report=r["title"], source_url=r["url"], source_page=r["page"], retrieved=TODAY)
        # (a) forest land by kraj
        mk = re.search(r"Výměry lesní půdy a lesnatost podle krajů \((?:v )?ha\)", txt)
        i = mk.start() if mk else -1
        if i > 0 and "PUPFL" in txt[i:i + 1500]:
            seg = txt[i:i + 6000]
            for k in KRAJE:
                m = re.search(r"\n\s*" + re.escape(k) + r"((?:\s+[\d\xa0 ]*\d(?:,\d+)?){7})\s*\n", seg)
                if not m:
                    continue
                nums = re.findall(r"\d{1,3}(?:[ \xa0]\d{3})*(?:,\d+)?", m.group(1))
                if len(nums) != 7:
                    continue
                names = ["area_total_ha", "nonforest_land_ha", "forest_land_PUPFL_ha", "stocked_forest_land_ha",
                         "unstocked_forest_land_ha", "forest_cover_PUPFL_pct", "forest_cover_stocked_pct"]
                for nm, v in zip(names, nums):
                    add(region=k, year=year, variable=nm, value=_num(v),
                        unit="%" if nm.endswith("pct") else "ha",
                        table="Výměry lesní půdy a lesnatost podle krajů", data_source="NLI/ČÚZK (as cited in report)",
                        note="status at end of report year; PUPFL from cadastre, stocked area from forest plans",
                        **prov)
        if year != max(best):
            continue
        # ---- the remaining tables are taken from the latest report only (they contain time series) ----
        # (b) species composition
        i = txt.find("Druhové složení lesů z celkové plochy porostní půdy")
        if i > 0:
            seg = txt[i:i + 9000]
            yrs = [int(x) for x in re.findall(r"\b(20\d{2})\b", seg[:600])][:6]
            # each species: a line of 6 areas, then a line with the name, then a line of 6 percentages
            for m in re.finditer(r"\n((?:\s+\d{1,3}(?:[ \xa0]\d{3})+|\s+\d{4,7}){6})\s*\n\s*([^\d\n][^\n]*?)\s*\n"
                                 r"((?:\s+\d+,\d){6})", seg):
                areas = re.findall(r"\d{1,3}(?:[ \xa0]\d{3})+|\d{4,7}", m.group(1))
                pcts = re.findall(r"\d+,\d", m.group(3))
                sp = m.group(2).strip()
                for yy, a, pc in zip(yrs, areas, pcts):
                    add(region="Česká republika", year=yy, variable=f"species_area_ha[{sp}]", value=_num(a),
                        unit="ha", table="Druhové složení lesů z celkové plochy porostní půdy",
                        data_source="NLI (forest management plans, as cited)", note="stocked forest land", **prov)
                    add(region="Česká republika", year=yy, variable=f"species_share_pct[{sp}]", value=_num(pc),
                        unit="%", table="Druhové složení lesů z celkové plochy porostní půdy",
                        data_source="NLI (forest management plans, as cited)", note="share of stocked forest land",
                        **prov)
        # (c) age classes
        i = txt.find("Podíl věkových tříd (%)")
        if i > 0:
            seg = txt[i:i + 4000]
            cls = ["clearing", "age_undetermined", "I_1-20", "II_21-40", "III_41-60", "IV_61-80", "V_81-100",
                   "VI_101-120", "VII_121+"]
            for m in re.finditer(r"\n\s+((?:19|20)\d{2})((?:\s+(?:\d+(?:,\d)?|-)){9})\s*\n", seg):
                vals = m.group(2).split()
                for c, v in zip(cls, vals):
                    if v == "-":
                        continue
                    add(region="Česká republika", year=int(m.group(1)), variable=f"age_class_share_pct[{c}]",
                        value=_num(v), unit="% of stocked forest land", table="Podíl věkových tříd (%)",
                        data_source="NLI (as cited)", note="values before 1990 rounded to integers", **prov)
        # (d) felling totals (selected years)
        i = txt.find("Těžba dřeva (mil. m³, m³)")
        if i > 0:
            seg = txt[i:i + 1500]
            yrs = [int(x) for x in re.findall(r"\b(20\d{2})\b", seg[:400])]
            for lab, nm in (("Jehličnatá", "felling_coniferous_mm3"), ("Listnatá", "felling_broadleaved_mm3"),
                            ("Celkem", "felling_total_mm3")):
                m = re.search(r"\n\s*" + lab + r"\s+(?:mil\. m3\s+)?((?:\s*\d+,\d+){%d})" % len(yrs), seg)
                if m:
                    for yy, v in zip(yrs, re.findall(r"\d+,\d+", m.group(1))):
                        add(region="Česká republika", year=yy, variable=nm, value=_num(v),
                            unit="million m3 (under bark)", table="Těžba dřeva", data_source="ČSÚ (as cited)",
                            note="selected years only in this table", **prov)
        # (e) registered spruce bark-beetle timber volume (graph labels, VÚLHM), via word coordinates
        for pg in range(1, 200):
            try:
                t = _pdftext(r["pdf"], layout=False, page=pg)
            except subprocess.CalledProcessError:
                break
            if "Evidovaný objem smrkového kůrovcového dříví v letech" not in t:
                continue
            bb = subprocess.run(["pdftotext", "-bbox", "-f", str(pg), "-l", str(pg), str(r["pdf"]), "-"],
                                capture_output=True, check=True).stdout.decode()
            words = [(float(a), float(b), float(c), float(e), w) for a, b, c, e, w in re.findall(
                r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]+)<', bb)]
            ylab = [w for w in words if re.fullmatch(r"20[0-2]\d", w[4])]
            # the x-axis row: the y with the most year labels
            from collections import Counter
            yrow = Counter(round(w[1]) for w in ylab).most_common(1)[0][0]
            axis = sorted([w for w in ylab if abs(w[1] - yrow) < 2], key=lambda w: w[0])
            vals = [w for w in words if re.fullmatch(r"\d{1,2},\d{3}", w[4]) and w[1] < yrow]
            for w in vals:
                xc = (w[0] + w[2]) / 2
                a = min(axis, key=lambda q: abs((q[0] + q[2]) / 2 - xc))
                if abs((a[0] + a[2]) / 2 - xc) < 6:
                    add(region="Česká republika", year=int(a[4]), variable="bark_beetle_spruce_timber_registered_mm3",
                        value=_num(w[4]), unit="million m3",
                        table="Evidovaný objem smrkového kůrovcového dříví (graph data labels)",
                        data_source="VÚLHM (Lesní ochranná služba), as cited",
                        note="registered (processed) spruce timber infested by bark beetles; read from graph labels "
                             "by text position", **prov)
            break
    out = OUT / "forest_stats.csv"
    cols = ["region", "year", "variable", "value", "unit", "table", "data_source", "note", "source_report",
            "source_url", "source_page", "retrieved"]
    rows.sort(key=lambda r: (r["variable"], r["region"], r["year"]))
    # drop duplicates (same region/year/variable from several reports): keep the latest report
    seen, uniq = set(), []
    for r in sorted(rows, key=lambda r: r["source_report"], reverse=True):
        k = (r["region"], r["year"], r["variable"])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    uniq.sort(key=lambda r: (r["variable"], r["region"], r["year"]))
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(uniq)
    log("forest_stats:", len(uniq), "rows ->", out.relative_to(ROOT))


# --------------------------------------------------------------------------------------------
# 8. summary
# --------------------------------------------------------------------------------------------
def _box_series(ds, var):
    """Area-weighted (cos lat) box mean per time step over valid pixels."""
    import xarray as xr

    a = ds[var]
    lat = ds["lat"]
    w = np.cos(np.radians(lat))
    if lat.ndim == 1:
        w = w.broadcast_like(a.isel(time=0))
    w = w.where(a.notnull())
    return (a * w).sum(("lat", "lon") if "lon" in a.dims else ("y", "x")) / w.sum(
        ("lat", "lon") if "lon" in a.dims else ("y", "x"))


def summary():
    import pandas as pd
    import xarray as xr

    rows, trows = [], []
    prods = [("lai_gimms4g.nc", "LAI"), ("lai_gimms4g_avhrronly.nc", "LAI"), ("ndvi_pkugimms.nc", "NDVI"),
             ("lai_noaacdr_monthly.nc", "LAI"), ("lai_globmap.nc", "LAI"), ("lai_muses_1km.nc", "LAI")]
    for fn, var in prods:
        p = OUT / fn
        if not p.exists():
            continue
        with xr.open_dataset(p) as ds:
            # fixed pixel set: pixels valid in >= 90 % of April-September steps (avoids composition drift);
            # the NOAA CDR monthly clear-sky composites have gaps, so there all available pixels are used
            gs = ds[var].where(ds["time.month"].isin(range(4, 10)), drop=True)
            frac = gs.notnull().mean("time")
            keep = frac >= (0.0 if "noaacdr" in fn else 0.9)
            if "x" in ds[var].dims:  # sinusoidal rectangle: restrict to the lon/lat box
                keep = keep & (ds["lon"] >= BOX[0]) & (ds["lon"] <= BOX[2]) & (ds["lat"] >= BOX[1]) & (ds["lat"] <= BOX[3])
            ds2 = ds[[var]].where(keep)
            s = _box_series(ds2, var).to_series()
        # duration weights (half-month / 8-day / monthly steps): weight by step length
        df = s.to_frame("v")
        df["month"] = df.index.month
        df["year"] = df.index.year
        df["decade"] = (df["year"] // 10) * 10
        for season, months in (("AMJJAS", range(4, 10)), ("AMJ", range(4, 7)), ("JAS", range(7, 10))):
            sub = df[df["month"].isin(months)]
            # per-year means first, then decade mean of complete years (all months present)
            yr = sub.groupby("year").agg(v=("v", "mean"), nm=("month", "nunique"))
            yr = yr[yr["nm"] == len(months)]
            yr["decade"] = (yr.index // 10) * 10
            for dec, g in yr.groupby("decade"):
                rows.append(dict(product=fn.replace(".nc", ""), variable=var, season=season, decade=f"{dec}s",
                                 years=f"{g.index.min()}-{g.index.max()}", n_years=len(g),
                                 box_mean=round(float(g["v"].mean()), 3)))
            for p0, p1 in ((1982, 2000), (2001, 2019), (1982, 2015), (int(yr.index.min()), int(yr.index.max()))):
                g = yr[(yr.index >= p0) & (yr.index <= p1)]
                if len(g) >= 10 and g.index.min() <= p0 + 1 and g.index.max() >= p1 - 1:
                    b = np.polyfit(g.index.values.astype(float), g["v"].values, 1)[0]
                    trows.append(dict(product=fn.replace(".nc", ""), variable=var, season=season,
                                      period=f"{g.index.min()}-{g.index.max()}", n_years=len(g),
                                      mean=round(float(g["v"].mean()), 3), ols_slope_per_decade=round(b * 10, 3),
                                      slope_pct_of_mean_per_decade=round(100 * b * 10 / g["v"].mean(), 2)))
    if rows:
        out = pd.DataFrame(rows)
        out.to_csv(OUT / "summary_veg_decadal.csv", index=False)
        tr = pd.DataFrame(trows).drop_duplicates(["product", "season", "period"])
        tr.to_csv(OUT / "summary_veg_trends.csv", index=False)
        piv = out.pivot_table(index=["product", "season"], columns="decade", values="box_mean")
        with pd.option_context("display.width", 200, "display.max_columns", 20):
            print(piv.round(2))
            print(tr[tr.season == "AMJJAS"].to_string(index=False))
    p = OUT / "forest_gfc_1km.nc"
    if p.exists():
        with xr.open_dataset(p) as ds:
            w = np.cos(np.radians(ds["lat"]))
            tc = float((ds["treecover2000"] * w).sum())
            lc = (ds["loss_canopy_frac"] * w).sum(("lat", "lon")) / tc
            la = (ds["loss_area_frac"] * w).sum(("lat", "lon")) / float(w.sum() * ds.sizes["lon"])
            df = pd.DataFrame({"year": ds["year"].values, "share_of_2000_canopy_lost_pct": (lc * 100).values.round(3),
                               "loss_area_share_of_box_pct": (la * 100).values.round(4)})
        df["cumulative_canopy_lost_pct"] = df["share_of_2000_canopy_lost_pct"].cumsum().round(2)
        df.to_csv(OUT / "summary_gfc_loss.csv", index=False)
        print(df.to_string(index=False))


STEPS = {"lai4g": lai4g, "lai4g_avhrr": lai4g_avhrr, "pkundvi": pkundvi, "noaacdr": noaacdr, "globmap": globmap, "muses": muses,
         "gfc": gfc, "hilda": hilda, "clc": clc, "forest_stats": forest_stats,
         "summary": summary}


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    steps = argv or list(STEPS)
    for s in steps:
        if s not in STEPS:
            raise SystemExit(f"unknown step {s}; choose from {list(STEPS)}")
    for s in steps:
        log("=== step", s)
        try:
            STEPS[s]()
        except Exception as e:  # noqa: BLE001
            log("step", s, "FAILED:", repr(e)[:300])


if __name__ == "__main__":
    main()
