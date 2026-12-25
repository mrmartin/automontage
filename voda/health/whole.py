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
STRIP_HA_PER_KM = 2.0      # 10 m on both banks
WEIR_M = 23.5 + 2.9        # m, heads of nine weirs read off the laser terrain model (voda/health/weirsteps.py), and of the two boulder ramps in case fish fail there; the weir at Lanžhot stood drowned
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
    # streams get their shape back where that costs no living stream, today and in the future climates (see siting)
    f = OUT / "sited_streams_trees.csv"
    km = pd.read_csv(f).set_index("uid").stream_km.reindex(pot.index).fillna(0) if f.exists() else pd.Series(0.0, pot.index)
    return pot, soil, ch, F, first, km


def streamtest():
    """The water plan with two thirds of the room for stream restoration used everywhere else: run it in the six future climates
    (python -m voda.health.rules climates 0,1,...) to see where restored streams stay alive."""
    pot = pd.read_parquet(D / "potential_most.parquet").set_index("uid")
    z = dict(np.load(OUT / "plan_plan.npz"))
    X = z["X"].astype(np.float32).copy()
    n = H.MEASURES.index("stream")
    ok = ~np.load(OUT / "plan_focus.npy") & (pot.stream_qty.values > 0)
    X[n] = np.where(ok, np.maximum(X[n], 2 / 3), X[n])
    np.savez(OUT / "plan_streamtest.npz", **(z | dict(X=X)))
    print("catchments", int(ok.sum()), "km restored", round(float((X[n] * pot.stream_qty.values).sum())))


TREE_LOSS = 0.01      # bank trees are left out where 1 km of them costs more life than this many km of stream (mean of rules and climates)


def siting():
    """Where restored streams and bank trees go: both drink in summer, so first where the streams lose least life by it (km x share of kinds
    kept, voda/health/rules.py), mean over six drying rules and seven climates (today and six futures). Needs `rules climates` for all of them."""
    from voda.health.rules import life
    pot = pd.read_parquet(D / "potential_most.parquet").set_index("uid")
    ch = pd.read_csv(D / "channels/unit_channels.csv").set_index("uid").reindex(pot.index)
    p, a = np.load(OUT / "plan_plan.npz"), np.load(OUT / "bank_trees.npz")
    F, n = np.load(OUT / "plan_focus.npy"), H.MEASURES.index("stream")
    zs = [np.load(OUT / f"rules_climate_{i}.npz") for i in range(-1, 6)]
    room = np.where(F, 0.0, (np.load(OUT / "plan_streamtest.npz")["X"][n] - p["X"][n]) * pot.stream_qty.values)       # km that can be restored besides the water plan
    bare, _ = strips(pot, ch)
    lost = lambda k, f: np.array([f(z, "plan_") - f(z, k) for z in zs])                                             # noqa: E731  climate x rule x catchment
    lf, al = lambda z, k: life(z, p["km"], k), lambda z, k: z[f"{k}km30"]
    ls, lt, as_, at = lost("streamtest_", lf), lost("treetest_", lf), lost("streamtest_", al), lost("treetest_", al)
    print("everywhere, km of life lost by climate: streams", ls.mean(1).sum(1).round(), "of", room.sum().round(), "| trees", lt.mean(1).sum(1).round(), "of", bare.sum().round())
    rs, rt = ls.clip(0).mean((0, 1)) / np.maximum(room, 1e-9), lt.clip(0).mean((0, 1)) / np.maximum(bare, 1e-9)
    # streams: least loss first (steps of 1 %), within a step the wettest streams first
    order = np.lexsort((np.nan_to_num(p["dry"], nan=1e3), np.floor(rs * 100), room <= 0))
    before = np.cumsum(room[order]) - room[order]
    km = np.zeros(len(pot))
    km[order] = np.clip(LOWTECH_KM + REBUILT_KM - before, 0, room[order])
    tree = np.where((bare > 0) & (rt <= TREE_LOSS), bare, 0.0)
    # focus catchments: no more trees than the return of 90 % of the lost days can bear (the plan stops just at that mark)
    spare, drink = (p["today"] - p["dry"]) - p["need"], a["1.0|dry"] - a["0.0|dry"]
    fit = np.where(F, np.clip(np.nan_to_num(spare) / np.maximum(np.nan_to_num(drink), 1e-6), 0, 1), 1.0)
    print("focus catchments: trees", tree[F].sum().round(), "km, of it kept", (tree * fit)[F].sum().round())
    tree = tree * fit
    part = lambda x, full, z: (z * np.where(full > 0, x / np.maximum(full, 1e-9), 0)).sum(2)                         # noqa: E731  climate x rule
    k = dict(streams_even=part(room * km.sum() / room.sum(), room, as_), streams_sited=part(km, room, as_), trees_everywhere=part(bare, bare, at), trees_sited=part(tree, bare, at))
    v = dict(streams_even=part(room * km.sum() / room.sum(), room, ls), streams_sited=part(km, room, ls), trees_everywhere=part(bare, bare, lt), trees_sited=part(tree, bare, lt))
    for x in k:
        print(f"{x:18s} living km lost, today's climate by rule {k[x][0].round()} all climates {k[x].min():.0f} to {k[x].max():.0f} mean {k[x].mean():.0f} | life km, mean {v[x].mean():.0f}")
    print("km: streams", km.sum().round(), "in", int((km > 0).sum()), "catchments; trees", tree.sum().round(), "of", bare.sum().round())
    for t in (0, 0.003, 0.01, 0.03, 0.1, 1):
        q = rt <= t
        print("   trees with loss rate up to", t, "km", bare[q].sum().round(), "life lost", lt[:, :, q].mean(1).sum(1).round(1))
    steps = {}                                                          # what the first 500, 1,000 ... km cost: do those first
    for t in (500, 1000, 1500, 2300, 3500):
        x = np.zeros(len(pot))
        x[order] = np.clip(t - before, 0, room[order])
        steps[t] = float(part(x, room, as_).mean())
    print("living km lost by the first km reshaped:", {a: round(b) for a, b in steps.items()})
    pd.Series(dict(streams_steps=steps, streams_room_km=float(room.sum()), streams_km=float(km.sum()), trees_room_km=float(bare.sum()), trees_km=float(tree.sum()),
                   **{x: dict(mean=float(q.mean()), today=float(q[0].mean()), low=float(q.min()), high=float(q.max())) for x, q in k.items()},
                   **{f"life_{x}": dict(mean=float(q.mean()), low=float(q.min()), high=float(q.max())) for x, q in v.items()})).to_json(OUT / "siting.json")
    pd.DataFrame(dict(uid=pot.index, stream_km=km, tree_km=tree, stream_room_km=room, bare_km=bare, stream_loss=rs, tree_loss=rt)).round(4).to_csv(OUT / "sited_streams_trees.csv", index=False)


