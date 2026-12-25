"""The plan as a work list: for every catchment what to do, how much of it, what it costs and what it brings.

    python -m voda.health.catchments     # data/results/health/plan_by_catchment.csv

Amounts are the central plan (by 2050), costs are usual prices of 2024 in thousand CZK a year. Winter water, weirs and pond outlets are single
works, not spread over catchments; ponds that can feed a stream are counted per catchment, their coordinates are in `ponds_below.csv`.
Results of one catchment are indicative: the model is firmer for groups of them.
"""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd

from voda.model import health as H, project

ROOT, OUT = project.ROOT, project.RES / "health"
D = ROOT / "data/health"
LAND = ["river plain", "lowland fields", "flysch hills", "highland", "wooded mountains"]
AMOUNT = {"thin": "forest_thinned_ha", "conv": "conifers_to_mixed_ha", "roads": "forest_with_mended_roads_ha", "care": "soil_care_ha", "hedge": "hedges_ha", "barley": "spring_barley_ha", "pools": "pools_m3",
          "unseal": "roofs_roads_to_ground_m2", "drains": "drains_held_back_ha", "pump": "groundwater_saved_m3_a"}


def main():
    pot = pd.read_parquet(D / "potential_most.parquet").set_index("uid")
    con = pd.read_csv(D / "constraints/constraints_units.csv").set_index("uid").reindex(pot.index)
    r = pd.read_parquet(ROOT / "data/model/reaches.parquet").set_index("rid")
    g = gpd.read_file(ROOT / "data/model/units.gpkg").set_index("uid").sort_index().reindex(pot.index)
    c = g.geometry.centroid.to_crs(4326)
    z, F, A = np.load(OUT / "plan_health.npz"), np.load(OUT / "plan_focus.npy"), np.load(OUT / "plan_living.npy")
    small = r.strahler <= 2
    km = r.length_m[small] / 1000

    def dry(run):
        return pd.read_parquet(OUT / f"full_{run}_reaches.parquet").dry_base.reindex(r.index)[small]
    now, then = dry("today"), dry("health")
    mean = lambda v: (v * km).groupby(r.uid[small]).sum() / km.groupby(r.uid[small]).sum()                      # noqa: E731
    alive = lambda v: km.where(v <= 30, 0).groupby(r.uid[small]).sum()                                          # noqa: E731
    nm = r[r.name != ""].groupby(["uid", "name"]).length_m.sum().reset_index().sort_values("length_m", ascending=False).drop_duplicates("uid").set_index("uid").name
    t = pd.DataFrame(index=pot.index)
    t["chp"], t["main_stream"], t["lon"], t["lat"] = con.chp, nm.reindex(t.index), c.x.round(4), c.y.round(4)
    t["area_km2"], t["share_abroad"] = z["area"], con.foreign_frac
    t["landscape"] = pd.read_csv(OUT / "landscape_units.csv").set_index("uid").landscape.reindex(t.index)
    if t.landscape.dtype != object:
        t["landscape"] = t.landscape.map(dict(enumerate(LAND)))
    t["role"] = np.select([F, A & ~F], ["back to the 1960s", "less drying"], "no extra water measures")
    t["small_streams_km"] = km.groupby(r.uid[small]).sum()
    t["dry_days_1960s"], t["dry_days_today"], t["dry_days_plan"] = z["ref60"], mean(now), mean(then)
    t["living_km_today"], t["living_km_plan"] = alive(now), alive(then)
    for k, name in AMOUNT.items():
        t[name] = z["X"][H.MEASURES.index(k)] * pot[f"{k}_qty"].values
    bank = pd.read_csv(D / "soils/slope_banks_units.csv").set_index("uid").reindex(t.index)
    t["grassed_banks_m2"], t["field_to_meadow_ha"] = bank.banks_m2, bank.meadow_ha
    s = pd.read_csv(OUT / "sited_streams_trees.csv").set_index("uid").reindex(t.index)
    t["streams_reshaped_km"], t["bank_trees_km"] = s.stream_km, s.tree_km
    t["pipes_opened_km"] = pd.read_csv(OUT / "pipes_units.csv").set_index("uid").pipe_km.reindex(t.index)
    from voda.health import nutrients
    t["people_for_phosphorus_dosing"] = np.asarray(nutrients.Quality().dosed()[1], float)
    p = pd.read_csv(OUT / "ponds_below.csv")
    t["ponds_that_can_feed_a_stream"] = p[p.alive_central].groupby("uid").size().reindex(t.index)
    t["landslide_pct"], t["protected_pct"], t["water_source"] = con.slides_pct, con.protected_any_pct, con.water_source_role
    u = pd.read_csv(OUT / "health_cost_units.csv").set_index("uid").reindex(t.index)
    t["cost_thousand_czk_a"] = u.sum(axis=1) * 1000
    num = t.select_dtypes("number").columns.difference(["lon", "lat"])
    zero = [q for q in num if q not in ("dry_days_1960s", "dry_days_today", "dry_days_plan")]
    t[zero] = t[zero].fillna(0)
    t[num] = t[num].round(1)
    big = ["pools_m3", "roofs_roads_to_ground_m2", "groundwater_saved_m3_a", "grassed_banks_m2", "people_for_phosphorus_dosing", "ponds_that_can_feed_a_stream", "cost_thousand_czk_a"]
    t[big] = t[big].round(0).astype(int)
    t["share_abroad"] = con.foreign_frac.fillna(0).round(2)
    t.to_csv(OUT / "plan_by_catchment.csv")
    print(t.groupby("role").agg(n=("area_km2", "size"), km=("small_streams_km", "sum"), today=("living_km_today", "sum"), plan=("living_km_plan", "sum"), cost=("cost_thousand_czk_a", "sum")).round(0).to_string())
    print(t.select_dtypes("number").sum().round(0).to_string())
    print(t.sort_values("cost_thousand_czk_a").iloc[[-1, 1500]].T.to_string())


if __name__ == "__main__":
    main()
