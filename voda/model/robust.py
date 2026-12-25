"""Does the choice of catchments survive another version of the model?

    python -m voda.model.robust run <k> [plan ...]     # parameter set k of SETS: 1960s, today and the plans -> robust_<k>.npz
    python -m voda.model.robust table                  # data/results/health/robust.csv

The plan was chosen with one parameter set. Two others fitted to the same gauges from different starts and periods
(split-sample fit, fit without the heavy-rain path) and one fitted before that path existed give other answers for single
catchments. Each set gets its own 1960s, its own today and the same plan.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from voda.model import fast, feasible, goals, health as H, params, project, reachflow
from voda.model.basin import Basin

SETS = {"main": "calib/theta.json", "split": "calib/theta_split_sample.json", "norain": "calib_ctrl/theta.json", "older": "calib/theta_split_sample_before_flood.json"}
OUT = H.OUT


def theta(k):
    d = json.loads((project.ROOT / "data/model" / SETS[k]).read_text())["theta"]
    old = {"rain_share": 0.0} if "rain_share" not in d else {}
    return np.array([d.get(n, old.get(n, df)) for n, df in zip(params.NAMES, params.DEFAULT)])


def run(k, plans=("plan",)):
    th = theta(k)
    project.load_theta = lambda: th                                  # everything below takes this set
    b = Basin("1960-01-01", "1990-12-31")
    warm = b.run(th, tslice=slice(0, 3653))["state"]
    h = project.present_system(b, history=True)
    r = b.run(th, human=project._routing(h), outputs=("runoff", "base"), class_yield=True, state=warm)
    P = h["hist"]
    fast._net(r["base"], fast.pump_mm(b, P["gw_abs"]).transpose(1, 0, 2).reshape(b.n, -1).astype(np.float32), P["year_index"].astype(np.int64) * 12 + b.month.astype(np.int64) - 1,
              np.ones(b.n), fast.GW_CAP)                                # the wells of those years
    base_ref = reachflow.reference_base(r["base"], r["time"], goals.REF)
    re, ra, _, _ = goals._inputs()
    n = fast.network(b, re, ra, r["class_yield"].mean(2))
    qb = reachflow.trailing_min(r["q"], reachflow.BASE_WINDOW)
    y = b.time.year.values
    m = (y >= 1961) & (y <= 1970)
    out, spell = np.zeros(len(n["rid"])), np.zeros(len(n["rid"]))
    fast._dry(np.ascontiguousarray(r["base"][:, m]), base_ref.astype(float), n["r0"], n["wa"], n["nxt"], n["rank"], n["order"], n["i0"], n["ir"], n["iu"],
              np.ascontiguousarray(qb[:, m]).astype(np.float32), y[m].astype(np.int64), out, spell)
    s = n["small"]
    km = np.bincount(n["uid"][s], n["km"][s], b.n)
    with np.errstate(invalid="ignore", divide="ignore"):
        ref = np.bincount(n["uid"][s], (out / (m.sum() / 365.25) * n["km"])[s], b.n) / km
    b_n = b.n
    del r, b, qb
    e = feasible.Runner()
    mod = H.Model.__new__(H.Model)
    mod.f = fast.Fast(e, f"alt_{k}")
    mod.f.base_ref = base_ref.astype(float)
    mod.b, mod.e = mod.f.b, mod.f.e
    mod.pot = H.potential(mod.b, "most")
    o = mod.run({})
    d = dict(km=km, ref60=ref, today=o["dry"], alive_ref60=np.bincount(n["uid"][s], (n["km"] * (out / (m.sum() / 365.25) <= 30))[s], b_n), alive_today=o["km30"])
    for p in plans:
        z = np.load(OUT / f"plan_{p}.npz")
        o = mod.run({q: z["X"][i] for i, q in enumerate(H.MEASURES)} | ({"trees": z["trees"]} if "trees" in z.files else {}))
        d[p], d[f"alive_{p}"] = o["dry"], o["km30"]
    np.savez(OUT / f"robust_{k}.npz", **d)
    w = km / km.sum()
    print(k, {q: round(float(np.nansum(v * w)), 1) for q, v in d.items() if q != "km" and "alive" not in q}, {q: round(float(v.sum())) for q, v in d.items() if "alive" in q}, flush=True)


def table(plans=("plan",)):
    F = np.load(OUT / "plan_focus.npy")
    rows = []
    for k in SETS:
        f = OUT / f"robust_{k}.npz"
        if not f.exists():
            continue
        d = np.load(f)
        km, lost = d["km"], d["today"] - d["ref60"]
        for p in plans:
            won = d["today"] - d[p]
            w = km[F] / km[F].sum()
            back = F & ((lost < H.NEED) | (won >= 0.9 * 0.98 * lost))
            half = F & ((lost < H.NEED) | (won >= 0.5 * lost))
            rows.append(dict(set=k, plan=p, dry_1960s=np.nansum(d["ref60"] * km) / km.sum(), dry_today=np.nansum(d["today"] * km) / km.sum(), dry_plan=np.nansum(d[p] * km) / km.sum(),
                             focus_1960s=(d["ref60"][F] * w).sum(), focus_today=(d["today"][F] * w).sum(), focus_plan=(d[p][F] * w).sum(),
                             focus_km=km[F].sum(), km_back=km[back].sum(), km_half=km[half].sum(), n_back=int(back.sum()), alive_1960s=d["alive_ref60"].sum(), alive_today=d["alive_today"].sum(), alive_plan=d[f"alive_{p}"].sum()))
    t = pd.DataFrame(rows)
    t.round(2).to_csv(OUT / "robust.csv", index=False)
    print(t.round(1).to_string())


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2], tuple(sys.argv[3:]) or ("plan",))
    else:
        table(tuple(sys.argv[2:]) or ("plan",))
