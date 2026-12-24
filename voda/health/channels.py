"""River shape: straightened and incised channels, cut-off floodplain, storage gain, bank trees.

    python -m voda.health.channels download     # DMR5G 25 m terrain, ZABAGED streams, flood zones
    python -m voda.health.channels lines        # stream axes (ZABAGED on the model's reaches), straightness
    python -m voda.health.channels sample       # stratified lidar windows and cross-sections
    python -m voda.health.channels rule         # straightened-reach rule, lidar regressions
    python -m voda.health.channels floodplain   # valley floor by height above bank level, flood zones
    python -m voda.health.channels shade        # trees on the bank strips (WorldCover 10 m)
    python -m voda.health.channels tables       # storage gain, per-reach parquet, per-uid and basin tables

Inputs   data/model/reaches.*, reach_catchments_25m.tif, units.parquet, DIBAVOD A02/A04, ČÚZK DMR5G and
         ZABAGED (ags.cuzk.gov.cz), DIBAVOD flood zones D01-D05, ESA WorldCover 2021.
Outputs  data/health/channels/*.csv|parquet; raw files and caches in data/raw/channels/ (not in git).
Every threshold is a named constant below; README.md in the output folder explains the numbers.
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
import shapely
import shapely.ops
from rasterio.windows import Window

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "data/model"
RAW = ROOT / "data/raw/channels"
WORK = RAW / "derived"
OUT = ROOT / "data/health/channels"
DIB = ROOT / "data/raw/dibavod"
UA = "voda-morava-research/0.1"
DMR5G = "https://ags.cuzk.gov.cz/arcgis2/rest/services/dmr5g/ImageServer/exportImage"
DMP1G = "https://ags.cuzk.gov.cz/arcgis2/rest/services/dmp1g/ImageServer/exportImage"
ZAB = "https://ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer/93/query"
FLOOD = {"D01": "dib_D01_ZaplUzemi5Vody", "D02": "dib_D02_ZaplUzemi20Vody", "D03": "dib_D03_ZaplUzemi100Vody",
         "D04": "dib_D04_ZaplUzemiNejvPrirozPovodne", "D05": "dib_D05_AktivniZony100Vody"}
STEP = 10.0             # m between nodes along a stream


def width0(area_km2):
    """First guess of channel width (m) from catchment area; only sets window sizes and tolerances."""
    return np.clip(2.5 * np.asarray(area_km2, float).clip(0.05) ** 0.38, 1.0, 90.0)


# ---------------------------------------------------------------- downloads
def curl(url, params, out, tries=5):
    for k in range(tries):
        c = ["curl", "-sS", "-A", UA, "-m", "180", "-G", url, "-o", str(out), "-w", "%{http_code} %{content_type}"]
        for a, b in params.items():
            c += ["--data-urlencode", f"{a}={b}"]
        r = subprocess.run(c, capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.startswith("200"):
            return r.stdout
        time.sleep(5 * (k + 1))
    return None


def image(url, bbox, nx, ny, out):
    """One elevation window (EPSG:3035, metres) from a ČÚZK image service, stored to 1/64 m."""
    if Path(out).exists():
        return True
    part = str(out) + ".part"
    r = curl(url, dict(bbox=",".join(f"{v:.1f}" for v in bbox), bboxSR=3035, imageSR=3035, size=f"{nx},{ny}",
                       format="tiff", pixelType="F32", interpolation="RSP_BilinearInterpolation",
                       compression="LZ77", f="image"), part)
    if r and "tiff" in r:
        shrink(part)
        os.replace(part, out)
        return True
    if os.path.exists(part):
        os.remove(part)
    return False


def shrink(f):
    """Rewrite a float tile rounded to 1/64 m with a denser compression (about a third of the size)."""
    with rasterio.open(f) as s:
        a, pr = s.read(1), s.profile
    pr = dict(driver="GTiff", dtype="float32", count=1, height=pr["height"], width=pr["width"], crs=pr["crs"],
              transform=pr["transform"], compress="deflate", predictor=3, zlevel=6)
    with rasterio.open(str(f) + ".tmp", "w", **pr) as o:
        o.write((np.round(a * 64) / 64).astype("float32"), 1)
    os.replace(str(f) + ".tmp", f)


def dl_dtm25():
    """DMR5G resampled by the server to the project's 25 m grid (bare earth, unlike the Copernicus surface model)."""
    (RAW / "dtm25").mkdir(parents=True, exist_ok=True)
    src = pd.read_parquet(MODEL / "reaches.parquet", columns=["source"]).source.values
    with rasterio.open(MODEL / "reach_catchments_25m.tif") as d:
        for i in range(0, d.height, 1000):
            for j in range(0, d.width, 1000):
                w = Window(j, i, min(1000, d.width - j), min(1000, d.height - i))
                a = d.read(1, window=w)
                if (src[a[a >= 0]] == "dibavod").sum() < 200:
                    continue
                image(DMR5G, rasterio.windows.bounds(w, d.transform), int(w.width), int(w.height),
                      RAW / "dtm25" / f"d_{i}_{j}.tif")


def dl_zabaged():
    """ZABAGED layer 93 "Vodní tok": current stream axes, with a flag for underground (piped) stretches."""
    (RAW / "zabaged").mkdir(parents=True, exist_ok=True)
    u = gpd.read_file(MODEL / "units.gpkg").to_crs(5514)
    dom = shapely.union_all(u.geometry.simplify(100).buffer(150))
    shapely.prepare(dom)
    x0, y0, x1, y1 = dom.bounds
    for x in np.arange(x0, x1, 20000):
        for y in np.arange(y0, y1, 20000):
            box = shapely.box(x, y, min(x + 20000, x1), min(y + 20000, y1))
            off = 0
            while dom.intersects(box):
                f = RAW / "zabaged" / f"z_{int(x)}_{int(y)}_{off}.json"
                if not f.exists():
                    ok = curl(ZAB, dict(where="1=1", geometry=",".join(f"{v:.0f}" for v in box.bounds),
                                        geometryType="esriGeometryEnvelope", inSR=5514, outSR=3035,
                                        spatialRel="esriSpatialRelIntersects",
                                        outFields="OBJECTID,jmeno,utokj_id,chp,vydattok_k,typtoku_k,typcevt_k,idvt,"
                                                  "Shape_Length", returnGeometry="true", geometryPrecision=1,
                                        orderByFields="OBJECTID", resultOffset=off, resultRecordCount=2000, f="json"),
                              str(f) + ".part")
                    if ok is None:
                        break
                    os.replace(str(f) + ".part", f)
                j = json.load(open(f))
                if not j.get("exceededTransferLimit"):
                    break
                off += len(j["features"])


def dl_flood():
    """DIBAVOD flood zones, burned into one 25 m bitmask (1=Q5, 2=Q20, 4=Q100, 8=largest natural flood, 16=active zone)."""
    from rasterio.features import rasterize
    d = rasterio.open(MODEL / "reach_catchments_25m.tif")
    dom = d.read(1) >= 0
    b = gpd.GeoSeries([shapely.box(*d.bounds)], crs=3035).to_crs(5514).total_bounds
    out = np.zeros(d.shape, "uint8")
    for k, (key, name) in enumerate(FLOOD.items()):
        folder = RAW / "flood" / name
        folder.mkdir(parents=True, exist_ok=True)
        curl(f"https://www.dibavod.cz/data/download/{name}.zip", {}, folder / "a.zip")
        subprocess.run(["unzip", "-o", "-q", "a.zip"], cwd=folder, check=True)
        f = glob.glob(str(folder / "*.shp"))[0]
        m = np.zeros(d.shape, "uint8")
        for s in range(0, pyogrio.read_info(f)["features"], 60):
            g = pyogrio.read_dataframe(f, skip_features=s, max_features=60)
            g = g[g.geometry.notna()]
            bb = g.bounds
            g = g[(bb.maxx > b[0]) & (bb.minx < b[2]) & (bb.maxy > b[1]) & (bb.miny < b[3])]
            if len(g):
                rasterize([(x, 1) for x in g.geometry.simplify(3).to_crs(3035) if not x.is_empty], out=m,
                          transform=d.transform)
        m[~dom] = 0
        out |= m << k
        subprocess.run(["rm", "-rf", str(folder)], check=True)      # national files, 2 GB unpacked
    pr = d.profile
    pr.update(dtype="uint8", nodata=0, compress="deflate")
    with rasterio.open(RAW / "floodzones_25m.tif", "w", **pr) as o:
        o.write(out, 1)


# ---------------------------------------------------------------- stream axes and straightness
def read_zabaged():
    rows, seen = [], set()
    for f in sorted(glob.glob(str(RAW / "zabaged/*.json"))):
        for x in json.load(open(f)).get("features", []):
            a = x["attributes"]
            if a["OBJECTID"] in seen or not x.get("geometry"):
                continue
            seen.add(a["OBJECTID"])
            p = [q for q in x["geometry"]["paths"] if len(q) > 1]
            if p:
                a["geometry"] = shapely.MultiLineString(p)
                rows.append(a)
    g = gpd.GeoDataFrame(rows, crs=3035)
    g["utokj_id"] = pd.to_numeric(g.utokj_id, errors="coerce").fillna(-1).astype("int64")
    g["piped"] = g.typtoku_k == "004"
    return g


