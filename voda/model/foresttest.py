"""Do the bark-beetle clear-cuts of 2018-2023 show in the gauges?

Forest loss per unit and year from the satellite record (Hansen GFC, data/veg/forest_gfc_1km.nc), summed
upstream of every gauge, against the change of measured relative to modelled flow from 2003-2017 to 2019-2025.

    python -m voda.model.foresttest
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from . import project, validate as V
from .basin import Basin

VEG = project.RES.parent / "veg"
TAB = project.RES / "tables"
BEFORE, AFTER, LOSS = ("2003", "2017"), ("2019", "2025"), (2018, 2023)
PERIODS = {"1991-2002": ("1991", "2002"), "2003-2017": ("2003", "2017"), "2011-2025": ("2011", "2025"), "2019-2025": ("2019", "2025")}


def loss_units(b) -> pd.DataFrame:
    """Share of each unit's area that lost its tree cover, by year 2001-2025 (uid x year, in %)."""
    f = VEG / "forest" / "gfc_loss_units.parquet"
    if f.exists():
        return pd.read_parquet(f)
    import geopandas as gpd
    import xarray as xr
    from rasterio import features
    from rasterio.transform import from_origin
    d = xr.open_dataset(VEG / "forest_gfc_1km.nc")
    lat, lon = d.lat.values, d.lon.values
    dx, dy = abs(lon[1] - lon[0]), abs(lat[1] - lat[0])
    tr = from_origin(lon.min() - dx / 2, lat.max() + dy / 2, dx, dy)
    u = gpd.read_file(project.RES.parent / "model" / "units.gpkg")[["uid", "geometry"]].to_crs(4326)
    zone = features.rasterize(((g, int(i) + 1) for g, i in zip(u.geometry, u.uid)), out_shape=(len(lat), len(lon)),
                              transform=tr, fill=0, all_touched=False, dtype="int32").ravel()
    L = d.loss_area_frac.values.reshape(len(d.time), -1)
    cnt = np.bincount(zone, minlength=b.n + 1)[1:]
    out = np.stack([np.bincount(zone, weights=np.nan_to_num(L[t]), minlength=b.n + 1)[1:] for t in range(len(L))], 1)
    out = 100 * out / np.maximum(cnt, 1)[:, None]
    small = cnt < 2                                   # units smaller than a grid cell: the value of the cell at the centroid
    if small.any():
        c = u.set_index("uid").geometry.representative_point().reindex(np.arange(b.n))
        iy = np.clip(np.round((lat.max() - c.y.values) / dy).astype(int), 0, len(lat) - 1)
        ix = np.clip(np.round((c.x.values - lon.min()) / dx).astype(int), 0, len(lon) - 1)
        cell = 100 * np.nan_to_num(d.loss_area_frac.values[:, iy, ix]).T
        out[small] = cell[small]
    t = pd.DataFrame(out, columns=[str(y) for y in d.year.values])
    t.insert(0, "uid", np.arange(b.n))
    t.to_parquet(f, index=False)
    return t


def upstream(b, v):
    acc = v.astype(float).copy()
    for u in b.order:
        if b.down[u] >= 0:
            acc[b.down[u]] += acc[u]
    return acc


def _partial(t, y, x, ctrl):
    """Rank correlation of x and y after removing the ranks of the control columns."""
    from scipy.stats import rankdata
    Z = np.column_stack([np.ones(len(t))] + [rankdata(t[c]) for c in ctrl])
    res = lambda v: rankdata(v) - Z @ np.linalg.lstsq(Z, rankdata(v), rcond=None)[0]      # noqa: E731
    return spearmanr(res(t[x]), res(t[y]))


def simulate(b) -> pd.DataFrame:
    theta = project.load_theta()
    warm = b.run(theta, tslice=slice(0, 3653))["state"]
    nat = b.run(theta, outputs=project.OUTPUTS, state=warm)
    h = project.present_system(b, history=True)
    return b.gauge_series(b.run(theta, human=project._routing(h), outputs=project.OUTPUTS, generated=nat)).loc["1961-01-01":]


