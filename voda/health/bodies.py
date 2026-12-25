"""What each of the 279 official water bodies needs: one prescription per body.

    python -m voda.health.bodies          # data/results/health/bodies.csv, bodies_needs.csv

Official failures (draft plan 2027-2033, data/health/status) joined with this project's numbers for the catchments inside:
lost flow of small streams since the 1960s, source of the phosphorus, straightened and bare banks, soil loss, and what the
health plan does there.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.model import health as H, project

D = project.ROOT / "data/health"
OUT = project.RES / "health"


def main():
    b = pd.read_csv(D / "status/surface_bodies.csv").set_index("wb_id")
    s = pd.read_csv(D / "status/status_by_uid.csv").set_index("uid")
    z = np.load(OUT / "plan_health.npz")
    F = np.load(OUT / "plan_focus.npy")
    u = pd.DataFrame(dict(wb=s.wb_id.reindex(range(len(F))), km=z["km"], today=z["today"], plan=z["dry"], ref=z["ref60"], focus=F, area=z["area"], up=pd.read_parquet(project.ROOT / "data/model/units.parquet").set_index("uid").area_up_km2.values))
    q = pd.read_csv(D / "quality/units_quality.csv").set_index("uid")
    ch = pd.read_csv(D / "channels/unit_channels.csv").set_index("uid")
    so = pd.read_csv(D / "soils/soils_units.csv").set_index("uid")
    ba = pd.read_csv(D / "barriers/uid_table.csv").set_index("uid")
    u = u.join(q[["tp_pred", "tp_sewage_share", "no3n_pred", "pop", "tp_measured_2024_25"]]).join(ch[["stream_km", "straightened_km", "no_tree_km"]]).join(so[["arable_ha", "loss_arable_t"]]).join(ba[["n_weirs", "n_dams", "n_pond_dams"]])
    g = u.dropna(subset=["wb"]).groupby("wb")
    w = lambda c: g.apply(lambda d: np.nansum(d[c] * d.km) / d.km.sum() if d.km.sum() > 0 else np.nan, include_groups=False)  # noqa: E731
    o = b[["name", "subbasin", "kind", "river_km", "catchment_km2", "eco_2024", "chem_2024", "hydromorphology_2024", "failing_2024", "pressures_2024", "problems_2026", "lower_goal_draft4"]].copy()
    o["dry_today"], o["dry_1960s"], o["dry_plan"] = w("today"), w("ref"), w("plan")
    o["focus_km"] = g.apply(lambda d: d.km[d.focus].sum(), include_groups=False)
    o["people_share_of_p"] = g.apply(lambda d: d.tp_sewage_share[d.up.idxmax()], include_groups=False)          # at the outlet of the body
    for c in ("straightened_km", "stream_km", "no_tree_km", "loss_arable_t", "arable_ha", "n_weirs", "n_pond_dams", "pop"):
        o[c] = g[c].sum()
    f = lambda c: b[f"fail24_{c}"].fillna(0) == 1  # noqa: E731
    need = pd.DataFrame({
        "water": (o.dry_today - o.dry_1960s) >= 30,
        "nutrients": f("phosphorus") | f("nitrogen") | f("oxygen"),
        "shape": (b.hydromorphology_2024 >= 3),
        "heat": f("temperature"),
        "poisons": f("specific_pollutants") | f("priority_substances")}, index=b.index)
    o = o.join(need.add_prefix("needs_").astype(int))
    o["problems"] = need.sum(axis=1)
    # what to do first, from the numbers
    rx = []
    for i, r in o.iterrows():
        t = []
        if r.needs_nutrients:
            t.append("phosphorus out of sewage" if (r.people_share_of_p or 0) >= 0.5 else "soil care and wetlands against nutrients")
        if r.needs_water:
            t.append("bring small streams back" if r.focus_km > 0.25 * max(r.stream_km, 1) else "hold water: cheap steps")
        if r.needs_shape:
            t.append("open barriers, loosen the bed")
        if r.needs_heat:
            t.append("trees along banks")
        if r.needs_poisons:
            t.append("trace sources of poisons")
        rx.append("; ".join(t))
    o["prescription"] = rx
    o.reset_index().round(2).to_csv(OUT / "bodies.csv", index=False)
    n = need.sum().rename("bodies").to_frame()
    n["share"] = n.bodies / len(b)
    n.to_csv(OUT / "bodies_needs.csv")
    print(n.round(2).to_string())
    print("number of problems", o.problems.value_counts().sort_index().to_dict(), "of", len(o))
    print("nutrients: people first", int(((o.people_share_of_p >= .5) & need.nutrients).sum()), "fields first", int(((o.people_share_of_p < .5) & need.nutrients).sum()))
    print("combinations", need.value_counts().head(8))
    print("single problem", need[need.sum(axis=1) == 1].sum().to_dict())


if __name__ == "__main__":
    main()
