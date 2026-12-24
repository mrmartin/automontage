"""Soils of the Morava basin: water erosion, field blocks, drainage history, compaction, organic carbon, soil care.

    python -m voda.health.soils download   # LPIS field blocks by district, drainage register (mze.gov.cz), about 300 MB
    python -m voda.health.soils fields     # field blocks -> one parquet and a 25 m raster of block numbers
    python -m voda.health.soils slopes     # mean slope of every block on our 25 m elevation grid (first pass)
    python -m voda.health.soils erosion    # RUSLE factors and soil loss on the 25 m grid -> sums per unit
    python -m voda.health.soils drainage   # drained area and regulated streams by year of construction
    python -m voda.health.soils state      # organic carbon, texture, density of arable soils per unit
    python -m voda.health.soils tables     # data/health/soils/*.csv
    python -m voda.health.soils literature # published numbers typed in by hand -> csv

Raw data: data/raw/soils/ (not in git). Results: data/health/soils/ with README.md.

RUSLE: A = R K LS C P, t/ha/year, P = 1.
  R   yearly rain erosivity. Pattern: daily rain of the model (Apr-Oct days of 12.7 mm or more, sum of P^1.7);
      level: 640 MJ mm/(ha h) for the Czech mean (Hanel and others 2016, 96 stations with 10-minute rain).
  K   nomograph of Wischmeier and Smith from SoilGrids texture and organic carbon, 0-15 cm, stones counted.
  LS  Desmet and Govers 1996 with the slope terms of McCool. Water does not cross the edge of a field block.
      Slope length is capped at 300 m (100 m in Austria, where fields are small: assumption).
      Slopes of Czech blocks are scaled to the official mean slope of the block (LPIS), because
      the 25 m grid is 21 % too flat on arable land; the mean factor is used for arable land abroad.
  C   crop values of the Czech handbook (Janecek and others 2012), weighted by the crop areas of each region.
"""
from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/soils"
WORK = RAW / "_work"
OUT = ROOT / "data/health/soils"
GRID = ROOT / "data/interim/grids"
MODEL = ROOT / "data/model"
UA = "voda-morava-research/0.1"
LPIS_DATE = "20261219"
LPIS_URL = "https://mze.gov.cz/public/app/eagriapp/lpisdata"
MELIO_URL = ("https://mze.gov.cz/public/portal/mze/-q333461---dXVl958j/data-melioraci-ve-formatu-shp"
             "?_linka=a474325")
DISTRICTS = {
    3701: "Blansko", 3702: "Brno-město", 3703: "Brno-venkov", 3704: "Břeclav", 3705: "Zlín", 3706: "Hodonín",
    3707: "Jihlava", 3708: "Kroměříž", 3709: "Prostějov", 3710: "Třebíč", 3711: "Uherské Hradiště", 3712: "Vyškov",
    3713: "Znojmo", 3714: "Žďár nad Sázavou", 3801: "Bruntál", 3802: "Frýdek-Místek", 3804: "Nový Jičín",
    3805: "Olomouc", 3808: "Přerov", 3809: "Šumperk", 3810: "Vsetín", 3811: "Jeseník", 3609: "Svitavy",
    3611: "Ústí nad Orlicí", 3603: "Chrudim", 3303: "Jindřichův Hradec", 3304: "Pelhřimov", 3601: "Havlíčkův Brod"}
ZENODO = {3660940: ["Table_1_Erosion_plot_data_Mistelbach_1994-2018.xlsx", "Table_2_Erosion_plot_data_Pixendorf_1997-2015.xlsx",
                    "Table_3_Erosion_plot_data_Pyhra_1994-2018.xlsx"],
          20825203: ["DATA_Nleaching.csv", "KEY_TreatmentsByLysi.csv"]}
STRUCTURE = 3                               # soil structure class in the K nomograph, medium granular: assumption
D = 25.0                                    # grid step, m

# C factor by crop: Janeček and others 2012, Ochrana zemědělské půdy před erozí (Czech handbook)
C_CROP = {
    "winter wheat": 0.12, "winter barley": 0.17, "rye": 0.17, "triticale": 0.17, "spring barley": 0.15,
    "spring wheat": 0.15, "oats": 0.10, "winter rapeseed": 0.22, "grain maize": 0.61, "silage maize": 0.72,
    "sugar beet": 0.44, "potatoes": 0.44, "perennial fodder": 0.015, "annual fodder": 0.02, "pulses": 0.05,
    "sunflower": 0.60, "poppy": 0.50, "vegetables": 0.45, "fallow": 0.05}


# ---------------------------------------------------------------------------------------------------- download
def _get(url, path, check_zip=True, tries=5):
    path.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(tries):
        if path.exists() and (not check_zip or zipfile.is_zipfile(path)):
            return True
        subprocess.run(["curl", "-sL", "-A", UA, "-m", "600", "-o", str(path), url], check=False)
        time.sleep(3)
    return False


def download():
    for c in DISTRICTS:
        f = f"{LPIS_DATE}-{c}-DPB-SHP-A.zip"
        print(f, _get(f"{LPIS_URL}/{f}", RAW / f"lpis_{LPIS_DATE}" / f), flush=True)
    print("drainage register", _get(MELIO_URL, RAW / "meliorace_shp/meliorace.zip"))
    for rec, names in ZENODO.items():
        for n in names:
            print(rec, n, _get(f"https://zenodo.org/records/{rec}/files/{n}?download=1", RAW / f"zenodo_{rec}" / n, False))


# ---------------------------------------------------------------------------------------------------- fields
KEEP = ["ID_DPB", "VYMERA", "KULTURAKOD", "KULTURANAZ", "EKO", "SVAZITOST", "VYSKA", "OKRES_KOD", "EROZOHRO25",
        "geometry"]


def fields():
    import geopandas as gpd
    import rasterio
    from rasterio.features import rasterize
    parts = []
    for c in DISTRICTS:
        z = zipfile.ZipFile(RAW / f"lpis_{LPIS_DATE}/{LPIS_DATE}-{c}-DPB-SHP-A.zip")
        with tempfile.TemporaryDirectory() as t:
            for n in z.namelist():
                zipfile.ZipFile(io.BytesIO(z.read(n))).extractall(t)
            for f in Path(t).glob("*.shp"):
                g = gpd.read_file(f)
                if len(g):
                    parts.append(g.reindex(columns=KEEP).set_crs(g.crs, allow_override=True).to_crs(3035))
        print(c, len(parts), flush=True)
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=3035).drop_duplicates("ID_DPB")
    u = gpd.read_file(MODEL / "units.gpkg")[["uid", "geometry"]].to_crs(3035)
    p = gpd.GeoDataFrame(g[["ID_DPB"]], geometry=g.representative_point(), crs=3035)
    p = gpd.sjoin(p, u, predicate="within").drop_duplicates("ID_DPB").set_index("ID_DPB").uid
    g["uid"] = g.ID_DPB.map(p)
    r = g.geometry.minimum_rotated_rectangle()
    g["perim_m"] = g.length
    g["long_side_m"] = r.exterior.apply(lambda q: np.hypot(*np.diff(np.array(q.coords)[:, :2], axis=0).T).max())
    g["fid"] = np.arange(1, len(g) + 1)
    WORK.mkdir(parents=True, exist_ok=True)
    g.to_parquet(WORK / "fields.parquet")
    with rasterio.open(GRID / "landcover_25m.tif") as s:
        prof = s.profile | dict(dtype="int32", nodata=0, compress="deflate", tiled=True)
        a = rasterize(zip(g.geometry, g.fid), out_shape=s.shape, transform=s.transform, dtype="int32")
    with rasterio.open(WORK / "fields_25m.tif", "w", **prof) as d:
        d.write(a, 1)
    print(len(g), "blocks;", g.VYMERA.sum(), "ha; inside the basin", g.uid.notna().sum())
    print(g.groupby("KULTURANAZ").VYMERA.agg(["size", "sum"]))


# ---------------------------------------------------------------------------------------------------- erosion
def crop_c(years=range(2021, 2026)):
    """C factor of arable land by region: all crops, without wide-row crops, with wide-row crops halved."""
    mix = pd.read_csv(ROOT / "data/veg/crop_mix_cz.csv", index_col=0).loc[list(years)].mean()
    pat = pd.read_csv(ROOT / "data/veg/crop_region_pattern.csv", index_col=0)
    c = pd.Series(C_CROP)
    wide = ["grain maize", "silage maize", "sugar beet", "potatoes", "sunflower"]
    a = pat[mix.index].mul(mix, axis=1)
    f = lambda w, v: (w * v).sum(axis=1) / w.sum(axis=1)                                     # noqa: E731
    v = c[mix.index]
    out = pd.DataFrame({"c": f(a, v), "c_nowide": f(a.drop(columns=wide), v.drop(wide)),
                        "c_mulch": f(a, v.where(~v.index.isin(wide), v * 0.5))})
    out["wide_row_share"] = a[wide].sum(axis=1) / a.sum(axis=1)
    # abroad: the nearest Czech region with similar farming (assumption)
    for k, w in {"AT124": "CZ063", "AT125": "CZ064", "SK010": "CZ064", "SK021": "CZ064", "SK022": "CZ072",
                 "SK031": "CZ072", "PL225": "CZ080"}.items():
        out.loc[k] = out.loc[w]
    return out


