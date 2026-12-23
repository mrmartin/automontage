"""A learned stand-in for the lever runs, and the search for the best lever settings on it.

    python -m voda.model.leveropt fit            # cross-validated fit of the surrogate -> levers_surrogate_fit.csv, levers_crossval.csv
    python -m voda.model.leveropt propose N      # optimise on the surrogate, write the optima as design_N.csv
    python -m voda.model.leveropt tables         # levers_effects.csv, levers_portfolios.csv, levers_front.csv

The surrogate is a linear model plus a Gaussian process on its residuals, one per output, trained on the
model runs of levers.py (inputs scaled to 0-1 over each lever's range). The optimiser (SLSQP from many
starts) works on the surrogate; every optimum it proposes is then run with the real model and added to the
training set (rounds design_1, design_2, ...). Reported numbers of portfolios are real model runs.

Searches:
  ambition c   every lever may use at most the share c of its range (0.25, 0.5, 0.75, 1): best for goal 1,
               best for goal 2, and the two together (each as a share of its gap to 1961-1990)
  front        at full ambition, weights between the two goals from 0 to 1
  retention V  where to put V mil. m3 of small retention (by rock group) for the fewest dry days
  no-regret    best for goal 2 with goal 1 and the low flow at the outlet not below today's
"""
from __future__ import annotations

import sys
import warnings

import numpy as np
import pandas as pd

from . import goals, levers, params, project
from .levers import HIGH, KEYS, LOW, TODAY

OUT = levers.OUT
TAB = project.RES / "tables"
TARGETS = ["store_total", "dryb_small", "dryb_o2", "dry90b_km", "dry_small", "q_out_355", "q_out_mean", "recharge_mm",
           "aet_mm", "store_soil", "store_gw"]
X0 = (TODAY - LOW) / (HIGH - LOW)


def evals() -> pd.DataFrame:
    d = pd.concat([pd.read_csv(f).assign(round=f.name.split("_")[1]) for f in sorted(OUT.glob("evals_*.csv"))],
                  ignore_index=True)
    return d.drop_duplicates(subset=KEYS).reset_index(drop=True)


def scale(d) -> np.ndarray:
    return (np.asarray(d[KEYS] if isinstance(d, pd.DataFrame) else d, float) - LOW) / (HIGH - LOW)


class Surrogate:
    def __init__(self, X, y):
        from sklearn.gaussian_process import GaussianProcessRegressor
        from sklearn.gaussian_process.kernels import RBF, ConstantKernel, WhiteKernel
        from sklearn.linear_model import LinearRegression
        self.lin = LinearRegression().fit(X, y)
        r = y - self.lin.predict(X)
        self.s = r.std() + 1e-12
        k = ConstantKernel(1.0, (1e-3, 1e3)) * RBF(np.ones(X.shape[1]), (0.2, 50.0)) + WhiteKernel(1e-3, (1e-8, 1e-1))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.gp = GaussianProcessRegressor(k, normalize_y=False, n_restarts_optimizer=1, random_state=0).fit(X, r / self.s)

    def predict(self, X):
        X = np.atleast_2d(X)
        return self.lin.predict(X) + self.s * self.gp.predict(X)


def fit(d=None) -> dict:
    d = evals() if d is None else d
    X = scale(d)
    return {t: Surrogate(X, d[t].values.astype(float)) for t in TARGETS}


def crossval(k=5):
    d = evals()
    X = scale(d)
    idx = np.random.default_rng(0).permutation(len(d))
    rows, pts = [], d[["round"]].copy()
    for t in TARGETS:
        y = d[t].values.astype(float)
        pred = np.zeros(len(d))
        for f in range(k):
            te = idx[f::k]
            tr = np.setdiff1d(idx, te)
            pred[te] = Surrogate(X[tr], y[tr]).predict(X[te])
        pts[t], pts[t + "_cv"] = y, pred
        e = pred - y
        rows.append(dict(output=t, runs=len(d), r2=1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum(), rmse=np.sqrt((e ** 2).mean()),
                         largest_error=np.abs(e).max(), spread_of_runs=y.std()))
    out = pd.DataFrame(rows)
    out.round(3).to_csv(TAB / "levers_surrogate_fit.csv", index=False)
    pts.round(3).to_csv(TAB / "levers_crossval.csv", index=False)          # run and prediction of each left-out run
    print(out.round(3).to_string())


