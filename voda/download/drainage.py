"""Official tile-drainage areas (MZe LPIS layer "Meliorace") as a 25 m raster mask.

    python -I voda/download/drainage.py [caps|download|mask|lapv|all]     (default: all)

Source: MZe LPIS public WMS https://mze.gov.cz/public/app/wms/plpis.fcgi , layer
MELIORACE_WMS ("Meliorace - aktuální"). No WFS for this layer exists (plpis_wfs.fcgi and the
WFS of plpis/public_podklad/public_DPB_PB_OPV list no melioration feature type; the
GetFeature link in the layer metadata answers "TYPENAME doesn't exist"), so the layer is
rendered as images:

* caps: GetCapabilities of the four LPIS services + layer metadata -> data/raw/drainage/caps/
* download: GetMap tiles in EPSG:5514 at 8 m/pixel (the layer has MaxScaleDenominator
  30100; 8 m/px stays safely below it), 3200 px with a
  64 px overlap, transparent PNG. The default style is an outline + hatch symbol, so an
  SLD_BODY with a solid fill is sent instead (MapServer honours it). Only tiles that
  touch the Czech part of the model domain are requested. Raw PNGs go to
  data/raw/drainage/wms_meliorace/ (existing files are skipped). Max 2 parallel
  requests, short pause, generic User-Agent.
* mask: each PNG -> binary (alpha >= 128), 3x3 closing (removes the 1-px anti-aliasing
  gaps between adjacent plots), reprojected with area averaging to the 25 m EPSG:3035
  grid of data/interim/grids/landcover_25m.tif (only cells whose centre lies in the
  tile core are written). Output data/interim/drainage_mask_25m.tif, uint8,
  1 = drained (drained fraction of the cell >= 0.5), 0 = not drained, 255 = no tile.
* lapv: the Generel LAPV PDFs (2020 update and the 2011 edition) from the MZe portal
  -> data/raw/drainage/lapv_pdf/ (parsed separately into data/human/lapv_sites.csv).

Downloaded PNGs are untrusted: run with `python -I` (this file is self-contained).
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/drainage/wms_meliorace"
GRID = ROOT / "data/interim/grids/landcover_25m.tif"
UNITS = ROOT / "data/model/units.gpkg"
OUT = ROOT / "data/interim/drainage_mask_25m.tif"

WMS = "https://mze.gov.cz/public/app/wms/plpis.fcgi"
LAYER = "MELIORACE_WMS"
RES = 8.0          # m/pixel in EPSG:5514
NPX = 3200         # WMS MaxWidth/MaxHeight is 3400
OVL = 64           # overlap in pixels on each side
CORE = NPX - 2 * OVL
UA = {"User-Agent": "voda-morava-research/0.1"}
PAUSE = 0.5
SLD = ('<StyledLayerDescriptor version="1.0.0" xmlns="http://www.opengis.net/sld" '
       'xmlns:ogc="http://www.opengis.net/ogc"><NamedLayer><Name>' + LAYER + '</Name><UserStyle>'
       '<FeatureTypeStyle><Rule><PolygonSymbolizer><Fill><CssParameter name="fill">#ff0000</CssParameter>'
       '</Fill></PolygonSymbolizer></Rule></FeatureTypeStyle></UserStyle></NamedLayer></StyledLayerDescriptor>')


def tiles():
    """(ix, iy, core bounds, request bounds) of all tiles touching the Czech part of the domain."""
    import geopandas as gpd
    import rasterio
    from rasterio.warp import transform_bounds
    from shapely.geometry import box

    with rasterio.open(GRID) as g:
        x0, y0, x1, y1 = transform_bounds(g.crs, "EPSG:5514", *g.bounds, densify_pts=51)
    u = gpd.read_file(UNITS, engine="pyogrio")
    cz = u[u.foreign_frac < 0.999].to_crs(5514).union_all().buffer(2000)
    step = CORE * RES
    out = []
    nx, ny = int(np.ceil((x1 - x0) / step)), int(np.ceil((y1 - y0) / step))
    for iy in range(ny):
        for ix in range(nx):
            cb = (x0 + ix * step, y0 + iy * step, x0 + (ix + 1) * step, y0 + (iy + 1) * step)
            if not cz.intersects(box(*cb)):
                continue
            rb = (cb[0] - OVL * RES, cb[1] - OVL * RES, cb[2] + OVL * RES, cb[3] + OVL * RES)
            out.append((ix, iy, cb, rb))
    return out


def _get_tile(t, s):
    ix, iy, _, rb = t
    dest = RAW / f"tile_{ix:02d}_{iy:02d}.png"
    if dest.exists() and dest.stat().st_size > 0:
        return "skip"
    p = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": LAYER, "STYLES": "",
         "CRS": "EPSG:5514", "BBOX": ",".join(f"{v:.1f}" for v in rb), "WIDTH": NPX, "HEIGHT": NPX,
         "FORMAT": "image/png", "TRANSPARENT": "TRUE", "SLD_BODY": SLD}
    for i in range(4):
        try:
            r = s.get(WMS, params=p, timeout=180)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/png"):
                tmp = dest.with_suffix(".part")
                tmp.write_bytes(r.content)
                tmp.rename(dest)
                time.sleep(PAUSE)
                return "ok"
            last = f"{r.status_code} {r.headers.get('content-type')} {r.text[:200]!r}"
        except requests.RequestException as e:
            last = repr(e)
        time.sleep(5 * (i + 1))
    return "fail:" + last


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    ts = tiles()
    print(f"{len(ts)} tiles")
    s = requests.Session()
    s.headers.update(UA)
    with ThreadPoolExecutor(2) as ex:
        for t, res in zip(ts, ex.map(lambda t: _get_tile(t, s), ts)):
            if res != "skip":
                print(t[0], t[1], res, flush=True)


def mask():
    import rasterio
    from PIL import Image
    from rasterio.transform import from_origin
    from rasterio.warp import reproject, Resampling, transform as wtransform, transform_bounds
    from rasterio.windows import from_bounds
    from scipy import ndimage

    Image.MAX_IMAGE_PIXELS = NPX * NPX + 1
    with rasterio.open(GRID) as g:
        prof = g.profile.copy()
        H, W, T, crs = g.height, g.width, g.transform, g.crs
    frac = np.full((H, W), np.nan, dtype="float32")
    for ix, iy, cb, rb in tiles():
        f = RAW / f"tile_{ix:02d}_{iy:02d}.png"
        if not f.exists():
            print("missing", f.name)
            continue
        a = np.asarray(Image.open(f).convert("RGBA"))[..., 3] >= 128
        if a.shape != (NPX, NPX):
            print("bad shape", f.name, a.shape)
            continue
        if a.any():
            a = ndimage.binary_closing(a, structure=np.ones((3, 3), bool), border_value=0) | a
        src_t = from_origin(rb[0], rb[3], RES, RES)
        # destination window covering the tile core
        b = transform_bounds("EPSG:5514", crs, *cb, densify_pts=21)
        win = from_bounds(*b, transform=T).round_offsets().round_lengths()
        r0, c0 = max(int(win.row_off), 0), max(int(win.col_off), 0)
        r1, c1 = min(int(win.row_off + win.height) + 1, H), min(int(win.col_off + win.width) + 1, W)
        if r1 <= r0 or c1 <= c0:
            continue
        dt = T * T.translation(c0, r0)
        dst = np.full((r1 - r0, c1 - c0), np.nan, dtype="float32")
        reproject(a.astype("float32"), dst, src_transform=src_t, src_crs="EPSG:5514", dst_transform=dt,
                  dst_crs=crs, resampling=Resampling.average, dst_nodata=np.nan)
        rr, cc = np.mgrid[r0:r1, c0:c1]
        xs = T.c + (cc + 0.5) * T.a
        ys = T.f + (rr + 0.5) * T.e
        X, Y = wtransform(crs, "EPSG:5514", xs.ravel(), ys.ravel())
        X, Y = np.asarray(X).reshape(xs.shape), np.asarray(Y).reshape(xs.shape)
        core = (X >= cb[0]) & (X < cb[2]) & (Y >= cb[1]) & (Y < cb[3]) & np.isfinite(dst)
        sub = frac[r0:r1, c0:c1]
        sub[core] = dst[core]
    out = np.where(np.isnan(frac), 255, (frac >= 0.5).astype("uint8")).astype("uint8")
    prof.update(dtype="uint8", nodata=255, count=1, compress="deflate", predictor=1, tiled=True,
                blockxsize=512, blockysize=512)
    with rasterio.open(OUT, "w", **prof) as d:
        d.write(out, 1)
        d.update_tags(source=f"{WMS} layer {LAYER} (MZe LPIS, 'Meliorace - aktuální'), rendered at "
                             f"{RES} m/px EPSG:5514, solid-fill SLD", meaning="1 = drained fraction >= 0.5")
    print("written", OUT, "drained cells", int((out == 1).sum()), "ha", (out == 1).sum() * 625 / 1e4,
          "| fraction-sum ha", float(np.nansum(frac)) * 625 / 1e4)


CAPS = {
    "public_podklad.xml": "https://mze.gov.cz/public/app/wms/public_podklad.fcgi?SERVICE=WMS&REQUEST=GetCapabilities",
    "plpis.xml": "https://mze.gov.cz/public/app/wms/plpis.fcgi?SERVICE=WMS&REQUEST=GetCapabilities",
    "public_DPB_PB_OPV.xml": "https://mze.gov.cz/public/app/wms/public_DPB_PB_OPV.fcgi?SERVICE=WMS&REQUEST=GetCapabilities",
    "plpis_wfs.xml": "https://mze.gov.cz/public/app/wms/plpis_wfs.fcgi?SERVICE=WFS&REQUEST=GetCapabilities",
    "meliorace_metadata.xml": "https://mze.gov.cz/public/app/wms/plpis.fcgi?language=eng&request=GetMetadata&layer=MELIORACE_WMS",
}
LAPV = {  # page: /public/portal/mze/voda/osveta-a-publikace/publikace-a-dokumenty/ostatni/generel-uzemi-chranenych-pro-akumulaci-2
    "generel_lapv_2020.pdf": "https://mze.gov.cz/public/portal/mze/-q361575---2lu6Isnq/generel-uzemi-chranenych-pro-akumulaci?_linka=a544806",
    "generel_lapv_a281513.pdf": "https://mze.gov.cz/public/portal/mze/-q357139---3xsF07T-/generel-uzemi-chranenych-pro-akumulaci?_linka=a281513",
}


def _fetch_all(files: dict, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update(UA)
    for name, url in files.items():
        dest = folder / name
        if dest.exists() and dest.stat().st_size > 0:
            continue
        r = s.get(url, timeout=600)
        print(name, r.status_code, r.headers.get("content-type"), len(r.content))
        if r.status_code == 200:
            tmp = dest.with_suffix(".part")
            tmp.write_bytes(r.content)
            tmp.rename(dest)
        time.sleep(1)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("caps", "all"):
        _fetch_all(CAPS, ROOT / "data/raw/drainage/caps")
    if what in ("lapv", "all"):
        _fetch_all(LAPV, ROOT / "data/raw/drainage/lapv_pdf")
    if what in ("download", "all"):
        download()
    if what in ("mask", "all"):
        mask()
