"""Probabilistic YIN (Mauch & Dixon 2014) in plain numpy, on a normalised
cross-correlation instead of YIN's difference function.

Returns a fundamental-frequency track with a voicing decision per frame.
Written from scratch so the tracker can run on very different registers
(a bass voice at 70 Hz, a wren at 7 kHz) with matching window sizes.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.stats import beta as beta_dist


@dataclass
class PitchTrack:
    times: np.ndarray        # frame centres, seconds
    f0: np.ndarray           # Hz, NaN where unvoiced
    voiced_prob: np.ndarray  # 0..1, probability mass of periodic candidates
    hop_s: float


def _frames(y: np.ndarray, frame: int, hop: int) -> np.ndarray:
    pad = frame // 2
    y = np.pad(y, (pad, pad))
    return sliding_window_view(y, frame)[::hop]


def _difference(frames: np.ndarray, tau_max: int) -> np.ndarray:
    """1 - normalised cross-correlation at every lag, one row per frame.

    Plays the role of YIN's cumulative-mean-normalised difference (0 = perfectly
    periodic, about 1 = unrelated) but is blind to loudness changing from one
    period to the next, which is what fast or agitated speech does all the time.
    """
    n, L = frames.shape
    W = L - tau_max
    nfft = 1 << int(np.ceil(np.log2(L + W)))
    X = np.fft.rfft(frames, nfft)
    Xw = np.fft.rfft(frames[:, :W], nfft)
    acf = np.fft.irfft(X * np.conj(Xw), nfft)[:, : tau_max + 1]
    csum = np.concatenate([np.zeros((n, 1)), np.cumsum(frames ** 2, axis=1)], axis=1)
    energy = csum[:, W : W + tau_max + 1] - csum[:, : tau_max + 1]
    r = acf / np.sqrt(energy[:, :1] * energy + 1e-18)
    return np.clip(1.0 - r, 0.0, 2.0)


def pyin(
    y: np.ndarray,
    sr: int,
    fmin: float,
    fmax: float,
    frame: int,
    hop: int,
    bins_per_semitone: int = 5,
    switch_prob: float = 0.01,
    max_jump_st_per_s: float = 300.0,
    unvoiced_weight: float = 0.25,
) -> PitchTrack:
    tau_min = max(2, int(np.floor(sr / fmax)))
    tau_max = min(int(np.ceil(sr / fmin)), frame // 2)
    fr = _frames(y.astype(np.float64), frame, hop)
    n = fr.shape[0]
    d = _difference(fr, tau_max)

    # --- candidates: troughs of d' with parabolic refinement -----------------
    seg = d[:, tau_min - 1 : tau_max + 1]
    mid = seg[:, 1:-1]
    is_trough = (mid < seg[:, :-2]) & (mid <= seg[:, 2:])
    thresholds = np.linspace(0.01, 1.0, 100)
    prior = np.diff(beta_dist.cdf(np.linspace(0.0, 1.0, 101), 2.0, 8.0))

    n_bins = int(np.ceil(12 * np.log2(fmax / fmin) * bins_per_semitone)) + 1
    obs = np.zeros((n, n_bins))
    cand_f = [None] * n   # refined candidate frequencies per frame
    cand_b = [None] * n
    for i in range(n):
        idx = np.flatnonzero(is_trough[i])
        if idx.size == 0:
            continue
        tau = idx + tau_min
        val = d[i, tau]
        a, b, c = d[i, tau - 1], val, d[i, np.minimum(tau + 1, tau_max)]
        denom = a - 2 * b + c
        shift = np.where(np.abs(denom) > 1e-12, 0.5 * (a - c) / np.where(denom == 0, 1, denom), 0.0)
        shift = np.clip(shift, -1, 1)
        f = sr / (tau + shift)
        # for every threshold the first trough beneath it wins
        below = val[None, :] < thresholds[:, None]
        first = np.argmax(below, axis=1)
        has = below.any(axis=1)
        p = np.zeros(idx.size)
        np.add.at(p, first[has], prior[has])
        # thresholds with no trough beneath: give a little mass to the global minimum
        p[np.argmin(val)] += 0.01 * prior[~has].sum()
        keep = (p > 0) & (f >= fmin) & (f <= fmax)
        if not keep.any():
            continue
        bins = np.round(12 * np.log2(f[keep] / fmin) * bins_per_semitone).astype(int)
        bins = np.clip(bins, 0, n_bins - 1)
        np.add.at(obs[i], bins, p[keep])
        cand_f[i], cand_b[i] = f[keep], bins

    voiced_prob = np.clip(obs.sum(axis=1), 0.0, 1.0)

    # --- Viterbi over (pitch bin, voiced/unvoiced) ---------------------------
    hop_s = hop / sr
    band = int(np.ceil(max_jump_st_per_s * hop_s * bins_per_semitone))
    band = int(np.clip(band, 2 * bins_per_semitone, 14 * bins_per_semitone))
    offs = np.arange(-band, band + 1)
    w = (band + 1 - np.abs(offs)).astype(float)
    logtrans = np.log(w / w.sum())
    eps = 1e-10
    log_obs_v = np.log(obs + eps)
    # every unvoiced state emits with the mass YIN could not explain; the factor
    # sets the periodicity (about 0.2) at which a frame is as likely voiced as not
    log_obs_u = np.log(unvoiced_weight * (1.0 - voiced_prob) + eps)
    stay, switch = np.log(1 - switch_prob), np.log(switch_prob)

    dv = log_obs_v[0] - np.log(2 * n_bins)
    du = np.full(n_bins, log_obs_u[0] - np.log(2 * n_bins))
    bp = np.zeros((n, 2, n_bins), dtype=np.int32)   # encoded: prev_bin * 2 + prev_voiced
    ar = np.arange(n_bins)
    for t in range(1, n):
        pv = np.pad(dv, band, constant_values=-np.inf)
        pu = np.pad(du, band, constant_values=-np.inf)
        wv = sliding_window_view(pv, 2 * band + 1) + logtrans
        wu = sliding_window_view(pu, 2 * band + 1) + logtrans
        av, au = wv.argmax(axis=1), wu.argmax(axis=1)
        mv, mu = wv[ar, av], wu[ar, au]
        bv, bu = ar + av - band, ar + au - band
        # into voiced
        from_v, from_u = mv + stay, mu + switch
        take_v = from_v >= from_u
        dv = np.where(take_v, from_v, from_u) + log_obs_v[t]
        bp[t, 1] = np.where(take_v, bv * 2 + 1, bu * 2)
        # into unvoiced
        from_u2, from_v2 = mu + stay, mv + switch
        take_u = from_u2 >= from_v2
        du = np.where(take_u, from_u2, from_v2) + log_obs_u[t]
        bp[t, 0] = np.where(take_u, bu * 2, bv * 2 + 1)

    f0 = np.full(n, np.nan)
    if dv.max() >= du.max():
        state, b = 1, int(dv.argmax())
    else:
        state, b = 0, int(du.argmax())
    for t in range(n - 1, -1, -1):
        if state == 1:
            if cand_f[t] is not None:
                j = int(np.argmin(np.abs(cand_b[t] - b)))
                if abs(int(cand_b[t][j]) - b) <= bins_per_semitone:
                    f0[t] = cand_f[t][j]
                else:
                    f0[t] = fmin * 2 ** (b / (12 * bins_per_semitone))
            else:
                f0[t] = fmin * 2 ** (b / (12 * bins_per_semitone))
        if t > 0:
            code = int(bp[t, state, b])
            b, state = code // 2, code % 2

    times = np.arange(n) * hop_s
    return PitchTrack(times=times, f0=f0, voiced_prob=voiced_prob, hop_s=hop_s)
