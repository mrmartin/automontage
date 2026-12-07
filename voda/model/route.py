"""Network routing with reservoirs, water use, river-aquifer exchange and transfer links (numba).

Units are visited in topological order every day. For unit u:

    qin   = sum(outflow of upstream units) + local runoff + deliveries of transfer links (yesterday's takes)
    aquifer box (optional): bank-storage exchange with the river, pumping, managed recharge
    use   : surface abstraction (limited by available flow), groundwater-pumping stream depletion, returns
    link  : optional transfer take (rule-based) towards another unit / reservoir / aquifer box
    store : reservoir (rule curve, minimum release, flood space, evaporation, direct supply withdrawal)
            or channel linear reservoir (travel time)

All flows m3/s, volumes m3, daily step.
"""
from __future__ import annotations

import numpy as np
from numba import njit

DT = 86400.0

# reservoir parameter columns
(R_VDEAD, R_VSUP, R_VFLOOD, R_VMAX, R_AREA, R_QSAFE, R_TAU) = range(7)
N_RPAR = 7
# reservoir operating rule: NPER rule periods (a rule can change during the simulation), in each
#   target (12)   top of conservation storage by month, fraction of active storage; water above it is
#                 evacuated with time constant R_TAU up to the harmless outflow R_QSAFE
#   zb (NZONE-1,12) lower boundary of release zones 0, 1, ... by month, fraction of active storage
#                   (descending; -1 = zone not used)
#   zq (NZONE,12)   release to the river by zone (0 = normal, then the regulation stages) and month, m3/s
#   zw (NZONE,)     share of the direct withdrawal allowed in each zone
NPER, NZONE = 3, 6
NEVER = np.iinfo(np.int64).max
# aquifer box parameter columns
(A_AREA, A_SY, A_COND, A_STAGE_A, A_STAGE_B, A_QREF, A_HMAX, A_KOUT) = range(8)
N_APAR = 8
# transfer link columns
(L_SRC, L_DST, L_DST_KIND, L_CAP, L_QTHR, L_FRAC, L_EFF, L_M0, L_M1, L_SRC_KIND) = range(10)
N_LPAR = 10
DST_RIVER, DST_RESERVOIR, DST_AQUIFER, DST_OUT = 0, 1, 2, 3
SRC_RIVER, SRC_RESERVOIR, SRC_EXTERNAL = 0, 1, 2


GW_CAP = 0.3     # largest share of a stream's flow that groundwater pumping can take at one place (ASSUMED; Svitava gauges)


@njit(cache=True)
def res_step(v, qin, m, evap_mm, us, par, target, zb, zq, zw, draw):
    """One day of one reservoir. v volume before inflow (m3), qin inflow (m3/s), m month 0..11,
    evap_mm open-water evaporation minus rain (mm/d), us demand multiplier, par (N_RPAR,),
    target (12,), zb (NZONE-1,12), zq (NZONE,12), zw (NZONE,), draw (12,) m3/s.
    Returns new volume, release (m3/s), unmet withdrawal (m3)."""
    vd = par[R_VDEAD]
    vs = par[R_VSUP]
    vf = par[R_VFLOOD]
    vm = par[R_VMAX]
    act = vs - vd
    v = v + qin * DT
    # surface evaporation minus direct rain (area scales with storage)
    fr = v / vs if vs > 0 else 0.0
    if fr > 1.3:
        fr = 1.3
    if fr < 0.0:
        fr = 0.0
    v -= evap_mm * 1e-3 * par[R_AREA] * 1e4 * fr ** 0.6
    # release zone from the filling of the active storage
    fill = (v - vd) / act if act > 0 else 1.0
    z = 0
    while z < NZONE - 1 and fill < zb[z, m]:
        z += 1
    # direct withdrawal for supply
    short = 0.0
    w = draw[m] * us * zw[z] * DT
    if w > v - vd:
        short = w - max(v - vd, 0.0)
        w = max(v - vd, 0.0)
    v -= w
    rel = zq[z, m]
    tv = vd + target[m] * act
    if v > tv:
        extra = (v - tv) / DT / max(par[R_TAU], 1.0)     # never more than the surplus itself in a day
        room = par[R_QSAFE] - rel
        if extra > room:
            extra = room if room > 0 else 0.0
        rel += extra
    if v - rel * DT > vf:        # above controllable flood space: pass the surplus quickly
        rel += 0.5 * (v - rel * DT - vf) / DT
    if v - rel * DT > vm:        # uncontrolled spill
        rel = (v - vm) / DT
    if v - rel * DT < vd:        # cannot draw below dead storage
        rel = (v - vd) / DT
        if rel < 0.0:
            rel = 0.0
    v -= rel * DT
    return v, rel, short


