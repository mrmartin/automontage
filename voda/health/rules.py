"""How much of the result hangs on the rule that says when a small stream dries?

The model spreads the groundwater-fed flow of a catchment over its mapped streams. The network shrinks as the flow falls:
flowing length = (flow / reference flow) ^ beta. We use beta 0.35 (Godsey and Kirchner 2014) and the flow exceeded on 25 % of
the days of 1961-1990 as reference. Neither is measured here. Six rules span what is plausible: beta 0.2, 0.35, 0.5, reference = the flow
exceeded on 25 % or 50 % of the days.

    python -m voda.health.rules past            # 1961-1970 under the six rules -> rules_past.npz
    python -m voda.health.rules past held       # the same for six rules in between, kept out of every choice (also: options held, check NAMES held)
    python -m voda.health.rules options         # the ten settings of every catchment under the six rules -> options_rules.npz
    python -m voda.health.rules living          # the plan outside the focus catchments, chosen over the six rules -> plan_plan.npz, living_choice.csv
    python -m voda.health.rules climates I,J    # water plan, rebuilt streams and bank trees in climate runs (today = -1) under the six rules -> rules_climate_I.npz
    python -m voda.health.rules map             # the rules against the streams the state map draws as intermittent -> rules_map.csv
    python -m voda.health.rules velicka         # the worst drying of one river network, against the field-trained model of DRYvER
    python -m voda.health.rules check NAMES     # today and finished plans under the six rules -> rules_check.csv
"""
from __future__ import annotations

import gc
import sys

import numpy as np
import pandas as pd

from voda.model import fast, goals, project, reachflow
from voda.model import health as H
from voda.model.basin import Basin

OUT = H.OUT
RULES = [(q, b) for q in (0.75, 0.5) for b in (0.2, 0.35, 0.5)]           # quantile of the daily flow taken as reference, beta
HELD = [(0.75, 0.275), (0.75, 0.425), (0.5, 0.275), (0.5, 0.425), (0.625, 0.25), (0.625, 0.45)]          # in between: never used to choose, only to test
MAIN = 1
LIMITS = (10, 20, 30, 40, 50, 60, 75, 90, 105, 120, 150, 200)               # dry days: length of streams under each is kept


# Share of the kinds of animals a stream keeps by its dry days a year: no clear loss up to about 20 days, a third gone at 30-90, half at 90-150
# (data/health/evidence/stream_life.md); above 150 days ASSUMED. It has no cliff, so single streams at the edge of a class do not decide.
DAYS, KEPT = (0, 10, 20, 60, 120, 200, 365), (1.0, 0.99, 0.97, 0.66, 0.5, 0.4, 0.3)
VALUE = 3.4e6                          # CZK a year paid at most for one more km of stream with all its kinds of animals


def life(q, km, pre=""):
    """km of small stream x share of kinds kept, from the lengths under each limit of dry days: (..., rule, catchment)."""
    e = (0,) + LIMITS + (365,)
    v = np.interp([(a + b) / 2 for a, b in zip(e[:-1], e[1:])], DAYS, KEPT)
    return v[-1] * km + sum((v[n] - v[n + 1]) * q[f"{pre}km{x}"] for n, x in enumerate(LIMITS))


def past(rules=RULES, tag=""):
    """Dry days and living km of 1961-1970 by catchment under each rule, and the reference flows."""
    th = project.load_theta()
    b = Basin("1960-01-01", "1990-12-31")
    warm = b.run(th, tslice=slice(0, 3653))["state"]
    h = project.present_system(b, history=True)
    r = b.run(th, human=project._routing(h), outputs=("runoff", "base"), class_yield=True, state=warm)
    p = h["hist"]
    fast._net(r["base"], fast.pump_mm(b, p["gw_abs"]).transpose(1, 0, 2).reshape(b.n, -1).astype(np.float32), p["year_index"].astype(np.int64) * 12 + b.month.astype(np.int64) - 1,
              np.ones(b.n), fast.GW_CAP)
    re_, ra = goals._inputs()[:2]
    n = fast.network(b, re_, ra, r["class_yield"].mean(2))
    qb = reachflow.trailing_min(r["q"], reachflow.BASE_WINDOW)
    y = b.time.year.values
    d = {}
    for name, a, z in (("60s", 1961, 1970), ("6190", 1961, 1990)):
        m = (y >= a) & (y <= z)
        base, q, yr = np.ascontiguousarray(r["base"][:, m]), np.ascontiguousarray(qb[:, m]).astype(np.float32), y[m].astype(np.int64)
        for k, (qu, beta) in enumerate(rules):
            ref = np.quantile(r["base"][:, (y >= 1961) & (y <= 1990)].astype(float), qu, axis=1)
            o, sp = np.zeros(len(n["rid"])), np.zeros(len(n["rid"]))
            fast._dry(base, ref, n["r0"], n["wa"], n["nxt"], n["rank"], n["order"], n["i0"], n["ir"], n["iu"], q, yr, o, sp, beta)
            o /= m.sum() / 365.25
            s = n["small"]
            km = np.bincount(n["uid"][s], n["km"][s], b.n)
            with np.errstate(invalid="ignore", divide="ignore"):
                d[f"{name}|{k}|dry"] = np.bincount(n["uid"][s], (o * n["km"])[s], b.n) / km
            for lim in (30, 50):
                d[f"{name}|{k}|km{lim}"] = np.bincount(n["uid"][s & (o < lim)], n["km"][s & (o < lim)], b.n)
            d[f"ref|{k}"] = ref
        print(name, [round(float(np.nansum(d[f"{name}|{k}|dry"] * km) / km.sum())) for k in range(6)], flush=True)
    np.savez(OUT / f"rules_past{tag}.npz", km=km, **d)


