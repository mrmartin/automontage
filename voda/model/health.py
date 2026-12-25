"""The cheapest way to a healthy basin, catchment by catchment.

    python -m voda.model.health singles          # each measure alone, three sizes, in all catchments at once
    python -m voda.model.health plan <name>      # cheapest mix per catchment for a target, checked with the model
    python -m voda.model.health focus            # catchments that can come back at a fair price
    python -m voda.model.health options | living # the others: the setting that keeps most km alive -> plan_plan.npz
    python -m voda.model.health full <name> ...  # the plan through the full stream statistics
    python -m voda.model.health future <name> i  # the plan under climate-model run i of 6

Why catchment by catchment: the small streams of a catchment depend on that catchment alone (only 403 of 23,140 km get
water from a neighbour upstream), so one model run tests one setting in every one of the 2,918 catchments at the
same time, and every catchment can be given its own mix.

A setting X is a dict {measure: array (N,)} with the share (0..1) of the measure's POTENTIAL in that catchment.
The potential (hectares, m3 or km) comes from maps: data/health/potential_*.parquet (voda/health/potential.py).
Effects have a low, a central and a high value (EFFECT); where they come from is in data/health/evidence.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import core, fast, feasible, goals, levers, params, project

OUT = project.RES / "health"
POT = project.ROOT / "data/health"        # potential_by2050.parquet, potential_most.parquet
SPRING_SOWN = 0.33       # share of crops sown in spring, which leave room for a cover crop
AUTUMN_DEMAND_MM = 55.0  # evaporative demand of arable land in September-November
BARLEY = 0.25            # spring cereals at a full dose of the barley measure, share of the arable land
POOL_DEPTH = 0.5         # m, as in voda/health/potential.py
J = {"low": 0, "central": 1, "high": 2}
MEASURES = ["conv", "thin", "care", "hedge", "barley", "pools", "stream", "unseal", "drains", "pump", "roads"]
#   effect            low   central high
EFFECT = dict(
    conv=(-0.06, 0.03, 0.07),          # less evaporation of a broadleaved or mixed stand against conifers (sign disputed)
    thin=(0.02, 0.05, 0.08),           # less evaporation of a stand kept open, mean over the cycle
    mulch=(0.0, 0.5, 1.0),             # strength of the FAO-56 mulch rule on bare ground
    care_rain=(0.0, 0.30, 0.55),       # less heavy-rain runoff on arable land under soil care (data/health/soils)
    care_awc=(0.0, 0.01, 0.05),        # more plant-available water there: twenty years of cover crops give 0.4-1.1 %
    cover_mm=(27.0, 10.0, 0.0),        # water a cover crop drinks in autumn, on the third of the fields sown in spring
    hedge=(0.02, 0.05, 0.10),          # less crop demand in the shelter
    catch=(0.25, 0.5, 0.75),           # share of the fast runoff from the land above a pool that goes through it
    pool_ratio=(0.01, 0.003, 0.001),   # pool area per area of land above it that one pool can serve; more land than that sheds its water past
                                       # the pools (built wetlands: over 1 % of the drained area adds little; the other two ASSUMED)
    drains=(0.15, 0.30, 0.40),         # drained land that behaves as if undrained when outlets are held back: outflow -30 % (18 studies), -15 to -40 %
    v_quick=(0.0, 0.3, 0.6),           # restored valley floor: share of the passing fast runoff that enters it
    v_k=(1 / 5, 1 / 25, 1 / 100),      # restored valley floor: share given back to the stream each day, loam
    v_k_flysch=(1.0, 1.0, 1 / 4),      # the same for the thin gravel of flysch valleys
    trees=(2.0, 1.0, 0.0),             # ASSUMED: what new bank trees draw from the groundwater beyond a grass or reed bank, times the unmet demand
    #                                    (170, 88, 0 mm a year; German lysimeters: pine 150, beech 100 mm more than grass; 16 Czech streams: no more drying with trees)
    v_wet=(1.2, 0.6, 0.3),             # extra evaporation of the wet strip against open water (2 / 1 / 0.5 mm a day in summer)
    roads=(0.03, 0.15, 0.30),          # slower fast flow where forest roads and ditches no longer drain: 0.4 / 2 / 4.5 mm a year back
)


def potential(b, which="by2050") -> pd.DataFrame:
    return pd.read_parquet(POT / f"potential_{which}.parquet").set_index("uid").reindex(b.units.uid.values)


def setup(e, pot, X: dict, j=1, eff=None):
    """(attrs, veg, par_override, share of today's groundwater pumping that stops) for a setting X of shares by catchment."""
    b, a0 = e.b, e.a0
    n = b.n
    x = {k: np.zeros(n) for k in MEASURES} | {k: np.broadcast_to(np.asarray(v, float), (n,)) for k, v in X.items()}
    ef = {k: v[j] for k, v in EFFECT.items()} | (eff or {})
    C, D, F = core.CROP, core.CROP_DRAINED, core.FOREST
    attrs = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in b.attrs.items()}
    fr = attrs["frac"].astype(np.float64)
    d = fr[:, D] * x["drains"] * pot.drains_share.values * ef["drains"]
    fr[:, D] -= d
    fr[:, C] += d
    attrs["frac"] = fr.astype(np.float32)
    if "grass" in x:                                                                   # share of the arable land that becomes meadow (a test: not in the plan)
        g = fr[:, [C, D]] * np.asarray(x["grass"])[:, None]
        fr[:, [C, D]] -= g
        fr[:, core.GRASS] += g.sum(1)
        attrs["frac"] = fr.astype(np.float32)
    share = {k: x[k] * pot[k + "_share"].values for k in ("conv", "thin", "care", "hedge", "barley", "unseal", "roads")}
    veg = b.veg.copy()
    c, m = levers.CONIFER, ef["conv"]
    forest = (1.0 - m * ((1.0 - c) + c * share["conv"])) / (1.0 - m * (1.0 - c)) * (1.0 - ef["thin"] * share["thin"])
    veg[:, F] *= forest.astype(np.float32)[:, None, None]
    mf = 1.0 - feasible.mulch_factor(ef["mulch"])                                  # (12,)
    crop = (1.0 - share["care"][:, None] * mf[None, :]) * (1.0 - ef["hedge"] * share["hedge"])[:, None]
    autumn = np.zeros(12)
    autumn[8:11] = ef["cover_mm"] * SPRING_SOWN / AUTUMN_DEMAND_MM
    crop = crop * (1.0 + share["care"][:, None] * autumn[None, :])
    bf = levers.crop_factor(levers.TODAY_FODDER, BARLEY) - 1.0                     # spring cereals 12 % -> 25 % of the arable land
    crop = crop * (1.0 + share["barley"][:, None] * bf[None, :])
    for k in (C, D):
        veg[:, k] *= crop.astype(np.float32)[:, None, :]
    po = dict(snow_p=a0["snow_p"].copy())
    if ef["care_awc"] > 0 and share["care"].any():
        sm = a0["smax"].copy()
        for k in (C, D):
            sm[:, k] *= (1.0 + ef["care_awc"] * share["care"]).astype(np.float32)
        po["smax"] = sm
    mx = np.zeros((n, core.N_MX), np.float32)
    pools = x["pools"] * pot.pools_mm.values                                         # mm of storage over the catchment, 0.5 m deep
    mx[:, core.MX_RKINF], mx[:, core.MX_RCATCH] = levers.RET_KINF, ef["catch"] * np.minimum(1.0, pools / 1000.0 / POOL_DEPTH / ef["pool_ratio"])
    mx[:, core.MX_SOAK] = share["unseal"]
    mx[:, core.MX_CARE] = ef["care_rain"] * share["care"]
    po["rcap"] = pools.astype(np.float32)
    s = x["stream"]
    mx[:, core.MX_VCAP] = s * pot[f"stream_mm_{('low', 'central', 'high')[j]}"].values
    mx[:, core.MX_VIN] = s * pot.stream_share.values
    mx[:, core.MX_VK] = np.where(attrs["geo"] == 1, ef["v_k_flysch"], ef["v_k"])
    mx[:, core.MX_VWET] = s * pot.stream_wet_share.values * ef["v_wet"]
    mx[:, core.MX_VQ] = ef["v_quick"]
    po["mx"] = mx
    if "trees" in x:                                                                    # share of the catchment that becomes a strip of bank trees
        po["rip"] = (a0["rip"] + ef["trees"] * x["trees"]).astype(np.float32)
    slow = (1.0 - ef["roads"] * share["roads"]).astype(np.float32)
    po["k1"], po["k0"] = a0["k1"] * slow, a0["k0"] * slow
    saved = np.where(b.area_up > feasible.RIVER_KM2, 0.0, x["pump"] * pot.pump_share.values)
    return attrs, veg, po, saved


