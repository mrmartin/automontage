"""Does each mapped weir hold the water up, and by how much? Read off the state laser terrain model (DMR5G, 5 m).

python -m voda.health.weirsteps steps     # water level step at every weir record on rivers over 50 km2 -> weir_steps.csv
python -m voda.health.weirsteps hidden    # steps on the route of the eleven weirs that no map shows -> weir_hidden.csv
python -m voda.health.weirsteps recount   # joined river length with what was found -> weir_recount.csv, weir_heads.csv

The terrain model keeps the water surface of the day of the flight in larger rivers. The level is the lowest cell within
half a river width (at least 10 m) of the axis, every 10 m. The step is the median level 60-260 m above the weir less the
median 40-240 m below it, less the fall such a stretch has where there is no weir. A step under 0.3 m cannot be told from noise.
"""
from __future__ import annotations

import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from scipy import ndimage

from voda.health.channels import width0
from voda.model import project

ROOT = project.ROOT
TILES = ROOT / "data/raw/channels/river5"
OUT = ROOT / "data/health/barriers"
STEP = 10.0
NOISE = 0.3


class Ground:
    def __init__(self):
        self.t = {}

    def tile(self, a, b):
        if (a, b) not in self.t:
            f = TILES / f"r_{a}_{b}.tif"
            z = np.full((400, 400), np.nan, "float32")
            if f.exists():
                with rasterio.open(f) as d:
                    z = d.read(1).astype("float32")
                z[(z < 50) | (z > 2000)] = np.nan
            self.t[a, b] = z
        return self.t[a, b]

    def __call__(self, x, y):
        a, b = np.floor(x / 2000).astype(int), np.floor(y / 2000).astype(int)
        c, r = np.minimum(((x - a * 2000) / 5).astype(int), 399), np.minimum(((b * 2000 + 2000 - y) / 5).astype(int), 399)
        h = np.full(x.shape, np.nan, "float32")
        for k in set(zip(a.ravel(), b.ravel())):
            m = (a == k[0]) & (b == k[1])
            h[m] = self.tile(*k)[r[m], c[m]]
        return h


def chains():
    """Main stem of every river over 50 km2: one line from the source end to the mouth, with the distance to the outlet."""
    p = pd.read_parquet(ROOT / "data/model/reaches.parquet")
    g = gpd.read_file(ROOT / "data/model/reaches.gpkg", columns=["rid"])
    g["geometry"] = shapely.line_merge(g.geometry.values)
    return g.merge(p, on="rid").query("up_area_km2 >= 50 and source != 'dem'").set_index("rid")


def levels(net, ground):
    """Water level every 10 m along each reach."""
    out = []
    for rid, z in net.iterrows():
        s = np.arange(STEP / 2, z.length_m, STEP)
        ln = z.geometry
        if ln.geom_type != "LineString" or len(s) == 0:
            continue
        p0 = shapely.get_coordinates(shapely.line_interpolate_point(ln, np.maximum(s - 15, 0)))
        p1 = shapely.get_coordinates(shapely.line_interpolate_point(ln, np.minimum(s + 15, ln.length)))
        q = shapely.get_coordinates(shapely.line_interpolate_point(ln, s))
        d = p1 - p0
        n = np.c_[-d[:, 1], d[:, 0]] / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)[:, None]
        half = max(10.0, float(width0(z.up_area_km2)) / 2)
        off = np.arange(-half, half + 1, 2.5)
        h = ground(q[:, :1] + n[:, :1] * off, q[:, 1:] + n[:, 1:] * off)
        ok = np.isfinite(h).mean(1) > 0.6
        zmin = np.where(ok, np.nanmin(np.where(np.isfinite(h), h, 9999), 1), np.nan)
        out.append(pd.DataFrame(dict(rid=rid, pos=s, z=zmin, x=q[:, 0], y=q[:, 1])))
    d = pd.concat(out, ignore_index=True)
    dist = to_outlet()
    d["km"] = (d.rid.map(dist) + d.rid.map(net.length_m) - d.pos) / 1000
    return d


def to_outlet():
    r = pd.read_parquet(ROOT / "data/model/reaches.parquet", columns=["rid", "next_rid", "length_m"]).set_index("rid")
    down, length, dist = r.next_rid.to_dict(), r.length_m.to_dict(), {}
    for start in r.index:
        path, k = [], start
        while k != -1 and k not in dist:
            path.append(k)
            k = down[k]
        base = dist[k] + length[k] if k in dist else 0.0      # the upper end of the reach already known
        for k in reversed(path):
            dist[k] = base
            base += length[k]
    return dist


