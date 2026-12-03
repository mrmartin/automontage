"""Static gridded geodata and observation-based gridded climate for the Morava/Dyje domain.

Usage:  python -m voda.download.grids [step ...]
Steps:  dem worldcover soilgrids soilptf bedrock hansen eobs era5land   (default: all)

Everything is idempotent: raw downloads and finished products that already exist are skipped
(delete a product to rebuild it).

Layout
  data/raw/grids/<source>/            raw tiles / remote-read caches + MANIFEST.md
  data/interim/grids/*.tif            analysis-ready COG (deflate, 512 px tiles) in EPSG:3035
  data/interim/climate/*.nc           gridded climate subset to DOMAIN, NetCDF4 zlib

All EPSG:3035 rasters share one grid origin: DOMAIN (lon 14.7-18.7, lat 48.2-50.4) projected
to ETRS89-LAEA and snapped outward to whole kilometres, so the 10/25/100/250 m grids nest exactly.
Downloaded files are treated as data only (never executed).  At most 2 threads are used for
warping/compression so that parallel jobs on the shared machine are not starved.
"""
from __future__ import annotations

import math
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np

from ._http import fetch, get

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "grids"
GRIDS = ROOT / "data" / "interim" / "grids"
CLIM = ROOT / "data" / "interim" / "climate"

DOMAIN = (14.7, 48.2, 18.7, 50.4)  # lon_min, lat_min, lon_max, lat_max (WGS84)
DST_CRS = "EPSG:3035"
SNAP = 1000.0
TODAY = "2026-12-03"

GDAL_ENV = dict(
    GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
    CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.vrt,.ovr",
    GDAL_HTTP_MAX_RETRY="5",
    GDAL_HTTP_RETRY_DELAY="3",
    GDAL_CURL_CA_BUNDLE=os.environ.get("CURL_CA_BUNDLE", ""),
    GDAL_CACHEMAX="512",
    GDAL_NUM_THREADS="2",
    VSI_CACHE="TRUE",
)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# --------------------------------------------------------------------------------------------
# common raster helpers
# --------------------------------------------------------------------------------------------
def domain_bounds_3035() -> tuple[float, float, float, float]:
    from rasterio.warp import transform_bounds

    b = transform_bounds("EPSG:4326", DST_CRS, *DOMAIN, densify_pts=101)
    return (math.floor(b[0] / SNAP) * SNAP, math.floor(b[1] / SNAP) * SNAP,
            math.ceil(b[2] / SNAP) * SNAP, math.ceil(b[3] / SNAP) * SNAP)


def grid(res: float):
    """(transform, width, height) of the common EPSG:3035 grid at resolution res (m)."""
    from rasterio.transform import from_origin

    x0, y0, x1, y1 = domain_bounds_3035()
    return from_origin(x0, y1, res, res), int(round((x1 - x0) / res)), int(round((y1 - y0) / res))


def windows(width: int, height: int, block: int):
    from rasterio.windows import Window

    for r in range(0, height, block):
        for c in range(0, width, block):
            yield Window(c, r, min(block, width - c), min(block, height - r))


def new_tmp(path: Path, res: float, count: int, dtype: str, nodata) -> Path:
    """Create a tiled scratch GTiff on the common grid; finalise later with to_cog()."""
    import rasterio

    tr, w, h = grid(res)
    tmp = path.with_name(path.stem + ".tmp.tif")
    if tmp.exists():
        tmp.unlink()
    pred = 3 if dtype.startswith("float") else 2
    with rasterio.open(tmp, "w", driver="GTiff", width=w, height=h, count=count, dtype=dtype,
                       crs=DST_CRS, transform=tr, nodata=nodata, tiled=True, blockxsize=512,
                       blockysize=512, compress="deflate", predictor=pred, bigtiff="if_safer"):
        pass
    return tmp


def to_cog(tmp: Path, dst: Path, ovr_resampling: str = "average"):
    import rasterio
    import rasterio.shutil

    with rasterio.open(tmp) as s:
        pred = "3" if s.dtypes[0].startswith("float") else "2"
    rasterio.shutil.copy(tmp, dst, driver="COG", COMPRESS="DEFLATE", LEVEL="6", PREDICTOR=pred,
                         BLOCKSIZE="512", BIGTIFF="IF_SAFER", NUM_THREADS="2",
                         OVERVIEW_RESAMPLING=ovr_resampling)
    tmp.unlink()


def bounds_to_ll(transform, window):
    from rasterio.warp import transform_bounds
    from rasterio.windows import bounds

    return transform_bounds(DST_CRS, "EPSG:4326", *bounds(window, transform), densify_pts=21)


def _isect(a, b, pad=0.01):
    return not (a[2] + pad < b[0] or b[2] + pad < a[0] or a[3] + pad < b[1] or b[3] + pad < a[1])


def warp_tiles(srcs: list[Path], dst: Path, res: float, dtype: str, nodata, resampling,
               block: int = 2048, ovr: str = "average", desc: str | None = None,
               scale: float | None = None):
    """Reproject a set of (WGS84) source tiles onto the common grid, window by window."""
    import rasterio
    from rasterio.warp import reproject, transform_bounds
    from rasterio.windows import transform as wtransform

    if dst.exists():
        log("skip", dst.name)
        return
    tmp = new_tmp(dst, res, 1, dtype, nodata)
    handles = [rasterio.open(p) for p in srcs]
    sb = [transform_bounds(h.crs, "EPSG:4326", *h.bounds) for h in handles]
    with rasterio.Env(**GDAL_ENV), rasterio.open(tmp, "r+") as out:
        for i, win in enumerate(windows(out.width, out.height, block)):
            wt = wtransform(win, out.transform)
            wb = bounds_to_ll(out.transform, win)
            arr = np.full((win.height, win.width), nodata, dtype)
            for h, b in zip(handles, sb):
                if not _isect(wb, b):
                    continue
                t = np.full_like(arr, nodata)
                reproject(rasterio.band(h, 1), t, dst_transform=wt, dst_crs=DST_CRS,
                          src_nodata=h.nodata, dst_nodata=nodata, resampling=resampling,
                          num_threads=2)
                m = (arr == nodata) & (t != nodata)
                arr[m] = t[m]
            if scale is not None:
                arr = np.where(arr == nodata, nodata, arr * scale).astype(dtype)
            out.write(arr, 1, window=win)
        if desc:
            out.set_band_description(1, desc)
    for h in handles:
        h.close()
    to_cog(tmp, dst, ovr)
    log("wrote", dst)


