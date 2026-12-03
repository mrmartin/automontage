"""Zonal attributes of catchment units (and stream reaches) from the rasters and drainage polygons.

    python -m voda.prep.attrs [units|reaches]

units   -> data/model/unit_attrs.parquet : elev, slope, land-class fractions (6 model classes),
           drained fractions, soil water capacity and texture, forest loss by year
reaches -> data/model/reach_attrs.parquet: the 6 class fractions and mean elevation of each
           reach's direct catchment (from reach_catchments_25m.tif)
"""
from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio import features
from rasterio.windows import Window

ROOT = Path(__file__).resolve().parents[2]
GR = ROOT / "data/interim/grids"
MODEL = ROOT / "data/model"

# ESA WorldCover code -> model class (0 forest, 1 grass, 2 cropland, 4 built-up, 5 water/wetland)
WC2CLASS = {10: 0, 20: 1, 30: 1, 40: 2, 50: 4, 60: 1, 70: 1, 80: 5, 90: 5, 95: 5, 100: 1}


def _zones_like(src, gdf, col):
    shapes = ((geom, int(v)) for geom, v in zip(gdf.geometry, gdf[col]))
    return features.rasterize(shapes, out_shape=(src.height, src.width), transform=src.transform,
                              fill=-1, dtype="int32")


def _drain_raster(src) -> np.ndarray:
    """Tile-drained area on the land-cover grid.

    Preferred: the official MZe "Meliorace" layer rasterised by voda.download.drainage
    (data/interim/drainage_mask_25m.tif, same grid as the land cover). Fallback: polygons in
    data/interim/drainage_poz.gpkg (the canal-buffer proxy). Zeros if neither exists.
    """
    out = np.zeros((src.height, src.width), "uint8")
    m = ROOT / "data/interim/drainage_mask_25m.tif"
    if m.exists():
        with rasterio.open(m) as d:
            assert d.shape == (src.height, src.width) and d.transform == src.transform, "drainage mask grid differs"
            return (d.read(1) == 1).astype("uint8")
    p = ROOT / "data/interim/drainage_poz.gpkg"
    if not p.exists():
        print("WARNING: no drainage layer - drained fraction set to 0")
        return out
    print("NOTE: official drainage mask missing - using the canal-buffer proxy", p.name)
    g = gpd.read_file(p, engine="pyogrio").to_crs(src.crs)
    g = g[~g.geometry.is_empty & g.geometry.notna()]
    features.rasterize(((geom, 1) for geom in g.geometry), out=out, transform=src.transform)
    return out


def _class_fractions(zones, lc, drained, n):
    """Per-zone fractions of the 6 model classes (cropland split by drainage)."""
    lut = np.full(256, 1, np.int8)
    for code, k in WC2CLASS.items():
        lut[code] = k
    cls = lut[lc]
    cls[(cls == 2) & (drained == 1)] = 3
    ok = (zones >= 0) & (lc > 0)
    counts = np.bincount(zones[ok].astype(np.int64) * 6 + cls[ok], minlength=n * 6).reshape(n, 6).astype(float)
    tot = counts.sum(1, keepdims=True)
    frac = np.divide(counts, tot, out=np.zeros_like(counts), where=tot > 0)
    dr_grass = np.bincount(zones[ok & (cls == 1) & (drained == 1)], minlength=n) / np.clip(tot[:, 0], 1, None)
    return frac, tot[:, 0], dr_grass


def _zonal_mean(path, gdf, col, n, band=1, valid=lambda a: np.isfinite(a)):
    with rasterio.open(path) as src:
        z = _zones_like(src, gdf.to_crs(src.crs), col)
        a = src.read(band).astype("float64")
        nod = src.nodata
    ok = (z >= 0) & valid(a)
    if nod is not None:
        ok &= a != nod
    s = np.bincount(z[ok], weights=a[ok], minlength=n)
    c = np.bincount(z[ok], minlength=n)
    return np.divide(s, c, out=np.full(n, np.nan), where=c > 0)


def _fill_nearest(vals, x, y):
    from scipy.spatial import cKDTree
    bad = ~np.isfinite(vals)
    if bad.any() and (~bad).any():
        t = cKDTree(np.c_[x[~bad], y[~bad]])
        vals = vals.copy()
        vals[bad] = vals[~bad][t.query(np.c_[x[bad], y[bad]])[1]]
    return vals