def main():
    b = Basin("1960-01-01", "2025-12-31")
    sim = simulate(b)
    L = loss_units(b).set_index("uid")
    A = upstream(b, b.area)
    up = lambda v: upstream(b, v * b.area) / A      # noqa: E731
    cols = lambda a, z: [str(y) for y in range(a, z + 1)]      # noqa: E731
    cut = up(L[cols(*LOSS)].sum(axis=1).values)                 # % of the catchment that lost tree cover 2018-2023
    forest, elev = 100 * up(b.units.f_forest.values), up(b.units.elev.values)
    print(f"basin: {np.average(L[cols(*LOSS)].sum(axis=1), weights=b.area):.2f} % of the area lost tree cover in {LOSS[0]}-{LOSS[1]}; "
          f"{np.average(L[cols(2003, 2017)].sum(axis=1), weights=b.area) / 15:.3f} % a year in 2003-2017")
    obs = V.load_obs_q("1961-01-01", "2025-12-31")
    g = b.gauges.drop_duplicates("id").set_index("id")
    ids = [i for i in obs.columns if i in sim and i in g.index and i not in V._artificial(b.gauges)]
    q355 = lambda x: float(np.nanquantile(x, 1 - 355 / 365.25))      # noqa: E731
    summer = lambda s: s[(s.index.month >= 6) & (s.index.month <= 9)]      # noqa: E731
    mm = lambda q, i: float(q) * 86400 * 365.25 / (g.area_km2[i] * 1e6) * 1000      # noqa: E731

    def table(p1, p2, n1, n2):
        rows = []
        for i in ids:
            o1, o2 = obs[i].loc[p1[0]:p1[1]], obs[i].loc[p2[0]:p2[1]]
            if o1.notna().sum() < n1 * 365 or o2.notna().sum() < n2 * 365:
                continue
            s1, s2 = sim[i].loc[p1[0]:p1[1]].where(o1.notna().values), sim[i].loc[p2[0]:p2[1]].where(o2.notna().values)
            u = int(g.uid[i])
            r = lambda f: 100 * ((f(o2) / max(f(o1), 1e-6)) / max(f(s2) / max(f(s1), 1e-6), 1e-6) - 1)      # noqa: E731
            rows.append(dict(id=i, name=g.name[i], river=g.river[i], area_km2=g.area_km2[i], forest_pct=forest[u], elev=elev[u],
                             cut_pct=cut[u], runoff_mm=mm(o1.mean(), i), mean_vs_model=r(lambda x: x.mean()),
                             summer_vs_model=r(lambda x: summer(x).mean()), q355_vs_model=r(q355)))
        return pd.DataFrame(rows)

    # 1. the clear-cuts, and the same comparison in earlier periods when nothing was cut (placebo)
    out = []
    for name, p1, p2, n1, n2 in (("2003-2017 to 2019-2025", BEFORE, AFTER, 12, 6),
                                 ("placebo: 1991-2004 to 2005-2017", ("1991", "2004"), ("2005", "2017"), 11, 10),
                                 ("placebo: 1981-1995 to 1996-2010", ("1981", "1995"), ("1996", "2010"), 12, 12)):
        t = table(p1, p2, n1, n2)
        if p1 == BEFORE:
            t.round(3).to_csv(TAB / "forest_cut_gauges.csv", index=False)
            print("cut % of catchment, quartile medians:", t.groupby(pd.qcut(t.cut_pct, 4, labels=False)).cut_pct.median().round(1).tolist())
        for y in ("mean_vs_model", "summer_vs_model", "q355_vs_model"):
            (rho, p), (rc, pc) = spearmanr(t.cut_pct, t[y]), _partial(t, y, "cut_pct", ["elev", "runoff_mm", "forest_pct"])
            X = np.column_stack([np.ones(len(t)), t.cut_pct, t.elev / 100, t.forest_pct / 10])
            sl = np.linalg.lstsq(X, t[y].clip(-80, 80), rcond=None)[0][1]
            med = t.groupby(pd.qcut(t.cut_pct, 4, labels=False))[y].median()
            out.append(dict(periods=name, n=len(t), measure=y, rho=rho, p=p, rho_controlled=rc, p_controlled=pc, pct_per_pct_cut=sl,
                            **{f"quartile_{int(q) + 1}": v for q, v in med.items()}))
    s = pd.DataFrame(out)
    s.round(3).to_csv(TAB / "forest_cut_test.csv", index=False)
    print(s.round(2).to_string(index=False))

    # 2. when did the gap open, and does it follow forest share? change of mean flow against 1961-1990, measured minus model
    rows = []
    for i in ids:
        a = obs[i].loc["1961":"1990"]
        if a.notna().sum() < 25 * 365:
            continue
        sa, u = sim[i].loc["1961":"1990"].where(a.notna().values), int(g.uid[i])
        row = dict(id=i, forest_pct=forest[u], cut_pct=cut[u], elev=elev[u], runoff_mm=mm(a.mean(), i))
        for nm, (y0, y1) in PERIODS.items():
            z = obs[i].loc[y0:y1]
            if z.notna().sum() >= 0.8 * len(z):
                sz = sim[i].loc[y0:y1].where(z.notna().values)
                row[nm] = 100 * (z.mean() / a.mean() - 1) - 100 * (sz.mean() / sa.mean() - 1)
        rows.append(row)
    t = pd.DataFrame(rows)
    t.round(3).to_csv(TAB / "forest_gap_gauges.csv", index=False)
    out = []
    for nm in PERIODS:
        d = t.dropna(subset=[nm])
        gmm = d[nm] / 100 * d.runoff_mm
        ter = pd.qcut(d.forest_pct, 3, labels=False)
        c = np.linalg.lstsq(np.column_stack([np.ones(len(d)), d.cut_pct, d.forest_pct / 10]), d[nm].clip(-60, 60), rcond=None)[0]
        out.append(dict(period=nm, n=len(d), gap_points=d[nm].median(), gap_mm=gmm.median(),
                        rho_forest=spearmanr(d.forest_pct, d[nm])[0], rho_cut=spearmanr(d.cut_pct, d[nm])[0], p_cut=spearmanr(d.cut_pct, d[nm])[1],
                        rho_mm_runoff=spearmanr(d.runoff_mm, gmm)[0], points_per_pct_cut=c[1], points_per_10pct_forest=c[2],
                        **{f"points_forest_third_{k + 1}": d[nm][ter == k].median() for k in range(3)},
                        **{f"mm_forest_third_{k + 1}": gmm[ter == k].median() for k in range(3)}))
    s = pd.DataFrame(out)
    s.round(3).to_csv(TAB / "forest_gap_periods.csv", index=False)
    print(s.round(2).T.to_string())


if __name__ == "__main__":
    main()