# ---------------------------------------------------------------- optimisation on the surrogate
def _gaps():
    """Today's run, the reference of 1961-1990 and the two gaps. Goal 2 is counted in days without
    groundwater-fed flow (reachflow: dry_base)."""
    h = pd.read_parquet(goals.OUT / "hist_scores.parquet").set_index("period")
    d = evals()
    base = d[np.all(np.isclose(d[KEYS].values, TODAY, atol=1e-4), axis=1)].iloc[0]
    k = base.store_total / h.loc["2011-2025", "store_total"]            # mil. m3 per mm
    ref_store = h.loc["1961-1990", "store_total"] * k
    return dict(base=base, ref_store=ref_store, gap_store=ref_store - base.store_total,
                ref_days=h.loc["1961-1990", "small:dry_base"], gap_days=base.dryb_small - h.loc["1961-1990", "small:dry_base"],
                ref_dry90=h.loc["1961-1990", "small:dry90_base_km"],
                gap_dry90=base.dry90b_km - h.loc["1961-1990", "small:dry90_base_km"],
                ref_days_any=h.loc["1961-1990", "small:dry_days"])


def _bounds(c):
    """Each lever may move from today by at most the share c of the way to either end of its range."""
    lo = X0 - c * (X0 - 0.0)
    hi = X0 + c * (1.0 - X0)
    return np.c_[lo, hi]


def _solve(obj, bounds, cons=(), starts=24, seed=0):
    from scipy.optimize import minimize
    rng = np.random.default_rng(seed)
    best = None
    S = [X0.copy(), bounds[:, 0].copy(), bounds[:, 1].copy()]
    S += [bounds[:, 0] + rng.random(len(X0)) * (bounds[:, 1] - bounds[:, 0]) for _ in range(starts)]
    S += [np.where(rng.random(len(X0)) < 0.5, bounds[:, 0], bounds[:, 1]) for _ in range(starts)]
    for s in S:
        r = minimize(obj, s, method="SLSQP", bounds=bounds, constraints=cons, options=dict(maxiter=200, ftol=1e-9))
        ok = all(c["fun"](r.x) >= -1e-6 for c in cons)
        if ok and (best is None or r.fun < best.fun):
            best = r
    return None if best is None else np.clip(best.x, bounds[:, 0], bounds[:, 1])


def searches(M, g) -> list:
    """(name, x) for every search listed in the module text."""
    s1 = lambda x: (M["store_total"].predict(x)[0] - g["base"].store_total) / g["gap_store"]       # share of gap 1 closed
    s2 = lambda x: (g["base"].dryb_small - M["dryb_small"].predict(x)[0]) / g["gap_days"]           # share of gap 2 closed
    out = []
    for c in (0.25, 0.5, 0.75, 1.0):
        bd = _bounds(c)
        out.append((f"ambition {c:g}: most water held", _solve(lambda x: -s1(x), bd)))
        out.append((f"ambition {c:g}: fewest dry days", _solve(lambda x: -s2(x), bd)))
        out.append((f"ambition {c:g}: both goals", _solve(lambda x: -(s1(x) + s2(x)), bd)))
        out.append((f"ambition {c:g}: fewest dry days, nothing worse than today",
                    _solve(lambda x: -s2(x), bd, cons=[dict(type="ineq", fun=lambda x: s1(x)),
                                                        dict(type="ineq", fun=lambda x: M["q_out_355"].predict(x)[0] - g["base"].q_out_355)])))
    bd = _bounds(1.0)
    for w in (0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8, 0.9):
        out.append((f"front w={w:g}", _solve(lambda x: -(w * s1(x) + (1 - w) * s2(x)), bd)))
    # retention only: where to put a given volume
    ir = [KEYS.index(k) for k in levers.RET]
    area = _group_area()
    for V in (10.0, 25.0, 50.0, 100.0):
        b2 = np.c_[X0, X0].copy()
        b2[ir, 1] = 1.0
        vol = lambda x: float(sum(x[i] * 6.0 * a / 1000.0 for i, a in zip(ir, area)))
        out.append((f"retention {V:g} mil. m3: fewest dry days",
                    _solve(lambda x: -s2(x), b2, cons=[dict(type="ineq", fun=lambda x: V - vol(x))])))
    return [(n, x) for n, x in out if x is not None]


def _group_area():
    from .basin import Basin
    b = Basin("1981-01-01", "1981-12-31", load_forcing=False)
    geo = b.attrs["geo"].astype(int)
    return [float(b.area[geo == i].sum()) for i in range(len(params.GEO_GROUPS))]