class Model:
    def __init__(self, runner=None, tag="obs", which="by2050"):
        self.f = fast.Fast(runner, tag)
        self.b, self.e = self.f.b, self.f.e
        self.pot = potential(self.b, which)

    def run(self, X, j=1, eff=None, full=False):
        at, veg, po, saved = setup(self.e, self.pot, X, j, eff)
        return self.f.run(at, veg, po, saved, full)


# ---------------------------------------------------------------------------------------------- single measures
LEVELS = (1 / 3, 2 / 3, 1.0)
POOL_LEVELS = (0.03, 0.10, 1 / 3, 2 / 3, 1.0)           # the first pools do most of the work


def levels(k):
    return POOL_LEVELS if k == "pools" else LEVELS


KEEP = ("dry", "spell", "gw", "soil", "ret", "recharge", "aet", "quick", "base", "pumped", "km30", "km50", "km90")


def redo(which, names):
    """Runs single measures again and puts them into an existing singles file."""
    f = OUT / f"singles_{which}.npz"
    d = dict(np.load(f))
    m = Model(which=which)
    for k in names:
        for lv in levels(k):
            o = m.run({k: lv})
            for q in KEEP:
                d[f"{k}|{lv:.3f}|{q}"] = o[q].astype(np.float32)
            print(k, round(lv, 2), round(float(np.nansum(o["dry"] * m.f.km) / m.f.km.sum()), 2), flush=True)
    np.savez(f, **d)