@njit(cache=True)
def res_sim(qin, month, evap_mm, use_scale, par, target, zb, zq, zw, draw, v0, v_out, rel_out):
    """One reservoir on its own with a given inflow series (used to fit rules to observed releases).
    A single rule period: target (12,), zb (NZONE-1,12), zq (NZONE,12), zw (NZONE,)."""
    v = v0
    for t in range(qin.shape[0]):
        v, rel, _ = res_step(v, qin[t], month[t], evap_mm[t], use_scale[t], par, target, zb, zq, zw, draw)
        v_out[t] = v
        rel_out[t] = rel


@njit(cache=True)
def route(order, down, area, runoff, kch, month, pet_w, prec,
          sw_abs, sw_ret, gw_abs, use_scale,
          use_hist, hist_year, hist_sw_abs, hist_sw_ret, hist_gw_abs, hist_draw,
          res_unit, res_par, res_target, res_zb, res_zq, res_zw, res_tsw, res_draw, res_v0, res_t0,
          aq_unit, aq_par, aq_pump, aq_h0,
          links, q_out, res_v, res_rel, res_in, aq_h, link_q, unmet):
    """
    order (N,) int32 topological order; down (N,) int32 (-1 outlet); area (N,) km2
    runoff (N,nt) mm/d; kch (N,) = exp(-1/K) channel recession (0 = no delay)
    month (nt,) 0..11; pet_w, prec (nt,) basin-mean open-water PET and precipitation mm/d (reservoir surfaces)
    sw_abs, sw_ret, gw_abs (N,12) m3/s monthly surface abstraction, returns, groundwater pumping
    use_scale (nt,) multiplier of all water-use terms (historical development of demand)
    use_hist: 1 = water use follows the yearly tables instead of the monthly ones times use_scale:
        hist_year (nt,) index of the year of each day; hist_sw_abs, hist_sw_ret, hist_gw_abs (NY,N,12) m3/s;
        hist_draw (NY,R,12) direct withdrawal from reservoirs
    res_t0 (R,) first time index at which the reservoir exists (pass-through before)
    res_unit (R,) unit index of each reservoir; res_par (R,N_RPAR); operating rule per rule period:
        res_target (R,NPER,12), res_zb (R,NPER,NZONE-1,12), res_zq (R,NPER,NZONE,12), res_zw (R,NPER,NZONE) (see above);
        res_tsw (R,NPER-1) time index at which the next rule period starts (NEVER if unused);
        res_draw (R,12) direct withdrawal m3/s; res_v0 (R,) initial volume
    aq_unit (A,), aq_par (A,N_APAR), aq_pump (A,12) m3/s, aq_h0 (A,) initial head (m rel. datum)
    links (L,N_LPAR)
    outputs: q_out (N,nt), res_v (R,nt), res_rel (R,nt), aq_h (A,nt), link_q (L,nt), unmet (N,) m3 total
    """
    n = order.shape[0]
    nt = runoff.shape[1]
    nres = res_unit.shape[0]
    naq = aq_unit.shape[0]
    nl = links.shape[0]
    acc = np.zeros(n)
    dep = np.zeros(n)                    # stream depletion by pumping already taken upstream (m3/s)
    debt = np.zeros(n)                   # groundwater pumping the local stream could not supply (m3/s), passed downstream
    qprev = np.zeros(n)
    unit_res = -np.ones(n, np.int32)
    for r in range(nres):
        unit_res[res_unit[r]] = r
    unit_aq = -np.ones(n, np.int32)
    for a in range(naq):
        unit_aq[aq_unit[a]] = a
    unit_link = -np.ones(n, np.int32)   # at most one river-source link per unit
    for l in range(nl):
        if links[l, L_SRC_KIND] == SRC_RIVER:
            unit_link[int(links[l, L_SRC])] = l
    V = res_v0.copy()
    H = aq_h0.copy()
    deliver_river = np.zeros(n)          # deliveries arriving today (taken yesterday)
    deliver_res = np.zeros(max(nres, 1))
    deliver_aq = np.zeros(max(naq, 1))
    new_river = np.zeros(n)
    new_res = np.zeros(max(nres, 1))
    new_aq = np.zeros(max(naq, 1))
    # warm start channel storage with first-day runoff
    for u in range(n):
        qprev[u] = runoff[u, 0] * area[u] / 86.4

    for t in range(nt):
        m = month[t]
        for u in range(n):
            acc[u] = 0.0
            debt[u] = 0.0
            dep[u] = 0.0
            new_river[u] = 0.0
        for r in range(nres):
            new_res[r] = 0.0
        for a in range(naq):
            new_aq[a] = 0.0
        # external-source and reservoir-source links are evaluated before the sweep
        for l in range(nl):
            kind = links[l, L_SRC_KIND]
            if kind == SRC_RIVER:
                continue
            m0 = int(links[l, L_M0])
            m1 = int(links[l, L_M1])
            active = (m0 <= m <= m1) if m0 <= m1 else (m >= m0 or m <= m1)
            take = 0.0
            if active:
                if kind == SRC_EXTERNAL:
                    take = links[l, L_CAP]
                else:
                    r = int(links[l, L_SRC])
                    avail = (V[r] - res_par[r, R_VDEAD]) / DT
                    take = links[l, L_CAP] if links[l, L_CAP] < avail else (avail if avail > 0 else 0.0)
                    V[r] -= take * DT
            link_q[l, t] = take
            d = int(links[l, L_DST])
            dk = links[l, L_DST_KIND]
            if dk == DST_RIVER:
                new_river[d] += take * links[l, L_EFF]
            elif dk == DST_RESERVOIR:
                new_res[d] += take * links[l, L_EFF]
            elif dk == DST_AQUIFER:
                new_aq[d] += take * links[l, L_EFF]

        for i in range(n):
            u = order[i]
            q = acc[u] + runoff[u, t] * area[u] / 86.4 + deliver_river[u]
            # --- alluvial aquifer / bank storage box
            a = unit_aq[u]
            if a >= 0:
                stor = aq_par[a, A_AREA] * 1e6 * aq_par[a, A_SY]          # m3 per m of head
                stage = aq_par[a, A_STAGE_A] * (max(q, 0.0) ** aq_par[a, A_STAGE_B]
                                                - aq_par[a, A_QREF] ** aq_par[a, A_STAGE_B])
                # river -> aquifer exchange (m3/s), implicit in head to stay stable
                c = aq_par[a, A_COND]
                dh_coef = c * DT / stor
                h_new = (H[a] + dh_coef * stage) / (1.0 + dh_coef)
                ex = (h_new - H[a]) * stor / DT                          # >0 river loses
                if ex > q:
                    ex = q
                H[a] += ex * DT / stor
                q -= ex
                # pumping, managed recharge, slow release to a downstream datum
                rin = deliver_aq[a]
                H[a] += (rin - aq_pump[a, m]) * DT / stor
                if H[a] > aq_par[a, A_HMAX]:                            # full: rejected recharge returns to river
                    q += (H[a] - aq_par[a, A_HMAX]) * stor / DT
                    H[a] = aq_par[a, A_HMAX]
                if aq_par[a, A_KOUT] > 0.0 and H[a] > 0.0:
                    rel = aq_par[a, A_KOUT] * H[a]
                    H[a] -= rel
                    q += rel * stor / DT
                aq_h[a, t] = H[a]
            # --- water use
            us = use_scale[t]
            if use_hist == 1:
                hy = hist_year[t]
                us = 1.0
                q += hist_sw_ret[hy, u, m]
                dem = hist_sw_abs[hy, u, m]
                gdem = hist_gw_abs[hy, u, m]
            else:
                q += sw_ret[u, m] * us
                dem = sw_abs[u, m] * us
                gdem = gw_abs[u, m] * us
            # surface abstraction: limited by the flow at the intake (shortfall = unmet demand)
            if dem > q:
                unmet[u] += (dem - q) * DT
                q = 0.0
            else:
                q -= dem
            # groundwater pumping depletes base flow, but a stream never loses more than GW_CAP of
            # its (unpumped) flow to it: the aquifer bridges dry spells from storage and the cone of depression
            # is larger than one unit, so the rest is taken from the streams further down
            dem = gdem + debt[u]
            take = min(dem, max(GW_CAP * (q + dep[u]) - dep[u], 0.0), q)   # cap on depletion summed along the river
            q -= take
            if down[u] >= 0:
                dep[down[u]] += dep[u] + take
                debt[down[u]] += dem - take
            else:
                unmet[u] += (dem - take) * DT
            r = unit_res[u]
            # --- transfer link taking from the river here (after use, before storage)
            l = unit_link[u]
            if l >= 0:
                m0 = int(links[l, L_M0])
                m1 = int(links[l, L_M1])
                active = (m0 <= m <= m1) if m0 <= m1 else (m >= m0 or m <= m1)
                take = 0.0
                if active and q > links[l, L_QTHR]:
                    take = (q - links[l, L_QTHR]) * links[l, L_FRAC]
                    if take > links[l, L_CAP]:
                        take = links[l, L_CAP]
                q -= take
                link_q[l, t] = take
                d = int(links[l, L_DST])
                dk = links[l, L_DST_KIND]
                if dk == DST_RIVER:
                    new_river[d] += take * links[l, L_EFF]
                elif dk == DST_RESERVOIR:
                    new_res[d] += take * links[l, L_EFF]
                elif dk == DST_AQUIFER:
                    new_aq[d] += take * links[l, L_EFF]
            # --- storage
            if r >= 0 and t < res_t0[r]:
                qo = q + deliver_res[r]
                res_v[r, t] = V[r]
                res_rel[r, t] = qo
                res_in[r, t] = qo
            elif r >= 0:
                per = 0
                while per < NPER - 1 and t >= res_tsw[r, per]:
                    per += 1
                qi = q + deliver_res[r]
                v, rel, short = res_step(V[r], qi, m, pet_w[t] - prec[t], us, res_par[r], res_target[r, per],
                                         res_zb[r, per], res_zq[r, per], res_zw[r, per],
                                         hist_draw[hist_year[t], r] if use_hist == 1 else res_draw[r])
                unmet[u] += short
                V[r] = v
                res_v[r, t] = v
                res_rel[r, t] = rel
                res_in[r, t] = qi
                qo = rel
            else:
                k = kch[u]
                qo = q + (qprev[u] - q) * k
            qprev[u] = qo
            q_out[u, t] = qo
            d = down[u]
            if d >= 0:
                acc[d] += qo
        for u in range(n):
            deliver_river[u] = new_river[u]
        for r in range(nres):
            deliver_res[r] = new_res[r]
        for a in range(naq):
            deliver_aq[a] = new_aq[a]


