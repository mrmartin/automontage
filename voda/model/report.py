"""Figures and summary tables for docs/REPORT.md.

    python -m voda.model.report            # all figures that the available results allow
    python -m voda.model.report fig_valid  # one group

Figures go to docs/fig/, small tables (CSV) to data/results/tables/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "data/results"
FIG = ROOT / "docs/fig"
TAB = RES / "tables"

# palette (validated categorical order; sequential blue; diverging blue-red around grey)
C1, C2, C3, C4 = "#257de0", "#f47230", "#00b894", "#f2a600"
GREY, INK, INK2, GRID, AXIS = "#9c9c9c", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
DIV = ["#b3282a", "#dc3c3d", "#ef8f8f", "#f6c6c6", "#efefef", "#b6d5f8", "#6aabf1", "#257de0", "#0f4a96"]
KEY = ["Moravičany", "Olomouc-Nové Sady", "Dluhonice", "Kroměříž", "Strážnice", "Bílovice nad Svitavou", "Židlochovice",
       "Ivančice", "VD Znojmo", "Ladná"]


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
        "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "axes.titlesize": 10, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False,
        "lines.linewidth": 2.0, "figure.dpi": 100, "savefig.dpi": 200, "savefig.bbox": "tight",
        "figure.facecolor": "white", "axes.facecolor": "white"})
    return plt


def _save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png")
    import matplotlib.pyplot as plt
    plt.close(fig)
    print("wrote", FIG / f"{name}.png")


def _div_cmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list("div", DIV)


def _seq_cmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list("seq", SEQ)


_UNITS = None


def _units_geo():
    global _UNITS
    if _UNITS is None:
        import geopandas as gpd
        _UNITS = gpd.read_file(ROOT / "data/model/units.gpkg", engine="pyogrio")[["uid", "subbasin", "geometry"]].to_crs(3035)
        _UNITS["geometry"] = _UNITS.geometry.simplify(60)
    return _UNITS


def _map(ax, values, cmap, vmin, vmax, label, cbar=True):
    """Choropleth of a per-unit value (array indexed by uid)."""
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    u = _units_geo().copy()
    u["v"] = np.asarray(values)[u.uid.values]
    norm = Normalize(vmin, vmax)
    u.plot(column="v", ax=ax, cmap=cmap, norm=norm, linewidth=0, missing_kwds=dict(color="#f3f3f3"))
    ax.set_axis_off()
    ax.set_aspect("equal")
    if cbar:
        sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
        cb = ax.figure.colorbar(sm, ax=ax, fraction=0.035, pad=0.01, shrink=0.75)
        cb.set_label(label, color=INK2)
        cb.outline.set_visible(False)


# ---------------------------------------------------------------- validation
def fig_valid():
    plt = _plt()
    V = RES / "validation"
    g = pd.read_parquet(V / "gauges.parquet")
    TAB.mkdir(parents=True, exist_ok=True)
    # 1. split-sample test: distribution of KGE by period and gauge group (parameters fitted on 1981-2010 only)
    gs = pd.read_parquet(V / "gauges_split_sample.parquet") if (V / "gauges_split_sample.parquet").exists() else g
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.3), sharey=True)
    for ax, (p, title) in zip(axes, (("cal 1981-2010", "Fitted period 1981-2010"),
                                     ("val 2011-2025", "Unseen years 2011-2025"),
                                     ("val 1962-1980", "Unseen years 1962-1980"))):
        d = gs[gs.period == p]
        for sel, col, lab, dx in ((d.calibrated, C1, "gauges used for fitting", 8), (~d.calibrated, C2, "other gauges (below dams, short records)", -30)):
            x = np.sort(d[sel].kge_actual.clip(lower=-0.5).values)
            if len(x):
                ax.plot(x, (np.arange(len(x)) + 1) / len(x), color=col, label=lab)
                ax.plot([np.median(x)], [0.5], "o", ms=7, color=col, mec="white", mew=2)
                ax.annotate(f"{np.median(x):.2f}", (np.median(x), 0.5), xytext=(dx, -3), textcoords="offset points", color=INK)
        ax.set_title(f"{title}\n{int(d.calibrated.sum())} + {int((~d.calibrated).sum())} gauges", fontsize=9.5)
        ax.set_xlabel("KGE of daily discharge")
        ax.set_xlim(-0.5, 1)
    axes[0].set_ylabel("share of gauges below")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=2, fontsize=8, bbox_to_anchor=(0.5, -0.07))
    _save(fig, "valid_kge")
    # 2. published characteristics
    pub = pd.read_parquet(V / "published.parquet")
    pa = pub[pub.run == "actual"]
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.2))
    for ax, (o, s, t) in zip(axes, (("qa_pub", "qa_sim", "Mean flow 1991-2020"), ("q355_pub", "q355_sim", "Low flow Q355 1991-2020"))):
        m = (pa[o] > 0) & (pa[s] > 0)
        ax.loglog(pa[o][m], pa[s][m], "o", ms=4.5, color=C1, mec="white", mew=0.8, alpha=0.9)
        lim = [min(pa[o][m].min(), pa[s][m].min()) * 0.7, max(pa[o][m].max(), pa[s][m].max()) * 1.4]
        ax.plot(lim, lim, color=AXIS, lw=1)
        ax.set_xlim(lim)
        ax.set_ylim(lim)
        r = (pa[s][m] / pa[o][m])
        ax.set_title(f"{t}\nmedian ratio {r.median():.2f}; within ±30 %: {100 * ((r > 0.7) & (r < 1.3)).mean():.0f} % of {m.sum()} gauges", fontsize=9)
        ax.set_xlabel("published by ČHMÚ (m³/s)")
        ax.set_ylabel("simulated (m³/s)")
    _save(fig, "valid_published")
    # 3. hydrographs at three profiles, monthly
    from .basin import load_obs_q
    obs = load_obs_q("1961-01-01", "2025-12-31")
    sim = pd.read_parquet(RES / "hist_gauges_daily_actual.parquet")
    names = g.sort_values("area_km2", ascending=False).drop_duplicates("name").set_index("name").id
    pick = [n for n in ("Strážnice", "Ladná", "Dluhonice") if n in names.index]
    fig, axes = plt.subplots(len(pick), 1, figsize=(10.5, 2.4 * len(pick)), sharex=True)
    for ax, n in zip(np.atleast_1d(axes), pick):
        i = names[n]
        o = obs[i].resample("MS").mean().loc["1981":]
        s = sim[i].resample("MS").mean().loc["1981":]
        ax.plot(o.index, o.values, color=GREY, lw=1.6, label="observed")
        ax.plot(s.index, s.values, color=C1, lw=1.2, label="simulated")
        row = g[(g.id == i) & (g.period == "val 2011-2025")]
        k = f", KGE 2011-2025 = {row.kge_actual.iloc[0]:.2f}" if len(row) else ""
        ax.set_title(f"{n} ({g[g.id == i].river.iloc[0]}){k}")
        ax.set_ylabel("m³/s")
        ax.set_yscale("log")
    np.atleast_1d(axes)[0].legend(ncol=2, loc="upper right")
    _save(fig, "valid_hydrographs")
    # 4. map of KGE in the independent later period
    d = g[g.period == "val 2011-2025"].merge(pd.read_parquet(ROOT / "data/model/gauges.parquet")[["id", "lon", "lat"]], on="id")
    import geopandas as gpd
    pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.lon, d.lat), crs=4326).to_crs(3035)
    fig, ax = plt.subplots(figsize=(7.5, 6))
    import geopandas as gpd2
    gpd2.GeoSeries([_units_geo().geometry.buffer(150).union_all().buffer(-150)]).boundary.plot(ax=ax, color=AXIS, lw=0.9)
    sc = ax.scatter(pts.geometry.x, pts.geometry.y, c=pts.kge_actual.clip(0, 1), cmap=_seq_cmap(), vmin=0, vmax=1,
                    s=20 + 6 * np.sqrt(pts.area_km2.clip(upper=10000)) / 3, edgecolor="white", linewidth=0.8)
    cb = fig.colorbar(sc, ax=ax, fraction=0.035, pad=0.01, shrink=0.75)
    cb.set_label("KGE of daily discharge, 2011-2025", color=INK2)
    cb.outline.set_visible(False)
    ax.set_axis_off()
    ax.set_title("Model skill at gauges, 2011-2025 (dot size ~ catchment area)")
    _save(fig, "valid_map")
    # 5. long-term change: observed against simulated
    f = V / "change_gauges.parquet"
    if f.exists():
        cg, cb = pd.read_parquet(f), pd.read_parquet(V / "change_blocks.parquet")
        fig, axes = plt.subplots(1, 3, figsize=(13, 3.9), gridspec_kw=dict(width_ratios=[1, 1, 1.3], wspace=0.32))
        for ax, (o, s_, t) in zip(axes, (("dq_obs", "dq_actual", "Mean flow"), ("dq355_obs", "dq355_actual", "Low flow Q355"))):
            x, y = cg[o].clip(-90, 60), cg[s_].clip(-90, 60)
            ax.plot(x, y, "o", ms=4.5, color=C1, mec="white", mew=0.8)
            ax.plot([-90, 60], [-90, 60], color=AXIS, lw=1)
            ax.axhline(0, color=AXIS, lw=0.8)
            ax.axvline(0, color=AXIS, lw=0.8)
            ax.set_xlim(-90, 60)
            ax.set_ylim(-90, 60)
            ax.set_xlabel("observed change, %")
            ax.set_ylabel("simulated change, %")
            ax.set_title(f"{t}: change 1961-90 to 2011-25\nmedian observed {cg[o].median():+.0f} %, simulated {cg[s_].median():+.0f} %", fontsize=9)
        ax = axes[2]
        cb = cb[(cb.index >= 1960) & (cb.index <= 2020)]
        ax.plot(cb.index + 2.5, cb.mean_flow_sim_over_obs, "-o", ms=5, color=C1, mec="white", mew=1.2, label="mean flow")
        ax.plot(cb.index + 2.5, cb.min7_sim_over_obs, "-o", ms=5, color=C2, mec="white", mew=1.2, label="lowest 7-day flow of the year")
        ax.axhline(1, color=AXIS, lw=1)
        ax.set_ylabel("simulated / observed")
        ax.set_title("Simulated / observed in 5-year blocks\n(median of near-natural gauges)", fontsize=9)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, fontsize=7.5, frameon=False)
        _save(fig, "valid_change")
        cg.round(1).to_csv(TAB / "validation_change_gauges.csv", index=False)
        cb.round(3).to_csv(TAB / "validation_drift_blocks.csv")
        if (V / "lowend.parquet").exists():
            pd.read_parquet(V / "lowend.parquet").round(1).to_csv(TAB / "validation_low_end.csv", index=False)
    # tables
    summ = g.groupby(["period", "calibrated"]).agg(n=("id", "size"), kge=("kge_actual", "median"), kge_sqrt=("kge_sqrt_actual", "median"),
                                                   nse=("nse_actual", "median"), abs_bias=("bias_pct_actual", lambda x: x.abs().median()),
                                                   kge_natural=("kge_natural", "median")).round(3).reset_index()
    summ.to_csv(TAB / "validation_summary.csv", index=False)
    kg = g[g.name.isin(KEY)].pivot_table(index=["name", "river", "area_km2"], columns="period",
                                         values=["kge_actual", "bias_pct_actual"]).round(2)
    kg.to_csv(TAB / "validation_key_gauges.csv")
    print(summ.to_string())


# ---------------------------------------------------------------- history
def _roll(x, n=10):
    return x.rolling(n, center=True, min_periods=n // 2 + 1).mean()


def fig_history():
    plt = _plt()
    by = pd.read_parquet(RES / "runs/hist_actual/basin_y.parquet").loc[1961:2025]
    fig, axes = plt.subplots(1, 5, figsize=(13, 2.6))
    for ax, (c, t, col) in zip(axes, (("t", "Air temperature (°C)", C2), ("p_mm", "Precipitation (mm/yr)", C1),
                                      ("pet_mm", "Potential ET (mm/yr)", C2), ("aet_mm", "Actual ET (mm/yr)", C3),
                                      ("runoff_mm", "Runoff (mm/yr)", C1))):
        ax.plot(by.index, by[c], color=GREY, lw=1)
        ax.plot(by.index, _roll(by[c]), color=col, lw=2.2)
        a, z = by.loc[1961:1990, c].mean(), by.loc[2011:2025, c].mean()
        d = f"{z - a:+.1f} °C" if c == "t" else f"{100 * (z / a - 1):+.0f} %"
        ax.set_title(f"{t}\n2011-25 vs 1961-90: {d}", fontsize=8.5)
    fig.suptitle("Whole basin, yearly values (grey) and 10-year mean (colour)", x=0.01, ha="left", fontsize=10, fontweight="bold", y=1.08)
    _save(fig, "hist_balance")
    by.round(2).to_csv(TAB / "hist_basin_yearly.csv")
    # low flows: observed vs simulated, with and without the human system
    from .basin import load_obs_q
    obs = load_obs_q("1961-01-01", "2025-12-31")
    sa = pd.read_parquet(RES / "hist_gauges_daily_actual.parquet")
    sn = pd.read_parquet(RES / "hist_gauges_daily_natural.parquet")
    g = pd.read_parquet(ROOT / "data/model/gauges.parquet").sort_values("area_km2", ascending=False).drop_duplicates("name").set_index("name")
    pick = [n for n in ("Strážnice", "Ladná", "Olomouc-Nové Sady", "Židlochovice") if n in g.index and g.id[n] in sa]
    fig, axes = plt.subplots(1, len(pick), figsize=(3.3 * len(pick), 2.9))
    m7 = lambda x: x.rolling(7).mean().groupby(x.index.year).min()   # noqa: E731
    for ax, n in zip(np.atleast_1d(axes), pick):
        i = g.id[n]
        o = obs[i]
        cov = o.notna().groupby(o.index.year).sum()
        om = m7(o).where(cov > 350)
        ax.plot(om.index, om.values, color=INK, lw=1.4, label="observed")
        ax.plot(m7(sa[i]).loc[1961:], color=C1, lw=1.6, label="simulated, with reservoirs and water use")
        ax.plot(m7(sn[i]).loc[1961:], color=C2, lw=1.2, label="simulated, natural (no reservoirs, no use)")
        ax.set_title(f"{n} ({g.river[n]})")
        ax.set_ylabel("lowest 7-day flow of the year (m³/s)")
        ax.set_ylim(0, None)
    fig.legend(*np.atleast_1d(axes)[0].get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, -0.08))
    _save(fig, "hist_lowflow")
    # table: key profiles, with and without the human system
    ua = pd.read_parquet(RES / "runs/hist_actual/units.parquet").set_index("uid")
    un = pd.read_parquet(RES / "runs/hist_natural/units.parquet").set_index("uid")
    out_uid = int(ua.index[np.argmax(ua["1991-2020:q_mean"].values)])
    rows = []
    for n in KEY + ["outlet"]:
        if n == "outlet":
            uid, lab, riv, oid = out_uid, "Morava + Dyje (domain outlet)", "Morava", None
        elif n in g.index:
            uid, lab, riv, oid = int(g.uid[n]), n, g.river[n], g.id[n]
        else:
            continue
        for per in ("1961-1990", "1991-2020", "2011-2025"):
            r = dict(profile=lab, river=riv, period=per)
            for st in ("q_mean", "q_summer", "q355"):
                r[f"{st}_natural"] = un.loc[uid, f"{per}:{st}"]
                r[f"{st}_actual"] = ua.loc[uid, f"{per}:{st}"]
            if oid is not None and oid in obs:
                o = obs[oid].loc[per[:4]:per[5:]]
                if o.notna().sum() > 0.8 * len(o):
                    r["q_mean_observed"] = o.mean()
                    r["q355_observed"] = np.nanquantile(o, 1 - 355 / 365.25)
            rows.append(r)
    pd.DataFrame(rows).round(2).to_csv(TAB / "hist_profiles.csv", index=False)
    # map: change of Q355 and mean flow per unit, natural run (climate only)
    u = pd.read_parquet(RES / "runs/hist_natural/units.parquet").set_index("uid")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for ax, (st, t) in zip(axes, (("q_mean", "Mean flow"), ("q355", "Low flow Q355"))):
        ch = 100 * (u[f"2011-2025:{st}"] / u[f"1961-1990:{st}"].clip(lower=1e-6) - 1)
        _map(ax, ch.values, _div_cmap(), -50, 50, "change, %")
        ax.set_title(f"{t}: 2011-2025 vs 1961-1990 (simulated, climate only)", fontsize=9.5)
    _save(fig, "hist_change_map")


def fig_reaches():
    plt = _plt()
    st = pd.read_parquet(RES / "reach_stats_hist.parquet")
    re = pd.read_parquet(ROOT / "data/model/reaches.parquet").set_index("rid").join(st)
    per = ["1961-1990", "1991-2020", "2011-2025", "2015-2019"]
    rows = []
    for o in (1, 2, 3):
        d = re[re.strahler == o]
        for p in per:
            rows.append(dict(order=o, period=p, km=d.length_m.sum() / 1e3,
                             dry30_km=d.length_m[d[f"{p}:dry_days"] > 30].sum() / 1e3,
                             dry90_km=d.length_m[d[f"{p}:dry_days"] > 90].sum() / 1e3,
                             median_dry_days=d[f"{p}:dry_days"].median()))
    t = pd.DataFrame(rows)
    t["dry30_pct"] = 100 * t.dry30_km / t.km
    t["dry90_pct"] = 100 * t.dry90_km / t.km
    t.round(1).to_csv(TAB / "reach_drying.csv", index=False)
    fig, axes = plt.subplots(1, 3, figsize=(9.5, 2.9), sharey=True)
    cols = [SEQ[2], SEQ[3], SEQ[5], C2]
    for ax, o in zip(axes, (1, 2, 3)):
        d = t[t.order == o]
        bars = ax.bar(range(len(per)), d.dry30_pct, width=0.55, color=[C1, C1, C1, C2])
        for b, v in zip(bars, d.dry30_pct):
            ax.annotate(f"{v:.0f} %", (b.get_x() + b.get_width() / 2, v), xytext=(0, 3), textcoords="offset points", ha="center", color=INK)
        ax.set_xticks(range(len(per)))
        ax.set_xticklabels([f"{x[:5]}{x[7:]}" for x in per], fontsize=8)
        ax.set_title(f"Stream order {o} ({d.km.iloc[0]:,.0f} km)")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("share of stream length dry\nmore than 30 days a year (%)")
    _save(fig, "reach_drying")
    # map of change in dry days for headwater reaches
    import geopandas as gpd
    rg = gpd.read_file(ROOT / "data/model/reaches.gpkg", engine="pyogrio")[["rid", "geometry"]].to_crs(3035)
    rg = rg.merge(re[["strahler", "1961-1990:dry_days", "2011-2025:dry_days", "1991-2020:q_mean"]], left_on="rid", right_index=True)
    rg["d"] = rg["2011-2025:dry_days"] - rg["1961-1990:dry_days"]
    fig, ax = plt.subplots(figsize=(11, 8.5))
    from matplotlib.colors import LinearSegmentedColormap, Normalize
    cm = LinearSegmentedColormap.from_list("dry", ["#d9d9d9", "#f6c6c6", "#ef8f8f", "#dc3c3d", "#8f1d1f"])
    big = rg[rg.strahler >= 4]
    rg[rg.strahler < 4].plot(ax=ax, column="d", cmap=cm, norm=Normalize(0, 90), linewidth=0.25)
    big.plot(ax=ax, color=SEQ[4], linewidth=0.3 + 0.25 * (big.strahler - 3))
    sm = plt.cm.ScalarMappable(norm=Normalize(0, 90), cmap=cm)
    cb = fig.colorbar(sm, ax=ax, fraction=0.03, pad=0.01, shrink=0.6)
    cb.set_label("additional days per year without flow, 2011-2025 vs 1961-1990 (small streams)", color=INK2)
    cb.outline.set_visible(False)
    ax.set_axis_off()
    ax.set_title("Where small streams dry up more often (simulated); larger rivers in blue")
    _save(fig, "reach_drying_map")


# ---------------------------------------------------------------- future
SCEN = {"ssp245": ("SSP2-4.5 (middle path)", C1), "ssp585": ("SSP5-8.5 (high emissions)", C2)}
FPER = ["2021-2050", "2041-2070", "2071-2100"]


def _interval(ax, x, vals, col, label=None):
    lo, med, hi = np.nanpercentile(vals, [10, 50, 90])
    ax.plot([x, x], [lo, hi], color=col, lw=2, solid_capstyle="round")
    ax.plot([x], [med], "o", ms=8, color=col, mec="white", mew=2, label=label)
    return med


def fig_future():
    plt = _plt()
    by = pd.read_parquet(RES / "future_basin_yearly.parquet")
    rows = []
    for (m, sc), d in by.groupby(["model", "scenario"]):
        d = d.set_index("year")
        ref = d.loc[1981:2010].mean(numeric_only=True)
        for p in FPER:
            a, z = map(int, p.split("-"))
            x = d.loc[a:z].mean(numeric_only=True)
            rows.append(dict(model=m, scenario=sc, period=p, dT=x.t - ref.t, dP=100 * (x.p_mm / ref.p_mm - 1),
                             dPET=100 * (x.pet_mm / ref.pet_mm - 1), dAET=100 * (x.aet_mm / ref.aet_mm - 1),
                             dR=100 * (x.runoff_mm / ref.runoff_mm - 1), dRech=100 * (x.recharge_mm / ref.recharge_mm - 1)))
    ch = pd.DataFrame(rows)
    ch.round(2).to_csv(TAB / "future_basin_change_by_model.csv", index=False)
    summ = ch.groupby(["scenario", "period"]).agg(
        n=("model", "size"), **{f"{v}_{q}": (v, (lambda x, qq=qq: np.percentile(x, qq)))
                                for v in ("dT", "dP", "dPET", "dAET", "dR", "dRech") for q, qq in (("p10", 10), ("p50", 50), ("p90", 90))}).round(1)
    summ.to_csv(TAB / "future_basin_change.csv")
    fig, axes = plt.subplots(2, 2, figsize=(9.5, 6))
    axes = axes.ravel()
    for ax, (v, t) in zip(axes, (("dT", "Temperature change (°C)"), ("dP", "Precipitation change (%)"),
                                 ("dPET", "Potential ET change (%)"), ("dR", "Runoff change (%)"))):
        for j, (sc, (lab, col)) in enumerate(SCEN.items()):
            for i, p in enumerate(FPER):
                d = ch[(ch.scenario == sc) & (ch.period == p)][v]
                if len(d):
                    med = _interval(ax, i + (j - 0.5) * 0.28, d, col, lab if i == 0 else None)
                    ax.annotate(f"{med:+.1f}" if v == "dT" else f"{med:+.0f}", (i + (j - 0.5) * 0.28, med), xytext=((-7, -3) if j == 0 else (7, -3)), ha=("right" if j == 0 else "left"), textcoords="offset points", fontsize=7.5)
        ax.axhline(0, color=AXIS, lw=1)
        ax.set_xticks(range(3))
        ax.set_xticklabels(FPER)
        ax.set_xlim(-0.6, 2.6)
        ax.set_title(t)
        ax.grid(axis="x", visible=False)
    fig.legend(*axes[0].get_legend_handles_labels(), fontsize=8, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.05), frameon=False)
    fig.suptitle("Whole basin, change from 1981-2010: median of climate models (dot) and 10-90 % range (line)", x=0.01, ha="left", fontsize=10, fontweight="bold", y=1.0)
    fig.tight_layout()
    _save(fig, "future_basin")
    # profiles
    fp = pd.read_parquet(RES / "future_profiles.parquet")
    piv = fp.pivot_table(index=["model", "scenario", "name", "stat"], columns="period", values="value").reset_index()
    rows = []
    for p in FPER:
        if p in piv:
            d = piv.assign(period=p, change_pct=100 * (piv[p] / piv["1981-2010"].clip(lower=1e-6) - 1))
            rows.append(d[["model", "scenario", "name", "stat", "period", "change_pct"]])
    pc = pd.concat(rows)
    q = pc.groupby(["scenario", "period", "name", "stat"]).change_pct.quantile([0.1, 0.5, 0.9]).unstack().round(1)
    q.columns = ["p10", "p50", "p90"]
    q.to_csv(TAB / "future_profiles_change.csv")
    names = [n for n in KEY + ["Morava below the Dyje (domain outlet)"] if n in set(pc.name)]
    fig, axes = plt.subplots(1, 3, figsize=(12, 0.38 * len(names) + 1.6), sharey=True)
    for ax, (st, t) in zip(axes, (("q_mean", "Mean flow"), ("q_summer", "Summer flow (Jun-Sep)"), ("q355", "Low flow Q355"))):
        for j, (sc, (lab, col)) in enumerate(SCEN.items()):
            for i, n in enumerate(names):
                d = pc[(pc.scenario == sc) & (pc.period == "2041-2070") & (pc.name == n) & (pc.stat == st)].change_pct
                if len(d):
                    lo, med, hi = np.percentile(d, [10, 50, 90])
                    y = i + (j - 0.5) * 0.3
                    ax.plot([lo, hi], [y, y], color=col, lw=2, solid_capstyle="round")
                    ax.plot([med], [y], "o", ms=7, color=col, mec="white", mew=1.8, label=lab if i == 0 else None)
        ax.axvline(0, color=AXIS, lw=1)
        ax.set_title(t)
        ax.set_xlabel("change, %")
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(range(len(names)))
    axes[0].set_yticklabels([n.replace("Morava below the Dyje (domain outlet)", "Morava + Dyje (outlet)") for n in names])
    axes[0].invert_yaxis()
    fig.suptitle("Flow at main river profiles, 2041-2070 compared with 1981-2010: ensemble median (dot) and 10-90 % range (line)",
                 x=0.01, ha="left", fontsize=10, fontweight="bold", y=1.0)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=2, fontsize=8, bbox_to_anchor=(0.5, -0.04))
    _save(fig, "future_profiles")
    # maps
    uc = pd.read_parquet(RES / "future_units_change_pct.parquet").set_index("uid")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for ax, (c, t) in zip(axes, (("ssp245:2041-2070:q355:p50", "SSP2-4.5, 2041-2070"), ("ssp585:2071-2100:q355:p50", "SSP5-8.5, 2071-2100"))):
        if c in uc:
            _map(ax, uc[c].values, _div_cmap(), -60, 60, "change of Q355, % (ensemble median)")
            ax.set_title(f"Low flow Q355: {t} compared with 1981-2010")
    _save(fig, "future_q355_map")
    # time series of basin runoff
    fig, ax = plt.subplots(figsize=(8, 3.2))
    for sc, (lab, col) in SCEN.items():
        d = by[by.scenario == sc].pivot(index="year", columns="model", values="runoff_mm")
        ref = d.loc[1981:2010].mean()
        r = (100 * (d / ref - 1)).rolling(30, center=True, min_periods=20).mean()
        ax.fill_between(r.index, r.quantile(0.1, axis=1), r.quantile(0.9, axis=1), color=col, alpha=0.12, lw=0)
        ax.plot(r.index, r.median(axis=1), color=col, label=f"{lab}, n={d.shape[1]}")
    ho = pd.read_parquet(RES / "runs/hist_actual/basin_y.parquet").runoff_mm.loc[1961:2025]
    ro = (100 * (ho / ho.loc[1981:2010].mean() - 1)).rolling(30, center=True, min_periods=20).mean()
    ax.plot(ro.index, ro.values, color=INK, lw=2, label="observed climate (model run with measured weather)")
    ax.axhline(0, color=AXIS, lw=1)
    ax.set_ylabel("basin runoff, 30-year mean,\n% change from 1981-2010")
    ax.set_title("Basin runoff through the century: ensemble median and 10-90 % range")
    ax.legend(loc="lower left")
    _save(fig, "future_runoff_series")


# ---------------------------------------------------------------- measures
MLAB = {"nm_storage": "Nové Mlýny +35 cm", "new_reservoirs": "6 new reservoirs (LAPV)", "lapv_all": "all 28 LAPV sites",
        "rules_conserve": "conserving operating rules", "drain_block": "controlled drainage (50 %)",
        "soil_health": "soil care (+15 % water capacity)", "landcover": "10 % cropland to grass/forest",
        "ponds_wetlands": "ponds and wetlands (1 %)", "danube_2": "Danube transfer 2 m³/s", "danube_4": "Danube transfer 4 m³/s",
        "skim_mar": "high-flow skimming + recharge", "demand_minus20": "demand -20 %",
        "irrigation_growth": "irrigation +40 mil. m³", "dukovany_new": "Dukovany +60 %",
        "storage_all": "all storage measures", "landscape_all": "all landscape measures",
        "transfers_all": "all transfers", "all_improvements": "everything combined",
        "crop_less_rapeseed": "half the rapeseed to clover and alfalfa", "crop_mix_1989": "crop mix of 1989",
        "forest_mixed": "mixed forest on the beetle clearings"}
MORDER = ["nm_storage", "rules_conserve", "new_reservoirs", "lapv_all", "storage_all", "drain_block", "soil_health", "landcover",
          "ponds_wetlands", "landscape_all", "crop_less_rapeseed", "crop_mix_1989", "forest_mixed", "danube_2", "danube_4", "skim_mar", "transfers_all", "demand_minus20",
          "all_improvements", "irrigation_growth", "dukovany_new"]


def fig_measures():
    plt = _plt()
    mp = pd.read_parquet(RES / "measures_profiles.parquet")
    mp["pct"] = 100 * mp.delta / mp.base.clip(lower=1e-6)
    names = [n for n in ("Strážnice", "Ladná", "Morava below the Dyje (domain outlet)") if n in set(mp.name)]
    obs = mp[(mp.climate == "obs") & (mp.period == "1991-2020")]
    t = obs[obs.name.isin(KEY + names)].pivot_table(index=["measure", "name"], columns="stat", values=["delta", "pct"]).round(3)
    t.to_csv(TAB / "measures_observed_climate.csv")
    for st, title, fn in (("q355", "Low flow Q355", "measures_q355"), ("q_summer", "Summer flow (Jun-Sep)", "measures_summer"),
                          ("q_mean", "Mean flow", "measures_mean")):
        fig, axes = plt.subplots(1, len(names), figsize=(4.1 * len(names), 0.3 * len(MORDER) + 1.3), sharey=True)
        for ax, n in zip(np.atleast_1d(axes), names):
            d = obs[(obs.name == n) & (obs.stat == st)].set_index("measure").reindex(MORDER)
            y = np.arange(len(MORDER))
            ax.barh(y, d.delta.fillna(0), height=0.55, color=np.where(d.delta.fillna(0) >= 0, C1, "#dc3c3d"))
            span = max(d.delta.abs().max(), 1e-3)
            for yy, v, pc in zip(y, d.delta, d.pct):
                if np.isfinite(v):
                    ax.annotate(f"{v:+.2f} ({pc:+.0f} %)", (max(v, 0), yy), xytext=(4, -3), textcoords="offset points", fontsize=7, color=INK)
            ax.set_xlim(min(d.delta.min(), 0) - 0.05 * span, span * 1.55)
            ax.axvline(0, color=AXIS, lw=1)
            base = d.base.dropna().iloc[0] if d.base.notna().any() else np.nan
            ax.set_title(f"{n.replace('Morava below the Dyje (domain outlet)', 'Morava + Dyje (outlet)')}\nbaseline {base:.1f} m³/s", fontsize=9)
            ax.set_xlabel("change, m³/s")
            ax.grid(axis="y", visible=False)
        a0 = np.atleast_1d(axes)[0]
        a0.set_yticks(range(len(MORDER)))
        a0.set_yticklabels([MLAB[m] for m in MORDER])
        a0.invert_yaxis()
        fig.suptitle(f"{title}: effect of each measure under the observed climate 1991-2020", x=0.01, ha="left", fontsize=10, fontweight="bold", y=1.02)
        _save(fig, fn)
    # worst month and drought years, from monthly flows at the profiles (observed climate)
    prof = pd.read_csv(RES / "profiles.csv").set_index("name")
    base_m = pd.read_parquet(RES / "runs/obs__baseline/gauges_m.parquet")
    base_m.index = pd.PeriodIndex(base_m.index, freq="M")
    rows = []
    for d in sorted((RES / "runs").glob("obs__*")):
        ms = d.name.split("__")[1]
        if ms == "baseline":
            continue
        gm = pd.read_parquet(d / "gauges_m.parquet")
        gm.index = pd.PeriodIndex(gm.index, freq="M")
        for n in names:
            c = str(int(prof.uid[n]))
            b0, b1 = base_m[c].loc["1991":"2020"], gm[c].loc["1991":"2020"]
            dry = (b0.index.year >= 2015) & (b0.index.year <= 2019) & (b0.index.month >= 6) & (b0.index.month <= 9)
            rows.append(dict(measure=ms, profile=n, worst_month_base=b0.min(), worst_month_delta=b1.min() - b0.min(),
                             p5_month_base=b0.quantile(0.05), p5_month_delta=b1.quantile(0.05) - b0.quantile(0.05),
                             summer_2015_19_base=b0[dry].mean(), summer_2015_19_delta=b1[dry].mean() - b0[dry].mean()))
    pd.DataFrame(rows).round(2).to_csv(TAB / "measures_drought_months.csv", index=False)
    # basin water balance of each measure (mm per year, 1991-2020)
    by0 = pd.read_parquet(RES / "runs/obs__baseline/basin_y.parquet").loc[1991:2020].mean()
    rows = []
    for d in sorted((RES / "runs").glob("obs__*")):
        ms = d.name.split("__")[1]
        if ms != "baseline":
            by1 = pd.read_parquet(d / "basin_y.parquet").loc[1991:2020].mean()
            rows.append(dict(measure=ms, **{f"d_{k}": by1[k] - by0[k] for k in ("aet_mm", "runoff_mm", "recharge_mm", "base_mm")}))
    pd.DataFrame(rows).round(2).to_csv(TAB / "measures_basin_balance.csv", index=False)
    # new reservoirs: effect just below each site
    u0 = pd.read_parquet(RES / "runs/obs__baseline/units.parquet").set_index("uid")
    rows = []
    for ms in ("new_reservoirs", "lapv_all"):
        f = RES / f"runs/obs__{ms}/meta.json"
        if not f.exists():
            continue
        u1 = pd.read_parquet(RES / f"runs/obs__{ms}/units.parquet").set_index("uid")
        import re
        for note in json.loads(f.read_text()).get("notes", []):
            m = re.match(r"(.+) \(([^()]+)\): unit (\d+), catchment ([\d.]+) km2 .* Vo ([\d.]+) mil m3, mean flow ([\d.]+) m3/s, release target ([\d.]+)", note)
            if m:
                uid = int(m.group(3))
                rows.append(dict(set=ms, site=m.group(1), stream=m.group(2), catchment_km2=float(m.group(4)), volume_mil_m3=float(m.group(5)),
                                 mean_flow=float(m.group(6)), release_target=float(m.group(7)),
                                 q355_before=u0.loc[uid, "1991-2020:q355"], q355_after=u1.loc[uid, "1991-2020:q355"],
                                 q_mean_before=u0.loc[uid, "1991-2020:q_mean"], q_mean_after=u1.loc[uid, "1991-2020:q_mean"]))
    if rows:
        pd.DataFrame(rows).round(3).to_csv(TAB / "measures_new_reservoirs_local.csv", index=False)
    # future climate: does the effect hold?
    fut = mp[(mp.climate != "obs") & (mp.period == "2041-2070") & (mp.stat == "q355") & mp.name.isin(names)]
    if len(fut):
        q = fut.groupby(["measure", "name"]).delta.agg(["median", "min", "max", "count"]).round(3)
        q.to_csv(TAB / "measures_future_q355.csv")
        fig, axes = plt.subplots(1, len(names), figsize=(4.1 * len(names), 0.3 * len(MORDER) + 1.3), sharey=True)
        for ax, n in zip(np.atleast_1d(axes), names):
            for i, m in enumerate(MORDER):
                d = fut[(fut.name == n) & (fut.measure == m)].delta
                o = obs[(obs.name == n) & (obs.measure == m) & (obs.stat == "q355")].delta
                if len(o):
                    ax.plot([o.iloc[0]], [i - 0.15], "o", ms=7, color=GREY, mec="white", mew=1.8, label="observed climate 1991-2020" if i == 0 else None)
                if len(d):
                    ax.plot([d.min(), d.max()], [i + 0.15, i + 0.15], color=C2, lw=2, solid_capstyle="round")
                    ax.plot([d.median()], [i + 0.15], "o", ms=7, color=C2, mec="white", mew=1.8, label="2041-2070, range over climate models" if i == 0 else None)
            ax.axvline(0, color=AXIS, lw=1)
            ax.set_title(n.replace("Morava below the Dyje (domain outlet)", "Morava + Dyje (outlet)"), fontsize=9)
            ax.set_xlabel("change of Q355, m³/s")
            ax.grid(axis="y", visible=False)
        a0 = np.atleast_1d(axes)[0]
        a0.set_yticks(range(len(MORDER)))
        a0.set_yticklabels([MLAB[m] for m in MORDER])
        a0.invert_yaxis()
        a0.legend(fontsize=7, loc="lower right")
        _save(fig, "measures_future")
    # where landscape measures act: map of local change in Q355
    f = RES / "measures_units_obs_delta.parquet"
    if f.exists():
        du = pd.read_parquet(f).set_index("uid")
        u0 = pd.read_parquet(RES / "runs/obs__baseline/units.parquet").set_index("uid")
        fig, axes = plt.subplots(1, 2, figsize=(13, 5))
        for ax, (m, t) in zip(axes, (("landscape_all", "All landscape measures"), ("drain_block", "Controlled drainage alone"))):
            ch = 100 * du[f"{m}:q355"] / u0["1991-2020:q355"].clip(lower=1e-4)
            _map(ax, ch.values, _div_cmap(), -30, 30, "change of Q355, %")
            ax.set_title(f"{t}: change of low flow Q355, 1991-2020")
        _save(fig, "measures_landscape_map")


# ---------------------------------------------------------------- vegetation history, reservoir rules
def fig_vegetation():
    plt = _plt()
    veg = ROOT / "data/veg"
    mix = pd.read_csv(veg / "crop_mix_cz.csv", index_col=0)
    sh = 100 * mix.div(mix.sum(axis=1), axis=0)
    groups = [("winter wheat, barley, rye", ["winter wheat", "winter barley", "rye", "triticale"], C1),
              ("spring cereals", ["spring barley", "spring wheat", "oats"], SEQ[1]),
              ("rapeseed", ["winter rapeseed"], C4),
              ("maize (grain and silage)", ["grain maize", "silage maize"], C2),
              ("clover, alfalfa, grass", ["perennial fodder"], C3),
              ("beet, potatoes, other", ["sugar beet", "potatoes", "pulses", "sunflower", "poppy", "vegetables", "fallow", "annual fodder"], GREY)]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), gridspec_kw=dict(width_ratios=[1.25, 1, 0.8]))
    ax = axes[0]
    ys = [sh[c].sum(axis=1).rolling(3, center=True, min_periods=1).mean().values for _, c, _ in groups]
    ax.stackplot(sh.index, ys, colors=[g[2] for g in groups], edgecolor="white", linewidth=1.0)
    base = np.zeros(len(sh))
    for (lab, _, _), y in zip(groups, ys):
        i = 12 if lab != "rapeseed" else 52
        ax.text(sh.index[i], base[i] + y[i] / 2, lab, fontsize=7.5, va="center", ha="left" if lab != "rapeseed" else "center", color=INK)
        base = base + y
    ax.set_xlim(1961, 2025); ax.set_ylim(0, 100)
    ax.set_ylabel("% of arable land")
    ax.set_title("Crops on arable land, Czech lands")
    ax.grid(visible=False)
    # change of the cropland coefficient by month, 1980s -> 2010s: statistics against satellite
    ax = axes[1]
    mm = [f"m{k}" for k in range(3, 11)]
    cf = pd.read_csv(veg / "crop_factor.csv")
    cf = cf[(cf.region == "CZ") & (cf.variant == "factor")].set_index("year")
    lf = pd.read_csv(veg / "lai_factor.csv")
    lf = lf[(lf.cover == "crop") & (lf.region == "all, calendar months")].set_index("year")
    ph = pd.read_csv(veg / "lai_factor.csv")
    ph = ph[(ph.cover == "crop") & (ph.region == "all")].set_index("year")
    d1 = 100 * (cf.loc[2010:2019, mm].mean() / cf.loc[1982:1989, mm].mean() - 1)
    d2 = 100 * (lf.loc[2010:2019, mm].mean() / lf.loc[1982:1989, mm].mean() - 1)
    x = np.arange(3, 11)
    ax.axhline(0, color=AXIS, lw=1)
    ax.plot(x, d1.values, color=C1, marker="o", ms=4)
    ax.plot(x, d2.values, color=C2, marker="o", ms=4)
    ax.set_xticks(x); ax.set_xticklabels(["Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct"])
    ax.set_ylabel("change of water demand of cropland, %")
    ax.set_title("1980s to 2010s, by month")
    ax.legend(handles=[plt.Line2D([], [], color=C1, marker="o", ms=4, label="crop statistics"),
                       plt.Line2D([], [], color=C2, marker="o", ms=4, label="satellite leaf area")], fontsize=8, loc="lower left")
    # effect on runoff
    ax = axes[2]
    e = pd.read_csv(TAB / "vegetation_effect.csv")
    e = e[(e.flux == "runoff") & (e.period == "2011-2025")].set_index("run").year
    base = e["constant vegetation and land cover"]
    hist = pd.read_csv(TAB / "vegetation_effect.csv")
    r0 = hist[(hist.flux == "runoff") & (hist.period == "1961-1990") & (hist.run == "all (model as used)")].year.iloc[0]
    cg = pd.read_parquet(RES / "validation/change_gauges.parquet")
    ch = dict(obs_mean=float(cg.dq_obs.median()), sim_mean=float(cg.dq_actual.median()))
    bars = [("crop mix and yields", e["crop mix and yields only"] - base),
            ("of which the rise of rapeseed", e["all (model as used)"] - e["all, rapeseed held at its 1961-1980 share"]),
            ("leaf area of forest and grassland", e["all vegetation factors, land cover fixed"] - e["crop mix and yields only"]),
            ("land-cover change", e["all (model as used)"] - e["all vegetation factors, land cover fixed"]),
            ("all together", e["all (model as used)"] - base)]
    if ch:
        bars.append(("still missing against the gauges", r0 * (ch["obs_mean"] - ch["sim_mean"]) / 100.0))
    yy = np.arange(len(bars))
    cols = [C1, C4, C3, GREY, INK2] + ([C2] if ch else [])
    ax.barh(yy, [b[1] for b in bars], color=cols, height=0.6)
    for i, (lab, v) in enumerate(bars):
        ax.text(v - 0.3 if v < -0.05 else v + 0.3, i, f"{v:+.1f}", va="center", ha="right" if v < -0.05 else "left", fontsize=8, color=INK)
    ax.set_yticks(yy); ax.set_yticklabels([b[0] for b in bars])
    ax.invert_yaxis()
    ax.axvline(0, color=AXIS, lw=1)
    lo = min(b[1] for b in bars)
    ax.set_xlim(lo * 1.25 - 1, 3)
    ax.set_xlabel("effect on basin runoff 2011-2025, mm per year")
    ax.set_title("What it does to runoff")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    _save(fig, "veg_history")


def fig_rules():
    plt = _plt()
    from voda.model import human, route
    from voda.model.basin import Basin
    from voda.prep import res_rules as rr
    t = pd.read_csv(TAB / "reservoir_rules_model_check.csv")
    b = Basin("1961-01-01", "2025-12-31", load_forcing=False)
    h = human.build(b)
    names = list(h["res_table"].name)
    v = pd.read_parquet(RES / "hist_reservoir_volume_daily.parquet")
    fo = rr.obs_storage()
    doc = json.loads(rr.DOC.read_text())
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw=dict(width_ratios=[1.35, 1]))
    ax = axes[0]
    i = names.index("Vranov")
    par = h["res_par"][i]
    fill = 100 * (v["Vranov"]["2020":"2025"] - par[route.R_VDEAD]) / (par[route.R_VSUP] - par[route.R_VDEAD])
    tgt = pd.Series(np.asarray(doc["Vranov"]["target"])[fill.index.month - 1] * 100, index=fill.index)
    low = pd.Series(np.asarray(doc["Vranov"]["zb"])[-1][fill.index.month - 1] * 100, index=fill.index)
    ax.plot(tgt.index, tgt.values, color=GREY, lw=1.2)
    ax.plot(low.index, low.values, color=GREY, lw=1.2, ls=(0, (4, 3)))
    ax.plot(fill.index, fill.values, color=C1)
    o = fo["Vranov"].dropna() * 100
    ax.plot(o.index, o.values, ls="none", marker="o", ms=4.5, color=C2, markeredgecolor="white", markeredgewidth=0.8)
    ax.set_ylim(0, 105)
    ax.set_ylabel("filling of the active storage, %")
    ax.set_title("Vranov: storage, simulated with the new rule and measured")
    ax.legend(handles=[plt.Line2D([], [], color=C1, label="simulated"),
                       plt.Line2D([], [], color=C2, ls="none", marker="o", ms=4.5, label="measured, first of the month"),
                       plt.Line2D([], [], color=GREY, lw=1.2, label="dispatch graph: top line (target)"),
                       plt.Line2D([], [], color=GREY, lw=1.2, ls=(0, (4, 3)), label="dispatch graph: line of the last stage")],
              fontsize=8, loc="lower left", ncol=2)
    ax = axes[1]
    t = t.drop_duplicates("gauge").sort_values("kge_sqrt_rules")
    y = np.arange(len(t))
    for yi, a, c in zip(y, t.kge_sqrt_generic, t.kge_sqrt_rules):
        ax.plot([a, c], [yi, yi], color=AXIS, lw=1.5, zorder=1)
    ax.scatter(t.kge_sqrt_generic, y, s=26, color=GREY, zorder=2, label="generic rule")
    ax.scatter(t.kge_sqrt_rules, y, s=26, color=C1, zorder=3, label="rule from documents and measurements")
    ax.set_yticks(y); ax.set_yticklabels(t.reservoir, fontsize=7.5)
    ax.set_xlabel("daily flow below the dam, KGE of the square root of flow")
    ax.set_title("Flow below dams in the full model")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    _save(fig, "reservoir_rules")


def fig_use():
    """History of water use and what it does to the simulated drying."""
    plt = _plt()
    tot = pd.read_csv(TAB / "use_history_totals.csv", index_col=0)
    test = pd.read_csv(TAB / "use_history_test.csv", index_col=0)
    ps = pd.read_csv(ROOT / "data/human/use_history/public_supply.csv")
    ps = ps[ps.area == "CZ"].pivot_table(index="year", columns="variable", values="value")
    pop = pd.read_csv(ROOT / "data/human/population/population_summary.csv").set_index("year")
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), gridspec_kw=dict(width_ratios=[1.15, 1, 1]))
    ax = axes[0]
    parts = [("public supply", tot.pm_ps_gw + tot.pm_ps_sw, C1), ("industry", tot.pm_ind_gw + tot.pm_ind_sw, GREY),
             ("agriculture", tot.pm_agr_gw + tot.pm_agr_sw, C3)]
    ax.stackplot(tot.index, [p[1].values for p in parts], colors=[p[2] for p in parts], edgecolor="white", linewidth=1.0)
    ax.plot(tot.index, tot.not_returned, color=C2)
    ax.axvspan(1961, 1980, color="white", alpha=0.45, lw=0)
    ax.text(1963, 20, "no figures\nbefore 1980:\nassumed", fontsize=7.5, color=INK2, va="bottom")
    for lab, y, col in (("public supply", 150, "white"), ("industry", 222, INK), ("not returned to the rivers", 96, C2), ("agriculture", 362, "#008a6e")):
        ax.text({"industry": 1981, "agriculture": 1992}.get(lab, 1998), y, lab, fontsize=8, color=col)
    ax.set_xlim(1961, 2025); ax.set_ylabel("mil. m³ per year")
    ax.set_title("Water abstracted in the Povodí Moravy area")
    ax.grid(visible=False)
    ax = axes[1]
    ax.plot(ps.index, ps.specific_use_households_l_cd, color=C1)
    ax.plot(pop.index, 100 * pop.total / pop.total.loc[1989] * ps.specific_use_households_l_cd.loc[1989] / 100, color=C4)
    ax.set_ylim(0, 200); ax.set_xlim(1961, 2025)
    ax.text(1998, 118, "household use,\nlitres per person per day", fontsize=8, color=C1)
    ax.text(1962, 180, "population of the basin (scaled: 1989 = 171)", fontsize=8, color="#a87200")
    ax.set_title("People and what each of them uses")
    ax = axes[2]
    rows = [("measured", "obs", INK), ("no reservoirs, no use", "natural", GREY), ("today's use in every year", "use_2025_throughout", GREY),
            ("one assumed multiplier (before)", "old_multiplier", SEQ[2]), ("reported volumes by sector", "sectors_people", SEQ[3]),
            ("+ private wells, central (now)", "wells_central", SEQ[5]), ("+ private wells, largest growth", "wells_growth", SEQ[6])]
    y = np.arange(len(rows))[::-1]
    for off, col, hatch in ((0.2, "mean_flow", None), (-0.2, "q355", "///")):
        ax.barh(y + off, [test.loc[k, col] for _, k, _ in rows], height=0.36, color=[c for _, _, c in rows],
                edgecolor="white", hatch=hatch, linewidth=0.5)
        for yy, (_, k, _) in zip(y, rows):
            ax.text(test.loc[k, col] - 0.6, yy + off, f"{test.loc[k, col]:.0f}", ha="right", va="center", fontsize=7.5, color=INK2)
    ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=8)
    ax.set_xlim(-38, 0); ax.set_xlabel("change 1961-1990 to 2011-2025, %, median of 96 gauges")
    ax.set_title("Mean flow (plain) and low flow Q355 (hatched)")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    _save(fig, "use_history")


if __name__ == "__main__":
    a = sys.argv[1:] or [n for n in dir() if n.startswith("fig_")]
    for n in a:
        try:
            globals()[n]()
        except FileNotFoundError as e:
            print("skip", n, "-", e)
