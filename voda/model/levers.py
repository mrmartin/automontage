"""Measures as continuous levers, scored on the two goals (see goals.py).

    python -m voda.model.levers design 100           # sample of lever settings -> data/results/levers/design_0.csv
    python -m voda.model.levers run design_0.csv k n # evaluate every n-th row from row k with the model (appends)

A lever setting is a dict {lever: value}; LEVERS gives the range and today's value of each. setup() turns
it into an edit of the model set-up, Evaluator.run() runs 1996-2025 from the state of today's system and
scores 2011-2025:

    goal 1  water held in the basin, mil. m3 (soil and wetlands, groundwater, reservoirs, retention, ponds)
    goal 2  dry days a year of streams of order 1 and 2

What each lever does in the model, and what is assumed:

  drains      share of the tile-drained arable land whose drains are closed (class moved to plain arable)
  forest_mix  share of the conifer stands turned into broadleaved or mixed stands. ASSUMED: such a stand
              evaporates 12 % less than conifers (veg_history.MIXED_ET); conifers are 63 % of the forest
  ret_<rock>  small retention features (dry basins, swales, restored wet valley floors, check dams) that
              take storm runoff and let it soak into the ground: capacity in mm over the area of one of the
              five rock groups of the model (1 mm over the whole basin is 25 mil. m3). ASSUMED:
              they meet half of the fast runoff (RET_CATCH), empty into the ground at a tenth of their
              content a day (RET_KINF), are 0.5 m deep on average and evaporate like open water
  unseal      share of the runoff of sealed surfaces led into the ground (soak-aways, permeable paving)
  soil_cap    soil care on arable land: plant-available water capacity raised by this share. Only the
              capacity changes; better infiltration of storm rain is not included
  fodder      perennial fodder (clover, alfalfa, grass) as a share of the arable land
  spring      spring cereals (spring barley, spring wheat, oats) as a share of the arable land; the other
              crops keep their proportions. FAO-56 coefficients with the canopy of 2016-2025
  to_grass, to_forest   share of the arable land turned to grass / to forest
  ponds       share of farmland turned to ponds and wetlands; their standing water is counted at an
              ASSUMED mean depth of 1 m (goals.POND_DEPTH_M)

Runs made before 2026-12-23 let retained and soaked-away water bypass the percolation limit of the rock; the
kernel now applies it (core._unit, 'strict'). All runs were repeated; the old ones are in levers/before_limit/.
"""
from __future__ import annotations

import sys
import time as _time

import numpy as np
import pandas as pd

from . import core, goals, params, project, reachflow
from .basin import Basin

OUT = project.RES / "levers"
RET_CATCH = 0.5         # share of a unit's fast runoff that meets a retention feature (ASSUMED)
RET_KINF = 0.1          # share of the retained water soaking into the ground each day (ASSUMED)
CONIFER = 0.63          # conifers in the stocked forest area
SPRING = ["spring barley", "spring wheat", "oats"]
FODDER = ["perennial fodder"]
PERIOD = "2011-2025"
GEO_LABEL = ["crystalline rock", "flysch", "Neogene basins", "Culm", "Cretaceous and Permian"]
RET = [f"ret_{g}" for g in params.GEO_GROUPS]


def _crop_today():
    """Today's crop shares (sown areas 2021-2025) and the monthly coefficient of each crop with today's canopy."""
    from voda.prep import veg_history as vh
    mix = pd.read_csv(vh.VEG / "crop_mix_cz.csv", index_col=0).loc[2021:2025].mean()
    mix = mix[mix > 0]
    yld = pd.read_csv(vh.VEG / "crop_yield_smooth_cz.csv", index_col=0)
    ref, now = yld.loc[vh.REF[0]:vh.REF[1]].mean(), yld.loc[2016:2025].mean()
    kc = {}
    for crop in mix.index:
        if crop in vh.LAI_OF_YIELD and crop in yld.columns:
            a0, b0 = vh.LAI_OF_YIELD[crop]
            kc[crop] = vh.crop_kc(crop, a0 + b0 * now[crop], a0 + b0 * ref[crop])
        else:
            kc[crop] = np.asarray(vh.KC_CROP[crop], float)
    return mix / mix.sum(), pd.DataFrame(kc).T


_SHARE, _KC = _crop_today()
TODAY_FODDER = float(_SHARE[FODDER].sum())
TODAY_SPRING = float(_SHARE[SPRING].sum())

