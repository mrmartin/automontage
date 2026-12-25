"""Where to begin: groups of neighbouring catchments whose small streams come back, ordered by how sure and cheap they are.

    python -m voda.health.start           # data/results/health/start_valleys.csv, start_units.csv

Neighbouring focus catchments make one valley group. For each: km of small stream, dry days in the 1960s, today and with
the plan, the smallest win among four versions of the model, price, amounts of each measure, landslides, who owns the
forest, protected land.
"""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd

from voda.model import health as H, project

D = project.ROOT / "data"


def main(plan="plan"):
    F = np.load(H.OUT / "plan_focus.npy")
    z = np.load(H.OUT / f"plan_{plan}.npz")
    pot = pd.read_parquet(D / "health/potential_most.parquet").set_index("uid")
    con = pd.read_csv(D / "health/constraints/constraints_units.csv").set_index("uid")
    r = pd.read_parquet(D / "model/reaches.parquet")
    g = gpd.read_file(D / "model/units.gpkg").set_index("uid").sort_index()
    won = {}
    for k in ("main", "split", "norain", "older"):
        d = np.load(H.OUT / f"robust_{k}.npz")
        won[k] = (d["today"] - d["plan"]) / np.maximum(d["today"] - d["ref60"], 1)
    t = pd.DataFrame(dict(km=z["km"], area=z["area"], today=z["today"], plan=z["dry"], ref=z["ref60"], cost=z["cost"].sum(0), undone_min=np.nanmin(list(won.values()), axis=0), undone_mean=np.nanmean(list(won.values()), axis=0)), index=pot.index)
    for i, k in enumerate(H.MEASURES):
        t[f"q_{k}"] = z["X"][i] * pot[f"{k}_qty"].values
        t[f"c_{k}"] = z["cost"][i]
    t = t.join(con[["chp", "river", "subbasin", "foreign_frac", "stability_class", "slides_pct", "forest_state_pct", "forest_municipal_pct", "forest_church_pct", "forest_private_pct", "protected_any_pct", "water_source_role"]])
    t = t[F]
    # neighbours: polygons that touch
    p = g.loc[t.index, ["geometry"]].copy()
    p["geometry"] = p.buffer(60)
    j = gpd.sjoin(p, p, predicate="intersects")
    par = {k: k for k in t.index}

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b in zip(j.index, j.iloc[:, -1]):
        par[find(a)] = find(b)
    t["group"] = [find(k) for k in t.index]
    names = r[r.uid.isin(t.index) & (r.name != "")].copy()
    rows = []
    for k, d in t.groupby("group"):
        w = d.km / d.km.sum()
        nm = names[names.uid.isin(d.index)].groupby("name").agg(l=("length_m", "sum"), a=("up_area_km2", "max")).sort_values("a", ascending=False)
        rows.append(dict(group=k, catchments=len(d), streams=", ".join(nm.index[:4]), river=d.river.mode().iloc[0] if d.river.notna().any() else "", km=d.km.sum(), area=d.area.sum(), abroad=float(np.average(d.foreign_frac.fillna(0), weights=d.area)),
                         today=(d.today * w).sum(), plan=(d.plan * w).sum(), ref=(d.ref * w).sum(), undone_min=(d.undone_min * w).sum(), cost_mil=d.cost.sum() / 1e6, czk_km_day=d.cost.sum() / ((d.today - d.plan) * d.km).sum(),
                         czk_km=d.cost.sum() / d.km.sum(), slides=np.average(d.slides_pct.fillna(0), weights=d.area), state_forest=np.average(d.forest_state_pct.fillna(0), weights=d.area), municipal=np.average(d.forest_municipal_pct.fillna(0), weights=d.area),
                         private=np.average(d.forest_private_pct.fillna(0), weights=d.area), protected=np.average(d.protected_any_pct.fillna(0), weights=d.area), **{f"q_{m}": d[f"q_{m}"].sum() for m in H.MEASURES}, **{f"c_{m}": d[f"c_{m}"].sum() / 1e6 for m in H.MEASURES}))
    v = pd.DataFrame(rows).sort_values("km", ascending=False)
    v["score"] = v.undone_min.rank(pct=True) + (-v.czk_km_day).rank(pct=True) + v.km.rank(pct=True)
    v.round(3).to_csv(H.OUT / "start_valleys.csv", index=False)
    t.round(3).to_csv(H.OUT / "start_units.csv")
    print(len(v), "groups;", v[v.catchments >= 3].shape[0], "of three or more catchments with", round(v.km[v.catchments >= 3].sum()), "of", round(v.km.sum()), "km")
    print(v[["catchments", "streams", "km", "area", "abroad", "today", "plan", "ref", "undone_min", "cost_mil", "czk_km_day", "slides", "state_forest", "municipal", "private", "protected"]].head(30).round(1).to_string())


if __name__ == "__main__":
    main()
