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
# soil care: every field that loses more than 9 t/ha a year (limit of the Czech erosion decree), voda/health/targets.py
DRAIN_SHARE = 0.30         # of the drained land on gentle slopes: outflow held back (what voda/health/potential.py allows by 2050)
LOWTECH_KM = 2000.0        # straightened small streams helped with wood, stones and beavers
REBUILT_KM = 300.0         # small streams rebuilt with machines
FLOOD_HA = 5000.0          # flood plain opened again, of about 29,700 ha behind dikes
SHADE_KM = 5839.0          # streams without a tree on either bank (satellite map, an undercount)
STRIP_HA_PER_KM = 2.0      # 10 m on both banks
WEIRS, WEIR_M = 10, 2.5    # height ASSUMED, no register of heights could be read
DOSING_BELOW = 20000       # places with fewer people than this
# winter river water soaked into gravel plains: 49 mil. m3 a year (data/health/winterwater). Price per m3 with capital in it: mean of 11 schemes
# abroad 0.24 USD (Ross 2022, search extract), low and high ASSUMED around it; Czech pilots were far dearer (data/health/costs)
WINTER_M3, WINTER_CZK = 48.8e6, (2.0, 5.5, 17.0)
CAPITAL, ANNUITY = 2 / 3, 0.051                                      # share of that price that is capital (ASSUMED), 3 % over 30 years
PONDS = "ponds_cases.csv"                                            # water let out of existing ponds (voda/health/ponds.py)
FIXED_DOSING = 40_000.0    # CZK a year per place: visits, tank (ASSUMED), as in villages.py

def price(key):
    p = pd.read_csv(D / "costs/unit_costs.csv").set_index("key").loc[key]
    return np.array([p.annual_low, p.annual_central, p.annual_high], float).clip(0), np.array([p.invest_low, p.invest_central, p.invest_high], float) * p.index_to_2024


def shares():
    """Shares by catchment of the parts that are not in the water plan."""
    pot = pd.read_parquet(D / "potential_most.parquet").set_index("uid")
    soil = pd.read_csv(D / "soils/soils_units.csv").set_index("uid").reindex(pot.index)
    ch = pd.read_csv(D / "channels/unit_channels.csv").set_index("uid").reindex(pot.index)
    F = pd.Series(np.load(OUT / "plan_focus.npy"), pot.index)
    worst = pd.read_csv(D / "soils/worst_fields_units.csv").set_index("uid").reindex(pot.index)
    first = worst.share_ha.fillna(0).values
    # streams get their shape back where that costs no living stream: the wet strip beside a restored stream drinks in summer, so not in the
    # catchments the water plan works in, nor where the single-measure run lost streams with under 30 dry days; wettest streams first
    one, lv, top = np.load(OUT / "singles_most.npz"), "0.667", 2 / 3
    lost = one["today|0.000|km30"] - one[f"stream|{lv}|km30"]
    ok = ~F.values & ~np.load(OUT / "plan_living.npy") & (pot.stream_qty.values > 0) & (lost <= 0.02 * pot.stream_qty.values * top)
    room = pd.Series(np.where(ok, pot.stream_qty.values * top, 0.0), pot.index)
    order = np.argsort(np.where(ok, np.nan_to_num(one["today|0.000|dry"], nan=1e3), 1e9), kind="stable")
    before = np.cumsum(room.values[order]) - room.values[order]
    km = pd.Series(0.0, pot.index)
    km.iloc[order] = np.clip(LOWTECH_KM + REBUILT_KM - before, 0, room.values[order])
    return pot, soil, ch, F, first, km


def streamtest():
    """The water plan with two thirds of the room for stream restoration used everywhere else: run it in the six future climates
    (python -m voda.model.health future plan,streamtest i) to see where restored streams stay alive."""
    pot = pd.read_parquet(D / "potential_most.parquet").set_index("uid")
    z = dict(np.load(OUT / "plan_plan.npz"))
    X = z["X"].astype(np.float32).copy()
    n = H.MEASURES.index("stream")
    ok = ~np.load(OUT / "plan_focus.npy") & ~np.load(OUT / "plan_living.npy") & (pot.stream_qty.values > 0)
    X[n] = np.where(ok, np.maximum(X[n], 2 / 3), X[n])
    np.savez(OUT / "plan_streamtest.npz", **(z | dict(X=X)))
    print("catchments", int(ok.sum()), "km restored", round(float((X[n] * pot.stream_qty.values).sum())))


