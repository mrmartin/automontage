"""Reach-level (individual stream) flow statistics, downscaled from the unit simulation.

For every mapped stream segment r in unit u:

    Q_r(t) = sum of routed outflows of upstream units entering at or above r   (carries reservoirs, use, lags)
           + sum over reaches at or above r inside u of their local flow

Local flow splits the unit's runoff (mm/d) between its reaches:
  * quick part  : weighted by the reach's own land-cover mix (concurrent class water yield),
  * base part   : weighted by the long-term class yield of the reach's land mix, and only
                  delivered where the channel is "active".

Active network (intermittency). The length of flowing channel contracts as groundwater
storage drops (Godsey & Kirchner 2014: L ~ Q^beta). Per unit the active share of mapped
channel length is  min(1, (base/base_ref)^beta)  with base_ref the unit's base flow exceeded
~25 % of the time. Reaches switch off from the smallest upstream area upward; the base flow
they would have carried emerges further down (mass is conserved within the unit).

Because full series for ~10^5 reaches do not fit in memory, statistics are accumulated
unit by unit for a list of periods.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from numba import njit

STATS = ["q_mean", "q_summer", "q355", "q330", "dry_days", "q_max"]


@njit(cache=True)
def _unit_reaches(quick, base, wq, wb, area, nxt_local, order_local, up_rank_len, beta, base_ref, inflow, inflow_at,
                  out):
    """
    quick, base (nt,) unit runoff components mm/d; wq (nr,nt) quick weights; wb (nr,) base weights
    area (nr,) km2 local; nxt_local (nr,) index of next reach in the same unit or -1
    order_local (nr,) topological order (upstream first)
    up_rank_len (nr,) share of unit channel length that lies in reaches with LARGER upstream area (0 for the outlet)
    inflow (ni, nt) routed outflow of upstream units; inflow_at (ni,) local index of the reach they enter
    out (nr, nt) discharge m3/s
    """
    nr = area.shape[0]
    nt = quick.shape[0]
    ni = inflow.shape[0]
    for t in range(nt):
        act = 1.0
        if base_ref > 0.0:
            act = (base[t] / base_ref) ** beta
            if act > 1.0:
                act = 1.0
        # base flow goes to active reaches only, renormalised to conserve mass
        sw = 0.0
        for r in range(nr):
            if up_rank_len[r] <= act:
                sw += wb[r] * area[r]
        tot = 0.0
        for r in range(nr):
            tot += wb[r] * area[r]
        scale = tot / sw if sw > 0.0 else 0.0
        for r in range(nr):
            b = base[t] * wb[r] * scale if up_rank_len[r] <= act else 0.0
            out[r, t] = (quick[t] * wq[r, t] + b) * area[r] / 86.4
        for i in range(ni):
            out[inflow_at[i], t] += inflow[i, t]
        for j in range(nr):
            r = order_local[j]
            d = nxt_local[r]
            if d >= 0:
                out[d, t] += out[r, t]


def reach_statistics(basin, res, reaches: pd.DataFrame, rattrs: pd.DataFrame, periods: dict, beta=0.35,
                     dry_threshold_ls=0.05, summer=(6, 7, 8, 9), ref_period=None):
    """Compute STATS for each reach and period.

    res: result of Basin.run(..., outputs=('runoff','quick','base'), class_yield=True) over ALL units
    reaches: rid, uid, next_rid, length_m, local_area_km2, up_area_km2
    rattrs: rid, f_* class fractions
    periods: {name: (start, end)}
    ref_period: (start, end) used to define the reference base flow of each unit (default: whole run), so
                that the active-network rule means the same thing in every period of the run
    Returns DataFrame indexed by rid with columns '<period>:<stat>'.
    """
    time = res["time"]
    nt = len(time)
    cls = res["class_yield"]                       # (N,K,nt)
    quick_u, base_u, q_u = res["quick"], res["base"], res["q"]
    frac_u = basin.attrs["frac"]
    rf = rattrs.set_index("rid").reindex(reaches.rid)[["f_forest", "f_grass", "f_crop", "f_crop_drained", "f_builtup",
                                                       "f_water"]].values
    pm = {k: (time >= pd.Timestamp(a)) & (time <= pd.Timestamp(b)) for k, (a, b) in periods.items()}
    is_summer = np.isin(time.month, summer)
    refmask = np.ones(nt, bool) if ref_period is None else \
        (time >= pd.Timestamp(ref_period[0])) & (time <= pd.Timestamp(ref_period[1]))
    cols = [f"{p}:{s}" for p in periods for s in STATS]
    result = np.full((len(reaches), len(cols)), np.nan, np.float32)
    rid_pos = pd.Series(np.arange(len(reaches)), index=reaches.rid.values)
    uid_of = reaches.uid.values
    nxt = reaches.next_rid.values
    # smoothed class yields (5-day) for quick weights; long-term means for base weights
    kern = np.ones(5, np.float32) / 5
    groups = reaches.groupby("uid").indices
    up_units = pd.Series(np.arange(basin.n)).groupby(basin.down).apply(list).to_dict()
    for u, pos in groups.items():
        pos = np.asarray(pos)
        nr = len(pos)
        area = reaches.local_area_km2.values[pos].astype(np.float64)
        if area.sum() <= 0:
            area = np.full(nr, basin.area[u] / nr)
        area *= basin.area[u] / area.sum()          # reach areas partition the unit exactly
        f = rf[pos]
        f = np.where(np.isfinite(f), f, 0.0)
        empty = f.sum(1) <= 0
        f[empty] = frac_u[u]
        y = cls[u]                                   # (K,nt)
        ys = np.empty_like(y)
        for k in range(y.shape[0]):
            ys[k] = np.convolve(y[k], kern, mode="same")
        num = f @ ys                                 # (nr,nt)
        den = frac_u[u] @ ys + 1e-6                  # (nt,)
        wq = (num + 1e-6) / den
        wq *= area.sum() / (wq * area[:, None]).sum(0, keepdims=True).clip(1e-9) * 1.0   # area-weighted mean = 1
        ybar = y.mean(1)
        wb = (f @ ybar + 1e-6) / (frac_u[u] @ ybar + 1e-6)
        wb *= area.sum() / (wb * area).sum()
        local = {int(r): i for i, r in enumerate(reaches.rid.values[pos])}
        nxt_local = np.array([local.get(int(n), -1) for n in nxt[pos]], np.int64)
        # topological order inside the unit by upstream area (ascending is a valid order on a tree)
        up_area = reaches.up_area_km2.values[pos]
        order_local = np.argsort(up_area, kind="stable").astype(np.int64)
        length = reaches.length_m.values[pos].astype(float)
        desc = np.argsort(-up_area, kind="stable")
        cum = np.cumsum(length[desc]) - length[desc]
        up_rank_len = np.empty(nr)
        up_rank_len[desc] = cum / max(length.sum(), 1.0)
        base = base_u[u].astype(np.float64)
        base_ref = float(np.quantile(base[refmask], 0.75))
        # routed inflows from upstream units enter at the reach their outlet reach points to
        ins, at = [], []
        outlet_local = int(desc[0])
        for v in up_units.get(u, []):
            vr = groups.get(v)
            tgt = outlet_local
            if vr is not None:
                vpos = np.asarray(vr)
                vo = vpos[np.argmax(reaches.up_area_km2.values[vpos])]
                tgt = local.get(int(nxt[vo]), outlet_local)
            ins.append(q_u[v].astype(np.float64))
            at.append(tgt)
        inflow = np.array(ins) if ins else np.zeros((0, nt))
        inflow_at = np.array(at, np.int64) if at else np.zeros(0, np.int64)
        out = np.zeros((nr, nt))
        _unit_reaches(quick_u[u].astype(np.float64), base, wq.astype(np.float64), wb.astype(np.float64), area,
                      nxt_local, order_local, up_rank_len, beta, base_ref, inflow, inflow_at, out)
        thr = dry_threshold_ls / 1000.0
        c = 0
        for p, m in pm.items():
            o = out[:, m]
            years = m.sum() / 365.25
            result[pos, c + 0] = o.mean(1)
            result[pos, c + 1] = o[:, is_summer[m]].mean(1)
            result[pos, c + 2] = np.quantile(o, 1 - 355 / 365.25, axis=1)
            result[pos, c + 3] = np.quantile(o, 1 - 330 / 365.25, axis=1)
            result[pos, c + 4] = (o < thr).sum(1) / years
            result[pos, c + 5] = o.max(1)
            c += len(STATS)
    return pd.DataFrame(result, index=reaches.rid.values, columns=cols)
