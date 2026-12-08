"""Multi-gauge calibration with DDS (Tolson & Shoemaker 2007).

    python -m voda.model.calibrate [n_iter] [seed]

Stage 1 (this module): global transfer-function coefficients are fitted to all gauges whose
upstream area is not materially controlled by reservoirs ("near-natural"), in the calibration
period only. Reservoirs and water use are added afterwards with their documented parameters
and evaluated - not tuned - at the remaining gauges.

Objective per gauge: 0.5*KGE(sqrt Q) + 0.3*KGE(log Q) + 0.2*KGE(Q), combined (weight 0.25) with
the year-to-year behaviour of the annual minimum 7-day flow (correlation and ratio of standard
deviations of its logarithm). Daily scores alone do not see whether dry years are dry enough.
The calibrated score is the mean over gauges (clipped at -0.5 so that one bad gauge cannot dominate).

Two fits are made:
  split-sample  python -m voda.model.calibrate 350 1          fitted on 1981-2010 only; 1962-1980 and
                2011-2025 are kept for testing (theta_split_sample.json)
  final         python -m voda.model.calibrate 250 5 final    fitted on 1966-2025, started from the
                split-sample result, with a penalty on drift: the ratio simulated/observed must not
                change between 1966-1990, 1991-2010 and 2011-2025 (for mean Q and mean sqrt Q).
                This is the parameter set used for the experiments (theta.json).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import params
from .basin import Basin, load_obs_q
from .metrics import kge

ROOT = Path(__file__).resolve().parents[2]
OUTDIR = ROOT / "data/model/calib"

SPINUP = "1976-01-01"
CAL = ("1981-01-01", "2010-12-31")
VAL1 = ("2011-01-01", "2025-12-31")
VAL0 = ("1962-01-01", "1980-12-31")
FINAL_SPINUP, FINAL = "1961-01-01", ("1966-01-01", "2025-12-31")
BLOCKS = (("1966-01-01", "1990-12-31"), ("1991-01-01", "2010-12-31"), ("2011-01-01", "2025-12-31"))
W_DRIFT = 1.0
W_LOW = 0.25       # weight of the year-to-year behaviour of annual minimum flow in the gauge score


def drift(sim: np.ndarray, obs: np.ndarray, blocks) -> float:
    """Spread (std of log) of the ratio simulated/observed across time blocks, mean of Q and sqrt Q."""
    out = []
    for f in (lambda x: x, np.sqrt):
        r = []
        for m in blocks:
            mm = m & np.isfinite(obs)
            if mm.sum() >= 5 * 365:
                r.append(np.log(max(f(sim[mm]).mean(), 1e-9) / max(f(obs[mm]).mean(), 1e-9)))
        out.append(np.std(r) if len(r) >= 2 else 0.0)   # NaN if the record has invalid values: such a gauge is skipped by nanmean
    return float(np.mean(out))


def annual_min7(x: np.ndarray, ystart: np.ndarray, valid_days=350) -> np.ndarray:
    """Lowest 7-day mean of each calendar year (NaN for years with fewer than valid_days values).
    x (nt,), ystart: index of the first day of each year plus the end."""
    ok = np.isfinite(x)
    c = np.cumsum(np.where(ok, x, 0.0))
    n = np.cumsum(ok)
    r = np.full(len(x), np.nan)
    r[6:] = (c[6:] - np.r_[0.0, c[:-7]]) / 7.0
    r[6:][(n[6:] - np.r_[0, n[:-7]]) < 7] = np.nan
    out = np.full(len(ystart) - 1, np.nan)
    for i in range(len(out)):
        a, z = ystart[i], ystart[i + 1]
        if ok[a:z].sum() >= valid_days:
            out[i] = np.nanmin(r[a:z])
    return out


def lowflow_years(sim7: np.ndarray, obs7: np.ndarray, floor: float) -> tuple[float, float]:
    """Year-to-year behaviour of the annual minimum flow: (correlation, ratio of standard deviations)
    of log(min7 + floor), simulated against observed."""
    m = np.isfinite(obs7) & np.isfinite(sim7)
    if m.sum() < 15:
        return np.nan, np.nan
    a, b = np.log(sim7[m] + floor), np.log(obs7[m] + floor)
    if b.std() < 1e-6 or a.std() < 1e-9:
        return np.nan, np.nan
    return float(np.corrcoef(a, b)[0, 1]), float(a.std() / b.std())


def gauge_score(sim: np.ndarray, obs: np.ndarray) -> float:
    return 0.5 * kge(sim, obs, "sqrt") + 0.3 * kge(sim, obs, "log") + 0.2 * kge(sim, obs)


def select_gauges(b: Basin, obs: pd.DataFrame, period, min_years=8, max_ctrl=0.10, min_area=3.0) -> pd.DataFrame:
    g = b.gauges.copy()
    ctrl = b.reservoir_control()
    g["ctrl"] = ctrl[g.uid.values]
    o = obs.loc[period[0]:period[1]]
    g["years"] = [o[i].notna().sum() / 365.25 if i in o else 0.0 for i in g.id]
    ok = (g.years >= min_years) & (g.ctrl <= max_ctrl) & (g.area_km2 >= min_area) & \
         ((g.area_ratio - 1).abs() < 0.15)
    return g[ok].reset_index(drop=True)


class Objective:
    def __init__(self, b: Basin, obs: pd.DataFrame, gauges: pd.DataFrame, period=CAL, spinup=SPINUP, blocks=None):
        self.b, self.g = b, gauges
        self.sel = b.upstream_mask(gauges.uid.values)
        i0 = int(np.searchsorted(b.time, pd.Timestamp(spinup)))
        i1 = int(np.searchsorted(b.time, pd.Timestamp(period[1]))) + 1
        self.ts = slice(i0, i1)
        self.t = b.time[self.ts]
        self.eval_mask = self.t >= pd.Timestamp(period[0])
        self.obs = obs.reindex(self.t)[gauges.id.values].values.T.astype(float)   # (ng, nt)
        self.n_eval = 0
        self.blocks = None if blocks is None else [np.asarray((self.t >= pd.Timestamp(a)) & (self.t <= pd.Timestamp(z)))
                                                   for a, z in blocks]
        # annual minimum flows of the evaluation years
        te = self.t[self.eval_mask]
        yrs = np.unique(te.year)
        self.ystart = np.r_[[int(np.searchsorted(te, pd.Timestamp(f"{y}-01-01"))) for y in yrs], len(te)]
        self.obs7 = [annual_min7(o[self.eval_mask], self.ystart) for o in self.obs]
        self.floor = [0.01 * np.nanmean(o[self.eval_mask]) for o in self.obs]
        self.last_lf = None

    def scores(self, theta) -> np.ndarray:
        res = self.b.run(theta, sel=self.sel, tslice=self.ts)
        sim = self.b.gauge_series(res, self.g)
        m = self.eval_mask
        out = np.empty(len(self.g))
        lf = np.full((len(self.g), 2), np.nan)
        for j, gid in enumerate(self.g.id.values):
            out[j] = gauge_score(sim[gid].values[m], self.obs[j][m])
            r, a = lowflow_years(annual_min7(sim[gid].values[m].astype(float), self.ystart, 0), self.obs7[j], self.floor[j])
            lf[j] = r, a
            if np.isfinite(r):
                out[j] = (1.0 - W_LOW) * out[j] + W_LOW * (1.0 - np.sqrt((r - 1.0) ** 2 + (a - 1.0) ** 2))
            if self.blocks is not None:
                out[j] -= W_DRIFT * drift(sim[gid].values, self.obs[j], self.blocks)
        self.n_eval += 1
        self.last_lf = lf
        return out

    def __call__(self, theta) -> float:
        s = self.scores(theta)
        return float(np.nanmean(np.clip(s, -0.5, None)))


def dds(obj, x0, lo, hi, n_iter=500, r=0.2, seed=0, log=None, fixed=None):
    """Maximise obj. Returns best x, best f, history."""
    rng = np.random.default_rng(seed)
    x_best = np.array(x0, float)
    f_best = obj(x_best)
    hist = [(0, f_best)]
    free = np.ones(len(x0), bool) if fixed is None else ~np.asarray(fixed)
    nfree = int(free.sum())
    t0 = time.time()
    for i in range(1, n_iter + 1):
        p = 1.0 - np.log(i) / np.log(n_iter) if n_iter > 1 else 1.0
        pick = (rng.random(len(x0)) < p) & free
        if not pick.any():
            pick[rng.choice(np.where(free)[0])] = True
        x = x_best.copy()
        step = r * (hi - lo) * rng.standard_normal(len(x0))
        x[pick] += step[pick]
        # reflect at bounds
        below, above = x < lo, x > hi
        x[below] = lo[below] + (lo[below] - x[below])
        x[above] = hi[above] - (x[above] - hi[above])
        x = np.clip(x, lo, hi)
        f = obj(x)
        if f > f_best:
            x_best, f_best = x, f
            hist.append((i, f_best))
        if log and (i % 10 == 0 or i == n_iter):
            log(f"iter {i}/{n_iter} best {f_best:.4f} ({time.time() - t0:.0f}s, {nfree} free)")
    return x_best, f_best, hist


def main(n_iter=400, seed=1, final=False):
    OUTDIR.mkdir(parents=True, exist_ok=True)
    spin, per = (FINAL_SPINUP, FINAL) if final else (SPINUP, CAL)
    b = Basin(start=spin, end=VAL1[1])
    obs = load_obs_q(spin, VAL1[1])
    g = select_gauges(b, obs, CAL)
    print("calibration gauges:", len(g), "| units simulated:", int(b.upstream_mask(g.uid.values).sum()), flush=True)
    obj = Objective(b, obs, g, period=per, spinup=spin, blocks=BLOCKS if final else None)
    x0 = params.DEFAULT.copy()
    prev = OUTDIR / "theta.json"
    if final and not (OUTDIR / "theta_split_sample.json").exists():
        (OUTDIR / "theta_split_sample.json").write_text(prev.read_text())
    if prev.exists():
        d = json.loads(prev.read_text())
        x0 = np.array([d["theta"].get(nm, df) for nm, df in zip(params.NAMES, params.DEFAULT)])
        x0 = np.clip(x0, params.LO, params.HI)
    t = time.time()
    f0 = obj(x0)
    print(f"start objective {f0:.4f} ({time.time() - t:.1f}s per run)", flush=True)
    x, f, hist = dds(obj, x0, params.LO, params.HI, n_iter=n_iter, seed=seed, log=lambda s: print(s, flush=True), fixed=params.FIXED)
    s = obj.scores(x)
    g["score"] = s
    g.to_parquet(OUTDIR / "calib_gauges.parquet", index=False)
    (OUTDIR / "theta.json").write_text(json.dumps(
        dict(theta=dict(zip(params.NAMES, [float(v) for v in x])), objective=f, n_gauges=len(g),
             period=per, fit="final, with drift penalty" if final else "split-sample", history=hist,
             n_iter=n_iter, seed=seed), indent=1))
    print("final", f, "median gauge score", float(np.nanmedian(s)))


if __name__ == "__main__":
    a = sys.argv[1:]
    main(int(a[0]) if a else 400, int(a[1]) if len(a) > 1 else 1, final=len(a) > 2 and a[2] == "final")
