"""Small streams that run in pipes: how many carry water long enough to live, and what opening them costs.

    python -m voda.health.pipes dry        # model runs: which pieces live under each of the twelve drying rules -> data/interim/pipes.parquet
    python -m voda.health.pipes choose all; python -m voda.health.pipes ground    # laser test of every candidate -> data/health/barriers/pipes_ground.csv
    python -m voda.health.pipes choose     # pipes worth opening -> data/results/health/pipes.json, pipes_runs.csv

A run is a continuous underground stretch on the state map (ZABAGED, Czech part). Runs up to 50 m are taken for road culverts and stay.
Open land: no built cell within about 110 m of any piece of the run (set on 48 random places by aerial photo, tried on 32 others).
Dry days are those of the nearest model reach with the same stream number; opening the pipe is taken to leave them unchanged.
"""
from __future__ import annotations

import json
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
import shapely.ops
from scipy.ndimage import uniform_filter

from voda.health import barriers as B
from voda.model import project

OUT = project.RES / "health"
GROUND = project.ROOT / "data/health/barriers/pipes_ground.csv"
SHORT, WORTH, FAR = 50.0, 150.0, 100.0              # m: longest road culvert; shortest pipe worth opening; furthest from its model reach
ALIVE, NEAR = 30.0, 9                              # dry days a year, cells of 25 m looked at for houses
CUT = 0.3                                            # m: a channel seen by the laser
LEAST = 4                                           # of the six rules in use
COVER = {10: "forest", 20: "forest", 30: "grass", 40: "field", 50: "built"}


def runs() -> pd.DataFrame:
    """Pieces of about 20 m of every underground stretch, with run, reach, land above and model dry days."""
    w = B.zabaged("watercourses")
    w = w[w.typtoku_p.fillna("").str.startswith("podzemní")].reset_index(drop=True)
    d = B.pieces(w[["geometry"]], B.RidGrid())
    d["utokj"] = pd.to_numeric(w.utokj_id, errors="coerce").reindex(d.line).values
    d["name"] = w.jmeno.reindex(d.line).values
    line = shapely.get_parts(shapely.line_merge(shapely.multilinestrings(shapely.get_parts(w.geometry.values))))
    d["run"] = shapely.STRtree(line).nearest(shapely.points(d.x, d.y))
    d["run_m"] = shapely.length(line)[d.run]
    d["cover"] = pd.Series(B.sample_raster(B.GRIDS / "landcover_25m.tif", d.x, d.y)).map(COVER).fillna("other").values
    d["rid"] = own_reach(d)                                                               # not in the model network: empty
    p = B.reaches(geom=False).set_index("rid")
    d["strahler"], d["up_area_km2"] = p.strahler.reindex(d.rid).values, p.up_area_km2.reindex(d.rid).values
    for k in ("today", "ref60", "health", "health_low", "health_high"):
        f = OUT / f"full_{k}_reaches.parquet"
        if f.exists():
            d[k] = pd.read_parquet(f).dry_base.reindex(d.rid).values
    d["km"] = d.m / 1000
    return d


def own_reach(d):
    """The nearest model reach that carries the same stream number, within 100 m; without one, the nearest reach within 15 m."""
    r = B.reaches().set_index("rid")
    pt, out = shapely.points(d.x, d.y), np.full(len(d), np.nan)
    of = {k: g for k, g in r[r.utokj_id > 0].groupby("utokj_id")}
    for k, i in d.groupby("utokj").indices.items():
        if k in of:
            g = of[k]
            m = shapely.distance(pt[i][:, None], np.asarray(g.geometry.values, dtype=object)[None])
            j = m.argmin(1)
            out[i] = np.where(m[np.arange(len(i)), j] <= FAR, g.index.values[j], np.nan)
    left = np.flatnonzero(np.isnan(out))
    a, b = shapely.STRtree(r.geometry.values).query_nearest(pt[left], max_distance=15, all_matches=False)
    out[left[a]] = r.index.values[b]
    return out


def houses(x, y):
    """Share of built cells in the 225 m around a point."""
    with rasterio.open(B.GRIDS / "landcover_25m.tif") as d:
        a, t = d.read(1), d.transform
    f = uniform_filter((a == 50).astype("float32"), NEAR)
    return f[np.floor((np.asarray(y) - t.f) / t.e).astype(int), np.floor((np.asarray(x) - t.c) / t.a).astype(int)]


