"""Price of one dry day less on one km of small stream, for every single measure, with the range the unit prices give.

    python -m voda.health.prices          # data/results/health/prices.csv, reference_check.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.model import health as H


def main():
    c = {k: H.Plan(cost=k, which="most") for k in ("low", "central", "high")}
    p = c["central"]
    rows = []
    for i, m in enumerate(H.MEASURES):
        for l_, lv in enumerate(H.levels(m)):
            won = (p.gain[i, : l_ + 1].sum(0) * p.km).sum()
            r = dict(measure=m, share=lv, days_won=won / p.km.sum())
            for k, q in c.items():
                cost = q.cost[i, : l_ + 1].sum()
                r[f"cost_mil_{k}"], r[f"price_{k}"] = cost / 1e6, cost / won if won > 0 else np.nan
            rows.append(r)
    t = pd.DataFrame(rows)
    t.round(3).to_csv(H.OUT / "prices.csv", index=False)
    print(t.groupby("measure", sort=False).first().round(2).to_string())
    rows = []
    for n in ("plan", "health", "most_back"):
        z = np.load(H.OUT / f"plan_{n}.npz")
        real = z["today"] - z["dry"]
        for ref, v in (("1961-1970", z["ref60"]), ("1961-1990", p.ref6190)):
            lost = z["today"] - v
            for f in (0.5, 0.9):
                ok = (lost >= H.NEED) & (real >= 0.98 * f * lost)
                rows.append(dict(plan=n, reference=ref, undone=f, catchments=int(ok.sum()), km=z["km"][ok].sum(), lost_km=z["km"][lost >= H.NEED].sum(),
                                 mean_lost=np.nansum(lost * z["km"]) / z["km"].sum(), mean_won=np.nansum(real * z["km"]) / z["km"].sum()))
    t = pd.DataFrame(rows)
    t.round(2).to_csv(H.OUT / "reference_check.csv", index=False)
    print(t.round(1).to_string())


if __name__ == "__main__":
    main()