def path_level(d, net, rid, km, down, reach=0.45):
    """Levels on the river line through a point: the reaches above (largest inflow) and below it."""
    up = net.reset_index().sort_values("up_area_km2").drop_duplicates("next_rid", keep="last").set_index("next_rid").rid
    ids, k = [rid], rid
    for _ in range(12):
        k = net.next_rid.get(k, -1)
        if k not in net.index:
            break
        ids.append(k)
    k = rid
    for _ in range(12):
        if k not in up.index:
            break
        k = up[k]
        ids.append(k)
    q = down.loc[down.index.isin(ids)]
    return q[(q.km - km).abs() < reach]


def path_level_long(d, net, rid, down):
    """Levels from the lower end of the reach (and 300 m below it) to 400 m above its upper end, upstream order."""
    q = path_level(d, net, rid, 0, down, 1e9).reset_index()
    own = q[q.rid == rid].km
    return q[q.km.between(own.min() - 0.3, own.max() + 0.4)].sort_values("km") if len(own) else q.iloc[:0]


def step_at(q, km):
    u, w = q[(q.km - km).between(0.06, 0.26)].z.dropna(), q[(km - q.km).between(0.04, 0.24)].z.dropna()
    if len(u) < 8 or len(w) < 8:
        return np.nan
    return float(u.median() - w.median())


def build():
    net = chains()
    d = levels(net, Ground())
    print("river km over 50 km2:", round(net.length_m.sum() / 1000), "| with laser ground:", round(d.z.notna().sum() * STEP / 1000))
    return net, d, d.set_index("rid")


def steps():
    net, d, ix = build()
    b = pd.read_csv(OUT / "barriers.csv")
    b = b[b.rid.isin(net.index)].copy()
    b["step_raw"] = [step_at(path_level(d, net, r, k, ix), k) for r, k in zip(b.rid, b.to_outlet_km)]
    # the fall of the same rivers away from every record (over 400 m)
    rng = np.random.default_rng(1)
    s = d[d.z.notna()].iloc[rng.choice(int(d.z.notna().sum()), 6000, replace=False)]
    tree = shapely.STRtree(shapely.points(b.x, b.y))
    far = tree.query_nearest(shapely.points(s.x, s.y), return_distance=True, all_matches=False)[1] > 600
    s = s[far].head(2500)
    s["step"] = [step_at(path_level(d, net, r, k, ix), k) for r, k in zip(s.rid, s.km)]
    s["area"] = s.rid.map(net.up_area_km2)
    cls = [50, 100, 300, 1000, 3000, 1e6]
    fall = s.groupby(pd.cut(s.area, cls)).step.agg(["median", lambda v: v.quantile(.9), "size"])
    print("fall over about 300 m where no weir is mapped, m\n", fall.round(2).to_string())
    b["fall"] = pd.cut(b.up_area_km2, cls).map(fall["median"]).astype(float)
    b["step_m"] = b.step_raw - b.fall
    b.drop(columns=["step_raw"]).round(3).to_csv(OUT / "weir_steps.csv", index=False)
    b["old"] = b.type.eq("weir (old map)")
    q = b[b.step_m.notna()]
    print(q.groupby("type").step_m.describe(percentiles=[.1, .5, .9]).round(2).to_string())
    print("share with a step over 0.3 m:", q.groupby("type").step_m.apply(lambda v: (v > NOISE).mean()).round(2).to_dict(),
          "| over 0.5 m:", q.groupby("type").step_m.apply(lambda v: (v > 0.5).mean()).round(2).to_dict())
    print("same share at places without a mapped weir:", round(float(((s.step - pd.cut(s.area, cls).map(fall["median"]).astype(float)) > NOISE).mean()), 2))


def joined(net, b, opened):
    """River pieces joined with the Danube once the `opened` sites are passable: rid -> position (m) down to which it is joined."""
    stop = b[b.type.ne("weir (old map)") & ~b.fish_pass_known & ~b.bid.isin(opened)]
    lowest = stop.sort_values("pos_m").groupby("rid").pos_m.max()        # the first barrier met from below
    ups = net.reset_index().groupby("next_rid").rid.apply(list).to_dict()
    roots = net[~net.next_rid.isin(net.index)]
    todo, out = [roots.up_area_km2.idxmax()], {}
    while todo:
        k = todo.pop()
        out[k] = float(lowest.get(k, 0.0))
        if k not in lowest.index:
            todo += ups.get(k, [])
    return out