def dry():
    """Adds r0 ... r5 (rules in use) and h0 ... h5 (rules in between): dry days of the reach with the plan; t0 ... today."""
    from voda.health import rules as R
    d = runs()
    d["built_near"] = houses(d.x, d.y)
    m = R.Rules()
    held = np.load(R.OUT / "rules_past_held.npz")
    sets = [("r", k, m.ref[k], be) for k, (_, be) in enumerate(R.RULES)] + [("h", k, held[f"ref|{k}"], be) for k, (_, be) in enumerate(R.HELD)]
    n = m.m.f.net
    for plan, pre in (("today", "t"), ("health", "")):
        base = m.m.run(R.load_plan(plan), 1, None, full=True)["r"]["base"]
        for a, k, ref, be in sets:
            q, _ = m.m.f.reaches(base, ref, be)
            d[f"{pre}{a}{k}"] = pd.Series(q, index=n["rid"]).reindex(d.rid).values
    for i in range(6):
        d[f"fut{i}"] = pd.read_parquet(OUT / f"full_fut{i}_health_reaches.parquet").dry_base.reindex(d.rid).values
    d.to_parquet(project.ROOT / "data/interim/pipes.parquet")
    s = d[(d.strahler <= 2)]
    print("check: main rule against the finished run, days", (s.r1 - s.health).abs().max(), (s.tr1 - s.today).abs().max())


def choose(every=False):
    """Pipes to open: the whole run on open land, at least 150 m on a small stream that lives with the plan under four of the six rules in use."""
    d = pd.read_parquet(project.ROOT / "data/interim/pipes.parquet")
    s = d[d.strahler <= 2]
    long = s[s.run_m > SHORT]
    built = d.assign(b=(d.built_near > 0) | (d.cover == "built")).groupby("run").b.any()        # one house near any piece keeps the whole run closed
    o = long[~long.run.map(built)]
    alive = lambda t, c: float(t.km[t[c] < ALIVE].sum())                                  # noqa: E731
    c = o[sum((o[f"r{k}"] < ALIVE).astype(int) for k in range(6)) >= LEAST]
    c = c[c.groupby("run").km.transform("sum") >= WORTH / 1000]                          # shorter ones are mostly outlets of dams and field crossings
    seen, all_km = pd.Series(dtype=float), c.km.sum()
    if GROUND.exists() and not every:                                                    # out: runs where the laser sees a channel at more than half of the places
        q = pd.read_csv(GROUND)
        seen = q[q.kind == "pipe"].set_index("i").share
        c = c[~c.run.isin(seen.index[seen > 0.5])]
        print("dropped, a channel at the surface:", round(all_km - c.km.sum(), 1), "km of", round(all_km, 1), "| open brooks with a channel at more than half of the places", (q[q.kind == "open"].share > 0.5).mean().round(2))
    p = pd.read_csv(project.ROOT / "data/health/costs/unit_costs.csv").set_index("key").loc["stream_open"]
    q = dict(small_km=float(s.km.sum()), small_alive_today_km=alive(s, "today"), small_alive_plan_km=alive(s, "health"), long_km=float(long.km.sum()), open_land_km=float(o.km.sum()), open_land_alive_km=alive(o, "health"),
             chosen_km=float(c.km.sum()), chosen_runs=int(c.run.nunique()), alive_km=alive(c, "r1"), alive_used=[alive(c, f"r{k}") for k in range(6)], alive_between=[alive(c, f"h{k}") for k in range(6)],
             alive_today=alive(c, "tr1"), alive_futures=[alive(c, f"fut{i}") for i in range(6)], field_km=float(c.km[c.cover == "field"].sum()), grass_km=float(c.km[c.cover == "grass"].sum()), forest_km=float(c.km[c.cover == "forest"].sum()),
             mil_a=[float(c.km.sum() * p[f"annual_{k}"] / 1e6) for k in ("low", "central", "high")], invest_mil=[float(c.km.sum() * p[f"invest_{k}"] / 1e6) for k in ("low", "central", "high")])
    json.dump(q, open(OUT / "pipes.json", "w"), indent=1)
    print(json.dumps({k: (np.round(v, 1).tolist() if isinstance(v, list) else round(v, 1)) for k, v in q.items()}, indent=0))
    g = c.groupby("run")
    ll = gpd.GeoSeries(gpd.points_from_xy(g.x.median(), g.y.median()), crs=3035).to_crs(4326)
    t = pd.DataFrame(dict(run=g.run.first(), stream=g.name.first(), length_m=(g.km.sum() * 1000).round(), lat=ll.y.round(5).values, lon=ll.x.round(5).values, land=g.cover.agg(lambda v: v.mode()[0]), uid=g.uid.first(), rid=g.rid.first().astype(int),
                          dry_days_today=g.today.mean().round(), dry_days_plan=g.health.mean().round(), rules_alive=sum((g[f"r{k}"].mean() < ALIVE).astype(int) for k in range(6))))
    t.sort_values("length_m", ascending=False).to_csv(OUT / "pipes_runs.csv", index=False)
    c.groupby("uid").km.sum().rename("pipe_km").to_csv(OUT / "pipes_units.csv")