def aggregate_mean(src: Path, dst: Path, factor: int, block: int = 1024):
    """Nan/nodata-aware block mean of a common-grid raster to a coarser nested grid."""
    import rasterio

    if dst.exists():
        log("skip", dst.name)
        return
    with rasterio.open(src) as s:
        res = s.res[0] * factor
        nod = s.nodata
        tmp = new_tmp(dst, res, s.count, "float32", nod)
        with rasterio.open(tmp, "r+") as out:
            for win in windows(out.width, out.height, block):
                from rasterio.windows import Window

                sw = Window(win.col_off * factor, win.row_off * factor,
                            win.width * factor, win.height * factor)
                for b in range(1, s.count + 1):
                    a = s.read(b, window=sw, boundless=True, fill_value=nod).astype("float64")
                    a[a == nod] = np.nan
                    a = a.reshape(win.height, factor, win.width, factor)
                    with np.errstate(all="ignore"):
                        m = np.nanmean(a, axis=(1, 3))
                    m = np.where(np.isnan(m), nod, m).astype("float32")
                    out.write(m, b, window=win)
            for b in range(1, s.count + 1):
                if s.descriptions[b - 1]:
                    out.set_band_description(b, s.descriptions[b - 1])
    to_cog(tmp, dst)
    log("wrote", dst)


def write_manifest(src_dir: Path, text: str):
    src_dir.mkdir(parents=True, exist_ok=True)
    (src_dir / "MANIFEST.md").write_text(text.strip() + "\n")


