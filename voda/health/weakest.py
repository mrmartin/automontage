"""Which single measure can sink the start? The plan in the six groups of valleys with one effect at a time at its weak or strong end.

    python -m voda.health.weakest     # data/results/health/weakest.csv

Same amounts, same money, observed climate. `pools silted`: pools take in water at a fifth and a twentieth of the usual rate (fine mud on the bed, ASSUMED).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.model import health as H, levers, project

R = project.RES / "health"
KEYS = dict(pools=("catch", "pool_ratio"), thin=("thin",), roads=("roads",), hedge=("hedge",), conv=("conv",), care=("care_rain", "care_awc", "cover_mm", "mulch"), stream=("v_quick", "v_k", "v_k_flysch", "v_wet"), drains=("drains",))


def main():
    m = H.Model(which="most")
    z = np.load(R / "plan_plan.npz")
    X = {k: z["X"][i].astype(float) for i, k in enumerate(H.MEASURES)}
    v = pd.read_csv(R / "start_valleys.csv")
    v = v[(v.abroad < 0.3) & (v.catchments >= 3)].sort_values("km", ascending=False).head(6)
    g = pd.read_csv(R / "start_units.csv")
    six = np.isin(np.arange(len(z["km"])), g[g.group.isin(v.group)].uid.values)
    w = z["km"][six] / z["km"][six].sum()
    lost = float(((z["today"] - z["ref60"])[six] * w).sum())
    rows = []

    def run(name, case, eff=None, X=X):
        o = m.run(X, eff=eff)
        won = float(((z["today"] - o["dry"])[six] * w).sum())
        rows.append(dict(measure=name, case=case, days_won=won, share_won=won / lost, km30=float(o["km30"][six].sum())))
        print(rows[-1], flush=True)

    run("all", "usual")
    for k, es in KEYS.items():
        for c, j in (("weak", 0), ("strong", 2)):
            run(k, c, {e: H.EFFECT[e][j] for e in es})
    keep = levers.RET_KINF
    for f in (0.2, 0.05):
        levers.RET_KINF = keep * f
        run("pools silted", f"{f:g}")
    levers.RET_KINF = keep
    run("pools", "none", X=X | {"pools": np.zeros(len(z["km"]))})
    pd.DataFrame(rows).round(3).to_csv(R / "weakest.csv", index=False)


if __name__ == "__main__":
    main()