def propose(n_round: int):
    d = evals()
    M, g = fit(d), _gaps()
    rows = []
    for name, x in searches(M, g):
        v = LOW + x * (HIGH - LOW)
        rows.append(dict(zip(KEYS, v)) | dict(search=name, **{f"pred_{t}": float(M[t].predict(x)[0]) for t in TARGETS}))
    p = pd.DataFrame(rows)
    p.round(5).to_csv(OUT / f"proposed_{n_round}.csv", index=False)
    # new settings only (not yet run)
    have = d[KEYS].round(4).apply(tuple, axis=1).tolist()
    new = p[KEYS].round(4).drop_duplicates()
    new = new[~new.apply(tuple, axis=1).isin(have)]
    new.to_csv(OUT / f"design_{n_round}.csv", index=False)
    print(len(p), "optima,", len(new), "new settings to run")
    pd.set_option("display.width", 250)
    print(p[["search", "pred_store_total", "pred_dryb_small"]].round(1).to_string())


def _match(p: pd.DataFrame, d: pd.DataFrame, tol=2e-3) -> pd.DataFrame:
    """Rows of p joined with the model run of the same lever setting (nearest within tol of the scaled range)."""
    X, Xp = scale(d), scale(p)
    rows = []
    for i in range(len(p)):
        dist = np.abs(X - Xp[i]).max(1)
        j = int(np.argmin(dist))
        r = p.iloc[i].to_dict()
        if dist[j] < tol:
            r.update({k: v for k, v in d.iloc[j].to_dict().items() if k not in KEYS})
        rows.append(r)
    return pd.DataFrame(rows)


def _best(m: pd.DataFrame, d: pd.DataFrame, g: dict) -> pd.DataFrame:
    """The best model run allowed in each search. Usually the optimum of the stand-in; where another run inside the same
    bounds scored better, that run is taken (the stand-in is off by a few tenths of a day)."""
    X = scale(d)
    area = _group_area()
    vol = sum(d[k].values * a / 1000.0 for k, a in zip(levers.RET, area))
    other = np.array([k not in levers.RET for k in KEYS])
    s1, s2 = d.goal1_pct.values, d.goal2_pct.values
    rows = []
    for r in m.to_dict("records"):
        n = r["search"]
        if n.startswith("retention"):
            ok = (np.abs(X - X0)[:, other] < 1e-4).all(1) & (vol <= float(n.split()[1]) + 0.05)
            obj = s2
        else:
            c = float(n.split()[1].rstrip(":")) if n.startswith("ambition") else 1.0
            bd = _bounds(c)
            ok = ((X >= bd[:, 0] - 2e-3) & (X <= bd[:, 1] + 2e-3)).all(1)
            w = float(n.split("=")[1]) if n.startswith("front") else 1.0 if "most water" in n else 0.5 if "both" in n else 0.0
            obj = w * s1 + (1 - w) * s2
            if "nothing worse" in n:
                ok &= (s1 >= 0) & (d.q_out_355.values >= g["base"].q_out_355)
        j = int(np.argmax(np.where(ok, obj, -np.inf)))
        r["pred_dryb_small"] -= r["dryb_small"]                    # error of the stand-in at its own optimum
        r["pred_store_total"] -= r["store_total"]
        r.update(d.iloc[j].to_dict())
        r["pred_dryb_small"] += r["dryb_small"]
        r["pred_store_total"] += r["store_total"]
        rows.append(r)
    return pd.DataFrame(rows)


def check(n_round: int):
    """Surrogate against the model at the optima it proposed."""
    p = pd.read_csv(OUT / f"proposed_{n_round}.csv")
    d = evals()
    m = _match(p, d[TARGETS + KEYS])
    for t in ("store_total", "dryb_small", "dry90b_km", "q_out_355"):
        e = m[f"pred_{t}"] - m[t]
        print(t, "mean abs error", round(float(e.abs().mean()), 2), "largest", round(float(e.abs().max()), 2))
    return m


def _footprint():
    """Areas that turn lever values into sizes."""
    from . import core
    from .basin import Basin
    b = Basin("1981-01-01", "1981-12-31", load_forcing=False)
    fr, A = b.attrs["frac"], b.area
    geo = b.attrs["geo"].astype(int)
    theta = dict(zip(params.NAMES, project.load_theta()))
    return dict(basin=float(A.sum()), drained=float((fr[:, core.CROP_DRAINED] * A).sum()),
                arable=float(((fr[:, core.CROP] + fr[:, core.CROP_DRAINED]) * A).sum()),
                farmland=float(((fr[:, core.CROP] + fr[:, core.CROP_DRAINED] + fr[:, core.GRASS]) * A).sum()),
                conifer=float((fr[:, core.FOREST] * A).sum()) * levers.CONIFER,
                sealed=float((fr[:, core.URBAN] * A).sum()) * theta["imperv"],
                group=[float(A[geo == i].sum()) for i in range(len(params.GEO_GROUPS))])


