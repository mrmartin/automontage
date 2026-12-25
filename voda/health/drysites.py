"""Field check of the dry-day model: places where streams stopped flowing (2000-2023), read off the map in the EKOSVÝST report.

python -m voda.health.drysites read      # map image -> data/health/drying/sites.csv (S-JTSK, about 0.4 km a pixel)
python -m voda.health.drysites test      # do the model's dry days tell these places from other streams?
python -m voda.health.drysites statemap  # the same question for all small streams, against the streams the state map draws as intermittent
python -m voda.health.drysites larger    # what do the places on streams of 3-300 km2 share, which the model does not let fall dry?

Source: VÚV TGM and Masaryk University, project SS06010258, final report 2026, figure 2 (546 places in Czechia) and tables 8 and 9
(water bodies that dry repeatedly). The points are read from the picture: the position error is about one pixel plus the drawing.
"""
from __future__ import annotations

import sys

import geopandas as gpd
import numpy as np
import pandas as pd
from PIL import Image
from scipy import ndimage, optimize

from voda.model import project

ROOT = project.ROOT
OUT = ROOT / "data/health/drying"
IMG = ROOT / "data/raw/evidence/heis_ekosvyst/figure2.jpg"
LEGEND = (1040, 0, 1280, 145)            # x0, y0, x1, y1 of the legend box in the picture
REPEATED = {"DYJ_0220": 1, "MOV_0420": 1, "MOV_1360": 1, "DYJ_0770": 1, "DYJ_1070": 1, "MOV_1150": 1, "DYJ_0240": 1, "DYJ_0600": 1, "MOV_1410": 1, "MOV_1400": 1,
            "DYJ_1090": 2, "DYJ_0610": 2, "DYJ_0460": 2, "DYJ_1150": 2, "DYJ_1030": 2, "DYJ_1210": 2, "MOV_0480": 2, "DYJ_1050": 2, "MOV_1250": 2, "MOV_0930": 2}


def spots(mask, lo, hi):
    """Centres of the round marks in a colour mask; marks that touch are split by their distance to the edge."""
    m = ndimage.binary_opening(mask, iterations=1)
    d = ndimage.gaussian_filter(ndimage.distance_transform_edt(m), 0.8)
    top = (d == ndimage.maximum_filter(d, size=7)) & (d > 1.5)
    lab, n = ndimage.label(top, np.ones((3, 3)))
    return np.array(ndimage.center_of_mass(top, lab, range(1, n + 1)))[:, ::-1]


