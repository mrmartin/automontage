"""Would less than a full return be a better start? Cost of the valleys that can return, against the share of the lost flow days they win back.

    python -m voda.health.cheaper     # data/results/health/cheaper.csv

The mix is chosen anew for every target (share of the dry days added since the 1960s that is undone) and run in the model; all other
catchments keep the plan. `no pools`: the same without small pools. Prices: usual ones of 2024; money to build by the ratio of each measure in health_costs.csv.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.model import health as H, project

R = project.RES / "health"


def main():
    p, m = H.Plan(which="most"), H.Model(which="most")
    F = np.load(R / "plan_focus.npy")
    base = np.load(R / "plan_plan.npz")
    v = pd.read_csv(R / "start_valleys.csv")
    v = v[(v.abroad < 0.3) & (v.catchments >= 3)].sort_values("km", ascending=False).head(6)
    g = pd.read_csv(R / "start_units.csv")
    six = np.isin(np.arange(p.n), g[g.group.isin(v.group)].uid.values)
    c = pd.read_csv(R / "health_costs.csv").set_index("what")
    ratio = np.array([c.invest_mil_central.get(k, 0) / c.mil_a_central[k] if c.mil_a_central.get(k, 0) > 0 else 0.0 for k in H.MEASURES])
    lost, pools = p.today - p.ref60, H.MEASURES.index("pools")
    rows = []

    def score(name, target, X, o):
        a = p.annual(X)
        for area, s in (("six groups", six), ("all that can return", F)):
            w = p.km[s] / p.km[s].sum()
            won = float(((p.today - o["dry"])[s] * w).sum())
            rows.append(dict(case=name, target=target, area=area, days_won=won, share_won=won / float((lost[s] * w).sum()), cost_mil_a=a[:, s].sum() / 1e6, invest_mil=float((a[:, s].sum(1) * ratio).sum() / 1e6),
                             pools_invest_mil=float(a[pools, s].sum() * ratio[pools] / 1e6), km30=float(o["km30"][s].sum()), km30_today=float(p.z["today|0.000|km30"][s].sum()),
                             **{f"c_{k}": a[i, s].sum() / 1e6 for i, k in enumerate(H.MEASURES)}))
        print(rows[-2] | {}, flush=True)

    score("plan", 0.9, base["X"].astype(float), {k: base[k] for k in ("dry", "km30")})
    for name, allowed in (("cheapest mix", None), ("no pools", [k != "pools" for k in H.MEASURES])):
        for t in (0.9, 0.8, 0.7, 0.6, 0.5, 0.35):
            q = H.Plan(which="most")
            nd = np.where(F, t * lost, 0.0)
            for r in range(4):                                                    # as Plan.solve, with the plan kept elsewhere
                X, got = q.pick(nd, allowed=allowed)
                X[:, ~F] = base["X"][:, ~F]
                o = m.run({k: X[i] for i, k in enumerate(H.MEASURES)})
                ok = F & (got > 0.5)
                f = np.clip((q.today - o["dry"])[ok] / got[ok], 0.2, 1.5)
                q.c[ok] = 0.5 * q.c[ok] + 0.5 * f if r else f
            score(name, t, X, o)
    pd.DataFrame(rows).round(3).to_csv(R / "cheaper.csv", index=False)


if __name__ == "__main__":
    main()
