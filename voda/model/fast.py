"""Fast scoring of small-stream drying, catchment by catchment (used to search for measures).

    f = Fast()                      # loads forcing, today's state and the stream network (cached after the first time)
    r = f.run(par_override, veg, attrs, add)   # dry days without groundwater-fed flow per catchment, water balance

The full scorer (reachflow.reach_statistics) recomputes every flow statistic of every reach; here only the count of
days without groundwater-fed flow is made, for all reaches at once. Two things are held at today's values: the
split of base flow between the reaches of a catchment, and the low flow that enters from catchments upstream. The
final programmes are always run through the full scorer.

Groundwater pumping (corrected 25 December 2026): the runoff generation knows no pumping, the river routing takes it out of
the outflow of a catchment only. Up to then the count of dry days saw streams without any pumping, today and in the 1960s, and a
plan that saved pumping was given water that "today" had never lost. Now the pumped water is taken out of the base flow that
feeds the small streams in every run: the wells of 1961-1970 in the reference, today's wells in today's run, what is left of them under a
plan (net_base). As in the routing, wells take at most GW_CAP of the base flow of a day; wells beside large rivers draw on the river.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from numba import njit, prange

from . import core, feasible, goals, params, project, reachflow
from .route import GW_CAP

CACHE = project.ROOT / "data/interim/health_cache"
THR = 0.05 / 1000.0
BETA = 0.35


@njit(parallel=True, cache=True, fastmath=True)
def _dry(base, base_ref, r0, wa, nxt, rank, order, i0, i_reach, i_unit, qb, year, out, spell, beta=BETA):
    """Days with less than THR in each reach (out) and the longest run of them in each year, summed over the years
    (spell; year: number of the year of each day). Reaches of unit u are r0[u]:r0[u+1]; wa = base weight x area."""
    n = base.shape[0]
    for u in prange(n):
        a, z = r0[u], r0[u + 1]
        nr = z - a
        if nr == 0:
            continue
        q = np.zeros(nr)
        cnt = np.zeros(nr, np.int64)
        run = np.zeros(nr, np.int64)
        top = np.zeros(nr, np.int64)
        tot = 0.0
        for r in range(a, z):
            tot += wa[r]
        for t in range(base.shape[1]):
            if t > 0 and year[t] != year[t - 1]:
                for r in range(a, z):
                    spell[r] += top[r - a]
                    top[r - a] = 0
                    run[r - a] = 0
            act = 1.0
            if base_ref[u] > 0.0:
                act = (base[u, t] / base_ref[u]) ** beta
                if act > 1.0:
                    act = 1.0
            sw = 0.0
            for r in range(a, z):
                if rank[r] <= act:
                    sw += wa[r]
            sc = base[u, t] * tot / sw / 86.4 if sw > 0.0 else 0.0
            for r in range(a, z):
                q[r - a] = sc * wa[r] if rank[r] <= act else 0.0
            for i in range(i0[u], i0[u + 1]):
                q[i_reach[i] - a] += qb[i_unit[i], t]
            for j in range(a, z):
                r = order[j]
                if q[r - a] < THR:
                    cnt[r - a] += 1
                    run[r - a] += 1
                    if run[r - a] > top[r - a]:
                        top[r - a] = run[r - a]
                else:
                    run[r - a] = 0
                d = nxt[r]
                if d >= 0:
                    q[d - a] += q[r - a]
        for r in range(a, z):
            out[r] = cnt[r - a]
            spell[r] += top[r - a]


@njit(parallel=True, cache=True)
def _net(base, pump, col, keep, cap):
    """Takes the pumped water out of base (n, nt) in place; pump (n, k) mm/d, col (nt,) its column on each day. Returns the mean taken."""
    n, nt = base.shape
    took = np.zeros((n, nt), np.float32)
    for u in prange(n):
        for t in range(nt):
            d = min(pump[u, col[t]] * keep[u], cap * base[u, t])
            base[u, t] -= d
            took[u, t] = d
    return took


def pump_mm(b, gw_abs):
    """Groundwater pumping m3/s (..., n, 12) as mm/d over the catchment, none beside large rivers."""
    return np.where(b.area_up > feasible.RIVER_KM2, 0.0, 86400.0 / (b.area * 1e3))[:, None] * gw_abs


def net_base(base, pump, month, saved=None):
    """Base flow that is left for the streams of each catchment. pump (n, 12) mm/d; saved (n,): share of the pumping that stops."""
    keep = np.ones(base.shape[0]) if saved is None else 1.0 - np.asarray(saved, float)
    return _net(base, pump.astype(np.float32), (np.asarray(month, np.int64) - 1), keep, GW_CAP)


BASE_REF = project.RES / "health/base_ref_net.npy"


def network(b, re, ra, ybar):
    """Reaches sorted by unit with their base-flow weights (as in reachflow.reach_statistics)."""
    re = re.reset_index(drop=True)
    rf = ra.set_index("rid").reindex(re.rid)[["f_forest", "f_grass", "f_crop", "f_crop_drained", "f_builtup", "f_water"]].values
    frac = b.attrs["frac"]
    g = re.groupby("uid").indices
    up = pd.Series(np.arange(b.n)).groupby(b.down).apply(list).to_dict()
    r0 = np.zeros(b.n + 1, np.int64)
    pos_all, wa, nxt, rank, order, i0, ir, iu = [], [], [], [], [], [0], [], []
    c = 0
    for u in range(b.n):
        pos = np.asarray(g.get(u, np.zeros(0, int)))
        nr = len(pos)
        if nr:
            area = re.local_area_km2.values[pos].astype(float)
            if area.sum() <= 0:
                area = np.full(nr, b.area[u] / nr)
            area *= b.area[u] / area.sum()
            f = np.where(np.isfinite(rf[pos]), rf[pos], 0.0)
            f[f.sum(1) <= 0] = frac[u]
            wb = (f @ ybar[u] + 1e-6) / (frac[u] @ ybar[u] + 1e-6)
            wb *= area.sum() / (wb * area).sum()
            loc = {int(r): i for i, r in enumerate(re.rid.values[pos])}
            n_l = np.array([loc.get(int(x), -1) for x in re.next_rid.values[pos]], np.int64)
            ua = re.up_area_km2.values[pos]
            L = re.length_m.values[pos].astype(float)
            desc = np.argsort(-ua, kind="stable")
            cum = np.cumsum(L[desc]) - L[desc]
            rk = np.empty(nr)
            rk[desc] = cum / max(L.sum(), 1.0)
            pos_all.append(pos); wa.append(wb * area); rank.append(rk)
            nxt.append(np.where(n_l >= 0, n_l + c, -1)); order.append(np.argsort(ua, kind="stable") + c)
            for v in up.get(u, []):
                tgt = int(desc[0])
                vp = g.get(v)
                if vp is not None:
                    vp = np.asarray(vp)
                    tgt = loc.get(int(re.next_rid.values[vp[np.argmax(re.up_area_km2.values[vp])]]), tgt)
                ir.append(tgt + c); iu.append(v)
        c += nr
        r0[u + 1] = c
        i0.append(len(ir))
    pos = np.concatenate(pos_all)
    return dict(r0=r0, pos=pos, wa=np.concatenate(wa), rank=np.concatenate(rank), nxt=np.concatenate(nxt).astype(np.int64),
                order=np.concatenate(order).astype(np.int64), i0=np.array(i0, np.int64), ir=np.array(ir, np.int64), iu=np.array(iu, np.int64),
                rid=re.rid.values[pos], uid=re.uid.values[pos], km=re.length_m.values[pos] / 1e3, small=re.strahler.isin(reachflow.SMALL).values[pos])


class Fast:
    def __init__(self, runner=None, tag="obs"):
        """runner: a feasible.Runner (observed climate) or FutureRunner; tag names its cache."""
        CACHE.mkdir(parents=True, exist_ok=True)
        f = CACHE / f"{tag}.npz"
        e = runner if runner is not None else _light_runner(f)
        self.e, self.b = e, e.b
        self.m = np.asarray(e.m)
        if f.exists():
            z = np.load(f)
            ybar, qb = z["ybar"], z["qb"]
        else:
            attrs, veg, po, _ = e.setup({}, 1)
            r = e.b.run(e.theta, human=project._routing(e.h0), outputs=goals.GOUT + ("ret",), class_yield=True, state=e.state,
                        attrs=attrs, veg=veg, par_override=po, forcing=e.forcing)
            ybar = r["class_yield"].mean(2)
            qb = reachflow.trailing_min(r["q"], reachflow.BASE_WINDOW)[:, self.m].astype(np.float32)
            np.savez(f, ybar=ybar, qb=qb, state=e.state)
            del r
        self.net = network(self.b, e.re, e.ra, ybar)
        self.qb = qb.astype(np.float32)
        s = self.net["small"]
        self.km = np.bincount(self.net["uid"][s], self.net["km"][s], self.b.n)
        self.years = self.m.sum() / 365.25
        self.time = self.b.time if self.e.forcing is None else self.e.forcing["time"]
        self.pump = pump_mm(self.b, self.e.h0["gw_abs"])
        self.base_ref = np.load(BASE_REF).astype(float)

    def reaches(self, base, ref=None, beta=BETA):
        """Dry days a year and longest dry spell of every reach. ref, beta: another drying rule (voda/health/rules.py)."""
        n = self.net
        out, spell = np.zeros(len(n["rid"])), np.zeros(len(n["rid"]))
        yr = self.time.year.values[self.m].astype(np.int64)
        _dry(np.ascontiguousarray(base[:, self.m]), self.base_ref if ref is None else ref, n["r0"], n["wa"], n["nxt"], n["rank"], n["order"],
             n["i0"], n["ir"], n["iu"], self.qb, yr, out, spell, beta)
        return out / self.years, spell / len(np.unique(yr))

    def by_unit(self, dry):
        """Length-weighted mean dry days of the small streams of every catchment (NaN where it has none)."""
        n, s = self.net, self.net["small"]
        w = np.bincount(n["uid"][s], (dry * n["km"])[s], self.b.n)
        with np.errstate(invalid="ignore", divide="ignore"):
            return w / self.km

    def lengths(self, dry):
        """km of small streams of each catchment with under 30 / 50 / 90 dry days a year."""
        n, s = self.net, self.net["small"]
        return {f"km{k}": np.bincount(n["uid"][s & (dry < k)], n["km"][s & (dry < k)], self.b.n) for k in (30, 50, 90)}

    def run(self, attrs, veg, po, saved=None, full=False):
        """attrs, veg, po as from feasible.Runner.setup; saved: share of today's groundwater pumping that stops. Returns arrays by unit."""
        e, b = self.e, self.b
        a = params.build(e.theta, attrs)
        a.update(po)
        r = _generate(b, e, a, veg)
        base = r["base"]
        took = net_base(base, self.pump, self.time.month.values, saved)[:, self.m].mean(1)
        dry, spell = self.reaches(base)
        m = self.m
        y = 365.25
        o = dict(dry=self.by_unit(dry), spell=self.by_unit(spell), **self.lengths(dry), gw=(r["lz"][:, m] + r["uz"][:, m]).mean(1), soil=r["soil_mm"][:, m].mean(1), ret=r["ret"][:, m].mean(1),
                 recharge=r["recharge"][:, m].mean(1) * y, aet=r["aet"][:, m].mean(1) * y, quick=r["quick"][:, m].mean(1) * y,
                 base=base[:, m].mean(1) * y)
        k2, k3, fs = e.a0["k2"], e.a0["k3"], e.a0["fslow"]
        o["gw"] = o["gw"] - took * ((1 - fs) / k2 + fs / k3)
        o["pumped"] = took * y
        if full:
            o["dry_reach"], o["spell_reach"] = dry, spell
            o["r"] = r
        return o


