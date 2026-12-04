"""Operating rules of the reservoirs, from documents and from observed releases.

Each reservoir gets a rule in the form the router understands (voda/model/route.py):
monthly target filling, two zone boundaries, a release per zone and month, and the share of
the direct withdrawal allowed per zone. Three sources, in this order of precedence:

1. documented values (data/human/reservoir_operation.csv) are fixed: the dispatch graph of
   Vranov (five regulation stages with their boundary levels and releases by month) and the
   winter drawdown of Brno; `documented` writes them to data/model/reservoir_rules_documented.json;
2. what the documents leave open is fitted to the observed outflow at the ČHMÚ gauge below
   the dam and to the observed storage (filling on the first of each month, 2020-2025): the
   reservoir is run on its own with the measured inflow where there is a gauge above the
   reservoir and the simulated inflow otherwise, scaled so that the long-term water balance
   closes with the observed outflow, and the open rule values are searched (differential
   evolution) for the best match of daily outflow, its duration curve, its seasonal course
   and the storage;
3. reservoirs with neither get the generic rule (voda/model/human.py: generic_rule), with
   the normal release capped at half the mean inflow.

    python -m voda.prep.res_rules documented # documented rules -> data/model/reservoir_rules_documented.json
    python -m voda.prep.res_rules inflow     # full historical run with the generic rules -> data/cache/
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
DOC = ROOT / "data/model/reservoir_rules_documented.json"
OPER = ROOT / "data/human/reservoir_operation.csv"
SERIES = ROOT / "data/human/reservoir_series.parquet"
W_STORE = 0.25               # weight of the observed storage in the fit, where there is any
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
    """Parameter vector -> target (12), zb (k-1,12), zq (k,12), zw (k), tau, with k = 3 zones
    unless documented arrays (fixed) bring more.
    x = [q_norm/qref, summer factor, q1/q0, q2/q1, b0, b1/b0, winter target, summer target, log10 tau,
         w1 (withdrawal share in zone 1), w2/w1]"""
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
        if "zq_shape" in fixed:                      # documented stages: boundaries, and the step of each stage
            shape = np.asarray(fixed["zq_shape"], float)      # between the first stage (level fitted) and the floor
            floor = float(fixed["zq_floor"])
            first = np.maximum(zq[0], floor)
            zq = np.minimum(floor + (first[None, :] - floor) * shape, np.asarray(fixed["zq_max"], float))
            zb = np.asarray(fixed["zb"], float)
            k = len(zq)
            zw = np.concatenate([zw, np.full(max(k - 3, 0), zw[-1])])[:k]
        if "zq_min" in fixed:                        # no release below the lowest one in the record (see fit_one)
            zq = np.maximum(zq, float(fixed["zq_min"]))
    return target, zb, zq, zw, tau


def pad(zb, zq, zw):
    """Rule arrays with k zones -> the router's NZONE zones (unused boundaries at -1)."""
    k = len(zq)
    b = np.full((route.NZONE - 1, 12), -1.0)
    b[:k - 1] = zb
    q = np.vstack([zq, np.repeat(zq[-1:], route.NZONE - k, 0)])
    w = np.concatenate([zw, np.full(route.NZONE - k, zw[-1])])
    return b, q, w


BOUNDS = [(0.15, 3.0), (0.6, 2.5), (0.2, 1.0), (0.2, 1.0), (0.05, 0.9), (0.0, 1.0), (0.4, 1.0), (0.6, 1.0),
          (-0.3, 1.8), (0.4, 1.0), (0.4, 1.0)]