def singles(which="by2050", part=None):
    """Every measure alone at three sizes, central effects: one model run each -> data/results/health/singles_<which>.npz
    part (0 or 1): half of the measures, in singles_<which>_<part>.npz, so that two processes can share the work (then `join`)."""
    OUT.mkdir(parents=True, exist_ok=True)
    m = Model(which=which)
    d = {}
    todo = [None] + MEASURES
    for k in todo if part is None else todo[part::2]:
        for lv in ((0.0,) if k is None else levels(k)):
            o = m.run({} if k is None else {k: lv})
            for q in KEEP:
                d[f"{k or 'today'}|{lv:.3f}|{q}"] = o[q].astype(np.float32)
            print(k, round(lv, 2), round(float(np.nansum(o["dry"] * m.f.km) / m.f.km.sum()), 2), flush=True)
    np.savez(OUT / f"singles_{which}{'' if part is None else f'_{part}'}.npz", km=m.f.km, area=m.b.area, **d)


def join(which):
    d = {}
    for part in (0, 1):
        f = OUT / f"singles_{which}_{part}.npz"
        d |= dict(np.load(f))
        f.unlink()
    np.savez(OUT / f"singles_{which}.npz", **d)


class Plan:
    """Chooses, for every catchment, the cheapest steps of the measures and corrects them with model runs."""

    def __init__(self, cost="central", which="by2050"):
        z = np.load(OUT / f"singles_{which}.npz")
        self.z, self.km, self.area = z, z["km"], z["area"]
        self.n = len(self.km)
        self.pot = pd.read_parquet(POT / f"potential_{which}.parquet").set_index("uid").reindex(range(self.n))
        self.today = z["today|0.000|dry"].astype(float)
        ref = pd.read_parquet(OUT / "ref_reaches.parquet")
        s = ref[ref.small]
        g = lambda c: ((s[c] * s.km).groupby(s.uid).sum() / s.km.groupby(s.uid).sum()).reindex(range(self.n)).values  # noqa: E731
        self.ref60, self.ref6190 = g("dry_1961_1970"), g("dry_1961_1990")
        # gain in dry days and yearly cost of each step of each measure
        nl = max(len(levels(k)) for k in MEASURES)
        self.width = np.zeros((len(MEASURES), nl))                # size of each step as a share of the full dose
        self.gain = np.zeros((len(MEASURES), nl, self.n))
        self.cost = np.zeros((len(MEASURES), nl, self.n))
        for i, k in enumerate(MEASURES):
            full = self.pot[f"{k}_qty"].values * self.pot[f"{k}_annual_{cost}"].values           # CZK a year at 100 % of the potential
            prev, low = 0.0, 0.0
            for l_, lv in enumerate(levels(k)):
                g_ = np.nan_to_num(self.today - z[f"{k}|{lv:.3f}|dry"])
                self.gain[i, l_] = g_ - prev
                prev = g_
                self.width[i, l_] = lv - low
                low = lv
                self.cost[i, l_] = np.nan_to_num(full) * self.width[i, l_]
        self.c = np.ones(self.n)                                  # model result of a mix / sum of the single effects

    def pick(self, need, price=None, allowed=None, cap=None):
        """Steps for every catchment. need (N,): dry days to win (NaN or <= 0: none). price: highest yearly cost
        accepted per km of small stream and dry day won (CZK; a number or one per catchment), None = whatever it takes.
        cap (measures, N): largest share of the full dose allowed there."""
        price = None if price is None else np.broadcast_to(np.asarray(price, float), (self.n,))
        nm, nl = self.gain.shape[:2]
        X = np.zeros((nm, self.n))
        got = np.zeros(self.n)
        for u in range(self.n):
            if not need[u] > 0:
                continue
            step = np.zeros(nm, int)
            want = need[u] / max(self.c[u], 0.2)
            while got[u] < want:
                best, bi = np.inf, -1
                for i in range(nm):
                    if cap is not None and X[i, u] >= cap[i, u] - 1e-9:
                        continue
                    if step[i] >= nl or self.width[i, step[i]] <= 0 or (allowed is not None and not allowed[i]):
                        continue
                    g = self.gain[i, step[i], u]
                    if g <= 1e-6 or (self.cost[i, step[i], u] <= 0 and self.pot[f"{MEASURES[i]}_qty"].values[u] <= 0):
                        continue
                    e = self.cost[i, step[i], u] / (g * self.c[u] * self.km[u])
                    if e < best:
                        best, bi = e, i
                if bi < 0 or (price is not None and best > price[u]):
                    break
                g = self.gain[bi, step[bi], u]
                f = min(1.0, (want - got[u]) / g)                  # the last step only as far as needed
                if cap is not None:
                    f = min(f, (cap[bi, u] - X[bi, u]) / self.width[bi, step[bi]])
                X[bi, u] += f * self.width[bi, step[bi]]
                got[u] += f * g
                step[bi] += 1
        return X, got

    def annual(self, X):
        """Yearly cost of a plan by measure and catchment, CZK."""
        out = np.zeros_like(X)
        for i in range(X.shape[0]):
            out[i] = X[i] * self.cost[i].sum(0)
        return out

    def solve(self, m, need, price=None, allowed=None, rounds=5, log=True, cap=None):
        """Pick, run, correct the catchment factors, pick again."""
        for r in range(rounds):
            X, got = self.pick(need, price, allowed, cap)
            o = m.run({k: X[i] for i, k in enumerate(MEASURES)})
            real = self.today - o["dry"]
            ok = got > 0.5
            self.c[ok] = np.clip(0.5 * self.c[ok] + 0.5 * real[ok] / got[ok], 0.2, 1.5) if r else np.clip(real[ok] / got[ok], 0.2, 1.5)
            if log:
                w = self.km / self.km.sum()
                hit = (need > 0) & (real >= 0.98 * need)
                print("round", r, "days", round(float(np.nansum(o["dry"] * w)), 2), "catchments at target", int(hit.sum()), "km", round(self.km[hit].sum()),
                      "cost bn/a", round(self.annual(X).sum() / 1e9, 2), "median factor", round(float(np.median(self.c[ok])), 2), flush=True)
        return X, o


