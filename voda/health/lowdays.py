"""Measured only, no model: how many days a year do the rivers run below what used to be their ten rarest low days?

    python -m voda.health.lowdays        # data/results/health/low_days.csv and .json

For every gauge the flow exceeded on 355 days a year in the base years (by construction about 10 days a year are lower) is compared with the
daily flow of 2011-2025. Gauges below large dams are shown apart: the dams hold their low flow up. ČHMÚ open data, daily flow.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.model import project

ROOT, OUT = project.ROOT, project.RES / "health"
BASES = {"1961-1970": 8, "1961-1990": 20}      # base years: whole years needed
NOW, NEED = ("2011", "2025"), 10
DAM = 0.10                                     # storage above the gauge over yearly flow; more counts as "below dams" (as in the calibration)


def main():
    q = pd.read_parquet(ROOT / "data/interim/obs/q_daily.parquet")
    st = pd.read_parquet(ROOT / "data/interim/obs/stations_q.parquet").set_index("id")
    from voda.model.basin import Basin
    from voda.model.validate import _artificial
    bas = Basin()
    g = bas.gauges.copy()
    skip = _artificial(g)                                                     # canals and transfer gauges
    ctrl = pd.Series(bas.reservoir_control()[g.uid.values], g.id.values)
    rows = []
    for k in q.columns:
        if k in skip:
            continue
        s = q[k].dropna()
        whole = s.groupby(s.index.year).size() > 350
        whole = whole.index[whole]
        now = s[NOW[0]:NOW[1]]
        now = now[now.index.year.isin(whole)]
        if now.index.year.nunique() < NEED:
            continue
        for b, need in BASES.items():
            old = s[b[:4]:b[-4:]]
            old = old[old.index.year.isin(whole)]
            if old.index.year.nunique() < need:
                continue
            lim = np.quantile(old, 10.25 / 365.25)
            rows.append(dict(id=k, base=b, name=st.name.get(k), river=st.river.get(k), area_km2=st.area_km2.get(k), limit=lim, days_old=(old < lim).mean() * 365.25, days_now=(now < lim).mean() * 365.25,
                             zero_old=(old <= 0.001).mean() * 365.25, zero_now=(now <= 0.001).mean() * 365.25))
    d = pd.DataFrame(rows)
    d["dams"] = ctrl.reindex(d.id).values
    d.round(3).to_csv(OUT / "low_days.csv", index=False)
    for b, x in d.groupby("base"):
        for n, y in (("all", x), ("without dams", x[~(x.dams > DAM)]), ("below dams", x[x.dams > DAM]), ("without dams, under 100 km2", x[~(x.dams > DAM) & (x.area_km2 < 100)])):
            if len(y):
                print(b, n, "gauges", len(y), "days now: median", round(y.days_now.median(), 1), "quarters", y.days_now.quantile([.25, .75]).round(1).tolist(), "more than doubled", int((y.days_now > 20).sum()), "fewer", int((y.days_now < y.days_old).sum()),
                      "zero days", round(y.zero_old.mean(), 2), round(y.zero_now.mean(), 2), "gauges with zero days", int((y.zero_old > .1).sum()), int((y.zero_now > .1).sum()))

    x = d[(d.base == "1961-1990") & ~(d.dams > DAM)]
    pd.Series(dict(gauges=len(x), median=float(x.days_now.median()), doubled=int((x.days_now > 20).sum()), fewer=int((x.days_now < x.days_old).sum()), q25=float(x.days_now.quantile(.25)), q75=float(x.days_now.quantile(.75)))).to_json(OUT / "low_days.json")


if __name__ == "__main__":
    main()