def sites11(b):
    """The eleven weirs of the plan (rank from the sea 1-11) and every record within 150 m of them on the same river."""
    p = pd.read_csv(OUT / "priority_barriers.csv")
    p = p[p.rank_from_sea <= 11].sort_values("rank_from_sea")
    ids = []
    for q in p.itertuples():
        z = b[b.bid.eq(q.bid)].iloc[0]
        ids += b[(b.tok_id == z.tok_id) & ((b.to_outlet_km - z.to_outlet_km).abs() <= 0.151 * max(1, q.records))].bid.tolist()
    return p, ids


def hidden():
    net, d, ix = build()
    b = pd.read_csv(OUT / "weir_steps.csv")
    p, ids = sites11(b)
    print(p[["rank_from_sea", "river", "name", "lat", "lon", "opened_from_sea_km"]].merge(b[["bid", "step_m", "fall"]].assign(bid=b.bid), left_index=False,
          right_index=False, left_on=p.bid.to_numpy(), right_on="bid").round(2).to_string())
    now, then = joined(net, b, []), joined(net, b, ids)
    on = lambda q, j: q.rid.isin(j) & (q.pos_m >= q.rid.map(j))
    km = lambda j: sum((net.length_m[k] - v) for k, v in j.items() if net.source[k] != "dem") / 1000
    print("joined km today", round(km(now)), "| with the eleven", round(km(then)))
    old = b[b.type.eq("weir (old map)") & on(b, then)].copy()
    old["part"] = np.where(on(old, now), "today", "opened")
    print("old-map weirs on the joined rivers:", len(old), "| with laser ground", int(old.step_m.notna().sum()),
          "| step over 0.3 m:", int((old.step_m > NOISE).sum()), "| over 0.5 m:", int((old.step_m > .5).sum()))
    print(old[["part", "river", "up_area_km2", "to_outlet_km", "lat", "lon", "step_m"]].sort_values(["part", "river", "to_outlet_km"]).round(2).to_string())
    # every other step: the level jumps within 30 m and is nowhere lower in the 300 m above than anywhere in the 100 m below
    rows = []
    for rid, low in then.items():
        q = path_level_long(d, net, rid, ix)
        if len(q) < 60:
            continue
        k, v = q.km.to_numpy(), pd.Series(q.z.to_numpy()).interpolate(limit=5).to_numpy()
        for i in np.flatnonzero((q.rid.to_numpy() == rid) & (q.pos.to_numpy() >= low)):
            up, dn = v[i + 2:i + 32], v[max(i - 11, 0):max(i - 1, 0)]
            if len(up) < 25 or len(dn) < 8 or np.isnan(up).mean() > .2 or np.isnan(dn).mean() > .2:
                continue
            jump = np.nanmedian(up[:10]) - np.nanmedian(dn)
            if jump > 0.5 and np.nanpercentile(up, 5) > np.nanmax(dn):
                rows.append((rid, q.pos.iloc[i], k[i], q.x.iloc[i], q.y.iloc[i], jump))
    c = pd.DataFrame(rows, columns=["rid", "pos_m", "km", "x", "y", "step_m"])
    c["river"], c["area"] = c.rid.map(net["name"]).fillna(""), c.rid.map(net.up_area_km2)
    keep = []
    for q in c.sort_values("step_m", ascending=False).itertuples():
        if all(np.hypot(q.x - o.x, q.y - o.y) > 200 for o in keep):
            keep.append(q)
    h = pd.DataFrame(keep).drop(columns="Index")
    i, dist = shapely.STRtree(shapely.points(b.x, b.y)).query_nearest(shapely.points(h.x, h.y), return_distance=True, all_matches=False)
    h["record"], h["record_m"] = b.type.to_numpy()[i[1]], dist
    h.loc[h.record_m > 150, "record"] = "none"
    ll = gpd.GeoSeries(gpd.points_from_xy(h.x, h.y), crs=3035).to_crs(4326)
    h["lat"], h["lon"] = ll.y.to_numpy(), ll.x.to_numpy()
    seen = d[d.rid.isin(then) & d.z.notna()]
    print("joined rivers with laser ground, km:", round((seen.pos >= seen.rid.map(then)).sum() * STEP / 1000), "of", round(km(then)))
    print("sharp steps over 0.5 m by nearest record:", h.record.value_counts().to_dict())
    print(h.sort_values(["record", "river", "km"])[["record", "record_m", "river", "area", "km", "lat", "lon", "step_m"]].round(3).to_string())
    h.round(4).to_csv(OUT / "weir_hidden.csv", index=False)
    old.round(3).to_csv(OUT / "weir_old_route.csv", index=False)


# Morava 23: sill of the inflatable weir at Kopčany, taken down; river km 92.78, in a talk of the nature agency (2021, search extract) already passable
SEEN = {"Morava 23": (17.082, 48.782), "Kyjovka 36": (17.091, 48.840), "Syrovinka 53": (17.302, 48.935), "Dlouhá řeka 63": (17.380, 48.992)}


