"""What could really bring groundwater and small streams back to the level of 1961-1970?

    python -m voda.model.feasible reference          # dry days and groundwater 1961-1970 of the historical run
    python -m voda.model.feasible run <name> ...     # programmes of CASES, observed climate, scored on 2011-2025
    python -m voda.model.feasible future <i>         # the main programmes under climate-model run i of 6
    python -m voda.model.feasible tables             # data/results/tables/feasible_*.csv

Differences from levers.py (which it extends):
  * water led into the ground obeys the daily intake limit of the rock (snow_p[12]); levers.py runs made before
    2026-12-23 let retained water bypass it, which overstated retention, above all in the flysch
  * the target is 1961-1970, not 1961-1990
  * measures against evaporation are added, because the loss since the 1960s comes from the climate (attribution)
  * every effect has a low, a central and a high value

Extra levers (effects: EFFECT, low / central / high):
  conv    share of the conifer stands turned into broadleaved or mixed stands; evaporation lower by 0 / 8 / 15 %
          (Liz, Sumava: beech takes more in summer, spruce intercepts more in winter; a west German pair of
          stands: spruce +135 mm a year)
  thin    share of the forest kept open by repeated thinning; evaporation lower by 2 / 5 / 8 % averaged over the
          thinning cycle (the effect of one thinning fades in 3-9 years)
  mulch   share of the arable land under a residue cover of 60 %. FAO-56: soil evaporation falls 5 % per 10 % of
          cover; applied to the bare part of the monthly coefficient, times 0.25 / 0.6 / 1
  wind    share of the arable land in the shelter of windbreaks; crop demand lower by 2 / 5 / 10 % there
  pump    share of today's groundwater pumping that stops (leaks, saving, supply from reservoirs). The runs have
          no pumping in the ground, so the saved water is added to the base flow of the unit in steady state;
          units on large rivers (over 1000 km2 upstream), whose wells draw on the river, are left out
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import core, goals, levers, params, project, reachflow
from .basin import Basin

OUT = project.RES / "feasible"
REF60 = "1961-1970"
EFFECT = dict(conv=(0.0, 0.08, 0.15), thin=(0.02, 0.05, 0.08), mulch=(0.25, 0.6, 1.0), wind=(0.02, 0.05, 0.10),
              catch=(0.25, 0.5, 0.75))
COVER = 0.6
RIVER_KM2 = 1000.0

FEASIBLE = dict(conv=0.35, thin=0.35, mulch=0.6, wind=0.2, ret=2.0, unseal=0.35, drains=0.3, pump=0.25)
MAXIMUM = dict(conv=1.0, thin=1.0, mulch=0.95, wind=0.8, ret=6.0, unseal=0.8, drains=1.0, pump=0.5)


def scaled(f):
    return {k: v * f for k, v in MAXIMUM.items()}


CASES = {"today": ({}, 1)}
for nm, prog in (("feasible", FEASIBLE), ("maximum", MAXIMUM)):
    for j, e in enumerate(("low", "central", "high")):
        CASES[f"{nm}_{e}"] = (prog, j)
for f in (25, 50, 75):
    CASES[f"maximum{f}_central"] = (scaled(f / 100), 1)
for j, e in ((0, "low"), (2, "high")):
    CASES[f"maximum50_{e}"] = (scaled(0.5), j)
CASES["maximum50_nopump"] = (scaled(0.5) | dict(pump=0.0), 1)
CASES["maximum_nopump"] = (MAXIMUM | dict(pump=0.0), 1)
CASES["feasible_nopump"] = (FEASIBLE | dict(pump=0.0), 1)
for k in FEASIBLE:
    CASES[f"only_{k}"] = ({k: FEASIBLE[k]}, 1)
    CASES[f"onlymax_{k}"] = ({k: MAXIMUM[k]}, 1)


def mulch_factor(strength: float) -> np.ndarray:
    """Monthly factor of the arable coefficient on fields under residues, with today's crops."""
    kc = levers._KC.values
    bare = np.clip(1.0 - (kc - 0.35) / (1.15 - 0.35), 0.0, 1.0)
    w = levers._SHARE.values[:, None]
    return (w * kc * (1.0 - 0.5 * COVER * strength * bare)).sum(0) / (w * kc).sum(0)