# ---------------------------------------------------------------------------------------------- plans
RATIO, NEED = 0.9, 5.0          # a catchment is back when 90 % of its extra dry days are undone; fewer than 5 extra days: nothing to do


def need(p: Plan, ratio=RATIO):
    d = p.today - p.ref60
    return np.where(d >= NEED, ratio * d, 0.0)


def save_plan(name, p: Plan, X, o, nd):
    np.savez(OUT / f"plan_{name}.npz", X=X.astype(np.float32), need=nd, cost=p.annual(X), today=p.today, ref60=p.ref60, km=p.km, area=p.area, factor=p.c,
             **{k: np.asarray(o[k], np.float32) for k in KEEP})
    real = p.today - o["dry"]
    hit = (nd > 0) & (real >= 0.98 * nd)
    w, mm = p.km / p.km.sum(), p.area.sum() / 1000.0
    wa = p.area / p.area.sum()
    c = p.annual(X)
    t = {k: float((wa * (o[k] - p.z[f"today|0.000|{k}"])).sum() * mm) for k in ("gw", "soil", "ret")}
    s = dict(name=name, dry=float(np.nansum(o["dry"] * w)), spell=float(np.nansum(o["spell"] * w)), back_n=int(hit.sum()), back_km=float(p.km[hit].sum()),
             need_n=int((nd > 0).sum()), need_km=float(p.km[nd > 0].sum()), cost_bn=float(c.sum() / 1e9), cost_back_bn=float(c[:, hit].sum() / 1e9),
             gw_mil=t["gw"], soil_mil=t["soil"], ret_mil=t["ret"], **{f"cost_{k}": float(c[i].sum() / 1e6) for i, k in enumerate(MEASURES)})
    pd.Series(s).to_json(OUT / f"plan_{name}.json")
    print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items()}, flush=True)
    return s


