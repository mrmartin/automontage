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
    "nm_storage": "Nové Mlýny: restore storage by raising the level 35 cm (+5.165 lower, +3.577 middle mil. m3; PM project); "
                  "the volume backs a 0.67 m3/s higher guaranteed release (ASSUMED use)",
    "new_reservoirs": "New reservoirs at 6 protected sites: Vlachovice + Borovnice, Brodce, Kuřimské Jestřabí, Plaveč, "
                      "Vysočany (Generel LAPV volumes, 71.5 mil. m3 together). ASSUMED: 80 % of the volume is active "
                      "storage; guaranteed release = 85 % of the firm yield in the design period",
    "lapv_all": "The 28 protected reservoir sites of the Generel LAPV that could be placed on the network (612 mil. m3). Upper bound "
                "of what new storage could do; same assumptions as above",
    "rules_conserve": "Operating rules: keep reservoirs full all year (no autumn drawdown) and start saving water at 40 % "
                      "instead of 20 % of active storage. ASSUMED",
    # landscape
    "drain_block": "Controlled drainage: tile drains closed on half of the drained cropland",
    "soil_health": "Soil care on all cropland (organic matter, cover crops, no compaction): +15 % plant-available water "
                   "capacity. ASSUMED effect size",
    "landcover": "Land cover: 10 % of cropland converted to grassland (5 %) and forest/agroforestry (5 %)",
    "ponds_wetlands": "Small ponds and wetlands on 1 % of farmland (about 150 km2). ASSUMED area",
    "crop_less_rapeseed": "Crops: half of the rapeseed area (about 7 % of arable land) back to clover, alfalfa and grass "
                          "on arable land; crop coefficients after FAO-56, canopy of the last ten years",
    "crop_mix_1989": "Crops: the crop mix of 1985-1989 (rapeseed 3 % instead of 14 % of arable land, twice the perennial "
                     "fodder, more sugar beet and potatoes) with today's yields. A what-if, not a proposal",
    "forest_mixed": "Forest: mixed and broadleaved stands instead of spruce on the areas cleared by the bark beetle in "
                    "2018-2025 (14 % of the forest). ASSUMED: such a stand evaporates 12 % less than spruce over the year",
    # transfers and managed recharge
    "danube_2": "Danube -> Dyje transfer, 2 m3/s all year into the head of Vranov (lower bound of the proposal); guaranteed "
                "releases of Vranov and Nové Mlýny raised by the same amount (ASSUMED operation)",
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
PRIORITY_SITES = ("Vlachovice", "Borovnice", "Brodce", "Kuřimské Jestřabí", "Plaveč", "Vysočany")


def lapv_sites(basin, only_priority=True):
    """Protected reservoir sites (Generel LAPV 2020, MZe) located on the unit network.

    Volumes, flooded areas and catchment areas are quoted (data/human/lapv_sites.csv). A site is
    placed at the unit of its hydrological-order catchment whose upstream area is closest to the
    printed catchment area.
    """
    import pandas as pd
    d = pd.read_csv(hum.HUM / "lapv_sites.csv")
    d = d[d.volume_mil_m3.notna() & d.catchment_km2.notna()]
    if only_priority:
        d = d[d.site.isin(PRIORITY_SITES)]
    chp = np.asarray(basin.units.chp.astype(str).tolist())
    rows = []
    for x in d.itertuples():
        parts = str(x.hydrol_order).split("-")
        if len(parts) < 4:
            continue
        pref = "-".join(parts[:3]) + "-" + parts[3].zfill(3)
        cand = np.where(np.char.startswith(chp, pref))[0]
        if len(cand) == 0:
            cand = np.where(np.char.startswith(chp, "-".join(parts[:3])))[0]
        if len(cand) == 0:
            continue
        ratio = basin.area_up[cand] / x.catchment_km2
        j = int(np.argmin(np.abs(np.log(ratio))))
        if not 0.6 < ratio[j] < 1.6:
            continue
        rows.append(dict(site=x.site, stream=x.stream, uid=int(cand[j]), catchment_km2=x.catchment_km2,
                         area_model_km2=float(basin.area_up[cand[j]]), volume_mil_m3=x.volume_mil_m3, area_ha=x.area_ha))
    return pd.DataFrame(rows).drop_duplicates("uid")


@dataclass
class Setup:
    human: dict
    attrs: dict
    smax_scale: np.ndarray                      # (N,K) multiplier of soil storage
    theta: np.ndarray
    notes: list = field(default_factory=list)
    veg: np.ndarray | None = None               # vegetation history replacing the basin's (crop scenarios)

    def run_kwargs(self) -> dict:
        kw = dict(human={k: v for k, v in self.human.items() if isinstance(v, np.ndarray)}, attrs=self.attrs)
        if self.veg is not None:
            kw["veg"] = self.veg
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
    par[0] = [vdead, vdead + vact, vdead + vact + vflood, (vdead + vact + vflood) * 1.05, area_ha, qsafe, tau]
    h["res_unit"] = np.r_[h["res_unit"], np.int32(uid)].astype(np.int32)
    h["res_par"] = np.vstack([h["res_par"], par])
    for k, v in hum.generic_rule(qmin, qmin_hedge).items():
        h[k] = np.concatenate([h[k], v])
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