class Runner(levers.Evaluator):
    def __init__(self):
        super().__init__()
        self._pump()

    def _pump(self):
        g = self.h0["gw_abs"].mean(1) * 86400.0 / (self.b.area * 1e3)          # m3/s -> mm/d over the unit
        self.pump = np.where(self.b.area_up > RIVER_KM2, 0.0, g)

    def setup(self, prog: dict, j: int):
        x = dict(conv=0, thin=0, mulch=0, wind=0, ret=0, unseal=0, drains=0, pump=0) | prog
        eff = {k: v[j] for k, v in EFFECT.items()}
        lv = dict(drains=x["drains"], unseal=x["unseal"], **{k: x["ret"] for k in levers.RET})
        attrs, veg, po, _ = levers.setup(self.b, self.a0, lv)
        c, m = levers.CONIFER, eff["conv"]
        forest = (1.0 - m * ((1.0 - c) + c * x["conv"])) / (1.0 - m * (1.0 - c)) * (1.0 - eff["thin"] * x["thin"])
        veg[:, core.FOREST] *= np.float32(forest)
        crop = (1.0 - x["mulch"] * (1.0 - mulch_factor(eff["mulch"]))) * (1.0 - eff["wind"] * x["wind"])
        for k in (core.CROP, core.CROP_DRAINED):
            veg[:, k] *= crop.astype(np.float32)[None, None, :]
        po["snow_p"][10] = eff["catch"]
        return attrs, veg, po, x["pump"]

    def go(self, prog, j):
        b = self.b
        attrs, veg, po, pump = self.setup(prog, j)
        kw = dict(human=project._routing(self.h0), outputs=goals.GOUT + ("ret",), class_yield=True, attrs=attrs,
                  veg=veg, par_override=po, forcing=self.forcing)
        r = b.run(self.theta, state=self.state, **kw)
        if self.forcing is not None:
            r["time"] = self.forcing["time"]
        add = (pump * self.pump).astype(np.float32)
        r["base"] += add[:, None]
        r["runoff"] += add[:, None]
        # groundwater held by the steady extra inflow in the two linear stores
        fs, k2, k3 = self.a0["fslow"], self.a0["k2"], self.a0["k3"]
        gw_add = add * ((1 - fs) / k2 + fs / k3)
        t, m = r["time"], self.m
        st = reachflow.reach_statistics(levers._WithAttrs(b, attrs), r, self.re, self.ra,
                                        {self.period: goals._dates(self.period)}, base_ref_units=self.base_ref)
        gw = (r["lz"][:, m] + r["uz"][:, m]).mean(1) + gw_add
        u = pd.DataFrame(dict(uid=b.units.uid.values, gw=gw, soil=r["soil_mm"][:, m].mean(1),
                              ret=r["ret"][:, m].mean(1), recharge=r["recharge"][:, m].mean(1) * 365.25 + add * 365.25,
                              aet=r["aet"][:, m].mean(1) * 365.25, quick=r["quick"][:, m].mean(1) * 365.25))
        q = r["q"][self.out][m]
        return st[f"{self.period}:dry_base"].rename("dry_base"), u, dict(q_mean=float(q.mean()),
                                                                       q_355=float(np.quantile(q, 1 - 355 / 365.25)))


def summary(d: pd.Series, u: pd.DataFrame, area, re) -> dict:
    r = re.set_index("rid")
    s = r.strahler.isin(reachflow.SMALL).values
    L = r.length_m.values[s] / 1e3
    x = d.reindex(r.index).values[s]
    w = area / area.sum()
    mm = area.sum() / 1000.0
    return dict(dry_base=float((x * L).sum() / L.sum()), km_over90=float(L[x > 90].sum()),
                gw_mil_m3=float((w * u.gw).sum() * mm), soil_mil_m3=float((w * u.soil).sum() * mm),
                recharge_mm=float((w * u.recharge).sum()), aet_mm=float((w * u.aet).sum()), quick_mm=float((w * u.quick).sum()))