def sizes(x: dict, fp: dict) -> dict:
    """What a lever setting means on the ground."""
    ret = [x[k] * a / 1000.0 for k, a in zip(levers.RET, fp["group"])]
    return dict(drains_closed_km2=x["drains"] * fp["drained"], forest_converted_km2=x["forest_mix"] * fp["conifer"],
                retention_mil_m3=sum(ret), **{f"retention_{g}_mil_m3": r for g, r in zip(params.GEO_GROUPS, ret)},
                sealed_soaked_km2=x["unseal"] * fp["sealed"], soil_care_pct=100 * x["soil_cap"],
                fodder_km2=x["fodder"] * fp["arable"], spring_cereals_km2=x["spring"] * fp["arable"],
                arable_to_grass_km2=x["to_grass"] * fp["arable"], arable_to_forest_km2=x["to_forest"] * fp["arable"],
                ponds_km2=x["ponds"] * fp["farmland"])


def tables(n_round=None):
    d = evals()
    g, fp = _gaps(), _footprint()
    b = g["base"]
    d["goal1_pct"] = 100 * (d.store_total - b.store_total) / g["gap_store"]
    d["goal2_pct"] = 100 * (b.dryb_small - d.dryb_small) / g["gap_days"]
    d["goal2_km_pct"] = 100 * (b.dry90b_km - d.dry90b_km) / g["gap_dry90"]
    # single levers at their ends
    rows = []
    for i, k in enumerate(KEYS):
        for v in (LOW[i], HIGH[i]):
            if v == TODAY[i]:
                continue
            x = TODAY.copy()
            x[i] = v
            r = d[np.all(np.isclose(d[KEYS].values, x, atol=1e-4), axis=1)]
            if not len(r):
                continue
            r = r.iloc[0]
            rows.append(dict(lever=k, label=levers.LEVERS[i][4], today=TODAY[i], value=v, d_store_mil_m3=r.store_total - b.store_total,
                             d_soil=r.store_soil - b.store_soil, d_groundwater=r.store_gw - b.store_gw,
                             goal1_pct=r.goal1_pct, d_days_without_groundwater_flow=r.dryb_small - b.dryb_small,
                             goal2_pct=r.goal2_pct, d_km_dry_over_90_days=r.dry90b_km - b.dry90b_km,
                             d_days_any_flow=r.dry_small - b.dry_small, d_recharge_mm=r.recharge_mm - b.recharge_mm,
                             d_evaporation_mm=r.aet_mm - b.aet_mm, d_q355_outlet=r.q_out_355 - b.q_out_355,
                             d_qmean_outlet=r.q_out_mean - b.q_out_mean))
    pd.DataFrame(rows).round(3).to_csv(TAB / "levers_effects.csv", index=False)
    # portfolios of the last round of searches, as run by the model
    n_round = max(int(f.stem.split("_")[1]) for f in OUT.glob("proposed_*.csv")) if n_round is None else n_round
    p = pd.read_csv(OUT / f"proposed_{n_round}.csv")
    m = _best(_match(p, d), d, g)
    out = []
    for r in m.to_dict("records"):
        x = {k: r[k] for k in KEYS}
        out.append(dict(search=r["search"], **{k: r[k] for k in KEYS}, **sizes(x, fp), store_total=r["store_total"],
                        d_store_mil_m3=r["store_total"] - b.store_total, goal1_pct=r["goal1_pct"], days_without_groundwater_flow=r["dryb_small"],
                        d_days=r["dryb_small"] - b.dryb_small, goal2_pct=r["goal2_pct"], goal2_km_pct=r["goal2_km_pct"],
                        days_any_flow=r["dry_small"], d_recharge_mm=r["recharge_mm"] - b.recharge_mm,
                        d_evaporation_mm=r["aet_mm"] - b.aet_mm, d_q355_outlet=r["q_out_355"] - b.q_out_355,
                        d_qmean_outlet=r["q_out_mean"] - b.q_out_mean, d_soil=r["store_soil"] - b.store_soil,
                        d_groundwater=r["store_gw"] - b.store_gw,
                        surrogate_error_days=r["pred_dryb_small"] - r["dryb_small"], surrogate_error_store=r["pred_store_total"] - r["store_total"]))
    pf = pd.DataFrame(out)
    pf.round(3).to_csv(TAB / "levers_portfolios.csv", index=False)
    # every run, with the non-dominated ones marked
    f = d[KEYS + ["round", "store_total", "dryb_small", "dry90b_km", "dry_small", "q_out_355", "q_out_mean", "goal1_pct", "goal2_pct"]].copy()
    a, c = f.goal1_pct.values, f.goal2_pct.values
    f["front"] = [not np.any((a >= a[i]) & (c >= c[i]) & ((a > a[i]) | (c > c[i]))) for i in range(len(f))]
    f.round(4).to_csv(TAB / "levers_runs.csv", index=False)
    ref = pd.DataFrame([dict(item="today (2011-2025)", store_mil_m3=b.store_total, days_without_groundwater_flow=b.dryb_small,
                             km_dry_over_90_days=b.dry90b_km, days_any_flow=b.dry_small),
                        dict(item="1961-1990", store_mil_m3=g["ref_store"], days_without_groundwater_flow=g["ref_days"],
                             km_dry_over_90_days=g["ref_dry90"], days_any_flow=g["ref_days_any"])])
    ref.round(1).to_csv(TAB / "levers_reference.csv", index=False)
    pd.set_option("display.width", 250)
    print(ref.round(1).to_string())
    print(pf[["search", "goal1_pct", "goal2_pct", "goal2_km_pct", "d_q355_outlet", "d_qmean_outlet", "retention_mil_m3", "surrogate_error_days"]].round(1).to_string())


