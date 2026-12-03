"""Compare the historical simulation with observations.

    python -m voda.model.validate

Needs `python -m voda.model.project hist` first. Writes tables to data/results/validation/:

  gauges.parquet          per gauge and period: KGE, NSE, bias, low-flow error, for the natural
                          run (no reservoirs/use) and the actual run
  natural_monthly.parquet simulated natural flow vs ČHMÚ naturalised monthly series (QNEX)
  published.parquet       simulated 1991-2020 mean flow and Q355 vs ČHMÚ published values
  groundwater.parquet     rank correlation of simulated groundwater storage with observed levels
                          (boreholes) and yields (springs), monthly anomalies
  snow.parquet            simulated vs observed snow water equivalent at climate stations
  balance.parquet         water balance by sub-basin and period
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import metrics
from .basin import Basin, load_obs_q
from .calibrate import annual_min7, lowflow_years
from .project import RES, load_theta

ROOT = Path(__file__).resolve().parents[2]
OBS = ROOT / "data/interim/obs"
OUT = RES / "validation"
PERIODS = {"cal 1981-2010": ("1981-01-01", "2010-12-31"), "val 2011-2025": ("2011-01-01", "2025-12-31"),
           "val 1962-1980": ("1962-01-01", "1980-12-31")}


ARTIFICIAL = "náhon|strouha|svod"      # gauges on mill races and diversion channels: not comparable


def _artificial(g) -> set:
    m = g.river.fillna("").str.contains(ARTIFICIAL, case=False) | g.name.fillna("").str.contains(ARTIFICIAL, case=False)
    return set(g.id[m])


def gauge_table(b: Basin) -> pd.DataFrame:
    obs = load_obs_q("1961-01-01", "2025-12-31")
    sims = {k: pd.read_parquet(RES / f"hist_gauges_daily_{k}.parquet") for k in ("natural", "actual")}
    g = b.gauges.copy()
    g["ctrl"] = b.reservoir_control()[g.uid.values]
    cal = ROOT / "data/model/calib/calib_gauges.parquet"
    calib_ids = set(pd.read_parquet(cal).id) if cal.exists() else set()
    rows = []
    skip = _artificial(g)
    for r in g.itertuples():
        if r.id not in obs or r.id not in sims["actual"] or r.id in skip:
            continue
        for pname, (a, z) in PERIODS.items():
            o = obs[r.id].loc[a:z]
            if o.notna().sum() < 5 * 365:
                continue
            row = dict(id=r.id, name=r.name, river=r.river, area_km2=r.area_km2, uid=r.uid, ctrl=r.ctrl,
                       calibrated=r.id in calib_ids, period=pname, years=o.notna().sum() / 365.25,
                       q_obs=o.mean(), q355_obs=metrics.q_exceed(o.dropna().values))
            for k, s in sims.items():
                x = s[r.id].reindex(o.index).values
                m = np.isfinite(o.values)
                ov, sv = o.values[m], x[m]
                row.update({f"kge_{k}": metrics.kge(sv, ov), f"kge_sqrt_{k}": metrics.kge(sv, ov, "sqrt"),
                            f"kge_log_{k}": metrics.kge(sv, ov, "log"), f"nse_{k}": metrics.nse(sv, ov),
                            f"bias_pct_{k}": metrics.pbias(sv, ov), f"q355_{k}": metrics.q_exceed(sv)})
            rows.append(row)
    return pd.DataFrame(rows)


def natural_monthly(b: Basin) -> pd.DataFrame:
    n = pd.read_parquet(OBS / "qnat_monthly.parquet")
    sim = pd.read_parquet(RES / "hist_gauges_daily_natural.parquet").resample("MS").mean()
    rows = []
    for sid, d in n.groupby("station", observed=True):
        if sid not in sim:
            continue
        o = d.set_index("date").QNEX.dropna()
        s = sim[sid].reindex(o.index)
        m = s.notna().values
        if m.sum() < 120:
            continue
        rows.append(dict(id=sid, months=int(m.sum()), q_nat_obs=o[m].mean(), q_nat_sim=s[m].mean(),
                         kge=metrics.kge(s[m].values, o[m].values), nse=metrics.nse(s[m].values, o[m].values),
                         bias_pct=metrics.pbias(s[m].values, o[m].values)))
    return pd.DataFrame(rows)


def published(b: Basin) -> pd.DataFrame:
    c = pd.read_parquet(OBS / "q_char.parquet")
    c = c[(c.type == "QM") & (c.period == "1991 - 2020")].set_index("id")
    out = []
    for k in ("natural", "actual"):
        s = pd.read_parquet(RES / f"hist_gauges_daily_{k}.parquet").loc["1991-01-01":"2020-12-31"]
        skip = _artificial(b.gauges)
        ids = [i for i in c.index if i in s and i not in skip]
        d = pd.DataFrame({"id": ids, "run": k, "qa_pub": c.Qa[ids].values, "q355_pub": c.Q355d[ids].values,
                          "q330_pub": c.Q330d[ids].values, "qa_sim": s[ids].mean().values,
                          "q355_sim": np.quantile(s[ids].values, 1 - 355 / 365.25, axis=0),
                          "q330_sim": np.quantile(s[ids].values, 1 - 330 / 365.25, axis=0)})
        out.append(d)
    return pd.concat(out, ignore_index=True)


def _locate(b: Basin, lon, lat):
    """Unit containing each point (nearest centroid fallback)."""
    import geopandas as gpd
    u = gpd.read_file(ROOT / "data/model/units.gpkg", engine="pyogrio")[["uid", "geometry"]]
    p = gpd.GeoDataFrame(geometry=gpd.points_from_xy(lon, lat), crs=4326).to_crs(u.crs)
    j = gpd.sjoin(p, u, how="left", predicate="within")
    j = j[~j.index.duplicated()]
    return j.uid.fillna(-1).astype(int).values


def groundwater(b: Basin, res) -> pd.DataFrame:
    f = OBS / "gw_monthly.parquet"
    if not f.exists():
        return pd.DataFrame()
    gw = pd.read_parquet(f)                       # month x object (level for boreholes, yield for springs)
    st = pd.read_parquet(OBS / "stations_gw.parquet").set_index("id")
    st = st.loc[[c for c in gw.columns if c in st.index]]
    st["uid"] = _locate(b, st.lon.values, st.lat.values)
    t = res["time"]
    ym = t.to_period("M")
    uids = np.unique(st.uid[st.uid >= 0])
    lz = pd.DataFrame(res["lz"][uids].T, index=t).groupby(ym).mean()
    lz.columns = uids
    lz.index = lz.index.to_timestamp()
    rows = []
    for sid, r in st.iterrows():
        if r.uid < 0:
            continue
        o = gw[sid].dropna()
        o = o.loc["1971-01-01":]
        if len(o) < 180:
            continue
        s = lz[r.uid].reindex(o.index)
        an = lambda x: x - x.groupby(x.index.month).transform("mean")      # noqa: E731
        m = s.notna()
        rho = pd.Series(an(o[m])).corr(pd.Series(an(s[m])), method="spearman")
        rho_raw = o[m].corr(s[m], method="spearman")
        # agreement on trend (per decade, in standard deviations)
        yrs = (o.index[m] - o.index[m][0]).days / 3652.5
        tr = lambda x: np.polyfit(yrs, (x - x.mean()) / (x.std() + 1e-9), 1)[0]      # noqa: E731
        rows.append(dict(id=sid, name=r["name"], type=r["type"], uid=r.uid, months=int(m.sum()), rho_anom=rho,
                         rho=rho_raw, trend_obs_sd_dec=tr(o[m].values), trend_sim_sd_dec=tr(s[m].values)))
    return pd.DataFrame(rows)


def snow(b: Basin, res) -> pd.DataFrame:
    f = OBS / "clim_SVH.parquet"
    if not f.exists():
        return pd.DataFrame()
    svh = pd.read_parquet(f).loc["1971-01-01":]
    st = pd.read_parquet(OBS / "stations_clim.parquet").set_index("WSI")
    st = st.loc[[c for c in svh.columns if c in st.index]]
    st["uid"] = _locate(b, st.lon.values, st.lat.values)
    t = res["time"]
    rows = []
    for sid, r in st.iterrows():
        o = svh[sid].dropna()
        if r.uid < 0 or len(o) < 60:
            continue
        s = pd.Series(res["swe"][r.uid], index=t).reindex(o.index)
        wy = o.index.year + (o.index.month >= 10)
        omax, smax = o.groupby(wy).max(), s.groupby(wy).max()
        rows.append(dict(id=sid, name=r["name"], elev=r.elev, unit_elev=b.units.elev[r.uid], n=len(o),
                         r=o.corr(s), swe_obs_mean=o.mean(), swe_sim_mean=s.mean(),
                         r_annual_max=omax.corr(smax) if len(omax) > 5 else np.nan,
                         max_obs=omax.mean(), max_sim=smax.mean()))
    return pd.DataFrame(rows)


def balance(b: Basin) -> pd.DataFrame:
    u = pd.read_parquet(RES / "runs/hist_actual/units.parquet").set_index("uid")
    un = b.units
    rows = []
    groups = {"whole domain": np.ones(b.n, bool), "Dyje": (un.subbasin == "Dyje").values,
              "Morava (above Dyje)": un.subbasin.isin(["Morava", "Morava_dolni"]).values,
              "Váh tributaries": (un.subbasin == "Váh").values}
    for gname, m in groups.items():
        w = b.area[m] / b.area[m].sum()
        for p in ("1961-1990", "1991-2020", "2011-2025"):
            if f"{p}:p_mm" not in u:
                continue
            v = {k: float((u[f"{p}:{k}"].values[m] * w).sum()) for k in ("p_mm", "pet_mm", "aet_mm", "runoff_mm", "recharge_mm", "t")}
            v["et_share_pct"] = 100 * v["aet_mm"] / v["p_mm"]
            v["runoff_coef_pct"] = 100 * v["runoff_mm"] / v["p_mm"]
            rows.append(dict(area=gname, period=p, area_km2=float(b.area[m].sum()), **v))
    return pd.DataFrame(rows)


def change(b: Basin) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Does the model reproduce the observed long-term change?

    Returns (per gauge with a long record: observed and simulated change of mean flow and Q355
    between 1961-1990 and 2011-2025, on the days with observations;
    per 5-year block: median over near-natural gauges of simulated/observed mean flow and
    lowest 7-day flow)."""
    obs = load_obs_q("1961-01-01", "2025-12-31")
    sims = {k: pd.read_parquet(RES / f"hist_gauges_daily_{k}.parquet").loc["1961-01-01":] for k in ("natural", "actual")}
    g = b.gauges.drop_duplicates("id").set_index("id")
    ctrl = pd.Series(b.reservoir_control()[g.uid.values], index=g.index)
    skip = _artificial(b.gauges)
    q355 = lambda x: float(np.nanquantile(x, 1 - 355 / 365.25))      # noqa: E731
    pct = lambda z, a: 100 * (z / max(a, 1e-6) - 1)                  # noqa: E731
    rows, ids = [], []
    for i in obs.columns:
        if i not in sims["actual"] or i in skip or i not in g.index:
            continue
        o1, o2 = obs[i].loc["1961":"1990"], obs[i].loc["2011":"2025"]
        if o1.notna().sum() < 25 * 365 or o2.notna().sum() < 12 * 365:
            continue
        row = dict(id=i, name=g.name[i], river=g.river[i], area_km2=g.area_km2[i], ctrl=ctrl[i],
                   dq_obs=pct(o2.mean(), o1.mean()), dq355_obs=pct(q355(o2), q355(o1)))
        for k, s in sims.items():
            s1, s2 = s[i].loc["1961":"1990"][o1.notna().values], s[i].loc["2011":"2025"][o2.notna().values]
            row[f"dq_{k}"] = pct(s2.mean(), s1.mean())
            row[f"dq355_{k}"] = pct(q355(s2), q355(s1))
        # year-to-year behaviour of the annual minimum flow: are dry years dry enough?
        sim = sims["natural" if ctrl[i] <= 0.10 else "actual"][i].reindex(obs.index)
        ystart = np.r_[np.searchsorted(obs.index, [pd.Timestamp(f"{y}-01-01") for y in range(1961, 2026)]), len(obs.index)]
        o7 = annual_min7(obs[i].values.astype(float), ystart)
        s7 = annual_min7(sim.values.astype(float), ystart, 0)
        row["min7_r"], row["min7_sd_ratio"] = lowflow_years(s7, o7, 0.01 * float(obs[i].mean()))
        dry = o7 <= np.nanquantile(o7, 0.2)
        row["min7_dry_years_sim_over_obs"] = float(np.nanmean(s7[dry]) / max(np.nanmean(o7[dry]), 1e-6))
        rows.append(row)
        if ctrl[i] <= 0.10:
            ids.append(i)
    per_gauge = pd.DataFrame(rows)
    o = obs[ids]
    s = sims["natural"][ids].reindex(o.index).where(o.notna())
    blk = np.asarray((o.index.year // 5) * 5)
    m7 = lambda x: x.rolling(7).mean().groupby(np.asarray(x.index.year)).min()      # noqa: E731
    a, c = m7(o), m7(s)
    kb = np.asarray((a.index // 5) * 5)
    blocks = pd.DataFrame({"mean_flow_sim_over_obs": (s.groupby(blk).mean() / o.groupby(blk).mean()).median(1),
                           "min7_sim_over_obs": (c.groupby(kb).mean() / a.groupby(kb).mean()).median(1),
                           "n_gauges": o.groupby(blk).apply(lambda x: int((x.notna().mean() > 0.8).sum()))})
    blocks.index.name = "block_start"
    return per_gauge, blocks


def lowend(b: Basin) -> pd.DataFrame:
    """How often is the flow very low? Share of days below 5 % and 2 % of the gauge's observed mean
    flow, observed and simulated (natural run), near-natural gauges by catchment size and period."""
    obs = load_obs_q("1961-01-01", "2025-12-31")
    sim = pd.read_parquet(RES / "hist_gauges_daily_natural.parquet").loc["1961-01-01":]
    g = b.gauges.drop_duplicates("id").set_index("id")
    ctrl = pd.Series(b.reservoir_control()[g.uid.values], index=g.index)
    skip = _artificial(b.gauges)
    ids = [i for i in obs.columns if i in sim and i in g.index and i not in skip and ctrl[i] <= 0.10
           and obs[i].notna().sum() > 20 * 365]
    o = obs[ids]
    s = sim[ids].reindex(o.index).where(o.notna())
    qm, area = o.mean(), g.area_km2.reindex(ids)
    rows = []
    for lab, (lo, hi) in {"under 150 km2": (0, 150), "150 km2 and more": (150, 1e9)}.items():
        c = area.index[(area >= lo) & (area < hi)]
        for a, z in (("1961", "1990"), ("1991", "2020"), ("2015", "2019")):
            oo, ss = o.loc[a:z, c], s.loc[a:z, c]
            n = oo.notna().sum().sum()
            rows.append(dict(size=lab, gauges=len(c), period=f"{a}-{z}",
                             **{f"{k}_below_{int(t * 100)}pct": 100 * float((x < t * qm[c]).sum().sum()) / n
                                for t in (0.05, 0.02) for k, x in (("obs", oo), ("sim", ss))}))
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    b = Basin("1960-01-01", "2025-12-31")
    g = gauge_table(b)
    g.to_parquet(OUT / "gauges.parquet")
    natural_monthly(b).to_parquet(OUT / "natural_monthly.parquet")
    published(b).to_parquet(OUT / "published.parquet")
    balance(b).to_parquet(OUT / "balance.parquet")
    cg, cb = change(b)
    cg.to_parquet(OUT / "change_gauges.parquet")
    cb.to_parquet(OUT / "change_blocks.parquet")
    le = lowend(b)
    le.to_parquet(OUT / "lowend.parquet")
    theta = load_theta()
    warm = b.run(theta, tslice=slice(0, 3653))["state"]
    res = b.run(theta, outputs=("runoff", "lz", "swe"), state=warm)
    gw = groundwater(b, res)
    if len(gw):
        gw.to_parquet(OUT / "groundwater.parquet")
    sn = snow(b, res)
    if len(sn):
        sn.to_parquet(OUT / "snow.parquet")
    pd.set_option("display.width", 200)
    for p in PERIODS:
        d = g[g.period == p]
        print(p, "n", len(d), "| median KGE natural %.3f actual %.3f | calibrated %.3f, other %.3f | median |bias| %.1f %%" % (
            d.kge_natural.median(), d.kge_actual.median(), d[d.calibrated].kge_actual.median(),
            d[~d.calibrated].kge_actual.median(), d.bias_pct_actual.abs().median()))
    if len(gw):
        print("groundwater: median rank correlation of anomalies", gw.groupby("type").rho_anom.median().round(2).to_dict())
    if len(sn):
        print("snow: median r", sn.r.median().round(2), "annual max r", sn.r_annual_max.median().round(2))
    print(balance(b).round(1).to_string())
    print("change 1961-1990 -> 2011-2025 at", len(cg), "long-record gauges (median): mean flow obs %.0f %%, sim %.0f %% | Q355 obs %.0f %%, sim %.0f %%" % (
        cg.dq_obs.median(), cg.dq_actual.median(), cg.dq355_obs.median(), cg.dq355_actual.median()))
    print(cb.round(2).to_string())
    print("annual minimum flow, year to year (median over gauges): r %.2f, sd ratio %.2f, sim/obs in the driest fifth of years %.2f" % (
        cg.min7_r.median(), cg.min7_sd_ratio.median(), cg.min7_dry_years_sim_over_obs.median()))
    print(le.round(1).to_string())


if __name__ == "__main__":
    main()