def summarize(path: Path, nodata_extra=None):
    import rasterio

    with rasterio.open(path) as s:
        lines = [f"{path.name}: {s.width}x{s.height} {s.count}b {s.dtypes[0]} res={s.res[0]:.0f} "
                 f"{s.crs} {path.stat().st_size / 1e6:.1f} MB"]
        ovl = min(len(s.overviews(1)), 2)
        for b in range(1, s.count + 1):
            a = s.read(b, out_shape=(s.height // 4, s.width // 4), masked=True)
            if nodata_extra is not None:
                a = np.ma.masked_equal(a, nodata_extra)
            d = s.descriptions[b - 1] or f"b{b}"
            lines.append(f"   {d:28s} min={a.min():.4g} p50={np.ma.median(a):.4g} "
                         f"max={a.max():.4g} valid={a.count() / a.size:.3f}")
        del ovl
    print("\n".join(lines), flush=True)
    return lines


# --------------------------------------------------------------------------------------------
# 1. Copernicus DEM GLO-30
# --------------------------------------------------------------------------------------------
DEM_BASE = "https://copernicus-dem-30m.s3.amazonaws.com"


def _cop_tiles():
    for lat in range(math.floor(DOMAIN[1]), math.ceil(DOMAIN[3])):
        for lon in range(math.floor(DOMAIN[0]), math.ceil(DOMAIN[2])):
            n = f"Copernicus_DSM_COG_10_N{lat:02d}_00_E{lon:03d}_00_DEM"
            yield n, f"{DEM_BASE}/{n}/{n}.tif"


def dem():
    from rasterio.enums import Resampling

    d = RAW / "copdem30"
    srcs, urls = [], []
    for n, u in _cop_tiles():
        st = fetch(u, d / f"{n}.tif", min_bytes=1000)
        log("dem", n, st)
        if not st.startswith("fail"):
            srcs.append(d / f"{n}.tif")
            urls.append(u)
    GRIDS.mkdir(parents=True, exist_ok=True)
    warp_tiles(srcs, GRIDS / "dem_30m.tif", 25, "float32", -9999.0, Resampling.bilinear,
               desc="elevation_m_EGM2008")
    aggregate_mean(GRIDS / "dem_30m.tif", GRIDS / "dem_100m.tif", 4)
    write_manifest(d, f"""
# Copernicus DEM GLO-30 (raw tiles)

Downloaded {TODAY} by `python -m voda.download.grids dem`.

* Source: AWS Open Data bucket `copernicus-dem-30m` (anonymous HTTPS), COG tiles 1x1 degree.
* Product: Copernicus DSM GLO-30 (DGED/COG, 1 arc-second; north of 50 N the E-W spacing is
  1.5 arc-second). Release on AWS = 2021/2022 public release (file names `_COG_10_`).
* Heights: metres above EGM2008 geoid, WGS84 horizontal. Surface model (DSM: includes
  buildings/forest canopy).
* Licence: "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under
  COPERNICUS by the European Union and ESA; all rights reserved" - GLO-30 is free for any use
  under the Copernicus DEM licence (https://spacedata.copernicus.eu/documents/20123/121286/CSCDA_ESA_Mission-specific+Annex_31_Oct_22.pdf).

## Files / URLs
""" + "\n".join(f"* `{Path(u).name}` <- {u}" for u in urls) + f"""

## Processing
1. Tiles warped one at a time, window by window (2048 px), onto the common EPSG:3035 grid
   (DOMAIN projected and snapped outward to 1 km) at 25 m, bilinear, float32, nodata -9999
   -> `data/interim/grids/dem_30m.tif` (name kept as requested; the pixel size is 25 m).
2. 4x4 block mean of the 25 m raster -> `data/interim/grids/dem_100m.tif`.
3. Both written as COG (DEFLATE, predictor 3, 512 px tiles, average overviews).
""")
    for f in ("dem_30m.tif", "dem_100m.tif"):
        summarize(GRIDS / f)


# --------------------------------------------------------------------------------------------
# 2. ESA WorldCover 2021 v200
# --------------------------------------------------------------------------------------------
WC_BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map"
WC_CLASSES = {10: "tree_cover", 20: "shrubland", 30: "grassland", 40: "cropland",
              50: "built_up", 60: "bare_sparse", 80: "permanent_water", 90: "herbaceous_wetland"}


def _wc_tiles():
    for lat in range(math.floor(DOMAIN[1] / 3) * 3, math.ceil(DOMAIN[3] / 3) * 3, 3):
        for lon in range(math.floor(DOMAIN[0] / 3) * 3, math.ceil(DOMAIN[2] / 3) * 3, 3):
            n = f"ESA_WorldCover_10m_2021_v200_N{lat:02d}E{lon:03d}_Map.tif"
            yield n, f"{WC_BASE}/{n}"


def worldcover():
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_origin
    from rasterio.warp import reproject, transform_bounds
    from rasterio.windows import transform as wtransform

    d = RAW / "worldcover"
    srcs, urls = [], []
    for n, u in _wc_tiles():
        st = fetch(u, d / n, min_bytes=1000)
        log("worldcover", n, st)
        if not st.startswith("fail"):
            srcs.append(d / n)
            urls.append(u)
    GRIDS.mkdir(parents=True, exist_ok=True)
    warp_tiles(srcs, GRIDS / "landcover_25m.tif", 25, "uint8", 0, Resampling.mode, ovr="mode",
               desc="esa_worldcover_2021_class")

    dst = GRIDS / "landcover_frac_100m.tif"
    if dst.exists():
        log("skip", dst.name)
    else:
        tmp = new_tmp(dst, 100, len(WC_CLASSES), "float32", -1.0)
        handles = [rasterio.open(p) for p in srcs]
        sb = [transform_bounds(h.crs, "EPSG:4326", *h.bounds) for h in handles]
        f = 10  # 100 m / 10 m
        with rasterio.Env(**GDAL_ENV), rasterio.open(tmp, "r+") as out:
            for win in windows(out.width, out.height, 400):
                wt = wtransform(win, out.transform)
                t10 = from_origin(wt.c, wt.f, 10, 10)
                wb = bounds_to_ll(out.transform, win)
                cls = np.zeros((win.height * f, win.width * f), "uint8")
                for h, b in zip(handles, sb):
                    if not _isect(wb, b):
                        continue
                    t = np.zeros_like(cls)
                    reproject(rasterio.band(h, 1), t, dst_transform=t10, dst_crs=DST_CRS,
                              src_nodata=0, dst_nodata=0, resampling=Resampling.nearest,
                              num_threads=2)
                    m = (cls == 0) & (t != 0)
                    cls[m] = t[m]
                c4 = cls.reshape(win.height, f, win.width, f)
                valid = (c4 != 0).sum(axis=(1, 3)).astype("float32")
                for k, code in enumerate(WC_CLASSES, 1):
                    n = (c4 == code).sum(axis=(1, 3)).astype("float32")
                    with np.errstate(all="ignore"):
                        fr = np.where(valid > 0, n / valid, -1.0).astype("float32")
                    out.write(fr, k, window=win)
            for k, (code, name) in enumerate(WC_CLASSES.items(), 1):
                out.set_band_description(k, f"frac_{code}_{name}")
        for h in handles:
            h.close()
        to_cog(tmp, dst)
        log("wrote", dst)
    write_manifest(d, f"""
# ESA WorldCover 10 m 2021 v200 (raw tiles)

Downloaded {TODAY} by `python -m voda.download.grids worldcover`.

* Source: AWS Open Data bucket `esa-worldcover` (anonymous HTTPS), 3x3 degree COG tiles.
* Version: v200 (2021 map), https://esa-worldcover.org ; DOI 10.5281/zenodo.7254221
* Licence: CC BY 4.0. Attribution: "© ESA WorldCover project 2021 / Contains modified
  Copernicus Sentinel data (2021) processed by ESA WorldCover consortium".
  Citation: Zanaga, D. et al. (2022) ESA WorldCover 10 m 2021 v200.

## Files / URLs
""" + "\n".join(f"* `{Path(u).name}` <- {u}" for u in urls) + """

## Processing
1. `data/interim/grids/landcover_25m.tif`: tiles warped onto the common EPSG:3035 grid at 25 m
   with GDAL *mode* resampling (uint8 class codes, 0 = nodata), window by window.
2. `data/interim/grids/landcover_frac_100m.tif`: for each 100 m cell the 10 m classes were
   obtained by nearest-neighbour warping to a 10 m EPSG:3035 grid nested in the 100 m grid and
   counted (100 sub-pixels per cell). Fraction = count(class)/count(valid). Bands (float32,
   nodata -1): """ + ", ".join(f"{k}=frac_{c}_{n}" for k, (c, n) in enumerate(WC_CLASSES.items(), 1)) + """.
   Classes 70 (snow/ice), 95 (mangroves), 100 (moss/lichen) are not in the domain.
""")
    summarize(GRIDS / "landcover_25m.tif")
    summarize(dst)
    import rasterio as rio
    with rio.open(GRIDS / "landcover_25m.tif") as s:
        a = s.read(1, out_shape=(s.height // 4, s.width // 4))
    u, c = np.unique(a[a > 0], return_counts=True)
    print("   class shares (25 m, decimated):", {int(k): round(v / c.sum(), 3) for k, v in zip(u, c)})


# --------------------------------------------------------------------------------------------
# 3. SoilGrids 2.0 + pedotransfer functions
# --------------------------------------------------------------------------------------------
SG_BASE = "https://files.isric.org/soilgrids/latest/data"
SG_DEPTHS = ["0-5cm", "5-15cm", "15-30cm", "30-60cm", "60-100cm", "100-200cm"]
SG_THICK_MM = np.array([50, 100, 150, 300, 400, 1000], "float32")
# property: (divisor to conventional unit, unit)
SG_PROPS = {"sand": (10.0, "% (w/w, fine earth)"), "silt": (10.0, "% (w/w, fine earth)"),
            "clay": (10.0, "% (w/w, fine earth)"), "soc": (10.0, "g/kg"),
            "bdod": (100.0, "g/cm3 (fine earth)"), "cfvo": (10.0, "% (v/v coarse fragments)")}


def soilgrids():
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import reproject

    d = RAW / "soilgrids"
    d.mkdir(parents=True, exist_ok=True)
    GRIDS.mkdir(parents=True, exist_ok=True)
    tr, w, h = grid(250)
    urls = []
    for prop, (div, unit) in SG_PROPS.items():
        dst = GRIDS / f"soil_{prop}_250m.tif"
        for dep in SG_DEPTHS:
            urls.append(f"{SG_BASE}/{prop}/{prop}_{dep}_mean.vrt")
        if dst.exists():
            log("skip", dst.name)
            continue
        tmp = new_tmp(dst, 250, len(SG_DEPTHS), "float32", -9999.0)
        with rasterio.Env(**GDAL_ENV), rasterio.open(tmp, "r+") as out:
            for k, dep in enumerate(SG_DEPTHS, 1):
                url = f"{SG_BASE}/{prop}/{prop}_{dep}_mean.vrt"
                arr = np.full((h, w), -32768, "float32")
                for attempt in range(4):
                    try:
                        with rasterio.open("/vsicurl/" + url) as s:
                            reproject(rasterio.band(s, 1), arr, dst_transform=tr,
                                      dst_crs=DST_CRS, src_nodata=s.nodata, dst_nodata=-32768,
                                      resampling=Resampling.bilinear, num_threads=2)
                        break
                    except Exception as e:  # noqa: BLE001
                        log("retry", url, e)
                        time.sleep(10 * (attempt + 1))
                else:
                    raise RuntimeError(f"SoilGrids read failed: {url}")
                a = np.where(arr <= -32768 + 1, -9999.0, arr / div).astype("float32")
                out.write(a, k)
                out.set_band_description(k, f"{prop}_{dep}_mean")
                log(prop, dep, f"valid={np.mean(a > -9999):.3f}")
            out.update_tags(units=unit, source="SoilGrids 2.0 mean", conversion=f"raw/{div}")
        to_cog(tmp, dst)
        log("wrote", dst)
    (d / "source_urls.txt").write_text("\n".join(urls) + "\n")
    _sg_manifest(d, urls)
    for prop in SG_PROPS:
        summarize(GRIDS / f"soil_{prop}_250m.tif")


def _sg_manifest(d, urls):
    write_manifest(d, f"""
# SoilGrids 2.0 (250 m) - remote windowed reads, nothing stored here but this manifest

Read {TODAY} by `python -m voda.download.grids soilgrids` (GDAL /vsicurl/ on the VRT mosaics,
which reference COG tiles in Interrupted Goode Homolosine, 250 m).

* Source: ISRIC - World Soil Information, SoilGrids 2.0 ("latest" = SoilGrids 2.0, released
  2020/2021), https://files.isric.org/soilgrids/latest/data/
* Licence: CC BY 4.0. Citation: Poggio, L., de Sousa, L.M., Batjes, N.H., Heuvelink, G.B.M.,
  Kempen, B., Ribeiro, E., Rossiter, D. (2021) SoilGrids 2.0: producing soil information for
  the globe with quantified spatial uncertainty. SOIL 7, 217-240, doi:10.5194/soil-7-217-2021.
* Statistic: `mean` of the prediction distribution, 6 standard depths.

## Source URLs (one per property x depth)
""" + "\n".join(f"* {u}" for u in urls) + """

## Processing
* Each VRT warped directly (bilinear) to the common EPSG:3035 grid at 250 m.
* Converted from SoilGrids integer "mapped units" to conventional units:
  sand/silt/clay g/kg -> % (/10); soc dg/kg -> g/kg (/10); bdod cg/cm3 -> g/cm3 (/100);
  cfvo cm3/dm3 -> vol % (/10). Nodata -9999.
* Output `data/interim/grids/soil_<prop>_250m.tif`, 6 bands = depths 0-5, 5-15, 15-30, 30-60,
  60-100, 100-200 cm (band descriptions set).
* Derived hydraulic properties: see `soilptf` step (MANIFEST section in
  data/raw/grids/soilgrids/PTF.md).
""")


def saxton_rawls(sand_pct, clay_pct, soc_gkg, bd, cfvo_pct):
    """Saxton & Rawls (2006, SSSAJ 70:1569-1578) equations incl. density and gravel adjustment.

    Inputs arrays (same shape). Returns dict of bulk-soil (gravel-corrected) values:
    wp, fc, sat [m3/m3], ksat [mm/day].
    """
    S = np.clip(sand_pct / 100.0, 0.0, 1.0)
    C = np.clip(clay_pct / 100.0, 0.0, 1.0)
    OM = np.clip(soc_gkg / 10.0 * 1.724, 0.0, 8.0)  # % organic matter (van Bemmelen 1.724)
    t1500t = -0.024 * S + 0.487 * C + 0.006 * OM + 0.005 * S * OM - 0.013 * C * OM + 0.068 * S * C + 0.031
    t1500 = t1500t + (0.14 * t1500t - 0.02)
    t33t = -0.251 * S + 0.195 * C + 0.011 * OM + 0.006 * S * OM - 0.027 * C * OM + 0.452 * S * C + 0.299
    t33 = t33t + (1.283 * t33t ** 2 - 0.374 * t33t - 0.015)
    ts33t = 0.278 * S + 0.034 * C + 0.022 * OM - 0.018 * S * OM - 0.027 * C * OM - 0.584 * S * C + 0.078
    ts33 = ts33t + (0.636 * ts33t - 0.107)
    tS = t33 + ts33 - 0.097 * S + 0.043
    rhoN = (1.0 - tS) * 2.65
    # density adjustment with measured (SoilGrids) fine-earth bulk density; DF limited to 0.9-1.3
    DF = np.clip(bd / rhoN, 0.9, 1.3)
    rhoDF = rhoN * DF
    tS_DF = 1.0 - rhoDF / 2.65
    t33_DF = t33 - 0.2 * (tS - tS_DF)
    t1500 = np.minimum(t1500, t33_DF - 0.005)
    t1500 = np.maximum(t1500, 0.005)
    B = (math.log(1500.0) - math.log(33.0)) / (np.log(t33_DF) - np.log(t1500))
    lam = 1.0 / B
    ksat = 1930.0 * np.maximum(tS_DF - t33_DF, 1e-4) ** (3.0 - lam)  # mm/h, matric soil
    # gravel correction (Rv volumetric from SoilGrids cfvo; Rw weight fraction derived)
    Rv = np.clip(cfvo_pct / 100.0, 0.0, 0.9)
    alpha = rhoDF / 2.65
    Rw = Rv / (alpha + Rv * (1.0 - alpha))
    ksat_b = ksat * (1.0 - Rw) / (1.0 - Rw * (1.0 - 1.5 * alpha))
    k = 1.0 - Rv
    return {"wp": t1500 * k, "fc": t33_DF * k, "sat": tS_DF * k, "ksat": ksat_b * 24.0}


def soilptf():
    import rasterio

    outs = {"wp": ("soil_wp_250m.tif", "m3/m3 wilting point (-1500 kPa), bulk soil"),
            "fc": ("soil_fc_250m.tif", "m3/m3 field capacity (-33 kPa), bulk soil"),
            "sat": ("soil_sat_250m.tif", "m3/m3 saturation = porosity, bulk soil"),
            "ksat": ("soil_ksat_250m.tif", "mm/day saturated hydraulic conductivity, bulk soil")}
    awc_dst = GRIDS / "soil_awc_250m.tif"
    if all((GRIDS / f).exists() for f, _ in outs.values()) and awc_dst.exists():
        log("skip soilptf")
    else:
        src = {p: rasterio.open(GRIDS / f"soil_{p}_250m.tif") for p in ("sand", "clay", "soc", "bdod", "cfvo")}
        prof = src["sand"].profile
        res = {k: [] for k in outs}
        for b in range(1, 7):
            a = {p: s.read(b).astype("float64") for p, s in src.items()}
            bad = np.zeros(a["sand"].shape, bool)
            for p in a:
                bad |= a[p] <= -9999
            r = saxton_rawls(a["sand"], a["clay"], a["soc"], a["bdod"], a["cfvo"])
            for k in outs:
                res[k].append(np.where(bad, -9999.0, r[k]).astype("float32"))
        for s in src.values():
            s.close()
        for k, (fname, unit) in outs.items():
            dst = GRIDS / fname
            tmp = new_tmp(dst, 250, 6, "float32", -9999.0)
            with rasterio.open(tmp, "r+") as out:
                for b in range(6):
                    out.write(res[k][b], b + 1)
                    out.set_band_description(b + 1, f"{k}_{SG_DEPTHS[b]}")
                out.update_tags(units=unit, ptf="Saxton & Rawls 2006 (density + gravel adjusted)")
            to_cog(tmp, dst)
            log("wrote", dst)
        fc = np.stack(res["fc"])
        wp = np.stack(res["wp"])
        bad = (fc <= -9999).any(axis=0)
        awc_l = (fc - wp) * SG_THICK_MM[:, None, None]
        awc100 = np.where(bad, -9999.0, awc_l[:5].sum(axis=0)).astype("float32")
        awc200 = np.where(bad, -9999.0, awc_l.sum(axis=0)).astype("float32")
        tmp = new_tmp(awc_dst, 250, 2, "float32", -9999.0)
        with rasterio.open(tmp, "r+") as out:
            out.write(awc100, 1)
            out.write(awc200, 2)
            out.set_band_description(1, "awc_0_100cm_mm")
            out.set_band_description(2, "awc_0_200cm_mm")
            out.update_tags(units="mm plant-available water (FC-WP) integrated over depth",
                            ptf="Saxton & Rawls 2006")
        to_cog(tmp, awc_dst)
        log("wrote", awc_dst)
        del prof
    (RAW / "soilgrids" / "PTF.md").write_text(f"""
# Soil hydraulic properties derived from SoilGrids 2.0 ({TODAY})

Pedotransfer functions: **Saxton & Rawls (2006)**, Soil Water Characteristic Estimates by
Texture and Organic Matter for Hydrologic Solutions, SSSA J. 70:1569-1578 (equations 1-5, 6-8
density adjustment, 16-19 Ksat, 19-22 gravel). Applied per SoilGrids depth.

Inputs per pixel/depth: sand, clay (% w/w), OM = 1.724 x SOC (%, capped at 8 % - the PTF range),
SoilGrids fine-earth bulk density bdod as the "adjusted density" (density factor clipped to
0.9-1.3), coarse fragments cfvo as the volumetric gravel fraction Rv (capped 90 %).
Outputs are **bulk-soil** values (matric values x (1-Rv); Ksat reduced with the S&R gravel
factor using Rw derived from Rv). WP forced to >= 0.005 and < FC.

Files (data/interim/grids/, 6 bands = depths {', '.join(SG_DEPTHS)}):
* soil_wp_250m.tif   theta at -1500 kPa (m3/m3)
* soil_fc_250m.tif   theta at -33 kPa (m3/m3)
* soil_sat_250m.tif  saturated water content = total porosity (m3/m3)
* soil_ksat_250m.tif saturated hydraulic conductivity (mm/day)
* soil_awc_250m.tif  band1 AWC 0-100 cm (mm), band2 AWC 0-200 cm (mm);
  AWC = sum over layers (FC-WP) x thickness (50,100,150,300,400[,1000] mm).
Caveat: S&R was fitted to US (USDA) soils; values are indicative. SoilGrids silt is not used
by the PTF (silt = 100 - sand - clay implicitly).
""".strip() + "\n")
    for f in ("soil_wp_250m.tif", "soil_fc_250m.tif", "soil_sat_250m.tif", "soil_ksat_250m.tif",
              "soil_awc_250m.tif"):
        summarize(GRIDS / f)


# --------------------------------------------------------------------------------------------
# 3b. depth to bedrock (SoilGrids 2017 BDTICM, cm) - optional
# --------------------------------------------------------------------------------------------
BDTICM_URL = "https://files.isric.org/soilgrids/former/2017-03-10/data/BDTICM_M_250m_ll.tif"


def bedrock():
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import reproject

    dst = GRIDS / "soil_depth_to_bedrock_250m.tif"
    d = RAW / "soilgrids_2017"
    if not dst.exists():
        tr, w, h = grid(250)
        arr = np.full((h, w), -9999.0, "float32")
        with rasterio.Env(**GDAL_ENV):
            with rasterio.open("/vsicurl/" + BDTICM_URL) as s:
                log("BDTICM", s.shape, s.dtypes, s.nodata, s.block_shapes, s.profile.get("tiled"))
                reproject(rasterio.band(s, 1), arr, dst_transform=tr, dst_crs=DST_CRS,
                          src_nodata=s.nodata, dst_nodata=-9999.0,
                          resampling=Resampling.bilinear, num_threads=2)
        tmp = new_tmp(dst, 250, 1, "float32", -9999.0)
        with rasterio.open(tmp, "r+") as out:
            out.write(arr, 1)
            out.set_band_description(1, "depth_to_bedrock_R_horizon_cm")
            out.update_tags(units="cm")
        to_cog(tmp, dst)
        log("wrote", dst)
    write_manifest(d, f"""
# SoilGrids250m (2017) absolute depth to bedrock BDTICM - remote windowed read

Read {TODAY} by `python -m voda.download.grids bedrock`.

* URL: {BDTICM_URL}
* Product: Hengl et al. (2017) SoilGrids250m, PLoS ONE 12(2): e0169748; BDTICM_M = predicted
  absolute depth to bedrock (R horizon), cm (model cap ~ 2-3 m is NOT applied; values can be
  tens of metres). Licence: ODbL (2017 release) / CC BY 4.0 per ISRIC data policy.
* Processing: GDAL /vsicurl/ windowed read, bilinear warp to common EPSG:3035 250 m grid
  -> data/interim/grids/soil_depth_to_bedrock_250m.tif (float32 cm, nodata -9999).
""")
    summarize(dst)


# --------------------------------------------------------------------------------------------
# 6. Hansen Global Forest Change (lossyear, treecover2000)
# --------------------------------------------------------------------------------------------
GFC_VERSIONS = ["GFC-2025-v1.13", "GFC-2024-v1.12", "GFC-2023-v1.11"]


def hansen():
    from rasterio.enums import Resampling

    d = RAW / "hansen_gfc"
    ver = None
    for v in GFC_VERSIONS:
        u = f"https://storage.googleapis.com/earthenginepartners-hansen/{v}/Hansen_{v}_lossyear_50N_010E.tif"
        if get(u, stream=True).status_code == 200:
            ver = v
            break
    if ver is None:
        raise RuntimeError("no GFC version reachable")
    tiles = ["50N_010E", "60N_010E"]  # 10 x 10 degree tiles named by NW corner
    files = {}
    urls = []
    for layer in ("lossyear", "treecover2000"):
        for t in tiles:
            n = f"Hansen_{ver}_{layer}_{t}.tif"
            u = f"https://storage.googleapis.com/earthenginepartners-hansen/{ver}/{n}"
            st = fetch(u, d / n, min_bytes=1000)
            log("hansen", n, st)
            urls.append(u)
            files.setdefault(layer, []).append(d / n)
    # sources have nodata unset; 0 is a valid value. Use 255 as dst nodata (outside tiles).
    warp_tiles(files["lossyear"], GRIDS / "forest_loss_year_25m.tif", 25, "uint8", 255,
               Resampling.nearest, ovr="nearest", desc="loss_year_0none_1to25_2001to2025")
    warp_tiles(files["treecover2000"], GRIDS / "treecover2000_25m.tif", 25, "uint8", 255,
               Resampling.bilinear, desc="tree_canopy_cover_2000_pct")
    write_manifest(d, f"""
# Hansen/UMD/Google/USGS/NASA Global Forest Change {ver}

Downloaded {TODAY} by `python -m voda.download.grids hansen`.

* Source: https://storage.googleapis.com/earthenginepartners-hansen/{ver}/ (anonymous)
* Licence: CC BY 4.0. Citation: Hansen, M.C. et al. (2013) High-Resolution Global Maps of
  21st-Century Forest Cover Change. Science 342: 850-853. Data: Hansen/UMD/Google/USGS/NASA.
* Layers: lossyear (0 = no loss, n = stand-replacement loss in year 2000+n), treecover2000
  (canopy closure % of vegetation > 5 m in 2000). 1 arc-second (~30 m), 10x10 degree tiles.

## Files / URLs
""" + "\n".join(f"* `{Path(u).name}` <- {u}" for u in urls) + """

## Processing
* lossyear: nearest-neighbour warp to common EPSG:3035 25 m grid ->
  data/interim/grids/forest_loss_year_25m.tif (uint8, 255 = outside source tiles).
* treecover2000: bilinear warp -> data/interim/grids/treecover2000_25m.tif (uint8 %, 255 nodata).
* Note: Hansen "loss" includes all stand-replacing disturbance (clear-cut, salvage logging of
  bark-beetle stands, windthrow); it is not bark-beetle specific.
""")
    summarize(GRIDS / "forest_loss_year_25m.tif", nodata_extra=None)
    import rasterio
    with rasterio.open(GRIDS / "forest_loss_year_25m.tif") as s:
        cnt = np.zeros(256, "int64")
        for _, win in s.block_windows(1):
            a = s.read(1, window=win)
            cnt += np.bincount(a.ravel(), minlength=256)
    ha = 25 * 25 / 1e4
    print("   forest loss in DOMAIN rectangle (km2/yr):",
          {2000 + y: round(cnt[y] * ha / 100, 1) for y in range(1, 26) if cnt[y]})


# --------------------------------------------------------------------------------------------
# 4. E-OBS
# --------------------------------------------------------------------------------------------
EOBS_BASE = "https://knmi-ecad-assets-prd.s3.amazonaws.com/ensembles/data/Grid_0.1deg_reg_ensemble"
EOBS_VARS = ["rr", "tg", "tn", "tx", "qq", "pp", "fg", "hu"]


def eobs_version() -> str:
    import requests

    for major in range(40, 29, -1):
        v = f"{major}.0e"
        u = f"{EOBS_BASE}/rr_ens_mean_0.1deg_reg_v{v}.nc"
        try:
            r = requests.head(u, timeout=30)
        except Exception:  # noqa: BLE001
            continue
        if r.status_code == 200:
            return v
    raise RuntimeError("no E-OBS version found")


def _eobs_subset(nc: Path, out: Path, var: str, version: str, url: str):
    import h5py
    import xarray as xr

    with h5py.File(nc, "r") as h:
        lat = h["latitude"][:]
        lon = h["longitude"][:]
        iy = np.where((lat > DOMAIN[1]) & (lat < DOMAIN[3]))[0]
        ix = np.where((lon > DOMAIN[0]) & (lon < DOMAIN[2]))[0]
        y0, y1, x0, x1 = iy[0], iy[-1] + 1, ix[0], ix[-1] + 1
        attrs = {k: (v.decode() if isinstance(v, bytes) else v) for k, v in h[var].attrs.items()
                 if k not in ("DIMENSION_LIST", "_Netcdf4Coordinates", "_Netcdf4Dimid",
                              "_FillValue", "missing_value", "CLASS", "NAME", "REFERENCE_LIST")}
        gattrs = {k: (v.decode() if isinstance(v, bytes) else str(v)) for k, v in h.attrs.items()
                  if not k.startswith("_")}
        if var == "elevation":
            data = h[var][y0:y1, x0:x1].astype("float32")
            dims, coords = ("latitude", "longitude"), {}
        else:
            t = h["time"][:]
            tunits = h["time"].attrs["units"].decode()
            fill = float(h[var].attrs["_FillValue"][0])
            nt = len(t)
            data = np.empty((nt, y1 - y0, x1 - x0), "float32")
            step = 2048
            for i in range(0, nt, step):
                data[i:i + step] = h[var][i:i + step, y0:y1, x0:x1]
            data[data == fill] = np.nan
            dims = ("time", "latitude", "longitude")
            coords = {"time": ("time", t, {"units": tunits, "calendar": "standard"})}
    if var == "elevation":
        fillv = None
        with h5py.File(nc, "r") as h:
            fv = h[var].attrs.get("_FillValue")
            fillv = float(fv[0]) if fv is not None else None
        if fillv is not None:
            data[data == fillv] = np.nan
    coords.update({"latitude": ("latitude", lat[y0:y1]), "longitude": ("longitude", lon[x0:x1])})
    ds = xr.Dataset({var: (dims, data, attrs)}, coords=coords)
    ds = xr.decode_cf(ds)
    ds.latitude.attrs.update(units="degrees_north", standard_name="latitude")
    ds.longitude.attrs.update(units="degrees_east", standard_name="longitude")
    ds.attrs.update({k: v for k, v in gattrs.items() if len(str(v)) < 2000})
    ds.attrs.update(source_url=url, eobs_version=version, subset_domain=str(DOMAIN),
                    subset_rule="grid cells whose centre lies inside DOMAIN",
                    processed=f"{TODAY} voda.download.grids eobs")
    enc = {var: {"zlib": True, "complevel": 5, "dtype": "float32", "_FillValue": np.float32(-9999.0)}}
    if "time" in ds.dims:
        enc[var]["chunksizes"] = (min(366, ds.sizes["time"]), ds.sizes["latitude"], ds.sizes["longitude"])
        enc["time"] = {"units": "days since 1950-01-01", "calendar": "standard", "dtype": "int32"}
    tmp = out.with_suffix(".nc.part")
    ds.to_netcdf(tmp, engine="netcdf4", encoding=enc)
    os.replace(tmp, out)


def eobs(vars_=None):
    from concurrent.futures import ThreadPoolExecutor

    version = eobs_version()
    log("E-OBS version", version)
    d = RAW / "eobs"
    CLIM.mkdir(parents=True, exist_ok=True)
    jobs = [("elevation", f"elev_ens_0.1deg_reg_v{version}.nc", CLIM / "eobs_elev_domain.nc")]
    for v in vars_ or EOBS_VARS:
        jobs.append((v, f"{v}_ens_mean_0.1deg_reg_v{version}.nc", CLIM / f"eobs_{v}_domain.nc"))
    status = {}

    def one(job):
        var, fname, out = job
        url = f"{EOBS_BASE}/{fname}"
        if out.exists():
            return var, url, "skip"
        big = d / "_tmp" / fname
        t0 = time.time()
        st = fetch(url, big, timeout=600, min_bytes=1000)
        if st.startswith("fail"):
            return var, url, st
        log("downloaded", fname, f"{big.stat().st_size / 1e9:.2f} GB {time.time() - t0:.0f}s")
        try:
            _eobs_subset(big, out, var, version, url)
        except Exception as e:  # noqa: BLE001
            return var, url, f"fail:subset {e}"
        big.unlink()
        log("wrote", out)
        return var, url, "ok"

    with ThreadPoolExecutor(2) as ex:
        for var, url, st in ex.map(one, jobs):
            status[var] = (url, st)
            log("eobs", var, st)
    shutil.rmtree(d / "_tmp", ignore_errors=True)
    write_manifest(d, f"""
# E-OBS daily gridded observations v{version} (0.1 deg regular grid, ensemble mean)

Processed {TODAY} by `python -m voda.download.grids eobs`. The Europe-wide files were
downloaded temporarily, subset to DOMAIN and deleted (each variable's whole-Europe NetCDF is
chunked one full map per day, so remote byte-range subsetting would not save traffic).

* Source: Copernicus Climate Change Service / ECA&D, KNMI public S3 bucket
  {EOBS_BASE}/ ; landing page https://surfobs.climate.copernicus.eu/dataaccess/access_eobs.php
* Version: {version} (latest whose files exist on the bucket at download time; higher major
  versions probed up to v40.0e returned non-200).
* Licence / attribution (ECA&D data policy, non-commercial research & education use; must
  acknowledge): "We acknowledge the E-OBS dataset from the EU-FP6 project UERRA
  (https://www.uerra.eu) and the Copernicus Climate Change Service, and the data providers in
  the ECA&D project (https://www.ecad.eu)". Cite: Cornes, R., G. van der Schrier, E.J.M. van den
  Besselaar, and P.D. Jones (2018) An Ensemble Version of the E-OBS Temperature and
  Precipitation Datasets, J. Geophys. Res. Atmos. 123, doi:10.1029/2017JD028200.
* Variables: rr precipitation sum (mm/day), tg/tn/tx mean/min/max 2 m temperature (degC),
  qq global radiation (W/m2), pp sea-level pressure (hPa), fg 10 m wind speed (m/s),
  hu relative humidity (%); elevation of the E-OBS grid (m).

## Files
""" + "\n".join(f"* `{st[0].rsplit('/', 1)[1]}` -> data/interim/climate/eobs_"
                f"{'elev' if v == 'elevation' else v}_domain.nc : {st[1]}  ({st[0]})"
                for v, st in status.items()) + """

## Processing
* Cells whose centre lies strictly inside DOMAIN (lon 14.7-18.7, lat 48.2-50.4) ->
  40 x 22 cells (lon 14.75..18.65, lat 48.25..50.35), full period from 1950-01-01.
* Fill value -9999 -> NaN in memory, written as NetCDF4 zlib level 5 with _FillValue -9999,
  chunks (366, lat, lon). Values otherwise untouched (no regridding).
""")
    eobs_summary()


def eobs_summary():
    import xarray as xr

    for f in sorted(CLIM.glob("eobs_*_domain.nc")):
        ds = xr.open_dataset(f)
        v = list(ds.data_vars)[0]
        a = ds[v]
        msg = f"{f.name}: {dict(a.sizes)} {f.stat().st_size / 1e6:.1f} MB"
        if "time" in a.dims:
            msg += f" {str(a.time.values[0])[:10]}..{str(a.time.values[-1])[:10]}"
            if v == "rr":
                yr = a.resample(time="YS").sum(min_count=300).mean(("latitude", "longitude"))
                yr = yr.sel(time=slice("1961", "2024"))
                msg += f" annual mean areal rr={float(yr.mean()):.0f} mm (1961-2024)"
            else:
                msg += f" mean={float(a.mean()):.2f} min={float(a.min()):.1f} max={float(a.max()):.1f}"
            msg += f" nan_frac={float(a.isnull().mean()):.3f}"
        else:
            msg += f" min={float(a.min()):.0f} max={float(a.max()):.0f}"
        print(msg, flush=True)
        ds.close()


# --------------------------------------------------------------------------------------------
# 5. ERA5-Land / ERA5 (see era5.py-like section below)
# --------------------------------------------------------------------------------------------
def era5land():
    from . import grids_era5

    grids_era5.main()


STEPS = {"dem": dem, "worldcover": worldcover, "soilgrids": soilgrids, "soilptf": soilptf,
         "bedrock": bedrock, "hansen": hansen, "eobs": eobs, "era5land": era5land}


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    steps = argv or list(STEPS)
    for s in steps:
        if s not in STEPS:
            sys.exit(f"unknown step {s}; choose from {list(STEPS)}")
    for s in steps:
        log("=== step", s)
        try:
            STEPS[s]()
        except Exception as e:  # noqa: BLE001
            import traceback

            traceback.print_exc()
            log("FAILED step", s, e)


if __name__ == "__main__":
    main()