def chosen_tables(name="chosen"):
    """The named portfolios: model results and sizes, the six climate models, other retention assumptions."""
    c = pd.read_csv(OUT / f"{name}.csv")
    d, g, fp = evals(), _gaps(), _footprint()
    b = g["base"]
    m = _match(c, d)
    rows = []
    for r in m.to_dict("records"):
        x = {k: r[k] for k in KEYS}
        rows.append(dict(portfolio=r["portfolio"], **x, **sizes(x, fp), store_total=r["store_total"],
                         goal1_pct=100 * (r["store_total"] - b.store_total) / g["gap_store"], days_without_groundwater_flow=r["dryb_small"],
                         goal2_pct=100 * (b.dryb_small - r["dryb_small"]) / g["gap_days"],
                         goal2_km_pct=100 * (b.dry90b_km - r["dry90b_km"]) / g["gap_dry90"], days_any_flow=r["dry_small"],
                         q355_outlet_pct=100 * (r["q_out_355"] / b.q_out_355 - 1), qmean_outlet_pct=100 * (r["q_out_mean"] / b.q_out_mean - 1),
                         d_recharge_mm=r["recharge_mm"] - b.recharge_mm, d_evaporation_mm=r["aet_mm"] - b.aet_mm))
    pd.DataFrame(rows).round(3).to_csv(TAB / "levers_chosen.csv", index=False)
    ff = sorted(OUT.glob(f"future_{name}_*.csv"))
    if ff:
        f = pd.concat([pd.read_csv(x) for x in ff])
        base = f[f.portfolio == "today's system"].set_index("model")
        out = [dict(portfolio="today's system", models=len(base), days_median=base.dryb_small.median(), days_min=base.dryb_small.min(),
                    days_max=base.dryb_small.max(), store_median=base.store_total.median(), store_min=base.store_total.min(),
                    store_max=base.store_total.max())]
        for p_ in c.portfolio:
            x = f[f.portfolio == p_].set_index("model")
            dd, ds = x.dryb_small - base.dryb_small.reindex(x.index), x.store_total - base.store_total.reindex(x.index)
            out.append(dict(portfolio=p_, models=len(x), days_median=x.dryb_small.median(), days_min=x.dryb_small.min(),
                            days_max=x.dryb_small.max(), d_days_median=dd.median(), d_days_min=dd.min(), d_days_max=dd.max(),
                            store_median=x.store_total.median(), store_min=x.store_total.min(), store_max=x.store_total.max(),
                            d_store_median=ds.median(), d_store_min=ds.min(), d_store_max=ds.max()))
        pd.DataFrame(out).round(2).to_csv(TAB / "levers_chosen_future.csv", index=False)
    fa = OUT / f"assumptions_{name}.csv"
    if fa.exists():
        a = pd.read_csv(fa)
        a["goal2_pct"] = 100 * (b.dryb_small - a.dryb_small) / g["gap_days"]
        a["goal1_pct"] = 100 * (a.store_total - b.store_total) / g["gap_store"]
        a[["portfolio", "ret_catch", "days_to_soak", "dryb_small", "goal2_pct", "store_total", "goal1_pct"]].round(2) \
            .to_csv(TAB / "levers_chosen_assumptions.csv", index=False)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "fit":
        crossval()
    elif a[0] == "propose":
        propose(int(a[1]))
    elif a[0] == "check":
        check(int(a[1]))
    elif a[0] == "tables":
        tables()
        chosen_tables()
