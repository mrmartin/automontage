"""Winter river water soaked into the gravel plains: how much groundwater it holds and what it gives back in summer.

    python -m voda.health.winterwater        # data/health/winterwater/*.csv

For each of the 13 gravel and sand aquifers (Quaternary groundwater regions of ČHMÚ) the daily flow of its main river
from the model (today's system) feeds infiltration basins:

  take(t)   = min( share x (flow - floor), basin area x intake, free pore space ), only from November to April
              floor: the flow exceeded half of the year (Q180), so the river keeps its median flow
  store(t)  : linear, gives back 1/tau of its content a day to the river (tau: 80 / 300 / 900 days for basins about
              500 m / 1 km / 1.7 km from the river, data/health/evidence/model_parameters.md)
  capacity  : ASSUMED aquifer strip x free rise x pores (low / central / high), no map of free pore space was found
Rivers are followed downstream, so water taken from the upper Morava is not there for the lower Morava.
Basin area needed: the largest daily take / intake of 0.9 m a day (Káraný: about 1 m a day).
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from voda.model import fast, project

OUT = project.ROOT / "data/health/winterwater"
CASES = {  # share of aquifer area used, rise of the water table m, pores, tau days, loss when wetting
    "low": (0.10, 0.5, 0.10, 80, 0.37), "central": (0.20, 1.0, 0.15, 300, 0.15), "high": (0.30, 1.5, 0.20, 900, 0.05)}
SHARE = 0.25            # of the flow above the floor (ASSUMED)
INTAKE = 0.9            # m a day
MONTHS = (11, 12, 1, 2, 3, 4)
MAX_RATE = 1.0 / 60     # basins sized to fill the aquifer strip in 60 days (ASSUMED)


def aquifers():
    u = pd.read_parquet(project.ROOT / "data/model/units.parquet")
    c = pd.read_csv(project.ROOT / "data/health/evidence/catchment_potential.csv")[["uid", "gravel_sand_share", "hgr_quat"]]
    c = c.merge(u[["uid", "river", "area_up_km2", "area_km2", "hgr_quat"]].rename(columns=dict(hgr_quat="h2")), on="uid")
    g = c[(c.gravel_sand_share > 0.3) & (pd.to_numeric(c.hgr_quat, errors="coerce") >= 1600)]
    rows = []
    for h, d in g.groupby("hgr_quat"):
        m = d.sort_values("area_up_km2").iloc[-1]
        # the intake lies in the upper half of the plain: the unit of the main river nearest to the median upstream area
        r = d[(d.river == m.river)].sort_values("area_up_km2")
        s = r.iloc[len(r) // 2] if len(r) else m
        rows.append(dict(region=int(h), river=m.river, uid=int(s.uid), area_km2=float((d.gravel_sand_share * d.area_km2).sum()), up_km2=float(s.area_up_km2)))
    return pd.DataFrame(rows).sort_values("up_km2").reset_index(drop=True)


def path_down(uid, down):
    p = []
    while uid >= 0:
        p.append(uid)
        uid = down[uid]
    return p


def simulate(a, z, case, down, y0, y1):
    use, rise, pore, tau, loss = CASES[case]
    t = pd.DatetimeIndex(z["time"])
    q = z["q"].astype(float).copy()                       # m3/s at units over 100 km2
    ix = {int(u): i for i, u in enumerate(z["uid"])}
    month = t.month.values
    win = np.isin(month, MONTHS)
    sel = (t.year >= y0) & (t.year <= y1)
    ny = sel.sum() / 365.25
    q0 = z["q"].astype(float)
    rows = []
    for r in a.itertuples():
        i = ix[r.uid]
        cap = r.area_km2 * 1e6 * use * rise * pore        # m3
        rate = cap * MAX_RATE                             # m3 a day the basins can take
        floor = np.quantile(q0[i][sel], 0.5)
        S, st, tk, rel = 0.0, np.zeros(len(t)), np.zeros(len(t)), np.zeros(len(t))
        for d in range(len(t)):
            x = 0.0
            if win[d]:
                x = max(0.0, min(SHARE * (q[i, d] - floor) * 86400.0, rate, (cap - S) / (1 - loss)))
            S += x * (1 - loss)
            o = S / tau
            S -= o
            st[d], tk[d], rel[d] = S, x, o
        dq = (rel - tk) / 86400.0
        for u in path_down(r.uid, down):
            if u in ix:
                q[ix[u]] += dq
        rows.append(dict(region=r.region, river=r.river, uid=r.uid, aquifer_km2=r.area_km2, capacity_mil_m3=cap / 1e6, held_mean_mil_m3=st[sel].mean() / 1e6,
                         held_autumn_mil_m3=st[sel & np.isin(month, (9, 10))].mean() / 1e6, taken_mil_m3_a=tk[sel].sum() / ny / 1e6,
                         summer_return_m3s=rel[sel & np.isin(month, (7, 8, 9))].mean() / 86400.0, basin_ha=rate / INTAKE / 1e4))
    return pd.DataFrame(rows), q, q0, sel, ix


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    a = aquifers()
    u = pd.read_parquet(project.ROOT / "data/model/units.parquet").set_index("uid")
    down = u.down.to_dict()
    pts = {"Morava at the Dyje mouth": u.index[(u.river == "Morava")][np.argmax(u.area_up_km2[u.river == "Morava"].where(u.area_up_km2[u.river == "Morava"] < 12000))],
           "Dyje at the mouth": u.index[(u.river == "Dyje")][np.argmax(u.area_up_km2[u.river == "Dyje"])]}
    tot, prof = [], []
    for tag, (y0, y1) in {"obs": (2011, 2025), **{f"fut{i}": (2041, 2070) for i in range(6)}}.items():
        f = fast.CACHE / f"{tag}_q.npz"
        if not f.exists():
            continue
        z = np.load(f)
        z = {k: z[k] for k in ("q", "uid", "time")}
        for case in CASES:
            d, q, q0, sel, ix = simulate(a, z, case, down, y0, y1)
            if tag == "obs":
                d.assign(case=case).round(3).to_csv(OUT / f"aquifers_{case}.csv", index=False)
            s = d.drop(columns=["region", "river", "uid"]).sum()
            tot.append(dict(run=tag, case=case, **s.round(2).to_dict()))
            for n_, uid in pts.items():
                i = ix[int(uid)]
                prof.append(dict(run=tag, case=case, profile=n_, q355_before=np.quantile(q0[i][sel], 1 - 355 / 365.25), q355_after=np.quantile(q[i][sel], 1 - 355 / 365.25),
                                 mean_before=q0[i][sel].mean(), mean_after=q[i][sel].mean()))
    pd.DataFrame(tot).to_csv(OUT / "totals.csv", index=False)
    pd.DataFrame(prof).round(3).to_csv(OUT / "rivers.csv", index=False)
    print(pd.DataFrame(tot).to_string())
    print(pd.DataFrame(prof).round(2).to_string())


if __name__ == "__main__":
    main()
