"""Rivers lower than the model from August to January since 2021: where does the difference sit?

    python -m voda.model.autumntest [years|wetness|rain|groundwater|neighbours|parameters|all]

Each step writes one table to data/results/tables/autumn_*.csv.
  years        measured against modelled flow by year, season and flow level, relative to 2011-2020
  groups       the same for August-December 2021-2025 by rock group and catchment size
  wetness      does the model's error in August-December follow the rain of the season? 1961-2025
  rain         the model's rain field against ERA5 and E-OBS, 2021-2025 against 2011-2020
  groundwater  boreholes and springs against the model's groundwater store, by year
  neighbours   Austrian and Czech gauges on the same river, ratio of measured flow by year
  parameters   can any model parameter produce a difference between 2021-2025 and 2011-2020?
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import params, project, validate as V
from .basin import Basin
from .floodtest import CLIM, MODEL, TAB

SEASONS = {"Aug-Dec": [8, 9, 10, 11, 12], "Feb-Jun": [2, 3, 4, 5, 6]}
REF, NOW = (2011, 2020), (2021, 2025)
PAIRS = [("ehyd_208629", "0-203-1-430000"), ("ehyd_207290", "0-203-1-480500"), ("ehyd_209171", "0-203-1-434000"),
         ("ehyd_209171", "0-203-1-435000"), ("ehyd_209601", "0-203-1-429000")]
CASES = {
    "soil non-linearity x 1.5": {"beta": 1.5}, "soil non-linearity x 0.67": {"beta": 0.67},
    "soil store x 1.3": {"smax_mult": 1.3}, "evaporation limited sooner (lp x 0.7)": {"lp": 0.7},
    "crop coefficients x 1.08": {"kc_forest": 1.08, "kc_grass": 1.08, "kc_crop": 1.08},
    "interflow x 0.5": {"k1": 0.5}, "percolation x 2": "cperc_", "fast base flow x 0.5": ("k2_", 0.5),
    "slow-store share x 1.5": ("fslow_", 1.5), "valley-floor uptake x 4": {"rip": 4.0},
}


def _pct(x):
    return 100 * (np.exp(x) - 1)


def _data(start="2006-01-01", need_now=True):
    b = Basin("2020-01-01", "2020-12-31")
    g = b.gauges.drop_duplicates("id").set_index("id")
    skip = V._artificial(b.gauges)
    obs = V.load_obs_q(start, "2025-12-31")
    sim = pd.read_parquet(project.RES / "hist_gauges_daily_actual.parquet").loc[start:]
    ok = lambda i, a, z, n: obs[i].loc[str(a):str(z)].notna().sum() >= n * 365      # noqa: E731
    ids = [i for i in obs.columns if i in g.index and i in sim and i not in skip and not str(i).startswith("ehyd")
           and ok(i, *REF, 8) and (not need_now or ok(i, *NOW, 4))]
    o = obs[ids]
    return b, g, o, sim[ids].reindex(o.index).where(o.notna().values)


def _anom(o, s, months, stat):
    """log(measured / model) of a flow statistic by year, minus its 2011-2020 mean; years x gauges."""
    k = o.index.month.isin(months)
    f = (lambda d: d.groupby(d.index.year).mean()) if stat == "mean" else (lambda d: d.groupby(d.index.year).quantile(stat))
    lr = np.log((f(o[k]) + 1e-4) / (f(s[k]) + 1e-4))
    return lr - lr.loc[REF[0]:REF[1]].mean()


def years():
    b, g, o, s = _data()
    cols = {}
    for sea, mm in SEASONS.items():
        for lab, st in (("low", 0.1), ("typical", 0.5), ("high", 0.9), ("mean", "mean")):
            cols[f"{sea} {lab}"] = _pct(_anom(o, s, mm, st).median(axis=1))
    t = pd.DataFrame(cols).round(0)
    t.index.name = "year"
    t.to_csv(TAB / "autumn_years.csv")
    print(len(o.columns), "gauges"); print(t.to_string())
    # by rock and size, August-December 2021-2025, typical flow
    a = _anom(o, s, SEASONS["Aug-Dec"], 0.5).loc[NOW[0]:NOW[1]].mean()
    geo = b.units.hgr_group.map(params.GEO_OF).map(dict(enumerate(params.GEO_GROUPS))).values[g.uid[a.index].astype(int)]
    size = pd.qcut(g.area_km2[a.index], 4, labels=["smallest quarter", "second", "third", "largest quarter"])
    r = pd.concat([_pct(a.groupby(geo).median()).rename("typical_flow_pct").to_frame().assign(gauges=a.groupby(geo).size()),
                   _pct(a.groupby(size, observed=True).median()).rename("typical_flow_pct").to_frame()
                   .assign(gauges=a.groupby(size, observed=True).size())]).round(0)
    r.index.name = "group"
    r.to_csv(TAB / "autumn_groups.csv")
    print(r.to_string())


def wetness():
    import xarray as xr
    b, g, o, s = _data("1961-01-01", need_now=False)
    keep = [i for i in o.columns if o[i].loc["1971":].notna().sum() >= 50 * 365]
    o, s = o[keep], s[keep]
    ds = xr.open_dataset(MODEL / "forcing.nc").sel(time=slice("1961", "2025"))
    t = pd.DatetimeIndex(ds.time.values)
    P = pd.Series((b.area / b.area.sum()) @ ds.P.values, index=t)
    mm = SEASONS["Aug-Dec"]
    k = o.index.month.isin(mm)
    lr = np.log((o[k].groupby(o.index.year[k]).mean() + 1e-4) / (s[k].groupby(o.index.year[k]).mean() + 1e-4))
    an = _pct((lr - lr.loc[1961:1990].mean()).median(axis=1))
    p = P[t.month.isin(mm)].groupby(t.year[t.month.isin(mm)]).sum()
    d = pd.DataFrame({"measured_to_model_pct": an, "rain_pct": 100 * (p / p.loc[1961:1990].mean() - 1)})
    h = d.loc[1961:2020]
    sl = np.polyfit(h.rain_pct, h.measured_to_model_pct, 1)
    d["expected_from_rain"] = np.polyval(sl, d.rain_pct)
    d.index.name = "year"
    d.round(1).to_csv(TAB / "autumn_wetness.csv")
    print(len(keep), "gauges | correlation 1961-2020 %.2f | slope %.2f %% per %% of rain" % (h.measured_to_model_pct.corr(h.rain_pct), sl[0]))
    print(d.loc[2011:].round(0).to_string())


def rain():
    import xarray as xr
    b = Basin("2020-01-01", "2020-12-31")
    u = b.units
    f = xr.open_dataset(MODEL / "forcing.nc").sel(time=slice("2011", "2025"))
    t = pd.DatetimeIndex(f.time.values)
    key = [t.year, t.month]
    prod = {"model": pd.DataFrame(f.P.values.T, index=t).groupby(key).sum()}
    for name, fn, var in (("era5", "era5_daily_domain.nc", "tp_sum"), ("eobs", "eobs_rr_domain.nc", "rr")):
        d = xr.open_dataset(CLIM / fn).sel(time=slice("2011", "2025"))
        i = np.abs(d.latitude.values[:, None] - u.lat.values[None, :]).argmin(0)
        j = np.abs(d.longitude.values[:, None] - u.lon.values[None, :]).argmin(0)
        prod[name] = pd.DataFrame(d[var].values[:, i, j], index=pd.DatetimeIndex(d.time.values)).groupby(key).sum()
    geo = u.hgr_group.map(params.GEO_OF).values
    rows = []
    for rname, m in [("whole basin", np.ones(len(u), bool))] + [(params.GEO_GROUPS[k], geo == k) for k in range(params.NG)]:
        w = b.area[m] / b.area[m].sum()
        row = dict(region=rname)
        for sea, mm in SEASONS.items():
            for name, D in prod.items():
                x = pd.Series(D.values[:, m] @ w, index=D.index).unstack()[mm].sum(1)
                row[f"{sea} {name}"] = 100 * (x.loc[NOW[0]:NOW[1]].mean() / x.loc[REF[0]:REF[1]].mean() - 1)
        rows.append(row)
    r = pd.DataFrame(rows).set_index("region").round(0)
    r.to_csv(TAB / "autumn_rain.csv")
    print(r.to_string())


def groundwater():
    z = np.load(project.RES.parent / "cache" / "aq_hist.npz")
    mon = pd.DatetimeIndex(z["months"]); LZ = z["lz"]
    b = Basin("2020-01-01", "2020-12-31")
    gw = pd.read_parquet(V.OBS / "gw_monthly.parquet").reindex(mon)
    st = pd.read_parquet(V.OBS / "stations_gw.parquet").set_index("id")
    st = st.loc[[c for c in gw.columns if c in st.index]]
    st["uid"] = V._locate(b, st.lon.values, st.lat.values)
    st = st[st.uid >= 0]
    base = slice("1991", "2020")

    def zs(v):
        return (v - v.loc[base].groupby(v.loc[base].index.month).mean().reindex(v.index.month).values) / v.loc[base].std()
    rows = []
    for sid, r in st.iterrows():
        o = gw[sid]
        if o.loc[base].notna().sum() < 300 or o.loc["2021":"2025"].notna().sum() < 40:
            continue
        d = (zs(o) - zs(pd.Series(LZ[r.uid], index=mon).where(o.notna()))).loc["2011":]
        sea = np.where(d.index.month >= 8, "Aug-Dec", np.where(d.index.month <= 6, "Jan-Jun", "Jul"))
        rows.append(d.groupby([d.index.year, sea]).mean().rename(sid))
    D = pd.concat(rows, axis=1)
    t = D.median(axis=1).unstack()[["Jan-Jun", "Aug-Dec"]].round(2)
    t.index.name = "year"
    t["objects"] = D.shape[1]
    t.to_csv(TAB / "autumn_groundwater.csv")
    print(t.to_string())


def neighbours():
    b = Basin("2020-01-01", "2020-12-31")
    g = b.gauges.drop_duplicates("id").set_index("id")
    obs = V.load_obs_q("2006-01-01", "2025-12-31")
    rows = []
    for a, c in PAIRS:
        o = obs[[a, c]].dropna()
        for sea, mm in SEASONS.items():
            k = o[o.index.month.isin(mm)]
            r = k.groupby(k.index.year).mean()
            r = (r[a] / r[c])
            rows.append(dict(austrian=g.name[a], czech=g.name[c], river=g.river[c], season=sea,
                             ratio_2011_2020=r.loc[2011:2020].mean(), **{str(y): r.get(y, np.nan) for y in (2021, 2022, 2023)}))
    t = pd.DataFrame(rows).round(2)
    t.to_csv(TAB / "autumn_neighbours.csv", index=False)
    print(t.to_string())


def parameters():
    b = Basin("1996-01-01", "2025-12-31")
    th0 = project.load_theta()
    _, g, o, _ = _data()
    ids = list(o.columns)
    N = params.NAMES

    def stat(th):
        s = b.gauge_series(b.run(th)).loc["2006-01-01":]
        s = s[[i for i in ids if i in s]]
        return {sea: np.log(s[s.index.month.isin(mm)].groupby(s.index.year[s.index.month.isin(mm)]).median() + 1e-4)
                for sea, mm in SEASONS.items()}
    base = stat(th0)
    rows = []
    for name, ch in CASES.items():
        if isinstance(ch, str):
            ch = (ch, 2.0)
        if isinstance(ch, tuple):
            ch = {k: ch[1] for k in N if k.startswith(ch[0])}
        th = th0.copy()
        for k, f in ch.items():
            th[N.index(k)] *= f
        st = stat(th)
        row = dict(change=name)
        for sea in SEASONS:
            d = st[sea] - base[sea]
            a, c = d.loc[REF[0]:REF[1]].mean().median(), d.loc[NOW[0]:NOW[1]].mean().median()
            row[f"{sea} 2011-2020"], row[f"{sea} 2021-2025"], row[f"{sea} difference"] = _pct(a), _pct(c), _pct(c - a)
        rows.append(row)
        print(row, flush=True)
    pd.DataFrame(rows).set_index("change").round(1).to_csv(TAB / "autumn_parameters.csv")


if __name__ == "__main__":
    todo = sys.argv[1:] or ["all"]
    steps = dict(years=years, wetness=wetness, rain=rain, groundwater=groundwater, neighbours=neighbours, parameters=parameters)
    for nm, fn in steps.items():
        if nm in todo or "all" in todo:
            print("==", nm, flush=True)
            fn()
