"""Where phosphorus dosing does the most for the streams: an order of places, best first.

    python -m voda.health.villages        # data/results/health/dosing_order.csv, dosing_curve.csv

Every catchment's plants are one candidate. Its value = sum over the streams below it of (length x fall of the phosphorus
concentration as a share of what is missing to the limit), for streams that can get under it. Best value per yearly cost first; after every 15 picks the concentrations
are worked out again. Concentrations come from nutrients.py (error of one stream: factor 2), so the order is a first
list for sampling at the outflow, not a decision.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.health import nutrients
from voda.model import project

OUT = project.RES / "health"
PE_YEAR = 158.0            # CZK per person and year (data/health/costs, p_removal_pe)
FIXED = 40_000.0           # CZK a year per place: dosing pump, tank, visits (ASSUMED), so that hamlets do not come first


def run(lim=0.15, lev="central"):
    q = nutrients.Quality()
    u = q.u
    n = len(u)
    pos = {i: k for k, i in enumerate(u.index)}
    down = np.array([pos.get(d, -1) for d in u.down])
    order = np.argsort(-u.area_up_km2.values)                      # from the mouth upwards
    km = u.river_len_m.fillna(0).values / 1000.0
    mix = u[["s0", "s1", "s2", "s3"]].values * nutrients.TODAY_OUT
    cut = 1.0 - np.minimum(np.array(nutrients.P_OUT[lev]) / nutrients.TODAY_OUT, 1.0)
    cut = (mix * cut).sum(1) / np.maximum(mix.sum(1), 1e-9)
    people = u["pop"].values * (1 - q.no_plant)
    saved = nutrients.PEOPLE_G * people * nutrients.FAC * cut      # t P a year
    big = u.s3.values > 0.5 * u[["s0", "s1", "s2", "s3"]].values.sum(1)
    cand = (people > 100) & ~big
    cost = people * PE_YEAR + FIXED
    done = np.zeros(n, bool)
    rows = []
    Q = q.Qm * 31.5576
    base = q.run(lev)["tp"]
    c = base.copy()
    cum = 0.0
    can = base - q.up(np.where(cand, saved, 0.0)) / Q <= lim          # streams that get under the limit when every place doses
    picks = []
    while (cand & ~done).any():
        over = c > lim
        rows.append(dict(places=int(done.sum()), mil_czk_a=cum / 1e6, t_p=float(saved[done].sum()), people=float(people[done].sum()), km_over=float(km[over].sum()), share_over=float(km[over].sum() / km.sum())))
        w = np.where(over & can, km / Q / np.maximum(base - lim, 0.005), 0.0)      # length won per g/s, all or nothing per stream
        W = w.copy()
        for i in order:                                             # weight of all streams below, own stretch included
            if down[i] >= 0:
                W[i] += W[down[i]]
        value = np.where(cand & ~done, W * saved / cost, -1)
        best = np.argsort(-value)[:15]
        best = best[value[best] > 0]
        if not len(best):
            break
        done[best] = True
        picks += [(int(u.index[b]), float(value[b])) for b in best]
        cum += cost[best].sum()
        load = q.up(np.where(done, saved, 0.0))
        c = base - load / Q
    d = pd.DataFrame(rows)
    p = pd.DataFrame(picks, columns=["uid", "value"])
    p["people"], p["t_p"], p["river"] = people[[pos[i] for i in p.uid]], saved[[pos[i] for i in p.uid]], u.river.reindex(p.uid).values
    p["order"] = np.arange(1, len(p) + 1)
    # how much of the gain survives the error of single predictions (factor 2, independent between catchments)
    rng = np.random.default_rng(1)
    err = np.exp(rng.normal(0, np.log(2.038), (400, n)))
    test = []
    sets = {"first 180": p.uid[:180], "first 360": p.uid[:360], "all with an effect": p.uid, "every place": u.index[cand]}
    pool = np.where(cand)[0]
    for k in range(20):
        sets[f"random 180 #{k}"] = u.index[rng.choice(pool, 180, replace=False)]
    for name, ids in sets.items():
        s_ = np.zeros(n)
        s_[[pos[i] for i in ids]] = 1
        fall = q.up(s_ * saved) / Q
        won = [float(km[(base * e > lim) & (base * e - fall <= lim)].sum()) for e in err]
        test.append(dict(places=name, n=len(ids), mil_czk_a=float((cost * s_).sum() / 1e6), t_p=float((saved * s_).sum()), km_if_predictions_hold=float(km[(base > lim) & (base - fall <= lim)].sum()),
                         km_with_error=float(np.mean(won)), km_low=float(np.quantile(won, .05)), km_high=float(np.quantile(won, .95))))
    t = pd.DataFrame(test)
    r = t[t.places.str.startswith("random")].mean(numeric_only=True)
    t = pd.concat([t[~t.places.str.startswith("random")], pd.DataFrame([dict(places="180 at random (mean of 20 draws)", **r)])])
    t.round(2).to_csv(OUT / "dosing_check.csv", index=False)
    print(t.round(1).to_string())
    return d, p


if __name__ == "__main__":
    d, p = run()
    d.round(3).to_csv(OUT / "dosing_curve.csv", index=False)
    p.round(4).to_csv(OUT / "dosing_order.csv", index=False)
    print(d.iloc[::12].round(2).to_string(), "\n", d.tail(1).round(2).to_string(), "\n", p.head(25).to_string())
