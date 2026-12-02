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
    diff: np.ndarray | None = None   # 1 - NCC per frame and lag (for voicing hysteresis)
    sr: int = 0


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
    beta_b: float = 8.0,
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
    prior = np.diff(beta_dist.cdf(np.linspace(0.0, 1.0, 101), 2.0, beta_b))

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
    return PitchTrack(times=times, f0=f0, voiced_prob=voiced_prob, hop_s=hop_s, diff=d, sr=sr)


def _trough_near(d_row: np.ndarray, f: float, sr: int, half_st: float) -> tuple[float, float]:
    """Deepest point of one frame's difference function within half_st of f; (value, Hz)."""
    tau_max = len(d_row) - 1
    lo = max(2, int(np.floor(sr / (f * 2 ** (half_st / 12)))))
    hi = min(tau_max - 1, int(np.ceil(sr / (f * 2 ** (-half_st / 12)))))
    if hi <= lo:
        return 2.0, f
    k = lo + int(np.argmin(d_row[lo : hi + 1]))
    a, b, c = d_row[k - 1], d_row[k], d_row[k + 1]
    if a < b or c < b:
        return 2.0, f      # still falling at the window's edge: no trough here
    den = a - 2 * b + c
    shift = float(np.clip(0.5 * (a - c) / den, -1, 1)) if den > 1e-12 else 0.0
    return float(b), sr / (k + shift)


def _strong_frames(tr: PitchTrack, tau_min: int, seed_d: float, min_run: int) -> np.ndarray:
    """f0 of frames whose period is unmistakable on their own (NaN elsewhere).

    The tracker's switching penalty drops such frames when their neighbours are
    rough.
    """
    d = tr.diff
    n = d.shape[0]
    f = np.full(n, np.nan)
    for t in range(n):
        row = d[t, tau_min:]
        inner = row[1:-1]
        trough = (inner <= row[:-2]) & (inner <= row[2:])
        if not trough.any():
            continue
        k = 1 + int(np.argmin(np.where(trough, inner, np.inf)))
        if row[k] >= seed_d:
            continue
        # a nearly as good trough at a half or third of the period is the true one
        tau = k + tau_min
        for div in (3, 2):
            j = int(round(tau / div)) - tau_min
            if j < 1:
                continue
            j = j - 1 + int(np.argmin(row[j - 1 : j + 2]))
            if row[j] <= row[k] + 0.05:
                tau = j + tau_min
                break
        f[t] = tr.sr / tau
    # a run of agreeing frames (min_run of them) is evidence enough
    st = 12 * np.log2(np.where(np.isnan(f), 1.0, f))
    link = ~np.isnan(f[1:]) & ~np.isnan(f[:-1]) & (np.abs(np.diff(st)) < 1.0)
    keep = np.zeros(n, dtype=bool)
    t = 0
    while t < n - 1:
        if not link[t]:
            t += 1
            continue
        u = t
        while u < n - 1 and link[u]:
            u += 1
        if u - t + 1 >= min_run:
            keep[t : u + 1] = True
        t = u + 1
    f[~keep] = np.nan
    return f


def hold_voicing(tr: PitchTrack, allowed: np.ndarray, nucleus: np.ndarray, max_d: float, seed_d: float,
                 fmin: float, fmax: float, half_st: float = 1.0, max_miss_s: float = 0.015) -> np.ndarray:
    """Voicing with hysteresis: a confidently voiced run continues into neighbouring
    frames as long as the period it had stays present (1 - NCC below max_d).

    A rough or creaky voice keeps its period but loses the clean correlation the
    tracker needs to start a run; the vowel is still heard as one pitched sound.
    Single rough frames are tolerated for up to max_miss_s, shorter than any
    consonant.  Besides the tracker's own runs, a run may start where the period
    is unmistakable for a few frames at the loudness peak of a syllable (nucleus);
    noise does neither, so it is never continued.
    """
    if tr.diff is None:
        return tr.f0.copy()
    max_miss = max(1, int(round(max_miss_s / tr.hop_s)))
    f0 = _extend(tr, tr.f0.copy(), allowed, max_d, half_st, max_miss)
    min_run = max(2, int(round(0.015 / tr.hop_s)))
    strong = _strong_frames(tr, max(2, int(np.floor(tr.sr / fmax))), seed_d, min_run)
    strong[~(allowed & nucleus) | ~np.isnan(f0) | (strong < fmin)] = np.nan
    for r0, r1 in _nan_runs(~np.isnan(strong)):
        # a seed running into the tracked voice at another pitch is a formant
        # ringing at the vowel onset or a stray octave, not a second voice
        clash = False
        for t, inner in ((r0 - 1, r0), (r1, r1 - 1)):
            if 0 <= t < len(f0) and not np.isnan(f0[t]):
                clash |= abs(12 * np.log2(f0[t] / strong[inner])) > 1.0
        if not clash:
            f0[r0:r1] = strong[r0:r1]
    return _extend(tr, f0, allowed, max_d, half_st, max_miss)