def rain_r(y0=1991, y1=2020, expo=1.7, th=12.7, level=640.0):
    """Yearly R per unit, MJ mm/(ha h), and the raw index (sum of daily P^expo, Apr-Oct, P >= th)."""
    import xarray as xr
    d = xr.open_dataset(MODEL / "forcing.nc").P
    t = pd.DatetimeIndex(d.time.values)
    yr, mon = t.year.values, t.month.values
    warm = np.flatnonzero((mon >= 4) & (mon <= 10) & (((yr >= y0) & (yr <= y1)) | ((yr >= 1991) & (yr <= 2020))))
    allyr = np.flatnonzero((yr >= 1991) & (yr <= 2020))
    pa = np.zeros(d.sizes["unit"])
    at = pd.read_parquet(MODEL / "unit_attrs.parquet")

    P = d.values
    pa[:] = P[:, allyr[0]:allyr[-1] + 1].sum(1) / 30
    P, yw = P[:, warm], yr[warm]

    def idx(a, b):
        out = np.zeros(len(P))
        for y in range(a, b + 1):
            x = P[:, yw == y]
            out += (np.where(x >= th, x, 0.0).astype("f8") ** expo).sum(1)
        return out / (b - a + 1)
    i = idx(1991, 2020)
    X = np.c_[np.ones(len(i)), pa, at.elev.values]
    b = np.linalg.lstsq(X, np.log(i), rcond=None)[0]
    i0 = np.exp(b @ [1, 674.0, 430.0])       # a place with the mean rain and altitude of Czechia
    return level * idx(y0, y1) / i0, i0


def k_factor():
    """Soil erodibility, t ha h/(ha MJ mm), 250 m grid, topsoil 0-15 cm."""
    import rasterio
    from scipy.ndimage import distance_transform_edt

    def top(nm):
        with rasterio.open(GRID / f"soil_{nm}_250m.tif") as s:
            a = s.read([1, 2, 3]).astype("f4")
        a[a < -9000] = np.nan
        a = np.average(a, axis=0, weights=[5, 10, 0])            # third layer (15-30 cm) not used
        ij = distance_transform_edt(np.isnan(a), return_distances=False, return_indices=True)
        return a[tuple(ij)]
    clay, sand, silt, soc, st = (top(n) for n in ("clay", "sand", "silt", "soc", "cfvo"))
    t = clay + sand + silt
    clay, sand, silt = 100 * clay / t, 100 * sand / t, 100 * silt / t
    om = np.minimum(soc / 10 * 1.724, 4.0)
    M = (silt + 0.2 * sand) * (100 - clay)
    p = np.select([(sand > 85), (sand > 52) & (clay < 20), (clay < 27), (clay < 35) & (sand > 20), (clay < 40)],
                  [1, 2, 3, 4, 5], 6)
    k = (2.1e-4 * M ** 1.14 * (12 - om) + 3.25 * (STRUCTURE - 2) + 2.5 * (p - 3)) / 100 * 0.1317
    return np.clip(k, 0.005, 0.09) * np.where(st > 10, np.exp(-0.04 * (st - 10)), 1.0)


def _numba():
    from numba import njit

    @njit(cache=True)
    def smooth(z, lab):
        n, m = z.shape
        o = z.copy()
        for i in range(n):
            for j in range(m):
                if lab[i, j] == 0:
                    continue
                s = 0.0
                c = 0
                for a in range(max(0, i - 1), min(n, i + 2)):
                    for b in range(max(0, j - 1), min(m, j + 2)):
                        if lab[a, b] == lab[i, j]:
                            s += z[a, b]
                            c += 1
                o[i, j] = s / c
        return o

    @njit(cache=True)
    def flow(z, lab, order, d):
        """slope tangent, aspect term, contributing area (m2, several directions), longest downhill path (m)"""
        n, m = z.shape
        tan = np.zeros((n, m), np.float32)
        xasp = np.ones((n, m), np.float32)
        acc = np.zeros((n, m), np.float32)
        path = np.zeros((n, m), np.float32)
        di = np.array([-1, -1, 0, 1, 1, 1, 0, -1])
        dj = np.array([0, 1, 1, 1, 0, -1, -1, -1])
        for q in order:
            i = q // m
            j = q % m
            L = lab[i, j]
            if L == 0:
                continue
            gx = 0.0
            gy = 0.0
            e = j + 1 < m and lab[i, j + 1] == L
            w = j > 0 and lab[i, j - 1] == L
            s = i + 1 < n and lab[i + 1, j] == L
            u = i > 0 and lab[i - 1, j] == L
            if e and w:
                gx = (z[i, j + 1] - z[i, j - 1]) / (2 * d)
            elif e:
                gx = (z[i, j + 1] - z[i, j]) / d
            elif w:
                gx = (z[i, j] - z[i, j - 1]) / d
            if s and u:
                gy = (z[i + 1, j] - z[i - 1, j]) / (2 * d)
            elif s:
                gy = (z[i + 1, j] - z[i, j]) / d
            elif u:
                gy = (z[i, j] - z[i - 1, j]) / d
            t = (gx * gx + gy * gy) ** 0.5
            tan[i, j] = t
            if t > 1e-6:
                xasp[i, j] = (abs(gx) + abs(gy)) / t
            wsum = 0.0
            wt = np.zeros(8)
            best = 0.0
            kb = -1
            for k in range(8):
                a = i + di[k]
                b = j + dj[k]
                if a < 0 or b < 0 or a >= n or b >= m or lab[a, b] != L:
                    continue
                dd = d * (1.4142 if k % 2 else 1.0)
                sl = (z[i, j] - z[a, b]) / dd
                if sl > 0:
                    wt[k] = sl * (0.354 if k % 2 else 0.5)
                    wsum += wt[k]
                    if sl > best:
                        best = sl
                        kb = k
            tot = acc[i, j] + d * d
            if wsum > 0:
                for k in range(8):
                    if wt[k] > 0:
                        acc[i + di[k], j + dj[k]] += tot * wt[k] / wsum
                a = i + di[kb]
                b = j + dj[kb]
                pp = path[i, j] + d * (1.4142 if kb % 2 else 1.0)
                if pp > path[a, b]:
                    path[a, b] = pp
        return tan, xasp, acc, path
    return smooth, flow


def ls_factor(tan, xasp, acc, cap, d=D):
    """Desmet and Govers 1996 with the slope terms of McCool 1987 and 1989; cap = longest slope length, m."""
    th = np.arctan(tan)
    s = np.sin(th)
    beta = (s / 0.0896) / (3.0 * s ** 0.8 + 0.56)
    m = beta / (1 + beta)
    ain = np.minimum(acc, cap * d)
    L = ((ain + d * d) ** (m + 1) - ain ** (m + 1)) / (d ** (m + 2) * xasp ** m * 22.13 ** m)
    S = np.where(tan < 0.09, 10.8 * s + 0.03, 16.8 * s - 0.5)
    return (L * S).astype("f4")


CLS = ["arable_lpis", "arable_foreign", "grass", "permanent_crops", "forest", "other_open"]


def slopes():
    """First pass without correction: only the mean slope of each block is kept."""
    erosion(correct=False)


def slope_correction(f):
    """Factor per block that brings the mean slope of our grid to the official one; [0] = mean for land abroad."""
    h = pd.read_parquet(WORK / "block_slope.parquet").slope_dem.values
    ok = (f.SVAZITOST.values > 0) & (h > 0.002)
    q = np.ones(len(f) + 1, "f4")
    q[1:][ok] = np.clip(np.tan(np.radians(f.SVAZITOST.values[ok])) / h[ok], 0.5, 2.5)
    a = ok & f.KULTURAKOD.isin(["R", "U"]).values
    q[0] = np.average(np.tan(np.radians(f.SVAZITOST.values[a])), weights=f.VYMERA.values[a]) / np.average(
        h[a], weights=f.VYMERA.values[a])
    print("slope factor abroad", q[0], "mean of blocks", q[1:][a].mean())
    return q


