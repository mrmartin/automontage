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
KEY = ["Moravičany", "Olomouc", "Dluhonice", "Kroměříž", "Strážnice", "Bílovice nad Svitavou", "Židlochovice",
       "Ivančice", "Znojmo", "Ladná"]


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
    # 1. distribution of KGE by period and gauge group
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.2), sharey=True)
    for ax, (p, title) in zip(axes, (("cal 1981-2010", "Calibration period 1981-2010"),
                                     ("val 2011-2025", "Later period 2011-2025 (not used)"),
                                     ("val 1962-1980", "Earlier period 1962-1980 (not used)"))):
        d = g[g.period == p]
        for sel, col, lab in ((d.calibrated, C1, "gauges used in calibration"), (~d.calibrated, C2, "other gauges (below dams, short records)")):
            x = np.sort(d[sel].kge_actual.clip(lower=-0.5).values)
            if len(x):
                ax.plot(x, (np.arange(len(x)) + 1) / len(x), color=col, label=f"{lab} (n={len(x)})")
                ax.plot([np.median(x)], [0.5], "o", ms=7, color=col, mec="white", mew=2)
                ax.annotate(f"{np.median(x):.2f}", (np.median(x), 0.5), xytext=(-28 if col == C2 else 8, -3), textcoords="offset points", color=INK)
        ax.set_title(title)
        ax.set_xlabel("KGE of daily discharge")
        ax.set_xlim(-0.5, 1)
        ax.legend(loc="upper left", fontsize=7.5)
    axes[0].set_ylabel("share of gauges below")
    _save(fig, "valid_kge")
    # 2. published characteristics
    pub = pd.read_parquet(V / "published.parquet")
    pa = pub[pub.run == "actual"]
    fig, axes = plt.subplots(1, 2, figsize=(8.2, 3.9))
    for ax, (o, s, t) in zip(axes, (("qa_pub", "qa_sim", "Mean flow 1991-2020"), ("q355_pub", "q355_sim", "Low flow Q355 1991-2020"))):
        m = (pa[o] > 0) & (pa[s] > 0)
        ax.loglog(pa[o][m], pa[s][m], "o", ms=4.5, color=C1, mec="white", mew=0.8, alpha=0.9)
        lim = [min(pa[o][m].min(), pa[s][m].min()) * 0.7, max(pa[o][m].max(), pa[s][m].max()) * 1.4]
        ax.plot(lim, lim, color=AXIS, lw=1)
        ax.set_xlim(lim)
        ax.set_ylim(lim)
        r = (pa[s][m] / pa[o][m])
        ax.set_title(f"{t}\nmedian sim/published {r.median():.2f}, within ±30 %: {100 * ((r > 0.7) & (r < 1.3)).mean():.0f} % of {m.sum()}", fontsize=9)
        ax.set_xlabel("published by ČHMÚ (m³/s)")
        ax.set_ylabel("simulated (m³/s)")
    _save(fig, "valid_published")
    # 3. hydrographs at three profiles, monthly
    from .basin import load_obs_q
    obs = load_obs_q("1961-01-01", "2025-12-31")
    sim = pd.read_parquet(RES / "hist_gauges_daily_actual.parquet")
    names = g.drop_duplicates("id").set_index("name").id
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
    _units_geo().dissolve("subbasin").boundary.plot(ax=ax, color=AXIS, lw=0.8)
    sc = ax.scatter(pts.geometry.x, pts.geometry.y, c=pts.kge_actual.clip(0, 1), cmap=_seq_cmap(), vmin=0, vmax=1,
                    s=20 + 6 * np.sqrt(pts.area_km2.clip(upper=10000)) / 3, edgecolor="white", linewidth=0.8)
    cb = fig.colorbar(sc, ax=ax, fraction=0.035, pad=0.01, shrink=0.75)
    cb.set_label("KGE of daily discharge, 2011-2025", color=INK2)
    cb.outline.set_visible(False)
    ax.set_axis_off()
    ax.set_title("Model skill at gauges in the period not used for calibration (dot size ~ catchment area)")
    _save(fig, "valid_map")
    # tables
    summ = g.groupby(["period", "calibrated"]).agg(n=("id", "size"), kge=("kge_actual", "median"), kge_sqrt=("kge_sqrt_actual", "median"),
                                                   nse=("nse_actual", "median"), abs_bias=("bias_pct_actual", lambda x: x.abs().median()),
                                                   kge_natural=("kge_natural", "median")).round(3).reset_index()
    summ.to_csv(TAB / "validation_summary.csv", index=False)
    kg = g[g.name.isin(KEY)].pivot_table(index=["name", "river", "area_km2"], columns="period",
                                         values=["kge_actual", "bias_pct_actual"]).round(2)
    kg.to_csv(TAB / "validation_key_gauges.csv")
    print(summ.to_string())


if __name__ == "__main__":
    a = sys.argv[1:] or [n for n in dir() if n.startswith("fig_")]
    for n in a:
        try:
            globals()[n]()
        except FileNotFoundError as e:
            print("skip", n, "-", e)