def empty_human(n: int, nt: int):
    """Arrays for a natural run (no reservoirs, no use, no aquifer boxes, no links)."""
    z12 = np.zeros((n, 12))
    return dict(
        sw_abs=z12, sw_ret=z12, gw_abs=z12,
        res_unit=np.zeros(0, np.int32), res_par=np.zeros((0, N_RPAR)), res_target=np.zeros((0, NPER, 12)),
        res_zb=np.zeros((0, NPER, NZONE - 1, 12)), res_zq=np.zeros((0, NPER, NZONE, 12)), res_zw=np.zeros((0, NPER, NZONE)),
        res_tsw=np.zeros((0, NPER - 1), np.int64),
        res_draw=np.zeros((0, 12)), res_v0=np.zeros(0), res_t0=np.zeros(0, np.int64),
        use_scale=np.ones(nt),
        aq_unit=np.zeros(0, np.int32), aq_par=np.zeros((0, N_APAR)), aq_pump=np.zeros((0, 12)), aq_h0=np.zeros(0),
        links=np.zeros((0, N_LPAR)),
    )


def run_route(order, down, area, runoff, kch, month, pet_w, prec, human):
    n, nt = runoff.shape
    h = human
    q_out = np.zeros((n, nt), np.float32)
    res_v = np.zeros((len(h["res_unit"]), nt), np.float64)
    res_rel = np.zeros((len(h["res_unit"]), nt), np.float32)
    res_in = np.zeros((len(h["res_unit"]), nt), np.float32)
    aq_h = np.zeros((len(h["aq_unit"]), nt), np.float32)
    link_q = np.zeros((len(h["links"]), nt), np.float32)
    unmet = np.zeros(n)
    hist = h.get("hist")          # yearly water-use tables (human.use_tables); None = monthly tables times use_scale
    if hist is not None:
        hy, hsa, hsr, hga, hdr = (hist["year_index"].astype(np.int64), hist["sw_abs"], hist["sw_ret"], hist["gw_abs"], hist["res_draw"])
        assert len(hy) == nt and hdr.shape[1] == len(h["res_unit"]) and hy.max() < hsa.shape[0]
    else:
        z = np.zeros((1, 1, 12))
        hy, hsa, hsr, hga, hdr = np.zeros(nt, np.int64), z, z, z, np.zeros((1, max(len(h["res_unit"]), 1), 12))
    route(order, down, area.astype(np.float64), runoff, kch.astype(np.float64), month, pet_w.astype(np.float64),
          prec.astype(np.float64), h["sw_abs"], h["sw_ret"], h["gw_abs"], h["use_scale"],
          1 if hist is not None else 0, hy, hsa, hsr, hga, hdr, h["res_unit"],
          h["res_par"], h["res_target"], h["res_zb"], h["res_zq"], h["res_zw"], h["res_tsw"], h["res_draw"], h["res_v0"],
          h["res_t0"], h["aq_unit"], h["aq_par"], h["aq_pump"], h["aq_h0"],
          h["links"], q_out, res_v, res_rel, res_in, aq_h, link_q, unmet)
    return dict(q=q_out, res_v=res_v, res_rel=res_rel, res_in=res_in, aq_h=aq_h, link_q=link_q, unmet=unmet)
