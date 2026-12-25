"""How fast must small pools soak? The plan with pools that lose 50 (assumed so far), 10, 5, 2.5 and 1 mm a day into the ground when full.

    python -m voda.health.soaking     # data/results/health/soaking.csv, plan_slow_pools.csv

Measured small ponds: 1 to 10 mm a day (California, clay loam), 5.1 on average for 55 ponds in Alabama, 1.0 in North Dakota and Minnesota.
`fixed`: the plan as it is. `chosen anew`: the 197 catchments that can return get the cheapest mix for 90 % of the lost days again,
with the gain of pools alone run at that rate; all others keep the plan. `no pools`: from cheaper.py.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.model import health as H, levers, project

R = project.RES / "health"


def main():
    m, p = H.Model(which="most"), H.Plan(which="most")
    F = np.load(R / "plan_focus.npy")
    b = np.load(R / "plan_plan.npz")
    X0, i = b["X"].astype(float), H.MEASURES.index("pools")
    lost, w = p.today - p.ref60, p.km / p.km.sum()
    wf = p.km[F] / p.km[F].sum()
    nd = H.need(p)
    rows, keep = [], levers.RET_KINF

    def score(case, mm, X, o):
        won, a = p.today - o["dry"], p.annual(X)
        r = dict(case=case, mm_a_day=mm, days_basin=float(np.nansum(won * w)), days_focus=float((won[F] * wf).sum()), share_focus=float((won[F] * wf).sum() / (lost[F] * wf).sum()),
                 km90=float(p.km[F & (won >= 0.98 * nd)].sum()), km75=float(p.km[F & (won >= 0.75 * lost)].sum()), km50=float(p.km[F & (won >= 0.5 * lost)].sum()),
                 km30=float(np.nansum(o["km30"])), km30_today=float(np.nansum(p.z["today|0.000|km30"])), cost_focus=float(a[:, F].sum() / 1e6), pools_focus=float(a[i, F].sum() / 1e6), cost=float(a.sum() / 1e6))
        rows.append(r)
        print({k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()}, flush=True)

    X_ = lambda X: {k: X[j] for j, k in enumerate(H.MEASURES)}  # noqa: E731
    for mm in (50, 10, 5, 2.5, 1):
        levers.RET_KINF = mm / 1000 / H.POOL_DEPTH
        score("fixed", mm, X0, m.run(X_(X0)))
    for mm in (10, 5):
        levers.RET_KINF = mm / 1000 / H.POOL_DEPTH
        q, prev = H.Plan(which="most"), 0.0
        for l_, lv in enumerate(H.levels("pools")):
            g = np.nan_to_num(q.today - m.run({"pools": np.full(q.n, lv)})["dry"])
            q.gain[i, l_], prev = g - prev, g
        for r in range(4):
            X, got = q.pick(np.where(F, 0.9 * lost, 0.0))
            X[:, ~F] = X0[:, ~F]
            o = m.run(X_(X))
            ok = F & (got > 0.5)
            f = np.clip((q.today - o["dry"])[ok] / got[ok], 0.2, 1.5)
            q.c[ok] = 0.5 * q.c[ok] + 0.5 * f if r else f
        score("chosen anew", mm, X, o)
        if mm == 5:                                                               # the fallback plan by catchment, and what it does if pools soak fast after all
            c = p.annual(X)
            t = pd.DataFrame({"uid": np.arange(p.n), "can_return": F, "km_small": p.km, "dry_today": p.today, "dry_1960s": p.ref60, "dry_slow_pools": o["dry"]})
            for j, k in enumerate(H.MEASURES):
                t[f"{k}_qty"], t[f"{k}_mil"] = X[j] * p.pot[f"{k}_qty"].values, c[j] / 1e6
            t[F].drop(columns="can_return").round(3).to_csv(R / "plan_slow_pools.csv", index=False)
            levers.RET_KINF = keep
            score("chosen for 5 mm", 50, X, m.run(X_(X)))
    levers.RET_KINF = keep
    pd.DataFrame(rows).round(3).to_csv(R / "soaking.csv", index=False)


if __name__ == "__main__":
    main()
