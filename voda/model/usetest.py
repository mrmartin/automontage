"""Does the history of water use explain the drying the model misses?

    python -m voda.model.usetest          # runs, then writes data/results/tables/use_history_*.csv

The actual system is run with several histories of water use (routing only; the runoff is the same):
  natural                 no reservoirs, no use
  use_2025_throughout     today's use in every year
  old_multiplier          one assumed multiplier on all use (the model before this test)
  sectors                 each sector follows its reported volumes (human.sector_history)
  sectors_people          + the distributed part of public supply follows the population of each unit
  wells_central           + wells below the reporting threshold, central estimate (this is the model now)
  wells_growth            + wells with the largest increase the estimates allow (low to 1990, high in 2025)
  early_low / early_high  as wells_central with other assumptions for 1961-1979, when there are no figures
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from . import human as hum, project, validate as V
from .basin import Basin

TAB = project.RES / "tables"
CASES = {
    "old_multiplier": dict(wells=None, sectors=False, move_people=False),
    "use_2025_throughout": "const",
    "sectors": dict(wells=None, move_people=False),
    "sectors_people": dict(wells=None),
    "wells_central": dict(wells="central"),
    "wells_growth": dict(wells="growth"),
    "early_low": dict(wells="central", early=dict(ps=0.35, ind=0.4, agr=0.05)),
    "early_high": dict(wells="central", early=dict(ps=0.7, ind=0.8, agr=0.4)),
}
MAIN = "wells_central"
SEC = 365.25 * 86400.0 / 1e6


def runs(b):
    theta = project.load_theta()
    warm = b.run(theta, tslice=slice(0, 3653))["state"]
    nat = b.run(theta, outputs=project.OUTPUTS, state=warm)
    sims = {"natural": b.gauge_series(nat).loc["1961-01-01":]}
    h0 = hum.build(b)
    tables = {}
    for name, kw in CASES.items():
        h = dict(h0)
        if kw == "const":
            h["use_scale"] = np.ones(len(b.time))
        else:
            h["hist"] = tables[name] = hum.use_tables(b, h, b.time, **kw)
        r = b.run(theta, human=project._routing(h), outputs=project.OUTPUTS, generated=nat)
        sims[name] = b.gauge_series(r).loc["1961-01-01":]
    return sims, tables, h0


def change(b, sims) -> pd.DataFrame:
    """Per gauge with a long record: change 1961-1990 -> 2011-2025 of mean, summer (Jun-Sep) and Q355 flow, in %."""
    obs = V.load_obs_q("1961-01-01", "2025-12-31")
    g = b.gauges.drop_duplicates("id").set_index("id")
    skip = V._artificial(b.gauges)
    q355 = lambda x: float(np.nanquantile(x, 1 - 355 / 365.25))      # noqa: E731
    pct = lambda z, a: 100 * (z / max(a, 1e-6) - 1)                  # noqa: E731
    summer = lambda s: s[(s.index.month >= 6) & (s.index.month <= 9)]      # noqa: E731
    rows = []
    for i in obs.columns:
        if i not in sims["natural"] or i in skip or i not in g.index:
            continue
        o1, o2 = obs[i].loc["1961":"1990"], obs[i].loc["2011":"2025"]
        if o1.notna().sum() < 25 * 365 or o2.notna().sum() < 12 * 365:
            continue
        row = dict(id=i, name=g.name[i], river=g.river[i], area_km2=g.area_km2[i], uid=int(g.uid[i]),
                   dq_obs=pct(o2.mean(), o1.mean()), dsum_obs=pct(summer(o2).mean(), summer(o1).mean()), dq355_obs=pct(q355(o2), q355(o1)))
        for k, s in sims.items():
            s1, s2 = s[i].loc["1961":"1990"].where(o1.notna().values), s[i].loc["2011":"2025"].where(o2.notna().values)
            row[f"dq_{k}"] = pct(s2.mean(), s1.mean())
            row[f"dsum_{k}"] = pct(summer(s2).mean(), summer(s1).mean())
            row[f"dq355_{k}"] = pct(q355(s2), q355(s1))
        rows.append(row)
    return pd.DataFrame(rows)


def summary(t) -> pd.DataFrame:
    cases = ["obs", "natural"] + list(CASES)
    big, small = t[t.area_km2 > 1000], t[t.area_km2 < 150]
    s = pd.DataFrame({"mean_flow": [t[f"dq_{k}"].median() for k in cases],
                      "summer_flow": [t[f"dsum_{k}"].median() for k in cases],
                      "q355": [t[f"dq355_{k}"].median() for k in cases],
                      "q355_over_1000km2": [big[f"dq355_{k}"].median() for k in cases],
                      "q355_under_150km2": [small[f"dq355_{k}"].median() for k in cases]}, index=cases)
    s.index.name = "case"
    s.attrs["n"] = (len(t), len(big), len(small))
    return s


def totals(b, T) -> pd.DataFrame:
    """Basin totals of the use tables by year, mil. m3."""
    ann = lambda a: (a * hum.MONTH_DAYS / 365.25).sum((1, 2)) * SEC      # noqa: E731
    d = pd.DataFrame({"groundwater": ann(T["gw_abs"]), "surface": ann(T["sw_abs"]), "from_reservoirs": ann(T["res_draw"]),
                      "returned": ann(T["sw_ret"])}, index=T["years"])
    d["not_returned"] = d.groundwater + d.surface + d.from_reservoirs - d.returned
    d.index.name = "year"
    return d


def cross_section(b, t, T) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Is the decline the model misses larger where more people live and more water is pumped upstream?"""
    py, pv = hum.population(b)
    ann = lambda a: (a * hum.MONTH_DAYS / 365.25).sum(-1) * SEC      # noqa: E731
    yrs = T["years"]
    net, gw = ann(T["gw_abs"]) + ann(T["sw_abs"]) - ann(T["sw_ret"]), ann(T["gw_abs"])

    def up(v):
        acc = v.astype(float).copy()
        for u in b.order:
            if b.down[u] >= 0:
                acc[b.down[u]] += acc[u]
        return acc
    A = up(b.area)
    P = {y: up(pv[:, list(py).index(y)]) for y in (1961, 2021)}
    e, l = (yrs >= 1961) & (yrs <= 1990), (yrs >= 2011)
    uid = t.uid.values
    t = t.copy()
    t["people_per_km2"] = P[2021][uid] / A[uid]
    t["population_change_pct"] = 100 * (P[2021][uid] / np.maximum(P[1961][uid], 1) - 1)
    t["builtup_pct"] = 100 * up(b.units.f_builtup.values * b.area)[uid] / A[uid]
    t["groundwater_pumped_mm"] = up(gw[l].mean(0))[uid] / A[uid] * 1000
    t["net_use_change_mm"] = (up(net[l].mean(0)) - up(net[e].mean(0)))[uid] / A[uid] * 1000
    t["gap_mean"] = t.dq_obs - t[f"dq_{MAIN}"]
    t["gap_q355"] = t.dq355_obs - t[f"dq355_{MAIN}"]
    rows = []
    for x in ("people_per_km2", "population_change_pct", "builtup_pct", "groundwater_pumped_mm", "net_use_change_mm"):
        r = dict(driver=x)
        for y in ("dq_obs", "dq355_obs", "gap_mean", "gap_q355"):
            rho, p = spearmanr(t[x], t[y])
            r[f"{y}_rho"], r[f"{y}_p"] = rho, p
        rows.append(r)
    return t, pd.DataFrame(rows)