#          key          low   today          high  label
LEVERS = [("drains", 0.0, 0.0, 1.0, "drains closed, share of the drained arable land"),
          ("forest_mix", 0.0, 0.0, 1.0, "conifer stands turned into broadleaved or mixed forest, share"),
          *[(f"ret_{g}", 0.0, 0.0, 6.0, f"small retention soaking storm runoff into the ground, {n}, mm over that area")
            for g, n in zip(params.GEO_GROUPS, GEO_LABEL)],
          ("unseal", 0.0, 0.0, 1.0, "runoff of sealed surfaces led into the ground, share"),
          ("soil_cap", 0.0, 0.0, 0.2, "soil care: more water held for plants on arable land, share"),
          ("fodder", 0.03, TODAY_FODDER, 0.30, "perennial fodder, share of the arable land"),
          ("spring", 0.05, TODAY_SPRING, 0.40, "spring cereals, share of the arable land"),
          ("to_grass", 0.0, 0.0, 0.3, "arable land turned to grass, share"),
          ("to_forest", 0.0, 0.0, 0.2, "arable land turned to forest, share"),
          ("ponds", 0.0, 0.0, 0.03, "ponds and wetlands, share of farmland")]
KEYS = [l[0] for l in LEVERS]
LOW = np.array([l[1] for l in LEVERS])
TODAY = np.array([l[2] for l in LEVERS])
HIGH = np.array([l[3] for l in LEVERS])


def crop_factor(fodder: float, spring: float) -> np.ndarray:
    """Monthly factor of the arable-land coefficient for a crop mix with these two shares, against today's."""
    s = _SHARE.copy()
    rest = [c for c in s.index if c not in FODDER + SPRING]
    s[FODDER] = s[FODDER] / s[FODDER].sum() * fodder
    s[SPRING] = s[SPRING] / s[SPRING].sum() * spring
    s[rest] = s[rest] / s[rest].sum() * (1.0 - fodder - spring)
    return (s.values @ _KC.loc[s.index].values) / (_SHARE.values @ _KC.loc[_SHARE.index].values)


def forest_factor(x: float) -> float:
    from voda.prep import veg_history as vh
    m = vh.MIXED_ET
    return (1.0 - m * ((1.0 - CONIFER) + CONIFER * x)) / (1.0 - m * (1.0 - CONIFER))


def setup(b: Basin, a0: dict, x: dict):
    """Model set-up for a lever setting: (attrs, veg, par_override, pond_km2)."""
    x = dict(zip(KEYS, TODAY)) | x
    attrs = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in b.attrs.items()}
    fr = attrs["frac"].astype(np.float64)
    C, D, G, F, W = core.CROP, core.CROP_DRAINED, core.GRASS, core.FOREST, core.WATER
    farm0 = fr[:, C] + fr[:, D] + fr[:, G]
    d = fr[:, D] * x["drains"]
    fr[:, D] -= d
    fr[:, C] += d
    for src in (C, D):
        g, f = fr[:, src] * x["to_grass"], fr[:, src] * x["to_forest"]
        fr[:, src] -= g + f
        fr[:, G] += g
        fr[:, F] += f
    pond = 0.0
    for src in (C, D, G):
        p = fr[:, src] * x["ponds"]
        fr[:, src] -= p
        fr[:, W] += p
        pond += float((p * b.area).sum())
    attrs["frac"] = (fr / fr.sum(1, keepdims=True)).astype(np.float32)
    veg = b.veg.copy()
    veg[:, F] *= np.float32(forest_factor(x["forest_mix"]))
    cf = crop_factor(x["fodder"], x["spring"]).astype(np.float32)
    for k in (C, D):
        veg[:, k] *= cf[None, None, :]
    po = {}
    if x["soil_cap"] > 0:
        sm = a0["smax"].copy()
        sm[:, C] *= 1.0 + x["soil_cap"]
        sm[:, D] *= 1.0 + x["soil_cap"]
        po["smax"] = sm.astype(np.float32)
    sp = a0["snow_p"].copy()
    sp[9:12] = [RET_KINF, RET_CATCH, x["unseal"]]
    po["snow_p"] = sp
    po["rcap"] = np.array([x[k] for k in RET], np.float32)[attrs["geo"].astype(int)]
    return attrs, veg, po, pond