def plan(which="most"):
    """The cheapest way back for every catchment, then plans under a ceiling price."""
    p, m = Plan(which=which), Model(which=which)
    nd = need(p)
    X, o = p.solve(m, nd, rounds=6)
    save_plan(f"{which}_back", p, X, o, nd)
    for price in (1, 3000, 6000, 12000, 20000, 35000, 60000):         # CZK per km of small stream and dry day won, a year
        q = Plan(which=which)
        X, o = q.solve(m, nd, price=price, rounds=3, log=False)
        save_plan(f"{which}_price{price}", q, X, o, nd)
    for f in (0.1, 0.25, 0.5, 1.0):                                  # the same share of everything everywhere, to compare
        q = Plan(which=which)
        X = np.full((len(MEASURES), q.n), f)
        X[MEASURES.index("stream")] = 0
        save_plan(f"{which}_even{int(100 * f)}", q, X, m.run({k: X[i] for i, k in enumerate(MEASURES)}), nd)


def go_full(e, pot, X, j=1, eff=None):
    """The plan through the whole model: rivers, reservoirs and every reach (as feasible.Runner.go)."""
    b = e.b
    attrs, veg, po, saved = setup(e, pot, X, j, eff)
    hum = project._routing(e.h0)
    hum["gw_abs"] = hum["gw_abs"] * (1.0 - saved)[:, None]                        # water left in the ground reaches the rivers too
    r = b.run(e.theta, state=e.state, human=hum, outputs=goals.GOUT + ("ret",), class_yield=True, attrs=attrs, veg=veg, par_override=po, forcing=e.forcing)
    if e.forcing is not None:
        r["time"] = e.forcing["time"]
    took = fast.net_base(r["base"], fast.pump_mm(b, e.h0["gw_abs"]), pd.DatetimeIndex(r["time"]).month.values, saved)
    r["runoff"] -= took
    fs, k2, k3 = e.a0["fslow"], e.a0["k2"], e.a0["k3"]
    m = e.m
    st = feasible.reachflow.reach_statistics(levers._WithAttrs(b, attrs), r, e.re, e.ra, {e.period: goals._dates(e.period)}, base_ref_units=np.load(fast.BASE_REF))
    add = -took[:, m].mean(1)
    del took
    u = pd.DataFrame(dict(uid=b.units.uid.values, gw=(r["lz"][:, m] + r["uz"][:, m]).mean(1) + add * ((1 - fs) / k2 + fs / k3), soil=r["soil_mm"][:, m].mean(1), ret=r["ret"][:, m].mean(1),
                          recharge=r["recharge"][:, m].mean(1) * 365.25, aet=r["aet"][:, m].mean(1) * 365.25, quick=r["quick"][:, m].mean(1) * 365.25))
    g = b.units[b.units.gauge.fillna("").astype(str) != ""]
    q = pd.DataFrame({str(k): r["q"][i][m] for i, k in zip(g.index, g.gauge)}, index=pd.DatetimeIndex(r["time"])[m])
    q["outlet"] = r["q"][e.out][m]
    d = st[f"{e.period}:dry_base"].rename("dry_base")
    return d, u, q