def units():
    u = gpd.read_file(MODEL / "units.gpkg", engine="pyogrio")
    n = len(u)
    out = pd.DataFrame({"uid": u.uid.values})
    with rasterio.open(GR / "landcover_25m.tif") as src:
        z = _zones_like(src, u.to_crs(src.crs), "uid")
        lc = src.read(1)
        dr = _drain_raster(src)
    frac, npx, dr_grass = _class_fractions(z, lc, dr, n)
    for k, name in enumerate(["forest", "grass", "crop", "crop_drained", "builtup", "water"]):
        out[f"f_{name}"] = frac[:, k]
    out["f_grass_drained"] = dr_grass
    out["drained_frac"] = np.bincount(z[(z >= 0) & (dr == 1)], minlength=n) / np.clip(npx, 1, None)
    del lc, dr, z
    out["elev"] = _fill_nearest(_zonal_mean(GR / "dem_30m.tif", u, "uid", n, valid=lambda a: a > -100), u.x.values, u.y.values)
    # elevation spread (for snow) and mean slope from the 100 m DEM
    with rasterio.open(GR / "dem_100m.tif") as src:
        z = _zones_like(src, u.to_crs(src.crs), "uid")
        d = src.read(1).astype("float64")
        gy, gx = np.gradient(d, src.res[1], src.res[0])
        sl = np.hypot(gx, gy)
        ok = (z >= 0) & (d > -100)
        cnt = np.clip(np.bincount(z[ok], minlength=n), 1, None)
        out["slope"] = np.bincount(z[ok], weights=sl[ok], minlength=n) / cnt
        m = np.bincount(z[ok], weights=d[ok], minlength=n) / cnt
        out["elev_sd"] = np.sqrt(np.clip(np.bincount(z[ok], weights=d[ok] ** 2, minlength=n) / cnt - m ** 2, 0, None))
    for name, fn, band in (("awc_mm", "soil_awc_250m.tif", 1), ("awc200_mm", "soil_awc_250m.tif", 2)):
        p = GR / fn
        if p.exists():
            with rasterio.open(p) as src:
                if band > src.count:
                    continue
            out[name] = _fill_nearest(_zonal_mean(p, u, "uid", n, band=band, valid=lambda a: a > 0), u.x.values, u.y.values)
    for prop in ("clay", "sand", "silt", "soc", "cfvo", "ksat", "fc", "wp", "sat"):
        for p in sorted(GR.glob(f"soil_{prop}_250m.tif")):
            with rasterio.open(p) as src:
                nb = src.count
            # depth-weighted mean of the top metre (bands 1..5 = 0-5,5-15,15-30,30-60,60-100 cm)
            w = np.array([5, 10, 15, 30, 40], float)[:nb]
            v = np.zeros(n)
            for b in range(len(w)):
                v += w[b] * _fill_nearest(_zonal_mean(p, u, "uid", n, band=b + 1, valid=lambda a: a > 0), u.x.values, u.y.values)
            out[prop] = v / w.sum()
    out.to_parquet(MODEL / "unit_attrs.parquet", index=False)
    a = u.area_km2.values
    print("units:", n)
    print("area-weighted class fractions:", {c: round(float((out[c] * a).sum() / a.sum()), 3) for c in out.columns if c.startswith("f_")})
    print("drained share of domain:", round(float((out.drained_frac * a).sum() / a.sum()), 3))
    print(out.describe().T[["mean", "min", "max"]].round(2).to_string())


def reaches():
    r = pd.read_parquet(MODEL / "reaches.parquet")
    n = int(r.rid.max()) + 1
    with rasterio.open(MODEL / "reach_catchments_25m.tif") as zsrc, rasterio.open(GR / "landcover_25m.tif") as lsrc, \
            rasterio.open(GR / "dem_30m.tif") as dsrc:
        assert zsrc.transform == lsrc.transform and zsrc.shape == lsrc.shape, "grids differ: resample first"
        dr = _drain_raster(lsrc)
        counts = np.zeros((n, 6))
        es = np.zeros(n)
        lut = np.full(256, 1, np.int8)
        for code, k in WC2CLASS.items():
            lut[code] = k
        step = 2048
        for row in range(0, zsrc.height, step):
            win = Window(0, row, zsrc.width, min(step, zsrc.height - row))
            z = zsrc.read(1, window=win)
            lc = lsrc.read(1, window=win)
            cls = lut[lc]
            d = dr[row:row + win.height]
            cls[(cls == 2) & (d == 1)] = 3
            ok = (z >= 0) & (lc > 0)
            counts += np.bincount(z[ok].astype(np.int64) * 6 + cls[ok], minlength=n * 6).reshape(n, 6)
            if dsrc.shape == zsrc.shape:
                e = dsrc.read(1, window=win).astype("float64")
                es += np.bincount(z[ok], weights=e[ok], minlength=n)
    tot = counts.sum(1)
    frac = np.divide(counts, tot[:, None], out=np.zeros_like(counts), where=tot[:, None] > 0)
    out = pd.DataFrame(frac, columns=["f_forest", "f_grass", "f_crop", "f_crop_drained", "f_builtup", "f_water"])
    out.insert(0, "rid", np.arange(n))
    out["cells"] = tot
    out["elev"] = np.divide(es, tot, out=np.full(n, np.nan), where=tot > 0)
    out.to_parquet(MODEL / "reach_attrs.parquet", index=False)
    print("reaches:", n, "with cells:", int((tot > 0).sum()))


if __name__ == "__main__":
    for what in (sys.argv[1:] or ["units"]):
        {"units": units, "reaches": reaches}[what]()
