"""How many streams must be measured before the plan can be called right or wrong? Measured flows only, no model.

    python -m voda.health.loggers        # after speed.py; data/results/health/loggers.csv and .json

The plan is judged by dry days: streams with measures against untreated neighbours, before and after. Nothing was done at the ČHMÚ gauges, so
every "gain" found there is chance. Each undammed gauge under 100 km² gets the flow limit it falls below on 90 days a year (as dry as the core
area of the plan), and its yearly count of such days plays the logger. For every pair of gauges under 30 km apart the change of their
difference between `before` and `after` years is the error of one pair. `pooled` repeats it with all gauges at once, half of each neighbourhood
"treated" by lot, to see that errors shrink with the square root of the number of pairs.
Gauges stand on streams of 4 to 100 km²; the loggers will stand on smaller ones, whose errors may be larger.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.cluster.vq import kmeans2
from scipy.stats import norm

from voda.model import project

ROOT, OUT = project.ROOT, project.RES / "health"
DRY, AREA, FAR = 90, 100, 30                             # days a year, km2, km
SPANS = ((2, 3), (3, 5), (5, 5))                         # years before and after


def counts(dry=DRY):
    from voda.model.basin import Basin
    from voda.model.validate import _artificial
    q = pd.read_parquet(ROOT / "data/interim/obs/q_daily.parquet")
    st = pd.read_parquet(ROOT / "data/interim/obs/stations_q.parquet").set_index("id")
    b = Basin()
    g = b.gauges
    dams = pd.Series(b.reservoir_control()[g.uid.values], g.id.values)
    skip, n = _artificial(g), {}
    for k in q.columns:
        if k in skip or not st.area_km2.get(k, 1e9) < AREA or dams.get(k, 0) > 0.10:
            continue
        s = q[k]["1991":"2025"].dropna()
        c = s.groupby(s.index.year).size()
        s = s[s.index.year.isin(c.index[c > 350])]
        if s.index.year.nunique() >= 12:
            n[k] = (s < np.quantile(s, dry / 365.25)).groupby(s.index.year).sum()
    n = pd.DataFrame(n)
    xy = st.loc[n.columns, ["lon", "lat"]].values * [72.0, 111.0]
    return n, xy


def change(n, b, a):
    """Mean of `a` years after minus mean of `b` years before, for every possible start year."""
    y = n.index
    return pd.DataFrame({t: n.reindex(range(t + b, t + b + a)).mean(skipna=False) - n.reindex(range(t, t + b)).mean(skipna=False) for t in y if t + b + a - 1 <= y.max()}).T.values


def one_pair(n, xy, b, a):
    d, far, v = change(n, b, a), np.hypot(*(xy[:, None] - xy[None]).transpose(2, 0, 1)), []
    for i in range(len(xy)):
        for j in range(i):
            e = d[:, i] - d[:, j]
            e = e[np.isfinite(e)]
            if far[i, j] < FAR and len(e) > 3:
                v.append(np.mean(e**2))
    return float(np.sqrt(np.mean(v))), len(v)


def pooled(n, xy, b, a, seed=1):
    rng = np.random.default_rng(seed)
    _, cl = kmeans2(xy, 8, seed=3, minit="++")
    d, res, m = change(n, b, a), [], []
    for t in range(len(d)):
        for _ in range(100):
            df, w = [], []
            for c in range(8):
                ix = rng.permutation(np.flatnonzero((cl == c) & np.isfinite(d[t])))
                h = len(ix) // 2
                if h:
                    df.append(d[t, ix[:h]].mean() - d[t, ix[h:2 * h]].mean())
                    w.append(h)
            if sum(w) >= 12:
                res.append(np.average(df, weights=w))
                m.append(sum(w))
    return float(np.sqrt(np.mean(np.square(res)))), float(np.mean(m))


def main():
    v = pd.read_csv(OUT / "start_valleys.csv")                                      # the six groups shown in the deck
    v = v[(v.abroad < 0.3) & (v.catchments >= 3)].sort_values("km", ascending=False).head(6)
    gain = float(((v.today - v.plan) * v.km).sum() / v.km.sum())
    whole, early = gain, json.load(open(OUT / "speed.json"))["first three years"]["six groups|growing"]
    gain *= early                                                                   # what the first three years after the work bring (speed.py)
    print(v[["streams", "km", "today", "plan"]].round(1).to_string(), "\nexpected gain in the six groups", round(whole, 1), "of it in the first three years", round(gain, 1))
    n, xy = counts()
    out = dict(gauges=n.shape[1], gain_full=whole, early=early, gain=gain, mark=gain / 2, dry=DRY)
    rows = []
    for b, a in SPANS:
        e, k = one_pair(n, xy, b, a)
        p, m = pooled(n, xy, b, a)
        out[f"pair_{b}_{a}"], out["pairs"] = e, k
        out[f"pooled_{b}_{a}"] = p * np.sqrt(m)
        print(f"{b}+{a} years: error of one pair {e:.0f} days ({k} pairs); all gauges at once {p:.1f} days with {m:.0f} pairs, that is {p * np.sqrt(m):.0f} for one pair")
        for logs in range(10, 401, 10):
            se = e / np.sqrt(logs / 2)
            rows.append(dict(years=f"{b}+{a}", loggers=logs, error_days=se, wrong=norm.cdf(-gain / 2 / se), weak_stopped=norm.cdf((gain / 2 - 0.4 * gain) / se)))
    for dry in (60, 120):
        print("limit at", dry, "days: error of one pair, 2+3 years", round(one_pair(*counts(dry), 2, 3)[0], 1))
    t = pd.DataFrame(rows)
    t.round(4).to_csv(OUT / "loggers.csv", index=False)
    json.dump(out, open(OUT / "loggers.json", "w"), indent=1)
    print(t[t.loggers.isin([10, 60, 120, 180, 240, 300, 400])].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