def full(names, js=(1,), runner=None, tag=""):
    e = runner or feasible.Runner()
    pot = potential(e.b, "most")
    for n in names:
        for j in js:
            z = None if n == "today" else np.load(OUT / f"plan_{n}.npz")
            X = {} if z is None else {k: z["X"][i] for i, k in enumerate(MEASURES)}
            if z is not None and "trees" in z.files:
                X["trees"] = z["trees"]
            d, u, q = go_full(e, pot, X, j)
            s = feasible.summary(d, u, e.b.area, e.re) | dict(ret_mil_m3=float((e.b.area / e.b.area.sum() * u.ret).sum() * e.b.area.sum() / 1000),
                q_mean=float(q.outlet.mean()), q355=float(np.quantile(q.outlet, 1 - 355 / 365.25)), peak=float(q.outlet.groupby(q.index.year).max().mean()))
            f = f"full_{tag}{n}" + ("" if j == 1 else f"_{('low', 'central', 'high')[j]}")
            d.to_frame().rename_axis("rid").to_parquet(OUT / f"{f}_reaches.parquet")
            u.to_parquet(OUT / f"{f}_units.parquet")
            q.astype(np.float32).to_parquet(OUT / f"{f}_q.parquet")
            pd.Series(s).to_json(OUT / f"{f}.json")
            print(f, {k: round(v, 2) for k, v in s.items()}, flush=True)


CEILING = 320_700.0       # CZK a year: what one km of small stream costs to rebuild (data/health/costs, stream_small)
ELSEWHERE = 12_000.0      # CZK per km and dry day won, in the catchments that cannot come back