def reference():
    """Dry days per reach and groundwater per unit in 1961-1970 (historical run, same active-network rule)."""
    b = Basin("1960-01-01", "1970-12-31")
    th = project.load_theta()
    # same spin-up as goals.reference(): one pass over the first ten years
    warm = b.run(th, tslice=slice(0, 3653))["state"]
    h = project.present_system(b, history=True)
    r = b.run(th, human=project._routing(h), outputs=goals.GOUT, class_yield=True, state=warm)
    re, ra, base_ref, _ = goals._inputs()
    st = reachflow.reach_statistics(b, r, re, ra, {REF60: goals._dates(REF60)}, base_ref_units=base_ref)
    m = np.asarray(r["time"].year >= 1961)
    u = pd.DataFrame(dict(uid=b.units.uid.values, gw=(r["lz"][:, m] + r["uz"][:, m]).mean(1), soil=r["soil_mm"][:, m].mean(1),
                          recharge=r["recharge"][:, m].mean(1) * 365.25, aet=r["aet"][:, m].mean(1) * 365.25,
                          quick=r["quick"][:, m].mean(1) * 365.25, area=b.area))
    d = st[f"{REF60}:dry_base"].rename("dry_base")
    save("ref60", d, u, summary(d, u, b.area, re))


def save(name, d, u, s):
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_frame().rename_axis("rid").to_parquet(OUT / f"{name}_reaches.parquet")
    u.to_parquet(OUT / f"{name}_units.parquet")
    pd.Series(s).to_json(OUT / f"{name}.json")
    print(name, {k: round(v, 1) for k, v in s.items()}, flush=True)


def run(names):
    e = Runner()
    for n in names:
        if (OUT / f"{n}.json").exists():
            continue
        d, u, q = e.go(*CASES[n])
        save(n, d, u, summary(d, u, e.b.area, e.re) | q)


class FutureRunner(Runner, levers.FutureEvaluator):
    def __init__(self, model, scen):
        levers.FutureEvaluator.__init__(self, model, scen)
        self._pump()


def future(i):
    r = pd.read_csv(project.RES / "measure_models.csv").iloc[i]
    e = FutureRunner(r.model, r.scenario)
    for n in ("today", "feasible_central", "maximum50_central", "maximum_central"):
        d, u, q = e.go(*CASES[n])
        save(f"fut_{r.model}_{r.scenario}_{n}", d, u, summary(d, u, e.b.area, e.re) | q)


RATIO = 0.9          # a catchment counts as brought back when this share of its extra dry days is undone
NEED = 5.0           # catchments with fewer extra dry days than this since the 1960s are left out
LADDER = (("maximum25_central", 25), ("maximum50_central", 50), ("maximum75_central", 75), ("maximum_central", 100))


def catchments(name, prefix="") -> pd.Series:
    """Mean dry days of the small streams of each catchment, weighted by length."""
    re = pd.read_parquet(project.ROOT / "data/model/reaches.parquet").set_index("rid")
    s = re.strahler.isin(reachflow.SMALL)
    d = pd.read_parquet(OUT / f"{prefix}{name}_reaches.parquet").dry_base.reindex(re.index)[s]
    L = re.length_m[s] / 1e3
    return (d * L).groupby(re.uid[s]).sum() / L.groupby(re.uid[s]).sum()


