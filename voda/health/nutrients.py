"""What the measures do to phosphorus and nitrate in the streams, catchment by catchment.

    python -m voda.health.nutrients                 # tables in data/results/health/

Concentration at the outlet of a catchment = load of people upstream / flow + concentration of the water from fields, grass
and other land (the relation fitted to 253 monitored streams, data/health/quality/stream_regression.csv; one prediction is
good to a factor of 2, so read shares of streams, not single streams). A measure lowers one of the terms:

  dosing    iron or aluminium salts at every plant that has none: outflow of small plants falls to P_OUT
  sewers    homes without a sewer are connected or get a working home plant
  care      soil care on the arable land: less mud, less dissolved nitrate (cover crop before spring-sown fields)
  drains    outflow of tile drains held back
  wetland   wetlands, wet valley floors and reconnected flood plains keep N and P (per hectare)
  buffers   trees and grass along bare banks
  flow      more water in the stream (from the water plan) thins what people discharge
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from voda.model import project

ROOT = project.ROOT
Q = ROOT / "data/health/quality"
OUT = project.RES / "health"
_R = pd.read_csv(Q / "stream_regression.csv").set_index(["ind", "term"]).value
LAND = {k: tuple(_R[k, t] for t in ("arable, mg/l", "grass, mg/l", "forest and other, mg/l")) for k in ("tp", "no3n")}   # mg/l
PEOPLE_G = _R["tp", "people, g per person and day"]                             # g P per person and day reaching a stream
SIZES = [0, 1000, 5000, 20000, 1e9]                                             # people in the municipality
TODAY_OUT = np.array([2.6, 1.4, 1.0, 0.5])                                      # median P in plant outflow by size, mg/l
#            low effect, central, high effect
P_OUT = dict(low=(1.5, 1.2, 0.8, 0.5), central=(1.0, 0.8, 0.5, 0.3), high=(0.7, 0.5, 0.3, 0.3))   # after dosing, mg/l (ASSUMED within the usual range)
SEWER_CUT = dict(low=0.5, central=0.75, high=0.9)                               # less phosphorus from homes without a sewer (ASSUMED)
CARE_P = dict(low=0.0, central=0.15, high=0.35)                                 # less P in ordinary runoff from arable land (dissolved P may rise)
CARE_EROSION = dict(low=0.38, central=0.70, high=0.90)                          # less mud and bound P in floods (Austrian plots)
COVER_N = dict(low=0.36, central=0.56, high=0.69)                               # less nitrate leached where a cover crop grows (Thapa 2018: 56 %, Nouri 2022: 69 %)
SPRING = 0.33                                                                   # share of the crops sown in spring
DRAIN_N = dict(low=0.19, central=0.50, high=0.82)                               # less nitrate load from controlled drains
WET_N = dict(low=52.0, central=130.0, high=198.0)                               # kg N/ha/yr
WET_P = dict(low=0.13, central=3.5, high=5.7)                                   # kg P/ha/yr
BUFFER_EROSION = dict(low=0.2, central=0.4, high=0.6)                           # bound P kept by a grown strip (65 % in a European model, abstract)
ERR = float(pd.read_csv(Q / "stream_regression.csv").query("ind == 'tp'").typical_error_factor.iloc[0]), float(pd.read_csv(Q / "stream_regression.csv").query("ind == 'no3n'").typical_error_factor.iloc[0])
FAC = 365.25 / 1e6                                                              # g/day per person -> t/yr


def load():
    from voda.health.quality import _upstream
    u = pd.read_parquet(ROOT / "data/model/units.parquet").set_index("uid").join(pd.read_parquet(ROOT / "data/model/unit_attrs.parquet").set_index("uid"))
    q = pd.read_csv(Q / "units_quality.csv").set_index("uid")
    r = pd.read_parquet(ROOT / "data/model/reaches.parquet", columns=["rid", "uid"])
    s = pd.read_parquet(ROOT / "data/results/reach_stats_hist.parquet")
    r["q"], r["q330"] = r.rid.map(s["2011-2025:q_mean"]), r.rid.map(s["2011-2025:q330"])
    u["q"], u["q330"] = r.groupby("uid").q.max().clip(lower=0), r.groupby("uid").q330.max()
    u = u.join(q[["p_plants", "p_no_plant", "p_erosion", "p_arable", "n_arable", "n_total", "p_total", "tp_pred", "no3n_pred", "alt_class", "pop"]])
    u["crop"], u["grass"] = (u.f_crop + u.f_crop_drained) * u.area_km2, u.f_grass * u.area_km2
    u["rest"] = u.area_km2 - u.crop - u.grass
    t = pd.read_csv(ROOT / "data/human/population/people_by_town_size_units.csv").set_index("uid").reindex(u.index)     # voda/health/targets.py people
    M = t[["s0", "s1", "s2", "s3"]].fillna(0)
    basin = M.sum() / M.values.sum()
    tot = M.sum(axis=1)
    M = M.div(tot.where(tot > 1), axis=0).fillna(basin)                                       # shares of the people by size of their place
    u[["s0", "s1", "s2", "s3"]] = M.values
    u["cz"] = t.cz_share.fillna(1.0).values
    mun = pd.read_csv(ROOT / "data/human/population/municipality_population.csv")
    mun["people"] = mun.j2025 * mun.share_in_basin
    mun = mun[mun.people > 0]
    u.attrs["towns"] = mun.groupby(pd.cut(mun.j2025, SIZES, labels=False)).agg(places=("people", "size"), people=("people", "sum"))
    up = lambda col: _upstream(u.assign(v=np.asarray(col, float)), ["v"]).v.reindex(u.index).values  # noqa: E731
    return u, up


class Quality:
    def __init__(self):
        self.u, self.up = load()
        u = self.u
        self.A, self.Qm = self.up(u.area_km2), np.maximum(u.q.values, u.area_up_km2.values * 0.0008)
        self.Q330 = np.maximum(u.q330.values, u.area_up_km2.values * 1e-4)
        # towns whose sewage leaves through a plant elsewhere have no plant load of their own: the basin mean there
        usual = u.p_no_plant.sum() / (u.p_plants.sum() + u.p_no_plant.sum())
        self.no_plant = (u.p_no_plant / (u.p_plants + u.p_no_plant)).where(u.p_plants > u.p_no_plant, usual).fillna(usual).values
        self.lim = {"decree": 0.15, "type": np.select([u.alt_class == 1, u.alt_class == 2], [0.07, 0.05], 0.045)}
        self.nlim = {"decree": 5.4, "type": np.select([u.alt_class == 1, u.alt_class == 2], [3.8, 3.2], 2.3)}

    def dosed(self, lev="central", small=1.0):
        """Share of the phosphorus of each catchment's sewage works that dosing at places under 20,000 people takes out, Czech people only,
        and the people served. Large works mostly dose today (outflow 0.5 mg/l)."""
        u = self.u
        s = u[["s0", "s1", "s2", "s3"]].values
        mix = s * TODAY_OUT
        cut = 1.0 - np.minimum(np.array(P_OUT[lev]) / TODAY_OUT, 1.0)
        cut[3] = 0.0
        served = u["pop"].values * u.cz.values * (1 - self.no_plant) * s[:, :3].sum(1) * small
        return (mix * cut).sum(1) / np.maximum(mix.sum(1), 1e-9) * u.cz.values * small, served

    def best(self, out=0.3):
        """Share of the phosphorus of the sewage works taken out when every works, large ones too, lets out no more than `out` mg/l."""
        s = self.u[["s0", "s1", "s2", "s3"]].values
        return ((s * TODAY_OUT * (1.0 - np.minimum(out / TODAY_OUT, 1.0))).sum(1) / np.maximum((s * TODAY_OUT).sum(1), 1e-9)) * self.u.cz.values

    def run(self, lev="central", dosing=0.0, sewers=0.0, care=0.0, care_loss=None, drains=0.0, wetland_ha=0.0, buffers=0.0, dq=0.0, best=None):
        """Shares 0..1 by catchment (numbers or arrays); wetland_ha hectares by catchment; dq extra mean flow, m3/s at the outlet."""
        u = self.u
        cut = self.dosed(lev)[0] if best is None else self.best(best)                 # best: mg/l let out by every works
        plants = PEOPLE_G * u["pop"].values * FAC * (1 - self.no_plant) * (1 - dosing * cut)
        homes = PEOPLE_G * u["pop"].values * FAC * self.no_plant * (1 - sewers * SEWER_CUT[lev])
        yr = 31.5576                                                               # m3/s and mg/l -> t/yr
        q = self.Qm + dq
        c = {}
        ar, gr, fo = (u[k].values for k in ("crop", "grass", "rest"))
        wet = np.broadcast_to(np.asarray(wetland_ha, float), (len(u),))
        land_p = self.up(ar * LAND["tp"][0] * (1 - care * CARE_P[lev]) + gr * LAND["tp"][1] + fo * LAND["tp"][2]) / self.A
        wp = self.up(wet) * WET_P[lev] / 1000.0
        people = self.up(plants + homes)
        load_p = people + land_p * self.Qm * yr
        c["tp"] = np.maximum(load_p - np.minimum(wp, 0.5 * load_p), 0) / (q * yr)
        c["tp_low"] = people / (self.Q330 * yr) + land_p                            # at the flow exceeded on 330 days: upper bound
        dshare = (u.f_crop_drained / (u.f_crop + u.f_crop_drained).replace(0, np.nan)).fillna(0).values
        cn = ar * LAND["no3n"][0] * (1 - care * SPRING * COVER_N[lev]) * (1 - drains * dshare * DRAIN_N[lev])
        load_n = self.up(cn + gr * LAND["no3n"][1] + fo * LAND["no3n"][2]) / self.A * self.Qm * yr
        wn = self.up(wet) * WET_N[lev] / 1000.0
        c["no3n"] = np.maximum(load_n - np.minimum(wn, 0.5 * load_n), 0) / (q * yr)
        ero = u.p_erosion.values * (1 - (care if care_loss is None else care_loss) * CARE_EROSION[lev]) * (1 - buffers * BUFFER_EROSION[lev])      # care_loss: share of the soil loss that comes from the fields under care
        c["load"] = dict(people=float((plants + homes).sum()), plants=float(plants.sum()), homes=float(homes.sum()), erosion=float(np.nansum(ero)),
                         wet_p=float(wet.sum() * WET_P[lev] / 1000), wet_n=float(wet.sum() * WET_N[lev] / 1000))
        return c

    def score(self, c):
        w = np.nan_to_num(self.u.small_km.values) if "small_km" in self.u else self.u.area_km2.values
        f = lambda bad: round(100 * float(w[bad].sum() / w.sum()), 1)  # noqa: E731
        # expected share over the limit when each prediction carries its error (log-normal), not only the best guess
        g = lambda x, lim, e: round(100 * float((w * norm.cdf(np.log(np.maximum(x, 1e-9) / lim) / np.log(e))).sum() / w.sum()), 1)  # noqa: E731
        return dict(tp_expected=g(c["tp"], self.lim["decree"], ERR[0]), no3_expected=g(c["no3n"], self.nlim["decree"], ERR[1]), tp_decree=f(c["tp"] > self.lim["decree"]), tp_type=f(c["tp"] > self.lim["type"]), tp_median=round(float(np.median(c["tp"])), 3),
                    no3_decree=f(c["no3n"] > self.nlim["decree"]), no3_type=f(c["no3n"] > self.nlim["type"]), **{k: round(v, 1) for k, v in c["load"].items()})


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    m = Quality()
    u = m.u
    by = u.attrs["towns"].copy()
    by["outflow_mg_l"] = TODAY_OUT
    t = by.people * TODAY_OUT
    by["share_people"], by["share_p"], by["p_t"] = by.people / by.people.sum(), t / t.sum(), 215 * t / t.sum()
    after = by.people * np.array(P_OUT["central"])
    by["p_t_after"] = 215 * after / t.sum()
    by.index = ["under 1,000", "1,000-5,000", "5,000-20,000", "over 20,000"]
    print(by.round(2).to_string())
    by.round(3).to_csv(OUT / "phosphorus_by_town_size.csv")
    rows = []
    n = len(u)
    pot = pd.read_parquet(ROOT / "data/health/potential_most.parquet").set_index("uid").reindex(u.index)
    wet = (0.25 * pot.pools_room_ha).values
    for name, kw in (("today", {}), ("dosing", dict(dosing=1)), ("sewers", dict(sewers=1)), ("dosing and sewers", dict(dosing=1, sewers=1)), ("care on 60 %", dict(care=0.6)),
                     ("care on 95 %", dict(care=0.95)), ("wetlands on a quarter of the room", dict(wetland_ha=wet)),
                     ("all", dict(dosing=1, sewers=1, care=0.6, wetland_ha=wet, drains=0.3, buffers=0.5))):
        for lev in (("central",) if name == "today" else ("low", "central", "high")):
            rows.append(dict(case=name, effect=lev, **m.score(m.run(lev, **kw))))
    d = pd.DataFrame(rows)
    print(round(float(wet.sum())), "ha of wetlands"), print(d.to_string())
    d.to_csv(OUT / "nutrients_cases.csv", index=False)
