"""Operating rules of the reservoirs, from documents and from observed releases.

Each reservoir gets a rule in the form the router understands (voda/model/route.py):
monthly target filling, two zone boundaries, a release per zone and month, and the share of
the direct withdrawal allowed per zone. Three sources, in this order of precedence:

1. documented values (data/human/reservoir_operation.csv: minimum flows, zone releases,
   seasonal levels, digitised dispatch graphs) are fixed;
2. what the documents leave open is fitted to the observed outflow at the ČHMÚ gauge below
   the dam: the reservoir is run on its own with the simulated inflow, scaled so that the
   long-term water balance closes with the observed outflow, and the open rule values are
   searched (differential evolution) for the best match of daily outflow, its duration curve
   and its seasonal course;
3. reservoirs with neither get the generic rule (voda/model/human.py: generic_rule), with
   the normal release capped at half the mean inflow.

    python -m voda.prep.res_rules inflow     # full historical run with the current rules -> data/cache/
    python -m voda.prep.res_rules fit        # fit, write data/model/reservoir_rules.json and a report table
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import differential_evolution

from voda.model import human, route

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data/cache"
OUT = ROOT / "data/model/reservoir_rules.json"
REPORT = ROOT / "data/results/tables/reservoir_rules_fit.csv"
SUMMER = np.array([0, 0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 0], bool)        # June-September
# seasonal course of the target filling between a winter and a summer level:
# drawn down October-December, refilled March-April
W_WINTER = np.array([1, 1, 0.5, 0, 0, 0, 0, 0, 0, 0.33, 0.67, 1.0])
QUANT = np.array([2, 5, 10, 25, 50, 75, 90, 95, 99.0])
# reservoirs operated as one system: the upper one is fitted against the gauge below the lower
# one, which only evens out the daily peaks of the power plant and is left with the generic rule
SYSTEM = {"Vír I": "Vír II", "Dalešice": "Mohelno", "Vranov": "Znojmo"}
# gauges a little further downstream that still record the release (name -> gauge ids, best first)
EXTRA_GAUGES = {"Brno": ["0-203-1-449000"], "Nové Mlýny – dolní": ["0-203-1-480500"],
                "Vranov": ["0-203-1-435000", "0-203-1-434000", "0-203-1-433000"],
                "Vír I": ["0-203-1-445000", "0-203-1-443000"], "Dalešice": ["0-203-1-469500"]}
SPLIT = "2010-01-01"
MIN_STORAGE_DAYS = 2.0       # active storage below this many days of mean inflow: no rule is fitted


def kge(s, o):
    if len(o) < 30 or o.std() == 0 or s.std() == 0:
        return -1.0
    r = np.corrcoef(s, o)[0, 1]
    return 1 - np.sqrt((r - 1) ** 2 + (s.std() / o.std() - 1) ** 2 + (s.mean() / o.mean() - 1) ** 2)


def rule_arrays(x, qref, fixed=None):
    """Parameter vector -> target (12), zb (2,12), zq (3,12), zw (3), tau.
    x = [q_norm/qref, summer factor, q1/q0, q2/q1, b0, b1/b0, winter target, summer target, log10 tau,
         w1 (withdrawal share in zone 1), w2/w1]
    fixed: documented arrays that replace the corresponding parts."""
    q0 = x[0] * qref
    zq = np.empty((3, 12))
    zq[0] = np.where(SUMMER, q0 * x[1], q0)
    zq[1] = zq[0] * x[2]
    zq[2] = zq[1] * x[3]
    zb = np.empty((2, 12))
    zb[0] = x[4]
    zb[1] = x[4] * x[5]
    target = x[6] * W_WINTER + x[7] * (1 - W_WINTER)
    zw = np.array([1.0, x[9], x[9] * x[10]])
    tau = 10 ** x[8]
    if fixed:
        if "target" in fixed:
            target = np.asarray(fixed["target"], float)
        if "zb" in fixed:
            zb = np.asarray(fixed["zb"], float)
        if "zq" in fixed:
            f = np.asarray(fixed["zq"], float)
            zq = np.where(np.isfinite(f), f, zq)
        if "zw" in fixed:
            zw = np.asarray(fixed["zw"], float)
    return target, zb, zq, zw, tau


BOUNDS = [(0.15, 3.0), (0.6, 2.5), (0.2, 1.0), (0.2, 1.0), (0.05, 0.9), (0.0, 1.0), (0.4, 1.0), (0.6, 1.0),
          (-0.3, 1.8), (0.4, 1.0), (0.4, 1.0)]


class Case:
    """One reservoir (or system) with its inflow, observed release and fixed physical parameters."""

    def __init__(self, name, par, draw, qin, month, evap, use_scale, obs, v0, t0):
        self.name, self.par, self.draw = name, par.copy(), draw
        self.qin, self.month, self.evap, self.us = qin, month, evap, use_scale
        self.obs, self.v0, self.t0 = obs, v0, t0
        self.ok = np.isfinite(obs)
        self.ok[:t0 + 365] = False                    # first year after commissioning: filling
        self.v = np.zeros(len(qin))
        self.rel = np.zeros(len(qin))

    def sim(self, x, qref, fixed=None):
        target, zb, zq, zw, tau = rule_arrays(x, qref, fixed)
        par = self.par.copy()
        par[route.R_TAU] = tau
        route.res_sim(self.qin[self.t0:], self.month[self.t0:], self.evap[self.t0:], self.us[self.t0:], par, target, zb,
                      zq, zw, self.draw, self.v0, self.v[self.t0:], self.rel[self.t0:])
        return self.rel

    def score(self, rel, mask=None):
        m = self.ok if mask is None else (self.ok & mask)
        s, o = rel[m], self.obs[m]
        if len(o) < 365:
            return np.nan, {}
        eps = 0.01 * o.mean()
        k1 = kge(np.sqrt(s), np.sqrt(o))
        k2 = kge(np.log(s + eps), np.log(o + eps))
        fd = np.abs(np.log((np.percentile(s, QUANT) + eps) / (np.percentile(o, QUANT) + eps))).mean()
        mon = self.month[m]
        so = np.array([[s[mon == k].mean(), o[mon == k].mean()] for k in range(12)])
        seas = np.abs(np.log((so[:, 0] + eps) / (so[:, 1] + eps))).mean()
        total = 0.35 * k1 + 0.25 * k2 + 0.25 * (1 - fd) + 0.15 * (1 - seas)
        return total, dict(kge_sqrt=k1, kge_log=k2, fdc_err=fd, season_err=seas, kge=kge(s, o))


def prepare():
    """Cases for all reservoirs with an outflow gauge."""
    from voda.model.basin import Basin, load_obs_q
    b = Basin("1961-01-01", "2025-12-31", load_forcing=False)
    h = human.build(b, rules="generic")
    rt = h["res_table"].reset_index(drop=True)
    qin = pd.read_parquet(CACHE / "res_in_generic.parquet")
    rel = pd.read_parquet(CACHE / "res_rel_generic.parquet")
    evap = pd.read_parquet(CACHE / "res_evap.parquet").evap_mm.values.astype(float)
    gmap = pd.read_csv(CACHE / "res_gauge_map.csv").set_index("reservoir")
    gf = CACHE / "gauges_generic.parquet"          # gauge flows of the same run as the inflow
    simg = pd.read_parquet(gf if gf.exists() else ROOT / "data/results/hist_gauges_daily_actual.parquet")
    obs = load_obs_q("1961-01-01", "2025-12-31").reindex(qin.index)
    month = (qin.index.month.values - 1).astype(np.int64)
    names = list(rt.name)
    lower = set(SYSTEM.values())
    cases = {}
    for i, name in enumerate(names):
        if name in lower:
            continue
        gl = list(EXTRA_GAUGES.get(name, []))
        g = gmap.gauges.get(name)
        if isinstance(g, str) and g:
            gl += [c.split("|")[0] for c in g.split(";") if c.split("|")[0] not in gl]
        gl = [x for x in gl if x in obs.columns and x in simg.columns]
        act = h["res_par"][i, route.R_VSUP] - h["res_par"][i, route.R_VDEAD]
        if not gl or act < MIN_STORAGE_DAYS * 86400.0 * rt.qa.values[i]:
            continue                                 # no gauge, or too little storage to have a rule
        j = names.index(SYSTEM[name]) if name in SYSTEM else i      # where the system releases
        # observed release at the dam = observed gauge flow minus what the model adds between dam and gauge
        o = pd.Series(np.nan, index=qin.index)
        for gid in gl:
            loc = (simg[gid].reindex(qin.index) - rel[names[j]]).rolling(5, center=True, min_periods=1).mean()
            est = (obs[gid] - loc).clip(lower=0.05 * obs[gid])
            o = o.fillna(est)
        par = h["res_par"][i].copy()
        draw = h["res_draw"][i].copy()
        if j != i:                                   # the system: storage, surface and withdrawals of both
            for c in (route.R_VDEAD, route.R_VSUP, route.R_VFLOOD, route.R_VMAX, route.R_AREA):
                par[c] += h["res_par"][j, c]
            draw = draw + h["res_draw"][j]
        t0 = int(h["res_t0"][max(i, j)]) if j == i else int(max(h["res_t0"][i], h["res_t0"][j]))
        q = qin[name].values.astype(float)
        cases[name] = dict(i=i, j=j, par=par, draw=draw, qin=q, obs=o.values.astype(float), t0=t0, gauges=gl,
                           v0=float(par[route.R_VDEAD] + 0.8 * (par[route.R_VSUP] - par[route.R_VDEAD])))
    common = dict(month=month, evap=evap, us=h["use_scale"], time=qin.index, table=rt, human=h)
    return cases, common


def documented(name) -> dict:
    """Documented rule values of one reservoir as fixed arrays (empty if none). Filled from
    data/human/reservoir_operation.csv by build_documented(); see there for the mapping."""
    f = ROOT / "data/model/reservoir_rules_documented.json"
    if f.exists():
        return json.loads(f.read_text()).get(name, {})
    return {}


def fit_one(name, c, common, seed=1, verbose=True):
    time = common["time"]
    ok = np.isfinite(c["obs"])
    ok[:c["t0"] + 365] = False
    if ok.sum() < 5 * 365:
        return None
    # close the long-term balance: inflow factor so that inflow - withdrawal - evaporation = observed outflow
    us = common["us"]
    draw_t = c["draw"][common["month"]] * us
    area = c["par"][route.R_AREA] * 1e4
    evap_q = common["evap"] * 1e-3 * area / 86400.0
    need = c["obs"][ok].mean() + draw_t[ok].mean() + 0.8 * evap_q[ok].mean()
    f_in = float(np.clip(need / c["qin"][ok].mean(), 0.5, 2.0))
    case = Case(name, c["par"], c["draw"], c["qin"] * f_in, common["month"], common["evap"], us, c["obs"], c["v0"], c["t0"])
    qref = float(np.median(c["obs"][ok]))
    fixed = documented(name)
    cal = np.asarray(time < np.datetime64(SPLIT))
    val = ~cal
    have_val = (case.ok & val).sum() > 3 * 365 and (case.ok & cal).sum() > 5 * 365

    def obj(x, mask):
        return -case.score(case.sim(x, qref, fixed), mask)[0]

    out = dict(inflow_factor=f_in, qref=qref, n_days=int(ok.sum()), gauges=c["gauges"])
    if have_val:
        r = differential_evolution(obj, BOUNDS, args=(cal,), seed=seed, popsize=12, maxiter=60, tol=1e-4, polish=False)
        out["split_cal"] = case.score(case.sim(r.x, qref, fixed), cal)[1]
        out["split_val"] = case.score(case.sim(r.x, qref, fixed), val)[1]
    r = differential_evolution(obj, BOUNDS, args=(None,), seed=seed, popsize=12, maxiter=80, tol=1e-4, polish=False)
    rel = case.sim(r.x, qref, fixed).copy()
    out["fit"] = case.score(rel)[1]
    target, zb, zq, zw, tau = rule_arrays(r.x, qref, fixed)
    out.update(x=[float(v) for v in r.x], target=target.tolist(), zb=zb.tolist(), zq=zq.tolist(), zw=zw.tolist(), tau=float(tau),
               fixed=sorted(fixed))
    # the generic rule on the same inflow, for comparison
    h = common["human"]
    i = c["i"]
    par = c["par"].copy()
    par[route.R_TAU] = h["res_par"][i, route.R_TAU]
    v, rg = np.zeros(len(rel)), np.zeros(len(rel))
    route.res_sim(case.qin[c["t0"]:], case.month[c["t0"]:], case.evap[c["t0"]:], us[c["t0"]:], par, h["res_target"][i, 0],
                  h["res_zb"][i, 0], h["res_zq"][i, 0], h["res_zw"][i, 0], c["draw"], c["v0"], v[c["t0"]:], rg[c["t0"]:])
    out["generic"] = case.score(rg)[1]
    if verbose:
        sv = out.get("split_val", {})
        print(f"{name:22s} f_in {f_in:4.2f}  generic kge_sqrt {out['generic']['kge_sqrt']:5.2f} fdc {out['generic']['fdc_err']:4.2f}"
              f" | fitted {out['fit']['kge_sqrt']:5.2f} fdc {out['fit']['fdc_err']:4.2f}"
              f" | unseen years {sv.get('kge_sqrt', np.nan):5.2f} fdc {sv.get('fdc_err', np.nan):4.2f}"
              f" | q0 {zq[0, 0]:.3f} summer {zq[0, 6]:.3f} q1 {zq[1, 0]:.3f} q2 {zq[2, 0]:.3f} b {zb[0, 0]:.2f}/{zb[1, 0]:.2f}"
              f" target {target[0]:.2f}/{target[6]:.2f} tau {tau:.1f}", flush=True)
    return out


_SHARED = None


def _worker(name):
    cases, common = _SHARED
    return name, fit_one(name, cases[name], common)


def inflow():
    """Historical run with the rules now in force; inflow, volume and release of every reservoir."""
    from voda.model.basin import Basin
    from voda.model import project
    b = Basin(start="1961-01-01", end="2025-12-31")
    h = human.build(b)
    r = b.run(theta=project.load_theta(), human={k: v for k, v in h.items() if isinstance(v, np.ndarray)})
    rt, rr, t = h["res_table"], r["route"], r["time"]
    CACHE.mkdir(exist_ok=True)
    for k in ("res_in", "res_v", "res_rel"):
        pd.DataFrame(rr[k].T.astype(np.float32), index=t, columns=rt.name.values).to_parquet(CACHE / f"{k}_generic.parquet")
    w = b.area / b.area.sum()
    pd.DataFrame({"evap_mm": (b.PET * w[:, None]).sum(0) * 1.05 - (b.P * w[:, None]).sum(0)}, index=t).to_parquet(CACHE / "res_evap.parquet")
    b.gauge_series(r).astype(np.float32).to_parquet(CACHE / "gauges_generic.parquet")


def fit(only=None):
    cases, common = prepare()
    res = json.loads(OUT.read_text()) if OUT.exists() and only else {}
    todo = [n for n in cases if not only or n in only]
    global _SHARED
    _SHARED = (cases, common)
    import multiprocessing as mp
    with mp.get_context("fork").Pool(min(3, len(todo))) as pool:
        for name, o in pool.imap_unordered(_worker, todo):
            if o is not None:
                res[name] = o
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    rows = []
    for n, o in res.items():
        row = dict(reservoir=n, gauge=o["gauges"][0], years=round(o["n_days"] / 365.25, 1), inflow_factor=round(o["inflow_factor"], 2))
        for tag in ("generic", "fit", "split_val"):
            for k in ("kge_sqrt", "kge_log", "fdc_err", "season_err"):
                row[f"{tag}_{k}"] = round(o.get(tag, {}).get(k, np.nan), 3)
        rows.append(row)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(REPORT, index=False)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "fit"
    if cmd == "inflow":
        inflow()
    else:
        fit(sys.argv[2:] or None)