def ground():
    """(after `choose all`) Is there a channel at the surface? Depth of the ground along each chosen run against 8 to 14 m beside it, state laser terrain model (DMR5G) at 2 m; the same for open brooks."""
    from concurrent.futures import ThreadPoolExecutor

    from scipy.ndimage import map_coordinates

    from voda.health import channels as C
    raw = project.ROOT / "data/raw/pipes/ground"
    raw.mkdir(parents=True, exist_ok=True)
    w = B.zabaged("watercourses")
    under = w.typtoku_p.fillna("").str.startswith("podzemní")
    line = shapely.get_parts(shapely.line_merge(shapely.multilinestrings(shapely.get_parts(w[under].geometry.values))))
    t = pd.read_csv(OUT / "pipes_runs.csv")
    pick = [("pipe", int(i), line[i]) for i in t.run]
    r = B.reaches().set_index("rid")                                                      # open brooks for comparison: first order, not piped, on open land
    f = pd.read_parquet(project.ROOT / "data/health/barriers/reach_map_flags.parquet").set_index("rid")
    c = r[(r.strahler <= 2) & r.length_m.between(200, 900) & (r.up_area_km2 < 5)].join(f.map_piped, rsuffix="_f")
    c = c[c.map_piped == 0].sample(400, random_state=4)
    m = c.geometry.interpolate(0.5, normalized=True)
    c = c[(houses(m.x, m.y) == 0)].head(150)
    ax = w[~under & w.typcevt_p.eq("evidovaný vodní tok")]
    tr = shapely.STRtree(ax.geometry.values)
    for k, g in enumerate(m.reindex(c.index)):                                            # the map's own line beside the middle of the reach
        j = tr.query_nearest(g, max_distance=30, all_matches=False)
        if len(j):
            q = ax.geometry.values[j[0]]
            q = max(shapely.get_parts(shapely.line_merge(q) if q.geom_type == "MultiLineString" else q), key=lambda v: v.length)
            pick.append(("open", 1000 + k, shapely.ops.substring(q, max(q.project(g) - 250, 0), q.project(g) + 250)))

    def cut(a):
        kind, i, g = a
        x0, y0, x1, y1 = np.array(g.bounds) + [-24, -24, 24, 24]
        nx, ny = int(np.ceil((x1 - x0) / 2)), int(np.ceil((y1 - y0) / 2))
        x1, y0 = x0 + 2 * nx, y1 - 2 * ny
        o = raw / f"{kind}{i}.tif"
        if not C.image(C.DMR5G, (x0, y0, x1, y1), nx, ny, o):
            return dict(kind=kind, i=i)
        with rasterio.open(o) as d:
            z = d.read(1).astype(float)
        k = np.arange(2, g.length - 2, 4.0)
        e = shapely.get_coordinates(shapely.line_interpolate_point(g, k + 1)) - shapely.get_coordinates(shapely.line_interpolate_point(g, k - 1))
        nn = np.stack([-e[:, 1], e[:, 0]], 1) / np.hypot(*e.T)[:, None]
        xy = shapely.get_coordinates(shapely.line_interpolate_point(g, k))
        off = np.arange(-14, 14.1, 1.0)
        h = np.array([map_coordinates(z, [(y1 - (xy[:, 1] + b * nn[:, 1])) / 2 - .5, (xy[:, 0] + b * nn[:, 0] - x0) / 2 - .5], order=1, mode="nearest") for b in off])
        side = np.minimum(np.median(h[off >= 8], 0), np.median(h[off <= -8], 0))          # the lower side: a slope alone gives no channel
        v = side - h[np.abs(off) <= 5].min(0)
        return dict(kind=kind, i=i, m=g.length, cut=float(np.median(v)), share=float((v > CUT).mean()))
    with ThreadPoolExecutor(4) as e:
        q = pd.DataFrame(list(e.map(cut, pick)))
    print(q.groupby("kind").agg(n=("m", "count"), cut=("cut", "median"), share=("share", "mean")).round(2).to_string())
    print("share of places with a channel over", CUT, "m, quantiles", q.groupby("kind").share.quantile([.1, .25, .5, .75, .9]).unstack().round(2).to_string())
    q.round(3).to_csv(GROUND, index=False)


if __name__ == "__main__":
    {"dry": dry, "choose": choose, "ground": ground}[sys.argv[1]](*([True] if sys.argv[-1] == "all" else []))
