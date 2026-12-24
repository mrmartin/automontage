"""Daily runoff generation per catchment unit x land class (numba).

Structure (per unit u, land class k):

    precipitation --> rain/snow split --> snow pack (degree-day melt, refreezing ignored)
    rain + melt --> interception --> impervious direct runoff (urban)
                 --> soil store S (0..Smax): effective water = Pin * (S/Smax)^beta
                 --> actual ET = Kc * PET * min(1, S/(LP*Smax)) (+ interception, open water)
                 --> tile drains (drained cropland): kd * (S - fd*Smax)+ goes straight to the stream
    effective water (area-weighted over classes) --> unit stores:
        upper zone UZ : quickflow k0*(UZ-UZL)+ and interflow k1*UZ, percolation <= cperc
        lower zone LZ1: fast base flow k2*LZ1
        lower zone LZ2: slow base flow k3*LZ2 (multi-year memory), fed by fraction fslow of percolation
    unit runoff (mm/d) = direct + drain + quick + interflow + base1 + base2

Land classes (K = 6): 0 forest, 1 grass/shrub, 2 cropland, 3 cropland tile-drained, 4 built-up, 5 open water/wetland.

All fluxes mm/day over the unit area. Arrays are float32, time is the last axis of
forcing arrays so that each unit's forcing is contiguous.
"""
from __future__ import annotations

import numpy as np
from numba import njit, prange

K_CLASSES = 6
FOREST, GRASS, CROP, CROP_DRAINED, URBAN, WATER = range(6)
CLASS_NAMES = ["forest", "grass", "cropland", "cropland_drained", "builtup", "water"]

# index of the per-unit output fluxes
SNOW_COVER_MM = 10.0      # snow water at which the ground counts as fully covered
OUT_NAMES = ["runoff", "quick", "base", "aet", "recharge", "swe", "soil_rel", "drain", "lz", "pet_eff", "soil_mm", "uz", "ret"]
(O_RUNOFF, O_QUICK, O_BASE, O_AET, O_RECH, O_SWE, O_SOIL, O_DRAIN, O_LZ, O_PET, O_SOILMM, O_UZ, O_RET) = range(13)
# settings of measures by unit (mx), all 0 = today's system
N_MX = 9
(MX_RKINF, MX_RCATCH, MX_SOAK, MX_CARE, MX_VCAP, MX_VIN, MX_VK, MX_VWET, MX_VQ) = range(N_MX)
RIP_CAP = 0.7      # largest share of base flow that valley-floor vegetation can take
RET_DEPTH_MM = 500.0   # mean depth of small retention features (ASSUMED): their water surface is capacity / depth
RET_KC = 1.05          # open-water evaporation of the retention features, as for the water class