def focus(ceiling=CEILING, elsewhere=ELSEWHERE, name="plan", cost="central", j=1, eff=None):
    """The first part of the plan. (1) Catchments that come back to the 1960s for at most `ceiling` CZK a year and km get whatever
    that takes, up to the technical end. (2) Everywhere else the cheap steps only, no further than owners, forest age
    and market allow by 2050."""
    p, m = Plan(cost=cost, which="most"), Model(which="most")
    nd = need(p)
    X, o = p.solve(m, nd, rounds=6)
    save_plan(f"{name}_back", p, X, o, nd)
    real = p.today - o["dry"]
    c = p.annual(X).sum(0)
    F = (nd > 0) & (real >= 0.98 * nd) & (c <= ceiling * p.km)
    small = potential(m.b, "by2050")
    cap = np.ones_like(X)
    for i, k in enumerate(MEASURES):
        with np.errstate(invalid="ignore", divide="ignore"):
            r = np.nan_to_num(small[f"{k}_qty"].values / p.pot[f"{k}_qty"].values)
        cap[i, ~F] = np.clip(r, 0, 1)[~F]
    price = np.where(F, np.inf, elsewhere)
    wish = np.where(nd > 0, nd, np.where(p.km > 0, 0.0, 0.0))
    q = Plan(cost=cost, which="most")
    q.c = p.c.copy()
    X, o = q.solve(m, wish, price=price, rounds=5, cap=cap)
    s = save_plan(name, q, X, o, nd)
    np.save(OUT / f"{name}_focus.npy", F)
    w = p.km[F] / p.km[F].sum()
    print("focus", int(F.sum()), "catchments", round(p.area[F].sum()), "km2", round(p.km[F].sum()), "km; days today / plan / 1960s", *(round(float((v[F] * w).sum()), 1) for v in (p.today, o["dry"], p.ref60)),
          "cost there, mil", round(p.annual(X)[:, F].sum() / 1e6), "elsewhere", round(p.annual(X)[:, ~F].sum() / 1e6), flush=True)
    return s


ALIVE = 30                # a stream is called living when it is without groundwater-fed flow on at most this many days a year:
                          # with 30-90 dry days about a third of the insect kinds is missing (data/health/evidence)
PRICES = (3000, 6000, 9000, 12000, 16000, 22000, 30000, 45000, 80000)
VALUE = 1.5e6             # CZK a year paid at most for one more km of living stream


def options():
    """Outside the focus catchments: ten settings of the measures per catchment, from the cheapest steps only to nearly everything that is
    possible by 2050, each run through the model -> options.npz"""
    F = np.load(OUT / "plan_focus.npy")
    p, m = Plan(which="most"), Model(which="most")
    nd = need(p)
    small = potential(m.b, "by2050")
    cap = np.zeros((len(MEASURES), p.n))
    for i, k in enumerate(MEASURES):
        with np.errstate(invalid="ignore", divide="ignore"):
            cap[i] = np.clip(np.nan_to_num(small[f"{k}_qty"].values / p.pot[f"{k}_qty"].values), 0, 1)
    want = np.where(p.km > 0, np.maximum(p.today, 0.0), 0.0)                 # no target: as far as the price allows
    want[F] = 0.0
    XX, d = [], {k: [] for k in KEEP}
    for price in (1,) + PRICES:
        q = Plan(which="most")
        X, o = q.solve(m, want, price=price, rounds=2, log=False, cap=cap)
        XX.append(X)
        for k in KEEP:
            d[k].append(o[k])
        w = p.km / p.km.sum()
        print(price, "days", round(float(np.nansum(o["dry"] * w)), 1), "km alive", round(o["km30"].sum()), "cost mil", round(p.annual(X).sum() / 1e6), flush=True)
    np.savez(OUT / "options.npz", X=np.array(XX, np.float32), price=np.array((1,) + PRICES), **{k: np.array(v, np.float32) for k, v in d.items()})