class Case:
    """One reservoir (or system) with its inflow, observed release and fixed physical parameters."""

    def __init__(self, name, par, draw, qin, month, evap, use_scale, obs, v0, t0, fill_obs=None):
        self.name, self.par, self.draw = name, par.copy(), draw
        self.qin, self.month, self.evap, self.us = qin, month, evap, use_scale
        self.obs, self.v0, self.t0 = obs, v0, t0
        self.ok = np.isfinite(obs)
        self.ok[:t0 + 365] = False                    # first year after commissioning: filling
        self.v = np.zeros(len(qin))
        self.rel = np.zeros(len(qin))
        self.fill_obs = fill_obs                      # observed filling of the active storage (NaN where none)
        self.fok = np.isfinite(fill_obs) if fill_obs is not None else np.zeros(len(qin), bool)

    def sim(self, x, qref, fixed=None):
        target, zb, zq, zw, tau = rule_arrays(x, qref, fixed)
        zb, zq, zw = pad(zb, zq, zw)
        par = self.par.copy()
        par[route.R_TAU] = tau
        route.res_sim(self.qin[self.t0:], self.month[self.t0:], self.evap[self.t0:], self.us[self.t0:], par, target, zb,
                      zq, zw, self.draw, self.v0, self.v[self.t0:], self.rel[self.t0:])
        return self.rel

    def fill(self):
        """Simulated filling of the active storage in the last run."""
        return (self.v - self.par[route.R_VDEAD]) / (self.par[route.R_VSUP] - self.par[route.R_VDEAD])

    def score(self, rel, mask=None, storage=True):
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
        d = dict(kge_sqrt=k1, kge_log=k2, fdc_err=fd, season_err=seas, kge=kge(s, o))
        fm = self.fok if mask is None else (self.fok & mask)
        if storage and fm.sum() >= 24:               # mean absolute error of the filling, as a share of the active storage
            d["fill_err"] = float(np.abs(self.fill()[fm] - self.fill_obs[fm]).mean())
            total = (1 - W_STORE) * total + W_STORE * (1 - d["fill_err"] / 0.25)
        return total, d


def obs_storage() -> pd.DataFrame:
    """Observed filling of the active storage (0-1) on the first of each month, 2020-2025, by reservoir.
    The 2025 report uses new level-volume curves, so 2025 is derived from the level with the
    2020-2024 relation of the same reservoir."""
    s = pd.read_parquet(SERIES)
    s = s[s.time_step == "month_first_day"]
    m = s.pivot_table(index=["reservoir", "date"], columns="variable", values="value").reset_index()
    m["date"] = pd.to_datetime(m.date)
    out = {}
    for name, g in m.groupby("reservoir"):
        g = g.set_index("date").sort_index()
        f = g.filling_pct.copy() if "filling_pct" in g else pd.Series(np.nan, g.index)
        old = g[(g.index.year < 2025) & g.level_m.notna() & f.notna()].sort_values("level_m")
        new = g.index.year >= 2025
        if len(old) >= 12 and new.any():
            lv = g.level_m[new].clip(old.level_m.min(), old.level_m.max())
            f[new] = np.interp(lv, old.level_m.values, old.filling_pct.rolling(5, center=True, min_periods=1).mean().values)
        out[name] = f / 100.0
    return pd.DataFrame(out)


def inflow_gauges(b, res_table, obs) -> dict:
    """Gauge with observations on the way into each reservoir: the one upstream of the dam that
    covers the largest share (at least 60 %) of the reservoir's catchment."""
    g = b.gauges[b.gauges.id.isin(obs.columns)]
    out = {}
    for name, uid, area in zip(res_table.name, res_table.uid, b.area_up[res_table.uid.values]):
        best = None
        for gid, gu, ga in zip(g.id, g.uid, g.area_km2):
            if not (0.6 * area <= ga < 0.995 * area) or gu == uid:
                continue
            u = int(gu)
            while u >= 0 and u != uid:
                u = b.down[u]
            if u == uid and (best is None or ga > best[1]):
                best = (gid, ga)
        if best:
            out[name] = best[0]
    return out