def main():
    b = Basin("1960-01-01", "2025-12-31")
    sims, tables, h0 = runs(b)
    t = change(b, sims)
    s = summary(t)
    print("gauges:", s.attrs["n"])
    print(s.round(1).to_string())
    s.round(2).to_csv(TAB / "use_history_test.csv")
    tot = totals(b, tables[MAIN])
    for k in ("old_multiplier", "wells_growth"):
        tot[f"not_returned_{k}"] = totals(b, tables[k]).not_returned
    F = hum.sector_history(tot.index.values)
    tot = tot.join(F.attrs["volumes"].add_prefix("pm_")).join(hum.unregistered(tot.index.values).add_prefix("wells_lost_"))
    tot.round(2).to_csv(TAB / "use_history_totals.csv")
    print(tot.loc[[1961, 1970, 1980, 1990, 2000, 2010, 2020, 2025], ["groundwater", "surface", "from_reservoirs", "returned", "not_returned", "not_returned_old_multiplier"]].round(1).to_string())
    for a, z in ((1961, 1990), (1991, 2010), (2011, 2025)):
        print(f"not returned {a}-{z}: {tot.not_returned.loc[a:z].mean():.1f} mil m3/yr (growth case {tot.not_returned_wells_growth.loc[a:z].mean():.1f})")
    x, c = cross_section(b, t, tables[MAIN])
    x.round(3).to_csv(TAB / "use_history_gauges.csv", index=False)
    c.round(3).to_csv(TAB / "use_history_cross_section.csv", index=False)
    print(c.round(2).to_string(index=False))
    x["cls"] = pd.qcut(x.people_per_km2, 3, labels=["sparse", "middle", "dense"])
    print(x.groupby("cls", observed=True)[["people_per_km2", "dq_obs", f"dq_{MAIN}", "gap_mean", "dq355_obs", f"dq355_{MAIN}", "gap_q355"]].median().round(1).to_string())


if __name__ == "__main__":
    main()
