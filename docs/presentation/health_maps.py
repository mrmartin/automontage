"""Maps of the health deck (transparent PNG, same frame as deck_maps.py).

    python docs/presentation/health_maps.py OUTDIR [name ...]        names: status lost plan landscape rivers cover
"""
import sys

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt                     # noqa: E402

OUT, WHICH = sys.argv[1], sys.argv[2:] or ["status", "lost", "plan", "landscape", "rivers"]
R, H = "data/results/health/", "data/health/"
un = gpd.read_file("data/model/units.gpkg").set_index("uid").sort_index()
re = gpd.read_file("data/model/reaches.gpkg")
outline = un.dissolve()
xmin, ymin, xmax, ymax = outline.total_bounds
PAD = 4000
W_, H_ = xmax - xmin + 2 * PAD, ymax - ymin + 2 * PAD
EDGE = "#F4F2EC"


def frame():
    f = plt.figure(figsize=(9, 9 * H_ / W_), dpi=220)
    ax = f.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    ax.set_xlim(xmin - PAD, xmax + PAD)
    ax.set_ylim(ymin - PAD, ymax + PAD)
    return f, ax


def fill(ax, classes, colors, other="#E6E2D8"):
    for k, c in enumerate(colors):
        m = classes == k
        if m.any():
            un[m].plot(ax=ax, color=c, edgecolor=EDGE, linewidth=0.12)
        print("  ", c, int(m.sum()), "catchments", round(un[m].area.sum() / 1e6), "km2")
    m = classes < 0
    if m.any():
        un[m].plot(ax=ax, color=other, edgecolor=EDGE, linewidth=0.12)


def rivers(ax, color="#4B5963", least=5):
    r = re[re.strahler >= least]
    r.plot(ax=ax, color=color, lw=[0.8 if s < 7 else 1.4 for s in r.strahler])
    outline.boundary.plot(ax=ax, color="#8F9CA3", lw=0.9)


def save(f, name):
    f.savefig(f"{OUT}/health_{name}.png", transparent=True)
    plt.close(f)


if "status" in WHICH:                               # ecology in the draft plan 2027-2033
    s = pd.read_csv(H + "status/status_by_uid.csv").set_index("uid").reindex(un.index)
    k = s.eco_2024.map({1: 0, 2: 0, 3: 1, 4: 2, 5: 3}).fillna(-1).values
    f, ax = frame()
    fill(ax, k, ["#2B6FA6", "#F3D7B4", "#E2934A", "#A6430F"])
    rivers(ax)
    save(f, "status")
if "lost" in WHICH:                                 # more days a year without groundwater-fed flow than in 1961-1970
    z = np.load(R + "plan_health.npz")
    d = z["today"] - z["ref60"]
    k = np.where(np.isfinite(d), np.digitize(d, [5, 25, 50, 75]), -1)
    f, ax = frame()
    fill(ax, k, ["#DCE6EA", "#F6DEC1", "#EDB27A", "#D9782F", "#9C3F0E"])
    rivers(ax)
    save(f, "lost")
if "plan" in WHICH:                                 # back to the 1960s, streams kept alive, soil care first
    F, A = np.load(R + "plan_focus.npy"), np.load(R + "plan_living.npy")
    w = pd.read_csv(H + "soils/worst_fields_units.csv").set_index("uid").reindex(un.index)
    soil = w.share_ha.fillna(0).values >= 0.5                                         # half of the arable land over 9 t/ha a year
    k = np.select([F, A & ~F, soil], [0, 1, 2], 3)
    f, ax = frame()
    fill(ax, k, ["#1D4F78", "#6FAEDC", "#D9A066", "#DDE3E0"])
    plt.rcParams["hatch.linewidth"] = 1.6
    un[(k == 1) & soil].dissolve().plot(ax=ax, facecolor="none", edgecolor="#D08A45", hatch="////", linewidth=0)
    print("   light blue with soil care:", int(((k == 1) & soil).sum()))
    rivers(ax)
    save(f, "plan")
if "landscape" in WHICH:
    k = pd.read_csv(R + "landscape_units.csv").set_index("uid").landscape.reindex(un.index).fillna(-1).astype(int).values
    f, ax = frame()
    fill(ax, k, ["#7FB6DB", "#EBC27F", "#B65A2A", "#C9CFB4", "#5F7F5A"])
    rivers(ax)
    save(f, "landscape")