def erosion(tile=1000, pad=120, correct=True):
    import json
    import geopandas as gpd
    import rasterio
    from rasterio.features import rasterize
    from rasterio.windows import Window, transform as wtrans
    from scipy.ndimage import distance_transform_edt
    smooth, flow = _numba()
    f = pd.read_parquet(WORK / "fields.parquet", columns=["KULTURAKOD", "EROZOHRO25", "SVAZITOST", "VYMERA"])
    nf = len(f) + 1
    corr = slope_correction(f) if correct else None
    kul = f.KULTURAKOD.values
    typ = np.zeros(nf, "i1")                                     # 1 arable, 3 grass, 4 permanent crops, 6 other
    typ[1:] = np.select([np.isin(kul, ["R", "U"]), np.isin(kul, ["T", "G"]), np.isin(kul, ["V", "S", "C", "J", "K"])],
                        [1, 3, 4], 6)
    ero = np.zeros(nf, "i1")
    e = f.EROZOHRO25.fillna("").astype(str)
    ero[1:] = np.select([e.str.contains("SEO"), e.str.contains("MEO")], [2, 1], 0)
    u = pd.read_parquet(MODEL / "units.parquet")
    nu = len(u)
    reg = pd.read_csv(ROOT / "data/veg/units_nuts3.csv").set_index("uid").nuts3.reindex(range(nu)).ffill()
    cc = crop_c()
    c_u = cc.reindex(reg.values)
    R, _ = rain_r()
    K = k_factor()
    rid2uid = pd.read_parquet(MODEL / "reaches.parquet").set_index("rid").uid
    r2u = np.full(rid2uid.index.max() + 1, -1, "i4")
    r2u[rid2uid.index.values] = rid2uid.values
    nuts = gpd.read_file(ROOT / "data/raw/admin/nutsrg_3_03M.json").set_crs(4326, allow_override=True).to_crs(3035)
    ctry = {"CZ": 1, "AT": 2, "SK": 3}
    nuts = nuts[nuts.id.str[:2].isin(ctry)]
    re = gpd.read_file(MODEL / "reaches.gpkg", columns=["rid"]).to_crs(3035)
    A = {k: np.zeros((nu, len(CLS))) for k in ("ha", "t", "t_gaec")}
    B = {k: np.zeros(nu) for k in ("ha4", "ha10", "ha8", "t_near100", "ha_near50", "t_cap100", "t_cap50", "ls", "slope", "k", "r_ha")}
    H = np.zeros((nf, 5))                                        # block: cells, tonnes, tan sum, LS sum, longest path
    src = {k: rasterio.open(p) for k, p in dict(z=GRID / "dem_30m.tif", lc=GRID / "landcover_25m.tif",
           f=WORK / "fields_25m.tif", rc=MODEL / "reach_catchments_25m.tif").items()}
    ny, nx = src["z"].shape
    prof = src["z"].profile | dict(dtype="float32", nodata=-9999, compress="deflate", tiled=True)
    dst = rasterio.open(WORK / ("soil_loss_25m.tif" if correct else "soil_loss_demslope_25m.tif"), "w", **prof)
    for y in range(0, ny, tile):
        for x in range(0, nx, tile):
            y0, x0 = max(0, y - pad), max(0, x - pad)
            win = Window(x0, y0, min(nx, x + tile + pad) - x0, min(ny, y + tile + pad) - y0)
            rc = src["rc"].read(1, window=win)
            uid = np.where(rc >= 0, r2u[np.maximum(rc, 0)], -1)
            if (uid >= 0).sum() == 0:
                continue
            z = src["z"].read(1, window=win)
            lc = src["lc"].read(1, window=win)
            fid = src["f"].read(1, window=win)
            tr = wtrans(win, src["z"].transform)
            co = rasterize([(g, ctry[i[:2]]) for g, i in zip(nuts.geometry, nuts.id)], out_shape=z.shape, transform=tr,
                           dtype="uint8")
            box = rasterio.windows.bounds(win, src["z"].transform)
            rr = re.cx[box[0]:box[2], box[1]:box[3]].geometry
            st = rasterize(((g, 1) for g in rr), out_shape=z.shape, transform=tr, dtype="uint8", all_touched=True)
            dist = distance_transform_edt(st == 0).astype("f4") * D
            cl = typ[fid]                                        # 0 where no block
            nof = fid == 0
            cl = np.where(nof & (lc == 40) & (co != 1), 2, cl)
            cl = np.where(nof & (lc == 30), 3, cl)
            cl = np.where(nof & np.isin(lc, [10, 95]), 5, cl)
            cl = np.where(nof & (((lc == 40) & (co == 1)) | np.isin(lc, [20, 60, 90, 100])), 6, cl)
            lab = np.where(fid > 0, fid, -cl.astype("i4"))
            zs = smooth(z, lab)
            order = np.argsort(-zs, axis=None).astype("i4")
            tan, xasp, acc, path = flow(zs, lab, order, D)
            cap = np.where(co == 2, 100.0, 300.0)
            cap = np.where(np.isin(cl, [3, 5, 6]) & nof, 100.0, cap)
            if correct:
                tan = tan * np.where(fid > 0, corr[fid], np.where(cl == 2, corr[0], 1.0)).astype("f4")
            LS = ls_factor(tan, xasp, acc, cap)
            l100 = ls_factor(tan, xasp, acc, np.minimum(cap, 100.0))           # slopes cut every 100 m, every 50 m
            l50 = ls_factor(tan, xasp, acc, np.minimum(cap, 50.0))
            iy = (np.arange(win.height) + y0) // 10
            ix = (np.arange(win.width) + x0) // 10
            k = K[np.ix_(iy, ix)]
            us = np.maximum(uid, 0)
            ca = c_u.c.values[us]
            cg = np.select([ero[fid] == 2, ero[fid] == 1], [c_u.c_nowide.values[us], c_u.c_mulch.values[us]], ca)
            c = np.select([cl <= 0, cl <= 2, cl == 3, cl == 4, cl == 5], [0.0, ca, 0.005, 0.25, 0.002], 0.05)
            cgg = np.where((cl == 1) | (cl == 2), cg, c)
            base = (R[us] * k * LS).astype("f4")
            a = (base * c).astype("f4")
            ag = base * cgg
            sy, sx = slice(y - y0, min(ny, y + tile) - y0), slice(x - x0, min(nx, x + tile) - x0)
            ok = (uid[sy, sx] >= 0) & (cl[sy, sx] > 0)
            U = uid[sy, sx][ok]
            C = cl[sy, sx][ok].astype("i8") - 1
            av, agv = a[sy, sx][ok], ag[sy, sx][ok]
            q = U.astype("i8") * len(CLS) + C
            nn = nu * len(CLS)
            ha = D * D / 1e4
            A["ha"] += np.bincount(q, minlength=nn).reshape(nu, -1) * ha
            A["t"] += np.bincount(q, av, minlength=nn).reshape(nu, -1) * ha
            A["t_gaec"] += np.bincount(q, agv, minlength=nn).reshape(nu, -1) * ha
            ar = C <= 1
            Ua, dv = U[ar], dist[sy, sx][ok][ar]
            bc = lambda w: np.bincount(Ua, w, minlength=nu) * ha                              # noqa: E731
            aa = av[ar]
            B["ha4"] += bc((aa > 4) * 1.0)
            B["ha8"] += bc((aa > 8) * 1.0)
            B["ha10"] += bc((aa > 10) * 1.0)
            B["t_near100"] += bc(aa * (dv <= 100))
            B["ha_near50"] += bc((dv <= 50) * 1.0)
            for nm, l2 in (("t_cap100", l100), ("t_cap50", l50)):
                B[nm] += bc(aa * (l2 / np.maximum(LS, 1e-6))[sy, sx][ok][ar])
            B["ls"] += bc(LS[sy, sx][ok][ar])
            B["slope"] += bc(tan[sy, sx][ok][ar])
            B["k"] += bc(k[sy, sx][ok][ar])
            fi = fid[sy, sx].ravel()
            for j, v in enumerate([None, a, tan, LS]):
                H[:, j] += np.bincount(fi, None if v is None else v[sy, sx].ravel(), minlength=nf)
            np.maximum.at(H[:, 4], fi, path[sy, sx].ravel())
            o = np.where(ok, a[sy, sx], -9999).astype("f4")
            dst.write(o, 1, window=Window(x, y, o.shape[1], o.shape[0]))
        print("row", y, "arable t", round(A["t"][:, :2].sum()), flush=True)
    dst.close()
    out = pd.DataFrame({"uid": np.arange(nu), "R": R, "c_arable": c_u.c.values})
    for k, v in A.items():
        for j, nm in enumerate(CLS):
            out[f"{k}_{nm}"] = v[:, j]
    for k, v in B.items():
        out[k] = v
    out.to_parquet(WORK / ("erosion_units.parquet" if correct else "erosion_units_demslope.parquet"))
    h = pd.DataFrame(H[1:], columns=["cells", "loss", "slope_dem", "ls", "path_m"])
    for k in ("loss", "slope_dem", "ls"):
        h[k] /= h.cells.where(h.cells > 0)
    h["fid"] = np.arange(1, nf)
    h.to_parquet(WORK / ("erosion_fields.parquet" if correct else "block_slope.parquet"))


# ---------------------------------------------------------------------------------------------------- drainage
LAYERS = {"drained_area": "ZV010", "irrigated_area": "ZV020", "stream_open": "ZV200", "stream_piped": "ZV210",
          "canal_open": "ZV300", "canal_piped": "ZV310"}