def read():
    a = np.asarray(Image.open(IMG).convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    x0, y0, x1, y1 = LEGEND
    keep = np.ones(r.shape, bool)
    keep[y0:y1, x0:x1] = False
    yellow, red = (r > 200) & (g > 190) & (b < 130) & keep, (r > 170) & (g < 70) & (b < 80) & keep
    blue = (b > 170) & (r < 110) & (g < 170) & keep
    py, pr = spots(yellow, 0, 0), spots(red, 0, 0)
    print("picture", r.shape, "yellow", len(py), "red", len(pr), "blue pixels", int(blue.sum()))
    # place the picture on the ground: the rivers we know must lie on blue pixels
    rv = gpd.read_file(ROOT / "data/model/reaches.gpkg")
    rv = rv[(rv.up_area_km2 > 60) & (rv.source == "dibavod")].to_crs(5514)
    pts = np.concatenate([np.array([ln.interpolate(s).coords[0][:2] for s in np.arange(0, ln.length, 400)]) for ln in rv.geometry.explode(index_parts=False)])
    dist = ndimage.distance_transform_edt(~blue)

    def cost(p, cap=6.0):
        s, th, tx, ty = p
        c, si = np.cos(th), np.sin(th)
        x = s * (c * pts[:, 0] - si * pts[:, 1]) + tx
        y = -s * (si * pts[:, 0] + c * pts[:, 1]) + ty
        return np.minimum(ndimage.map_coordinates(dist, [y, x], order=1, mode="constant", cval=50), cap).mean()

    # first guess from the outline: Czechia is 905000-431000 W-E and 935000-1229000 N-S in S-JTSK
    col, row = np.where((a.max(2) < 140).any(0))[0], None
    border = (abs(r - g) < 14) & (abs(g - b) < 14) & (r < 150) & (r > 70) & keep
    border[:6], border[-6:], border[:, :6], border[:, -6:] = 0, 0, 0, 0
    ys, xs = np.where(ndimage.binary_opening(border, np.ones((2, 2))))
    s0 = (np.quantile(xs, .9995) - np.quantile(xs, .0005)) / (905000 - 431000)
    best = None
    for s in s0 * np.linspace(0.94, 1.06, 7):
        for dx in np.linspace(-40, 40, 9):
            for dy in np.linspace(-40, 40, 9):
                p = np.array([s, 0.0, np.quantile(xs, .9995) + 431000 * s + dx, np.quantile(ys, .9995) - 1229000 * s + dy])
                c = cost(p, 25.0)
                if best is None or c < best[0]:
                    best = (c, p)
    p = best[1]
    for cap in (25.0, 12.0, 6.0):
        o = optimize.minimize(lambda q: cost([q[0] * p[0], q[1] / 100, q[2] + p[2] + 0, q[3] + p[3]], cap), [1, p[1] * 100, 0, 0], method="Nelder-Mead",
                              options=dict(initial_simplex=np.array([[1, p[1] * 100, 0, 0], [1.01, p[1] * 100, 0, 0], [1, p[1] * 100 + 1, 0, 0], [1, p[1] * 100, 8, 0], [1, p[1] * 100, 0, 8]]), maxiter=4000, xatol=1e-6, fatol=1e-7))
        p = np.array([o.x[0] * p[0], o.x[1] / 100, o.x[2] + p[2], o.x[3] + p[3]])
        print("cap", cap, "mean distance to blue, pixels", round(o.fun, 2), "pixel km", round(1 / p[0] / 1000, 3), "turn deg", round(np.degrees(p[1]), 2))
    s, th, tx, ty = p
    c, si = np.cos(th), np.sin(th)

    def ground(q):
        u, v = (q[:, 0] - tx) / s, -(q[:, 1] - ty) / s
        return np.c_[c * u + si * v, -si * u + c * v]

    d = pd.concat([pd.DataFrame(ground(q), columns=["x", "y"]).assign(px=q[:, 0], py=q[:, 1], main_stem=k) for q, k in ((py, 0), (pr, 1))])
    un = gpd.read_file(ROOT / "data/model/units.gpkg").to_crs(5514)
    j = gpd.sjoin(gpd.GeoDataFrame(d.reset_index(drop=True), geometry=gpd.points_from_xy(d.x, d.y), crs=5514), un[["uid", "geometry"]], how="left")
    j = j[~j.index.duplicated()]
    OUT.mkdir(exist_ok=True)
    print("places in the basin", int(j.uid.notna().sum()), "of", len(j))
    j[j.uid.notna()].drop(columns=["geometry", "index_right"]).round(1).astype(dict(uid=int)).to_csv(OUT / "sites.csv", index=False)


def auc(a, b):
    from scipy.stats import rankdata
    a, b = np.asarray(a, float), np.asarray(b, float)
    r = rankdata(np.r_[a, b])
    return (r[:len(a)].sum() - len(a) * (len(a) + 1) / 2) / len(a) / len(b)


def test():
    """Three comparisons, each with the model's dry days 2011-2025 of the catchment's small streams (or of the reach itself):
    (1) places seen dry against all small streams of the Czech part, (2) against stream sites where water was sampled, both with similar
    catchment size, (3) water bodies named as drying repeatedly against all other river bodies."""
    re = pd.read_parquet(ROOT / "data/model/reaches.parquet").set_index("rid")
    dry = pd.read_parquet(project.RES / "health/full_today_reaches.parquet").dry_base.reindex(re.index)
    un = pd.read_parquet(ROOT / "data/model/units.parquet").set_index("uid")
    small = re.strahler <= 2
    km = re.length_m / 1000
    ud = ((km * dry)[small].groupby(re.uid[small]).sum() / km[small].groupby(re.uid[small]).sum())
    cz = un.index[un.foreign_frac < 0.5]
    d = pd.read_csv(OUT / "sites.csv")
    d = d[d.uid.isin(cz)]
    g = gpd.read_file(ROOT / "data/model/reaches.gpkg", columns=["rid", "geometry"]).to_crs(5514).set_index("rid").geometry
    g = g[re.reindex(g.index).source == "dibavod"]
    # the reach a mark belongs to: the largest stream within 700 m for a main-stem place, else the nearest
    t = g.sindex
    rid = []
    for x, y, k in zip(d.x, d.y, d.main_stem):
        p = gpd.points_from_xy([x], [y])[0]
        i = t.query(p.buffer(700 if k else 500), predicate="intersects")
        if len(i) == 0:
            rid.append(-1)
            continue
        c = g.index[i]
        rid.append(int(c[np.argmax(re.up_area_km2[c])] if k else c[np.argmin(g.loc[c].distance(p).values)]))
    d["rid"] = rid
    d["up_km2"], d["model_reach"], d["model_unit"] = re.up_area_km2.reindex(d.rid).values, dry.reindex(d.rid).values, ud.reindex(d.uid).values
    print("places in the Czech part", len(d), "median catchment km2", d.up_km2.median(), "catchments", d.uid.nunique())
    out = []
    w = km[small & re.uid.isin(cz)].groupby(re.uid).sum()
    q = pd.Series(ud.reindex(w.index)).dropna()
    w = w.reindex(q.index)
    o = q.sort_values().index
    share = w[o].cumsum() / w.sum()
    quart = pd.cut(share, [0, .25, .5, .75, 1.0001], labels=["1", "2", "3", "4"])
    n = d.uid.map(quart).value_counts().sort_index()
    lim = [float(q[quart[quart == k].index].max()) for k in ("1", "2", "3")]
    print("quarters of all small-stream km by model dry days, limits", np.round(lim), "places seen dry in each:", n.to_dict(), "median model dry days", round(d.model_unit.median()), "against", round(float(np.interp(.5, share.values, q[o].values))))
    rng = np.random.default_rng(1)
    rand = q.sample(20000, replace=True, weights=w, random_state=1).values
    u1 = d.drop_duplicates("uid")
    a = auc(u1.model_unit.dropna(), rand)
    bs = [auc(rng.choice(u1.model_unit.dropna(), len(u1)), rng.choice(rand, 5000)) for _ in range(400)]
    out.append(("places seen dry against all small streams", len(u1), a, *np.quantile(bs, [.05, .95])))
    st = pd.read_csv(ROOT / "data/health/quality/stations.csv")
    st = st[st.uid.isin(cz) & (st["last"] >= "2005") & ~st.uid.isin(d.uid) & st.area_up_km2.between(3, 300)].drop_duplicates("uid")
    lo = u1[u1.up_km2.between(3, 300)]
    sr = dry.reindex(st.rid).values
    for name, x, y in (("same, places with 3-300 km2 against sampled sites with 3-300 km2: catchment", lo.model_unit, ud.reindex(st.uid)), ("the reach itself", lo.model_reach, sr)):
        x, y = np.asarray(x, float), np.asarray(y, float)
        x, y = x[np.isfinite(x)], y[np.isfinite(y)]
        bs = [auc(rng.choice(x, len(x)), rng.choice(y, len(y))) for _ in range(1000)]
        out.append((name, len(x), auc(x, y), *np.quantile(bs, [.05, .95])))
        print(name, "n", len(x), len(y), "median model days", np.median(x).round(), np.median(y).round(), "share over 30 days", (x > 30).mean().round(2), (y > 30).mean().round(2))
    # named water bodies
    s = pd.read_csv(ROOT / "data/health/status/status_by_uid.csv")
    c = [k for k in s.columns if "wb" in k.lower()]
    b = pd.DataFrame(dict(wb=s[c[0]], uid=s.uid)).dropna()
    b["km"], b["d"] = km[small].groupby(re.uid).sum().reindex(b.uid).values, ud.reindex(b.uid).values
    b = b.dropna()
    v = (b.km * b.d).groupby(b.wb).sum() / b.km.groupby(b.wb).sum()
    k = v.index.map(REPEATED)
    x, y = v[k.notna()], v[k.isna()]
    print("named bodies found", len(x), "of", len(REPEATED), "median model days", x.median().round(), "others", y.median().round())
    print(x.round().sort_values().to_dict())
    bs = [auc(rng.choice(x, len(x)), rng.choice(y, len(y))) for _ in range(1000)]
    out.append(("water bodies named as drying repeatedly against the others", len(x), auc(x, y), *np.quantile(bs, [.05, .95])))
    # only the places that lie on small streams themselves: does the model know which of them dry?
    e = d[re.strahler.reindex(d.rid).values <= 2]
    m = e.uid.map(quart).value_counts()
    own = {f"small{k}": int(m.get(str(k), 0)) for k in (1, 2, 3, 4)}
    x = e.model_unit.dropna().values
    bs = [auc(rng.choice(x, len(x)), rng.choice(rand, 5000)) for _ in range(1000)]
    out.append(("places on small streams against all small streams", len(x), auc(x, rand), *np.quantile(bs, [.05, .95])))
    print("on small streams", own)
    out = pd.DataFrame(out, columns=["comparison", "n", "auc", "auc_05", "auc_95"]).round(3)
    print(out.to_string())
    out.to_csv(OUT / "test.csv", index=False)
    d.round(2).to_csv(OUT / "sites_model.csv", index=False)
    pd.Series(dict(quarter1=int(n.get("1", 0)), quarter2=int(n.get("2", 0)), quarter3=int(n.get("3", 0)), quarter4=int(n.get("4", 0)), limit1=lim[0], limit2=lim[1], limit3=lim[2], n=len(d), **own)).to_json(OUT / "test.json")


BINS = [3, 6, 12, 25, 60, 300]           # km2 of catchment: places are compared with streams of the same size
CAUSES = {"elev": "mean height of the catchment, m", "crop": "arable land, %", "forest": "forest, %", "built": "built-up, %", "sand": "sand in the soil, %", "pond_pct": "ponds, % of the catchment",
          "pond_1km": "pond of 1 ha or more within 1 km upstream, % of places", "wells": "drilled wells per km2", "quat": "gravel aquifer, % of the catchment", "straight": "straightened, % of places",
          "tree": "bank with trees within 20 m, %", "model_dry": "dry days a year in the model"}


def larger(draws=300):
    """Places seen dry on streams of 3-300 km2 against all Czech streams of the same size (by length): one property at a time (AUC), then
    several together (conditional logistic in five size classes; odds for one standard deviation more, 90 % range from resampled places)."""
    from scipy.optimize import minimize
    re = pd.read_parquet(ROOT / "data/model/reaches.parquet").set_index("rid")
    un = pd.read_parquet(ROOT / "data/model/units.parquet").set_index("uid")
    ua = pd.read_parquet(ROOT / "data/model/unit_attrs.parquet").set_index("uid")
    ra = pd.read_parquet(ROOT / "data/model/reach_attrs.parquet").set_index("rid").reindex(re.index)
    ch = pd.read_parquet(ROOT / "data/health/channels/reach_channels.parquet").set_index("rid").reindex(re.index)
    b = pd.read_csv(ROOT / "data/health/barriers/uid_table.csv").set_index("uid")
    w = pd.read_parquet(ROOT / "data/human/wells/wells_units.parquet")
    w = w[w.cls == "water_well"].groupby("uid")["count"].sum()
    a = re.local_area_km2.fillna(0)
    part = (a / a.groupby(re.uid).transform("sum").replace(0, np.nan)).fillna(0)
    of = lambda q: q.reindex(re.uid).fillna(0).values  # noqa: E731
    v = pd.DataFrame(dict(A=a, forest=100 * ra.f_forest.fillna(0) * a, crop=100 * (ra.f_crop + ra.f_crop_drained).fillna(0) * a, built=100 * ra.f_builtup.fillna(0) * a, elev=ra.elev.fillna(0) * a, wells=of(w) * part,
                          pond_pct=of(b.pond_ha) * part, quat=100 * of(un.quat_km2) * part, sand=of(ua.sand) * a))
    ids = pd.Series(np.arange(len(re)), index=re.index)
    nx = ids.reindex(re.next_rid).fillna(-1).values.astype(int)
    left = np.bincount(nx[nx >= 0], minlength=len(re))
    m, km = v.values.copy(), re.length_m.values / 1000
    pond, far = re.in_pond.values & (re.pond_area_ha.fillna(0).values >= 1), np.full(len(re), 99.0)
    todo = list(np.flatnonzero(left == 0))
    while todo:                                                                            # sums over the whole catchment, from the springs down
        i = todo.pop()
        far[i] = 0 if pond[i] else far[i]
        j = nx[i]
        if j >= 0:
            m[j] += m[i]
            far[j] = min(far[j], far[i] + km[j])
            left[j] -= 1
            if left[j] == 0:
                todo.append(j)
    x = pd.DataFrame(m, index=re.index, columns=v.columns)
    x = x.div(x.A, axis=0)
    x["pond_1km"], x["straight"], x["tree"] = 100.0 * (far <= 1), 100 * ch.straightened.astype(float), 100 * ch.tree_share_20m_cal
    x["model_dry"] = pd.read_parquet(project.RES / "health/full_today_reaches.parquet").dry_base.reindex(re.index)
    size = pd.Series(pd.cut(re.up_area_km2, BINS).cat.codes, index=re.index)
    d = pd.read_csv(OUT / "sites_model.csv")
    d = d[d.up_km2.between(BINS[0], BINS[-1]) & (d.rid >= 0)]
    c, gc = x.loc[d.rid].reset_index(drop=True), size.loc[d.rid].values
    keep = (un.foreign_frac.reindex(re.uid).values < 0.5) & (size >= 0).values & (re.source == "dibavod").values & x[["tree", "straight"]].notna().all(axis=1).values
    r, gr, kr = x[keep], size[keep].values, km[keep]
    share = np.bincount(gc[gc >= 0], minlength=5) / (gc >= 0).sum()
    wr = kr * share[gr] / np.bincount(gr, weights=kr, minlength=5)[gr]
    rng = np.random.default_rng(1)
    pick = rng.choice(len(r), 20000, p=wr / wr.sum())
    rows = []
    for k in CAUSES:
        y, z = c[k].dropna().values, r[k].values[pick]
        bs = [auc(rng.choice(y, len(y)), z[:4000]) for _ in range(draws)]
        rows.append((k, CAUSES[k], np.mean(y), np.mean(z), auc(y, z), *np.quantile(bs, [.05, .95])))
    o = pd.DataFrame(rows, columns=["key", "what", "seen_dry_mean", "others_mean", "auc", "auc_05", "auc_95"]).set_index("key")

    def odds(cols, cc, g):
        mu, sd = r[cols].mean(), r[cols].std()
        zc, zr = ((cc[cols] - mu) / sd).values, ((r[cols] - mu) / sd).values

        def loss(q):
            e, out = zr @ q, 0.05 * q @ q
            for k in np.unique(g):
                h = gr == k
                out -= (zc[g == k] @ q).sum() - (g == k).sum() * np.log(np.average(np.exp(e[h]), weights=kr[h]))
            return out
        return np.exp(minimize(loss, np.zeros(len(cols)), method="BFGS").x)

    good = c[["tree", "straight"]].notna().all(axis=1).values & (gc >= 0)
    c, gc = c[good].reset_index(drop=True), gc[good]
    cols = ["elev", "crop", "sand", "tree", "straight", "pond_pct", "wells", "quat"]
    q = odds(cols, c, gc)
    bs = np.array([odds(cols, c.iloc[i], gc[i]) for i in (rng.choice(len(c), len(c)) for _ in range(draws))])
    o["odds_together"], o["odds_05"], o["odds_95"], o["one_sd"] = (pd.Series(u, index=cols) for u in (q, *np.quantile(bs, [.05, .95], axis=0), r[cols].std().values))
    print("places", len(c))
    print(o.round(2).to_string())
    o.round(3).to_csv(OUT / "larger_streams.csv")


def statemap(draws=300):
    """Small streams (order 1-2) drawn as intermittent on the state map (ZABAGED) against the model's dry days -> statemap_test.json.

    The map is a field judgement of the map makers, not a measurement, and the model never saw it. AUC: how often the model
    has more dry days on the intermittent one of two streams, weighted by length; range from drawing whole catchments again."""
    import json

    from sklearn.metrics import roc_auc_score as auc
    f = pd.read_parquet(ROOT / "data/health/barriers/reach_map_flags.parquet").set_index("rid")
    f["dry"] = pd.read_parquet(ROOT / "data/results/health/full_today_reaches.parquet").dry_base.reindex(f.index)
    s = f[(f.strahler <= 2) & (f.length_m > 200)].dropna(subset=["dry"]).copy()
    s["i"], s["km"] = s.map_intermittent > 0.5, s.length_m / 1000
    rng = np.random.default_rng(0)
    by = {k: v for k, v in s.groupby("uid")}
    ids = np.array(list(by))
    bs = [auc(q.i, q.dry, sample_weight=q.km) for q in (pd.concat([by[k] for k in rng.choice(ids, len(ids))]) for _ in range(draws))]
    o = dict(streams=len(s), km=s.km.sum(), auc=auc(s.i, s.dry, sample_weight=s.km), auc_05=np.quantile(bs, .05), auc_95=np.quantile(bs, .95),
             auc_size_only=auc(s.i, -s.up_area_km2, sample_weight=s.km))
    for lo, hi in ((0, .25), (.25, .5), (.5, 1), (1, 2), (2, 5)):
        q = s[s.up_area_km2.between(lo, hi)]
        o[f"auc_{lo}_{hi}_km2"] = auc(q.i, q.dry)
    w = [(auc(q.i, q.dry), auc(q.i, -q.up_area_km2), len(q)) for q in by.values() if q.i.sum() >= 2 and (~q.i).sum() >= 2]
    w = np.array(w)
    o["auc_inside_one_catchment"], o["auc_inside_size_only"], o["catchments_inside"] = np.average(w[:, 0], weights=w[:, 2]), np.average(w[:, 1], weights=w[:, 2]), len(w)
    g = pd.DataFrame({k: (q.km.sum(), (q.km * q.i).sum() / q.km.sum(), np.average(q.dry, weights=q.km)) for k, q in by.items()}, index=["km", "share", "dry"]).T
    g = g[g.km > 2]
    for k, v in g.groupby(pd.qcut(g.dry, 4, labels=False)).share.mean().items():
        o[f"intermittent_share_quarter{k + 1}"] = v
    for lo, hi in ((0, 30), (30, 60), (60, 120), (120, 200), (200, 366)):
        q = s[(s.dry >= lo) & (s.dry < hi)]
        o[f"intermittent_share_{lo}_{hi}_days"], o[f"km_{lo}_{hi}_days"] = (q.km * q.i).sum() / q.km.sum(), q.km.sum()
    o["intermittent_share"] = (s.km * s.i).sum() / s.km.sum()
    o = {k: round(float(v), 4) for k, v in o.items()}
    json.dump(o, open(OUT / "statemap_test.json", "w"), indent=1)
    print(json.dumps(o, indent=1))


if __name__ == "__main__":
    globals()[sys.argv[1]]()