def _generate(b, e, a, veg):
    """Runoff generation only (no routing), daily output for scoring."""
    from . import route
    keep = route.run_route
    res = {}

    def no_route(order, down, area, runoff, *x, **k):          # the search does not need the rivers
        return dict(q=np.zeros((1, 1), np.float32))
    route.run_route = no_route
    try:
        res = b.run(e.theta, human=project._routing(e.h0), outputs=goals.GOUT + ("ret",), state=e.state, veg=veg, forcing=e.forcing,
                    par_override=a, attrs=dict(b.attrs, frac=a["frac"]))
    finally:
        route.run_route = keep
    return res


def _light_runner(f):
    """feasible.Runner without its spin-up when the state is cached."""
    if not f.exists():
        return feasible.Runner()
    from .basin import Basin
    e = feasible.Runner.__new__(feasible.Runner)
    e.theta = project.load_theta()
    e.state = np.load(f)["state"]
    e.b = Basin("1996-01-01", "2025-12-31")
    e.h0 = project.present_system(e.b)
    e.a0 = params.build(e.theta, e.b.attrs)
    e.re, e.ra, e.base_ref, e.ref_dry = goals._inputs()
    e.out = int(np.argmax(e.b.area_up))
    e.mm = e.b.area.sum() / 1000.0
    e.w = (e.b.area / e.b.area.sum()).astype(np.float32)
    t = e.b.time
    e.m = (t.year >= 2011) & (t.year <= 2025)
    e.ret_catch = e.ret_kinf = None
    e.forcing, e.period = None, "2011-2025"
    e._pump()
    return e


