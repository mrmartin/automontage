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
from numba import njit, prange

STATS = ["q_mean", "q_summer", "q355", "q330", "dry_days", "q_max", "dry_base"]
# dry_days: days with less than the threshold in the channel, whatever the source of the water.
# dry_base: days on which groundwater does not feed the reach. Storm pulses do not count as flow: the fast
#           runoff of the unit is left out and what enters from upstream units is taken as its lowest value
#           of the last BASE_WINDOW days. A brook that runs only for a day after rain is dry by this count.
BASE_WINDOW = 5


@njit(cache=True, parallel=True)
def trailing_min(q, w):
    """Lowest value of the last w days, for each row of q (N, nt)."""
    out = np.empty_like(q)
    for u in prange(q.shape[0]):
        for t in range(q.shape[1]):
            m = q[u, t]
            for j in range(1, w):
                if t - j >= 0 and q[u, t - j] < m:
                    m = q[u, t - j]
            out[u, t] = m
    return out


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
                     dry_threshold_ls=0.05, summer=(6, 7, 8, 9), ref_period=None, base_ref_units=None):
    """Compute STATS for each reach and period.

    res: result of Basin.run(..., outputs=('runoff','quick','base'), class_yield=True) over ALL units
    reaches: rid, uid, next_rid, length_m, local_area_km2, up_area_km2
    rattrs: rid, f_* class fractions
    periods: {name: (start, end)}
    ref_period: (start, end) used to define the reference base flow of each unit (default: whole run), so
                that the active-network rule means the same thing in every period of the run
    base_ref_units: (N,) reference base flow of each unit from another run (reference_base); with it the
                active-network rule of a run with measures, or with another climate, is the one of the
                historical run. Only the days inside the periods are then worked through.
    Returns DataFrame indexed by rid with columns '<period>:<stat>'.
    """
    time = res["time"]
    nt = len(time)
    use = None
    if base_ref_units is not None:
        use = np.zeros(nt, bool)
        for a_, b_ in periods.values():
            use |= (time >= pd.Timestamp(a_)) & (time <= pd.Timestamp(b_))
    cls = res["class_yield"]                       # (N,K,nt)
    quick_u, base_u, q_u = res["quick"], res["base"], res["q"]
    frac_u = basin.attrs["frac"]
    rf = rattrs.set_index("rid").reindex(reaches.rid)[["f_forest", "f_grass", "f_crop", "f_crop_drained", "f_builtup",
                                                       "f_water"]].values
    tsel = time if use is None else time[use]
    pm = {k: (tsel >= pd.Timestamp(a)) & (tsel <= pd.Timestamp(b)) for k, (a, b) in periods.items()}
    is_summer = np.isin(tsel.month, summer)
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
    qb_u = trailing_min(q_u, BASE_WINDOW)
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
        if use is not None:
            ys = ys[:, use]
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
        if base_ref_units is None:
            base_ref = float(np.quantile(base[refmask], 0.75))
        else:
            base_ref = float(base_ref_units[u])
            base = base[use]
        # routed inflows from upstream units enter at the reach their outlet reach points to
        ins, insb, at = [], [], []
        outlet_local = int(desc[0])
        for v in up_units.get(u, []):
            vr = groups.get(v)
            tgt = outlet_local
            if vr is not None:
                vpos = np.asarray(vr)
                vo = vpos[np.argmax(reaches.up_area_km2.values[vpos])]
                tgt = local.get(int(nxt[vo]), outlet_local)
            ins.append(q_u[v].astype(np.float64) if use is None else q_u[v][use].astype(np.float64))
            insb.append(qb_u[v].astype(np.float64) if use is None else qb_u[v][use].astype(np.float64))
            at.append(tgt)
        ntu = len(base)
        inflow = np.array(ins) if ins else np.zeros((0, ntu))
        inflow_at = np.array(at, np.int64) if at else np.zeros(0, np.int64)
        out = np.zeros((nr, ntu))
        quick = quick_u[u].astype(np.float64) if use is None else quick_u[u][use].astype(np.float64)
        _unit_reaches(quick, base, wq.astype(np.float64), wb.astype(np.float64), area,
                      nxt_local, order_local, up_rank_len, beta, base_ref, inflow, inflow_at, out)
        outb = np.zeros((nr, ntu))
        _unit_reaches(np.zeros(ntu), base, wq.astype(np.float64), wb.astype(np.float64), area, nxt_local, order_local,
                      up_rank_len, beta, base_ref, np.array(insb) if insb else np.zeros((0, ntu)), inflow_at, outb)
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
            result[pos, c + 6] = (outb[:, m] < thr).sum(1) / years
            c += len(STATS)
    return pd.DataFrame(result, index=reaches.rid.values, columns=cols)


def reference_base(base_u, time, ref_period=("1961-01-01", "1990-12-31")) -> np.ndarray:
    """Base flow of each unit exceeded a quarter of the time in the reference period (mm/d)."""
    m = (time >= pd.Timestamp(ref_period[0])) & (time <= pd.Timestamp(ref_period[1]))
    return np.quantile(base_u[:, m].astype(np.float64), 0.75, axis=1)


SMALL = (1, 2)       # stream orders counted as small streams


def drying_summary(st: pd.DataFrame, ref, reaches: pd.DataFrame, period: str, worse_by=10.0) -> dict:
    """Dry days of small streams in one period of one run, against the reference dry days of the same reaches.

    st: reach statistics of the run; ref: dry days per reach in the reference period of the historical run.
    Lengths in km. 'worse_km': length that is dry at least worse_by more days a year than in the reference.
    """
    r = reaches.set_index("rid")
    out = {}
    if isinstance(ref, pd.DataFrame):               # columns dry_days, dry_base: both counts
        if "dry_base" in ref and f"{period}:dry_base" in st:
            db = st[f"{period}:dry_base"].reindex(r.index).astype(float)
            rb = ref["dry_base"].reindex(r.index).astype(float)
            for name, sel in (("o1", r.strahler == 1), ("o2", r.strahler == 2), ("small", r.strahler.isin(SMALL))):
                L = r.length_m[sel].values / 1e3
                dd, rr = db[sel].values, rb[sel].values
                out[f"{name}:dry_base"] = float((dd * L).sum() / L.sum())
                out[f"{name}:ref_dry_base"] = float((rr * L).sum() / L.sum())
                out[f"{name}:dry90_base_km"] = float(L[dd > 90].sum())
                out[f"{name}:ref_dry90_base_km"] = float(L[rr > 90].sum())
                out[f"{name}:worse_base_km"] = float(L[dd > rr + worse_by].sum())
        ref = ref["dry_days"]
    d = st[f"{period}:dry_days"].reindex(r.index).astype(float)
    ref = ref.reindex(r.index).astype(float)
    for name, sel in (("o1", r.strahler == 1), ("o2", r.strahler == 2), ("small", r.strahler.isin(SMALL))):
        L = r.length_m[sel].values / 1e3
        dd, rr = d[sel].values, ref[sel].values
        out[f"{name}:km"] = L.sum()
        out[f"{name}:dry_days"] = float((dd * L).sum() / L.sum())
        out[f"{name}:ref_dry_days"] = float((rr * L).sum() / L.sum())
        out[f"{name}:dry90_km"] = float(L[dd > 90].sum())
        out[f"{name}:dry30_km"] = float(L[dd > 30].sum())
        out[f"{name}:ref_dry90_km"] = float(L[rr > 90].sum())
        out[f"{name}:worse_km"] = float(L[dd > rr + worse_by].sum())
    return out
