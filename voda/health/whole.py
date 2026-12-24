"""The whole health plan: water, sewage, soil, shade, river shape, flood plain in one table of amounts, prices and effects.

    python -m voda.health.whole build        # adds the other parts to the water plan -> data/results/health/plan_health.npz
    python -m voda.health.whole score        # signs of health today and after the plan -> data/results/health/health_*.csv

The water plan comes from voda.model.health (focus). Amounts of the other parts are choices of this study, set where the
need is largest for the money; prices are in data/health/costs, effects in data/health/evidence, soils and nutrients.py.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from voda.model import core, health as H, project

D = project.ROOT / "data/health"
OUT = project.RES / "health"
SOIL_SHARE = 0.8           # of the arable land in the catchments with the most erosion (priority A and B)
DRAIN_SHARE = 0.45         # of the drained land on gentle slopes: outflow held back
LOWTECH_KM = 2000.0        # straightened small streams helped with wood, stones and beavers
REBUILT_KM = 300.0         # small streams rebuilt with machines
FLOOD_HA = 5000.0          # flood plain opened again, of about 29,700 ha behind dikes
SHADE_KM = 5839.0          # streams without a tree on either bank (satellite map, an undercount)
STRIP_HA_PER_KM = 2.0      # 10 m on both banks
WEIRS, WEIR_M = 10, 2.5    # height ASSUMED, no register of heights could be read
DOSING_BELOW = 20000       # places with fewer people than this
# winter river water soaked into gravel plains: 90 ha of basins, 49 mil. m3 a year (data/health/winterwater); price ASSUMED:
WINTER = dict(m2=9.0e5, m3=48.8e6, m2_price=(6.0, 10.0, 14.0), m3_price=(0.5, 1.5, 3.0))     # swale price per m2 and year; pumping, pipes, care per m3


def price(key):
    p = pd.read_csv(D / "costs/unit_costs.csv").set_index("key").loc[key]
    return np.array([p.annual_low, p.annual_central, p.annual_high], float), np.array([p.invest_low, p.invest_central, p.invest_high], float)


def shares():
    """Shares by catchment of the parts that are not in the water plan."""
    pot = pd.read_parquet(D / "potential_most.parquet").set_index("uid")
    soil = pd.read_csv(D / "soils/soils_units.csv").set_index("uid").reindex(pot.index)
    ch = pd.read_csv(D / "channels/unit_channels.csv").set_index("uid").reindex(pot.index)
    F = pd.Series(np.load(OUT / "plan_focus.npy"), pot.index)
    first = soil.soil_care_priority.isin(["A", "B"]).values
    km = pot.stream_qty.where(~F, 0.0)                                  # not where the last drops count: the wet strip drinks in summer
    km = km * (LOWTECH_KM + REBUILT_KM) / km.sum()
    return pot, soil, ch, F, first, km


def build():
    pot, soil, ch, F, first, km = shares()
    z = np.load(OUT / "plan_plan.npz")
    X = z["X"].astype(float).copy()
    i = {k: n for n, k in enumerate(H.MEASURES)}
    X[i["care"], first] = np.maximum(X[i["care"], first], SOIL_SHARE / pot.care_share.values[first])
    X[i["drains"]] = np.maximum(X[i["drains"]], DRAIN_SHARE)
    X[i["stream"]] = np.maximum(X[i["stream"]] * 0, (km / pot.stream_qty.replace(0, np.nan)).fillna(0).clip(0, 1).values)
    p, m = H.Plan(which="most"), H.Model(which="most")
    o = m.run({k: X[n] for n, k in enumerate(H.MEASURES)})
    H.save_plan("health", p, X, o, H.need(p))
    # the same without the rebuilt streams: what the wetter strips cost in dry days
    Y = X.copy()
    Y[i["stream"]] = 0
    H.save_plan("health_nostream", p, Y, m.run({k: Y[n] for n, k in enumerate(H.MEASURES)}), H.need(p))


def score():
    from voda.health import nutrients
    pot, soil, ch, F, first, km = shares()
    z = np.load(OUT / "plan_health.npz")
    X = {k: z["X"][n] for n, k in enumerate(H.MEASURES)}
    q = nutrients.Quality()
    u = q.u
    towns = u.attrs["towns"]
    ppl = float(towns.people.iloc[:3].sum()) * (1 - 0.1)
    # --- amounts and prices
    rows = []

    def add(part, what, amount, unit, key=None, a=None, inv=None):
        a_, i_ = price(key) if key else (np.array(a, float), np.array(inv, float))
        rows.append(dict(part=part, what=what, amount=amount, unit=unit, mil_a_low=amount * a_[0] / 1e6, mil_a_central=amount * a_[1] / 1e6, mil_a_high=amount * a_[2] / 1e6,
                         invest_mil_low=amount * i_[0] / 1e6, invest_mil_central=amount * i_[1] / 1e6, invest_mil_high=amount * i_[2] / 1e6))

    from voda.health.potential import PRICE
    pr = PRICE | {"pump": "replace_groundwater"}
    unit = dict(conv="ha", thin="ha", care="ha", hedge="ha", barley="ha", pools="m3", unseal="m2", drains="ha", pump="m3 a year", roads="ha")
    for k in H.MEASURES:
        if k == "stream":
            continue
        add("water" if k not in ("care", "drains") else ("soil" if k == "care" else "nitrate"), k, float((X[k] * pot[f"{k}_qty"].values).sum()), unit[k], pr[k])
    add("water", "winter river water into gravel plains", 1, "scheme", a=[WINTER["m2"] * x + WINTER["m3"] * y for x, y in zip(WINTER["m2_price"], WINTER["m3_price"])], inv=[WINTER["m2"] * x for x in (150, 200, 260)])
    add("sewage", "phosphorus dosing at small plants", ppl, "people", "p_removal_pe")
    add("shape", "streams helped with wood and beavers", LOWTECH_KM, "km", "stream_lowtech")
    add("shape", "streams rebuilt", REBUILT_KM, "km", "stream_small")
    add("shape", "weirs passable", WEIRS * WEIR_M, "m of height", "fish_pass")
    add("shape", "flood plain opened", FLOOD_HA, "ha", "dike_setback")
    add("shade", "trees along bare banks", SHADE_KM * STRIP_HA_PER_KM, "ha", "riparian_trees")
    c = pd.DataFrame(rows)
    c.round(1).to_csv(OUT / "health_costs.csv", index=False)
    print(c.round(0).to_string())
    g = c.groupby("part").sum(numeric_only=True)
    print(g.filter(like="mil").round(0).to_string(), "\nsum", c.filter(like="mil").sum().round(0).to_dict())
    # --- nutrients
    care = np.clip(X["care"] * pot.care_share.values, 0, 1)
    drains = np.clip(X["drains"] * pot.drains_share.values, 0, 1)
    fl = (ch.floor_1m_streams_over_5km2_km2.fillna(0) * (u.area_up_km2.values > 300)).values
    wet = X["pools"] * pot.pools_qty.values / 0.5 / 1e4 + FLOOD_HA * fl / fl.sum()                # ha: pools at 0.5 m, flood plain
    dq = np.zeros(len(u))
    small = u.attrs["towns"].index
    dose = (u[["s0", "s1", "s2"]].sum(axis=1) / u[["s0", "s1", "s2", "s3"]].sum(axis=1)).fillna(1.0).values
    shade = (ch.no_tree_km / ch.stream_km).fillna(0).clip(0, 1).values
    r = []
    for name, kw in (("today", {}), ("dosing", dict(dosing=dose)), ("soil care", dict(care=care)), ("drains", dict(drains=drains)), ("wetlands and flood plain", dict(wetland_ha=wet)),
                     ("plan", dict(dosing=dose, care=care, drains=drains, wetland_ha=wet, buffers=shade)),
                     ("plan and every home connected", dict(dosing=dose, sewers=1.0, care=care, drains=drains, wetland_ha=wet, buffers=shade))):
        for lev in (("central",) if name == "today" else ("low", "central", "high")):
            r.append(dict(case=name, effect=lev, **q.score(q.run(lev, dq=dq, **kw))))
    r = pd.DataFrame(r)
    r.to_csv(OUT / "health_nutrients.csv", index=False)
    print(r.to_string())
    # --- soil
    loss = soil.loss_arable_t.fillna(0).values
    s = {lev: float((loss * (1 - care * cut)).sum() / loss.sum()) for lev, cut in nutrients.CARE_EROSION.items()}
    print("soil loss left", s, "care ha", (care * soil.arable_ha.fillna(0)).sum(), "share of arable", (care * soil.arable_ha.fillna(0)).sum() / soil.arable_ha.sum())
    print("wetland and flood plain ha", wet.sum(), "shaded share of bare", shade.mean())
    pd.Series(dict(soil_left_low=s["low"], soil_left_central=s["central"], soil_left_high=s["high"], wet_ha=float(wet.sum()), people_dosing=ppl)).to_json(OUT / "health_signs.json")


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