def history():
    """The historical run 1960-1990 scored the same way: dry days and longest spell of every reach in 1961-1970 and
    1961-1990 -> data/results/health/ref_reaches.parquet"""
    from .basin import Basin
    b = Basin("1960-01-01", "1990-12-31")
    th = project.load_theta()
    warm = b.run(th, tslice=slice(0, 3653))["state"]
    h = project.present_system(b, history=True)
    r = b.run(th, human=project._routing(h), outputs=("runoff", "base"), class_yield=True, state=warm)
    re, ra, _, _ = goals._inputs()
    n = network(b, re, ra, r["class_yield"].mean(2))
    H = h["hist"]
    pm = pump_mm(b, H["gw_abs"])                                       # (years, n, 12)
    took = _net(r["base"], pm.transpose(1, 0, 2).reshape(b.n, -1).astype(np.float32), H["year_index"].astype(np.int64) * 12 + b.month.astype(np.int64) - 1, np.ones(b.n), GW_CAP)
    base_ref = reachflow.reference_base(r["base"], r["time"], goals.REF)
    qb = reachflow.trailing_min(r["q"], reachflow.BASE_WINDOW)
    t = b.time
    o = pd.DataFrame(dict(uid=n["uid"], km=n["km"], small=n["small"]), index=pd.Index(n["rid"], name="rid"))
    for y0, y1 in ((1961, 1970), (1961, 1990)):
        m = np.asarray((t.year >= y0) & (t.year <= y1))
        out, spell = np.zeros(len(n["rid"])), np.zeros(len(n["rid"]))
        _dry(np.ascontiguousarray(r["base"][:, m]), base_ref.astype(float), n["r0"], n["wa"], n["nxt"], n["rank"], n["order"], n["i0"], n["ir"], n["iu"],
             np.ascontiguousarray(qb[:, m]).astype(np.float32), t.year.values[m].astype(np.int64), out, spell)
        o[f"dry_{y0}_{y1}"], o[f"spell_{y0}_{y1}"] = out / (m.sum() / 365.25), spell / (y1 - y0 + 1)
    d = project.RES / "health"
    d.mkdir(parents=True, exist_ok=True)
    np.save(BASE_REF, base_ref.astype(np.float32))
    w = b.area / b.area.sum()
    print("pumping, mil. m3 a year out of base flow of small streams:", {f"{a}-{z}": round(float((w * took[:, (t.year >= a) & (t.year <= z)].mean(1)).sum() * 365.25 * b.area.sum() / 1e3), 1)
                                                                         for a, z in ((1961, 1970), (1971, 1980), (1981, 1990))})
    s = o["small"]
    print("dry days of small streams", {c: round(float((o[c] * o.km)[s].sum() / o.km[s].sum()), 1) for c in ("dry_1961_1970", "dry_1961_1990")})
    o.astype({c: np.float32 for c in o.columns if o[c].dtype == float}).to_parquet(d / "ref_reaches.parquet")
    return o


