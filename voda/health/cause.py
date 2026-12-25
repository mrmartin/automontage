"""Why the small streams dry longer than in 1961-1970: weather, wells or land?   python -m voda.health.cause

Today's land and wells with the rain, the evaporative demand and temperature, or both of 1961-1970 (monthly means scaled
as in voda/model/attribution.py), then with the wells of the 1960s and with no wells at all. Scored like the plan, with the pumped
water taken out of the streams.                               -> data/results/health/cause.csv
"""
from __future__ import annotations

import gc

import numpy as np
import pandas as pd

from voda.model import fast, project
from voda.model.basin import Basin


def forcing(b, case):
    t = b.time
    yr, mo = t.year.values, t.month.values
    ref, now, late = yr <= 1970, yr >= 2011, yr >= 1996
    f = {k: getattr(b, k)[:, late].copy() for k in ("P", "T", "PET")}
    for m in range(1, 13):
        s = mo[late] == m
        for k, on in (("P", case in ("p", "both")), ("PET", case in ("pet", "both")), ("T", case in ("pet", "both"))):
            if on:
                X = getattr(b, k)
                a, c = X[:, ref & (mo == m)].mean(1), X[:, now & (mo == m)].mean(1)
                f[k][:, s] = f[k][:, s] + (a - c)[:, None] if k == "T" else f[k][:, s] * (a / np.maximum(c, 1e-6))[:, None]
    return {k: np.ascontiguousarray(v, np.float32) for k, v in f.items()}


def main():
    m = fast.Fast()
    e, km = m.e, m.km
    w = km / km.sum()
    mean = lambda d: float(np.nansum(d * w))  # noqa: E731
    attrs, veg, po, _ = e.setup({}, 1)
    wells = m.pump.copy()
    H = project.present_system(Basin("1961-01-01", "1970-12-31", load_forcing=False), history=True)["hist"]
    old = fast.pump_mm(e.b, H["gw_abs"][(H["years"] >= 1961) & (H["years"] <= 1970)].mean(0))
    rows, state = [], e.state
    b = Basin("1961-01-01", "2025-12-31")
    for case, name in (("none", "today"), ("p", "rain of the 1960s"), ("pet", "evaporation of the 1960s"), ("both", "rain and evaporation of the 1960s")):
        if case == "none":
            e.forcing, e.state = None, state
        else:
            f = forcing(b, case)
            f["time"], f["month"] = e.b.time, e.b.month
            e.forcing = f
            e.state = e.b.run(e.theta, forcing=f)["state"]
        o = m.run(attrs, veg, po, None)
        rows.append(dict(case=name, dry=mean(o["dry"]), recharge_mm=float((o["recharge"] * e.w).sum()), pumped_mil_m3=float((o["pumped"] * e.b.area).sum() / 1000)))
        print(rows[-1], flush=True)
        if case in ("none", "both"):
            for p, nm in ((old, "wells of the 1960s"), (0 * wells, "no wells")):
                m.pump = p
                o = m.run(attrs, veg, po, None)
                rows.append(dict(case=f"{name}, {nm}", dry=mean(o["dry"]), recharge_mm=np.nan, pumped_mil_m3=float((o["pumped"] * e.b.area).sum() / 1000)))
                print(rows[-1], flush=True)
            m.pump = wells
        gc.collect()
    ref = pd.read_parquet(project.RES / "health/ref_reaches.parquet")
    s = ref[ref.small]
    rows.append(dict(case="1961-1970 as it was", dry=float((s.dry_1961_1970 * s.km).sum() / s.km.sum())))
    pd.DataFrame(rows).round(2).to_csv(project.RES / "health/cause.csv", index=False)


if __name__ == "__main__":
    main()