@njit(cache=True, fastmath=True)
def _unit(P, T, PET, doy, frac, smax, beta, lp, kc, imax, ddf, imperv, snow_p,
          k0, uzl, k1, cperc, k2, k3, fslow, kd, fd, loss, rip, rcap, mx, veg, vidx, state, out, out_mask, cls_out):
    """Run one unit through time. state = [swe(K), S(K), UZ, LZ1, LZ2, R, V] updated in place.
    mx (N_MX,): settings of measures in this unit, all 0 = today (see MX_*).
    R: small retention store. With capacity rcap (mm over the unit) it takes the share rcatch of the day's fast
    runoff while there is room, loses open-water evaporation on its water surface and lets the share rkinf of its
    content a day soak to groundwater. soak: share of the runoff of sealed surfaces led into the ground instead
    of the sewer. strict (snow_p[12]): both obey the percolation limit.
    V: valley-floor store of restored streams. The share vin of the water on its way to the stream (base flow, and
    vq times that share of the fast runoff) passes through it while there is room (vcap, mm over the unit); it
    feeds the stream with the share vk of its content a day, and the wet strip (vwet, share of the unit)
    evaporates like open water where the unit as a whole does not. care: share by which the heavy-rain runoff
    of arable land is reduced.
    veg (K, nv): vegetation-history factor on kc and interception capacity, read at vidx[t]
    (one column of ones when vegetation is held constant). frac (K, nv // 12 or 1): land-cover
    shares by year, read at vidx[t] // 12."""
    nt = P.shape[0]
    tsnow, tmelt, scf, rcf = snow_p[0], snow_p[1], snow_p[2], snow_p[3]
    esnow = snow_p[4]
    sstep = snow_p[5]
    icap = snow_p[6]
    xshare = snow_p[7]
    rkinf, rcatch, soak = mx[MX_RKINF], mx[MX_RCATCH], mx[MX_SOAK]
    care, vcap, vin, vk, vwet, vq = mx[MX_CARE], mx[MX_VCAP], mx[MX_VIN], mx[MX_VK], mx[MX_VWET], mx[MX_VQ]
    strict = snow_p[12]
    swe = state[0:K_CLASSES]
    S = state[K_CLASSES:2 * K_CLASSES]
    UZ = state[2 * K_CLASSES]
    LZ1 = state[2 * K_CLASSES + 1]
    LZ2 = state[2 * K_CLASSES + 2]
    R = state[2 * K_CLASSES + 3]
    V = state[2 * K_CLASSES + 4]
    for t in range(nt):
        p = P[t]
        tt = T[t]
        pe = PET[t]
        m = doy[t]
        iv = vidx[t]
        jf = iv // 12
        # rain/snow split, linear over a 2 K window centred on tsnow
        fs = (tsnow + 1.0 - tt) * 0.5
        if fs < 0.0:
            fs = 0.0
        elif fs > 1.0:
            fs = 1.0
        psnow = p * fs * scf
        prain = p * (1.0 - fs) * rcf
        eff_u = 0.0      # effective water reaching the unit stores
        direct_u = 0.0   # impervious + open-water direct runoff
        drain_u = 0.0
        soak_u = 0.0
        aet_u = 0.0
        swe_u = 0.0
        soil_u = 0.0
        soil_w = 0.0
        soil_abs = 0.0   # water held in soils and wetlands, mm over the unit
        pet_u = 0.0
        for k in range(K_CLASSES):
            f = frac[k, jf]
            if f <= 0.0:
                continue
            # --- snow
            sw = swe[k] + psnow
            melt = 0.0
            if tt > tmelt and sw > 0.0:
                melt = ddf[k] * (tt - tmelt)
                if melt > sw:
                    melt = sw
            sw -= melt
            swe[k] = sw
            swe_u += f * sw
            water = prain + melt
            vg = veg[k, iv]
            petk = pe * kc[k, m] * vg
            if sw > 0.0 and k != WATER and esnow < 1.0:
                # a snow cover reflects most of the radiation and seals the ground: demand falls to the
                # sublimation rate, in proportion to the cover (complete from SNOW_COVER_MM of water)
                cov = sw / SNOW_COVER_MM
                if cov > 1.0:
                    cov = 1.0
                petk *= 1.0 - cov * (1.0 - esnow)
            pet_u += f * petk
            if k == WATER:
                # open water / wetland: evaporates at potential rate, surplus is runoff
                ev = petk
                net = water - ev
                s = S[k] + net          # S is the (shallow) wetland storage, 0..smax
                if s < 0.0:
                    ev += s             # cannot evaporate more than is there
                    s = 0.0
                ro = 0.0
                if s > smax[k]:
                    ro = s - smax[k]
                    s = smax[k]
                S[k] = s
                soil_abs += f * s
                aet_u += f * ev
                direct_u += f * ro
                if cls_out is not None:
                    cls_out[k, t] = ro
                continue
            # --- interception (evaporates at up to the remaining potential rate)
            ei = imax[k, m] * vg
            if ei > water:
                ei = water
            if ei > petk:
                ei = petk
            water -= ei
            petk -= ei
            # --- impervious share
            dr = imperv[k] * water
            water -= dr
            if soak > 0.0 and dr > 0.0:
                soak_u += f * soak * dr
                dr -= soak * dr
            # --- rain too heavy for the soil to take in: a share of the day's water above 'icap' runs off
            dx = 0.0
            if xshare > 0.0 and water > icap:
                dx = xshare * (water - icap)
                if care > 0.0 and (k == CROP or k == CROP_DRAINED):
                    dx *= 1.0 - care
                water -= dx
            # --- soil
            sm = smax[k]
            s = S[k]
            rel = s / sm
            if rel > 1.0:
                rel = 1.0
            if sstep > 0.0 and water > sstep:
                # heavy rain fills the soil in steps of at most 'sstep' mm, so that the soil wets during the day
                ns = int(water / sstep) + 1
                dw = water / ns
                eff = 0.0
                for _i in range(ns):
                    rel = s / sm
                    if rel > 1.0:
                        rel = 1.0
                    e1 = dw * rel ** beta[k]
                    s += dw - e1
                    if s > sm:
                        e1 += s - sm
                        s = sm
                    eff += e1
            else:
                eff = water * rel ** beta[k]
                s += water - eff
                if s > sm:
                    eff += s - sm
                    s = sm
            # --- evapotranspiration limited by soil moisture
            lim = s / (lp * sm)
            if lim > 1.0:
                lim = 1.0
            ea = petk * lim
            if ea > s:
                ea = s
            s -= ea
            # --- tile drains
            dq = 0.0
            if kd[k] > 0.0:
                ex = s - fd[k] * sm
                if ex > 0.0:
                    dq = kd[k] * ex
                    s -= dq
            S[k] = s
            eff += dx                # heavy-rain runoff joins the fast store of the unit
            eff_u += f * eff
            direct_u += f * dr
            drain_u += f * dq
            aet_u += f * (ea + ei)
            soil_u += f * s / sm
            soil_abs += f * s
            soil_w += f
            if cls_out is not None:
                cls_out[k, t] = eff + dr + dq
        # --- unit groundwater / response stores
        UZ += eff_u
        perc = cperc if UZ > cperc else UZ
        UZ -= perc
        q0 = k0 * (UZ - uzl) if UZ > uzl else 0.0
        q1 = k1 * UZ
        UZ -= q0 + q1
        # water led into the ground on purpose cannot enter faster than the rock takes it: with 'strict' it shares
        # the percolation limit of the unit with natural percolation, and what does not fit runs off or waits
        room = cperc - perc
        if strict > 0.0 and soak_u > room:
            direct_u += soak_u - room
            soak_u = room
        room -= soak_u
        rech = perc * (1.0 - loss) + soak_u       # 'loss' leaves the surface catchment as deep/regional flow
        quick = direct_u + drain_u + q0 + q1
        if rcap > 0.0:
            cin = rcatch * quick
            if cin > rcap - R:
                cin = rcap - R
            if cin < 0.0:
                cin = 0.0
            R += cin
            quick -= cin
            ev = pe * RET_KC * R / RET_DEPTH_MM
            if ev > R:
                ev = R
            R -= ev
            aet_u += ev
            inf = rkinf * R
            if strict > 0.0 and inf > room:
                inf = room
            R -= inf
            rech += inf
        LZ1 += rech * (1.0 - fslow)
        LZ2 += rech * fslow
        b1 = k2 * LZ1
        b2 = k3 * LZ2
        LZ1 -= b1
        LZ2 -= b2
        base = b1 + b2
        # vegetation of valley floors reaches the shallow groundwater: on the share 'rip' of the unit
        # the evaporative demand the soil could not meet is taken from base flow
        if rip > 0.0 and pet_u > aet_u:
            e = rip * (pet_u - aet_u)
            if e > RIP_CAP * base:
                e = RIP_CAP * base
            base -= e
            aet_u += e
        if vcap > 0.0:
            room = vcap - V
            gb = vin * base
            if gb > room:
                gb = room
            gq = vin * vq * quick
            if gq > room - gb:
                gq = room - gb
            V += gb + gq
            ev = (pe * RET_KC - aet_u) * vwet
            if ev > V:
                ev = V
            if ev > 0.0:
                V -= ev
                aet_u += ev
            rel = vk * V
            V -= rel
            base += rel - gb
            quick -= gq
        if out_mask[O_RUNOFF]:
            out[O_RUNOFF, t] = quick + base
        if out_mask[O_QUICK]:
            out[O_QUICK, t] = quick
        if out_mask[O_BASE]:
            out[O_BASE, t] = base
        if out_mask[O_AET]:
            out[O_AET, t] = aet_u
        if out_mask[O_RECH]:
            out[O_RECH, t] = rech
        if out_mask[O_SWE]:
            out[O_SWE, t] = swe_u
        if out_mask[O_SOIL]:
            out[O_SOIL, t] = soil_u / soil_w if soil_w > 0.0 else 1.0
        if out_mask[O_DRAIN]:
            out[O_DRAIN, t] = drain_u
        if out_mask[O_LZ]:
            out[O_LZ, t] = LZ1 + LZ2
        if out_mask[O_PET]:
            out[O_PET, t] = pet_u
        if out_mask[O_SOILMM]:
            out[O_SOILMM, t] = soil_abs
        if out_mask[O_UZ]:
            out[O_UZ, t] = UZ
        if out_mask[O_RET]:
            out[O_RET, t] = R + V
    state[2 * K_CLASSES] = UZ
    state[2 * K_CLASSES + 1] = LZ1
    state[2 * K_CLASSES + 2] = LZ2
    state[2 * K_CLASSES + 3] = R
    state[2 * K_CLASSES + 4] = V


