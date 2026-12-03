"""Reach-level stream network: every mapped stream segment with downstream topology and its own
direct contributing area, nested inside the authoritative ČHMÚ catchment units.

    python -m voda.prep.reaches            # full rebuild (re-runnable; caches in data/interim/reaches)

Inputs   data/model/units.gpkg, DIBAVOD A02 (fine stream segments), A05 (water bodies), B01 (Czech
         1st-order basins = Czech territory), data/interim/grids/dem_30m.tif (25 m, EPSG:3035),
         optional OSM waterways under data/raw/osm/ (burned into the DEM outside Czechia).
Outputs  data/model/reaches.parquet, reaches.gpkg, reach_catchments_25m.tif,
         reach_unit_check.parquet, REACHES.md

Method (details and check results are written to data/model/REACHES.md):
 1. A02 segments whose sampled length lies >= 50 % inside the domain -> reaches (A02 UTOKJN_ID is the
    downstream segment; verified: segment end == start of UTOKJN_ID segment for 99.9 %).
    Topology repair: duplicate ids, pointers leaving the domain (followed through outside segments),
    pointers disagreeing with geometry (re-pointed to the segment the end node touches), missing
    pointers whose end touches a segment, bifurcations (UTOKJN_F; single pointer kept = main channel
    = same TOK_ID), cycles; remaining sinks inside the domain linked by D8 tracing on a 100 m DEM.
 2. Outside Czechia: D8 streams from the DEM (A02 + OSM burned) with an accumulation threshold
    calibrated per region to reproduce the A02 drainage density of the neighbouring Czech units;
    split at confluences and unit boundaries; source="dem".
 3. Per unit: D8 from the burned DEM masked to the unit; every cell is labelled with the first
    reach (of its own unit) it drains to; cells not reaching one get the nearest own reach
    (Euclidean). Units with no reach get one synthetic reach along the DEM main flow path.
 4. Attributes, Strahler order, accumulated areas, slopes, ponds; consistency checks vs. units.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
import shapely
from rasterio import features
from rasterio.windows import Window

ROOT = Path(__file__).resolve().parents[2]
DIB = ROOT / "data/raw/dibavod"
A02 = DIB / "dib_A02_Vodni_tok_JU/A02_Vodni_tok_JU.shp"
A05 = DIB / "dib_A05_Vodni_nadrze/A05_Vodni_nadrze.shp"
B01 = DIB / "dib_B01_Oblasti_povodi/B01_Oblasti_povodi.shp"  # river basin districts = Czech territory
OSM = ROOT / "data/raw/osm"
DEM = ROOT / "data/interim/grids/dem_30m.tif"
DEM100 = ROOT / "data/interim/grids/dem_100m.tif"
UNITS = ROOT / "data/model/units.gpkg"
OUT = ROOT / "data/model"
CACHE = ROOT / "data/interim/reaches"
CRS = 3035
NODATA = -9999.0
BURN_M = 15.0           # stream burning depth (m)
CELL = 25.0
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


# ------------------------------------------------------------------------------------------------
# grids
# ------------------------------------------------------------------------------------------------
class Grid:
    def __init__(self, path=DEM):
        with rasterio.open(path) as r:
            self.transform, self.width, self.height, self.crs = r.transform, r.width, r.height, r.crs
            self.profile = r.profile
        self.x0, self.y0 = self.transform.c, self.transform.f
        self.res = self.transform.a

    def rowcol(self, x, y):
        c = np.floor((np.asarray(x) - self.x0) / self.res).astype(np.int64)
        r = np.floor((self.y0 - np.asarray(y)) / self.res).astype(np.int64)
        return r, c

    def inside(self, r, c):
        return (r >= 0) & (r < self.height) & (c >= 0) & (c < self.width)

    def xy(self, r, c):
        return self.x0 + (np.asarray(c) + 0.5) * self.res, self.y0 - (np.asarray(r) + 0.5) * self.res

    def window(self, bounds, pad=2):
        x0, y0, x1, y1 = bounds
        c0 = max(int(math.floor((x0 - self.x0) / self.res)) - pad, 0)
        c1 = min(int(math.ceil((x1 - self.x0) / self.res)) + pad, self.width)
        r0 = max(int(math.floor((self.y0 - y1) / self.res)) - pad, 0)
        r1 = min(int(math.ceil((self.y0 - y0) / self.res)) + pad, self.height)
        return r0, r1, c0, c1


def rasterize(shapes, grid: Grid, fill, dtype, all_touched=False):
    return features.rasterize(shapes, out_shape=(grid.height, grid.width), transform=grid.transform,
                              fill=fill, dtype=dtype, all_touched=all_touched)


def cached_array(name, fn):
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"{name}.npy"
    if p.exists():
        return np.load(p, mmap_mode=None)
    a = fn()
    np.save(p, a)
    return a


# ------------------------------------------------------------------------------------------------
# 1. A02 reaches and topology
# ------------------------------------------------------------------------------------------------
def endpoints(geoms):
    s, t = [], []
    for g in geoms:
        if g.geom_type == "MultiLineString":
            parts = list(g.geoms)
            s.append(parts[0].coords[0][:2]); t.append(parts[-1].coords[-1][:2])
        else:
            c = g.coords
            s.append(c[0][:2]); t.append(c[-1][:2])
    return np.array(s), np.array(t)


def sample_uid(geoms, uidr, grid: Grid, step=10.0):
    """Majority unit and in-domain fraction of each line (points every `step` m)."""
    lens = shapely.length(geoms)
    npts = np.maximum(np.ceil(lens / step).astype(int), 2)
    gi = np.repeat(np.arange(len(geoms)), npts)
    k = np.concatenate([(np.arange(n) + 0.5) / n for n in npts])
    pts = shapely.line_interpolate_point(geoms[gi], k, normalized=True)
    xy = shapely.get_coordinates(pts)
    r, c = grid.rowcol(xy[:, 0], xy[:, 1])
    ok = grid.inside(r, c)
    u = np.full(len(r), -1, np.int32)
    u[ok] = uidr[r[ok], c[ok]]
    df = pd.DataFrame({"g": gi, "u": u})
    frac_in = df.assign(i=df.u >= 0).groupby("g").i.mean().reindex(range(len(geoms))).values
    cnt = df[df.u >= 0].groupby(["g", "u"]).size().reset_index(name="n")
    cnt = cnt.sort_values(["g", "n"], ascending=[True, False]).drop_duplicates("g")
    maj = np.full(len(geoms), -1, np.int32)
    maj[cnt.g.values] = cnt.u.values
    return maj, frac_in


def creates_cycle(nxt, i, j, maxsteps=200000):
    """Would setting nxt[i] = j create a cycle (j drains to i)?"""
    k, s = j, 0
    while k >= 0 and s < maxsteps:
        if k == i:
            return True
        k = nxt[k]; s += 1
    return False


def load_a02(units, uidr, grid, stats):
    log("reading A02")
    dom_b = units.to_crs(5514).total_bounds
    a = pyogrio.read_dataframe(A02, bbox=tuple(dom_b), encoding="cp1250")
    stats["a02_read_bbox"] = len(a)
    for c in ("UTOKJ_ID", "UTOKJN_ID", "UTOKJN_F", "TOK_ID"):
        a[c] = a[c].fillna(0).round().astype(np.int64)
    ndup = int(a.UTOKJ_ID.duplicated().sum())
    a["len5514"] = a.geometry.length
    a = a.sort_values("len5514", ascending=False).drop_duplicates("UTOKJ_ID").sort_index()
    stats["dup_ids_dropped"] = ndup
    a = a.to_crs(CRS).reset_index(drop=True)
    g = a.geometry.values
    multi = shapely.get_type_id(g) == 5
    if multi.any():
        g[multi] = shapely.line_merge(g[multi])
    a = a.set_geometry(g)
    stats["multilines"] = int(multi.sum())
    stats["multilines_unmergeable"] = int((shapely.get_type_id(a.geometry.values) == 5).sum())
    log("sampling unit membership")
    maj, frac = sample_uid(a.geometry.values, uidr, grid)
    a["uid"], a["frac_in"] = maj, frac
    keep = (a.frac_in >= 0.5) & (a.uid >= 0)
    stats["a02_touching_domain"] = int((a.frac_in > 0).sum())
    stats["a02_kept"] = int(keep.sum())
    stats["a02_dropped_mostly_outside"] = int(((a.frac_in > 0) & ~keep).sum())
    return a, keep.values


def merge_runs(u, L, min_run, protect=()):
    """Merge runs shorter than min_run (or outside the domain) into the longer neighbour run.
    Runs whose unit is in `protect` are never merged away."""
    u = u.copy()
    n = len(u)
    runs = compress_runs(u)
    for _ in range(200):
        if len(runs) == 1:
            break
        lens = np.array([(b - a_) * L / n for _, a_, b in runs])
        small = [k for k in range(len(runs))
                 if runs[k][0] < 0 or (lens[k] < min_run and runs[k][0] not in protect)]
        if not small:
            break
        k = min(small, key=lambda q: lens[q])
        nb = [q for q in (k - 1, k + 1) if 0 <= q < len(runs)]
        q = max(nb, key=lambda q: (runs[q][0] >= 0, lens[q]))
        u[runs[k][1]:runs[k][2]] = runs[q][0]
        runs = compress_runs(u)
    return runs


def split_at_units(r, uidr, grid, stats, step=10.0, min_run=100.0):
    """Cut A02 segments where they cross a unit boundary (runs < min_run m are merged into the
    longer neighbour run, so boundary wiggles do not create slivers).  Units that would end up with no
    piece at all (small units on a main river, e.g. split at a gauge or dam) keep their run on the line
    that has the most length inside them, however short.  Pieces are chained; pointers to a segment go
    to its first piece.  Returns a new table with `nxt`, `piece` and endpoints."""
    from shapely.ops import substring
    geoms = r.geometry.values
    upl = accumulate(r.nxt.values, r.geometry.length.values, topo_order(r.nxt.values))
    raw = {}
    for i, g in enumerate(geoms):
        L = g.length
        if g.geom_type != "LineString" or L < 20:
            continue
        n = max(int(math.ceil(L / step)), 2)
        f = (np.arange(n) + 0.5) / n
        pts = shapely.get_coordinates(shapely.line_interpolate_point(g, f, normalized=True))
        rr, cc = grid.rowcol(pts[:, 0], pts[:, 1])
        ok = grid.inside(rr, cc)
        u = np.full(n, -1, np.int32)
        u[ok] = uidr[rr[ok], cc[ok]]
        if (u != u[0]).any():
            raw[i] = u
    # pass 1
    runs_of = {i: merge_runs(u, geoms[i].length, min_run) for i, u in raw.items()}
    has_piece = set(r.uid.values[[i for i in range(len(r)) if i not in raw]].tolist())
    for rl in runs_of.values():
        has_piece |= {q for q, _, _ in rl if q >= 0}
    # orphan units: present in samples but without a piece
    best = {}
    for i, u in raw.items():
        vals, cnt = np.unique(u[u >= 0], return_counts=True)
        for q, c_ in zip(vals, cnt):
            if q in has_piece:
                continue
            key = (c_, upl[i])
            if q not in best or key > best[q][0]:
                best[q] = (key, i)
    prot = {}
    for q, (_, i) in best.items():
        prot.setdefault(i, set()).add(int(q))
    for i, ps in prot.items():
        runs_of[i] = merge_runs(raw[i], geoms[i].length, min_run, protect=ps)
    stats["orphan_units_given_a_piece"] = len(best)

    rows_geom, rows_src, rows_uid, rows_piece = [], [], [], []
    first_piece = np.zeros(len(r), np.int64)
    last_piece = np.zeros(len(r), np.int64)
    nsplit = 0
    for i, g in enumerate(geoms):
        runs = runs_of.get(i)
        if runs is not None and (len(runs) == 1 or runs[0][0] < 0):
            runs = None
        first_piece[i] = len(rows_geom)
        if runs is None:
            rows_geom.append(g); rows_src.append(i); rows_uid.append(int(r.uid.values[i])); rows_piece.append(0)
        else:
            nsplit += 1
            n = len(raw[i])
            for k, (uu, a_, b) in enumerate(runs):
                rows_geom.append(substring(g, a_ / n, b / n, normalized=True))
                rows_src.append(i); rows_uid.append(int(uu)); rows_piece.append(k)
        last_piece[i] = len(rows_geom) - 1
    src = np.array(rows_src)
    out = r.iloc[src].reset_index(drop=True).copy()
    out = out.set_geometry(gpd.GeoSeries(rows_geom, crs=r.crs).values)
    out["uid"] = rows_uid
    out["piece"] = rows_piece
    nxt = np.full(len(out), -1, np.int64)
    for p in range(len(out)):
        i = src[p]
        if p < last_piece[i]:
            nxt[p] = p + 1
        else:
            j = r.nxt.values[i]
            nxt[p] = first_piece[j] if j >= 0 else -1
    out["nxt"] = nxt
    is_last = np.zeros(len(out), bool); is_last[last_piece] = True
    out.loc[~is_last, "has_fork"] = False
    s, t = endpoints(out.geometry.values)
    out["sx"], out["sy"], out["tx"], out["ty"] = s[:, 0], s[:, 1], t[:, 0], t[:, 1]
    stats["a02_segments_split_at_unit_boundaries"] = nsplit
    stats["a02_pieces"] = len(out)
    return out


def compress_runs(u):
    """[(value, start, stop), ...] of constant runs in a 1-D array."""
    b = np.flatnonzero(np.diff(u)) + 1
    st = np.r_[0, b]
    en = np.r_[b, len(u)]
    return [(int(u[a_]), int(a_), int(e)) for a_, e in zip(st, en)]


def build_topology(a, keep, stats):
    """Return reach table (kept A02 only) with `nxt` (row index) and `topo_fix` flags."""
    full_idx = pd.Series(np.arange(len(a)), index=a.UTOKJ_ID.values)
    full_nxt = a.UTOKJN_ID.map(full_idx).fillna(-1).astype(np.int64).values
    kept_rows = np.where(keep)[0]
    pos = np.full(len(a), -1, np.int64)
    pos[kept_rows] = np.arange(len(kept_rows))
    r = a.iloc[kept_rows].reset_index(drop=True)
    n = len(r)
    s, t = endpoints(r.geometry.values)
    r["sx"], r["sy"], r["tx"], r["ty"] = s[:, 0], s[:, 1], t[:, 0], t[:, 1]
    fix = np.array([""] * n, dtype=object)
    nxt = np.full(n, -1, np.int64)
    c = {"ptr_absent": 0, "ptr_self": 0, "ptr_outside_followed": 0, "ptr_leaves_domain": 0}
    for i, fi in enumerate(kept_rows):
        if r.UTOKJN_ID[i] == r.UTOKJ_ID[i]:
            c["ptr_self"] += 1
            continue
        j = full_nxt[fi]
        if j < 0:
            c["ptr_absent"] += 1
            continue
        steps = 0
        while j >= 0 and pos[j] < 0 and steps < 50:
            j = full_nxt[j]; steps += 1
        if j >= 0 and pos[j] >= 0:
            nxt[i] = pos[j]
            if steps:
                c["ptr_outside_followed"] += 1; fix[i] = "ptr_followed_outside"
        else:
            c["ptr_leaves_domain"] += 1
    stats.update(c)

    tree = shapely.STRtree(r.geometry.values)
    E = shapely.points(r.tx.values, r.ty.values)
    Sp = shapely.points(r.sx.values, r.sy.values)
    tok = r.TOK_ID.values

    def candidates(i, tol=1.0):
        cand = tree.query(E[i], predicate="dwithin", distance=tol)
        cand = cand[cand != i]
        if len(cand) == 0:
            return []
        ds = shapely.distance(E[i], Sp[cand])
        # ranking: start touch + same stream, start touch, interior touch + same stream, interior
        key = [(0 if ds[k] < tol else 2) + (0 if tok[j] == tok[i] else 1) for k, j in enumerate(cand)]
        return [cand[k] for k in np.argsort(key, kind="stable")]

    # pointers disagreeing with geometry
    m = nxt >= 0
    d = np.full(n, np.nan)
    d[m] = np.hypot(r.tx.values[m] - r.sx.values[nxt[m]], r.ty.values[m] - r.sy.values[nxt[m]])
    bad = np.where(d > 1.0)[0]
    g = {"geom_mismatch": len(bad), "geom_mismatch_repointed": 0, "geom_mismatch_kept_near": 0,
         "geom_mismatch_kept_gap": 0}
    gaps = []
    for i in bad:
        dn = shapely.distance(E[i], r.geometry.values[nxt[i]])
        if dn < 1.0:            # end lies on the interior of its next segment: harmless T-junction
            g["geom_mismatch_kept_near"] += 1; fix[i] = "ptr_ok_interior"
            continue
        done = False
        for j in candidates(i):
            if not creates_cycle(nxt, i, j):
                nxt[i] = j; fix[i] = "ptr_repointed_geom"; g["geom_mismatch_repointed"] += 1; done = True
                break
        if not done:
            if dn < 50:
                g["geom_mismatch_kept_near"] += 1; fix[i] = "ptr_kept_near"
            else:
                g["geom_mismatch_kept_gap"] += 1; fix[i] = "ptr_kept_gap"
                gaps.append((int(r.UTOKJ_ID[i]), str(r.NAZ_TOK[i]), round(float(dn))))
    stats.update(g)
    stats["geom_gap_examples"] = gaps[:15]

    # missing pointers whose end touches another segment
    added = 0
    for i in np.where(nxt < 0)[0]:
        for j in candidates(i):
            if not creates_cycle(nxt, i, j):
                nxt[i] = j; fix[i] = "ptr_added_geom"; added += 1
                break
    stats["ptr_added_geom"] = added

    # bifurcations
    fork = (r.UTOKJN_F.values > 0) & (r.UTOKJN_F.values != r.UTOKJN_ID.values)
    fidx = pd.Series(np.arange(n), index=r.UTOKJ_ID.values)
    ft = r.UTOKJN_F.map(fidx).fillna(-1).astype(np.int64).values
    stats["bifurcations_utokjn_f"] = int(fork.sum())
    fk = np.where(fork & (ft >= 0) & (nxt >= 0))[0]
    same_n = tok[nxt[fk]] == tok[fk]
    same_f = tok[ft[fk]] == tok[fk]
    stats["bifurc_main_same_tok"] = int(same_n.sum())
    stats["bifurc_neither_same_tok"] = int((~same_n & ~same_f).sum())
    switched = 0
    for i in fk[~same_n & same_f]:      # main channel = continuation of the same stream
        if not creates_cycle(nxt, i, ft[i]):
            nxt[i] = ft[i]; fix[i] = "bifurc_main_switched"; switched += 1
    stats["bifurc_main_switched"] = switched
    indeg = np.bincount(nxt[nxt >= 0], minlength=n)
    hw = np.where(indeg == 0)[0]
    from scipy.spatial import cKDTree
    te = cKDTree(np.c_[r.tx.values, r.ty.values])
    dd, _ = te.query(np.c_[r.sx.values[hw], r.sy.values[hw]])
    side = hw[dd < 1.0]
    stats["side_arms_offtakes"] = int(len(side))
    fix[side] = np.where(fix[side] == "", "side_arm", fix[side])

    # cycles
    ncyc = 0
    state = np.zeros(n, np.int8)
    for i in range(n):
        path, j = [], i
        while j >= 0 and state[j] == 0:
            state[j] = 1; path.append(j); j = nxt[j]
        if j >= 0 and state[j] == 1:     # cycle through j
            cyc = [j]; k = nxt[j]
            while k != j:
                cyc.append(k); k = nxt[k]
            dist = [np.hypot(r.tx[q] - r.sx[nxt[q]], r.ty[q] - r.sy[nxt[q]]) for q in cyc]
            q = cyc[int(np.argmax(dist))]
            nxt[q] = -1; fix[q] = "cycle_broken"; ncyc += 1
        for p in path:
            state[p] = 2
    stats["cycles_broken"] = ncyc
    r["nxt"] = nxt
    r["topo_fix"] = fix
    r["has_fork"] = fork
    return r


# ------------------------------------------------------------------------------------------------
# helpers on reach graphs
# ------------------------------------------------------------------------------------------------
def link_nearest_in_unit(rch, i, D, maxdist=None):
    """Point reach i to the nearest reach of unit D (no cycles).  Returns True if linked."""
    cand = np.where(rch.uid.values == D)[0]
    cand = cand[cand != i]
    if len(cand) == 0:
        return False
    pt = shapely.points(rch.tx.values[i], rch.ty.values[i])
    dist = shapely.distance(pt, rch.geometry.values[cand])
    nxt = rch.next_rid.values
    for k in np.argsort(dist)[:20]:
        if maxdist is not None and dist[k] > maxdist:
            return False
        if not creates_cycle(nxt, i, cand[k]):
            rch.loc[i, "next_rid"] = cand[k]
            return True
    return False


def topo_order(nxt):
    n = len(nxt)
    indeg = np.bincount(nxt[nxt >= 0], minlength=n)
    st = list(np.where(indeg == 0)[0])
    order = []
    while st:
        i = st.pop(); order.append(i)
        j = nxt[i]
        if j >= 0:
            indeg[j] -= 1
            if indeg[j] == 0:
                st.append(j)
    if len(order) != n:
        raise RuntimeError(f"cycle in reach network ({n - len(order)} reaches)")
    return np.array(order)


def accumulate(nxt, val, order):
    up = val.astype(float).copy()
    for i in order:
        j = nxt[i]
        if j >= 0:
            up[j] += up[i]
    return up


def strahler(nxt, order):
    n = len(nxt)
    so = np.ones(n, np.int16)
    mx = np.zeros(n, np.int16)
    cnt = np.zeros(n, np.int16)
    for i in order:
        if mx[i] > 0:
            so[i] = mx[i] + (1 if cnt[i] >= 2 else 0)
        j = nxt[i]
        if j >= 0:
            if so[i] > mx[j]:
                mx[j] = so[i]; cnt[j] = 1
            elif so[i] == mx[j]:
                cnt[j] += 1
    return so


def burn_reaches(geoms, rids, order_key, grid, all_touched=False):
    """Rasterise reach lines with rid; larger order_key drawn last (wins at confluences)."""
    o = np.argsort(order_key, kind="stable")
    return rasterize(((geoms[k], int(rids[k])) for k in o), grid, -1, "int32", all_touched)


# ------------------------------------------------------------------------------------------------
# 2. DEM streams outside Czechia
# ------------------------------------------------------------------------------------------------


def step_lengths(flw):
    """Length (m) of each cell's D8 step (0 for pits)."""
    idx = np.arange(flw.size)
    ds = flw.idxs_ds
    dr = np.abs(ds // flw.shape[1] - idx // flw.shape[1])
    dc = np.abs(ds % flw.shape[1] - idx % flw.shape[1])
    return np.where((dr + dc) == 2, CELL * math.sqrt(2), np.where((dr + dc) == 1, CELL, 0.0))


def load_osm_lines():
    if not OSM.exists():
        return None
    parts = []
    for p in sorted(OSM.rglob("*")):
        if p.suffix.lower() not in (".gpkg", ".geojson", ".shp", ".parquet", ".fgb"):
            continue
        try:
            df = gpd.read_parquet(p) if p.suffix == ".parquet" else gpd.read_file(p)
        except Exception as e:  # noqa: BLE001
            log("osm: cannot read", p, e)
            continue
        if df.empty or df.geometry is None:
            continue
        df = df[df.geom_type.isin(["LineString", "MultiLineString"])]
        if "waterway" in df.columns:
            df = df[df.waterway.isin(["river", "stream", "canal", "ditch", "drain", "brook"])]
        if len(df):
            parts.append(df.to_crs(CRS)[["geometry"]])
    if not parts:
        return None
    return pd.concat(parts, ignore_index=True)


def foreign_streams(units, grid, dem, uidr, czr, burn, reach_uid, a02_len_by_uid, stats):
    """DEM-derived streams in domain cells outside Czechia.  Returns list of reach dicts."""
    import pyflwdir
    from scipy import ndimage

    foreign = (uidr >= 0) & (~czr)
    # one window per 3rd-order basin (chp_3) containing foreign land: bbox of all its units + 5 km
    fa = pd.Series(np.bincount(uidr[foreign].ravel(), minlength=len(units)) * CELL * CELL / 1e6)
    pad = 200  # 5 km at 25 m
    wins = []
    for k, (c3, grp) in enumerate(units.groupby("chp_3")):
        if fa[grp.uid.values].sum() < 0.1:
            continue
        r0, r1, c0, c1 = grid.window(grp.total_bounds, pad=pad)
        wins.append([r0, r1, c0, c1, c3, grp.uid.values])
    log(f"foreign windows: {len(wins)}", [(w[1] - w[0]) * (w[3] - w[2]) for w in wins])
    osm = load_osm_lines()
    stats["osm_lines_used"] = 0 if osm is None else len(osm)
    osm_r = None
    if osm is not None:
        osm_r = rasterize(((g, 1) for g in osm.geometry.values), grid, 0, "uint8")
        osm_r &= foreign.astype(np.uint8)

    ua = units.set_index("uid")
    fr = ua.foreign_frac.values
    calib = []
    thresholds = np.array([0.05, 0.08, 0.12, 0.18, 0.25, 0.35, 0.5, 0.7, 1.0, 1.5, 2.0])
    for (r0, r1, c0, c1, k, guids) in wins:
        sl = (slice(r0, r1), slice(c0, c1))
        u_w = uidr[sl]
        dom_w = u_w >= 0
        comp_w = foreign[sl] & np.isin(u_w, guids)
        z = dem[sl].astype(np.float32).copy()
        z[~dom_w] = NODATA
        z[dom_w & (z == NODATA)] = np.nan
        if np.isnan(z).any():   # small DEM holes inside domain: fill with neighbourhood mean
            z = fill_nan(z)
        tr = grid.transform * rasterio.Affine.translation(c0, r0)
        # --- calibration on unburned DEM: Czech neighbour units with little foreign share
        flw0 = pyflwdir.from_dem(z, nodata=NODATA, transform=tr, outlets="edge")
        upa0 = flw0.upstream_area("km2").ravel()
        sl0 = step_lengths(flw0)
        uu = u_w.ravel()
        cz_units = np.unique(uu[(uu >= 0)])
        cz_units = cz_units[fr[cz_units] < 0.05]
        # only units completely inside the window
        b = ua.loc[cz_units].geometry.bounds
        wx0, wy1 = tr.c, tr.f
        wx1, wy0 = wx0 + (c1 - c0) * CELL, wy1 - (r1 - r0) * CELL
        inside = (b.minx > wx0 + 2000) & (b.maxx < wx1 - 2000) & (b.miny > wy0 + 2000) & (b.maxy < wy1 - 2000)
        cz_units = cz_units[inside.values]
        # restrict to units within ~15 km of the foreign land
        dist = ndimage.distance_transform_edt(~comp_w[::4, ::4]) * 100.0
        cen = ua.loc[cz_units].geometry.representative_point()
        cr, cc = grid.rowcol(cen.x.values, cen.y.values)
        cr, cc = np.clip((cr - r0) // 4, 0, dist.shape[0] - 1), np.clip((cc - c0) // 4, 0, dist.shape[1] - 1)
        cz_units = cz_units[dist[cr, cc] < 15000]
        if len(cz_units) >= 3:
            sel = np.isin(uu, cz_units)
            area = sel.sum() * CELL * CELL / 1e6
            dd_a02 = sum(a02_len_by_uid.get(int(q), 0.0) for q in cz_units) / 1000.0 / area
            dd_dem = np.array([(sl0[sel & (upa0 >= th)]).sum() / 1000.0 / area for th in thresholds])
            # density decreases with threshold: interpolate in log space
            if dd_a02 >= dd_dem[0]:
                th = thresholds[0]
            elif dd_a02 <= dd_dem[-1]:
                th = thresholds[-1]
            else:
                th = float(np.exp(np.interp(np.log(dd_a02), np.log(dd_dem[::-1]), np.log(thresholds[::-1]))))
        else:
            th, dd_a02, dd_dem, area = np.nan, np.nan, None, 0.0
        calib.append({"window": k, "n_cz_units": int(len(cz_units)), "cz_area_km2": round(area, 1),
                      "a02_density_km_km2": None if np.isnan(dd_a02) else round(float(dd_a02), 3),
                      "dem_density_by_thr": None if dd_dem is None else dict(zip(thresholds.tolist(), np.round(dd_dem, 3).tolist())),
                      "threshold_km2": None if np.isnan(th) else round(th, 3),
                      "foreign_km2": round(comp_w.sum() * CELL * CELL / 1e6, 1)})
        del flw0, upa0
    # thresholds: windows without calibration use the median of the others
    ths = [c["threshold_km2"] for c in calib if c["threshold_km2"]]
    default = float(np.clip(np.median(ths), 0.1, 1.0)) if ths else 0.3
    stats["dem_threshold_default_km2"] = round(default, 3)
    thr_by_c3 = {}
    for c in calib:
        th = default if c["threshold_km2"] is None else float(np.clip(c["threshold_km2"], 0.1, 1.0))
        c["threshold_used_km2"] = round(th, 3)
        thr_by_c3[c["window"]] = th
    stats["dem_calibration"] = calib
    return per_unit_dem_streams(units, grid, dem, uidr, foreign, burn, osm_r, thr_by_c3, default, stats)


def nearest_in_mask(m, r, c, maxr=80):
    for k in (1, 3, 10, 30, maxr):
        r0, r1, c0, c1 = max(r - k, 0), min(r + k + 1, m.shape[0]), max(c - k, 0), min(c + k + 1, m.shape[1])
        if r1 <= r0 or c1 <= c0:
            continue
        rr, cc = np.nonzero(m[r0:r1, c0:c1])
        if len(rr):
            d = (rr + r0 - r) ** 2 + (cc + c0 - c) ** 2
            q = int(np.argmin(d))
            return int((rr[q] + r0) * m.shape[1] + cc[q] + c0)
    return None


def per_unit_dem_streams(units, grid, dem, uidr, foreign, burn, osm_r, thr_by_c3, default, stats):
    """DEM streams on the foreign land of each unit, computed unit by unit so that they respect the
    ČHMÚ unit topology: D8 on the burned DEM masked to the unit with a single outlet (lowest edge cell),
    accumulation = own cells + the area_up of each upstream unit injected at its entry cell; streams
    end at A02 cells or at the unit outlet, which is linked to the reach at the entry cell of unit `down`."""
    import pyflwdir
    n_u = len(units)
    down = units.down.values
    upa_up = units.area_up_km2.values
    chp3 = units.chp_3.values
    fcount = np.bincount(uidr[foreign].ravel(), minlength=n_u)
    need_dem = fcount >= 4
    need_out = need_dem.copy()
    upstream = [[] for _ in range(n_u)]
    for u in range(n_u):
        if down[u] >= 0:
            upstream[down[u]].append(u)
            if need_dem[down[u]]:
                need_out[u] = True
    order = topo_order(down.astype(np.int64))
    outlet, entry, out_reach = {}, {}, {}
    dem_rid = np.full((grid.height, grid.width), -1, np.int32)
    reaches = []
    t = time.time()
    for u in order:
        if not need_out[u]:
            continue
        r0, r1, c0, c1 = grid.window(units.geometry.values[u].bounds, pad=2)
        sl = (slice(r0, r1), slice(c0, c1))
        m = uidr[sl] == u
        if not m.any():
            continue
        z = dem[sl].astype(np.float32).copy()
        z[~m] = NODATA
        holes = m & (z == NODATA)
        if holes.any():
            z[holes] = np.nan
            z = fill_nan(z)
            z[~m] = NODATA
        bw = (burn[sl] >= 0) & m
        zb = z
        zb[bw] -= BURN_M
        if osm_r is not None:
            ow = (osm_r[sl] > 0) & m & ~bw
            zb[ow] -= BURN_M / 2
        tr = grid.transform * rasterio.Affine.translation(c0, r0)
        flw = pyflwdir.from_dem(zb, nodata=NODATA, transform=tr, outlets="min")
        ds = flw.idxs_ds
        W = m.shape[1]
        mf = m.ravel()
        accc = flw.accuflux(m.astype(np.float32)).ravel()
        pits = flw.idxs_pit
        o = int(pits[np.argmax(accc[pits])])
        outlet[u] = (o // W + r0, o % W + c0)
        if not need_dem[u]:
            continue
        w = np.where(mf, CELL * CELL / 1e6, 0.0).astype(np.float64)
        for U in upstream[u]:
            if U not in outlet:
                continue
            e = nearest_in_mask(m, outlet[U][0] - r0, outlet[U][1] - c0)
            if e is None:
                continue
            w[e] += upa_up[U]
            entry[U] = (e // W + r0, e % W + c0)
        acc = flw.accuflux(w.reshape(m.shape)).ravel()
        th = thr_by_c3.get(chp3[u], default)
        bwf = bw.ravel()
        stream = (foreign[sl] & m).ravel() & (acc >= th) & ~bwf
        ext = np.zeros_like(stream)
        for i0 in np.flatnonzero(stream):
            j = ds[i0]
            while j >= 0 and j != i0 and mf[j] and not stream[j] and not ext[j] and not bwf[j]:
                ext[j] = True
                i0, j = j, ds[j]
        stream |= ext
        if not stream.any():
            continue
        burn_f = np.where(bwf, burn[sl].ravel(), -1)
        new = split_streams(stream, ds, np.full(stream.size, u, np.int32), burn_f,
                            np.full(stream.size, -1, np.int32), acc, c0=c0, r0=r0, wshape=m.shape,
                            grid=grid, base_id=len(reaches))
        for rr in new:
            dem_rid[rr["_cells_global"]] = rr["lid"]
            if rr["next_kind"] == "none" and rr.pop("_last") == o:
                out_reach[u] = rr["lid"]
            rr.pop("_last", None)
        reaches.extend(new)
    # link unit-outlet DEM reaches to the reach at their entry cell in unit `down`
    n_entry, n_near = 0, 0
    for u, lid in out_reach.items():
        D = down[u]
        rr = reaches[lid]
        if D < 0:
            continue
        if u in entry:
            er, ec = entry[u]
            x2, y2 = grid.xy(er, ec)
            rr["geometry"] = shapely.LineString(list(rr["geometry"].coords) + [(float(x2), float(y2))])
            if dem_rid[er, ec] >= 0:
                rr["next_kind"], rr["next_ref"] = "dem", int(dem_rid[er, ec]); n_entry += 1
                continue
            if burn[er, ec] >= 0:
                rr["next_kind"], rr["next_ref"] = "a02", int(burn[er, ec]); n_entry += 1
                continue
        rr["next_kind"], rr["next_ref"] = "near_uid", int(D); n_near += 1
    stats["dem_unit_outlets_linked_at_entry"] = n_entry
    stats["dem_unit_outlets_linked_nearest"] = n_near
    stats["dem_units_processed"] = int(need_dem.sum())
    log(f"DEM streams: {len(reaches)} reaches in {int(need_dem.sum())} units ({time.time() - t:.0f}s)")
    return reaches, dem_rid


def fill_nan(z):
    """Replace NaN cells by the nearest valid (non-NaN, non-nodata) value."""
    from scipy import ndimage
    m = np.isnan(z)
    valid = ~m & (z != NODATA)
    if not valid.any():
        return np.where(m, NODATA, z).astype(np.float32)
    idx = ndimage.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    out = z.copy()
    out[m] = z[idx[0][m], idx[1][m]]
    return out


def split_streams(stream, ds, uid_f, burn_f, drw_f, upa, c0, r0, wshape, grid, base_id):
    """Split stream cells (flat window indices) into reaches at confluences and unit changes."""
    n = stream.size
    sidx = np.where(stream)[0]
    nup = np.zeros(n, np.int32)
    dsn = ds[sidx]
    valid = (dsn != sidx) & stream[dsn]
    np.add.at(nup, dsn[valid], 1)
    # single upstream stream neighbour of each cell (for unit-change detection)
    upn = np.full(n, -1, np.int64)
    upn[dsn[valid]] = sidx[valid]
    head = stream & (nup != 1)
    one = stream & (nup == 1)
    head[one] = uid_f[one] != uid_f[upn[one]]
    heads = np.where(head)[0]
    lid_of = np.full(n, -1, np.int64)
    out = []
    W = wshape[1]
    for h in heads:
        cells = [h]
        j = ds[h]
        while j != cells[-1] and stream[j] and not head[j]:
            cells.append(j)
            j = ds[j]
        lid = base_id + len(out)
        cells = np.array(cells)
        lid_of[cells] = lid
        last = cells[-1]
        dsj = ds[last]
        rr, cc = cells // W, cells % W
        x, y = grid.xy(rr + r0, cc + c0)
        if dsj != last:     # extend to the downstream cell centre so lines connect
            x2, y2 = grid.xy(dsj // W + r0, dsj % W + c0)
            x, y = np.append(x, x2), np.append(y, y2)
        if len(x) == 1:
            x, y = np.append(x, x + 0.5), np.append(y, y)
        out.append({"lid": lid, "_cells": cells, "_ds": dsj if dsj != last else -1, "_last": int(last),
                    "_cells_global": (rr + r0, cc + c0),
                    "geometry": shapely.LineString(np.c_[x, y]), "uid": int(uid_f[h]),
                    "upa_dem_km2": float(upa[last])})
    # downstream links
    for o in out:
        dsj = o.pop("_ds")
        o.pop("_cells")
        o["next_kind"], o["next_ref"] = "none", -1
        if dsj < 0:
            continue
        if lid_of[dsj] >= 0:
            o["next_kind"], o["next_ref"] = "dem", int(lid_of[dsj])
        elif burn_f[dsj] >= 0:
            o["next_kind"], o["next_ref"] = "a02", int(burn_f[dsj])
        elif drw_f[dsj] >= 0:
            o["next_kind"], o["next_ref"] = "dem", int(drw_f[dsj])
    return out


# ------------------------------------------------------------------------------------------------
# sink linking on the 100 m DEM
# ------------------------------------------------------------------------------------------------
def link_sinks(rch, units, stats, max_km=3.0):
    import pyflwdir
    g = Grid(DEM100)
    with rasterio.open(DEM100) as r:
        z = r.read(1)
    ur = rasterize(((geom, 1) for geom in units.geometry.values), g, 0, "uint8")
    nxt = rch.next_rid.values.copy()
    n = len(rch)
    order_key = accumulate(nxt, rch.length_m.values, topo_order(nxt))
    br = burn_reaches(rch.geometry.values, rch.rid.values, order_key, g, all_touched=True)
    z = z.astype(np.float32)
    z[ur == 0] = NODATA
    z[(ur == 1) & (z == NODATA)] = np.nan
    if np.isnan(z).any():
        z = fill_nan(z)
    z[(br >= 0) & (z != NODATA)] -= BURN_M
    flw = pyflwdir.from_dem(z, nodata=NODATA, transform=g.transform, outlets="edge")
    ds = flw.idxs_ds
    brf = br.ravel()
    urf = ur.ravel()
    W = g.width
    sinks = np.where(nxt < 0)[0]
    linked, exits, unresolved = 0, 0, 0
    max_steps = int(max_km * 1000 / 100) + 2
    for i in sinks:
        x, y = rch.tx.values[i], rch.ty.values[i]
        r_, c_ = g.rowcol(x, y)
        if not g.inside(r_, c_):
            exits += 1
            continue
        k = int(r_ * W + c_)
        found = -1
        for _ in range(max_steps):
            j = brf[k]
            if j >= 0 and j != i and not creates_cycle(nxt, i, j):
                found = j
                break
            kd = ds[k]
            if kd == k or urf[kd] == 0:
                break
            k = kd
        if found >= 0:
            nxt[i] = found; linked += 1
            rch.loc[i, "topo_fix"] = (rch.topo_fix[i] + ";" if rch.topo_fix[i] else "") + "sink_linked_dem"
        else:
            exits += 1
    stats["sinks_before_dem_link"] = int(len(sinks))
    stats["sinks_linked_dem100"] = linked
    stats["terminal_reaches_after"] = int((nxt < 0).sum())
    rch["next_rid"] = nxt
    return rch


# ------------------------------------------------------------------------------------------------
# 3. per-unit labelling
# ------------------------------------------------------------------------------------------------
def label_units(units, grid, dem, uidr, burn, reach_uid, reach_len, stats):
    import pyflwdir
    from scipy import ndimage
    labels = np.full((grid.height, grid.width), -1, np.int32)
    synthetic = []          # (uid, cells(rows, cols), outlet cell, coords)
    no_reach_cells = []
    t = time.time()
    by_uid = pd.Series(np.arange(len(reach_uid))).groupby(reach_uid).apply(list).to_dict()
    for n_done, (uid, geom) in enumerate(zip(units.uid.values, units.geometry.values)):
        r0, r1, c0, c1 = grid.window(geom.bounds, pad=2)
        if r1 <= r0 or c1 <= c0:
            continue
        sl = (slice(r0, r1), slice(c0, c1))
        m = uidr[sl] == uid
        if not m.any():
            continue
        bw = burn[sl]
        own = m & (bw >= 0)
        own[own] = reach_uid[bw[own]] == uid
        z = dem[sl].astype(np.float32).copy()
        z[~m] = NODATA
        holes = m & (z == NODATA)
        if holes.any():
            z[holes] = np.nan
            z = fill_nan(z)
            z[~m] = NODATA
        tr = grid.transform * rasterio.Affine.translation(c0, r0)
        lab = np.full(m.shape, -1, np.int32)
        if own.any():
            zb = z.copy()
            zb[own] -= BURN_M
            flw = pyflwdir.from_dem(zb, nodata=NODATA, transform=tr, outlets="edge")
            fi = np.flatnonzero(own)
            b = flw.basins(idxs=fi, ids=(bw.ravel()[fi] + 1).astype(np.uint32)).astype(np.int64) - 1
            lab = b.astype(np.int32)
            lab[~m] = -1
            miss = m & (lab < 0)
            if miss.any():
                idx = ndimage.distance_transform_edt(~own, return_distances=False, return_indices=True)
                near = bw[idx[0], idx[1]]
                lab[miss] = near[miss]
        elif uid in by_uid:     # unit has reaches but none rasterised inside it: longest one
            rid = max(by_uid[uid], key=lambda q: reach_len[q])
            lab[m] = rid
            no_reach_cells.append(int(uid))
        else:                   # synthetic reach along the main flow path
            flw = pyflwdir.from_dem(z, nodata=NODATA, transform=tr, outlets="min")
            upa = flw.upstream_area("cell").ravel()
            upa_m = np.where(m.ravel(), upa, -1)
            o = int(np.argmax(upa_m))
            tot = upa_m[o]
            path = [o]
            # upstream walk along max-upa neighbours
            ds = flw.idxs_ds
            ups = {}
            mf = m.ravel()
            src = np.flatnonzero(mf & (ds != np.arange(ds.size)))
            order = np.argsort(upa[src])
            for s_ in src[order]:
                ups[ds[s_]] = s_            # largest-upa upstream cell wins (sorted ascending)
            stop = max(2, int(0.02 * tot))
            k = o
            while k in ups and upa[ups[k]] >= stop:
                k = ups[k]; path.append(k)
            path = np.array(path[::-1])
            pr, pc = path // m.shape[1], path % m.shape[1]
            synthetic.append({"uid": int(uid), "rows": pr + r0, "cols": pc + c0})
            lab[m] = -2 - (len(synthetic) - 1)        # placeholder, resolved later
        cur = labels[sl]
        cur[m] = lab[m]
        if n_done % 250 == 0:
            log(f"  labelled {n_done}/{len(units)} units ({time.time() - t:.0f}s)")
    stats["units_reaches_not_rasterised"] = no_reach_cells
    return labels, synthetic


# ------------------------------------------------------------------------------------------------
# main
# ------------------------------------------------------------------------------------------------
def sample_min3(dem, grid, x, y):
    r, c = grid.rowcol(x, y)
    out = np.full(len(r), np.nan)
    for i, (rr, cc) in enumerate(zip(r, c)):
        if not grid.inside(rr, cc):
            continue
        w = dem[max(rr - 1, 0): rr + 2, max(cc - 1, 0): cc + 2]
        w = w[w != NODATA]
        if w.size:
            out[i] = float(w.min())
    return out


def main():
    stats: dict = {}
    CACHE.mkdir(parents=True, exist_ok=True)
    grid = Grid()
    units = gpd.read_file(UNITS).sort_values("uid").reset_index(drop=True)
    assert (units.uid.values == np.arange(len(units))).all()
    log(f"units: {len(units)}; grid {grid.width}x{grid.height}")
    uidr = cached_array("uid_25m", lambda: rasterize(
        ((g, int(u)) for g, u in zip(units.geometry.values, units.uid.values)), grid, -1, "int16"))
    log("uid raster ready")

    def _cz():
        cz = gpd.read_file(B01).to_crs(CRS)
        return rasterize(((g, 1) for g in cz.geometry.values), grid, 0, "uint8").astype(bool)
    czr = cached_array("czech_25m", _cz)
    log("czech mask ready")

    # --- 1. A02
    a, keep = load_a02(units, uidr, grid, stats)
    r = build_topology(a, keep, stats)
    del a
    r = split_at_units(r, uidr, grid, stats)
    n_a = len(r)
    log(f"A02 reaches: {n_a}", {k: v for k, v in stats.items() if not isinstance(v, list)})
    r["rid"] = np.arange(n_a)
    r["source"] = "dibavod"
    r["length_m"] = r.geometry.length
    order = topo_order(r.nxt.values)
    upl = accumulate(r.nxt.values, r.length_m.values, order)
    burn = burn_reaches(r.geometry.values, r.rid.values, upl, grid)
    log("A02 burned")
    reach_uid = r.uid.values.astype(np.int32)
    a02_len_by_uid = r.groupby("uid").length_m.sum().to_dict()

    with rasterio.open(DEM) as src:
        dem = src.read(1)
    log("DEM loaded")

    # --- 2. foreign DEM streams
    dem_reaches, dem_rid = foreign_streams(units, grid, dem, uidr, czr, burn, reach_uid,
                                           a02_len_by_uid, stats)
    nd = len(dem_reaches)
    log(f"DEM reaches: {nd}")
    base = n_a
    d = gpd.GeoDataFrame(dem_reaches, geometry="geometry", crs=CRS) if nd else None
    if nd:
        d["rid"] = base + d.lid.values
        nk = d.next_kind.values
        ref = d.next_ref.values
        d["next_rid"] = np.where(nk == "dem", base + ref, np.where(nk == "a02", ref, -1))
        d["_near"] = np.where(nk == "near_uid", ref, -1)
        # write DEM stream cells into the burn raster
        m = dem_rid >= 0
        burn[m] = base + dem_rid[m]
        del m
    del dem_rid

    # A02 reaches ending where a DEM reach continues (border crossings) are linked in link_sinks.
    cols = ["rid", "source", "UTOKJ_ID", "piece", "TOK_ID", "NAZ_TOK", "uid", "length_m", "topo_fix",
            "has_fork", "geometry"]
    ra = r.rename(columns={})[cols + ["nxt", "sx", "sy", "tx", "ty"]].copy()
    ra["next_rid"] = ra.nxt
    ra = ra.drop(columns="nxt")
    parts = [ra]
    if nd:
        d["source"] = "dem"
        d["UTOKJ_ID"], d["TOK_ID"], d["NAZ_TOK"], d["piece"] = -1, -1, None, 0
        d["length_m"] = d.geometry.length
        d["topo_fix"], d["has_fork"] = "", False
        s, t = endpoints(d.geometry.values)
        d["sx"], d["sy"], d["tx"], d["ty"] = s[:, 0], s[:, 1], t[:, 0], t[:, 1]
        parts.append(d[cols + ["next_rid", "sx", "sy", "tx", "ty"]])
    rch = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), geometry="geometry", crs=CRS)
    assert (rch.rid.values == np.arange(len(rch))).all()
    if nd:
        for lid in np.flatnonzero(d._near.values >= 0):
            link_nearest_in_unit(rch, base + lid, int(d._near.values[lid]))
    rch = link_sinks(rch, units, stats)
    log("sinks linked", stats["sinks_linked_dem100"], "terminal", stats["terminal_reaches_after"])

    # --- 3. per-unit labelling
    reach_uid = rch.uid.values.astype(np.int32)
    labels, synth = label_units(units, grid, dem, uidr, burn, reach_uid, rch.length_m.values, stats)
    del burn
    log(f"labelling done; synthetic reaches: {len(synth)}")
    # synthetic reaches
    srows = []
    for k, s_ in enumerate(synth):
        rid = len(rch) + k
        x, y = grid.xy(s_["rows"], s_["cols"])
        if len(x) == 1:
            x, y = np.append(x, x + 0.5), np.append(y, y)
        srows.append({"rid": rid, "source": "synthetic", "UTOKJ_ID": -1, "TOK_ID": -1, "NAZ_TOK": None,
                      "uid": s_["uid"], "geometry": shapely.LineString(np.c_[x, y]), "topo_fix": "",
                      "has_fork": False, "piece": 0, "next_rid": -1, "sx": x[0], "sy": y[0], "tx": x[-1], "ty": y[-1]})
    if synth:
        neg = labels <= -2
        labels[neg] = len(rch) + (-2 - labels[neg])
        del neg
    # units without any raster cell (tiny slivers): a synthetic point-like reach
    present = set(np.unique(reach_uid).tolist()) | {s_["uid"] for s_ in synth}
    for uid, geom in zip(units.uid.values, units.geometry.values):
        if uid in present:
            continue
        p = geom.representative_point()
        srows.append({"rid": len(rch) + len(srows), "source": "synthetic", "UTOKJ_ID": -1, "TOK_ID": -1,
                      "NAZ_TOK": None, "uid": int(uid),
                      "geometry": shapely.LineString([(p.x, p.y), (p.x + 1, p.y)]), "topo_fix": "",
                      "has_fork": False, "piece": 0, "next_rid": -1, "sx": p.x, "sy": p.y, "tx": p.x + 1, "ty": p.y})
    stats["synthetic_reaches"] = len(srows)
    if srows:
        s = gpd.GeoDataFrame(srows, geometry="geometry", crs=CRS)
        s["length_m"] = s.geometry.length
        rch = gpd.GeoDataFrame(pd.concat([rch, s], ignore_index=True), geometry="geometry", crs=CRS)
    n = len(rch)
    assert (rch.rid.values == np.arange(n)).all()
    # downstream pointer of synthetic reaches: nearest reach in the downstream unit
    down = units.down.values
    for i in np.where(rch.source.values == "synthetic")[0]:
        du = down[rch.uid.values[i]]
        if du < 0:
            continue
        cand = np.where(rch.uid.values == du)[0]
        if len(cand) == 0:
            continue
        pt = shapely.points(rch.tx.values[i], rch.ty.values[i])
        dist = shapely.distance(pt, rch.geometry.values[cand])
        j = cand[int(np.argmin(dist))]
        if not creates_cycle(rch.next_rid.values, i, j):
            rch.loc[i, "next_rid"] = j
    # remaining terminal reaches that end next to their unit's downstream unit: nearest reach there
    ugeo = units.geometry.values
    n_fb = 0
    for i in np.where(rch.next_rid.values < 0)[0]:
        du = down[rch.uid.values[i]]
        if du < 0 or rch.source.values[i] == "synthetic":
            continue
        pt = shapely.points(rch.tx.values[i], rch.ty.values[i])
        if shapely.distance(pt, ugeo[du]) > 500:
            continue
        if link_nearest_in_unit(rch, i, du, maxdist=1000):
            rch.loc[i, "topo_fix"] = (rch.topo_fix[i] + ";" if rch.topo_fix[i] else "") + "sink_linked_down_unit"
            n_fb += 1
    stats["sinks_linked_down_unit"] = n_fb
    stats["terminal_reaches_final"] = int((rch.next_rid.values < 0).sum())

    # --- 4. attributes
    cnt = np.bincount(labels[labels >= 0].ravel(), minlength=n)
    rch["local_area_km2"] = cnt * CELL * CELL / 1e6
    nxt = rch.next_rid.values.astype(np.int64)
    order = topo_order(nxt)
    rch["up_area_km2"] = accumulate(nxt, rch.local_area_km2.values, order)
    rch["strahler"] = strahler(nxt, order)
    eu = sample_min3(dem, grid, rch.sx.values, rch.sy.values)
    ed = sample_min3(dem, grid, rch.tx.values, rch.ty.values)
    rch["elev_up_m"], rch["elev_down_m"] = eu, ed
    rch["slope"] = np.maximum(np.nan_to_num((eu - ed) / np.maximum(rch.length_m.values, 1.0), nan=1e-4), 1e-4)

    # unit outlet reach
    nuid = np.where(nxt >= 0, rch.uid.values[np.maximum(nxt, 0)], -1)
    leaves = (nxt < 0) | (nuid != rch.uid.values)
    rch["is_unit_outlet"] = False
    # preference: leaves into unit `down` (or out of the domain when down = -1) > leaves the unit
    # elsewhere > any reach; within a class the largest up_area
    to_down = leaves & (nuid == down[rch.uid.values])
    tmp = rch.assign(_cls=np.where(to_down, 0, np.where(leaves, 1, 2))).sort_values(
        ["_cls", "up_area_km2"], ascending=[True, False])
    out_rid = tmp.drop_duplicates("uid").set_index("uid").rid
    rch.loc[out_rid.values, "is_unit_outlet"] = True

    # ponds
    log("ponds")
    p = pyogrio.read_dataframe(A05, bbox=tuple(units.to_crs(5514).total_bounds), encoding="cp1250",
                               columns=["NAZ_NA"]).to_crs(CRS)
    p["area_ha"] = p.geometry.area / 1e4
    p = p[p.area_ha >= 0.5]
    j = gpd.sjoin(rch[["rid", "geometry"]], p[["area_ha", "geometry"]], predicate="intersects")
    pa = j.groupby("rid").area_ha.max()
    rch["in_pond"] = rch.rid.isin(pa.index)
    rch["pond_area_ha"] = rch.rid.map(pa).astype(float)

    rch = rch.rename(columns={"UTOKJ_ID": "utokj_id", "TOK_ID": "tok_id", "NAZ_TOK": "name"})
    rch["next_uid"] = nuid

    # --- 5. checks
    ua = units.set_index("uid")
    loc = rch.groupby("uid").local_area_km2.sum().reindex(ua.index).fillna(0)
    rast_area = pd.Series(np.bincount(uidr[uidr >= 0].ravel(), minlength=len(units)) * CELL * CELL / 1e6,
                          index=ua.index)
    o = rch[rch.is_unit_outlet].set_index("uid")
    chk = pd.DataFrame({
        "uid": ua.index, "chp": ua.chp, "river": ua.river, "area_km2": ua.area_km2,
        "raster_area_km2": rast_area, "local_sum_km2": loc,
        "n_reaches": rch.groupby("uid").size().reindex(ua.index).fillna(0).astype(int),
        "area_up_km2": ua.area_up_km2, "foreign_frac": ua.foreign_frac, "down": ua.down,
        "outlet_rid": o.rid.reindex(ua.index).astype("Int64"),
        "outlet_up_km2": o.up_area_km2.reindex(ua.index),
        "outlet_next_uid": o.next_uid.reindex(ua.index).astype("Int64"),
    }).reset_index(drop=True)
    chk["local_rel_err"] = chk.local_sum_km2 / chk.area_km2 - 1
    chk["outlet_rel_err"] = chk.outlet_up_km2 / chk.area_up_km2 - 1
    chk["outlet_abs_err_km2"] = chk.outlet_up_km2 - chk.area_up_km2
    chk["next_unit_match"] = chk.outlet_next_uid.fillna(-1).astype(int) == chk.down
    chk["outlet_ok"] = (chk.outlet_rel_err.abs() <= 0.05) | (chk.outlet_abs_err_km2.abs() <= 0.5)
    # cross-unit links consistent with the unit network?
    cross = rch[(nxt >= 0) & (nuid != rch.uid.values)]
    dn = ua.down.reindex(cross.uid.values).values
    # downstream units chain of each unit (for "skips ahead" classification)
    def is_downstream(u0, u1, maxs=3000):
        k, s_ = down[u0], 0
        while k >= 0 and s_ < maxs:
            if k == u1:
                return True
            k, s_ = down[k], s_ + 1
        return False
    kinds = []
    for u0, u1, dn_ in zip(cross.uid.values, cross.next_uid.values, dn):
        if u1 == dn_:
            kinds.append("to_down_unit")
        elif is_downstream(u0, u1):
            kinds.append("skips_downstream")
        elif is_downstream(u1, u0):
            kinds.append("to_upstream_unit")
        else:
            kinds.append("to_unrelated_unit")
    stats["cross_unit_links"] = pd.Series(kinds).value_counts().to_dict()
    cross_bad = cross.assign(kind=kinds)
    cross_bad = cross_bad[cross_bad.kind != "to_down_unit"]
    chk["n_inconsistent_links_out"] = cross_bad.groupby("uid").size().reindex(chk.uid).fillna(0).astype(int).values
    chk.to_parquet(OUT / "reach_unit_check.parquet", index=False)

    # --- outputs
    keep_cols = ["rid", "source", "utokj_id", "piece", "tok_id", "name", "uid", "next_rid", "next_uid", "length_m",
                 "local_area_km2", "up_area_km2", "strahler", "elev_up_m", "elev_down_m", "slope",
                 "is_unit_outlet", "in_pond", "pond_area_ha", "topo_fix", "has_fork"]
    att = pd.DataFrame(rch[keep_cols])
    att["utokj_id"] = att.utokj_id.astype("int64")
    att["tok_id"] = att.tok_id.astype("int64")
    att.to_parquet(OUT / "reaches.parquet", index=False)
    gg = rch[["rid", "source", "uid", "next_rid", "name", "strahler", "up_area_km2", "local_area_km2",
              "is_unit_outlet", "in_pond", "geometry"]].copy()
    gg["geometry"] = gg.geometry.simplify(5.0)
    p_ = OUT / "reaches.gpkg"
    if p_.exists():
        p_.unlink()
    gg.to_file(p_, layer="reaches", driver="GPKG")
    log("writing label raster")
    prof = dict(driver="GTiff", dtype="int32", nodata=-1, width=grid.width, height=grid.height, count=1,
                crs=grid.crs, transform=grid.transform, compress="deflate", predictor=2, tiled=True,
                blockxsize=512, blockysize=512, BIGTIFF="IF_SAFER", num_threads=2)
    with rasterio.open(OUT / "reach_catchments_25m.tif", "w", **prof) as dst:
        dst.write(labels, 1)

    # summary statistics
    summary = summarize(rch, chk, units, stats)
    (CACHE / "stats.json").write_text(json.dumps({**stats, **summary}, indent=1, default=str, ensure_ascii=False))
    write_md(stats, summary, chk)
    log("done")


def summarize(rch, chk, units, stats):
    s = {}
    s["n_reaches"] = int(len(rch))
    s["n_by_source"] = rch.source.value_counts().to_dict()
    s["length_km_by_source"] = (rch.groupby("source").length_m.sum() / 1000).round(1).to_dict()
    s["total_length_km"] = round(float(rch.length_m.sum() / 1000), 1)
    s["strahler_counts"] = rch.strahler.value_counts().sort_index().to_dict()
    s["headwaters_strahler1"] = int((rch.strahler == 1).sum())
    la = rch.local_area_km2
    s["local_area_quantiles_km2"] = {q: round(float(la.quantile(q)), 4) for q in (0.05, 0.25, 0.5, 0.75, 0.95, 0.99)}
    s["local_area_zero"] = int((la == 0).sum())
    s["local_area_mean_km2"] = round(float(la.mean()), 4)
    s["in_pond"] = int(rch.in_pond.sum())
    s["unit_area_total_km2"] = round(float(chk.area_km2.sum()), 1)
    s["local_area_total_km2"] = round(float(chk.local_sum_km2.sum()), 1)
    e = chk.local_rel_err
    big = chk.area_km2 >= 1
    s["local_vs_unit_rel_err_q"] = {q: round(float(e[big].quantile(q)), 4) for q in (0.01, 0.05, 0.5, 0.95, 0.99)}
    s["local_vs_unit_within_1pct"] = f"{int((e[big].abs() <= 0.01).sum())}/{int(big.sum())} units >= 1 km2"
    s["local_vs_unit_within_1pct_all"] = f"{int((e.abs() <= 0.01).sum())}/{len(e)}"
    e2 = chk.outlet_rel_err
    s["outlet_rel_err_q"] = {q: round(float(e2.quantile(q)), 4) for q in (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)}
    s["outlet_within_1pct"] = int((e2.abs() <= 0.01).sum())
    s["outlet_within_5pct"] = int((e2.abs() <= 0.05).sum())
    s["outlet_ok"] = int(chk.outlet_ok.sum())
    s["outlet_next_unit_match"] = int(chk.next_unit_match.sum())
    bad = chk[~chk.outlet_ok]
    kind = np.where(bad.area_km2 < 0.01, "sliver_unit<0.01km2",
                    np.where(bad.river.fillna("").str.contains("náhon|kanál|rameno|strouha|svodnice|Mlýnsk", case=False),
                             "canal/mill-race/arm unit",
                             np.where(bad.foreign_frac > 0.3, "foreign (DEM streams)", "other")))
    s["not_ok_breakdown"] = pd.Series(kind).value_counts().to_dict()
    fc = pd.cut(chk.foreign_frac, [-0.01, 0.05, 0.3, 1.0], labels=["<=5%", "5-30%", ">30%"])
    s["ok_by_foreign"] = {str(k): f"{int(g.outlet_ok.sum())}/{len(g)}" for k, g in chk.groupby(fc, observed=True)}
    # drainage density by sub-basin / source
    ua = units.set_index("uid")
    rr = rch.assign(sub=ua.subbasin.reindex(rch.uid.values).values,
                    foreign=ua.foreign_frac.reindex(rch.uid.values).values > 0.3)
    dd = {}
    for key, grp in rr.groupby("sub"):
        area = ua[ua.subbasin == key].area_km2.sum()
        dd[str(key)] = round(float(grp.length_m.sum() / 1000 / area), 3)
    for key, grp in rr.groupby("foreign"):
        area = ua[(ua.foreign_frac > 0.3) == key].area_km2.sum()
        dd["foreign_frac>0.3" if key else "foreign_frac<=0.3"] = round(float(grp.length_m.sum() / 1000 / area), 3)
    for key, grp in rr.groupby("source"):
        dd[f"source={key} km"] = round(float(grp.length_m.sum() / 1000), 1)
    s["drainage_density_km_per_km2"] = dd
    return s


def write_md(stats, s, chk):
    worst = chk.assign(ae=chk.outlet_rel_err.abs()).sort_values("ae", ascending=False).head(30)
    wt = worst[["uid", "chp", "river", "area_km2", "area_up_km2", "outlet_up_km2", "outlet_rel_err",
                "down", "outlet_next_uid", "n_inconsistent_links_out"]].to_markdown(index=False, floatfmt=".3g")
    calib = stats.get("dem_calibration", [])
    ct = pd.DataFrame([{k: v for k, v in c.items() if k != "dem_density_by_thr"} for c in calib]).to_markdown(index=False) if calib else ""
    topo = {k: stats[k] for k in ["a02_read_bbox", "a02_touching_domain", "a02_kept", "a02_dropped_mostly_outside",
                                  "dup_ids_dropped", "multilines", "ptr_self", "ptr_absent", "ptr_outside_followed",
                                  "ptr_leaves_domain", "geom_mismatch", "geom_mismatch_repointed",
                                  "geom_mismatch_kept_near", "geom_mismatch_kept_gap", "ptr_added_geom",
                                  "bifurcations_utokjn_f", "bifurc_main_same_tok", "bifurc_neither_same_tok",
                                  "bifurc_main_switched", "side_arms_offtakes", "cycles_broken",
                                  "a02_segments_split_at_unit_boundaries", "orphan_units_given_a_piece", "a02_pieces",
                                  "sinks_before_dem_link", "sinks_linked_dem100", "terminal_reaches_after",
                                  "sinks_linked_down_unit", "terminal_reaches_final", "dem_units_processed",
                                  "dem_unit_outlets_linked_at_entry", "dem_unit_outlets_linked_nearest",
                                  "units_reaches_not_rasterised", "synthetic_reaches"]
            if k in stats}
    md = f"""# Reach layer (`python -m voda.prep.reaches`)

Generated {time.strftime('%Y-%m-%d')}; runtime {time.time() - T0:.0f} s.

## Files
* `reaches.parquet` – one row per reach (no geometry): rid (0..n-1), source (dibavod | dem | synthetic),
  utokj_id / piece / tok_id (DIBAVOD ids, -1 otherwise; piece = part of an A02 segment cut at unit
  boundaries), name, uid (unit holding most of the reach length; for DEM
  and synthetic reaches the unit they lie in), next_rid (-1 = leaves the domain or terminal), next_uid,
  length_m, local_area_km2 (from the label raster), up_area_km2 (accumulated along next_rid), strahler,
  elev_up_m / elev_down_m (min of the 3x3 DEM cells at the end points; Copernicus DSM, EGM2008), slope (m/m,
  floor 1e-4), is_unit_outlet (per unit the reach leaving it into unit `down` – or the domain – with the largest
  up_area; fallback: largest leaving reach), in_pond / pond_area_ha (largest A05 water body >= 0.5 ha the reach crosses),
  topo_fix (repair flag), has_fork (A02 bifurcation at the reach end).
* `reaches.gpkg` – lines (EPSG:3035, simplified 5 m) with key attributes.
* `reach_catchments_25m.tif` – int32 rid of the reach each 25 m cell drains to directly (nodata -1),
  same grid as `data/interim/grids/dem_30m.tif`.
* `reach_unit_check.parquet` – per unit: raster area, Σ local area, outlet reach, its up_area vs. the
  unit `area_up_km2`, `outlet_ok` (|rel. err| ≤ 5 % or |abs. err| ≤ 0.5 km²), `next_unit_match`
  (outlet reach drains into unit `down`), number of reach links leaving the unit to a unit other than
  `down`.

## Method
1. **A02 reaches.** DIBAVOD A02 (1:10 000, state 2005) read in S-JTSK (cp1250), reprojected to EPSG:3035.
   Each segment is sampled every 10 m against the 25 m unit raster; kept if ≥ 50 % of the samples are in
   the domain; `uid` = majority unit. `UTOKJN_ID` = downstream segment (verified: segment end point ==
   start point of the UTOKJN_ID segment in 99.94 % of cases, i.e. lines are digitised downstream).
   `UTOKJN_F` is a second downstream pointer at bifurcations (PRPROP_Z=2 at the fork); the side arm
   starts at the fork node and has no upstream pointer, so the A02 pointer set is already a tree.
2. **Topology repair** (counts below): pointers to segments outside the domain are followed through the
   outside segments (≤ 50 steps) until they re-enter; pointers whose target does not touch the end node
   are re-pointed to the segment the end node touches (start node first, same TOK_ID first, no cycles);
   missing pointers whose end touches a segment are added; bifurcations keep the single A02 pointer
   (= continuation of the same TOK_ID, i.e. the main channel; switched to UTOKJN_F where only that one
   continues the same stream); side arms / mill races / canals remain separate branches that start at
   the fork node and receive only their own local area (no flow split is modelled); cycles are broken at
   the link with the largest geometric gap; remaining terminal reaches (incl. A02 streams ending at the
   state border) are linked by tracing D8 downstream on the 100 m DEM (all reaches burned 15 m) for up to
   3 km to the first other reach that is not upstream; if the trace leaves the domain the reach stays
   terminal (next_rid = -1); terminal reaches ending ≤ 500 m from their unit's `down` unit are linked to
   the nearest reach there (≤ 1 km).
   Finally A02 segments are cut where they cross a unit boundary (runs < 100 m merged into the neighbour
   run; a unit that would otherwise get no piece keeps its run on the line with most length inside it),
   so every piece lies in one unit (`piece` = 0,1,.. along the segment; `utokj_id` repeats).
3. **Foreign part.** Domain land outside Czechia (B01 river-basin districts = Czech territory) gets DEM
   streams. *Threshold*: per 3rd-order basin (chp_3) window (+5 km), D8 by priority-flood
   (`pyflwdir.from_dem`) on the unburned DEM masked to the domain; the accumulation threshold is chosen so
   that the DEM stream length per km² in the Czech units of the window (foreign_frac < 5 %, within 15 km
   of the foreign land, fully inside the window) equals the A02 length per km² there (log-interpolated,
   clipped to 0.1–1.0 km²; windows without Czech reference units use the median). *Extraction* is done
   unit by unit (upstream units first) so that DEM reaches respect the ČHMÚ unit topology: D8 on the DEM
   masked to the unit with a single outlet (lowest edge cell), A02 cells lowered by {BURN_M:.0f} m (OSM
   waterways by half of that, if present under `data/raw/osm/`); accumulation = own cell areas plus the
   `area_up_km2` of every upstream unit injected at the unit cell nearest to that unit's outlet; stream
   cells = foreign cells with accumulation ≥ threshold, continued downstream until an A02 cell or the unit
   outlet; split at confluences into reaches (source = "dem"). A DEM reach ending at the unit outlet is
   linked to the reach occupying the entry cell in unit `down` (else the nearest reach of `down`).
   Applied to every unit with ≥ 4 foreign cells, i.e. to all domain land abroad, not only units with
   foreign_frac > 0.3.
4. **Direct contributing areas.** Reaches are rasterised (DEM reaches by their cells). For every unit, the
   DEM is masked to the unit, own-reach cells are lowered by {BURN_M:.0f} m, D8 is computed
   (`pyflwdir.from_dem`, outlets at the unit edge) and every cell gets the rid of the first own reach cell
   downstream (`basins`). Cells draining out of the unit before meeting an own reach get the nearest own
   reach cell (Euclidean allocation). Thus each cell is credited to a reach of its own unit and
   Σ local area = unit raster area exactly. Units with no reach get one synthetic reach along the D8 main
   flow path (outlet = lowest edge cell, upstream along max-accumulation cells while accumulation ≥ 2 % of
   the unit), linked to the nearest reach of unit `down`. Units with reaches of which none is rasterised
   inside the unit give all cells to their longest reach.

## Topology diagnostics
```
{json.dumps(topo, indent=1, ensure_ascii=False)}
```
Cross-unit reach links (next reach in another unit), by relation to the unit network:
`{json.dumps(stats.get('cross_unit_links', {}))}`

Examples of kept pointers with a geometric gap > 50 m (UTOKJ_ID, name, gap m):
`{stats.get('geom_gap_examples')}`

## DEM-stream threshold calibration
{ct}

Default (median) threshold {stats.get('dem_threshold_default_km2')} km². OSM lines used: {stats.get('osm_lines_used')}.

## Checks
(a) Σ local area per unit vs unit area: total {s['unit_area_total_km2']} km² (units) vs
{s['local_area_total_km2']} km² (reaches); relative error quantiles (units ≥ 1 km²):
{s['local_vs_unit_rel_err_q']}; within 1 %: {s['local_vs_unit_within_1pct']} ({s['local_vs_unit_within_1pct_all']} incl. slivers).
The residual is purely the 25 m rasterisation of the unit polygons (plus a few units reaching beyond the DEM
grid edge); within a unit the bookkeeping is exact.

(b) Outlet reach up_area vs unit area_up_km2: relative error quantiles {s['outlet_rel_err_q']};
abs. error ≤ 1 %: {s['outlet_within_1pct']}, ≤ 5 %: {s['outlet_within_5pct']}, outlet_ok: {s['outlet_ok']} of {len(chk)};
outlet reach drains into unit `down`: {s['outlet_next_unit_match']}.

Worst 30 units:

{wt}

Not-ok units by type: {s['not_ok_breakdown']}.
outlet_ok share by foreign_frac class: {s['ok_by_foreign']}.

Typical causes (from inspecting the worst cases): (1) *parallel channels* – mill races (náhon), canals
(Baťův kanál, kanál Krhovice–Hevlín), relief arms (odlehčovací rameno) and floodplain arms are separate
ČHMÚ units, while in A02 the main river runs through/along their polygon or feeds them via the single
A02 pointer, so the unit's outlet reach carries the main river's area (huge positive errors) or the main
river unit misses the part routed through the side unit; (2) *confluence position* – A02 joins a
tributary a few hundred metres up-/downstream of the ČHMÚ split point, so the tributary's area enters the
neighbouring unit (e.g. Dyje joins Morava inside unit 1469, ČHMÚ puts the confluence in 2809, +127 %); a
border river running along a foreign unit's polygon (Morava through Myjava unit 1468); (3) *sliver units*
(< 0.01 km², split points at gauges/dams) with no or one raster cell – their outlet cannot carry the
upstream area; (4) *karst* – Punkva/Moravian Karst streams end in swallow holes (A02 terminal reaches,
e.g. Krasovský p.), ČHMÚ counts the surface catchment (−8 %); (5) *DEM streams abroad* in flat
floodplains (Myjava/Záhorie, Thaya lowland) where D8 on the DSM routes across ČHMÚ divides.

(c) {s['n_reaches']} reaches ({s['n_by_source']}), total length {s['total_length_km']} km
({s['length_km_by_source']}); Strahler-1 (headwater) reaches: {s['headwaters_strahler1']};
Strahler counts {s['strahler_counts']}; local area quantiles (km²) {s['local_area_quantiles_km2']},
mean {s['local_area_mean_km2']}, zero-area reaches {s['local_area_zero']} (segments shorter than a cell or
fully overprinted at confluences); reaches crossing a water body ≥ 0.5 ha: {s['in_pond']}.
Drainage density (km/km²): {s['drainage_density_km_per_km2']}.

## Known limitations
* A02 is from 2005 (1:10 000); many Strahler-1 segments are intermittent ditches; drainage canals (A04)
  are not added. Side arms/mill races/canals keep a single downstream pointer and carry only their own
  local area (no diversion of flow from the main channel is represented).
* Copernicus GLO-30 is a surface model (trees, buildings); elevations/slopes of small reaches are noisy
  (min of 3x3 cells used; slope floored at 1e-4).
* Reach-level accumulation follows A02 topology, which in places routes water to a different unit than the
  ČHMÚ unit network (see `n_inconsistent_links_out`, `next_unit_match`, `outlet_ok`). Where `outlet_ok` is
  False use unit-level routing.
* DEM streams abroad are a calibrated approximation (single threshold per window, no OSM unless present);
  their geometry is a 25 m cell-centre staircase.
* 12.1 km² of the domain lie east of the DEM grid edge (lon > 18.7°, Slovak units 2839/2840) and are not
  labelled (hence Σ local area 12 km² below Σ unit area).
* A few terminal reaches remain inside the domain (karst swallow holes, closed DEM depressions); their
  water does not reach the outlet in reach-level accumulation.
* `local_area_km2` = 0 for reaches shorter than a cell or overprinted at confluences; such reaches only
  pass flow through. Slopes of short reaches are noisy (DSM), up to >1 m/m.
"""
    (OUT / "REACHES.md").write_text(md)


if __name__ == "__main__":
    sys.exit(main())
