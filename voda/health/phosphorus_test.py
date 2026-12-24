"""Does the phosphorus model, fitted across places in 2019-2025, foresee what happened in time?

    python -m voda.health.phosphorus_test     # data/results/health/phosphorus_test.csv, phosphorus_test.json

Between 2002-2004 and 2007-2008 the phosphorus let out by sewage works in the basin fell from about 400 to 226 t a year.
For each river station sampled in both windows (measured, CHMI) the model gives the expected ratio of the two concentrations:
people's part scaled with the reported discharge (homes without a sewer unchanged) and with the flow of the years, land part unchanged.
Nothing is fitted here.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from voda.health import nutrients as N
from voda.model import project

A, B = (2002, 2003, 2004), (2007, 2008)
D = project.ROOT / "data"


def main():
    m = N.Quality()
    u = m.u
    s = pd.read_csv(D / "health/quality/stations.csv").set_index("id")
    y = pd.read_parquet(D / "health/quality/sw_yearly.parquet")
    y = y[(y.ind == "tp") & (y.n >= 6)]
    t = y.pivot_table(index="id", columns="year", values="mean")
    a, b = t.reindex(columns=A), t.reindex(columns=B)
    ok = (a.notna().sum(axis=1) >= 2) & (b.notna().sum(axis=1) >= 1)
    load = pd.read_csv(D / "health/quality/point_loads_yearly.csv").drop_duplicates("year").set_index("year").p_discharged
    h = pd.read_csv(project.ROOT / "data/results/tables/hist_basin_yearly.csv", index_col=0)
    col = [c for c in h.columns if "runoff" in c.lower() or c.lower().startswith("q")][0]
    f = h[col] / h[col].loc[2011:2025].mean()
    plants = m.up(N.PEOPLE_G * u["pop"].values * N.FAC * (1 - m.no_plant))
    homes = m.up(N.PEOPLE_G * u["pop"].values * N.FAC * m.no_plant)
    land = m.up(u.crop.values * N.LAND["tp"][0] + u.grass.values * N.LAND["tp"][1] + u.rest.values * N.LAND["tp"][2]) / m.A
    now = load.loc[2019:2025].mean()

    def c(year):
        return (plants * load.loc[year] / now + homes) / (m.Qm * f.loc[year] * 31.5576) + land
    C = {k: pd.Series(c(k), index=u.index) for k in A + B}
    r = s[ok[ok].index.intersection(s.index).size * [False]] if False else s.loc[ok[ok].index.intersection(s.index)].copy()
    g = lambda years, row: np.mean([C[k].loc[int(row.uid)] for k in years if np.isfinite(t.loc[row.name, k])])  # noqa: E731
    r["obs_a"], r["obs_b"] = a.mean(axis=1), b.mean(axis=1)
    # a station inside a large catchment is not at its outlet: only stations that drain most of it
    r = r[(r.area_up_km2 / u.area_up_km2.reindex(r.uid).values).between(0.7, 1.3)]
    r["mod_a"], r["mod_b"] = [g([k for k in A if k in t], x) for _, x in r.iterrows()], [g([k for k in B if k in t], x) for _, x in r.iterrows()]
    r["people_share"] = ((plants + homes) / (m.Qm * 31.5576) / ((plants + homes) / (m.Qm * 31.5576) + land))[[u.index.get_loc(int(k)) for k in r.uid]]
    r["obs"], r["mod"] = r.obs_b / r.obs_a, r.mod_b / r.mod_a
    lo, lm = np.log(r.obs), np.log(r["mod"])
    top = r.people_share >= r.people_share.median()
    q = dict(stations=len(r), discharge_a=float(load.loc[list(A)].mean()), discharge_b=float(load.loc[list(B)].mean()), flow_a=float(f.loc[list(A)].mean()), flow_b=float(f.loc[list(B)].mean()),
             median_ratio_measured=float(r.obs.median()), median_ratio_model=float(r["mod"].median()), spearman=float(lo.corr(lm, method="spearman")),
             measured_most_people=float(r.obs[top].median()), model_most_people=float(r["mod"][top].median()), measured_least_people=float(r.obs[~top].median()), model_least_people=float(r["mod"][~top].median()),
             fell=float((r.obs < 1).mean()), within_30pct=float((np.abs(lo - lm) < np.log(1.3)).mean()),
             level_ratio=float((r.mod_b / r.obs_b).median()), level_spearman=float(r.mod_b.corr(r.obs_b, method="spearman")))
    r[["name", "river", "uid", "area_up_km2", "people_share", "obs_a", "obs_b", "mod_a", "mod_b", "obs", "mod"]].round(4).to_csv(N.OUT / "phosphorus_test.csv")
    json.dump(q, open(N.OUT / "phosphorus_test.json", "w"), indent=1)
    print({k: round(v, 3) for k, v in q.items()})


if __name__ == "__main__":
    main()