class Evaluator:
    """Runs a lever setting through 1996-2025 (state of today's system at the start) and scores 2011-2025."""

    def __init__(self, ret_catch=None, ret_kinf=None):
        self.theta = project.load_theta()
        pre = Basin("1986-01-01", "1995-12-31")
        self.state = pre.run(self.theta)["state"]
        del pre
        self.b = Basin("1996-01-01", "2025-12-31")
        self.h0 = project.present_system(self.b)
        self.a0 = params.build(self.theta, self.b.attrs)
        self.re, self.ra, self.base_ref, self.ref_dry = goals._inputs()
        self.out = int(np.argmax(self.b.area_up))
        self.mm = self.b.area.sum() / 1000.0
        self.w = (self.b.area / self.b.area.sum()).astype(np.float32)
        t = self.b.time
        self.m = (t.year >= 2011) & (t.year <= 2025)
        self.ret_catch, self.ret_kinf = ret_catch, ret_kinf
        self.forcing, self.period = None, PERIOD

    def run(self, x: dict) -> dict:
        b = self.b
        attrs, veg, po, pond = setup(b, self.a0, x)
        if self.ret_catch is not None:
            po["snow_p"][10] = self.ret_catch
        if self.ret_kinf is not None:
            po["snow_p"][9] = self.ret_kinf
        r = b.run(self.theta, human=project._routing(self.h0), outputs=goals.GOUT + ("ret",), class_yield=True,
                  state=self.state, attrs=attrs, veg=veg, par_override=po, forcing=self.forcing)
        if self.forcing is not None:
            r["time"] = self.forcing["time"]
        bb = _WithAttrs(b, attrs)
        rows, _, _ = goals._score(bb, r, self.h0, (self.period,), self.re, self.ra, self.base_ref, self.ref_dry, self.forcing)
        s = rows[0]
        mm = self.mm
        ret = float((self.w @ r["ret"])[self.m].mean())
        q = r["q"][self.out][self.m]
        o = dict(x)
        o.update(store_soil=s["store_soil"] * mm, store_gw=s["store_groundwater"] * mm,
                 store_res=(s["store_reservoirs"] + s["store_aquifers"]) * mm, store_ret=ret * mm, store_pond=pond * goals.POND_DEPTH_M,
                 dry_small=s["small:dry_days"], dry_o1=s["o1:dry_days"], dry_o2=s["o2:dry_days"],
                 dry90_km=s["small:dry90_km"], worse_km=s["small:worse_km"],
                 dryb_small=s["small:dry_base"], dryb_o1=s["o1:dry_base"], dryb_o2=s["o2:dry_base"],
                 dry90b_km=s["small:dry90_base_km"], aet_mm=s["aet_mm"], quick_mm=s["quick_mm"],
                 base_mm=s["base_mm"], recharge_mm=s["recharge_mm"], q_out_mean=float(q.mean()),
                 q_out_355=float(np.quantile(q, 1 - 355 / 365.25)))
        o["store_total"] = o["store_soil"] + o["store_gw"] + o["store_res"] + o["store_ret"] + o["store_pond"]
        return o


class FutureEvaluator(Evaluator):
    """The same for one climate-model run: 2031-2070 from the state of today's system, scored for 2041-2070."""

    def __init__(self, model, scen):
        from . import future
        self.theta = project.load_theta()
        b = Basin("1971-01-01", "1971-12-31", load_forcing=False)
        C = future.Climate(b.units)
        f = C.forcing(model, scen)
        del C
        t = f["time"]
        i0, i1 = int(np.searchsorted(t, pd.Timestamp("2031-01-01"))), int(np.searchsorted(t, pd.Timestamp("2070-12-31"))) + 1
        b.time, b.month = t, f["month"]
        self.h0 = project.present_system(b)
        self.h0["use_scale"] = np.ones(len(t))
        self.state = b.run(self.theta, human=project._routing(self.h0), forcing=f, tslice=slice(0, i0))["state"]
        f2 = {k: np.ascontiguousarray(f[k][:, i0:i1]) for k in ("P", "T", "PET")}
        f2["time"], f2["month"] = t[i0:i1], f["month"][i0:i1]
        del f
        b.time, b.month = f2["time"], f2["month"]
        self.b, self.forcing, self.period = b, f2, "2041-2070"
        self.a0 = params.build(self.theta, b.attrs)
        self.re, self.ra, self.base_ref, self.ref_dry = goals._inputs()
        self.out = int(np.argmax(b.area_up))
        self.mm = b.area.sum() / 1000.0
        self.w = (b.area / b.area.sum()).astype(np.float32)
        self.m = (f2["time"].year >= 2041) & (f2["time"].year <= 2070)
        self.ret_catch = self.ret_kinf = None