def living(value=VALUE, name="plan"):
    """The proposed plan: the focus catchments get what brings them back to 1961-1970; every other catchment gets the setting that keeps
    most km of its streams alive for the money (length under 30 and under 50 dry days, mean of the two, so that single
    reaches at the edge weigh less)."""
    p, m = Plan(which="most"), Model(which="most")
    F, z, o = np.load(OUT / "plan_focus.npy"), np.load(OUT / "plan_focusonly.npz"), np.load(OUT / "options.npz")
    base = {k: p.z[f"today|0.000|{k}"] for k in ("km30", "km50")}
    gain = 0.5 * sum(o[k] - base[k] for k in base)
    cost = np.array([p.annual(x).sum(0) for x in o["X"]])
    v = gain - cost / value
    best, i = v.argmax(0), np.arange(p.n)
    use = ~F & (v[best, i] > 0)
    X = z["X"].astype(float) * F
    X[:, use] = o["X"][best, :, i].T[:, use]
    b = MEASURES.index("barley")                                            # costs nothing: everywhere it helps, as far as the market allows by 2050
    rest = ~F & ~use
    X[b, rest] = o["X"][0][b, rest]
    r = m.run({k: X[n] for n, k in enumerate(MEASURES)})
    s = save_plan(name, p, X, r, need(p))
    c = p.annual(X).sum(0) / 1e6
    print("catchments: focus", int(F.sum()), "living", int(use.sum()), "| km alive today", round(base["km30"].sum()), "plan", round(r["km30"].sum()), "| cost focus", round(c[F].sum()), "living", round(c[use].sum()),
          "| km alive won: focus", round((r["km30"] - base["km30"])[F].sum()), "living", round((r["km30"] - base["km30"])[use].sum()), flush=True)
    np.save(OUT / "plan_living.npy", use)
    rows = []                                                              # the curve: what other prices for a living km would give
    for val in (0.2e6, 0.4e6, 0.7e6, 1e6, 1.5e6, 2e6, 3e6, 5e6, 1e7, 3e7):
        v = gain - cost / val
        k = v.argmax(0)
        u = ~F & (v[k, i] > 0)
        rows.append(dict(value=val, catchments=int(u.sum()), cost_mil=cost[k, i][u].sum() / 1e6, km_alive=(o["km30"][k, i] - base["km30"])[u].sum(), km50=(o["km50"][k, i] - base["km50"])[u].sum(),
                         km_days=np.nansum(((p.today - o["dry"][k, i]) * p.km)[u])))
    t = pd.DataFrame(rows)
    f = dict(value=0, catchments=int(F.sum()), cost_mil=c[F].sum(), km_alive=(z["km30"] - base["km30"])[F].sum(), km50=(z["km50"] - base["km50"])[F].sum(), km_days=np.nansum(((p.today - z["dry"]) * p.km)[F]))
    t = pd.concat([pd.DataFrame([f]), t])
    t.round(2).to_csv(OUT / "living_curve.csv", index=False)
    print(t.round(1).to_string())
    return s


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "singles":
        singles(sys.argv[2] if len(sys.argv) > 2 else "by2050", int(sys.argv[3]) if len(sys.argv) > 3 else None)
    elif cmd == "join":
        join(sys.argv[2])
    elif cmd == "redo":
        redo(sys.argv[2], sys.argv[3].split(","))
    elif cmd == "full":
        full(sys.argv[2].split(","), tuple(J[x] for x in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["central"])))
    elif cmd == "future":
        i = int(sys.argv[3])
        full(sys.argv[2].split(","), runner=fast.future_runner(i), tag=f"fut{i}_")
    elif cmd == "focus":
        focus(name="focusonly")
        np.save(OUT / "plan_focus.npy", np.load(OUT / "focusonly_focus.npy"))
    elif cmd == "options":
        options()
    elif cmd == "living":
        living()
    elif cmd == "plan":
        plan(sys.argv[2])
    else:
        raise SystemExit(__doc__)