@njit(parallel=True, cache=True, fastmath=True)
def run_units(P, T, PET, doy, frac, smax, beta, lp, kc, imax, ddf, imperv, snow_p,
              k0, uzl, k1, cperc, k2, k3, fslow, kd, fd, loss, rip, rcap, mx, veg, vidx, state, out, out_mask):
    """All units. veg (N,K,nv), vidx (nt,): vegetation-history factors (see _unit). Shapes: P,T,PET (N,nt); frac,smax,beta,ddf,imperv,kd,fd (N,K) or (K,);
    kc,imax (K,366->12 months index via doy holding month 0..11); unit params (N,).
    mx (N, N_MX) measures; state (N, 2K+5); out (n_out, N, nt) with out_mask (n_out,) selecting which to fill."""
    n = P.shape[0]
    for u in prange(n):
        _unit(P[u], T[u], PET[u], doy, frac[u], smax[u], beta[u], lp[u], kc, imax, ddf[u], imperv,
              snow_p, k0[u], uzl[u], k1[u], cperc[u], k2[u], k3[u], fslow[u], kd[u], fd[u], loss[u], rip[u], rcap[u], mx[u],
              veg[u], vidx, state[u], out[:, u, :], out_mask, None)


@njit(parallel=True, cache=True, fastmath=True)
def run_units_classes(P, T, PET, doy, frac, smax, beta, lp, kc, imax, ddf, imperv, snow_p,
                      k0, uzl, k1, cperc, k2, k3, fslow, kd, fd, loss, rip, rcap, mx, veg, vidx, state, out, out_mask, cls_out):
    """As run_units, additionally storing per-class water yield (N,K,nt) for reach-level downscaling."""
    n = P.shape[0]
    for u in prange(n):
        _unit(P[u], T[u], PET[u], doy, frac[u], smax[u], beta[u], lp[u], kc, imax, ddf[u], imperv,
              snow_p, k0[u], uzl[u], k1[u], cperc[u], k2[u], k3[u], fslow[u], kd[u], fd[u], loss[u], rip[u], rcap[u], mx[u],
              veg[u], vidx, state[u], out[:, u, :], out_mask, cls_out[u])


def initial_state(n_units: int, smax: np.ndarray, lz1=20.0, lz2=150.0) -> np.ndarray:
    st = np.zeros((n_units, 2 * K_CLASSES + 5), dtype=np.float32)
    st[:, K_CLASSES:2 * K_CLASSES] = 0.6 * smax
    st[:, 2 * K_CLASSES + 1] = lz1
    st[:, 2 * K_CLASSES + 2] = lz2
    return st