def build():
    pot, soil, ch, F, first, km = shares()
    z = np.load(OUT / "plan_plan.npz")
    X = z["X"].astype(float).copy()
    i = {k: n for n, k in enumerate(H.MEASURES)}
    X[i["care"]] = np.maximum(X[i["care"]], np.minimum(first / pot.care_share.values, 1.0))
    X[i["drains"]] = np.maximum(X[i["drains"]], DRAIN_SHARE)
    X[i["stream"]] = np.maximum(X[i["stream"]], (km / pot.stream_qty.replace(0, np.nan)).fillna(0).clip(0, 1).values)
    p, m = H.Plan(which="most"), H.Model(which="most")
    o = m.run({k: X[n] for n, k in enumerate(H.MEASURES)})
    H.save_plan("health", p, X, o, H.need(p))
    # the same without the rebuilt streams: what the wetter strips cost in dry days
    Y = X.copy()
    Y[i["stream"]] = z["X"][i["stream"]]
    H.save_plan("health_nostream", p, Y, m.run({k: Y[n] for n, k in enumerate(H.MEASURES)}), H.need(p))


def score():
    from voda.health import nutrients
    pot, soil, ch, F, first, km = shares()
    z = np.load(OUT / "plan_health.npz")
    X = {k: z["X"][n] for n, k in enumerate(H.MEASURES)}
    own = np.load(OUT / "plan_plan.npz")["X"][H.MEASURES.index("stream")] * pot.stream_qty.values                # km of streams the water plan itself rebuilds
    q = nutrients.Quality()
    u = q.u
    served = q.dosed()[1]
    ppl, places = float(served.sum()), int(u.attrs["towns"].places.iloc[:3].sum())
    cz = 1.0 - pd.read_parquet(project.ROOT / "data/model/units.parquet").set_index("uid").foreign_frac.reindex(pot.index).values
    # --- amounts and prices
    rows, by = [], {}

    def add(part, what, amount, unit, key=None, a=None, inv=None, where=None):
        """where: amounts by catchment, for the table of costs by catchment."""
        a_, i_ = price(key) if key else (np.array(a, float), np.array(inv, float))
        rows.append(dict(part=part, what=what, amount=amount, unit=unit, mil_a_low=amount * a_[0] / 1e6, mil_a_central=amount * a_[1] / 1e6, mil_a_high=amount * a_[2] / 1e6,
                         invest_mil_low=amount * i_[0] / 1e6, invest_mil_central=amount * i_[1] / 1e6, invest_mil_high=amount * i_[2] / 1e6))
        if where is not None:
            by[what] = np.nan_to_num(where) / max(np.nansum(where), 1e-9) * amount * a_[1] / 1e6

    from voda.health.potential import PRICE
    pr = PRICE | {"pump": "replace_groundwater"}
    unit = dict(conv="ha", thin="ha", care="ha", hedge="ha", barley="ha", pools="m3", unseal="m2", drains="ha", pump="m3 a year", roads="ha")
    for k in H.MEASURES:
        if k == "stream":
            continue
        a = X[k] * pot[f"{k}_qty"].values
        add("water" if k not in ("care", "drains") else ("soil" if k == "care" else "nitrate"), k, float(a.sum()), unit[k], pr[k], where=a)
    c = np.array(WINTER_CZK)
    add("water", "winter river water into gravel plains", WINTER_M3, "m3 a year", a=c, inv=c * CAPITAL / ANNUITY)
    if (OUT / PONDS).exists():
        o = pd.read_csv(OUT / PONDS).set_index("case").loc["central"]
        add("water", "water let out of ponds", o.alive_dams, "ponds", a=np.array([0.5, 1, 2]) * o.alive_cost_mil / o.alive_dams * 1e6, inv=np.array([0.5, 1, 2]) * 1e5)
    a, inv = price("p_removal_pe")
    add("sewage", "phosphorus dosing at small plants", ppl, "people", a=a + FIXED_DOSING * places / ppl, inv=inv, where=served)
    add("shape", "streams helped with wood and beavers", LOWTECH_KM, "km", "stream_lowtech", where=km.values)
    add("shape", "streams rebuilt", REBUILT_KM + own.sum(), "km", "stream_small", where=km.values * REBUILT_KM / km.sum() + own)
    add("shape", "weirs passable", WEIRS * WEIR_M, "m of height", "fish_pass")
    fl = (ch.floor_1m_streams_over_5km2_km2.fillna(0) * (u.area_up_km2.values > 300)).values
    bare = (ch.no_tree_km.fillna(0) * cz).values
    add("shape", "flood plain opened", FLOOD_HA, "ha", "dike_setback", where=fl)
    add("shade", "trees along bare banks", SHADE_KM * STRIP_HA_PER_KM, "ha", "riparian_trees", where=bare)
    c = pd.DataFrame(rows)
    c.round(1).to_csv(OUT / "health_costs.csv", index=False)
    print(c.round(0).to_string())
    g = c.groupby("part").sum(numeric_only=True)
    print(g.filter(like="mil").round(0).to_string(), "\nsum", c.filter(like="mil").sum().round(0).to_dict())
    b = pd.DataFrame(by, index=pot.index)
    b.round(5).to_csv(OUT / "health_cost_units.csv")
    # range of the sum when the prices are wrong independently of each other (triangular between low, central and high)
    rng = np.random.default_rng(2)
    tri = lambda k: sum(rng.triangular(l_, min(max(m_, l_), h_), max(h_, l_ + 1e-6), 20000) for l_, m_, h_ in c[[f"{k}_low", f"{k}_central", f"{k}_high"]].values)  # noqa: E731
    ry, ri = np.quantile(tri("mil_a"), [.05, .5, .95]), np.quantile(tri("invest_mil"), [.05, .5, .95])
    print("yearly cost 5/50/95 %", ry.round(), "investment", ri.round())
    # --- nutrients
    care = np.clip(X["care"] * pot.care_share.values, 0, 1)
    drains = np.clip(X["drains"] * pot.drains_share.values, 0, 1)
    wet = X["pools"] * pot.pools_qty.values / 0.5 / 1e4 + FLOOD_HA * fl / fl.sum()                # ha: pools at 0.5 m, flood plain
    dq = np.zeros(len(u))
    shade = (bare / ch.stream_km.values).clip(0, 1)
    shade = np.nan_to_num(shade)
    # soil care on the worst fields: they hold more of the loss than of the land
    w = pd.read_csv(D / "soils/worst_fields_units.csv").set_index("uid").reindex(pot.index).fillna(0)
    rest = np.where(w.share_ha < 1, (1 - w.share_loss) / (1 - w.share_ha).replace(0, 1), 0)
    held = np.where(care <= w.share_ha, care * (w.share_loss / w.share_ha.replace(0, np.nan)).fillna(1), w.share_loss + (care - w.share_ha) * rest).clip(0, 1)
    r = []
    for name, kw in (("today", {}), ("dosing", dict(dosing=1.0)), ("soil care", dict(care=care, care_loss=held)), ("drains", dict(drains=drains)), ("wetlands and flood plain", dict(wetland_ha=wet)),
                     ("plan", dict(dosing=1.0, care=care, care_loss=held, drains=drains, wetland_ha=wet, buffers=shade)),
                     ("plan and every home connected", dict(dosing=1.0, sewers=1.0, care=care, care_loss=held, drains=drains, wetland_ha=wet, buffers=shade))):
        for lev in (("central",) if name == "today" else ("low", "central", "high")):
            r.append(dict(case=name, effect=lev, **q.score(q.run(lev, dq=dq, **kw))))
    r = pd.DataFrame(r)
    r.to_csv(OUT / "health_nutrients.csv", index=False)
    print(r.to_string())
    # --- soil
    loss = soil.loss_arable_t.fillna(0).values
    s = {lev: float((loss * (1 - held * cut)).sum() / loss.sum()) for lev, cut in nutrients.CARE_EROSION.items()}
    print("soil loss left", s, "care ha", (care * soil.arable_ha.fillna(0)).sum(), "share of arable", (care * soil.arable_ha.fillna(0)).sum() / soil.arable_ha.sum())
    print("wetland and flood plain ha", wet.sum(), "shaded share of bare", shade.mean())
    pd.Series(dict(soil_left_low=s["low"], soil_left_central=s["central"], soil_left_high=s["high"], wet_ha=float(wet.sum()), people_dosing=ppl, places_dosing=places, care_ha=float((care * soil.arable_ha.fillna(0)).sum()), care_holds=float((loss * held).sum() / loss.sum()),
                   year_mil_05=ry[0], year_mil_95=ry[2], invest_mil_05=ri[0], invest_mil_95=ri[2])).to_json(OUT / "health_signs.json")


if __name__ == "__main__":
    {"build": build, "score": score, "streamtest": streamtest}[sys.argv[1]]()