def _nan_runs(mask: np.ndarray) -> list[tuple[int, int]]:
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def _extend(tr: PitchTrack, f0: np.ndarray, allowed: np.ndarray, max_d: float,
            half_st: float, max_miss: int) -> np.ndarray:
    """Continue every voiced run forwards and backwards along its own period."""
    n = len(f0)
    for step in (1, -1):
        order = range(1, n) if step == 1 else range(n - 2, -1, -1)
        ref = np.nan        # last confidently held pitch
        pending: list[int] = []
        for t in order:
            if not np.isnan(f0[t]):
                ref, pending = f0[t], []
                continue
            if np.isnan(ref) or not allowed[t]:
                f0[pending] = np.nan
                ref, pending = np.nan, []
                continue
            val, f = _trough_near(tr.diff[t], ref, tr.sr, half_st)
            f0[t] = f
            if val < max_d:
                ref, pending = f, []
            else:
                pending.append(t)
                if len(pending) > max_miss:
                    f0[pending] = np.nan
                    ref, pending = np.nan, []
        f0[pending] = np.nan
    return f0


def octave_consistency(tr: PitchTrack, f0: np.ndarray, max_dev_st: float = 9.0,
                       margin: float = 0.05) -> np.ndarray:
    """Move a voiced stretch an octave towards the rest of the sound when the
    period there fits nearly as well.

    Every periodic frame also correlates at twice its period, and a rough voice
    often correlates at half of it; which one wins can flip from stretch to
    stretch.  One speaker stays within about an octave, so a stretch lying
    farther than max_dev_st from the median of everything else is taken as
    the same voice heard in the wrong octave when the evidence allows.
    """
    if tr.diff is None:
        return f0
    f0 = f0.copy()
    voiced = ~np.isnan(f0)
    runs = _nan_runs(voiced)
    if len(runs) < 2:
        return f0
    st = 12 * np.log2(np.where(voiced, f0, 1.0) / 440.0)
    for r0, r1 in runs:
        others = voiced.copy()
        others[r0:r1] = False
        if others.sum() < r1 - r0:
            continue    # the rest is no firmer a reference than this stretch
        ref = float(np.median(st[others]))
        dev = float(np.median(st[r0:r1])) - ref
        if abs(dev) <= max_dev_st:
            continue
        factor = 0.5 if dev > 0 else 2.0
        cur, alt, new = [], [], []
        for t in range(r0, r1):
            cur.append(_trough_near(tr.diff[t], f0[t], tr.sr, 0.5)[0])
            v, f = _trough_near(tr.diff[t], f0[t] * factor, tr.sr, 1.0)
            alt.append(v)
            new.append(f)
        # every period also fits at its double, so going down needs the lower
        # octave to fit as well within measuring error (a clean voice has near-zero
        # troughs, so a small absolute gap there is decisive); going up, nearly as well
        c, v = float(np.mean(cur)), float(np.mean(alt))
        if (v <= c + margin) if factor == 2.0 else (v <= 1.05 * c + 0.005):
            f0[r0:r1] = new
            st[r0:r1] = 12 * np.log2(np.asarray(new) / 440.0)
    return f0