def reach_axes():
    """One line per reach, upstream to downstream: ZABAGED axis of the same segment where it fits, else A02.

    The model's reach lines are A02 (state 2005) thinned to 5 m; ZABAGED carries the same UTOKJ_ID, is kept up to
    date and was refined with lidar. A reach cut at a unit boundary takes the matching part of its segment.
    """
    r = pd.read_parquet(MODEL / "reaches.parquet")
    g = gpd.read_file(MODEL / "reaches.gpkg")[["rid", "geometry"]].set_index("rid").geometry.reindex(r.rid)
    base = [shapely.line_merge(x) for x in g.values]
    z = read_zabaged()
    z = z[z.utokj_id > 0]
    zg = z.groupby("utokj_id")
    zline = {k: shapely.line_merge(shapely.union_all(d.geometry.values)) for k, d in zg}
    zpipe = {k: shapely.union_all(d.geometry.values) for k, d in z[z.piped].groupby("utokj_id")}
    axis, src, piped = [], [], np.full(len(r), np.nan)
    for i, (uk, b) in enumerate(zip(r.utokj_id.values, base)):
        if b.geom_type != "LineString":
            b = max(b.geoms, key=lambda s: s.length)
        a, s = b, "a02" if uk > 0 else "dem"
        zl = zline.get(uk) if uk > 0 else None
        if zl is not None:
            if zl.geom_type != "LineString":
                big = max(zl.geoms, key=lambda s: s.length)
                zl = big if big.length > 0.9 * zl.length else None
            if zl is not None:
                p0, p1 = zl.project(shapely.Point(b.coords[0])), zl.project(shapely.Point(b.coords[-1]))
                if abs(p1 - p0) > 0.6 * b.length and abs(p1 - p0) < 1.8 * b.length + 50:
                    c = shapely.ops.substring(zl, p0, p1)
                    if c.hausdorff_distance(b) < 60 and c.geom_type == "LineString":
                        a, s = c, "zabaged"
            piped[i] = 0.0
            if uk in zpipe and a.length > 0:
                piped[i] = min(1.0, a.intersection(zpipe[uk].buffer(1.0)).length / a.length)
        axis.append(a)
        src.append(s)
    out = gpd.GeoDataFrame(dict(rid=r.rid.values, axis_src=src, piped=piped), geometry=axis, crs=3035)
    out.to_parquet(WORK / "axes.parquet")
    print(out.groupby("axis_src").geometry.apply(lambda s: s.length.sum() / 1e3))
    return out


def stream_chains(r):
    """Reach ids along each named/numbered stream (same TOK_ID), upstream to downstream."""
    nxt, tok = r.next_rid.values, r.tok_id.values
    same = np.array([(n >= 0) and tok[n] == t and t > 0 for n, t in zip(nxt, tok)])
    has_up = np.zeros(len(r), bool)
    has_up[nxt[same]] = True
    done = np.zeros(len(r), bool)
    chains = []
    for i in list(np.flatnonzero(~has_up)) + list(range(len(r))):
        c = []
        while i >= 0 and not done[i]:
            done[i] = True
            c.append(i)
            i = nxt[i] if same[i] else -1
        if c:
            chains.append(c)
    return chains


def dtm25():
    """Mosaic of the 25 m bare-earth tiles; Copernicus surface model (dem_30m.tif) where DMR5G has no data."""
    f = WORK / "dtm25.tif"
    if not f.exists():
        d = rasterio.open(ROOT / "data/interim/grids/dem_30m.tif")
        a = np.full(d.shape, np.nan, "float32")
        for t in glob.glob(str(RAW / "dtm25/*.tif")):
            i, j = map(int, Path(t).stem.split("_")[1:])
            b = rasterio.open(t).read(1)
            b[(b < 50) | (b > 2000)] = np.nan
            a[i:i + b.shape[0], j:j + b.shape[1]] = b
        pr = d.profile
        pr.update(dtype="float32", nodata=np.nan, compress="deflate", predictor=3, tiled=True, blockxsize=512,
                  blockysize=512)
        with rasterio.open(f, "w", **pr) as o:
            o.write(a, 1)
    return f


def sample_grid(path, x, y):
    """Nearest cell values of a grid at points."""
    with rasterio.open(path) as d:
        a = d.read(1)
        c, r = ~d.transform * (np.asarray(x), np.asarray(y))
        r, c = np.floor(r).astype(int), np.floor(c).astype(int)
        ok = (r >= 0) & (c >= 0) & (r < d.height) & (c < d.width)
        out = np.full(len(r), np.nan, "float32")
        out[ok] = a[r[ok], c[ok]]
    return out


def nodes():
    """Points every ~10 m along all streams, with chain position and the two straightness measures.

    seg_m  length of the straight stretch the node lies in: the stream is thinned (Douglas-Peucker) with a tolerance of
           0.35 channel widths (2.5-20 m); what stays one line departs from a straight line by less than that
    sinu   sinuosity, channel length over chord, in a moving window of 40 channel widths (200-3000 m)
    """
    r = pd.read_parquet(MODEL / "reaches.parquet")
    ax = gpd.read_parquet(WORK / "axes.parquet").geometry.values
    w = width0(r.up_area_km2.values)
    rec = []
    for ci, chain in enumerate(stream_chains(r)):
        xy, ri = [], []
        for i in chain:
            L = ax[i].length
            n = max(int(round(L / STEP)), 1)
            p = shapely.get_coordinates(shapely.line_interpolate_point(ax[i], np.linspace(0, L, n + 1)))
            xy.append(p if not xy else p[1:])
            ri += [i] * (n + 1 if not ri else n)
        xy, ri = np.vstack(xy), np.array(ri)
        ds = np.r_[0, np.hypot(*np.diff(xy, axis=0).T)]
        s = np.cumsum(ds)
        n = len(s)
        wi = w[ri]
        tol = np.clip(0.35 * wi, 2.5, 20)
        seg = np.zeros(n)
        cls = np.digitize(tol, [3.5, 7, 14])
        for c in np.unique(cls):
            m = cls == c
            q = shapely.get_coordinates(shapely.simplify(shapely.LineString(xy), tol[m].mean()))
            # the thinned line keeps original nodes, in order
            k = np.searchsorted(s, s[np.minimum(_match(xy, q), n - 1)])
            ls = np.diff(s[k])
            idx = np.clip(np.searchsorted(k, np.arange(n), side="right") - 1, 0, len(ls) - 1)
            seg[m] = ls[idx][m]
        half = np.clip(40 * wi, 200, 3000) / 2
        a = np.searchsorted(s, np.maximum(s - half, 0))
        b = np.minimum(np.searchsorted(s, np.minimum(s + half, s[-1])), n - 1)
        chord = np.hypot(xy[b, 0] - xy[a, 0], xy[b, 1] - xy[a, 1])
        sinu = np.where(s[b] - s[a] > 80, (s[b] - s[a]) / np.maximum(chord, 1), np.nan)
        rec.append(np.column_stack([np.full(n, ci), ri, s, ds, xy, seg, np.minimum(sinu, 10)]))
    d = pd.DataFrame(np.vstack(rec), columns=["chain", "i", "s", "ds", "x", "y", "seg_m", "sinu"])
    d = d.astype({"chain": "int32", "i": "int32", "seg_m": "float32", "sinu": "float32", "ds": "float32"})
    # nodes inside mapped water bodies are not channel
    a5 = gpd.read_file(DIB / "dib_A05_Vodni_nadrze/A05_Vodni_nadrze.shp", encoding="cp1250").to_crs(3035)
    a5 = a5[a5.area > 500]
    t = shapely.STRtree(shapely.points(d.x.values, d.y.values))
    hit = t.query(a5.geometry.values, predicate="contains")[1]
    d["pond"] = False
    d.loc[np.unique(hit), "pond"] = True
    # bed line from the 25 m bare-earth grid, slope over at least 500 m
    z = sample_grid(dtm25(), d.x, d.y)
    zc = sample_grid(ROOT / "data/interim/grids/dem_30m.tif", d.x, d.y)
    d["foreign_dem"] = ~np.isfinite(z)
    d["z"] = np.where(np.isfinite(z), z, zc).astype("float32")
    d["slope"] = np.nan
    s, c, zz = d.s.values, d.chain.values, d.z.values
    sl = np.full(len(d), np.nan)
    st = np.flatnonzero(np.r_[True, c[1:] != c[:-1]])
    en = np.r_[st[1:], len(d)]
    half = np.clip(40 * w[d.i.values], 500, 3000) / 2
    for p, q in zip(st, en):
        ss, z1 = s[p:q], zz[p:q]
        if q - p < 3:
            continue
        ok = np.isfinite(z1)
        if ok.sum() < 3:
            continue
        z1 = np.interp(ss, ss[ok], z1[ok])
        # running least squares with cumulative sums
        C = lambda v: np.r_[0, np.cumsum(v)]
        c1, cs, cz, css, csz = C(np.ones_like(ss)), C(ss), C(z1), C(ss * ss), C(ss * z1)
        h = half[p:q]
        a = np.searchsorted(ss, ss - h)
        b = np.searchsorted(ss, ss + h, side="right")
        m = c1[b] - c1[a]
        sx, sz, sxx, sxz = cs[b] - cs[a], cz[b] - cz[a], css[b] - css[a], csz[b] - csz[a]
        den = m * sxx - sx * sx
        sl[p:q] = np.where(den > 0, -(m * sxz - sx * sz) / np.maximum(den, 1e-9), np.nan)
    d["slope"] = np.clip(sl, 1e-4, 1).astype("float32")
    d["x"], d["y"] = d.x.round(1), d.y.round(1)
    d.to_parquet(WORK / "nodes.parquet")
    print("nodes", len(d), "km", d.ds.sum() / 1e3)


def _match(xy, q):
    """Indices in xy of the ordered subset q."""
    out = np.empty(len(q), int)
    key = {}
    for k, (x, y) in enumerate(xy):
        key.setdefault((x, y), []).append(k)
    last = -1
    for m, (x, y) in enumerate(q):
        ks = [k for k in key[(x, y)] if k > last] or [last]
        out[m] = last = ks[0]
    out[-1] = len(xy) - 1
    return out


# ---------------------------------------------------------------- lidar sample
def landscape(uid):
    """plain (Neogene basins), flysch (Carpathians) or highlands (crystalline, Culm, Permian, Cretaceous)."""
    u = pd.read_parquet(MODEL / "units.parquet").set_index("uid").hgr_group.reindex(uid).fillna("")
    out = np.where(u.str.contains("Neog"), "plain",
                   np.where(u.str.contains("Fly|bradel"), "flysch", np.where(u == "", "unknown", "highlands")))
    return out.astype(object)


