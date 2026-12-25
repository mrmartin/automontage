"""How soon do the streams answer? The plan is switched on in a given year, from that year's soil and groundwater, and followed year by year.

    python -m voda.health.speed          # data/results/health/speed.csv and .json

Gain of a year = dry days without the plan minus dry days with it, in the same weather. It is compared with the gain the plan would have in that
same year had it been in place since 1996. `at once`: every measure works fully from its first day. `growing`: hedges reach their
full effect in ten years and mixed stands not at all within the time looked at (ASSUMED); all else at once.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from voda.model import health as H, params, project
from voda.model.fast import _dry, net_base

OUT = project.RES / "health"
STARTS = tuple(range(2011, 2020))
HEDGE_YEARS = 10


class Years:
    def __init__(self):
        self.m = H.Model(which="most")
        self.f, self.e, self.b = self.m.f, self.m.e, self.m.b
        self.t = self.f.time
        self.i = {int(y): np.flatnonzero(self.t.year == y) for y in np.unique(self.t.year)}
        self.first_scored = int(np.flatnonzero(self.f.m)[0])

    def go(self, X, a, z, state):
        """Runoff generation of the years a..z from a state: (base flow, state at the end)."""
        from voda.model import route
        at, veg, po, saved = H.setup(self.e, self.m.pot, X)
        p = params.build(self.e.theta, at)
        p.update(po)
        ts = slice(self.i[a][0], self.i[z][-1] + 1)
        keep = route.run_route
        route.run_route = lambda *x, **k: dict(q=np.zeros((1, 1), np.float32))
        try:
            r = self.b.run(self.e.theta, human=project._routing(self.e.h0), outputs=("base",), state=state, veg=veg, par_override=p, attrs=dict(self.b.attrs, frac=p["frac"]), tslice=ts)
        finally:
            route.run_route = keep
        base = r["base"]
        net_base(base, self.f.pump, self.t.month.values[ts], saved)
        return base, r["state"], ts.start

    def dry(self, base, start, y):
        """Dry days of every reach in year y."""
        d = self.i[y]
        n = self.f.net
        out, spell = np.zeros(len(n["rid"])), np.zeros(len(n["rid"]))
        qb = np.ascontiguousarray(self.f.qb[:, d[0] - self.first_scored: d[-1] + 1 - self.first_scored])
        _dry(np.ascontiguousarray(base[:, d[0] - start: d[-1] + 1 - start]), self.f.base_ref, n["r0"], n["wa"], n["nxt"], n["rank"], n["order"], n["i0"], n["ir"], n["iu"], qb,
             np.full(len(d), y, np.int64), out, spell)
        return out


def main():
    w = Years()
    z = np.load(OUT / "plan_health.npz")
    X = {k: z["X"][i] for i, k in enumerate(H.MEASURES)} | {"trees": z["trees"]}
    n, s = w.f.net, w.f.net["small"]
    v = pd.read_csv(OUT / "start_valleys.csv")
    v = v[(v.abroad < 0.3) & (v.catchments >= 3)].sort_values("km", ascending=False).head(6)
    g = pd.read_csv(OUT / "start_units.csv")
    F = np.load(OUT / "plan_focus.npy")
    area = {"six groups": np.isin(n["uid"], g[g.group.isin(v.group)].uid.values), "focus": F[n["uid"]], "all": np.ones(len(s), bool)}
    mean = lambda d: {k: float((d * n["km"])[s & a].sum() / n["km"][s & a].sum()) for k, a in area.items()}     # noqa: E731
    years = range(STARTS[0], 2026)
    now, full, st, state = {}, {}, {}, w.e.state
    b0, state, _ = w.go({}, 1996, STARTS[0] - 1, w.e.state)
    for y in years:                                                                                             # today, one year at a time, keeping each year's state
        st[y] = state
        b, state, a = w.go({}, y, y, state)
        now[y] = mean(w.dry(b, a, y))
    b, _, a = w.go(X, 1996, 2025, w.e.state)
    for y in years:
        full[y] = mean(w.dry(b, a, y))
    print("check: today", round(np.mean([now[y]["focus"] for y in years]), 1), "plan", round(np.mean([full[y]["focus"] for y in years]), 1), flush=True)
    rows = []
    for Y in STARTS:
        for kind in ("at once", "growing"):
            state = st[Y]
            if kind == "at once":
                b, _, a = w.go(X, Y, 2025, state)
            for y in range(Y, 2026):
                k = y - Y + 1
                if kind == "growing":
                    b, state, a = w.go(X | dict(hedge=X["hedge"] * min(1.0, (k - 0.5) / HEDGE_YEARS), conv=X["conv"] * 0), y, y, state)
                d = mean(w.dry(b, a, y))
                rows += [dict(start=Y, kind=kind, year=k, area=q, gain=now[y][q] - d[q], full=now[y][q] - full[y][q]) for q in area]
        print(Y, flush=True)
    t = pd.DataFrame(rows)
    t.round(2).to_csv(OUT / "speed.csv", index=False)
    c = t.groupby(["area", "kind", "year"])[["gain", "full"]].sum()
    c["share"] = c.gain / c.full
    print(c.share.unstack().round(2).to_string())
    one = t[t.year == 1].assign(share=lambda q: q.gain / q.full)
    o = {f"{a}|{k}": c.share.loc[a, k].round(3).to_dict() for a in area for k in ("at once", "growing")}
    e = t[(t.year.between(1, 3))].groupby(["area", "kind"])[["gain", "full"]].sum()
    o["first three years"] = {f"{a}|{k}": float(e.gain.loc[a, k] / e.full.loc[a, k]) for a, k in e.index}
    o["growing by start"] = {int(q): float(x.gain.sum() / x.full.sum()) for q, x in t[(t.area == "six groups") & (t.kind == "growing") & (t.year <= 3)].groupby("start")}
    json.dump(o, open(OUT / "speed.json", "w"), indent=1)
    print(o["first three years"], o["growing by start"], one.groupby("area").share.describe().round(2).to_string())


if __name__ == "__main__":
    main()
