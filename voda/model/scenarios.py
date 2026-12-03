"""Interventions ("what could improve the water situation") as edits of the model set-up.

    setup = scenarios.make(basin, theta, ["drain_block", "soil_health"], qmean=qmean)
    res = basin.run(theta, **setup.run_kwargs())

Each measure edits one or more of: land-class fractions, soil storage, reservoirs, water use,
transfer links, aquifer boxes. Sizes are stated in MEASURES; those marked ASSUMED are
illustrative (no design value was available) and are there to show the order of magnitude.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

import numpy as np

from . import human as hum
from . import params, route
from .core import CROP, CROP_DRAINED, FOREST, GRASS, WATER

MEASURES = {
    # storage and operating rules
    "nm_storage": "Nové Mlýny: restore storage by raising the level 35 cm (+5.165 lower, +3.577 middle mil. m3; PM project)",
    "new_reservoirs": "New reservoirs: Vlachovice (Vlára) + 5 protected LAPV sites in the Dyje basin. ASSUMED sizing: "
                      "active storage = 30 % of mean annual inflow, release target 35 % of mean flow",
    "rules_conserve": "Operating rules: keep reservoirs full all year (no autumn drawdown) and start saving water at 40 % "
                      "instead of 20 % of active storage. ASSUMED",
    # landscape
    "drain_block": "Controlled drainage: tile drains closed on half of the drained cropland",
    "soil_health": "Soil care on all cropland (organic matter, cover crops, no compaction): +15 % plant-available water "
                   "capacity. ASSUMED effect size",
    "landcover": "Land cover: 10 % of cropland converted to grassland (5 %) and forest/agroforestry (5 %)",
    "ponds_wetlands": "Small ponds and wetlands on 1 % of farmland (about 150 km2). ASSUMED area",
    # transfers and managed recharge
    "danube_2": "Danube -> Dyje transfer, 2 m3/s all year into the head of Vranov (lower bound of the proposal)",
    "danube_4": "Danube -> Dyje transfer, 4 m3/s all year into the head of Vranov (upper bound)",
    "skim_mar": "High-flow skimming to managed aquifer recharge: up to 5 m3/s taken from the Morava (Strážnice) and "
                "3 m3/s from the Dyje (below Nové Mlýny) when flow exceeds about twice the mean; stored in alluvial "
                "aquifers (45 and 30 mil. m3), returned over about 4 months. ASSUMED sizing",
    # demand
    "demand_minus20": "Demand: all abstractions (and their returns) 20 % lower (leak repair, efficiency, reuse)",
    "irrigation_growth": "Irrigation grows by 40 mil. m3/yr (May-Aug), drawn from Nové Mlýny; ASSUMED (a stress case, "
                         "not an improvement)",
    "dukovany_new": "Dukovany: net consumption +60 % during overlap of old and new units; ASSUMED (stress case)",
}
NEW_RES = [  # name, river, lon, lat  (location approximate: nearest unit on that river)
    ("Vlachovice", "Vlára", 17.94, 49.125), ("Borovnice (LAPV)", "Svratka", 16.17, 49.67),
    ("Kuřimské Jestřabí (LAPV)", "Loučka", 16.31, 49.345), ("Plaveč (LAPV)", "Jevišovka", 16.08, 48.93),
    ("Vysočany (LAPV)", "Želetavka", 15.69, 48.94), ("Brodce (LAPV)", "Brtnice", 15.68, 49.28),
]


@dataclass
class Setup:
    human: dict
    attrs: dict
    smax_scale: np.ndarray                      # (N,K) multiplier of soil storage
    theta: np.ndarray
    notes: list = field(default_factory=list)

    def run_kwargs(self) -> dict:
        kw = dict(human={k: v for k, v in self.human.items() if isinstance(v, np.ndarray)}, attrs=self.attrs)
        if not np.all(self.smax_scale == 1.0):
            a = params.build(self.theta, self.attrs)
            kw["par_override"] = dict(smax=(a["smax"] * self.smax_scale).astype(np.float32))
        return kw


def _move(frac, src, dst, share):
    d = frac[:, src] * share
    frac[:, src] -= d
    frac[:, dst] += d


def _find_unit(basin, river, lon, lat):
    u = basin.units
    cand = np.where(u.river.fillna("").str.startswith(river).values)[0]
    if len(cand) == 0:
        cand = np.arange(basin.n)
    d = (u.lon.values[cand] - lon) ** 2 * 0.43 + (u.lat.values[cand] - lat) ** 2
    return int(cand[np.argmin(d)])


def _add_reservoir(h, uid, vdead, vact, vflood, area_ha, qmin, qmin_hedge, qsafe, tau, t0=0, fill=0.8):
    par = np.zeros((1, route.N_RPAR))
    par[0] = [vdead, vdead + vact, vdead + vact + vflood, (vdead + vact + vflood) * 1.05, area_ha, qmin, qsafe, tau,
              hum.HEDGE, qmin_hedge]
    h["res_unit"] = np.r_[h["res_unit"], np.int32(uid)].astype(np.int32)
    h["res_par"] = np.vstack([h["res_par"], par])
    h["res_target"] = np.vstack([h["res_target"], hum.TARGET[None]])
    h["res_draw"] = np.vstack([h["res_draw"], np.zeros((1, 12))])
    h["res_v0"] = np.r_[h["res_v0"], vdead + fill * vact]
    h["res_t0"] = np.r_[h["res_t0"], np.int64(t0)]


def _add_link(h, row):
    h["links"] = np.vstack([h["links"], np.asarray(row, float)[None]])


def _add_aquifer(h, uid, area_km2, sy, hmax, kout):
    par = np.zeros((1, route.N_APAR))
    par[0] = [area_km2, sy, 0.0, 0.0, 1.0, 1.0, hmax, kout]
    h["aq_unit"] = np.r_[h["aq_unit"], np.int32(uid)].astype(np.int32)
    h["aq_par"] = np.vstack([h["aq_par"], par])
    h["aq_pump"] = np.vstack([h["aq_pump"], np.zeros((1, 12))])
    h["aq_h0"] = np.r_[h["aq_h0"], 0.0]
    return len(h["aq_unit"]) - 1


def make(basin, theta, measures=(), human=None, qmean=None, start_index=0) -> Setup:
    """Build the set-up with the listed measures applied on top of the present-day system.

    qmean: (N,) mean flow per unit of a reference run (needed for 'new_reservoirs', 'skim_mar').
    start_index: time index from which new structures exist (0 = whole run).
    """
    h = copy.deepcopy(human if human is not None else hum.build(basin))
    attrs = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in basin.attrs.items()}
    frac = attrs["frac"]
    s = Setup(h, attrs, np.ones_like(frac, dtype=np.float32), np.asarray(theta, float))
    rt = h["res_table"]
    ridx = {n: i for i, n in enumerate(rt.name)}
    for m in measures:
        if m not in MEASURES:
            raise KeyError(m)
        if m == "nm_storage":
            for nm, add in (("Nové Mlýny – dolní", 5.165e6), ("Nové Mlýny – střední", 3.577e6)):
                i = ridx[nm]
                for c in (route.R_VSUP, route.R_VFLOOD, route.R_VMAX):
                    h["res_par"][i, c] += add
        elif m == "new_reservoirs":
            assert qmean is not None
            for name, river, lon, lat in NEW_RES:
                uid = _find_unit(basin, river, lon, lat)
                if uid in set(h["res_unit"].tolist()):
                    continue
                q = float(qmean[uid])
                vact = 0.30 * q * 365.25 * 86400.0
                _add_reservoir(h, uid, 0.05 * vact, vact, 0.1 * vact, vact / 1e6 * 8.0, 0.35 * q, 0.12 * q, 20.0 * q,
                               hum.TAU_DAYS, t0=start_index)
                s.notes.append(f"{name}: unit {uid}, area {basin.area_up[uid]:.0f} km2, mean flow {q:.2f} m3/s, "
                               f"active {vact / 1e6:.1f} mil m3")
        elif m == "rules_conserve":
            h["res_target"][:] = 1.0
            h["res_par"][:, route.R_HEDGE] = 0.4
        elif m == "drain_block":
            _move(frac, CROP_DRAINED, CROP, 0.5)
        elif m == "soil_health":
            s.smax_scale[:, CROP] *= 1.15
            s.smax_scale[:, CROP_DRAINED] *= 1.15
        elif m == "landcover":
            for src in (CROP, CROP_DRAINED):
                d = frac[:, src] * 0.10
                frac[:, src] -= d
                frac[:, GRASS] += 0.5 * d
                frac[:, FOREST] += 0.5 * d
        elif m == "ponds_wetlands":
            for src in (CROP, CROP_DRAINED, GRASS):
                _move(frac, src, WATER, 0.01)
        elif m in ("danube_2", "danube_4"):
            cap = 2.0 if m == "danube_2" else 4.0
            _add_link(h, [0, ridx["Vranov"], route.DST_RESERVOIR, cap, 0, 1, 1.0, 0, 11, route.SRC_EXTERNAL])
        elif m == "skim_mar":
            assert qmean is not None
            g = basin.gauges.set_index("name")
            for gname, cap, vol in (("Strážnice", 5.0, 45e6), ("Ladná", 3.0, 30e6)):
                uid = int(g.uid[gname])
                a = _add_aquifer(h, uid, vol / (0.15 * 3.0) / 1e6, 0.15, 3.0, 1.0 / 120.0)
                _add_link(h, [uid, a, route.DST_AQUIFER, cap, 2.0 * float(qmean[uid]), 0.5, 0.9, 10, 4, route.SRC_RIVER])
        elif m == "demand_minus20":
            for k in ("sw_abs", "sw_ret", "gw_abs", "res_draw"):
                h[k] = h[k] * 0.8
        elif m == "irrigation_growth":
            pat = np.zeros(12)
            pat[4:8] = [0.2, 0.3, 0.3, 0.2]
            h["res_draw"][ridx["Nové Mlýny – dolní"]] += 40e6 * pat / (hum.MONTH_DAYS * 86400.0)
        elif m == "dukovany_new":
            h["res_draw"][ridx["Mohelno"]] *= 1.6
    frac /= frac.sum(1, keepdims=True)
    return s