def recount():
    """Joined river length when the structures seen on aerial photos and the old weirs with a step count as barriers too."""
    net = chains()
    b = pd.read_csv(OUT / "weir_steps.csv")
    p, ids = sites11(b)
    h = pd.read_csv(OUT / "weir_hidden.csv")
    old = pd.read_csv(OUT / "weir_old_route.csv")
    sharp = h[h.record.eq("weir (old map)")]
    t = shapely.STRtree(shapely.points(old.x, old.y))
    near = t.query_nearest(shapely.points(sharp.x, sharp.y), return_distance=True, all_matches=False)
    old["sharp_m"] = 0.0
    old.loc[old.index[near[0][1]], "sharp_m"] = sharp.step_m.to_numpy()
    old["holds"] = (old.step_m > 0.5) | (old.sharp_m > 0.5)
    old["measured"] = old.step_m.notna() | (old.sharp_m > 0)
    q = old[old.part.eq("opened")]
    print("old-map weirs on the opened rivers:", len(q), "| measured", int(q.measured.sum()), "| with a step over 0.5 m", int(q.holds.sum()), "| without", int((q.measured & ~q.holds).sum()))
    seen = old[[any(abs(z.lon - lon) < .004 and abs(z.lat - lat) < .003 for lon, lat in SEEN.values()) & bool(z.holds) for z in old.itertuples()]]
    print("seen on photos too:", seen[["river", "to_outlet_km", "step_m", "sharp_m"]].round(2).to_dict("records"))
    top = h[h.record.eq("weir")]
    m = []
    for z in p.itertuples():
        r = b[b.bid.eq(z.bid)].iloc[0]
        k = np.hypot(top.x - r.x, top.y - r.y)
        m.append(top.step_m[k.idxmin()] if k.min() < 150 else 0.0)
    p["head_m"] = m      # Lanžhot stood almost drowned on the day of the flight: 0, about half a metre by eye in the laser ground
    print(p[["river", "name", "lat", "lon", "head_m"]].round(2).to_string(), "\nsum of the heads, m:", round(sum(m), 1))
    km = lambda j: sum((net.length_m[k] - v) for k, v in j.items() if net.source[k] != "dem") / 1000
    kyj = p[p.river.eq("Kyjovka")].bid.tolist()
    out = []

    lan = b[b.river.eq("Morava") & b.to_outlet_km.between(9.9, 10.2) & b.type.eq("weir")].bid.tolist()      # boulder ramp at Lanžhot

    def case(name, opened, extra, shut=()):
        c = b.copy()
        c.loc[c.bid.isin(extra), "type"] = "weir"
        c.loc[c.bid.isin(shut), "fish_pass_known"] = False
        out.append((name, round(km(joined(net, c, opened)), 1)))
    ramp, s4, s8 = seen[seen.river.eq("Morava")].bid.tolist(), seen.bid.tolist(), old[old.holds].bid.tolist()
    s3, s7 = [i for i in s4 if i not in ramp], [i for i in s8 if i not in ramp]
    case("today, as mapped", [], s3)
    case("today, Lanžhot ramp stops fish", [], s3, lan)
    case("today, Kyjovka weir holds nothing", kyj, s3)
    case("eleven weirs, three seen outlets closed", ids, s3)
    case("eleven weirs, every old weir with a step closed", ids, s7)
    case("eleven weirs, no old weir closed", ids, [])
    case("eleven weirs, Lanžhot ramp stops fish", ids, s3, lan)
    case("eleven weirs, Kopčany ramp stops fish", ids, s4)
    # one after the other from the mouth, with the seen outlets closed
    now = []
    for z in p.itertuples(index=False):
        now = now + sites_of(b, z)
        case(f"step {z.river} {z.name}", now, s3)
    t = pd.DataFrame(out, columns=["case", "joined_km"])
    print(t.to_string())
    t.to_csv(OUT / "weir_recount.csv", index=False)
    p.round(3).to_csv(OUT / "weir_heads.csv", index=False)
    old.round(3).to_csv(OUT / "weir_old_route.csv", index=False)


def sites_of(b, z):
    r = b[b.bid.eq(z.bid)].iloc[0]
    return b[(b.tok_id == r.tok_id) & ((b.to_outlet_km - r.to_outlet_km).abs() <= 0.151 * max(1, z.records))].bid.tolist()


if __name__ == "__main__":
    {"steps": steps, "hidden": hidden, "recount": recount}[sys.argv[1]]()