if "rivers" in WHICH:                               # rivers over 50 km2 joined to the Danube: today, and with eleven weirs passable; two boulder ramps count as passable
    b = pd.read_csv(H + "barriers/barriers.csv")
    p = pd.read_csv(H + "barriers/priority_barriers.csv")
    p = p[p.rank_from_sea <= 11]
    o = pd.read_csv(H + "barriers/weir_old_route.csv")                       # old weirs that hold water and are seen on aerial photos
    o = o[o.holds & ((o.river == "Morava") & (o.to_outlet_km < 30) | o.river.isin(["Dlouhá řeka", "Syrovinka"]) | (o.river == "Kyjovka") & (o.to_outlet_km > 30))]
    assert len(o) == 4
    shut = o[o.river != "Morava"]
    ramp = pd.concat([o[o.river == "Morava"], b[b.name.eq("Lanžhot, boulder ramp")]])
    assert len(ramp) == 2
    r = re[re.up_area_km2 >= 50].set_index("rid")
    q = b[b.rid.isin(r.index) & ~b.fish_pass_known.astype(bool) & (b["type"] != "weir (old map)")]
    x = gpd.GeoSeries(gpd.points_from_xy(q.lon, q.lat), index=q.index, crs=4326).to_crs(re.crs)
    y = gpd.GeoSeries(gpd.points_from_xy(p.lon, p.lat), crs=4326).to_crs(re.crs)
    near = np.array([y.distance(g).min() < 700 for g in x])
    up = r.reset_index().groupby("next_rid").rid.apply(list).to_dict()

    def reach_from(blocked):
        start = r[~r.next_rid.isin(r.index)].up_area_km2.idxmax()
        seen, todo = set(), [start]
        while todo:
            a = todo.pop()
            if a in seen:
                continue
            seen.add(a)
            if a not in blocked:
                todo += up.get(a, [])
        return seen
    now, then = reach_from(set(q.rid) | set(shut.rid)), reach_from(set(q.rid[~near]) | set(shut.rid))
    f, ax = frame()
    un.plot(ax=ax, color="#ECE9E1", edgecolor=EDGE, linewidth=0.12)
    outline.boundary.plot(ax=ax, color="#8F9CA3", lw=0.9)
    rest = r[~r.index.isin(then)]
    rest.plot(ax=ax, color="#A9B4BA", lw=1.0)
    new = r[r.index.isin(then - now)]
    new.plot(ax=ax, color="#C8641E", lw=3.2)
    old = r[r.index.isin(now)]
    old.plot(ax=ax, color="#1D4F78", lw=3.2)
    ax.scatter([g.x for g in x], [g.y for g in x], s=5, color="#0E2433", lw=0, zorder=5)
    ax.scatter([g.x for g in y], [g.y for g in y], s=80, color="#F4F2EC", edgecolor="#C8641E", lw=2.4, zorder=6)
    ax.scatter(ramp.x, ramp.y, s=62, color="#1D4F78", edgecolor="#F4F2EC", lw=1.6, zorder=7)
    print("km now", round(old.geometry.length.sum() / 1e3), "new", round(new.geometry.length.sum() / 1e3), "rest", round(rest.geometry.length.sum() / 1e3), "barriers", len(q))
    save(f, "rivers")
if "cover" in WHICH:                                # every stream; bright where the plan brings small streams back
    F = np.load(R + "plan_focus.npy") | np.load(R + "plan_living.npy")
    f, ax = frame()
    foc = re.uid.isin(np.flatnonzero(F)) & (re.strahler <= 2)
    rest = re[~foc & (re.strahler <= 2)]
    rest.plot(ax=ax, color="#33566A", lw=0.35)
    re[re.strahler.between(3, 4)].plot(ax=ax, color="#4A7188", lw=0.6)
    big = re[re.strahler >= 5]
    big.plot(ax=ax, color="#7F9FB2", lw=[1.0 if s < 7 else 1.8 for s in big.strahler])
    re[foc].plot(ax=ax, color="#8CC0E4", lw=0.9)
    print("bright km", round(re[foc].geometry.length.sum() / 1e3))
    save(f, "cover")