class Rules:
    """A model whose runs are read under all six rules."""

    def __init__(self, runner=None, tag="obs", rules=RULES, held=""):
        self.m, self.rules = H.Model(runner, tag, "most"), rules
        z = np.load(OUT / f"rules_past{held}.npz")
        self.ref, self.z = [z[f"ref|{k}"] for k in range(len(rules))], z

    def run(self, X, j=1, eff=None):
        """-> {dry, km10 ... km200: (rule, catchment)}"""
        f = self.m.f
        base = self.m.run(X, j, eff, full=True)["r"]["base"]
        d = {}
        for k, (_, beta) in enumerate(self.rules):
            dry, _s = f.reaches(base, self.ref[k], beta)
            n, s = f.net, f.net["small"]
            le = {f"km{x}": np.bincount(n["uid"][s & (dry < x)], n["km"][s & (dry < x)], f.b.n) for x in LIMITS}
            for a, v in dict(dry=f.by_unit(dry), **le).items():
                d.setdefault(a, []).append(v)
        del base
        gc.collect()
        return {a: np.array(v) for a, v in d.items()}


def options(rules=RULES, tag=""):
    r, o = Rules(rules=rules, held=tag), np.load(OUT / "options.npz")
    d = {}
    for i in range(-1, len(o["X"])):
        q = r.run({} if i < 0 else {k: o["X"][i][n] for n, k in enumerate(H.MEASURES)})
        for a, v in q.items():
            d.setdefault(a, []).append(v.astype(np.float32))
        print(i, "living km under each rule", q["km30"].sum(1).round(), flush=True)
    np.savez(OUT / f"options_rules{tag}.npz", **{a: np.array(v[1:]) for a, v in d.items()}, **{f"today_{a}": v[0] for a, v in d.items()})