def drainage():
    """Register of the former farm water administration (ZVHS, digitised maps, not updated since): by year built."""
    import geopandas as gpd
    import rasterio
    from rasterio.features import rasterize
    z = zipfile.ZipFile(RAW / "meliorace_shp/meliorace.zip")
    u = gpd.read_file(MODEL / "units.gpkg")[["uid", "geometry"]].to_crs(3035)
    names = [n for n in z.namelist() if n.lower().endswith(".shp") and "puvodni" not in n and "/2012/" not in n
             and "Nachod1" not in n]
    rows = {}
    with tempfile.TemporaryDirectory() as t:
        for lay, code in LAYERS.items():
            parts = []
            for n in names:
                if Path(n).stem.upper() != code:
                    continue
                for e in (".prj", ".cpg", ".shp", ".shx", ".dbf"):
                    for m in (n[:-4] + e, n[:-4] + e.upper()):
                        if m in z.NameToInfo:
                            (Path(t) / f"a{e}").write_bytes(z.read(m))
                g = gpd.read_file(Path(t) / "a.shp")
                if len(g):
                    g = g.reindex(columns=["KOD_OKR", "OKR_C_STAV", "ROK_VYST", "KAPAC_CELK", "KAPAC_DILC", "geometry"])
                    parts.append(g.set_crs(5514, allow_override=True).to_crs(3035))
            g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=3035)
            g = g[g.geometry.notna() & ~g.geometry.is_empty]
            b = u.total_bounds
            g = g.cx[b[0]:b[2], b[1]:b[3]].copy()
            g["year"] = pd.to_numeric(g.ROK_VYST, errors="coerce").where(lambda v: (v > 1850) & (v < 2015))
            g = g.drop_duplicates(subset=["geometry", "year"])
            g.drop(columns=["ROK_VYST"]).to_parquet(WORK / f"zvhs_{lay}.parquet")
            rows[lay] = g
            print(lay, len(g), "with a year", g.year.notna().mean().round(3), flush=True)
    dec = lambda y: np.where(np.isnan(y), 0, (np.nan_to_num(y) // 10) * 10).astype(int)          # noqa: E731
    out = []
    with rasterio.open(MODEL / "reach_catchments_25m.tif") as s:
        shape, tr = s.shape, s.transform
        rc = s.read(1)
    r = pd.read_parquet(MODEL / "reaches.parquet").set_index("rid").uid
    r2u = np.full(r.index.max() + 2, -1, "i4")
    r2u[r.index.values] = r.values                          # last entry stays -1 for "no reach"
    for lay in ("drained_area", "irrigated_area"):
        g = rows[lay].sort_values("year", ascending=False, na_position="first")          # the earliest on top
        a = rasterize(zip(g.geometry, (g.year.fillna(1).astype(int))), out_shape=shape, transform=tr, dtype="int16")
        ij = np.nonzero(a)
        uid = r2u[rc[ij]]
        q = pd.DataFrame({"uid": uid, "decade": dec(np.where(a[ij] < 1800, np.nan, a[ij]).astype(float))})
        q = q[q.uid >= 0].groupby(["uid", "decade"]).size() * D * D / 1e4
        out.append(q.rename("value").reset_index().assign(what=lay, unit="ha"))
        del a
    for lay in ("stream_open", "stream_piped", "canal_open", "canal_piped"):
        g = rows[lay][["year", "geometry"]].explode(index_parts=False)
        i = gpd.overlay(g[g.geom_type == "LineString"], u, how="intersection", keep_geom_type=True)
        i["value"] = i.length / 1000
        i["decade"] = dec(i.year.values.astype(float))
        q = i.groupby(["uid", "decade"]).value.sum().reset_index().assign(what=lay, unit="km")
        out.append(q)
    o = pd.concat(out, ignore_index=True)
    o.to_parquet(WORK / "drainage_units.parquet")
    print(o.pivot_table(index="decade", columns="what", values="value", aggfunc="sum").round(0))
    print(o.groupby("what").value.sum().round(0))


# ---------------------------------------------------------------------------------------------------- state
def state():
    """Arable soils per unit from SoilGrids: carbon, clay, carbon/clay, density of the subsoil, compaction risk.

    SoilGrids is a smooth 250 m model map. It does not see ruts or a plough pan: this is a risk from texture and
    density, not a measured compaction."""
    import rasterio
    from rasterio.windows import Window
    s = {n: rasterio.open(GRID / f"soil_{n}_250m.tif") for n in ("clay", "sand", "silt", "soc", "bdod")}
    g = {}
    for n, r in s.items():
        a = r.read().astype("f4")
        a[a < -9000] = np.nan
        g[n] = a
    top = lambda a: np.average(a[:3], axis=0, weights=[5, 10, 15])                                # noqa: E731
    lay = {"soc_0_30": top(g["soc"]), "clay_0_30": top(g["clay"]), "sand_0_30": top(g["sand"]),
           "bd_30_60": g["bdod"][3], "clay_30_60": g["clay"][3]}
    sa = g["sand"][3]
    # critical density of Lhotsky (2000), g/cm3: clay 1.35, clay loam 1.40, loam 1.45, sandy loam 1.55, loamy sand 1.60,
    # sand 1.70, set here by clay content (values quoted from memory of the Czech handbook)
    c = lay["clay_30_60"]
    crit = np.select([c > 45, c > 30, c > 20, c > 12, c > 6], [1.35, 1.40, 1.45, 1.55, 1.60], 1.70)
    lay["bd_minus_critical"] = lay["bd_30_60"] - crit
    lay["packing_density"] = lay["bd_30_60"] + 0.009 * c
    lay["sand_30_60"] = sa
    names = list(lay)
    u = pd.read_parquet(MODEL / "units.parquet")
    nu = len(u)
    r = pd.read_parquet(MODEL / "reaches.parquet").set_index("rid").uid
    r2u = np.full(r.index.max() + 2, -1, "i4")
    r2u[r.index.values] = r.values
    typ = np.zeros(1, "i1")
    f = pd.read_parquet(WORK / "fields.parquet", columns=["KULTURAKOD"]).KULTURAKOD
    typ = np.r_[False, f.isin(["R", "U"]).values]
    S = np.zeros((nu, len(names)))
    N = np.zeros(nu)
    X = np.zeros((nu, 3))                                    # hectares: density above critical, carbon/clay < 1/13, < 1/10
    with rasterio.open(MODEL / "reach_catchments_25m.tif") as rc, rasterio.open(WORK / "fields_25m.tif") as fr, \
            rasterio.open(GRID / "landcover_25m.tif") as lc:
        ny, nx = rc.shape
        for y in range(0, ny, 500):
            w = Window(0, y, nx, min(500, ny - y))
            uid = r2u[rc.read(1, window=w)]
            fid = fr.read(1, window=w)
            ar = typ[fid] | ((fid == 0) & (lc.read(1, window=w) == 40) & (u.foreign_frac.values[uid] > 0.5))
            i, j = np.nonzero(ar & (uid >= 0))
            U = uid[i, j]
            ii, jj = (i + y) // 10, j // 10
            v = np.stack([lay[n][ii, jj] for n in names], 1)
            ok = np.isfinite(v).all(1)
            U, v = U[ok], v[ok]
            N += np.bincount(U, minlength=nu)
            for q in range(len(names)):
                S[:, q] += np.bincount(U, v[:, q], minlength=nu)
            ratio = v[:, 0] / 10 / v[:, 1]
            for q, m in enumerate([v[:, names.index("bd_minus_critical")] > 0, ratio < 1 / 13, ratio < 1 / 10]):
                X[:, q] += np.bincount(U, m * 1.0, minlength=nu)
    n = np.where(N > 0, N, np.nan)
    o = pd.DataFrame(S / n[:, None], columns=names)
    o["share_bd_above_critical"], o["share_soc_clay_below_1_13"], o["share_soc_clay_below_1_10"] = (X / n[:, None]).T
    o["ha_soil"] = N * D * D / 1e4
    o.insert(0, "uid", np.arange(nu))
    o.to_parquet(WORK / "state_units.parquet")
    w = o.ha_soil
    print(o.describe().T.round(3))
    print({k: round(float((o[k] * w).sum() / w[o[k].notna()].sum()), 3) for k in o.columns[1:-1]})


# ---------------------------------------------------------------------------------------------------- tables
SDR = {"low": 0.153, "central": 0.228}      # Borrelli 2018 (EU), Krasa 2019 (58 Czech reservoir catchments); high: Vanoni 1975 (from memory)
P_KG_T = {"low": 0.59, "central": 0.73, "high": 0.83}    # kg P per t of eroded soil: ploughed plots of Klik and Rosner


def plots():
    """Erosion plots of Klik and Rosner (Zenodo 3660940, CC BY 4.0): sums over the years with a measurement."""
    import openpyxl
    out = []
    for f in sorted((RAW / "zenodo_3660940").glob("*.xlsx")):
        rows = list(openpyxl.load_workbook(f, data_only=True).worksheets[0].iter_rows(values_only=True))
        for r in rows[10:]:
            if isinstance(r[0], (int, float)) and 1990 < r[0] < 2020:
                out.append([rows[1][0], int(r[0]), r[2]] + [x if isinstance(x, (int, float)) else np.nan for x in r[4:16]])
    c = [f"{q}_{t}" for q in ("runoff_mm", "soil_t_ha", "n_kg_ha", "p_kg_ha") for t in ("plough", "mulch", "notill")]
    d = pd.DataFrame(out, columns=["site", "year", "crop"] + c)
    d["crop_group"] = np.where(d.crop.isin(["corn", "sunflower", "sugarbeet"]), "wide-row crops", "cereals")
    d = d[d.runoff_mm_plough.notna()]
    a = pd.concat([d.assign(crop_group="all"), d]).groupby(["site", "crop_group"])
    o = a[c].mean().round(2).reset_index()
    o.insert(2, "years", a.size().values)
    for q in ("runoff_mm", "soil_t_ha", "p_kg_ha"):
        for t in ("mulch", "notill"):
            o[f"change_{q.split('_')[0]}_{t}_pct"] = (100 * (o[f"{q}_{t}"] / o[f"{q}_plough"] - 1)).round(0)
    o["soil"] = o.site.map({"Mistelbach": "silt loam, 12 % slope", "Pixendorf": "silt loam, 5 % slope",
                            "Pyhra": "silty clay loam, 15 % slope"})
    o.to_csv(OUT / "plots_austria.csv", index=False)
    return o


def lysimeters():
    """Yearly seepage, tillage without turning (NIT, chisel) against the plough (CT); Zenodo 20825203, CC BY 4.0."""
    p = RAW / "zenodo_20825203"
    k = pd.read_csv(p / "KEY_TreatmentsByLysi.csv", sep=";")
    k.columns = [c.strip() for c in k.columns]
    k = k.set_index("Lysi")
    d = pd.read_csv(p / "DATA_Nleaching.csv", sep=";")
    d.columns = ["date", "seep", "lys", "c", "load"]
    d["date"] = pd.to_datetime(d.date, dayfirst=True)
    d["seep"] = pd.to_numeric(d.seep, errors="coerce")
    d = d[d.date < "2016-08-01"]
    y = (d.date.max() - d.date.min()).days / 365.25
    q = (d.groupby("lys").seep.sum() / y).rename("seep").reset_index()
    return q.assign(soil=q.lys.map(k.Soil), tillage=q.lys.map(k.Treatment))


def history():
    lu = pd.read_csv(ROOT / "data/veg/landuse_basin.csv")
    lu = lu.rename(columns={lu.columns[0]: "year"}).set_index("year")
    mix = pd.read_csv(ROOT / "data/veg/crop_mix_cz.csv", index_col=0)
    c = pd.Series(C_CROP)[mix.columns]
    wide = ["grain maize", "silage maize", "sugar beet", "potatoes", "sunflower"]
    cz = mix.div(mix.sum(axis=1), axis=0)
    o = lu[["forest", "grass", "crop", "urban"]].add_suffix("_pct_of_basin").round(2)
    o["c_factor_czech_crop_mix"] = (cz * c).sum(axis=1).round(3)
    o["wide_row_crops_pct"] = (100 * cz[wide].sum(axis=1)).round(1)
    o["perennial_fodder_pct"] = (100 * cz["perennial fodder"]).round(1)
    o["winter_rapeseed_pct"] = (100 * cz["winter rapeseed"]).round(1)
    o["arable_x_c_1961_is_1"] = (o.crop_pct_of_basin * o.c_factor_czech_crop_mix)
    o["arable_x_c_1961_is_1"] = (o.arable_x_c_1961_is_1 / o.arable_x_c_1961_is_1.iloc[0]).round(3)
    o.reset_index().to_csv(OUT / "history_landuse_crops.csv", index=False)
    a = pd.read_parquet(WORK / "erosion_units.parquet")
    w = a.ha_arable_lpis + a.ha_arable_foreign
    r = []
    for y0, y1 in ((1961, 1990), (1971, 2000), (1981, 2010), (1991, 2020), (2011, 2025)):
        r.append((f"{y0}-{y1}", round(float(np.average(rain_r(y0, y1)[0], weights=w)), 0)))
    pd.DataFrame(r, columns=["period", "R_arable_MJ_mm_per_ha_h_yr"]).to_csv(OUT / "history_rain_erosivity.csv", index=False)
    return o, r


def tables():
    OUT.mkdir(parents=True, exist_ok=True)
    u = pd.read_parquet(MODEL / "units.parquet")
    e = pd.read_parquet(WORK / "erosion_units.parquet")
    e0 = pd.read_parquet(WORK / "erosion_units_demslope.parquet")
    s = pd.read_parquet(WORK / "state_units.parquet").set_index("uid").reindex(range(len(u)))
    f = pd.read_parquet(WORK / "fields.parquet", columns=["fid", "uid", "VYMERA", "KULTURAKOD", "SVAZITOST", "EROZOHRO25",
                                                          "OKRES_KOD", "EKO"])
    b = f.merge(pd.read_parquet(WORK / "erosion_fields.parquet"), on="fid")
    b = b[b.uid.notna() & b.KULTURAKOD.isin(["R", "U"])].copy()
    b["uid"] = b.uid.astype(int)
    b[["loss", "path_m"]] = b[["loss", "path_m"]].fillna(0)                   # blocks too small for the 25 m grid
    b["steep_long"] = (b.SVAZITOST >= 2.86) & (b.path_m >= 300)              # mean slope 5 % or more, 300 m downhill or more
    ha = e.ha_arable_lpis + e.ha_arable_foreign
    t = e.t_arable_lpis + e.t_arable_foreign
    ta = e[[f"t_{c}" for c in CLS]].sum(axis=1)
    haa = e[[f"ha_{c}" for c in CLS]].sum(axis=1)
    H = ha.where(ha >= 1)
    o = pd.DataFrame({"uid": e.uid, "area_km2": u.area_km2.round(2), "arable_ha": ha.round(1), "rain_erosivity_R": e.R.round(0),
                      "soil_erodibility_K": (e.k / H).round(4), "slope_length_LS": (e.ls / H).round(2),
                      "loss_arable_t_ha": (t / H).round(2), "loss_arable_t": t.round(0),
                      "loss_arable_rules_t_ha": ((e.t_gaec_arable_lpis + e.t_gaec_arable_foreign) / H).round(2),
                      "loss_arable_slopes_cut_100m_t_ha": (e.t_cap100 / H).round(2),
                      "loss_all_t": ta.round(0), "loss_all_t_ha": (ta / haa.where(haa >= 1)).round(2),
                      "share_arable_over_4": (e.ha4 / H).round(3), "share_arable_over_10": (e.ha10 / H).round(3)})
    van = 0.473 * u.area_km2.clip(lower=0.1) ** -0.125
    for k, v in (("low", SDR["low"]), ("central", SDR["central"]), ("high", np.maximum(van, SDR["central"]))):
        o[f"mud_to_streams_t_{k}"] = (ta * v).round(1)
    for k in ("low", "central", "high"):
        o[f"p_to_streams_kg_{k}"] = (o[f"mud_to_streams_t_{k}"] * P_KG_T[k]).round(1)
    o["share_arable_loss_within_100m_of_stream"] = (e.t_near100 / t.where(t > 0)).round(3)
    g = b.groupby("uid")
    aw = lambda c: g.apply(lambda q: np.average(q[c], weights=q.VYMERA), include_groups=False)        # noqa: E731
    lp = g.VYMERA.sum()
    B = pd.DataFrame({"blocks": g.size(), "block_mean_ha": g.VYMERA.mean().round(2), "block_ha_weighted_mean_ha": aw("VYMERA").round(1),
                      "block_downhill_path_m": aw("path_m").round(0),
                      "share_steep_long": aw("steep_long").round(3),
                      "share_official_strong": (b[b.EROZOHRO25 == "SEO"].groupby("uid").VYMERA.sum() / lp).reindex(lp.index).fillna(0).round(3),
                      "share_official_mild": (b[b.EROZOHRO25.str.startswith("MEO", na=False)].groupby("uid").VYMERA.sum() / lp
                                              ).reindex(lp.index).fillna(0).round(3)})
    o = o.join(B, on="uid")
    d = pd.read_parquet(WORK / "drainage_units.parquet")
    q = d[d.what == "drained_area"].pivot_table(index="uid", columns="decade", values="value", aggfunc="sum").reindex(range(len(u))).fillna(0)
    o["drained_register_ha"] = q.sum(axis=1).round(1).values
    o["drained_1948_1989_ha"] = q[[c for c in q.columns if 1950 <= c <= 1980]].sum(axis=1).round(1).values
    q = d[d.what.isin(["stream_open", "stream_piped"])].groupby("uid").value.sum().reindex(range(len(u))).fillna(0)
    o["regulated_streams_km"] = q.round(2).values
    cz = u.foreign_frac < 0.5
    for c in ("drained_register_ha", "drained_1948_1989_ha", "regulated_streams_km"):
        o.loc[~cz.values, c] = np.nan
    o["carbon_0_30_g_kg"] = s.soc_0_30.round(1)
    o["clay_0_30_pct"] = s.clay_0_30.round(1)
    o["carbon_to_clay"] = (s.soc_0_30 / 10 / s.clay_0_30).round(3)
    o["density_30_60_g_cm3"] = s.bd_30_60.round(3)
    o["share_subsoil_over_critical_density"] = s.share_bd_above_critical.round(3)
    wet = (o.drained_register_ha / H).fillna(0) > 0.3
    r = s.share_bd_above_critical
    o["compaction_risk"] = np.select([r.isna(), (r >= 0.67) | ((r >= 0.33) & wet), (r >= 0.33) | wet], ["", "high", "middle"], "low")
    # runoff cut under soil care: 40 % up to 25 % clay, falling to 0 at 35 % clay (three Austrian plots; our rule)
    o["runoff_cut_central"] = (0.40 * ((35 - s.clay_0_30) / 10).clip(0, 1)).round(3)
    pts = np.select([o.loss_arable_t_ha >= 12, o.loss_arable_t_ha >= 8, o.loss_arable_t_ha >= 4], [3, 2, 1], 0)
    pts = pts + (o.share_steep_long.fillna(0) >= 0.5) + (o.compaction_risk == "high") + (o.carbon_to_clay < 1 / 13)
    o["soil_care_points"] = pts
    few = (ha < 30) | (ha / (u.area_km2 * 100) < 0.10)
    o["soil_care_priority"] = np.select([few, pts >= 5, pts >= 3, pts >= 1], ["little arable", "A", "B", "C"], "D")
    o.to_csv(OUT / "soils_units.csv", index=False)
    z = o.assign(t=t, n=1).groupby("soil_care_priority").agg(units=("n", "sum"), arable_ha=("arable_ha", "sum"), t=("t", "sum"))
    z["loss_t_ha"] = z.t / z.arable_ha
    print(z.round(1))

    # blocks by district
    b["district"] = pd.to_numeric(b.OKRES_KOD, errors="coerce").map(DISTRICTS).fillna(b.OKRES_KOD.astype(str))
    rows = []
    for k, g in [("ALL (inside the basin)", b)] + list(b.groupby("district")):
        w = g.VYMERA
        rows.append(dict(district=k, arable_blocks=len(g), arable_ha=round(w.sum()), mean_ha=round(w.mean(), 1), median_ha=round(w.median(), 1),
                         half_of_land_in_blocks_over_ha=round(float(w.sort_values().iloc[np.searchsorted(w.sort_values().cumsum(), w.sum() / 2)]), 1),
                         share_in_blocks_over_30_ha=round(w[w > 30].sum() / w.sum(), 3), slope_deg=round(np.average(g.SVAZITOST, weights=w), 2),
                         downhill_path_m=round(np.average(g.path_m, weights=w)), share_steep_long=round(w[g.steep_long].sum() / w.sum(), 3),
                         share_official_strong=round(w[g.EROZOHRO25 == "SEO"].sum() / w.sum(), 3),
                         share_official_mild=round(w[g.EROZOHRO25.str.startswith("MEO", na=False)].sum() / w.sum(), 3),
                         share_organic=round(w[g.EKO.astype(str).isin(["1", "2"])].sum() / w.sum(), 3),
                         loss_t_ha=round(np.average(g.loss, weights=w), 2)))
    fb = pd.DataFrame(rows)
    fb.to_csv(OUT / "field_blocks_by_district.csv", index=False)
    print(fb.to_string())
    p = d.assign(decade=d.decade.replace(0, np.nan)).pivot_table(index=d.decade.replace(0, 9999), columns="what", values="value", aggfunc="sum")
    p.index = [("unknown" if i == 9999 else f"{i}s") for i in p.index]
    p.columns = [f"{c}_{'ha' if 'area' in c else 'km'}" for c in p.columns]
    p.round(1).rename_axis("decade_built").reset_index().to_csv(OUT / "drainage_by_decade.csv", index=False)

    d.round(3).to_parquet(OUT / "drainage_units.parquet", index=False)
    pl = plots()
    print(pl.to_string())
    ly = lysimeters()
    print(ly.groupby(["soil", "tillage"]).seep.mean().round(0), ly.groupby("tillage").seep.mean())
    h, rr = history()
    print(h.iloc[[0, 10, 20, 30, 40, 50, -1]].T, rr)

    # basin totals
    A, T = ha.sum(), t.sum()
    lb = b.VYMERA.sum()
    by = b.assign(t=b.loss * b.VYMERA).sort_values("loss", ascending=False)
    half = float(np.interp(0.5, by.t.cumsum() / by.t.sum(), by.VYMERA.cumsum() / lb))
    off = lambda c: b[b.EROZOHRO25.fillna("").str.startswith(c)]                                 # noqa: E731
    wl = lambda g: float(np.average(g.loss, weights=g.VYMERA))                                    # noqa: E731
    T0 = (e0.t_arable_lpis + e0.t_arable_foreign).sum()
    R = [("arable land on the grid (Czech field blocks + ESA map abroad)", A, "ha", "derived", ""),
         ("soil loss from arable land, central", T, "t/yr", "derived", "R 640 at the Czech mean, official slopes, crops 2021-25"),
         ("soil loss from arable land, central", T / A, "t/ha/yr", "derived", "published realistic range for Czechia 6.9-13.8 (Kapicka 2025)"),
         ("soil loss from arable land, low", T0 / A * 400 / 640, "t/ha/yr", "derived", "R = 400 as in the Czech guideline, slopes of our 25 m grid"),
         ("soil loss from arable land, high", 13.8, "t/ha/yr", "literature", "upper end of Kapicka 2025"),
         ("with the crop rules DZES 5 of 2025 fully kept", (e.t_gaec_arable_lpis + e.t_gaec_arable_foreign).sum() / A, "t/ha/yr", "derived",
          "no wide-row crops on SEO, their C halved on MEO (assumption); Czech blocks only"),
         ("same fields, slopes cut every 100 m", e.t_cap100.sum() / A, "t/ha/yr", "derived", "hedge banks, strips or terraces that stop the water"),
         ("same fields, slopes cut every 50 m", e.t_cap50.sum() / A, "t/ha/yr", "derived", "upper bound of small fields"),
         ("soil loss from all land", ta.sum(), "t/yr", "derived", ""), ("soil loss from all land", ta.sum() / haa.sum(), "t/ha/yr", "derived",
          "Krasa 2019: 2.73 for 27,472 km2 above 58 Czech reservoirs"),
         ("share of arable land over 4 t/ha/yr", e.ha4.sum() / A, "share", "derived", ""), ("share of arable land over 8 t/ha/yr", e.ha8.sum() / A, "share", "derived", ""),
         ("share of arable land over 10 t/ha/yr", e.ha10.sum() / A, "share", "derived", ""),
         ("share of arable land that gives half of the soil loss", half, "share", "derived", "Czech blocks, worst first"),
         ("share of arable loss within 100 m of a stream", e.t_near100.sum() / T, "share", "derived", ""),
         ("mud carried into streams, low", o.mud_to_streams_t_low.sum(), "t/yr", "derived", "delivery ratio 15.3 % (Borrelli 2018)"),
         ("mud carried into streams, central", o.mud_to_streams_t_central.sum(), "t/yr", "derived", "delivery ratio 22.8 % (Krasa 2019)"),
         ("mud carried into streams, high", o.mud_to_streams_t_high.sum(), "t/yr", "derived", "delivery ratio by catchment size (Vanoni 1975)"),
         ("suspended load leaving the basin, Morava at Lanzhot 1999-2008", 107124, "t/yr", "measured", "monthly samples, floods missed: lower bound; data/health/quality/cq_loads.csv"),
         ("suspended load leaving the basin, Dyje at Pohansko 1999-2008", 30041, "t/yr", "measured", "same; below the Nove Mlyny reservoirs"),
         ("phosphorus bound to this mud, low", o.p_to_streams_kg_low.sum() / 1000, "t/yr", "derived", "0.59 kg P/t"),
         ("phosphorus bound to this mud, central", o.p_to_streams_kg_central.sum() / 1000, "t/yr", "derived", "0.73 kg P/t, mean of three ploughed plots in Lower Austria"),
         ("phosphorus bound to this mud, high", o.p_to_streams_kg_high.sum() / 1000, "t/yr", "derived", "0.83 kg P/t"),
         ("official class SEO: share of arable land", off("SEO").VYMERA.sum() / lb, "share", "measured", "LPIS 19 Dec 2026"),
         ("official class MEO higher risk: share", off("MEO-VR").VYMERA.sum() / lb, "share", "measured", "LPIS"),
         ("official class MEO lower risk: share", off("MEO-NR").VYMERA.sum() / lb, "share", "measured", "LPIS"),
         ("our loss on SEO blocks", wl(off("SEO")), "t/ha/yr", "derived", "check of our map against the official classes"),
         ("our loss on MEO higher risk", wl(off("MEO-VR")), "t/ha/yr", "derived", ""), ("our loss on MEO lower risk", wl(off("MEO-NR")), "t/ha/yr", "derived", ""),
         ("our loss on blocks without a class", wl(off("NEO")), "t/ha/yr", "derived", ""),
         ("arable blocks in the Czech part", len(b), "blocks", "measured", "LPIS"), ("mean arable block", b.VYMERA.mean(), "ha", "measured", "LPIS"),
         ("arable land in blocks over 30 ha", b.VYMERA[b.VYMERA > 30].sum() / lb, "share", "measured", "LPIS"),
         ("arable land in steep long blocks (5 % or more, 300 m downhill or more)", b.VYMERA[b.steep_long].sum() / lb, "share", "derived", ""),
         ("their share of the soil loss", (b.loss * b.VYMERA)[b.steep_long].sum() / (b.loss * b.VYMERA).sum(), "share", "derived", ""),
         ("drained land in the register", d[d.what == "drained_area"].value.sum(), "ha", "measured", "ZVHS register, year known for 95 %"),
         ("of it built 1950-1989", d[(d.what == "drained_area") & d.decade.between(1950, 1980)].value.sum(), "ha", "measured", ""),
         ("streams regulated, open and piped", d[d.what.isin(["stream_open", "stream_piped"])].value.sum(), "km", "measured", "ZVHS register"),
         ("of it 1950-1989", d[d.what.isin(["stream_open", "stream_piped"]) & d.decade.between(1950, 1980)].value.sum(), "km", "measured", ""),
         ("carbon of arable topsoil 0-30 cm, SoilGrids", float((s.soc_0_30 * s.ha_soil).sum() / s.ha_soil.sum()), "g/kg", "derived",
          "too high: Czech monitoring has most arable sites at 10-20"),
         ("arable subsoil over the critical density", float((s.share_bd_above_critical * s.ha_soil).sum() / s.ha_soil.sum()), "share", "derived",
          "SoilGrids density 30-60 cm against Lhotsky's limits; a risk, not a measurement"),
         ("runoff cut under soil care, arable mean", float((o.runoff_cut_central * ha).sum() / ha[o.runoff_cut_central.notna()].sum()), "share", "derived", "clay rule")]
    R = pd.DataFrame(R, columns=["quantity", "value", "unit", "kind", "note"])
    R["value"] = R.value.map(lambda v: float(f"{v:.4g}") if abs(v) < 1e5 else round(v, -2))
    R.to_csv(OUT / "basin_totals.csv", index=False)
    print(R.to_string())
    print(o.isna().sum()[lambda v: v > 0])


# ---------------------------------------------------------------------------------------------------- literature
MZE = "https://mze.gov.cz/public/portal/mze"
VUZT = f"{MZE}/-q330049 (also -q330047, -q330051)"
# effect_on | practice | low | central | high | unit | study, year | place, soil | years | link | how read | note
STUDIES = f"""
runoff|mulch tillage + cover crop against plough||-55||% of yearly runoff|Klik and Rosner 2020, our sums of their data|Mistelbach (8 km from the basin), silt loam|18 measured years 1994-2018|https://zenodo.org/records/3660940|data|90 % interval -77 to -32; 19.5 -> 8.7 mm a year
runoff|no-till + cover crop against plough||-49||% of yearly runoff|Klik and Rosner 2020, our sums|Mistelbach, silt loam|18|https://zenodo.org/records/3660940|data|90 % interval -72 to -27
runoff|mulch tillage + cover crop against plough||-25||% of yearly runoff|Klik and Rosner 2020, our sums|Pixendorf, silt loam|14 measured years 1997-2015|https://zenodo.org/records/3660940|data|90 % interval -43 to -6; 35.8 -> 26.9 mm a year
runoff|no-till + cover crop against plough||-60||% of yearly runoff|Klik and Rosner 2020, our sums|Pixendorf, silt loam|14|https://zenodo.org/records/3660940|data|90 % interval -79 to -37
runoff|mulch tillage + cover crop against plough||13||% of yearly runoff|Klik and Rosner 2020, our sums|Pyhra, silty clay loam|10 measured years 1994-2003|https://zenodo.org/records/3660940|data|not different from zero (-15 to +45)
runoff|no-till + cover crop against plough||21||% of yearly runoff|Klik and Rosner 2020, our sums|Pyhra, silty clay loam|10|https://zenodo.org/records/3660940|data|not different from zero (-5 to +57)
runoff|no-till against plough||-27||%|Sun et al. 2015, meta-analysis, Soil Till. Res. 153|world||https://doi.org/10.1016/j.still.2015.04.007|extract|only with residue; no effect above 33 % clay; shrinks with time
runoff|chisel against plough, 1 hour of 87 mm/h||-79||%|Kovaricek, Hula et al., certified method VUZT|Czech, clay loam|1|{VUZT}|report|runoff 6.4 against 30.5 % of the rain
runoff|residue cover 17 % against 4 %||-86||%|Kovaricek, Hula et al., VUZT|Czech, maize|1|{VUZT}|report|2.8 against 20.4 mm/h; soil loss 3.8 against 304 g/m2 h
runoff|reduced or direct seeding + cover crop, maize|-80|-60|-20|%|Stasek et al. 2023, Land 12:431, >380 rain simulations|Czech|several|https://www.mdpi.com/2073-445X/12/2/431|extract|runoff ratio about 0.5 -> 0.1-0.2 on dry soil, 0.12-0.4 on wet soil
runoff|strip-till of maize into grass against plough||-52||%|Vopravil, VUMOP slides of 22 Oct 2025|Czech, simulator|1|{MZE}/-a84150---QEFagIDj/|report|4.5 against 9.3 mm; sowing into rye only 9.1 mm
runoff|strip-till of maize into grass||-79||%|Prochazkova et al. 2020, Soil Water Res. 15:158|Central Bohemia|2|https://ideas.repec.org/a/caa/jnlswr/v15y2020i3id25-2019-swr.html|extract|soil loss -98 %
runoff|conservation tillage in a whole river catchment||0||% of flood peak|study of the river Glems (LARSIM)|Germany|model|not resolved|extract|negligible on flood peaks of given return periods; seen only in a search extract, authors not shown
infiltration rate|no-till|-4|5.7|15|%|Basche and DeLonge 2019, PLOS ONE, 89 studies|world|mostly under 10|https://pmc.ncbi.nlm.nih.gov/articles/PMC6752860|extract|not different from zero; more in wet climates with residue
infiltration rate|cover crops|27|34.8|43|%|Basche and DeLonge 2019|world||https://pmc.ncbi.nlm.nih.gov/articles/PMC6752860|extract|
infiltration rate|perennial crops|38|59.2|80|%|Basche and DeLonge 2019|world||https://pmc.ncbi.nlm.nih.gov/articles/PMC6752860|extract|
infiltration rate|no-till|||0|direction|Skaalsveen, Ingram and Clarke 2019, Soil Till. Res. 189:98|north-west Europe||https://eprints.glos.ac.uk/6415/|abstract|often poorer structure and LESS infiltration than after the plough; called uncertain
infiltration rate|reduced and no-till, first 3 years||||direction|Matula 2003, Plant Soil Environ. 49(7)|Czech|3|https://pse.agriculturejournals.cz/pdfs/pse/2003/07/02.pdf|extract|significant DEcrease after three years; plough unchanged
infiltration rate|deep loosening to 32 cm||15||%|Kovaricek, Hula et al., VUZT|Czech|10 months later|{VUZT}|report|
saturated conductivity|low tillage||18||%|Marval et al. 2020, quoted in OPTAIN D4.3 (Farkas et al. 2025)|Czech||https://zenodo.org/records/17863961|report|bulk density -8 %, pore volume +19 %
winter runoff|perennial forage against ploughed winter wheat||105||%|Hejduk and Kasprzak 2010, J. Hydrol. Hydromech. 58|Brno-Kninicky|10 winters|https://doi.org/10.2478/v10098-010-0016-y|abstract|runoff ratio 0.49 against 0.24 on frozen soil; 2008-14 no difference (thesis)
evaporation|8 t/ha of residue against bare no-till||-30||% of soil evaporation|Ranaivoson et al. 2017, Agron. Sustain. Dev., review|world||https://hal.archives-ouvertes.fr/hal-02967748|abstract|more straw than a Czech cereal leaves
evaporation|reduced tillage, soil model SWAP|-20|0|0|% of soil evaporation|OPTAIN D4.3, Farkas et al. 2025|7 European sites|model|https://zenodo.org/records/17863961|report|0 at continental sites (one Czech), -16 to -20 % at Pannonian and boreal sites
seepage|chisel against plough||10||%|Holzkaemper et al. 2026, SOIL 12:733, our sums of their lysimeter data|Reckenholz (CH), 3 soils, 18 lysimeters|3|https://zenodo.org/records/20825203|data|+35 mm a year (355 -> 389), p = 0.02
seepage|no-till against plough||8||%|Swiss lysimeters quoted in docs/REPORT.md section 6|Switzerland|7|docs/REPORT.md|own report|not significant
seepage|reduced tillage, soil model SWAP|-25|-10|0|%|OPTAIN D4.3, Farkas et al. 2025|Pannonian -25, continental -10||https://zenodo.org/records/17863961|report|model: better pores were assumed, not measured
seepage|cover crops against bare winter soil||-27||mm a year|Meyer et al. 2019, meta-analysis, 28 studies|temperate||https://hal.archives-ouvertes.fr/hal-02422718|abstract|same group 2018: -31 (22 to 41); the cover crop drinks in autumn; less if frost kills it early
plant water|carbon +10 g/kg|0.7|1.16|2|mm per 100 mm of soil|Minasny and McBratney 2018, Eur. J. Soil Sci.|world, 60 studies||https://doi.org/10.1111/ejss.12475|abstract|more in sand, least in clay
plant water|carbon +10 g/kg|1.2|3.0|3.0|mm per 100 mm of soil|Bagnall et al. 2022, Soil Sci. Soc. Am. J.|124 long-term sites, North America|over 10|https://doi.org/10.1002/saj2.20395|abstract|3.0 on soils without lime, 1.2 on soils with lime (most chernozems have lime)
plant water|no-till + residue, topsoil only||8.7||% of topsoil plant water|Li et al. 2020, meta-analysis|world||not resolved|extract|quoted by a later paper (soil.copernicus.org/articles/8/309/2022); topsoil is about a third of our 1 m store
carbon|cover crops||0.32||t C/ha/yr|Poeplau and Don 2015, meta-analysis, Agric. Ecosyst. Environ. 200:33|world, 37 sites||https://doi.org/10.1016/j.agee.2014.10.024|from memory|title confirmed by search, number not
erosion|mulch tillage|-90|-70|-38|% of soil loss|Klik and Rosner 2020, our sums|Mistelbach, Pixendorf, Pyhra|42 plot years|https://zenodo.org/records/3660940|data|ploughed plots 32.5, 12.2 and 8.6 t/ha/yr; 98 % of the loss in wide-row years; 4 plot years give 78 %
erosion|no-till|-94|-84|-65|% of soil loss|Klik and Rosner 2020, our sums|same|42 plot years|https://zenodo.org/records/3660940|data|
erosion|reduced tillage on organic farms||-61||% of soil loss|Seitz et al. 2019, Agron. Sustain. Dev. 39:4|Switzerland (FAST)|4|https://doi.org/10.1007/s13593-018-0545-z|abstract|ground cover over 30 % is the key
phosphorus|mulch tillage|-88|-71|-44|% of P loss in runoff and mud|Klik and Rosner 2020, our sums|same three plots|38 plot years|https://zenodo.org/records/3660940|data|
phosphorus|no-till|-93|-90|-66|% of P loss in runoff and mud|Klik and Rosner 2020, our sums|same|38 plot years|https://zenodo.org/records/3660940|data|
phosphorus|no-till, bound P||-55||% of load|Daryanto et al. 2017, meta-analysis, J. Environ. Qual. 46:1028|world||https://doi.org/10.2134/jeq2017.03.0121|abstract|dissolved P went UP
time|water stored in farm soils after better care|43|52|61|% of the lost retention regained after 1, 3, 10 years|Vopravil, VUMOP slides of 22 Oct 2025|Czech|estimate|{MZE}/-a84150---QEFagIDj/|report|estimate without data shown: 5.04 -> 6.5, 6.8, 7.1 of 8.4 bn m3; carbon numbers above do not support it
time|compost, effect on infiltration||2||years until seen|Kovaricek, Hula et al., VUZT|Czech|3|{VUZT}|report|runoff starts after 2.2, 3.2, 6.4 min at 0, 93, 158 t/ha
time|rotation and conservation practices|5||10|years|rotation meta-analysis|world||not resolved|extract|seen only in a search extract; clearest gains above 900 mm of rain
"""
MULT = """
runoff_cut|less fast runoff of heavy rain on arable land under soil care (care_rain in voda/model/health.py)|0|0.30|0.55|share|plots -55, -25 and +13 % (mulch), -49, -60 and +21 % (no-till); none on clay-rich soil: use runoff_cut_central per uid|first season with 30 % cover
runoff_cut_track|the same from controlled traffic alone (tracks on 35 instead of 70 % of the field), cloudburst|0|0.2|0.36|share|our sum from Czech simulator runs (runoff 9 % outside tracks, 42 % in them); the 70 % is an assumption|first season
soil_evaporation_cut|less evaporation of bare soil|0|0.15|0.30|share|30 % cover x FAO-56 rule (5 % per 10 % cover); 0 in the soil model at continental sites; 0.30 needs 8 t/ha of residue|first season, falls as straw rots
mulch_strength|the same as strength of the mulch rule in voda/model/health.py (cover 0.6)|0|0.5|1.0|share|0.15 / 0.30|same
plant_water_gain|more plant-available water in the root zone (care_awc in voda/model/health.py)|0|0.01|0.05|share|see the sum in README; 0.05 needs a broken plough pan and deeper roots as well (assumption)|20 years or more
percolation_capacity|largest seepage through the subsoil (cperc)|1|1|1|factor|set by the rock; no study of soil care on it|
seepage_check|change of yearly seepage under a cared field: the model result should stay inside|-0.10|0.05|0.10|share|model study -10 %, lysimeters +10 % (p 0.02) and +8 % (not significant)|first years
cover_crop_drink|water a green cover crop takes from autumn seepage, only on fields left bare before a spring crop|0|10|27|mm a year|27 is the meta-analysis mean; lower here because frost kills mustard and phacelia (assumption)|each year it is sown
erosion_cut|less soil loss from arable land|0.4|0.7|0.9|share|plots -38, -70, -90 % (mulch)|first season
phosphorus_cut_bound|less phosphorus bound to mud|0.4|0.7|0.9|share|plots -44, -71, -88 %|first season
phosphorus_cut_total|less phosphorus in runoff, dissolved included|0.2|0.5|0.7|share|assumption: bound cut minus the rise of dissolved P (Daryanto 2017)|first season
"""
COMPACT = f"""
farmland at risk|33|%|State of the Environment 2016 (high 16.3 + upper middle 16.8 %), in the ministry's analysis for goal E|report|risk from soil properties
farmland at risk|40|%|Ministry of Agriculture web page Utuzeni pudy ({MZE}/puda/ochrana-pudy-a-krajiny/degradace-pud/utuzeni-pudy)|page|
farmland at risk|49|%|Ministry report Puda 11/2018 ({MZE}/-q341667---E_pNbUEG/puda-11-2018)|report|about 30 % of it by nature, 70 % by machines
farmland compacted below the plough layer|90|%|soil monitoring 2017, quoted in the ministry's analysis for goal E|report|"up to 90 %"; the same text says no current national study exists
subsoil vulnerability high|16.2|% of farmland|Ministry web page Utuzeni pudy|page|upper middle 16.84, lower middle 21.51, low 23.71, negligible 19.59 %
resampled pits of the 1960s after 40 years|||Ministry report Puda 11/2018|report|density up, pores down, significant; organic matter stable in topsoil
European subsoils compacted|25|%|Schjonning et al. 2015|extract|others 3 % (Panagos 2024), over 20 % of arable at chronic risk (Keller and Or 2022, PNAS)
runoff in a smooth wheel track|74.3|% of 87 mm in 1 h|Kovaricek, Hula et al., VUZT ({VUZT})|report|heavy loam, maize
runoff in a track with lug marks|41.9|% of 87 mm in 1 h|same|report|
runoff outside tracks|9.2|% of 87 mm in 1 h|same|report|
infiltration in tracks on light soil|30-40|% of the rain|same|report|runoff starts 5 times earlier
share of the first pass in the damage|85|%|same|report|random traffic can touch up to 100 % of the field, controlled traffic about a third
saturated conductivity after hooves and trailer|-80|%|Agronomy Research 12(1):59 (2014)|extract|place not shown in the extract
recovery of infiltration after one heavy pass|1-2|years|Swiss Soil Structure Observatory, EGU2018-9906 and Keller et al. 2021|extract|topsoil water flow recovers first; pore volume had not recovered after 2 years
Swedish long-term trials (21)|0||Swedish long-term trials, SLU|extract|conductivity not clearly different between treatments: the effect varies from field to field
"""


def literature():
    OUT.mkdir(parents=True, exist_ok=True)
    for nm, txt, cols in (
            ("soil_care_studies", STUDIES, ["effect_on", "practice", "low", "central", "high", "unit", "study", "place_soil", "years",
                                            "link", "read_how", "note"]),
            ("soil_care_multipliers", MULT, ["name", "meaning", "low", "central", "high", "unit", "basis", "time_to_build_up"]),
            ("compaction", COMPACT, ["what", "value", "unit", "source", "read_how", "note"])):
        rows = [r.split("|") for r in txt.strip().split("\n")]
        assert all(len(r) == len(cols) for r in rows), [(len(r), r[:2]) for r in rows if len(r) != len(cols)]
        pd.DataFrame(rows, columns=cols).to_csv(OUT / f"{nm}.csv", index=False)
        print(nm, len(rows))


if __name__ == "__main__":
    globals()[sys.argv[1]]()
