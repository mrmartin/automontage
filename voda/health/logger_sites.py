"""Where the 240 loggers could stand: brooks in the six groups of valleys, in like pairs, and a draw for each pair.

    python -m voda.health.logger_sites   # data/results/health/logger_sites.csv

A place is 50 m above the mouth of a first-order brook (over 0.3 km²), so no place lies above another. Pairs are alike in catchment area,
height, forest, slope and model dry days and lie near each other; no brook that the state map shows in a pipe. The draw (fixed seed) says which stream gets the measures first; the other waits
until 2033. A desk proposal: every place has to be walked, and the owners asked, before anything is bought.
"""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from scipy.optimize import linear_sum_assignment

from voda.health import barriers
from voda.model import project

ROOT, OUT = project.ROOT, project.RES / "health"
PAIRS, SEED = 120, 2027                                                          # pairs in all groups together
LIKE = dict(log_area=0.5, elev=60.0, dry=25.0, slope=0.03, forest=0.25)           # differences that count as one unit of unlikeness
ABOVE = 50.0                                                                     # m above the mouth, out of the backwater of the larger stream
FAR = 5.0                                                                        # km that count as one unit


def match(t, k, rng):
    """k pairs: each stream with its best partner (assignment in random halves, best of 40 splits)."""
    best = None
    A = np.column_stack([t[c] / s for c, s in LIKE.items()] + [t.x / 1000 / FAR, t.y / 1000 / FAR])
    A = np.nan_to_num(A)
    for _ in range(40):
        o = rng.permutation(len(t))
        a, b = o[: len(o) // 2], o[len(o) // 2:]
        C = np.sqrt(((A[a][:, None] - A[b][None]) ** 2).sum(2))
        i, j = linear_sum_assignment(C)
        s = np.argsort(C[i, j])[:k]
        v = C[i, j][s].mean()
        if best is None or v < best[0]:
            best = (v, a[i[s]], b[j[s]], C[i, j][s])
    return best


def main():
    r = gpd.read_file(ROOT / "data/model/reaches.gpkg").set_index("rid").sort_index()
    p = pd.read_parquet(ROOT / "data/model/reaches.parquet").set_index("rid").reindex(r.index)
    d = {k: pd.read_parquet(OUT / f"full_{k}_reaches.parquet").dry_base.reindex(r.index) for k in ("today", "health")}
    u = pd.read_csv(OUT / "start_units.csv").set_index("uid")
    v = pd.read_csv(OUT / "start_valleys.csv")
    v = v[(v.abroad < 0.3) & (v.catchments >= 3)].sort_values("km", ascending=False).head(6)
    con = pd.read_csv(ROOT / "data/health/constraints/constraints_units.csv").set_index("uid")
    ua = pd.read_parquet(ROOT / "data/model/unit_attrs.parquet")
    ua = ua.set_index("uid") if "uid" in ua else ua
    down = p.strahler.reindex(p.next_rid.values).values
    # first-order brooks at their mouth: no place lies above another
    ok = (p.strahler == 1) & (down >= 2) & p.up_area_km2.between(0.3, 8) & ~p.in_pond.astype(bool) & d["today"].between(20, 250)
    w = barriers.zabaged("watercourses")                                          # the state map, read by place: names and numbers do not always match
    pipe = w[w.typtoku_p.fillna("").str.startswith("podzemní")].geometry.values
    near = shapely.STRtree(pipe).query(r.geometry.values, predicate="dwithin", distance=15)
    under = pd.Series(shapely.length(shapely.intersection(shapely.buffer(r.geometry.values[near[0]], 15), pipe[near[1]]))).groupby(near[0]).sum()
    ok &= pd.Series(under.reindex(range(len(r))).fillna(0).values, r.index) < 20   # no brook with a pipe of 20 m or more
    flag = pd.read_parquet(ROOT / "data/health/barriers/reach_map_flags.parquet").set_index("rid").map_piped.reindex(r.index).fillna(0)
    ok &= flag < 0.01                                                             # nor by the stream number, where the two maps draw the line apart
    _, off = shapely.STRtree(w.geometry.values).query_nearest(shapely.line_interpolate_point(shapely.get_geometry(r.geometry.values, -1), -ABOVE), return_distance=True, all_matches=False)
    ok &= off < 50                                                                # on the state map at all: abroad nobody told us about pipes
    end = r.geometry[ok.values].apply(lambda g: (g.geoms[-1] if g.geom_type.startswith("Multi") else g).interpolate(-ABOVE)).reindex(r.index)
    t = pd.DataFrame(dict(uid=p.uid, stream=p["name"], area_km2=p.up_area_km2, elev=p.elev_down_m, slope=p.slope, dry=d["today"], plan=d["health"],
                          x=[e.x if e else np.nan for e in end], y=[e.y if e else np.nan for e in end]))[ok.values]
    t["log_area"], t["group"] = np.log(t.area_km2), t.uid.map(u.group)
    t["forest"] = t.uid.map(ua.f_forest)
    t["into"] = p["name"].reindex(p.next_rid.reindex(t.index).values).values
    t["abroad"] = t.uid.map(con.foreign_frac)
    rng, out = np.random.default_rng(SEED), []
    have = {q.group: ((t.group == q.group) & (t.abroad < 0.5)).sum() // 2 for q in v.itertuples()}            # pairs possible
    share = dict.fromkeys(have, 0)
    while sum(share.values()) < min(PAIRS, sum(have.values())):                                              # as even as the brooks allow
        share[min((q for q in have if share[q] < have[q]), key=lambda q: share[q])] += 1
    for q in v.itertuples():
        g = t[(t.group == q.group) & (t.abroad < 0.5)]
        k = share[q.group]
        val, a, b, c = match(g, k, rng)
        print(f"{q.streams[:45]:46s} candidates {len(g):4d}  pairs {k:3d}  mean unlikeness {val:.2f}")
        for n, (i, j, w) in enumerate(zip(a, b, c), 1):
            first = rng.random() < 0.5
            for m, s in enumerate((i, j)):
                out.append(dict(group=", ".join(q.streams.split(", ")[:2]), pair=n, role="measures first" if (m == 0) == first else "waits until 2033", rid=g.index[s], unlikeness=round(w, 2)) | g.iloc[s].drop("group").to_dict())
    o = pd.DataFrame(out)
    ll = gpd.GeoSeries(gpd.points_from_xy(o.x, o.y), crs=r.crs).to_crs(4326)
    o["lon"], o["lat"] = ll.x.round(5), ll.y.round(5)
    o["km_apart"] = o.groupby(["group", "pair"]).x.transform(lambda s: s.iloc[0] - s.iloc[1]) ** 2 + o.groupby(["group", "pair"]).y.transform(lambda s: s.iloc[0] - s.iloc[1]) ** 2
    o["km_apart"] = (np.sqrt(o.km_apart) / 1000).round(1)
    o = o.rename(columns=dict(dry="dry_days_today", plan="dry_days_plan", elev="elevation_m"))
    o = o[["group", "pair", "role", "stream", "into", "lat", "lon", "area_km2", "elevation_m", "dry_days_today", "dry_days_plan", "km_apart", "unlikeness", "uid", "rid"]].round(dict(area_km2=2, elevation_m=0, dry_days_today=0, dry_days_plan=0))
    o.to_csv(OUT / "logger_sites.csv", index=False)
    print(len(o), "places;", o.groupby("role").agg(n=("rid", "size"), area=("area_km2", "median"), elev=("elevation_m", "median"), dry=("dry_days_today", "mean"), plan=("dry_days_plan", "mean")).round(2).to_string())
    print("median distance in a pair", o.km_apart.median(), "km;", o.head(6).to_string())


if __name__ == "__main__":
    main()