def build():
    pot, soil, ch, F, first, km = shares()
    z = np.load(OUT / "plan_plan.npz")
    X = z["X"].astype(float).copy()
    i = {k: n for n, k in enumerate(H.MEASURES)}
    X[i["care"]] = np.maximum(X[i["care"]], np.minimum(first / pot.care_share.values, 1.0))
    X[i["drains"]] = np.maximum(X[i["drains"]], DRAIN_SHARE)
    X[i["stream"]] = np.maximum(X[i["stream"]], (km / pot.stream_qty.replace(0, np.nan)).fillna(0).clip(0, 1).values)
    p, m = H.Plan(which="most"), H.Model(which="most")
    trees = pd.read_csv(OUT / "sited_streams_trees.csv").set_index("uid").tree_km.reindex(pot.index).fillna(0).values * STRIP_HA_PER_KM / 100.0 / p.area
    o = m.run({k: X[n] for n, k in enumerate(H.MEASURES)} | {"trees": trees})
    H.save_plan("health", p, X, o, H.need(p))
    keep = dict(np.load(OUT / "plan_health.npz"))
    np.savez(OUT / "plan_health.npz", **(keep | dict(trees=trees)))
    # the same without the rebuilt streams: what the wetter strips cost in dry days
    Y = X.copy()
    Y[i["stream"]] = z["X"][i["stream"]]
    H.save_plan("health_nostream", p, Y, m.run({k: Y[n] for n, k in enumerate(H.MEASURES)}), H.need(p))


def strips(pot, ch):
    """Bare banks by catchment (km of stream without a tree on either bank, Czech part) and their strip of trees as a share of the catchment."""
    cz = 1.0 - pd.read_parquet(project.ROOT / "data/model/units.parquet").set_index("uid").foreign_frac.reindex(pot.index).values
    bare = (ch.no_tree_km.fillna(0) * cz).values
    return bare, bare * STRIP_HA_PER_KM / 100.0 / H.Plan(which="most").area