def living(value=VALUE, name="plan"):
    """The proposed water plan. Focus catchments get what brings them back to 1961-1970. Every other catchment gets, of ten settings, the one
    that adds most life to its streams for the money, on average over the six drying rules. The table compares this choice with two others
    for the same money: the earlier one (main rule only, km under 30 and 50 dry days) and the cheapest dry days; each is also read under six other rules."""
    p, m = H.Plan(which="most"), H.Model(which="most")
    F, z, o = np.load(OUT / "plan_focus.npy"), np.load(OUT / "plan_focusonly.npz"), np.load(OUT / "options.npz")
    q, hq = np.load(OUT / "options_rules.npz"), np.load(OUT / "options_rules_held.npz")
    cost, i = np.array([p.annual(x).sum(0) for x in o["X"]]), np.arange(p.n)

    def won(r, kind):
        if kind == "life":
            return life(r, p.km) - life(r, p.km, "today_")[None]
        if kind == "days":
            return np.nan_to_num((r["today_dry"][None] - r["dry"]) * p.km)
        return sum(r[f"km{x}"] - r[f"today_km{x}"][None] for x in ((30, 50) if kind == "km3050" else (30,))) / (2 if kind == "km3050" else 1)

    def pick(gain, val):
        v = gain - cost / val
        k = v.argmax(0)
        return k, ~F & (v[k, i] > 0)

    def same_money(gain, mil):
        lo, hi = 1e2, 1e10
        for _ in range(60):
            x = (lo * hi) ** 0.5
            k, u = pick(gain, x)
            lo, hi = (x, hi) if cost[k, i][u].sum() / 1e6 < mil else (lo, x)
        return pick(gain, hi)

    g = won(q, "life").mean(1)
    k, use = pick(g, value)
    mil = cost[k, i][use].sum() / 1e6
    X = z["X"].astype(float) * F
    X[:, use] = o["X"][k, :, i].T[:, use]
    b = H.MEASURES.index("barley")                                          # costs nothing: everywhere it helps, as far as the market allows by 2050
    rest = ~F & ~use
    X[b, rest] = o["X"][0][b, rest]
    r = m.run({kk: X[n] for n, kk in enumerate(H.MEASURES)})
    H.save_plan(name, p, X, r, H.need(p))
    np.save(OUT / "plan_living.npy", use)
    rows = []
    for nm, (kk, u) in {"six rules, share of kinds kept": (k, use), "one rule, 30-day line": same_money(won(q, "km3050")[:, MAIN], mil), "one rule, share of kinds kept": same_money(won(q, "life")[:, MAIN], mil),
                        "cheapest dry days": same_money(won(q, "days").mean(1), mil)}.items():
        for tag, rr, rl in (("used", q, RULES), ("held", hq, HELD)):
            for n, (qu, be) in enumerate(rl):
                rows.append(dict(choice=nm, rules=tag, reference=qu, beta=be, catchments=int(u.sum()), cost_mil=cost[kk, i][u].sum() / 1e6, km30=won(rr, "km30")[kk, n, i][u].sum(), life_km=won(rr, "life")[kk, n, i][u].sum(),
                                 km_days=won(rr, "days")[kk, n, i][u].sum()))
    d = pd.DataFrame(rows)
    d.round(2).to_csv(OUT / "living_choice.csv", index=False)
    print(d.groupby(["choice", "rules"], sort=False)[["catchments", "cost_mil", "km30", "life_km", "km_days"]].agg(["mean", "min", "max"]).round(0).to_string())
    rows = []
    for val in (1e6, 2e6, value, 5e6, 8e6, 1.5e7, 3e7):
        kk, u = pick(g, val)
        rows.append(dict(value=val, catchments=int(u.sum()), cost_mil=cost[kk, i][u].sum() / 1e6, km30_held=won(hq, "km30")[kk, :, i][u].sum(0).mean(), life_held=won(hq, "life")[kk, :, i][u].sum(0).mean()))
    d = pd.DataFrame(rows)
    d.round(2).to_csv(OUT / "living_curve.csv", index=False)
    print(d.round(0).to_string())


def climates(ids):
    """Km under each limit for the water plan, the same with streams rebuilt everywhere (streamtest) and with trees on every bare bank (treetest)."""
    for i in ids:
        r = Rules() if i < 0 else Rules(fast.future_runner(i), f"fut{i}")
        d = {}
        for nm in ("plan", "streamtest", "treetest"):
            q = r.run(load_plan(nm))
            d |= {f"{nm}_{a}": v.astype(np.float32) for a, v in q.items()}
            print(i, nm, "living km", q["km30"].sum(1).round(), "life km", life(q, r.m.f.km).sum(1).round(), flush=True)
        np.savez(OUT / f"rules_climate_{i}.npz", **d)
        del r
        gc.collect()


def load_plan(name):
    if name == "today":
        return {}
    z = np.load(OUT / f"plan_{name}.npz")
    X = {k: z["X"][n] for n, k in enumerate(H.MEASURES)}
    return X | ({"trees": z["trees"]} if "trees" in z.files else {})