def build_documented():
    """Documented rules -> data/model/reservoir_rules_documented.json.

    Vranov: the dispatch graph (Ministry of the Environment study 2025, graph 15). Lines RS1-RS5
    are given as levels at the start of each month, with a release for each zone and month.
    Checked against the levels and outflows of 2020-2025, the lines hold and the releases do
    not: the level follows line RS1 within a few per cent of the storage, while the outflow
    stays well below the tabulated values (median 3-6 m3/s where the table says 9), which are
    therefore read as ceilings. So line RS1 becomes the target filling, lines RS2-RS5 the zone
    boundaries, the tabulated releases the upper limits and the release of the last stage
    (3.40 m3/s) the floor; the level of the first stage is fitted and the stages between keep
    their tabulated position between the two. Levels
    become shares of the active storage with the level-volume relation of the water-management
    balance reports (2020-2024). The month takes the mean of the lines at its start and its end.
    Brno: the yearly drawdown to 225 m from 1 November, refill in March."""
    o = pd.read_csv(OPER)
    m = pd.read_parquet(SERIES)
    m = m[m.time_step == "month_first_day"].pivot_table(index=["reservoir", "date"], columns="variable", values="value").reset_index()
    m = m[pd.to_datetime(m.date).dt.year < 2025]
    doc = {}

    def frac_of_level(name, level):
        g = m[m.reservoir == name].dropna(subset=["level_m", "filling_pct"])
        r = o[o.reservoir == name]
        h0 = float(r[r.item == "dead_level"].value.iloc[0])
        h1 = float(r[r.item == "active_top_level"].value.iloc[0])
        h = np.concatenate([[h0, h1], g.level_m.values]) - h0
        f = np.concatenate([[0.0, 1.0], g.filling_pct.values / 100.0])
        w = np.concatenate([[30.0, 30.0], np.ones(len(g))])          # the two documented end points weigh more
        A = np.stack([h, h ** 2], 1)
        c = np.linalg.lstsq(A * w[:, None], f * w, rcond=None)[0]
        x = np.asarray(level, float) - h0
        return np.clip(c[0] * x + c[1] * x ** 2, 0.0, 1.0), float(np.abs(A @ c - f)[2:].max())

    v = o[(o.reservoir == "Vranov") & o.zone.astype(str).str.fullmatch(r"RS\d")]
    q = v[v.item == "zone_release"].pivot_table(index="zone", columns="month", values="value").sort_index()
    lv = v[(v.item == "zone_upper_level") & v.month.notna()].pivot_table(index="zone", columns="month", values="value").sort_index()
    fr, err = frac_of_level("Vranov", lv.values)
    fr = 0.5 * (fr + np.roll(fr, -1, axis=1))                        # line at the start of the month -> mean over the month
    fr = np.minimum.accumulate(fr, axis=0)                           # lines never cross
    qv = q.values
    floor = float(qv[-1].min())                                      # release of the last stage, 3.40 m3/s all year
    span = np.maximum(qv[1] - floor, 1e-9)
    doc["Vranov"] = dict(target=fr[0].round(4).tolist(), zb=fr[1:].round(4).tolist(),
                         zq_shape=np.clip((qv[1:] - floor) / span, 0, 1).round(4).tolist(), zq_floor=floor,
                         zq_max=qv[1:].round(3).tolist(),
                         source=str(v.source.iloc[0]), level_volume_max_err=round(err, 4),
                         note="dispatch graph: target = line RS1, zb = lines RS2-RS5 (share of active storage), "
                              "zq_max = tabulated releases of stages RS1-RS5, zq_floor = release of stage RS5, "
                              "zq_shape = position of each stage between the floor (0) and stage RS1 (1)")
    fb, _ = frac_of_level("Brno", [225.0])
    t = np.ones(12)
    t[[10, 11, 0, 1]] = round(float(fb[0]), 3)
    doc["Brno"] = dict(target=t.tolist(), source="pmo.cz press releases (winter level 225 m from 1 November, refill in March)",
                       note="yearly winter drawdown; share of active storage at 225 m from the level-volume relation")
    DOC.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    for k, d in doc.items():
        print(k, {a: (np.round(np.asarray(b), 2).tolist() if isinstance(b, list) else b) for a, b in d.items() if a in ("zb", "zq_shape", "target", "level_volume_max_err")})
    return doc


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
    fobs = obs_storage()
    gin = inflow_gauges(b, rt, obs)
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
        q = qin[name].astype(float)
        src = "simulated"
        if name in gin:                              # measured inflow, scaled to the simulated mean (the gauge
            qo = obs[gin[name]]                      # stands above the reservoir); gaps from the simulation
            both = qo.notna() & (np.arange(len(q)) >= t0)
            if both.sum() > 10 * 365:
                q = (qo * q[both].mean() / qo[both].mean()).fillna(q)
                src = f"{gin[name]} ({both.sum() / 365.25:.0f} years)"
        fo = fobs[name].reindex(qin.index).values.astype(float) if name in fobs.columns else None
        cases[name] = dict(i=i, j=j, par=par, draw=draw, qin=q.values, obs=o.values.astype(float), t0=t0, gauges=gl,
                           fill_obs=fo, inflow_source=src,
                           v0=float(par[route.R_VDEAD] + 0.8 * (par[route.R_VSUP] - par[route.R_VDEAD])))
    common = dict(month=month, evap=evap, us=h["use_scale"], time=qin.index, table=rt, human=h)
    return cases, common