def _future_one(args):
    model, scen, name = args
    f = OUT / f"future_{name}_{model}_{scen}.csv"
    if f.exists():
        return f.name, "skip"
    p = pd.read_csv(OUT / f"{name}.csv")
    e = FutureEvaluator(model, scen)
    rows = [dict(e.run({}), portfolio="today's system", model=model, scenario=scen)]
    for r in p.to_dict("records"):
        rows.append(dict(e.run({k: r[k] for k in KEYS}), portfolio=r["portfolio"], model=model, scenario=scen))
    pd.DataFrame(rows).to_csv(f, index=False)
    return f.name, "ok"


def future(name="chosen", workers=2):
    """The portfolios of data/results/levers/<name>.csv (columns: portfolio, levers) under the six climate models."""
    from concurrent.futures import ProcessPoolExecutor
    sel = pd.read_csv(project.RES / "measure_models.csv")
    with ProcessPoolExecutor(workers) as ex:
        for fn, st in ex.map(_future_one, [(r.model, r.scenario, name) for r in sel.itertuples()]):
            print(fn, st, flush=True)


def assumptions(name="chosen"):
    """The portfolios with other assumptions on the retention features: share of fast runoff met, days to soak away."""
    p = pd.read_csv(OUT / f"{name}.csv")
    e = Evaluator()
    rows = []
    for catch, kinf in ((RET_CATCH, RET_KINF), (0.25, RET_KINF), (0.75, RET_KINF), (RET_CATCH, 1 / 30), (RET_CATCH, 1 / 3)):
        e.ret_catch, e.ret_kinf = catch, kinf
        for r in p.to_dict("records"):
            rows.append(dict(e.run({k: r[k] for k in KEYS}), portfolio=r["portfolio"], ret_catch=catch, days_to_soak=round(1 / kinf)))
            print(rows[-1]["portfolio"], catch, kinf, round(rows[-1]["dryb_small"], 1), flush=True)
    pd.DataFrame(rows).to_csv(OUT / f"assumptions_{name}.csv", index=False)


class _WithAttrs:
    """The basin with the land-cover shares of a lever setting (the reach model reads them)."""

    def __init__(self, b, attrs):
        self._b, self.attrs = b, attrs

    def __getattr__(self, k):
        return getattr(self._b, k)


def design(n=100, seed=1) -> pd.DataFrame:
    """Today, each lever alone at its ends, all at the high end, and a Latin hypercube of n settings."""
    from scipy.stats import qmc
    rows = [TODAY.copy()]
    for i in range(len(KEYS)):
        for v in (LOW[i], HIGH[i]):
            if v != TODAY[i]:
                r = TODAY.copy()
                r[i] = v
                rows.append(r)
    rows.append(HIGH.copy())
    u = qmc.LatinHypercube(d=len(KEYS), seed=seed).random(n)
    rows += list(LOW + u * (HIGH - LOW))
    return pd.DataFrame(rows, columns=KEYS)


def run_design(name: str, k=0, n=1, **ev):
    d = pd.read_csv(OUT / name)
    f = OUT / name.replace("design", "evals").replace(".csv", f"_{k}.csv")
    done = len(pd.read_csv(f)) if f.exists() else 0
    todo = d.iloc[k::n].iloc[done:]
    if not len(todo):
        return
    e = Evaluator(**ev)
    t0 = _time.time()
    for i, row in todo.iterrows():
        o = e.run(row.to_dict())
        o["id"] = i
        pd.DataFrame([o]).to_csv(f, mode="a", header=not f.exists(), index=False)
        print(i, round(_time.time() - t0), "s", round(o["store_total"]), round(o["dryb_small"], 1), flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    OUT.mkdir(parents=True, exist_ok=True)
    if a[0] == "design":
        design(int(a[1]) if len(a) > 1 else 100).round(5).to_csv(OUT / "design_0.csv", index=False)
    elif a[0] == "run":
        run_design(a[1], int(a[2]) if len(a) > 2 else 0, int(a[3]) if len(a) > 3 else 1)
    elif a[0] == "future":
        future(a[1] if len(a) > 1 else "chosen", int(a[2]) if len(a) > 2 else 2)
    elif a[0] == "assumptions":
        assumptions(a[1] if len(a) > 1 else "chosen")