def on_map():
    """Share of small streams (Czech part, order 1-2) dry over 30 to 200 days a year under every rule, against the share the 1:10,000 state map draws as intermittent."""
    from scipy.stats import spearmanr
    abroad = pd.read_parquet(project.ROOT / "data/model/units.parquet").set_index("uid").foreign_frac.values
    km = np.load(OUT / "plan_health.npz")["km"]
    f = pd.read_parquet(project.ROOT / "data/health/barriers/reach_map_flags.parquet")
    f = f[f.strahler <= 2]
    g = f.assign(k=f.length_m / 1000, i=f.length_m / 1000 * f.map_intermittent).groupby("uid")[["k", "i"]].sum().reindex(range(len(km))).fillna(0)
    ok = (abroad < 0.05) & (km > 0) & (g.k.values > 0)
    rows = []
    for tag, rl in (("", RULES), ("_held", HELD)):
        z, q = np.load(OUT / f"options_rules{tag}.npz"), np.load(OUT / f"rules_past{tag}.npz")
        for n, (a, b) in enumerate(rl):
            rows.append(dict(rules=tag[1:] or "used", reference=a, beta=b, map_intermittent_pct=100 * g.i.sum() / g.k.sum(), over30_1960s_pct=100 * (1 - q[f"60s|{n}|km30"][ok].sum() / km[ok].sum()),
                             **{f"over{x}_pct": 100 * (1 - z[f"today_km{x}"][n][ok].sum() / km[ok].sum()) for x in (30, 90, 150, 200)}, rank_corr=spearmanr(z["today_dry"][n][ok], (g.i / g.k).values[ok], nan_policy="omit")[0]))
    d = pd.DataFrame(rows)
    d.round(3).to_csv(OUT / "rules_map.csv", index=False)
    print(d.round(2).to_string())


def velicka(outlet=16485):
    """Share of the Velička network (184 km2) without groundwater flow, mean and worst day 1996-2025, under every rule: the EU project DRYvER, whose model was
    trained on field observations there, has about two thirds of it dry in the worst event (HESS 29, 1615, 2025; read as a search extract)."""
    up = pd.read_parquet(project.ROOT / "data/model/reaches.parquet").groupby("next_rid").rid.apply(list).to_dict()
    s, todo = set(), [outlet]
    while todo:
        a = todo.pop()
        s.add(a)
        todo += up.get(a, [])
    rows = []
    for tag, rl in (("", RULES), ("_held", HELD)):
        r = Rules(rules=rl, held=tag)
        f = r.m.f
        n, base = f.net, r.m.run({}, full=True)["r"]["base"]
        k = np.isin(n["rid"], list(s))
        km, u = n["km"][k][:, None], n["uid"][k]
        for i, (q, b) in enumerate(rl):
            act = np.minimum((base[u] / np.maximum(r.ref[i][u], 1e-9)[:, None]) ** b, 1)
            dry = 100 * (((n["rank"][k][:, None] > act) & n["small"][k][:, None]) * km).sum(0) / km.sum()
            rows.append(dict(rules=tag[1:] or "used", reference=q, beta=b, network_km=float(km.sum()), mean_pct=dry.mean(), summer_pct=dry[np.isin(f.time.month, [7, 8, 9])].mean(), worst_pct=dry.max(), worst_day=str(f.time[dry.argmax()].date())))
    d = pd.DataFrame(rows)
    d.round(1).to_csv(project.ROOT / "data/health/drying/velicka.csv", index=False)
    print(d.round(1).to_string())


def check(names, rules=RULES, tag=""):
    r, F = Rules(rules=rules, held=tag), np.load(OUT / "plan_focus.npy")
    km = r.z["km"]
    w, rows, res = km / km.sum(), [], {}
    for nm in ["today"] + [x for x in names if x != "today"]:
        q = res[nm] = r.run(load_plan(nm))
        for k in range(len(rules)):
            t, p60 = res["today"], r.z[f"60s|{k}|dry"]
            back = (t["dry"][k] - q["dry"][k]) >= 0.9 * 0.98 * (t["dry"][k] - p60)
            rows.append(dict(plan=nm, reference=rules[k][0], beta=rules[k][1], dry_60s=np.nansum(p60 * w), dry=np.nansum(q["dry"][k] * w), alive_60s=r.z[f"60s|{k}|km30"].sum(), alive=q["km30"][k].sum(),
                             won=q["km30"][k].sum() - t["km30"][k].sum(), won_50=q["km50"][k].sum() - t["km50"][k].sum(), won_90=q["km90"][k].sum() - t["km90"][k].sum(),
                             focus_60s=np.nansum((p60 * km)[F]) / km[F].sum(), focus_dry=np.nansum((q["dry"][k] * km)[F]) / km[F].sum(), focus_back_km=km[F & back].sum()))
    d = pd.DataFrame(rows)
    d.round(2).to_csv(OUT / f"rules_check{tag}.csv", index=False)
    print(d.round(0).to_string())


if __name__ == "__main__":
    kw = dict(rules=HELD, tag="_held") if sys.argv[-1] == "held" else {}
    dict(past=lambda: past(**kw), options=lambda: options(**kw), living=living, map=on_map, velicka=velicka, climates=lambda: climates([int(x) for x in sys.argv[2].split(",")]), check=lambda: check(sys.argv[2].split(","), **kw))[sys.argv[1]]()
