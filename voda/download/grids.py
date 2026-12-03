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
    GDAL_CACHEMAX=512,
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
            dec = 1 if s.width * s.height < 2e7 else 4  # full res unless large (overviews fill gaps)
            a = s.read(b, out_shape=(s.height // dec, s.width // dec), masked=True)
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


def grid_ll_bounds():
    """WGS84 bounds of the whole EPSG:3035 grid rectangle (wider than DOMAIN at the corners)."""
    from rasterio.warp import transform_bounds

    return transform_bounds(DST_CRS, "EPSG:4326", *domain_bounds_3035(), densify_pts=101)


def _cop_tiles():
    b = grid_ll_bounds()
    for lat in range(math.floor(b[1]), math.ceil(b[3])):
        for lon in range(math.floor(b[0]), math.ceil(b[2])):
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
    b = grid_ll_bounds()
    for lat in range(math.floor(b[1] / 3) * 3, math.ceil(b[3] / 3) * 3, 3):
        for lon in range(math.floor(b[0] / 3) * 3, math.ceil(b[2] / 3) * 3, 3):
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
            for win in windows(out.width, out.height, 512):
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
        from rasterio.fill import fillnodata

        gapfrac = []
        for b in range(1, 7):
            a = {}
            bad = np.zeros((src["sand"].height, src["sand"].width), bool)
            for p, s in src.items():
                x = s.read(b).astype("float32")
                ok = x > -9999
                bad |= ~ok
                # SoilGrids leaves urban areas / water bodies empty: fill by inverse-distance
                # interpolation from the surrounding soil (up to 50 km), so the model has values.
                x = fillnodata(x, mask=ok.astype("uint8"), max_search_distance=200,
                               smoothing_iterations=0)
                x[x <= -9999] = np.nan
                a[p] = x.astype("float64")
            gapfrac.append(float(bad.mean()))
            bad = np.isnan(a["sand"]) | np.isnan(a["clay"]) | np.isnan(a["soc"]) | \
                np.isnan(a["bdod"]) | np.isnan(a["cfvo"])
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
                out.update_tags(units=unit, ptf="Saxton & Rawls 2006 (density + gravel adjusted)",
                                gapfill="SoilGrids gaps (urban/water) filled by GDAL FillNodata "
                                        f"(IDW, <=50 km) before the PTF; gap fraction per depth {gapfrac}")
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
Gap filling: SoilGrids 2.0 has no prediction for built-up areas and water bodies (~6 % of the
grid rectangle). Before applying the PTF each input property/depth was gap-filled with GDAL
FillNodata (inverse-distance weighting from the surrounding valid pixels, search <= 50 km).
The per-property soil_<prop>_250m.tif files keep the original gaps (nodata -9999); all
derived files (wp, fc, sat, ksat, awc) are gap-filled and complete.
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
# No CDS key is available.  The full hourly ERA5-Land (0.1 deg) and ERA5 (0.25 deg) archives are
# mirrored by Open-Meteo on AWS Open Data (s3://openmeteo/data/..., .om format, chunks of
# 1 lat x 6 lon x 504..1098 h).  The ERA5-Land mirror only holds 2 m temperature, 2 m dewpoint,
# soil moisture/temperature and snow depth; precipitation, snowfall, radiation and wind are
# therefore taken from the ERA5 0.25 deg mirror.  Reads are byte-range requests through a 1 MB
# block cache (one year of one variable for the domain ~ 30 requests, ~4 s).
OM_BUCKET = "openmeteo/data"
OM_MODELS = {
    "era5land": dict(path="copernicus_era5_land", nlat=1801, nlon=3600, d=0.1,
                     out="era5land_daily_domain.nc"),
    "era5": dict(path="copernicus_era5", nlat=721, nlon=1440, d=0.25,
                 out="era5_daily_domain.nc"),
}
# out_name: (model, [open-meteo variables], kind, aggregation, units, long_name)
#   kind "inst" = instantaneous value at the hour -> day = 00..23 UTC
#   kind "prev" = sum/mean of the preceding hour  -> day = 01..24 UTC
OM_VARS = {
    "t2m_mean": ("era5land", ["temperature_2m"], "inst", "mean", "degC", "2 m air temperature, daily mean"),
    "t2m_min": ("era5land", ["temperature_2m"], "inst", "min", "degC", "2 m air temperature, daily minimum of hourly values"),
    "t2m_max": ("era5land", ["temperature_2m"], "inst", "max", "degC", "2 m air temperature, daily maximum of hourly values"),
    "d2m_mean": ("era5land", ["dew_point_2m"], "inst", "mean", "degC", "2 m dewpoint temperature, daily mean"),
    "swvl1_mean": ("era5land", ["soil_moisture_0_to_7cm"], "inst", "mean", "m3 m-3", "volumetric soil water 0-7 cm"),
    "swvl2_mean": ("era5land", ["soil_moisture_7_to_28cm"], "inst", "mean", "m3 m-3", "volumetric soil water 7-28 cm"),
    "swvl3_mean": ("era5land", ["soil_moisture_28_to_100cm"], "inst", "mean", "m3 m-3", "volumetric soil water 28-100 cm"),
    "swvl4_mean": ("era5land", ["soil_moisture_100_to_255cm"], "inst", "mean", "m3 m-3", "volumetric soil water 100-255 cm"),
    "sde_mean": ("era5land", ["snow_depth"], "inst", "mean", "m", "snow depth (physical depth, not SWE), daily mean"),
    "tp_sum": ("era5", ["precipitation"], "prev", "sum", "mm day-1", "total precipitation (rain+snow water equivalent), daily sum"),
    "sf_sum": ("era5", ["snowfall_water_equivalent"], "prev", "sum", "mm day-1", "snowfall water equivalent, daily sum"),
    "ssrd_mean": ("era5", ["shortwave_radiation"], "prev", "mean", "W m-2", "surface solar radiation downwards (global), daily mean"),
    "ws10_mean": ("era5", ["wind_u_component_10m", "wind_v_component_10m"], "inst", "speed", "m s-1", "10 m wind speed, daily mean of hourly speed"),
    "u10_mean": ("era5", ["wind_u_component_10m"], "inst", "mean", "m s-1", "10 m eastward wind, daily mean"),
    "v10_mean": ("era5", ["wind_v_component_10m"], "inst", "mean", "m s-1", "10 m northward wind, daily mean"),
    "t2m_mean_era5": ("era5", ["temperature_2m"], "inst", "mean", "degC", "ERA5 2 m temperature daily mean (for consistency with ERA5 precip)"),
}
ERA5_START = 1950


class _BlockFS:
    """Minimal fsspec-like wrapper (cat_file/size) with an LRU cache of aligned 1 MB blocks."""

    def __init__(self, fs, bs=1 << 20, nmax=512):
        import collections

        self.fs, self.bs, self.nmax = fs, bs, nmax
        self.cache = collections.OrderedDict()
        self.sizes = {}

    def size(self, path):
        if path not in self.sizes:
            self.sizes[path] = self.fs.size(path)
        return self.sizes[path]

    def _block(self, path, i):
        k = (path, i)
        if k in self.cache:
            self.cache.move_to_end(k)
        else:
            for attempt in range(6):
                try:
                    self.cache[k] = self.fs.cat_file(path, start=i * self.bs,
                                                     end=min((i + 1) * self.bs, self.size(path)))
                    break
                except Exception:  # noqa: BLE001
                    if attempt == 5:
                        raise
                    time.sleep(2 ** attempt)
            if len(self.cache) > self.nmax:
                self.cache.popitem(last=False)
        return self.cache[k]

    def cat_file(self, path, start=None, end=None, **kw):
        start = start or 0
        end = self.size(path) if end is None else end
        if end <= start:
            return b""
        out = []
        for i in range(start // self.bs, (end - 1) // self.bs + 1):
            b = self._block(path, i)
            out.append(b[max(start - i * self.bs, 0):min(end - i * self.bs, len(b))])
        return b"".join(out)


_tls = None


def _om_fs():
    import threading

    import s3fs

    global _tls
    if _tls is None:
        _tls = threading.local()
    if not hasattr(_tls, "fs"):
        _tls.fs = _BlockFS(s3fs.S3FileSystem(anon=True, client_kwargs={"region_name": "us-west-2"}))
    return _tls.fs


def _om_index(model):
    m = OM_MODELS[model]
    lat = -90.0 + m["d"] * np.arange(m["nlat"])
    lon = -180.0 + m["d"] * np.arange(m["nlon"])
    h = m["d"] / 2 + 1e-6  # cells (centre +- d/2) that intersect DOMAIN
    iy = np.where((lat > DOMAIN[1] - h) & (lat < DOMAIN[3] + h))[0]
    ix = np.where((lon > DOMAIN[0] - h) & (lon < DOMAIN[2] + h))[0]
    return slice(iy[0], iy[-1] + 1), slice(ix[0], ix[-1] + 1), np.round(lat[iy], 4), np.round(lon[ix], 4)


_seg_cache: dict = {}


def _om_segments(model, var):
    """List of (start_epoch_hour, n_hours, key) for year_*.om and chunk_*.om files."""
    import calendar
    import datetime as dt

    k = (model, var)
    if k in _seg_cache:
        return _seg_cache[k]
    fs = _om_fs().fs
    names = [p.rsplit("/", 1)[1] for p in fs.ls(f"{OM_BUCKET}/{OM_MODELS[model]['path']}/{var}/")]
    segs = []
    for n in names:
        if n.startswith("year_"):
            y = int(n[5:9])
            h0 = int(calendar.timegm(dt.date(y, 1, 1).timetuple()) // 3600)
            segs.append((h0, (366 if calendar.isleap(y) else 365) * 24, n, 0))
        elif n.startswith("chunk_"):
            c = int(n[6:-3])
            segs.append((c * 504, 504, n, 1))
    segs.sort(key=lambda s: (s[3], s[0]))  # prefer year files
    _seg_cache[k] = segs
    return segs


def _om_read_hours(model, var, h0, h1):
    """Hourly data (ny, nx, h1-h0) for epoch hours [h0, h1); NaN where no file covers."""
    import omfiles

    sy, sx, la, lo = _om_index(model)
    fs = _om_fs()
    out = np.full((len(la), len(lo), h1 - h0), np.nan, "float32")
    segs = _om_segments(model, var)
    h = h0
    while h < h1:
        seg = next((s for s in segs if s[0] <= h < s[0] + s[1]), None)
        if seg is None:
            h += 1
            continue
        e = min(h1, seg[0] + seg[1])
        path = f"{OM_BUCKET}/{OM_MODELS[model]['path']}/{var}/{seg[2]}"
        r = omfiles.OmFileReader.from_fsspec(fs, path)
        nt = r.shape[2]
        a0, a1 = h - seg[0], min(e - seg[0], nt)
        if a1 > a0:
            out[:, :, h - h0:h - h0 + (a1 - a0)] = r.read_array((sy, sx, slice(a0, a1)))
        r.close()
        h = e
    return out


def _om_meta_end(model):
    import json

    j = json.loads(_om_fs().fs.cat_file(f"{OM_BUCKET}/{OM_MODELS[model]['path']}/static/meta.json"))
    return int(j["data_end_time"]) // 3600


def _om_daily(name, year, end_hour):
    import calendar
    import datetime as dt

    model, ovars, kind, agg = OM_VARS[name][:4]
    h0 = int(calendar.timegm(dt.date(year, 1, 1).timetuple()) // 3600)
    nd = 366 if calendar.isleap(year) else 365
    off = 1 if kind == "prev" else 0
    h1 = min(h0 + nd * 24 + off, end_hour + 1)
    nd_ok = (h1 - h0 - off) // 24
    if nd_ok <= 0:
        return None
    arrs = [_om_read_hours(model, v, h0, h1) for v in ovars]
    a = np.sqrt(arrs[0] ** 2 + arrs[1] ** 2) if agg == "speed" else arrs[0]
    a = a[:, :, off:off + nd_ok * 24].reshape(a.shape[0], a.shape[1], nd_ok, 24)
    f = {"mean": np.mean, "speed": np.mean, "sum": np.sum, "min": np.min, "max": np.max}[agg]
    d = f(a, axis=3).astype("float32")  # NaN propagates: incomplete days stay NaN
    return np.moveaxis(d, 2, 0)  # (day, lat, lon)


def era5land(names=None):
    import datetime as dt
    from concurrent.futures import ThreadPoolExecutor

    import pandas as pd
    import xarray as xr

    d = RAW / "openmeteo_era5"
    names = names or list(OM_VARS)
    ends = {m: _om_meta_end(m) for m in OM_MODELS}
    last_year = max(dt.datetime.fromtimestamp(e * 3600, dt.timezone.utc).replace(tzinfo=None).year for e in ends.values())
    log("ERA5 data end:", {m: str(dt.datetime.fromtimestamp(e * 3600, dt.timezone.utc).replace(tzinfo=None)) for m, e in ends.items()})
    # derive daily per variable-year, cached as .npy (resumable)
    jobs = []
    for n in names:
        for y in range(ERA5_START, last_year + 1):
            f = d / "daily_cache" / n / f"{y}.npy"
            # the last (incomplete) year is always recomputed
            if f.exists() and y < last_year:
                continue
            jobs.append((n, y, f))
    # group so that variables sharing an open-meteo source don't re-read twice in parallel
    t0 = time.time()

    def run(job):
        n, y, f = job
        a = _om_daily(n, y, ends[OM_VARS[n][0]])
        if a is not None:
            f.parent.mkdir(parents=True, exist_ok=True)
            np.save(f.with_suffix(".tmp.npy"), a)
            os.replace(f.with_suffix(".tmp.npy"), f)
        return n, y

    with ThreadPoolExecutor(2) as ex:
        for i, (n, y) in enumerate(ex.map(run, jobs), 1):
            if i % 25 == 0 or i == len(jobs):
                log(f"era5 {i}/{len(jobs)} {n} {y} {time.time() - t0:.0f}s")
    # assemble one NetCDF per model grid
    CLIM.mkdir(parents=True, exist_ok=True)
    for model, m in OM_MODELS.items():
        sy, sx, la, lo = _om_index(model)
        vs = [n for n in OM_VARS if OM_VARS[n][0] == model]
        data = {}
        for n in vs:
            parts = [np.load(f) for y in range(ERA5_START, last_year + 1)
                     if (f := d / "daily_cache" / n / f"{y}.npy").exists()]
            if parts:
                data[n] = np.concatenate(parts)
        if not data:
            continue
        nt = min(len(v) for v in data.values())
        time_ = pd.date_range(f"{ERA5_START}-01-01", periods=nt, freq="D")
        ds = xr.Dataset(coords={"time": time_, "latitude": ("latitude", la, {"units": "degrees_north"}),
                                "longitude": ("longitude", lo, {"units": "degrees_east"})})
        for n, a in data.items():
            ds[n] = (("time", "latitude", "longitude"), a[:nt],
                     {"units": OM_VARS[n][4], "long_name": OM_VARS[n][5],
                      "open_meteo_variable": ",".join(OM_VARS[n][1]),
                      "daily_window_utc": "01-24 h (preceding-hour values)" if OM_VARS[n][2] == "prev" else "00-23 h"})
        try:
            import omfiles

            r = omfiles.OmFileReader.from_fsspec(_om_fs(), f"{OM_BUCKET}/{m['path']}/static/HSURF.om")
            ds["orography"] = (("latitude", "longitude"), r.read_array((sy, sx)).astype("float32"),
                               {"units": "m", "long_name": "model surface height (Open-Meteo HSURF)"})
        except Exception as e:  # noqa: BLE001
            log("no HSURF", e)
        ds.attrs.update(
            title=f"{'ERA5-Land 0.1 deg' if model == 'era5land' else 'ERA5 0.25 deg'} daily aggregates for DOMAIN",
            source=f"Open-Meteo mirror of Copernicus {model.upper()} hourly data, s3://{OM_BUCKET}/{m['path']}/",
            domain=str(DOMAIN), grid_rule="grid cells (centre +- d/2) intersecting DOMAIN",
            licence="Copernicus licence (C3S): 'Contains modified Copernicus Climate Change Service information'; Open-Meteo data CC BY 4.0",
            processed=f"{TODAY} voda.download.grids era5land", time_zone="UTC days")
        enc = {v: {"zlib": True, "complevel": 5, "dtype": "float32",
                   **({"chunksizes": (366, len(la), len(lo))} if ds[v].ndim == 3 else {})}
               for v in ds.data_vars}
        enc["time"] = {"units": "days since 1950-01-01", "dtype": "int32"}
        out = CLIM / m["out"]
        ds.to_netcdf(out.with_suffix(".nc.part"), engine="netcdf4", encoding=enc)
        os.replace(out.with_suffix(".nc.part"), out)
        log("wrote", out)
    era5_et0()
    _era5_manifest(d, ends)
    era5_summary()


def _era5_manifest(d, ends):
    import datetime as dt

    lines = "\n".join(f"* `{n}` <- {OM_VARS[n][0]}: {', '.join(OM_VARS[n][1])} ({OM_VARS[n][2]}, "
                      f"{OM_VARS[n][3]}, {OM_VARS[n][4]})" for n in OM_VARS)
    write_manifest(d, f"""
# ERA5-Land / ERA5 daily aggregates via the Open-Meteo AWS mirror

Processed {TODAY} by `python -m voda.download.grids era5land`. No CDS API key was available.

* Source: Open-Meteo open-data bucket on AWS (anonymous): https://openmeteo.s3.amazonaws.com/
  - s3://openmeteo/data/copernicus_era5_land/<variable>/year_YYYY.om and chunk_N.om (0.1 deg, hourly)
  - s3://openmeteo/data/copernicus_era5/<variable>/year_YYYY.om and chunk_N.om (0.25 deg, hourly)
  `.om` = Open-Meteo file format (read with the `omfiles` python package, byte-range requests).
  year files 1950..~2021, then 3-week `chunk_N` files (epoch hours N*504 ...) to present.
* Data end (meta.json data_end_time): """ + ", ".join(
        f"{m} {dt.datetime.fromtimestamp(e * 3600, dt.timezone.utc).replace(tzinfo=None):%Y-%m-%d %H:00} UTC" for m, e in ends.items()) + """
* Underlying data: Copernicus Climate Change Service (C3S) ERA5-Land hourly (Munoz-Sabater et
  al. 2021, doi:10.5194/essd-13-4349-2021; CDS doi:10.24381/cds.e2161bac) and ERA5 hourly
  single levels (Hersbach et al. 2020, doi:10.1002/qj.3803; doi:10.24381/cds.adbb2d47),
  re-encoded by Open-Meteo (lossy scale/offset compression; e.g. temperatures to ~0.05 K).
* Licence: C3S/Copernicus licence - attribution "Contains modified Copernicus Climate Change
  Service information 2026"; Open-Meteo redistributes under CC BY 4.0 ("Weather data by
  Open-Meteo.com", https://open-meteo.com/).
* IMPORTANT: the Open-Meteo ERA5-Land mirror contains only temperature_2m, dew_point_2m,
  soil_moisture_* (4 layers), soil_temperature_*, snow_depth. Precipitation, snowfall,
  radiation and wind therefore come from ERA5 (0.25 deg). NOT available from this source:
  potential evaporation, total evaporation, runoff, snow water equivalent (only snow depth).

## Variables (daily, UTC days)
""" + lines + """

## Processing
* Grid cells whose cell (centre +- d/2) intersects DOMAIN: ERA5-Land 23 lat x 41 lon
  (48.2..50.4 N, 14.7..18.7 E); ERA5 10 lat x 17 lon (48.25..50.5 N, 14.75..18.75 E).
* Daily values from hourly: instantaneous variables over 00..23 UTC; preceding-hour
  accumulations/means (precipitation, snowfall, shortwave radiation) over 01..24 UTC so that
  each day collects 00-24 UTC fluxes. Days with any missing hour are NaN.
* Per-variable/year daily arrays cached under daily_cache/<var>/<year>.npy (resumable), then
  assembled to data/interim/climate/era5land_daily_domain.nc (0.1 deg) and
  data/interim/climate/era5_daily_domain.nc (0.25 deg), NetCDF4 zlib 5, chunks (366, lat, lon),
  each with the model orography (HSURF).
* Derived `et0_fao56` (in the ERA5-Land file): FAO-56 Penman-Monteith reference ET (Allen et
  al. 1998) from ERA5-Land t2m_max/t2m_min/d2m_mean and ERA5 ssrd/ws10 bilinearly interpolated
  to 0.1 deg; G = 0, u2 = 0.748 u10, Rso from model orography. This is a substitute for the
  missing ERA5-Land potential evaporation, not an ECMWF product.
""")


def era5_et0():
    """FAO-56 Penman-Monteith reference ET0 (mm/day) on the ERA5-Land 0.1 deg grid.

    Inputs: ERA5-Land t2m_max/t2m_min/d2m_mean (0.1 deg) and ERA5 ssrd_mean, ws10_mean (0.25 deg,
    bilinearly interpolated to 0.1 deg, nearest at the edge). Added as variable et0_fao56 to
    era5land_daily_domain.nc. (ERA5(-Land) potential evaporation itself is not on the mirror.)
    """
    import xarray as xr

    fl, fe = CLIM / "era5land_daily_domain.nc", CLIM / "era5_daily_domain.nc"
    dl = xr.load_dataset(fl)
    if "et0_fao56" in dl:
        log("skip et0")
        return
    de = xr.open_dataset(fe)
    t = dl.time.values[: min(dl.sizes["time"], de.sizes["time"])]
    dl = dl.sel(time=t)
    e = de[["ssrd_mean", "ws10_mean"]].sel(time=t)
    tgt = dict(latitude=dl.latitude, longitude=dl.longitude)
    ei = e.interp(**tgt, method="linear")
    ei = ei.fillna(e.interp(**tgt, method="nearest", kwargs={"fill_value": "extrapolate"}))
    tx, tn, td = dl.t2m_max, dl.t2m_min, dl.d2m_mean
    z = dl.orography.fillna(300.0)
    P = 101.3 * ((293.0 - 0.0065 * z) / 293.0) ** 5.26
    gam = 0.000665 * P
    T = (tx + tn) / 2
    e0 = lambda x: 0.6108 * np.exp(17.27 * x / (x + 237.3))  # noqa: E731
    delta = 4098 * e0(T) / (T + 237.3) ** 2
    es = (e0(tx) + e0(tn)) / 2
    ea = np.minimum(e0(td), es)
    rs = ei.ssrd_mean * 0.0864  # W/m2 daily mean -> MJ/m2/day
    doy = dl.time.dt.dayofyear
    phi = np.deg2rad(dl.latitude)
    dr = 1 + 0.033 * np.cos(2 * np.pi / 365 * doy)
    dec = 0.409 * np.sin(2 * np.pi / 365 * doy - 1.39)
    ws = np.arccos(np.clip(-np.tan(phi) * np.tan(dec), -1, 1))
    ra = 24 * 60 / np.pi * 0.0820 * dr * (ws * np.sin(phi) * np.sin(dec) + np.cos(phi) * np.cos(dec) * np.sin(ws))
    rso = (0.75 + 2e-5 * z) * ra
    rnl = 4.903e-9 * ((tx + 273.16) ** 4 + (tn + 273.16) ** 4) / 2 * (0.34 - 0.14 * np.sqrt(ea)) * \
        (1.35 * np.minimum(rs / rso, 1.0) - 0.35)
    rn = 0.77 * rs - rnl
    u2 = ei.ws10_mean * 4.87 / np.log(67.8 * 10 - 5.42)
    et0 = (0.408 * delta * rn + gam * 900 / (T + 273) * u2 * (es - ea)) / (delta + gam * (1 + 0.34 * u2))
    dl["et0_fao56"] = et0.clip(min=0).astype("float32").transpose("time", "latitude", "longitude")
    dl["et0_fao56"].attrs = {"units": "mm day-1", "long_name": "FAO-56 Penman-Monteith reference "
                             "evapotranspiration (Allen et al. 1998) from ERA5-Land T/Td + ERA5 ssrd, wind",
                             "note": "derived, G=0, albedo 0.23, u2=0.748*u10"}
    enc = {v: {"zlib": True, "complevel": 5, "dtype": "float32",
               **({"chunksizes": (366, dl.sizes["latitude"], dl.sizes["longitude"])} if dl[v].ndim == 3 else {})}
           for v in dl.data_vars}
    enc["time"] = {"units": "days since 1950-01-01", "dtype": "int32"}
    de.close()
    dl.to_netcdf(fl.with_suffix(".nc.part"), engine="netcdf4", encoding=enc)
    os.replace(fl.with_suffix(".nc.part"), fl)
    log("added et0_fao56 to", fl)


def era5_summary():
    import xarray as xr

    for f in (CLIM / "era5land_daily_domain.nc", CLIM / "era5_daily_domain.nc"):
        if not f.exists():
            continue
        ds = xr.open_dataset(f)
        print(f"{f.name}: {dict(ds.sizes)} {str(ds.time.values[0])[:10]}..{str(ds.time.values[-1])[:10]} "
              f"{f.stat().st_size / 1e6:.1f} MB")
        for v in ds.data_vars:
            a = ds[v]
            if "time" in a.dims and v.endswith("_sum"):
                yr = a.sel(time=slice("1961", "2024")).resample(time="YS").sum().mean()
                print(f"   {v:14s} annual mean (1961-2024, areal) = {float(yr):.0f}  nan={float(a.isnull().mean()):.3f}")
            else:
                print(f"   {v:14s} mean={float(a.mean()):.3f} min={float(a.min()):.3f} max={float(a.max()):.3f}")
        ds.close()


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