def future_runner(i):
    """feasible.FutureRunner for climate-model run i (0..5), its forcing 2031-2070 and state cached on disk."""
    from .basin import Basin
    r = pd.read_csv(project.RES / "measure_models.csv").iloc[i]
    f = CACHE / f"fut{i}_forcing.npz"
    if not f.exists():
        e = feasible.FutureRunner(r.model, r.scenario)
        CACHE.mkdir(parents=True, exist_ok=True)
        np.savez(f, P=e.forcing["P"], T=e.forcing["T"], PET=e.forcing["PET"], time=e.forcing["time"].values, month=e.forcing["month"], state=e.state)
        return e
    z = np.load(f)
    e = feasible.FutureRunner.__new__(feasible.FutureRunner)
    e.theta = project.load_theta()
    b = Basin("1971-01-01", "1971-12-31", load_forcing=False)
    t = pd.DatetimeIndex(z["time"])
    e.forcing = dict(P=z["P"], T=z["T"], PET=z["PET"], time=t, month=z["month"])
    b.time, b.month = t, z["month"]
    e.b, e.state, e.period = b, z["state"], "2041-2070"
    e.h0 = project.present_system(b)
    e.h0["use_scale"] = np.ones(len(t))
    e.a0 = params.build(e.theta, b.attrs)
    e.re, e.ra, e.base_ref, e.ref_dry = goals._inputs()
    e.out = int(np.argmax(b.area_up))
    e.mm = b.area.sum() / 1000.0
    e.w = (b.area / b.area.sum()).astype(np.float32)
    e.m = (t.year >= 2041) & (t.year <= 2070)
    e.ret_catch = e.ret_kinf = None
    e._pump()
    return e


if __name__ == "__main__":
    import sys
    if sys.argv[1] == "history":
        history()
    if sys.argv[1] == "future":                 # prepare the caches of the climate-model runs, one after the other
        for i in range(6):
            fu = Fast(future_runner(i), f"fut{i}")
            print(i, "ready", flush=True)
            del fu