def documented(name) -> dict:
    """Documented rule values of one reservoir as fixed arrays (empty if none). Filled from
    data/human/reservoir_operation.csv by build_documented(); see there for the mapping."""
    if DOC.exists():
        return json.loads(DOC.read_text()).get(name, {})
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
    case = Case(name, c["par"], c["draw"], c["qin"] * f_in, common["month"], common["evap"], us, c["obs"], c["v0"], c["t0"],
                c.get("fill_obs"))
    qref = float(np.median(c["obs"][ok]))
    fixed = dict(documented(name))
    # A fitted release is only tested where the record went. Where the reservoir was full all winter,
    # the winter release of the lower zones is free in the fit and can end far below anything the
    # operator ever released (Nové Mlýny: 3 m³/s against a published minimum of 8), which matters once
    # a drier climate takes the reservoir there. So no zone releases less than the 1st percentile of
    # the observed release; below that only an empty reservoir cuts the flow.
    fixed["zq_min"] = float(np.percentile(c["obs"][ok], 1))
    cal = np.asarray(time < np.datetime64(SPLIT))
    val = ~cal
    have_val = (case.ok & val).sum() > 3 * 365 and (case.ok & cal).sum() > 5 * 365

    def obj(x, mask):
        return -case.score(case.sim(x, qref, fixed), mask)[0]

    out = dict(inflow_factor=f_in, qref=qref, n_days=int(ok.sum()), gauges=c["gauges"], inflow_source=c["inflow_source"],
               release_floor=fixed["zq_min"])
    if have_val:
        r = differential_evolution(obj, BOUNDS, args=(cal,), seed=seed, popsize=12, maxiter=60, tol=1e-4, polish=False)
        out["split_cal"] = case.score(case.sim(r.x, qref, fixed), cal)[1]
        out["split_val"] = case.score(case.sim(r.x, qref, fixed), val)[1]
    r = differential_evolution(obj, BOUNDS, args=(None,), seed=seed, popsize=12, maxiter=80, tol=1e-4, polish=False)
    rel = case.sim(r.x, qref, fixed).copy()
    out["fit"] = case.score(rel)[1]
    target, zb, zq, zw, tau = rule_arrays(r.x, qref, fixed)
    out.update(x=[float(v) for v in r.x], target=target.tolist(), zb=zb.tolist(), zq=zq.tolist(), zw=zw.tolist(), tau=float(tau),
               fixed=sorted(k for k in fixed if k in ("target", "zb", "zq_shape")))
    if case.fok.any():                               # simulated against observed filling by calendar month
        fs = pd.DataFrame({"sim": case.fill()[case.fok], "obs": case.fill_obs[case.fok], "m": case.month[case.fok]})
        out["fill_by_month"] = fs.groupby("m")[["sim", "obs"]].median().round(3).values.tolist()
    # the generic rule on the same inflow, for comparison
    h = common["human"]
    i = c["i"]
    par = c["par"].copy()
    par[route.R_TAU] = h["res_par"][i, route.R_TAU]
    v, rg = np.zeros(len(rel)), np.zeros(len(rel))
    route.res_sim(case.qin[c["t0"]:], case.month[c["t0"]:], case.evap[c["t0"]:], us[c["t0"]:], par, h["res_target"][i, 0],
                  h["res_zb"][i, 0], h["res_zq"][i, 0], h["res_zw"][i, 0], c["draw"], c["v0"], v[c["t0"]:], rg[c["t0"]:])
    case.v[:] = v
    out["generic"] = case.score(rg)[1]
    if verbose:
        sv = out.get("split_val", {})
        print(f"{name:22s} f_in {f_in:4.2f}  generic kge_sqrt {out['generic']['kge_sqrt']:5.2f} fdc {out['generic']['fdc_err']:4.2f}"
              f" | fitted {out['fit']['kge_sqrt']:5.2f} fdc {out['fit']['fdc_err']:4.2f}"
              f" | unseen years {sv.get('kge_sqrt', np.nan):5.2f} fdc {sv.get('fdc_err', np.nan):4.2f}"
              f" | filling error {out['generic'].get('fill_err', np.nan):4.2f} -> {out['fit'].get('fill_err', np.nan):4.2f}"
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
    h = human.build(b, rules="generic")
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
        row = dict(reservoir=n, gauge=o["gauges"][0], years=round(o["n_days"] / 365.25, 1), inflow_factor=round(o["inflow_factor"], 2),
                   inflow_gauge=o.get("inflow_source", "simulated"), documented="+".join(o.get("fixed", [])))
        for tag in ("generic", "fit", "split_val"):
            for k in ("kge_sqrt", "kge_log", "fdc_err", "season_err", "fill_err"):
                row[f"{tag}_{k}"] = round(o.get(tag, {}).get(k, np.nan), 3)
        rows.append(row)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(REPORT, index=False)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "fit"
    if cmd == "inflow":
        inflow()
    elif cmd == "documented":
        build_documented()
    else:
        fit(sys.argv[2:] or None)