def bank_cover(d):
    """WorldCover 10 m class under a point (Czech and foreign part)."""
    from pyproj import Transformer
    lon, lat = Transformer.from_crs(3035, 4326, always_xy=True).transform(d[:, 0], d[:, 1])
    out = np.zeros(len(lon), "uint8")
    for f in glob.glob(str(ROOT / "data/raw/grids/worldcover/*.tif")):
        with rasterio.open(f) as w:
            b = w.bounds
            m = (lon >= b.left) & (lon < b.right) & (lat > b.bottom) & (lat <= b.top)
            if not m.any():
                continue
            c = np.floor((lon[m] - b.left) / w.res[0]).astype(int)
            r = np.floor((b.top - lat[m]) / w.res[1]).astype(int)
            v = np.zeros(m.sum(), "uint8")
            B = 3000
            key = (r // B) * 1000 + c // B
            for k in np.unique(key):
                s = key == k
                a = w.read(1, window=Window((k % 1000) * B, (k // 1000) * B, B, B))
                v[s] = a[r[s] % B, c[s] % B]
            out[m] = v
    return out


def normals(d):
    """Unit normal of the stream at each node (central difference over +-2 nodes in the same chain)."""
    x, y, c = d.x.values, d.y.values, d.chain.values
    n = len(d)
    a, b = np.maximum(np.arange(n) - 2, 0), np.minimum(np.arange(n) + 2, n - 1)
    st = np.maximum.accumulate(np.where(np.r_[True, c[1:] != c[:-1]], np.arange(n), 0))
    en = n - 1 - np.maximum.accumulate(np.where(np.r_[True, c[::-1][1:] != c[::-1][:-1]], np.arange(n), 0))[::-1]
    a, b = np.maximum(a, st), np.minimum(b, en)
    dx, dy = x[b] - x[a], y[b] - y[a]
    L = np.maximum(np.hypot(dx, dy), 1e-6)
    return -dy / L, dx / L


def shade_nodes():
    """Tree flag of the bank strips at every second node (20 m): WorldCover 'tree cover' at 5, 10, 15 and 20 m from the
    channel edge on each side. Strip 10 m = mean of the first two, strip 20 m = mean of four."""
    d = pd.read_parquet(WORK / "nodes.parquet")
    nx, ny = normals(d)
    r = pd.read_parquet(MODEL / "reaches.parquet")
    half = width0(r.up_area_km2.values)[d.i.values] / 2
    k = np.arange(0, len(d), 2)
    cov = {}
    for side in (-1, 1):
        for off in (5, 10, 15, 20):
            t = side * (half[k] + off)
            cov[side, off] = bank_cover(np.column_stack([d.x.values[k] + nx[k] * t, d.y.values[k] + ny[k] * t]))
    s = d.iloc[k][["i", "pond"]].copy()
    tr = {q: (v == 10).astype("float32") for q, v in cov.items()}
    s["tree10"] = (tr[-1, 5] + tr[-1, 10] + tr[1, 5] + tr[1, 10]) / 4
    s["tree20"] = sum(tr.values()) / 8
    s["bare_both"] = sum(tr.values()) == 0
    s["bare_one"] = (tr[-1, 5] + tr[-1, 10] + tr[-1, 15] + tr[-1, 20] == 0) | (tr[1, 5] + tr[1, 10] + tr[1, 15]
                                                                              + tr[1, 20] == 0)
    for n, c in (("crop20", 40), ("grass20", 30), ("built20", 50)):
        s[n] = sum((v == c) for v in cov.values()) / 8
    s.reset_index(names="node").to_parquet(WORK / "shade_nodes.parquet")
    print(s.mean())


def draw_sample():
    """Stratified sample of points: landscape x cover x stream order x map straightness, about 12 per cell."""
    r = pd.read_parquet(MODEL / "reaches.parquet")
    d = pd.read_parquet(WORK / "nodes.parquet")
    s = pd.read_parquet(WORK / "shade_nodes.parquet").set_index("node")
    ax = gpd.read_parquet(WORK / "axes.parquet")
    g = d.join(s[["tree20", "crop20", "grass20", "built20"]], how="inner")
    g["uid"] = r.uid.values[g.i]
    g["order"] = np.minimum(r.strahler.values[g.i], 6)
    g["area"] = r.up_area_km2.values[g.i]
    ok = (~g.pond) & (ax.axis_src.values[g.i] == "zabaged") & (ax.piped.values[g.i] == 0) & (g.built20 < 0.3)
    ok &= (r.length_m.values[g.i] > 150) & ~g.foreign_dem & (g.area > 0.1)
    g = g[ok]
    g["land"] = landscape(g.uid.values)
    g = g[g.land != "unknown"]
    g["cover"] = np.where(g.tree20 >= 0.6, "wooded", "open")
    g["shape"] = np.where(g.seg_m >= np.where(g.area > 200, 400, 150), "straight", "winding")
    g["oc"] = g.order.clip(1, 6)
    rng = np.random.default_rng(7)
    pick = []
    for _, q in g.groupby(["land", "cover", "oc", "shape"]):
        q = q.iloc[rng.permutation(len(q))]
        q = q.drop_duplicates("i").drop_duplicates("uid")
        pick.append(q.head(11))
    p = pd.concat(pick).reset_index(names="node")
    p["sid"] = np.arange(len(p))
    p["win"] = np.select([p.area < 20, p.area < 200], [300, 500], 900)
    p.to_parquet(WORK / "sample_points.parquet")
    print(len(p), p.groupby(["land", "oc"]).size().unstack(), (p.win ** 2).sum() * 1e-6)


def dl_sample(part=0, parts=1):
    p = pd.read_parquet(WORK / "sample_points.parquet")
    (RAW / "xs").mkdir(exist_ok=True)
    for q in p.iloc[part::parts].itertuples():
        cx, cy, h = round(q.x / 2) * 2, round(q.y / 2) * 2, q.win // 2
        box = (cx - h, cy - h, cx + h, cy + h)
        image(DMR5G, box, q.win // 2, q.win // 2, RAW / "xs" / f"t_{q.sid}.tif")
        if q.sid % 3 == 0 and q.win <= 500:      # surface model for the tree check
            image(DMP1G, box, q.win // 2, q.win // 2, RAW / "xs" / f"s_{q.sid}.tif")


def bilinear(a, r, c):
    r, c = np.clip(r, 0, a.shape[0] - 1.001), np.clip(c, 0, a.shape[1] - 1.001)
    i, j = r.astype(int), c.astype(int)
    f, g = r - i, c - j
    return ((1 - f) * (1 - g) * a[i, j] + f * (1 - g) * a[i + 1, j] + (1 - f) * g * a[i, j + 1]
            + f * g * a[i + 1, j + 1])


DX = 1.0                # m, spacing along a cross-section


def one_section(h, w):
    """Channel form from one cross-section of heights h (1 m spacing); all heights are above its lowest point.

    Bank top on each side: walking out from the bottom, the first point at least 0.25 m above it from where the ground
    rises less than 8 % over the next 5 m (more on wide rivers). A side that keeps rising has no bank top: the valley
    side starts at the channel. H = lower bank top, floor = level of the land beside the channel (lower side),
    dike = height of the highest crest between channel and that land.
    """
    m = len(h) // 2
    lim = int(6 + 0.6 * w)
    o = m - lim + int(np.argmin(h[m - lim:m + lim + 1]))
    z0 = h[o]
    h = h - z0
    run = int(5 + 0.3 * w)
    maxd = int(min(12 + 1.5 * w, o - 45, len(h) - 45 - o))
    side = {s: h[o::s] for s in (-1, 1)}            # outward profiles
    tops = {}
    for s, q in side.items():
        k = np.arange(2, max(maxd, 3))
        hit = (q[k] >= 0.25) & ((q[k + run] - q[k]) / run < 0.08)
        tops[s] = int(k[hit][0]) if hit.any() else None
    res = dict(ok=False, z0=z0, confined=sum(t is None for t in tops.values()))
    have = [side[s][t] for s, t in tops.items() if t is not None]
    if not have:
        return res
    H = min(have)
    L = int(np.argmax(side[-1] >= H)) if (side[-1] >= H).any() else 1
    R = int(np.argmax(side[1] >= H)) if (side[1] >= H).any() else 1
    d = np.clip(H - h[o - L:o + R + 1], 0, None)
    low = 0.1 + 0.1 * H
    a, b = np.argmax(side[-1] >= low), np.argmax(side[1] >= low)
    res.update(ok=True, H=H, top=float(L + R), csa=float(d.sum() * DX), bottom=float(max(a + b - 1, 1)))
    fl, crest = [], []
    for s, t in tops.items():
        q = side[s]
        far = int(8 + 0.5 * w) + 12
        for i0 in ([] if t is None else [t + 3]) + [far]:
            band = q[i0:i0 + 28]
            if len(band) == 28 and abs(np.polyfit(np.arange(28), band, 1)[0]) < 0.06:
                fl.append(np.median(band))
                crest.append(q[:i0 + 12].max() - np.median(band))
                break
    if fl:
        k = int(np.argmin(fl))
        res.update(floor=fl[k], dike=max(crest), nfloor=len(fl))
        F = 0.95 * fl[k] - 0.03                       # channel filled to the level of the land beside it
        if F > 0.1:
            e = [int(np.argmax(q >= F)) if (q[:maxd + run] >= F).any() else None for q in side.values()]
            if None not in e:
                d = np.clip(F - h[o - e[0]:o + e[1] + 1], 0, None)
                res.update(top_f=float(sum(e)), csa_f=float(d.sum() * DX))
    return res


def xsections():
    """Cross-sections every 10 m over 200 m (400-600 m on larger streams) around each sample point; medians per point."""
    p = pd.read_parquet(WORK / "sample_points.parquet")
    d = pd.read_parquet(WORK / "nodes.parquet", columns=["chain", "s", "x", "y", "i", "pond"])
    nx, ny = normals(d)
    out = []
    for q in p.itertuples():
        f = RAW / "xs" / f"t_{q.sid}.tif"
        if not f.exists():
            continue
        with rasterio.open(f) as t:
            a, T = t.read(1).astype("float64"), t.transform
        a[(a < 50) | (a > 2000)] = np.nan
        w = float(width0(q.area))
        half = int(max(66, 60 + 12 + 1.5 * w + 6 + 0.6 * w))
        ext = {300: 80, 500: 120, 900: 220}[q.win]
        k = np.arange(q.node - 60, q.node + 61)
        k = k[(k >= 0) & (k < len(d))]
        k = k[(d.chain.values[k] == q.chain) & (np.abs(d.s.values[k] - q.s) <= ext) & ~d.pond.values[k]]
        off = np.arange(-half, half + 1) * DX
        S = []
        for n in k:
            x, y = d.x.values[n] + nx[n] * off, d.y.values[n] + ny[n] * off
            c, r = ~T * (x, y)
            h = bilinear(a, r - 0.5, c - 0.5)
            if np.isfinite(h).all():
                S.append(one_section(h, w))
        if not S:
            continue
        S = pd.DataFrame(S)
        g = S[S.ok] if "H" in S else S[:0]
        rec = dict(sid=q.sid, n=len(S), n_ok=len(g), confined=S.confined.mean() / 2, z0=S.z0.median())
        if len(g) >= 3:
            for c in ("H", "top", "bottom", "csa", "floor", "dike", "top_f", "csa_f"):
                if c in g:
                    rec[c] = g[c].median()
            rec["H_iqr"] = g.H.quantile(.75) - g.H.quantile(.25)
            rec["top_cv"] = g.top.std() / g.top.mean()
        out.append(rec)
    x = pd.DataFrame(out)
    x.to_parquet(WORK / "xsections.parquet")
    print(x.describe().T.to_string())


# ---------------------------------------------------------------- straightened-reach rule
def reach_table():
    """Per-reach means of the node measures (open channel only: no ponds)."""
    r = pd.read_parquet(MODEL / "reaches.parquet")
    d = pd.read_parquet(WORK / "nodes.parquet")
    ax = gpd.read_parquet(WORK / "axes.parquet")
    r["axis_src"], r["piped"], r["axis_len"] = ax.axis_src.values, ax.piped.values, ax.length.values
    r["pond_frac"] = d.groupby("i").pond.mean().reindex(range(len(r))).values
    g = d[~d.pond].groupby("i")
    r["seg_m"] = np.exp(np.log(d[~d.pond].seg_m.clip(5)).groupby(d[~d.pond].i).mean()).reindex(range(len(r))).values
    r["sinu"] = g.sinu.median().reindex(range(len(r))).values
    r["slope_v"] = g.slope.median().reindex(range(len(r))).values
    L = np.where(r.up_area_km2 > 200, 400, 200)
    r["run200"] = (d[~d.pond].seg_m >= L[d[~d.pond].i]).groupby(d[~d.pond].i).mean().reindex(range(len(r))).values
    s = pd.read_parquet(WORK / "shade_nodes.parquet")
    for c in ("tree10", "tree20", "bare_both", "bare_one", "crop20", "grass20", "built20"):
        r[c] = s[~s.pond].groupby("i")[c].mean().reindex(range(len(r))).values
    a = pd.read_parquet(MODEL / "reach_attrs.parquet")
    r["f_forest"] = a.f_forest.values
    r["f_drained"] = a.f_crop_drained.values
    r["land"] = landscape(r.uid.values)
    return r


# ---------------------------------------------------------------- valley floor
FLOOR_PASSES = (0.0, 20.0, 300.0)       # streams with a catchment above these sizes (km2), each allocated on its own
FLOOR_REACH = 40.0                      # the floor is sought up to 40 channel widths (60-3500 m) from the stream


def bank_offset(area):
    """Level of the land beside the channel above the smoothed 25 m terrain at the stream axis (m).

    From the lidar sample (stage rule): about 0 on small streams, whose channel is lost in a 25 m cell, 1.6 m on rivers,
    where the 25 m cell shows the water surface.
    """
    return np.clip(0.95 * np.log10(np.asarray(area, float).clip(0.1) / 15), 0, 1.6)


def floodplain():
    """Height of every 25 m cell above the bank level of the nearest stream; classes 1: < 1 m, 2: < 2 m (uint8 grid)."""
    from scipy.spatial import cKDTree
    r = pd.read_parquet(MODEL / "reaches.parquet")
    d = pd.read_parquet(WORK / "nodes.parquet", columns=["chain", "i", "x", "y", "z"])
    A = r.up_area_km2.values[d.i.values]
    zb = (d.z.groupby(d.chain).transform(lambda v: v.rolling(11, center=True, min_periods=1).median())
          + bank_offset(A)).values.astype("float32")
    cap = np.clip(FLOOR_REACH * width0(A), 60, 3500).astype("float32")
    keep = np.isfinite(zb) & (np.arange(len(d)) % 2 == 0)
    cat = rasterio.open(MODEL / "reach_catchments_25m.tif")
    zs = rasterio.open(dtm25())
    zc = rasterio.open(ROOT / "data/interim/grids/dem_30m.tif")
    pr = cat.profile
    pr.update(dtype="uint8", nodata=0, compress="deflate")
    trees = []
    for a0 in FLOOR_PASSES:
        m = keep & (A >= a0)
        trees.append((cKDTree(np.column_stack([d.x.values[m], d.y.values[m]])), zb[m], cap[m]))
    owner = rasterio.open(WORK / "valley_river_25m.tif", "w", **pr)
    with rasterio.open(WORK / "valley_25m.tif", "w", **pr) as o:
        for i in range(0, cat.height, 1000):
            for j in range(0, cat.width, 1000):
                w = Window(j, i, min(1000, cat.width - j), min(1000, cat.height - i))
                c = cat.read(1, window=w)
                if not (c >= 0).any():
                    continue
                z, z2 = zs.read(1, window=w), zc.read(1, window=w)
                z = np.where(np.isfinite(z), z, z2)
                rr, cc = np.nonzero(c >= 0)
                x = cat.transform.c + (j + cc + 0.5) * 25
                y = cat.transform.f - (i + rr + 0.5) * 25
                zz = z[rr, cc]
                best = np.full(len(rr), 99.0, "float32")
                big = np.zeros(len(rr), "uint8")
                for n, (t, b, cp) in enumerate(trees):
                    dist, k = t.query(np.column_stack([x, y]), distance_upper_bound=3500, workers=2)
                    ok = np.isfinite(dist)
                    k = np.where(ok, k, 0)
                    ok &= dist <= cp[k]
                    h = np.where(ok, zz - b[k], 99)
                    h[h < -4] = 99                     # far below the stream: not its floor
                    best = np.minimum(best, h)
                    big |= ((h < 1).astype("uint8") << n)
                out = np.zeros(c.shape, "uint8")
                out[rr, cc] = np.where(best < 1, 1, np.where(best < 2, 2, 0))
                o.write(out, 1, window=w)
                q = np.zeros(c.shape, "uint8")
                q[rr, cc] = big
                owner.write(q, 1, window=w)
    owner.close()


def bank_level_map(node_z, chain):
    return node_z.groupby(chain).transform(lambda v: v.rolling(11, center=True, min_periods=1).median())


def seg_reference(area):
    """Typical straight stretch (m) of near-natural streams by catchment area.

    Medians of wooded reaches with slope over 0.5 % (45 m below 5 km2, 63 m at 50, 98 m at 300 km2). Above 1000 km2 the
    wooded reaches are regulated too (Soutok); 160 m there is set from the free-meandering stretches.
    """
    return np.interp(np.log10(np.clip(area, 0.1, 3e4)), [0.7, 1.7, 2.5, 3.0, 3.5], [45, 63, 98, 140, 160])


RATIO, SINU, RATIO2 = 1.5, 1.10, 2.0    # straightened: ratio > RATIO and sinuosity < SINU, or ratio > RATIO2


def is_straight(ratio, sinu, slope):
    """Steep brooks run straighter by nature: both ratio limits rise by a third between 2 and 5 % slope."""
    k = 1 + 0.35 * np.clip((np.nan_to_num(slope) - 0.02) / 0.03, 0, 1)
    return ((ratio > RATIO * k) & (np.nan_to_num(sinu, nan=1.0) < SINU)) | (ratio > RATIO2 * k)


def straight_nodes(d, area):
    """Straight stretch over the reference, as a geometric mean over +-150 m (10 channel widths on rivers)."""
    lr = np.log(d.seg_m.values.clip(5) / seg_reference(area))
    k = np.clip(10 * width0(area), 150, 800) / STEP
    cs = np.r_[0, np.cumsum(lr)]
    c = d.chain.values
    n = len(d)
    st = np.maximum.accumulate(np.where(np.r_[True, c[1:] != c[:-1]], np.arange(n), 0))
    en = n - 1 - np.maximum.accumulate(np.where(np.r_[True, c[::-1][1:] != c[::-1][:-1]], np.arange(n), 0))[::-1]
    a = np.maximum(np.arange(n) - k.astype(int), st)
    b = np.minimum(np.arange(n) + k.astype(int), en) + 1
    return np.exp((cs[b] - cs[a]) / (b - a))


# ---------------------------------------------------------------- dikes along the rivers
RIVER_KM2, RIVER_SLOPE = 300.0, 0.004   # rivers searched for dikes: catchment above, slope below
DIKE_M, DIKE_REACH = 0.7, 390           # crest at least this far above the land behind it; searched to this distance


def river_nodes():
    r = pd.read_parquet(MODEL / "reaches.parquet")
    d = pd.read_parquet(WORK / "nodes.parquet")
    nx, ny = normals(d)
    d["nx"], d["ny"], d["area"] = nx, ny, r.up_area_km2.values[d.i]
    d["w"] = width0(d.area.values)
    d["zb"] = bank_level_map(d.z, d.chain) + bank_offset(d.area)
    m = (d.area >= RIVER_KM2) & (d.slope <= RIVER_SLOPE) & ~d.foreign_dem & ~d.pond & (r.source.values[d.i] == "dibavod")
    return d[m & (np.arange(len(d)) % 5 == 0)].reset_index(names="node")


def dl_river(part=0, parts=1):
    """5 m lidar terrain in 2 km tiles over the strip of +-400 m along these rivers."""
    d = river_nodes()
    t = set()
    for o in (-400, -200, 0, 200, 400):
        x, y = d.x + o * d.nx, d.y + o * d.ny
        t |= set(zip((x // 2000).astype(int), (y // 2000).astype(int)))
    t = sorted(t)
    print("river km", len(d) * 0.05, "tiles", len(t), flush=True)
    (RAW / "river5").mkdir(exist_ok=True)
    for a, b in t[part::parts]:
        image(DMR5G, (a * 2000, b * 2000, a * 2000 + 2000, b * 2000 + 2000), 400, 400, RAW / "river5" / f"r_{a}_{b}.tif")


def dikes():
    """Per river node (50 m) and bank: distance of the first dike-like crest and its height above the land behind.

    A crest counts if the land behind it is valley floor (less than 1 m above bank level), it stands 0.7-6 m above that
    land, and at least 5 of the 9 neighbouring nodes have one at a similar distance (median +-40 m). Road and railway
    banks across the floor count too: they hold the water in the same way.
    """
    d = river_nodes()
    tiles = {}

    def tile(a, b):
        if (a, b) not in tiles:
            f = RAW / "river5" / f"r_{a}_{b}.tif"
            z = rasterio.open(f).read(1).astype("float32") if f.exists() else np.full((400, 400), np.nan, "float32")
            z[(z < 50) | (z > 2000)] = np.nan
            tiles[a, b] = z
        return tiles[a, b]

    off = np.arange(0, DIKE_REACH + 1, 5.0)
    out = []
    np.seterr(all="ignore")
    import warnings
    warnings.filterwarnings("ignore", message="All-NaN")
    for q in d.itertuples():
        rec = dict(node=q.node, i=q.i, x=q.x, y=q.y, nx=q.nx, ny=q.ny)
        for s, name in ((-1, "l"), (1, "r")):
            # axis runs downstream; the normal (-dy, dx) points left, so side +1 is the left bank
            x, y = q.x + s * q.nx * (q.w / 2 + off), q.y + s * q.ny * (q.w / 2 + off)
            a, b = (x // 2000).astype(int), (y // 2000).astype(int)
            c, r = ((x - a * 2000) / 5).astype(int), ((b * 2000 + 2000 - y) / 5).astype(int)
            h = np.array([tile(k, m)[min(v, 399), min(u, 399)] for k, m, u, v in zip(a, b, c, r)])
            rec["d_" + name] = rec["h_" + name] = np.nan
            if np.isnan(h).mean() > 0.2:
                rec["ok_" + name] = False
                continue
            rec["ok_" + name] = True
            for k in range(0, len(h) - 10):
                if h[k] >= np.nanmax(h[max(k - 2, 0):k + 3]):               # local crest
                    behind = np.nanmedian(h[k + 4:k + 12])                 # 20-55 m behind it
                    steep = h[k] - np.nanmin(h[k + 1:k + 5])               # falls within 20 m
                    if behind > q.zb + 1.0:                                # valley side reached
                        break
                    if 6 >= h[k] - behind >= DIKE_M and steep >= DIKE_M and np.nanmax(h[k + 4:k + 12]) < h[k]:
                        rec["d_" + name], rec["h_" + name] = off[k], h[k] - behind
                        break
        out.append(rec)
    o = pd.DataFrame(out)
    # keep crests that go on along the river: at least 5 of the 9 neighbouring nodes (450 m) have one
    for n in "lr":
        v = o["d_" + n]
        f = v.notna().astype(float).rolling(9, center=True, min_periods=1).mean()
        med = v.rolling(9, center=True, min_periods=1).median()
        o["dike_" + n] = v.notna() & (f >= 0.55) & ((v - med).abs() <= 40)
    o.to_parquet(WORK / "dikes.parquet")
    print("bank km checked", (o.ok_l.sum() + o.ok_r.sum()) * 0.05, "with dike", (o.dike_l.sum() + o.dike_r.sum()) * 0.05)


def lidar_bias(reps=40):
    """How much a 2 m lidar grid flattens small ditches: ideal trapezoids sampled like DMR5G and measured the same way.

    Ground points at 0.6 per m2 with 0.10 m height noise, joined to a TIN, read at 2 m cells (the service's grid),
    then one_section() on the bilinear profile. DMR5G point density and thinning are assumptions.
    """
    from scipy.interpolate import LinearNDInterpolator
    rng = np.random.default_rng(1)
    rows = []
    for depth, bottom in ((0.5, 0.5), (0.8, 0.6), (1.0, 0.8), (1.5, 1.0), (1.5, 2.0), (2.0, 3.0), (2.5, 6.0)):
        top = bottom + 3.0 * depth                    # banks 1:1.5
        f = lambda x: np.interp(np.abs(x), [bottom / 2, top / 2], [-depth, 0.0])
        for _ in range(reps):
            n = int(0.6 * 160 * 24)
            px, py = rng.uniform(-80, 80, n), rng.uniform(-12, 12, n)
            an = rng.uniform(0, np.pi)                # any orientation against the grid
            gx, gy = np.arange(-78, 79, 2.0), np.arange(-10, 11, 2.0)
            z = LinearNDInterpolator(np.column_stack([px, py]), f(px) + rng.normal(0, 0.1, n))(*np.meshgrid(gx, gy))
            a = np.nan_to_num(z, nan=0.0)
            sh = rng.uniform(-1, 1)
            x = np.arange(-75, 76, 1.0)
            h = bilinear(a, np.full(len(x), 5.0), (x + sh + 78) / 2)
            s = one_section(h, 3.0)
            if s["ok"]:
                rows.append(dict(depth=depth, bottom=bottom, H=s["H"] / depth, floor=s.get("floor", np.nan) / depth,
                                 top=s["top"] / top, csa=s["csa"] / ((bottom + top) / 2 * depth),
                                 top_f=s.get("top_f", np.nan) / top,
                                 csa_f=s.get("csa_f", np.nan) / ((bottom + top) / 2 * depth)))
    b = pd.DataFrame(rows).groupby(["depth", "bottom"]).median()
    b = (1 / b).rename(columns=lambda c: "true_over_lidar_" + c).round(2)
    b.to_csv(OUT / "lidar_bias.csv")
    print(b)


LC = {"tree": (10, 20), "grass": (30, 90, 95), "arable": (40,), "built": (50,), "bare": (60, 70, 100), "water": (80,)}


def floor_table():
    """Areas (km2) of valley floor by unit and by reach, land cover and flood zone."""
    r = pd.read_parquet(MODEL / "reaches.parquet", columns=["uid"])
    f = {k: rasterio.open(p) for k, p in dict(c=MODEL / "reach_catchments_25m.tif", v=WORK / "valley_25m.tif",
                                              b=WORK / "valley_river_25m.tif", z=RAW / "floodzones_25m.tif",
                                              l=ROOT / "data/interim/grids/landcover_25m.tif").items()}
    acc = []
    for i in range(0, f["c"].height, 1000):
        w = Window(0, i, f["c"].width, min(1000, f["c"].height - i))
        a = {k: q.read(1, window=w) for k, q in f.items()}
        m = (a["c"] >= 0) & ((a["v"] > 0) | (a["z"] > 0))
        lc = np.zeros(256, "uint8")
        for n, (k, cl) in enumerate(LC.items()):
            lc[list(cl)] = n
        acc.append(pd.DataFrame(dict(i=a["c"][m], v=a["v"][m], river=(a["b"][m] & 4 > 0), z=a["z"][m] & 15, lc=lc[a["l"][m]]))
                   .value_counts().rename("n").reset_index())
    t = pd.concat(acc).groupby(["i", "v", "river", "z", "lc"], as_index=False).n.sum()
    t["km2"] = t.n * 625e-6
    t["uid"] = r.uid.values[t.i]
    t.to_parquet(WORK / "floor_cells.parquet")
    return t


# ---------------------------------------------------------------- rule, lidar regressions, checks
def rule():
    """Straightened flag per node -> share per reach; check against the hillshade labels; reference sinuosity."""
    r = reach_table()
    d = pd.read_parquet(WORK / "nodes.parquet")
    A = r.up_area_km2.values[d.i]
    d["ratio"] = straight_nodes(d, A)
    d["flag"] = is_straight(d.ratio, d.sinu, d.slope) & ~d.pond
    g = d[~d.pond].groupby("i")
    r["straight_share"] = g.flag.mean().reindex(range(len(r))).values
    r["ratio"] = g.ratio.median().reindex(range(len(r))).values
    foreign = r.source.values != "dibavod"
    r.loc[foreign, ["straight_share", "ratio", "sinu", "run200", "piped"]] = np.nan    # terrain-derived lines
    r["straightened"] = r.straight_share > 0.5
    r.to_parquet(WORK / "reach_rule.parquet")
    d[["ratio", "flag"]].astype({"ratio": "float32"}).to_parquet(WORK / "node_flag.parquet")
    p = pd.read_parquet(WORK / "sample_points.parquet")
    f = OUT / "label_check.csv"
    if f.exists():
        l = pd.read_csv(f)[["sid", "eye", "round"]].merge(p[["sid", "node", "x", "y", "i", "area", "slope", "land"]], on="sid")
        l["rid"] = r.rid.values[l.i]
        l["ratio"], l["sinuosity"] = d.ratio.values[l.node], d.sinu.values[l.node]
        l["rule_straight"] = d.flag.values[l.node]
        l[["sid", "round", "eye", "rule_straight", "rid", "x", "y", "area", "slope", "land", "ratio", "sinuosity"]] \
            .round(4).to_csv(f, index=False)
        q = l[l.eye != "U"]
        print(q.groupby(["round", "eye"]).rule_straight.agg(["mean", "size"]))
    return r


XS_VARS = {"floor": "bank_height_m", "top_f": "top_width_m", "bottom": "bottom_width_m", "csa_f": "channel_area_m2"}


def lateral_drop(d, k, off):
    """Lower of the two sides: 25 m terrain `off` metres from the axis minus the smoothed level at the axis (m)."""
    nx, ny = normals(d)
    zr = bank_level_map(d.z, d.chain).values
    with rasterio.open(dtm25()) as a:
        A, T = a.read(1), a.transform
    side = []
    for s in (-1, 1):
        v = []
        for j in range(-4, 5, 2):
            m = np.clip(k + j, 0, len(d) - 1)
            c, r = ~T * (d.x.values[m] + s * nx[m] * off, d.y.values[m] + s * ny[m] * off)
            r, c = np.clip(np.floor(r).astype(int), 0, A.shape[0] - 1), np.clip(np.floor(c).astype(int), 0, A.shape[1] - 1)
            v.append((A[r, c] - zr[m]).astype("float32"))
        side.append(np.nanmedian(np.stack(v), 0))
    return np.minimum(*side)


def design(area, slope, flag, land, wooded, lo):
    la = np.log10(np.clip(area, 0.05, None))
    hi = (land == "highlands").astype(float)
    X = [np.ones(len(la)), la, np.log10(np.clip(slope, 1e-4, 1)), flag, flag * la, (land == "flysch").astype(float), hi,
         hi * la, wooded]
    if lo is not None:
        X.append(np.clip(lo, -1, 4))
    return np.column_stack(X).astype(float)


NAMES = ["const", "log10_area", "log10_slope", "straightened", "straightened_x_log10_area", "flysch", "highlands",
         "highlands_x_log10_area", "wooded", "side_height_25m"]


def crossmodel():
    """Log-linear regressions of the lidar cross-sections; prediction for every reach, with and without 25 m lidar."""
    import warnings
    warnings.filterwarnings("ignore", message="All-NaN")
    p = pd.read_parquet(WORK / "sample_points.parquet").merge(pd.read_parquet(WORK / "xsections.parquet"), on="sid")
    d = pd.read_parquet(WORK / "nodes.parquet", columns=["chain", "x", "y", "z", "i", "slope", "pond"])
    f = pd.read_parquet(WORK / "node_flag.parquet")
    r = pd.read_parquet(WORK / "reach_rule.parquet")
    p["flag"] = f.flag.values[p.node]
    p["lo"] = lateral_drop(d, p.node.values, 30 + width0(p.area.values) / 2)
    keep = ["sid", "x", "y", "uid", "i", "land", "cover", "order", "area", "slope", "flag", "n", "confined", "floor",
            "top_f", "bottom", "csa_f", "dike", "lo"]
    q = p[keep].rename(columns={"i": "rid", "flag": "straightened", "confined": "sides_without_bank", "n": "sections",
                                "dike": "crest_above_land_m", "lo": "side_height_25m", **XS_VARS})
    q["area"] = q.area.round(2)
    q["slope"] = q.slope.round(5)
    q.round(3).to_csv(OUT / "lidar_sections.csv", index=False)
    u = p[(p["floor"] > 0.05) & (p.confined < 0.5)]
    k = np.flatnonzero((np.arange(len(d)) % 5 == 0) & ~d.pond.values)
    i = d.i.values[k]
    A = r.up_area_km2.values[i]
    lo = lateral_drop(d, k, 30 + width0(A) / 2)
    flag = np.where(r.source.values[i] == "dibavod", f.flag.values[k].astype(float), np.nanmean(r.straight_share))
    land = r.land.values[i]
    land = np.where(land == "unknown", "highlands", land)
    tree = np.nan_to_num(r.tree20.values[i])
    coef, pred = [], pd.DataFrame({"i": i})
    for v, name in XS_VARS.items():
        z = u[u[v] > 0.05]
        y = np.log(z[v].values)
        for tag in ("lidar25", "plain"):
            X = design(z.area, z.slope, z.flag.astype(float), z.land.values, (z.cover == "wooded").astype(float),
                       z.lo.values if tag == "lidar25" else None)
            b = np.linalg.lstsq(X, y, rcond=None)[0]
            e = y - X @ b
            fold = np.random.default_rng(0).integers(0, 10, len(y))
            cv = np.empty(len(y))
            for j in range(10):
                cv[fold == j] = X[fold == j] @ np.linalg.lstsq(X[fold != j], y[fold != j], rcond=None)[0]
            coef.append(dict(variable=name, model=tag, n=len(y), error_factor=np.exp(e.std(ddof=X.shape[1])),
                             r2_cross_validated=1 - ((y - cv) ** 2).sum() / ((y - y.mean()) ** 2).sum(),
                             mean_over_median=np.exp(e).mean(), **dict(zip(NAMES, b))))
            Xa = design(A, d.slope.values[k], flag, land, tree, np.nan_to_num(lo) if tag == "lidar25" else None)
            pred[f"{name}|{tag}"] = np.exp(np.clip(Xa @ b, -5, 9))
        has = np.isfinite(lo)
        pred[name] = np.where(has, pred[f"{name}|lidar25"], pred[f"{name}|plain"])
    pd.DataFrame(coef).round(4).to_csv(OUT / "section_regression.csv", index=False)
    g = pred.groupby("i")[list(XS_VARS.values())].mean().reindex(range(len(r)))
    g.to_parquet(WORK / "reach_sections.parquet")
    print(pd.DataFrame(coef).iloc[:, :6].round(2).to_string())
    print(g.groupby(r.strahler.values).median().round(2))


def tree_check():
    """Share of the 10 and 20 m bank strips higher than 3 m in ČÚZK surface minus terrain, against WorldCover."""
    p = pd.read_parquet(WORK / "sample_points.parquet")
    d = pd.read_parquet(WORK / "nodes.parquet", columns=["chain", "s", "x", "y", "i"])
    nx, ny = normals(d)
    s = pd.read_parquet(WORK / "shade_nodes.parquet").set_index("node")
    out = []
    for q in p.itertuples():
        f = RAW / "xs" / f"s_{q.sid}.tif"
        if not f.exists():
            continue
        with rasterio.open(f) as a, rasterio.open(RAW / "xs" / f"t_{q.sid}.tif") as b:
            h, T = a.read(1) - b.read(1), a.transform
        k = np.arange(q.node - 30, q.node + 31)
        k = k[(k >= 0) & (k < len(d)) & (k % 2 == 0)]
        k = k[(d.chain.values[k] == q.chain) & (np.abs(d.s.values[k] - q.s) < q.win / 2 - 30)]
        w = float(width0(q.area)) / 2
        r10, r20 = [], []
        for sd in (-1, 1):
            for off in np.arange(1, 20, 2.0):
                x, y = d.x.values[k] + sd * nx[k] * (w + off), d.y.values[k] + sd * ny[k] * (w + off)
                c, r = ~T * (x, y)
                r, c = r.astype(int), c.astype(int)
                ok = (r >= 0) & (c >= 0) & (r < h.shape[0]) & (c < h.shape[1])
                v = h[r[ok], c[ok]] > 3
                r20.append(v)
                if off < 10:
                    r10.append(v)
        kk = [n for n in k if n in s.index]
        out.append(dict(sid=q.sid, lidar10=np.concatenate(r10).mean(), lidar20=np.concatenate(r20).mean(),
                        wc10=s.tree10.loc[kk].mean(), wc20=s.tree20.loc[kk].mean(), area=q.area, land=q.land))
    o = pd.DataFrame(out)
    o.to_parquet(WORK / "tree_check.parquet")
    print(len(o), o[["lidar10", "wc10", "lidar20", "wc20"]].mean().round(3).to_dict(),
          "r", o[["lidar10", "wc10"]].corr().iloc[0, 1].round(2), o[["lidar20", "wc20"]].corr().iloc[0, 1].round(2))
    print(o.groupby(pd.cut(o.wc20, [-.01, .1, .3, .6, .9, 1])).lidar20.agg(["mean", "size"]))
    print(o.groupby(pd.cut(o.area, [0, 2, 20, 200, 1e5]))[["lidar10", "wc10", "lidar20", "wc20"]].mean())
    return o


def floor_cut():
    """Valley floor (< 1 m above bank level) of the checked rivers that lies behind a dike-like crest, per 25 m cell."""
    from scipy.spatial import cKDTree
    k = pd.read_parquet(WORK / "dikes.parquet")
    r = pd.read_parquet(MODEL / "reaches.parquet", columns=["uid", "up_area_km2"])
    w = width0(r.up_area_km2.values[k.i])
    t = cKDTree(k[["x", "y"]].values)
    ref = pd.DataFrame(dict(d1=k.d_l.where(k.dike_l), d0=k.d_r.where(k.dike_r)))
    # a gap of up to 250 m in a dike line is closed
    ref = ref.interpolate(limit=4, limit_area="inside")
    f = {n: rasterio.open(p) for n, p in dict(c=MODEL / "reach_catchments_25m.tif", b=WORK / "valley_river_25m.tif",
                                              z=RAW / "floodzones_25m.tif",
                                              l=ROOT / "data/interim/grids/landcover_25m.tif").items()}
    T, acc = f["c"].transform, []
    for i in range(0, f["c"].height, 1000):
        win = Window(0, i, f["c"].width, min(1000, f["c"].height - i))
        a = {n: q.read(1, window=win) for n, q in f.items()}
        rr, cc = np.nonzero((a["b"] & 4 > 0) & (a["c"] >= 0))
        if not len(rr):
            continue
        x, y = T.c + (cc + 0.5) * 25, T.f - (i + rr + 0.5) * 25
        dist, n = t.query(np.column_stack([x, y]), distance_upper_bound=3500)
        ok = np.isfinite(dist)
        rr, cc, x, y, n = rr[ok], cc[ok], x[ok], y[ok], n[ok]
        off = (x - k.x.values[n]) * k.nx.values[n] + (y - k.y.values[n]) * k.ny.values[n]
        seen = np.where(off > 0, k.ok_l.values[n], k.ok_r.values[n])         # lidar tile there on this side
        rr, cc, x, y, n, off = (v[seen] for v in (rr, cc, x, y, n, off))
        lim = np.where(off > 0, ref.d1.values[n], ref.d0.values[n])
        cut = np.abs(np.hypot(x - k.x.values[n], y - k.y.values[n])) > lim + w[n] / 2
        acc.append(pd.DataFrame(dict(i=a["c"][rr, cc], cut=cut, z=a["z"][rr, cc] & 15, lc=a["l"][rr, cc]))
                   .value_counts().rename("n").reset_index())
    o = pd.concat(acc).groupby(["i", "cut", "z", "lc"], as_index=False).n.sum()
    o["km2"], o["uid"] = o.n * 625e-6, r.uid.values[o.i]
    o.to_parquet(WORK / "floor_cut.parquet")
    print(o.groupby("cut").km2.sum(), o[o.z & 4 > 0].groupby("cut").km2.sum(), o[o.z & 2 > 0].groupby("cut").km2.sum())


# ---------------------------------------------------------------- storage gain and output tables
STRIP = dict(low=10.0, central=25.0, high=45.0)         # m per side; measured beside ditches of 1.2-1.3 m: 12 and 41 m
SHAPE = 0.5                                             # mean water-table rise over the strip / rise at the stream
SY = {"clay": (0.00, 0.02, 0.05), "silt": (0.03, 0.08, 0.19), "sand": (0.10, 0.21, 0.28)}   # Johnson 1967
SINU_Q = dict(low=0.50, central=0.75, high=0.90)        # quantile of the sinuosity of streams not flagged
DEPTH_Q = dict(low=0.50, central=0.25, high=0.10)       # quantile of the depth of streams not flagged
# depth of straightened channels: lidar reads narrow ditches too shallow (stage lidar_bias: about 0.25 m), and tile
# drains can only flow out if the ditch is deeper than they are, so drained farmland gets a least depth (assumption)
BIAS = dict(low=0.0, central=1.0, high=2.0)             # times small_bias()
DRAINED_DEPTH = dict(low=0.0, central=1.0, high=1.3)    # m, reaches with over 15 % tile-drained cropland beside them
RISE_MAX = dict(low=0.5, central=1.0, high=1.5)         # m, a bed is not raised by more (assumption; binds on rivers)
BUILT_MAX = 0.2                                         # built-up share of the bank strips above which: no restoration
SLOPE_B, AREA_B = [0, .002, .005, .01, .02, .05, 1.01], [0, 2, 20, 200, 1000, 1e6]


def small_bias(area):
    """Lidar understates the depth of narrow ditches by about 0.25 m (stage lidar_bias); nil on rivers."""
    return 0.25 * np.clip((10 - width0(area)) / 6, 0, 1)


def tables():
    r = pd.read_parquet(WORK / "reach_rule.parquet")
    s = pd.read_parquet(WORK / "reach_sections.parquet")
    d = pd.read_parquet(WORK / "nodes.parquet", columns=["i", "sinu", "slope", "pond"])
    d["flag"] = pd.read_parquet(WORK / "node_flag.parquet").flag
    p = pd.read_parquet(WORK / "sample_points.parquet").merge(pd.read_parquet(WORK / "xsections.parquet"), on="sid")
    p["flag"] = d.flag.values[p.node]
    u = pd.read_parquet(MODEL / "units.parquet").set_index("uid")
    a = pd.read_parquet(MODEL / "unit_attrs.parquet").set_index("uid")
    cz = r.source.values == "dibavod"
    r = pd.concat([r, s], axis=1)
    r["open_m"] = np.where(cz, r.axis_len, r.length_m) * (1 - r.pond_frac.fillna(0))
    r["straight_m"] = r.open_m * r.straight_share

    # near-natural reference: sinuosity by size and slope, depth by size
    n = d[~d.flag & ~d.pond & cz[d.i]].copy()
    n["ac"] = np.digitize(r.up_area_km2.values[n.i], AREA_B[1:-1])
    n["sc"] = np.digitize(n.slope, SLOPE_B[1:-1])
    ac, sc = np.digitize(r.up_area_km2, AREA_B[1:-1]), np.digitize(r.slope_v.fillna(0.01), SLOPE_B[1:-1])
    q = p[(p["floor"] > 0.05) & (p.confined < 0.3) & ~p.flag]
    qc = np.digitize(q.area, [5, 20, 100, 500])
    rc = np.digitize(r.up_area_km2, [5, 20, 100, 500])
    ref = []
    for c in ("low", "central", "high"):
        t = n.groupby(["ac", "sc"]).sinu.quantile(SINU_Q[c])
        t = t.unstack().ffill(axis=1).bfill(axis=1).clip(1, 2)
        r["sref_" + c] = t.values[ac, sc]
        h = q["floor"].groupby(qc).quantile(DEPTH_Q[c])
        r["dref_" + c] = h.values[rc]
        ref += [dict(case=c, what="sinuosity", area_class_from_km2=AREA_B[i], slope_class_from=SLOPE_B[j], value=t.values[i, j])
                for i in range(5) for j in range(6)]
        ref += [dict(case=c, what="depth_below_land_m", area_class_from_km2=[0, 5, 20, 100, 500][i], value=h.values[i])
                for i in range(5)]
    pd.DataFrame(ref).round(3).to_csv(OUT / "natural_reference.csv", index=False)

    # valley floor
    t = pd.read_parquet(WORK / "floor_cells.parquet")
    f1, f2 = t[t.v == 1], t[t.v > 0]
    r["floor1_ha"] = (f1.groupby("i").km2.sum() * 100).reindex(range(len(r))).fillna(0).values
    r["floor2_ha"] = (f2.groupby("i").km2.sum() * 100).reindex(range(len(r))).fillna(0).values

    # gain of restoring the straightened, not built-up part of each reach
    ok = (r.built20.fillna(0) < BUILT_MAX).values
    L = r.straight_m.fillna(0) * ok
    r["restorable_m"] = L.where(cz)
    now = np.maximum(r.sinu.fillna(1.01), 1.0)
    now = np.where(r.straight_share > 0.8, now, 1.01 + 0.02 * np.clip(np.log10(r.up_area_km2.clip(1)), 0, 3))
    wfloor = np.maximum(r.floor1_ha * 1e4 / r.length_m.clip(10) - r.top_width_m, 0)       # m, both sides together
    soil = a.reindex(r.uid)
    for m, c in enumerate(("low", "central", "high")):
        ext = np.maximum(r["sref_" + c] / now - 1, 0)
        fix = BIAS[c] * small_bias(r.up_area_km2)
        depth = r.bank_height_m + fix
        depth = depth.where(~((r.f_drained > 0.15) & (r.straight_share > 0.5)), np.maximum(depth, DRAINED_DEPTH[c]))
        r["depth_" + c] = depth
        rise = np.clip(depth - (r["dref_" + c] + fix), 0, RISE_MAX[c])
        sy = (soil.clay.values * SY["clay"][m] + soil.silt.values * SY["silt"][m] + soil.sand.values * SY["sand"][m]) / 100
        strip = np.minimum(2 * STRIP[c], np.maximum(wfloor, 10))
        r["extra_len_" + c] = L * ext
        r["bed_rise_" + c] = rise
        r["soil_m3_" + c] = L * (1 + ext) * strip * rise * SHAPE * sy
        csa_new = r.channel_area_m2 / 0.85 * np.minimum((depth - rise) / depth, 1) ** 1.5
        r["chan_m3_" + c] = L * ((1 + ext) * csa_new - r.channel_area_m2 / 0.85)
    r["channel_m3"] = r.channel_area_m2 / 0.85 * r.open_m
    dry = f1[~f1.lc.isin([list(LC).index("built"), list(LC).index("water")])].groupby("i").km2.sum()
    r["floor_free_ha"] = (dry * 100).reindex(range(len(r))).fillna(0).values
    r["floor_beside_ha"] = r.floor_free_ha * (r.restorable_m / r.length_m.clip(10)).clip(0, 1)

    # trees: WorldCover, and the same calibrated on the lidar surface model
    k = pd.read_parquet(WORK / "tree_check.parquet")
    for c in ("10", "20"):
        b = np.polyfit(k["wc" + c], k["lidar" + c], 2)
        r[f"tree{c}_cal"] = np.clip(np.polyval(b, r["tree" + c]), 0, 1)
        print("tree", c, "calibration", b.round(3))

    out = pd.DataFrame(dict(rid=r.rid.astype("int32")))
    cols = dict(sinuosity="sinu", straight_share="straight_share", piped_share="piped", bank_height_m="bank_height_m",
                top_width_m="top_width_m", bottom_width_m="bottom_width_m", channel_area_m2="channel_area_m2",
                valley_floor_1m_ha="floor1_ha", valley_floor_2m_ha="floor2_ha", tree_share_10m="tree10",
                tree_share_20m="tree20", tree_share_20m_cal="tree20_cal", no_tree_share="bare_both",
                restorable_m="restorable_m", extra_length_m="extra_len_central", bed_rise_m="bed_rise_central",
                soil_water_gain_m3="soil_m3_central", channel_depth_m="depth_central")
    for n_, c in cols.items():
        v = r[c].astype("float64").values.copy()
        if n_ in ("extra_length_m", "soil_water_gain_m3"):
            v[~cz] = np.nan
        if n_ == "bed_rise_m":
            v[~cz | ~(r.straight_share.values > 0)] = np.nan
        with np.errstate(all="ignore"):
            mag = 10.0 ** (2 - np.floor(np.log10(np.where(v == 0, 1, np.abs(v)))))
            out[n_] = (np.round(v * mag) / mag).astype("float32")                          # three digits
    out["straightened"] = (r.straight_share > 0.5).values & cz
    out["mapped"] = cz                                   # False: terrain-derived line abroad, no straightness
    out.to_parquet(OUT / "reach_channels.parquet", compression="zstd", compression_level=19, index=False)
    print("reach file MB", (OUT / "reach_channels.parquet").stat().st_size / 1e6)
    r.to_parquet(WORK / "reach_all.parquet")

    # ---- per unit
    g = r[cz].groupby("uid")
    T = pd.DataFrame(index=u.index)
    T["chp"] = u.chp
    T["stream_km"] = r.groupby("uid").open_m.sum() / 1e3
    T["mapped_stream_km"] = g.open_m.sum() / 1e3
    T["straightened_km"] = g.straight_m.sum() / 1e3
    T["straightened_share"] = T.straightened_km / T.mapped_stream_km.replace(0, np.nan)
    T["piped_km"] = (r.piped * r.axis_len)[cz].groupby(r.uid[cz]).sum() / 1e3
    T["sinuosity"] = (r.sinu * r.open_m)[cz].groupby(r.uid[cz]).sum() / (r.open_m * r.sinu.notna())[cz].groupby(r.uid[cz]).sum()
    wm = lambda c: (r[c] * r.open_m).groupby(r.uid).sum() / (r.open_m * r[c].notna()).groupby(r.uid).sum()
    T["bank_height_m"], T["top_width_m"], T["bottom_width_m"] = wm("bank_height_m"), wm("top_width_m"), wm("bottom_width_m")
    T["channel_volume_m3"] = r.groupby("uid").channel_m3.sum()
    piv = f1.assign(lc=f1.lc.map(dict(enumerate(LC)))).pivot_table(index="uid", columns="lc", values="km2", aggfunc="sum")
    T["floor_1m_km2"] = f1.groupby("uid").km2.sum()
    T["floor_2m_km2"] = f2.groupby("uid").km2.sum()
    for c in ("arable", "grass", "tree", "built", "water"):
        T[f"floor_{c}_km2"] = piv.get(c)
    main = f1[r.up_area_km2.values[f1.i] >= 5]
    T["floor_1m_streams_over_5km2_km2"] = main.groupby("uid").km2.sum()
    for b, c in ((1, "q5"), (2, "q20"), (4, "q100"), (8, "largest_flood")):
        T[f"zone_{c}_km2"] = t[t.z & b > 0].groupby("uid").km2.sum()
    floor_cols = [c for c in T if c.startswith(("floor_", "zone_"))]
    T[floor_cols] = T[floor_cols].fillna(0)
    free = f1[~f1.lc.isin([list(LC).index("built"), list(LC).index("water")])].groupby("uid").km2.sum()
    T["floor_store_03m_m3"] = free.reindex(T.index).fillna(0) * 1e6 * 0.3
    T["floor_store_05m_m3"] = free.reindex(T.index).fillna(0) * 1e6 * 0.5
    cut = pd.read_parquet(WORK / "floor_cut.parquet")
    T["river_floor_checked_km2"] = cut.groupby("uid").km2.sum()
    T["river_floor_behind_dikes_km2"] = cut[cut.cut].groupby("uid").km2.sum()
    T["river_floor_behind_dikes_dry_q20_km2"] = cut[cut.cut & (cut.z & 2 == 0)].groupby("uid").km2.sum()
    dk = [c for c in T if c.startswith("river_floor_")]
    T[dk] = T[dk].fillna(0)
    T["restorable_km"] = g.restorable_m.sum() / 1e3
    for c in ("low", "central", "high"):
        T[f"extra_length_{c}_km"] = g["extra_len_" + c].sum() / 1e3
        T[f"soil_water_{c}_m3"] = g["soil_m3_" + c].sum()
    T["channel_change_central_m3"] = g.chan_m3_central.sum()
    T["floor_beside_restorable_km2"] = g.floor_beside_ha.sum() / 100
    T["bed_rise_central_m"] = (r.bed_rise_central * r.restorable_m)[cz].groupby(r.uid[cz]).sum() / g.restorable_m.sum().replace(0, np.nan)
    T["tree_share_10m"], T["tree_share_20m"], T["tree_share_20m_cal"] = wm("tree10"), wm("tree20"), wm("tree20_cal")
    T["no_tree_km"] = (r.bare_both * r.open_m).groupby(r.uid).sum() / 1e3
    T["one_bank_bare_km"] = (r.bare_one * r.open_m).groupby(r.uid).sum() / 1e3
    mostly_abroad = T.mapped_stream_km.fillna(0) < 0.5 * T.stream_km.fillna(0)
    T.loc[mostly_abroad, ["straightened_km", "straightened_share", "piped_km", "sinuosity", "restorable_km"]
          + [c for c in T if c.startswith(("extra_length", "soil_water_", "channel_change", "bed_rise",
                                                   "floor_beside"))]] = np.nan
    T.index.name = "uid"
    T.astype({c: "float64" for c in T.columns if c != "chp"}).round(4).to_csv(OUT / "unit_channels.csv")
    summary(r[cz], T, t, cut)


def summary(r, T, t, cut):
    """Tables by stream order and landscape, and basin totals (long format: what, value, unit)."""
    r = r.copy()
    k = 1e-3
    r["w"] = r.restorable_m * r.bed_rise_central
    by = []
    for col in ("strahler", "land"):
        g = r.groupby(col)
        b = pd.DataFrame(dict(stream_km=g.open_m.sum() * k, straightened_km=g.straight_m.sum() * k,
                              piped_km=(r.piped * r.axis_len).groupby(r[col]).sum() * k,
                              restorable_km=g.restorable_m.sum() * k, extra_length_km=g.extra_len_central.sum() * k,
                              bed_rise_m=g.w.sum() / g.restorable_m.sum(), soil_water_m3=g.soil_m3_central.sum(),
                              no_tree_km=(r.bare_both * r.open_m).groupby(r[col]).sum() * k,
                              one_bank_bare_km=(r.bare_one * r.open_m).groupby(r[col]).sum() * k,
                              tree_share_20m=(r.tree20 * r.open_m).groupby(r[col]).sum() / g.open_m.sum(),
                              tree_share_20m_cal=(r.tree20_cal * r.open_m).groupby(r[col]).sum() / g.open_m.sum(),
                              bank_height_lidar_m=g.bank_height_m.median(), depth_corrected_m=g.depth_central.median()))
        b.insert(4, "straightened_share", b.straightened_km / b.stream_km)
        b = b.reset_index(names="class")
        b.insert(0, "by", col)
        by.append(b)
    pd.concat(by).round(3).to_csv(OUT / "by_order_and_landscape.csv", index=False)
    S = []
    add = lambda what, v, unit, kind: S.append(dict(what=what, value=round(float(v), 4), unit=unit, kind=kind))
    add("streams mapped in Czechia, open channel", r.open_m.sum() * k, "km", "measured")
    add("of which straightened (rule)", r.straight_m.sum() * k, "km", "derived")
    add("of which straightened (rule)", r.straight_m.sum() / r.open_m.sum(), "share", "derived")
    add("piped underground (ZABAGED)", (r.piped * r.axis_len).sum() * k, "km", "measured")
    add("restorable: straightened, bank strips under 20 % built-up", r.restorable_m.sum() * k, "km", "derived")
    for c in ("low", "central", "high"):
        add(f"extra channel length if restored, {c}", r["extra_len_" + c].sum() * k, "km", "derived")
        add(f"bed raised, mean over restorable length, {c}", (r["bed_rise_" + c] * r.restorable_m).sum() / r.restorable_m.sum(), "m", "derived")
        add(f"re-wetted soil water, {c}", r["soil_m3_" + c].sum() * 1e-6, "mil. m3", "derived")
        add(f"re-wetted soil water per restored km, {c}", r["soil_m3_" + c].sum() / (r.restorable_m.sum() * k), "m3/km", "derived")
        add(f"change of bankfull channel volume, {c}", r["chan_m3_" + c].sum() * 1e-6, "mil. m3", "derived")
    add("valley floor beside restorable reaches (<1 m, not built-up)", r.floor_beside_ha.sum() / 100, "km2", "derived")
    add("bankfull volume of all channels today", r.channel_m3.sum() * 1e-6, "mil. m3", "derived")
    f = t[t.v == 1]
    add("valley floor < 1 m above bank level, whole basin", f.km2.sum(), "km2", "derived")
    add("valley floor < 2 m above bank level, whole basin", t[t.v > 0].km2.sum(), "km2", "derived")
    add("valley floor < 1 m, streams over 5 km2 only", T.floor_1m_streams_over_5km2_km2.sum(), "km2", "derived")
    for n, c in enumerate(LC):
        add(f"land cover of the valley floor < 1 m: {c}", f[f.lc == n].km2.sum() / f.km2.sum(), "share", "derived")
    for h in ("03", "05"):
        add(f"water on the unbuilt valley floor at 0.{h[1]} m", T[f"floor_store_{h}m_m3"].sum() * 1e-6, "mil. m3", "derived")
    for b, c in ((1, "5-year"), (2, "20-year"), (4, "100-year"), (8, "largest recorded")):
        add(f"official flood zone, {c} flood", t[t.z & b > 0].km2.sum(), "km2", "measured")
    add("floor of the main rivers checked for dikes", cut.km2.sum(), "km2", "derived")
    add("of which behind dikes or road banks", cut[cut.cut].km2.sum(), "km2", "derived")
    add("of which behind them and outside the 20-year zone", cut[cut.cut & (cut.z & 2 == 0)].km2.sum(), "km2", "derived")
    add("of which behind them and outside the 100-year zone", cut[cut.cut & (cut.z & 4 == 0)].km2.sum(), "km2", "derived")
    q = cut[cut.z & 4 > 0]
    add("of the checked floor inside the 100-year zone", q.km2.sum(), "km2", "derived")
    add("of the checked floor inside the 20-year zone", cut[cut.z & 2 > 0].km2.sum(), "km2", "derived")
    d = pd.read_parquet(WORK / "dikes.parquet")
    add("river banks checked for dikes", (d.ok_l.sum() + d.ok_r.sum()) * 0.05, "km of bank", "measured")
    add("of which with a dike-like crest within 390 m", (d.dike_l.sum() + d.dike_r.sum()) * 0.05, "km of bank", "derived")
    m = r.open_m.sum()
    add("trees on the 20 m bank strips, WorldCover", (r.tree20 * r.open_m).sum() / m, "share", "measured")
    add("trees on the 20 m bank strips, calibrated on lidar", (r.tree20_cal * r.open_m).sum() / m, "share", "derived")
    add("streams with no tree on either strip, WorldCover", (r.bare_both * r.open_m).sum() * k, "km", "measured")
    add("streams with at least one bare bank, WorldCover", (r.bare_one * r.open_m).sum() * k, "km", "measured")
    b = pd.DataFrame(S)
    b.to_csv(OUT / "basin_totals.csv", index=False)
    print(b.to_string())


STAGES = {
    "download": [dl_dtm25, dl_zabaged, dl_flood],
    "lines": [reach_axes, nodes, shade_nodes],
    "sample": [draw_sample, dl_sample, xsections, lidar_bias],
    "rule": [rule, crossmodel],
    "floodplain": [floodplain, floor_table, dl_river, dikes, floor_cut],
    "shade": [tree_check],
    "tables": [tables],
}

if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:]:
        for fn in STAGES[name]:
            print("--", fn.__name__, flush=True)
            fn()