def bank_trees():
    """What trees along every bare bank would drink: the water plan with and without them -> bank_trees.csv; the plan file for the climate runs."""
    pot, soil, ch, F, first, km = shares()
    p, m = H.Plan(which="most"), H.Model(which="most")
    z = dict(np.load(OUT / "plan_plan.npz"))
    X = {k: z["X"][n] for n, k in enumerate(H.MEASURES)}
    bare, strip = strips(pot, ch)
    np.savez(OUT / "plan_treetest.npz", **(z | dict(trees=strip)))
    w, r, d = p.km / p.km.sum(), [], {}
    for j in (None, 2, 1, 0):
        o = m.run(X | ({} if j is None else {"trees": strip * H.EFFECT["trees"][j] / H.EFFECT["trees"][1]}))
        x = 0.0 if j is None else H.EFFECT["trees"][j]
        r.append(dict(extra=x, bare_km=float(bare.sum()), dry=float(np.nansum(o["dry"] * w)), **{k: float(np.nansum(o[k])) for k in ("km30", "km50", "km90")}))
        d |= {f"{x}|dry": o["dry"], f"{x}|km30": o["km30"]}
        print(r[-1], flush=True)
    np.savez(OUT / "bank_trees.npz", **{k: np.asarray(v, np.float32) for k, v in d.items()})
    pd.DataFrame(r).round(3).to_csv(OUT / "bank_trees.csv", index=False)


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
    bank = pd.read_csv(D / "soils/slope_banks_units.csv").set_index("uid").reindex(pot.index).fillna(0)       # Czech fields that care alone leaves over the limit
    add("soil", "grassed banks across the slope", bank.banks_m2.sum(), "m2", "infiltration_swale", where=bank.banks_m2.values)
    add("soil", "steepest fields to meadow", bank.meadow_ha.sum(), "ha", "arable_to_grass", where=bank.meadow_ha.values)
    c = np.array(WINTER_CZK)
    add("water", "winter river water into gravel plains", WINTER_M3, "m3 a year", a=c, inv=c * CAPITAL / ANNUITY)
    if (OUT / PONDS).exists():
        o = pd.read_csv(OUT / PONDS).set_index("case").loc["central"]
        add("water", "water let out of ponds", o.alive_dams, "ponds", a=np.array([0.5, 1, 2]) * o.alive_cost_mil / o.alive_dams * 1e6, inv=np.array([0.5, 1, 2]) * 1e5)
    a, inv = price("p_removal_pe")
    add("sewage", "phosphorus dosing at small plants", ppl, "people", a=a + FIXED_DOSING * places / ppl, inv=inv, where=served)
    add("shape", "streams helped with wood and beavers", LOWTECH_KM, "km", "stream_lowtech", where=km.values)
    add("shape", "streams rebuilt", REBUILT_KM + own.sum(), "km", "stream_small", where=km.values * REBUILT_KM / km.sum() + own)
    pipes = pd.read_csv(OUT / "pipes_units.csv").set_index("uid").pipe_km.reindex(pot.index).fillna(0).values              # voda/health/pipes.py
    add("shape", "piped streams opened", pipes.sum(), "km", "stream_open", where=pipes)
    add("shape", "weirs passable", WEIR_M, "m of height", "fish_pass")
    fl = (ch.floor_1m_streams_over_5km2_km2.fillna(0) * (u.area_up_km2.values > 300)).values
    bare = pd.read_csv(OUT / "sited_streams_trees.csv").set_index("uid").tree_km.reindex(pot.index).fillna(0).values         # km planted
    add("shape", "flood plain opened", FLOOD_HA, "ha", "dike_setback", where=fl)
    add("shade", "trees along bare banks", bare.sum() * STRIP_HA_PER_KM, "ha", "riparian_trees", where=bare)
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
    s = {lev: float((loss * (1 - held * cut - bank.banks_cut.values * (1 - cut))).sum() / loss.sum()) for lev, cut in nutrients.CARE_EROSION.items()}
    print("soil loss left", s, "care ha", (care * soil.arable_ha.fillna(0)).sum(), "share of arable", (care * soil.arable_ha.fillna(0)).sum() / soil.arable_ha.sum())
    print("wetland and flood plain ha", wet.sum(), "shaded share of bare", shade.mean())
    pd.Series(dict(soil_left_low=s["low"], soil_left_central=s["central"], soil_left_high=s["high"], wet_ha=float(wet.sum()), people_dosing=ppl, places_dosing=places, care_ha=float((care * soil.arable_ha.fillna(0)).sum()), care_holds=float((loss * held).sum() / loss.sum()),
                   year_mil_05=ry[0], year_mil_95=ry[2], invest_mil_05=ri[0], invest_mil_95=ri[2])).to_json(OUT / "health_signs.json")


if __name__ == "__main__":
    {"build": build, "score": score, "streamtest": streamtest, "trees": bank_trees, "siting": siting}[sys.argv[1]]()