def firm_yield(q_month, vact) -> float:
    """Largest constant release (m3/s) that the monthly inflow series q_month (m3/s) can sustain
    with active storage vact (m3) without emptying (sequent-peak test, bisection)."""
    dt = 30.44 * 86400.0
    lo, hi = 0.0, float(np.mean(q_month))
    for _ in range(30):
        y = 0.5 * (lo + hi)
        s, ok = vact, True
        for q in q_month:
            s = min(vact, s + (q - y) * dt)
            if s < 0.0:
                ok = False
                break
        lo, hi = (y, hi) if ok else (lo, y)
    return lo


def make(basin, theta, measures=(), human=None, qmean=None, start_index=0, qdesign=None) -> Setup:
    """Build the set-up with the listed measures applied on top of the present-day system.

    qmean: (N,) mean flow per unit of a reference run (needed for 'new_reservoirs', 'skim_mar').
    qdesign: (N, n_months) monthly mean flow of the reference run in the design period; new
             reservoirs are given a release target of 85 % of their firm yield over it.
    start_index: time index from which new structures exist (0 = whole run).
    """
    h = copy.deepcopy(human if human is not None else hum.build(basin))
    attrs = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in basin.attrs.items()}
    frac = attrs["frac"]
    s = Setup(h, attrs, np.ones_like(frac, dtype=np.float32), np.asarray(theta, float))
    rt = h["res_table"]
    ridx = {n: i for i, n in enumerate(rt.name)}
    draw0 = h["res_draw"].copy()
    for m in measures:
        if m not in MEASURES:
            raise KeyError(m)
        if m == "nm_storage":
            for nm, add in (("Nové Mlýny – dolní", 5.165e6), ("Nové Mlýny – střední", 3.577e6)):
                i = ridx[nm]
                for c in (route.R_VSUP, route.R_VFLOOD, route.R_VMAX):
                    h["res_par"][i, c] += add
            # the regained volume is used to guarantee a higher release over a 150-day dry season (ASSUMED)
            hum.add_release(h, ridx["Nové Mlýny – dolní"], 8.742e6 / (150 * 86400.0), lowest=False)
        elif m in ("new_reservoirs", "lapv_all"):
            assert qmean is not None
            taken = set(h["res_unit"].tolist())
            for x in lapv_sites(basin, only_priority=(m == "new_reservoirs")).itertuples():
                if x.uid in taken:
                    continue
                taken.add(x.uid)
                q = float(qmean[x.uid])
                vo = x.volume_mil_m3 * 1e6                      # total controllable storage (quoted)
                vact = 0.80 * vo
                if qdesign is not None:
                    target = 0.85 * firm_yield(qdesign[x.uid], vact)
                else:
                    rel = vact / max(q * 365.25 * 86400.0, 1.0)     # active storage in years of inflow
                    target = float(np.clip(0.2 + rel, 0.25, 0.75)) * q
                _add_reservoir(h, x.uid, 0.05 * vo, vact, 0.15 * vo, x.area_ha, target, 0.5 * target, 20.0 * q,
                               hum.TAU_DAYS, t0=start_index)
                s.notes.append(f"{x.site} ({x.stream}): unit {x.uid}, catchment {x.catchment_km2:.0f} km2 "
                               f"(model {x.area_model_km2:.0f}), Vo {x.volume_mil_m3} mil m3, mean flow {q:.2f} m3/s, "
                               f"release target {target:.2f} m3/s")
        elif m == "rules_conserve":
            h["res_target"][:] = 1.0
            h["res_zb"][:, :, 0, :] = np.maximum(h["res_zb"][:, :, 0, :], 0.4)
        elif m in ("crop_less_rapeseed", "crop_mix_1989"):
            from voda.prep import veg_history
            s.veg = veg_history.scenario_veg(basin, m)
        elif m == "forest_mixed":
            from voda.prep import veg_history
            s.veg = veg_history.mixed_forest_veg(basin)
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
            # the imported water is passed on: guaranteed releases of Vranov and of the lowest
            # Nové Mlýny reservoir rise by the transfer (ASSUMED operation)
            for nm in ("Vranov", "Nové Mlýny – dolní"):
                hum.add_release(h, ridx[nm], cap)
        elif m == "skim_mar":
            assert qmean is not None
            g = basin.gauges.sort_values("area_km2", ascending=False).drop_duplicates("name").set_index("name")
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
    hum.follow_withdrawals(h, draw0)
    frac /= frac.sum(1, keepdims=True)
    return s