def tables():
    """data/results/tables/feasible_*.csv: programmes, catchments to start with, and how they hold in 2041-2070."""
    T = project.ROOT / "data/results/tables"
    units = pd.read_parquet(project.ROOT / "data/model/units.parquet").set_index("uid")
    re = pd.read_parquet(project.ROOT / "data/model/reaches.parquet")
    km = re[re.strahler.isin(reachflow.SMALL)].groupby("uid").length_m.sum() / 1e3
    js = {f.stem: pd.read_json(f, typ="series") for f in OUT.glob("*.json")}
    ref, now = js["ref60"], js["today"]
    ur = pd.read_parquet(OUT / "ref60_units.parquet").set_index("uid")
    c = pd.DataFrame({"ref": catchments("ref60"), "today": catchments("today")})
    c["km"], c["area"] = km.reindex(c.index), ur.area.reindex(c.index)
    c["need"] = c.today - c.ref > NEED

    def back(name, prefix="", base=None):
        x = catchments(name, prefix)
        return c.need & (x <= c.today - RATIO * (c.today - c.ref)), x

    rows = []
    for n, v in js.items():
        if n.startswith("fut_") or n == "ref60":
            continue
        ok, _ = back(n)
        rows.append(dict(programme=n, dry_days=v.dry_base, stream_gap_closed_pct=100 * (now.dry_base - v.dry_base) / (now.dry_base - ref.dry_base),
                         groundwater_mil_m3=v.gw_mil_m3, groundwater_gap_closed_pct=100 * (v.gw_mil_m3 - now.gw_mil_m3) / (ref.gw_mil_m3 - now.gw_mil_m3),
                         recharge_mm=v.recharge_mm, evaporation_mm=v.aet_mm, outflow_m3s=v.q_mean, outflow_q355_m3s=v.q_355,
                         catchments_back=int(ok.sum()), small_streams_back_km=c.km[ok].sum(), area_back_km2=c.area[ok].sum()))
    pd.DataFrame(rows).sort_values("programme").round(1).to_csv(T / "feasible_programmes.csv", index=False)

    lv = pd.Series(np.nan, c.index)
    for n, f in LADDER[::-1]:
        ok, _ = back(n)
        lv[ok] = f
    out = c.assign(least_effort_pct=lv, days_at_half=catchments("maximum50_central"), days_at_full=catchments("maximum_central"),
                   robust=back("maximum_low")[0], core=back("maximum50_low")[0] & back("maximum50_nopump")[0])
    out["groundwater_1960s_mm"] = ur.gw
    for n, k in (("today", "groundwater_today_mm"), ("maximum50_central", "groundwater_at_half_mm")):
        out[k] = pd.read_parquet(OUT / f"{n}_units.parquet").set_index("uid").gw
    out = out.join(units[["chp", "river", "subbasin", "chp_3", "lon", "lat", "hgr_geo", "foreign_frac"]])
    out[out.need].sort_values(["least_effort_pct", "km"], ascending=[True, False]).round(3).to_csv(T / "feasible_catchments.csv")

    sel = pd.read_csv(project.RES / "measure_models.csv")
    pri = lv <= 50
    fr = []
    for r in sel.itertuples():
        pre = f"fut_{r.model}_{r.scenario}_"
        if not (OUT / f"{pre}maximum_central.json").exists():
            continue
        t = catchments("today", pre)
        for n in ("today", "feasible_central", "maximum50_central", "maximum_central"):
            x, v = catchments(n, pre), js[pre + n]
            w = c.km[pri]
            fr.append(dict(model=r.model, scenario=r.scenario, programme=n, dry_days=v.dry_base, groundwater_mil_m3=v.gw_mil_m3,
                           recharge_mm=v.recharge_mm, priority_dry_days=float((x[pri] * w).sum() / w.sum()),
                           priority_today_obs=float((c.today[pri] * w).sum() / w.sum()), priority_ref=float((c.ref[pri] * w).sum() / w.sum()),
                           priority_km_at_1960s=float(w[x[pri] <= c.ref[pri] + 0.1 * (c.today - c.ref)[pri]].sum()), priority_km=float(w.sum())))
    if fr:
        pd.DataFrame(fr).round(1).to_csv(T / "feasible_future.csv", index=False)
    return pd.DataFrame(rows), out, pd.DataFrame(fr)


if __name__ == "__main__":
    a = sys.argv[1:]
    {"reference": lambda: reference(), "run": lambda: run(a[1:]), "future": lambda: future(int(a[1])), "tables": lambda: tables()}[a[0]]()
