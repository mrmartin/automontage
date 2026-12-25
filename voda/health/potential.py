"""How much of each measure fits into each catchment, and what a full dose costs there.

    python -m voda.health.potential          # data/health/potential.parquet

Two sizes are given for every measure: 'by2050' (what owners, the age of the forest and the market could allow in 25
years) and 'most' (technical end). Both are shares of a mapped quantity. The model reads, per catchment:
  <m>_share   share of the land the measure acts on at a full dose (or mm, for pools)
  <m>_qty     quantity at a full dose, in the unit of data/health/costs/unit_costs.csv
  <m>_annual_<low|central|high>, <m>_invest_<...>   price per unit
Sources: barriers (room for wetlands), channels (straightened streams, valley floors), constraints (landslides),
costs. Shares marked ASSUMED are judgement.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.model import core, levers, project
from voda.model.basin import Basin

D = project.ROOT / "data/health"
#  measure: (by 2050, technical end) as a share of what is there
SIZE = {
    "conv": (0.35, 1.0),      # conifers replanted as mixed forest; 57 % of the conifer area is 60 years or older
    "thin": (0.35, 1.0),      # forest kept open (ASSUMED)
    "care": (0.60, 0.95),     # arable land under residues and cover crops (ASSUMED)
    "hedge": (0.20, 0.80),    # arable land in the shelter of windbreaks (ASSUMED)
    "pools": (0.25, 0.60),    # share of the mapped room for wetlands, owners willing (ASSUMED)
    "stream": (0.25, 1.0),    # share of the straightened small streams
    "unseal": (0.35, 0.80),   # sealed surface (ASSUMED)
    "drains": (0.30, 1.0),    # drained land on slopes under 5 %
    "pump": (0.25, 0.50),     # groundwater pumping saved or replaced (ASSUMED)
    "roads": (0.50, 1.0),     # forest whose roads and ditches lead water back into the stand (ASSUMED)
    "barley": (0.5, 1.0),     # spring barley from today's 12 % to 25 % of the arable land at a full dose
}
PRICE = {"conv": "conifer_to_mixed", "thin": "repeated_thinning", "care": "soil_care_package", "hedge": "windbreak_sheltered", "pools": "pool_m3",
         "stream": "stream_small", "unseal": "unseal", "drains": "drain_control", "pump": "leak_control", "roads": "forest_road_drainage", "barley": "spring_barley_for_wheat"}
POOL_DEPTH = 0.5
STRIP_M = 26.0            # width of the wetter strip along a restored small stream (data/health/evidence)


def build(which="by2050"):
    j = {"by2050": 0, "most": 1}[which]
    b = Basin("1971-01-01", "1971-01-02", load_forcing=False)
    u = b.units
    n = b.n
    ha = b.area * 100.0
    fr = b.attrs["frac"]
    o = pd.DataFrame(index=pd.Index(u.uid.values, name="uid"))
    size = {k: v[j] for k, v in SIZE.items()}
    crop = fr[:, core.CROP] + fr[:, core.CROP_DRAINED]
    for k in ("conv", "thin", "care", "hedge", "unseal", "roads", "barley"):
        o[f"{k}_share"] = size[k]
    o["conv_qty"] = size["conv"] * levers.CONIFER * fr[:, core.FOREST] * ha
    o["thin_qty"] = size["thin"] * fr[:, core.FOREST] * ha
    o["roads_qty"] = size["roads"] * fr[:, core.FOREST] * ha
    o["care_qty"] = size["care"] * crop * ha
    o["hedge_qty"] = size["hedge"] * crop * ha
    o["barley_qty"] = size["barley"] * (0.25 - levers.TODAY_SPRING) * crop * ha
    # --- pools: mapped flat valley floor that is drained, piped or ditched, minus what may slide
    bar = pd.read_csv(D / "barriers/uid_table.csv").set_index("uid").reindex(o.index)
    con = pd.read_csv(D / "constraints/constraints_units.csv").set_index("uid").reindex(o.index)
    area = pd.Series(ha, o.index)
    typ = pd.Series(pd.cut(u.slope.values, [-1, 0.03, 0.06, 0.1, 0.15, 9], labels=False), o.index)

    def fill(x, by):
        """Abroad (no Czech maps): the median per unit of `by` in Czech catchments of the same slope."""
        return x.fillna((x / by).groupby(typ).transform("median") * by)

    floor_ok = con.floor_ok_ha.where(con.foreign_frac < 0.9)
    # farmland that was drained, piped or ditched, on stable unbuilt valley floor; narrow and wooded floors: a tenth of the stable floor
    room = np.maximum(np.minimum(bar.strict_ha_central, floor_ok), 0.1 * floor_ok)
    room = fill(room, area)
    avoid = (con.stability_class == "avoid").reindex(o.index).fillna(False)
    room[avoid] = 0.0
    o["avoid"] = avoid
    slide = lambda c: 1.0 - con[c].fillna(0.0).values / 100.0  # noqa: E731
    o["unseal_share"] = o.unseal_share * np.where(avoid, 0.0, slide("sealed_at_slide_pct"))
    for k in ("thin", "conv"):                             # less forest cover on a slide lets its water rise: leave those stands alone
        o[f"{k}_share"] = o[f"{k}_share"] * slide("forest_at_slide_pct")
    o["conv_qty"] = o.conv_share * levers.CONIFER * fr[:, core.FOREST] * ha
    o["thin_qty"] = o.thin_share * fr[:, core.FOREST] * ha
    o["roads_share"] = o.roads_share * np.where(avoid, 0.0, slide("forest_at_slide_pct"))
    o["roads_qty"] = o.roads_share * fr[:, core.FOREST] * ha
    o["pools_room_ha"] = room
    top = {"by2050": 12.0, "most": 30.0}[which]                                              # mm over the catchment; beyond this the model gains nothing
    o["pools_qty"] = np.minimum(size["pools"] * room * 1e4 * POOL_DEPTH, top * b.area * 1e3)  # m3
    o["pools_mm"] = o.pools_qty / (b.area * 1e3)
    # --- sealed ground, drains
    a0 = levers.params.build(project.load_theta(), b.attrs)
    o["unseal_qty"] = o.unseal_share * a0["imperv"][core.URBAN] * fr[:, core.URBAN] * ha * 1e4      # m2
    flat = np.where(u.slope.values < 0.05, 1.0, np.where(u.slope.values < 0.10, 0.5, 0.1))            # controlled drainage needs gentle slopes
    o["drains_share"] = size["drains"] * flat * slide("drained_at_slide_pct")
    o["drains_qty"] = o.drains_share * fr[:, core.CROP_DRAINED] * ha
    # --- groundwater pumping, m3 a year
    h = project.present_system(b)
    o["pump_share"] = size["pump"]
    big = b.area_up > 1000
    o["pump_qty"] = np.where(big, 0.0, size["pump"] * h["gw_abs"].mean(1) * 86400 * 365.25)
    # --- small streams given back their shape
    c = pd.read_csv(D / "channels/unit_channels.csv").set_index("uid").reindex(o.index)
    km = fill(c.restorable_km, area)
    total = pd.Series(np.maximum(c.stream_km.fillna(0).values, 1e-6), o.index)
    o["stream_qty"] = size["stream"] * km
    for l_, usual in (("low", 26.0), ("central", 411.0), ("high", 3082.0)):                 # m3 per restored km, basin means
        w = (c[f"soil_water_{l_}_m3"] / c.restorable_km.where(c.restorable_km > 0)).fillna(usual)
        o[f"stream_mm_{l_}"] = w * o.stream_qty / (b.area * 1e3)
    o["stream_share"] = (o.stream_qty / np.maximum(total, km)).clip(0, 1)                     # share of the streams restored
    o["stream_wet_share"] = (o.stream_qty * STRIP_M / 1000.0 / b.area).clip(0, 0.3)                        # share of the catchment that turns wet
    # --- prices
    p = pd.read_csv(D / "costs/unit_costs.csv").set_index("key")
    price = PRICE | ({"pump": "replace_groundwater"} if which == "most" else {})     # leaks cover only the first part
    for k, key in price.items():
        for l_ in ("low", "central", "high"):
            o[f"{k}_annual_{l_}"] = max(0.0, float(p.loc[key, f"annual_{l_}"]))      # a gain for the farmer or the forest owner is not income of the plan
            o[f"{k}_invest_{l_}"] = float(p.loc[key, f"invest_{l_}"])
    return o


if __name__ == "__main__":
    for w in ("by2050", "most"):
        t = build(w)
        t.reset_index().to_parquet(D / f"potential_{w}.parquet")
        q = [c for c in t if c.endswith("_qty")]
        cost = {c[:-4]: (t[c] * t[c[:-4] + "_annual_central"]).sum() / 1e9 for c in q}
        print(w, t[q].sum().round(0).to_dict(), "\n  bn CZK a year", {k: round(v, 2) for k, v in cost.items()}, round(sum(cost.values()), 2))
