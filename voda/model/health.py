"""The cheapest way to a healthy basin, catchment by catchment.

    python -m voda.model.health singles          # each measure alone, three sizes, in all catchments at once
    python -m voda.model.health plan <name>      # cheapest mix per catchment for a target, checked with the model
    python -m voda.model.health full <name> ...  # the plan through the full stream statistics
    python -m voda.model.health future <name> i  # the plan under climate-model run i of 6

Why catchment by catchment: the small streams of a catchment depend on that catchment alone (only 403 of 23,140 km get
water from a neighbour upstream), so one model run tests one setting in every one of the 2,918 catchments at the
same time, and every catchment can be given its own mix.

A setting X is a dict {measure: array (N,)} with the share (0..1) of the measure's POTENTIAL in that catchment.
The potential (hectares, m3 or km) comes from maps: data/health/potential.parquet (voda/health/potential.py).
Effects have a low, a central and a high value (EFFECT); where they come from is in data/health/evidence.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import core, fast, feasible, goals, levers, params, project

OUT = project.RES / "health"
POT = project.ROOT / "data/health/potential.parquet"
J = {"low": 0, "central": 1, "high": 2}
MEASURES = ["conv", "thin", "care", "hedge", "pools", "stream", "unseal", "drains", "pump", "roads"]
#   effect            low   central high
EFFECT = dict(
    conv=(0.0, 0.08, 0.15),            # less evaporation of a broadleaved or mixed stand against conifers
    thin=(0.02, 0.05, 0.08),           # less evaporation of a stand kept open, mean over the cycle
    mulch=(0.25, 0.6, 1.0),            # strength of the FAO-56 mulch rule on bare ground
    care_rain=(0.1, 0.3, 0.5),         # less heavy-rain runoff on arable land under soil care
    care_awc=(0.0, 0.02, 0.05),        # more plant-available water there
    hedge=(0.02, 0.05, 0.10),          # less crop demand in the shelter
    catch=(0.25, 0.5, 0.75),           # share of the fast runoff that meets a pool
    v_quick=(0.0, 0.3, 0.6),           # restored valley floor: share of the passing fast runoff that enters it
    v_k=(0.05, 0.02, 0.01),            # restored valley floor: share given back to the stream each day
    roads=(0.05, 0.15, 0.30),          # slower fast flow where forest roads and ditches no longer drain
)


def potential(b) -> pd.DataFrame:
    return pd.read_parquet(POT).set_index("uid").reindex(b.units.uid.values)


def setup(e, pot, X: dict, j=1, eff=None):
    """(attrs, veg, par_override, extra base flow mm/d) for a setting X of shares by catchment."""
    b, a0 = e.b, e.a0
    n = b.n
    x = {k: np.zeros(n) for k in MEASURES} | {k: np.broadcast_to(np.asarray(v, float), (n,)) for k, v in X.items()}
    ef = {k: v[j] for k, v in EFFECT.items()} | (eff or {})
    C, D, F = core.CROP, core.CROP_DRAINED, core.FOREST
    attrs = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in b.attrs.items()}
    fr = attrs["frac"].astype(np.float64)
    d = fr[:, D] * x["drains"] * pot.drains_share.values
    fr[:, D] -= d
    fr[:, C] += d
    attrs["frac"] = fr.astype(np.float32)
    share = {k: x[k] * pot[k + "_share"].values for k in ("conv", "thin", "care", "hedge", "unseal", "roads")}
    veg = b.veg.copy()
    c, m = levers.CONIFER, ef["conv"]
    forest = (1.0 - m * ((1.0 - c) + c * share["conv"])) / (1.0 - m * (1.0 - c)) * (1.0 - ef["thin"] * share["thin"])
    veg[:, F] *= forest.astype(np.float32)[:, None, None]
    mf = 1.0 - feasible.mulch_factor(ef["mulch"])                                  # (12,)
    crop = (1.0 - share["care"][:, None] * mf[None, :]) * (1.0 - ef["hedge"] * share["hedge"])[:, None]
    for k in (C, D):
        veg[:, k] *= crop.astype(np.float32)[:, None, :]
    po = dict(snow_p=a0["snow_p"].copy())
    if ef["care_awc"] > 0 and share["care"].any():
        sm = a0["smax"].copy()
        for k in (C, D):
            sm[:, k] *= (1.0 + ef["care_awc"] * share["care"]).astype(np.float32)
        po["smax"] = sm
    mx = np.zeros((n, core.N_MX), np.float32)
    mx[:, core.MX_RKINF], mx[:, core.MX_RCATCH] = levers.RET_KINF, ef["catch"]
    mx[:, core.MX_SOAK] = share["unseal"]
    mx[:, core.MX_CARE] = ef["care_rain"] * share["care"]
    po["rcap"] = (x["pools"] * pot.pools_mm.values).astype(np.float32)
    s = x["stream"]
    mx[:, core.MX_VCAP] = s * pot[f"stream_mm_{('low', 'central', 'high')[j]}"].values
    mx[:, core.MX_VIN] = s * pot.stream_share.values
    mx[:, core.MX_VK] = ef["v_k"]
    mx[:, core.MX_VWET] = s * pot.stream_wet_share.values
    mx[:, core.MX_VQ] = ef["v_quick"]
    po["mx"] = mx
    slow = (1.0 - ef["roads"] * share["roads"]).astype(np.float32)
    po["k1"], po["k0"] = a0["k1"] * slow, a0["k0"] * slow
    add = (x["pump"] * pot.pump_share.values * e.pump).astype(np.float32)
    return attrs, veg, po, add


class Model:
    def __init__(self, runner=None, tag="obs"):
        self.f = fast.Fast(runner, tag)
        self.b, self.e = self.f.b, self.f.e
        self.pot = potential(self.b)

    def run(self, X, j=1, eff=None):
        at, veg, po, add = setup(self.e, self.pot, X, j, eff)
        return self.f.run(at, veg, po, add)
