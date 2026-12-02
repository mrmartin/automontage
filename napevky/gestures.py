"""Gestures too fast to count: reiterations become tremolo, shakes become trills."""
from __future__ import annotations

import numpy as np

from .segment import Event

FAST_IOI = 0.085     # s; faster than this nobody counts notes


def consolidate(events: list[Event], profile_name: str) -> list[Event]:
    out: list[Event] = []
    i = 0
    n = len(events)
    while i < n:
        e = events[i]
        if e.pitch is None or e.grace:
            out.append(e)
            i += 1
            continue
        j = i
        while (j + 1 < n and events[j + 1].pitch is not None and not events[j + 1].grace
               and events[j + 1].onset - events[j].onset < FAST_IOI
               and events[j + 1].onset - events[j].offset < FAST_IOI
               # a held note after the shake is where it lands, not part of it
               and events[j + 1].dur < 1.5 * FAST_IOI):
            j += 1
        run = events[i : j + 1]
        if len(run) >= 4:
            p = np.array([x.pitch for x in run])
            med = float(np.median(p))
            if np.all(np.abs(p - med) <= 1.0):
                out.append(_merged(run, med, tremolo=True))
                i = j + 1
                continue
            lo, hi = p[::2], p[1::2]
            if np.std(lo) < 0.7 and np.std(hi) < 0.7 and 0.7 < abs(np.mean(hi) - np.mean(lo)) <= 3.5:
                m = _merged(run, float(min(np.mean(lo), np.mean(hi))), tremolo=False)
                m.trill = True
                out.append(m)
                i = j + 1
                continue
        out.append(e)
        i += 1
    return out


def _merged(run: list[Event], pitch: float, tremolo: bool) -> Event:
    first = run[0]
    m = Event(onset=first.onset, offset=run[-1].offset, pitch=pitch,
              loud=float(np.max([x.loud for x in run])), group=first.group,
              centroid=first.centroid, stability=0.0)
    m.tremolo = tremolo
    m.rate = (len(run) - 1) / max(run[-1].onset - first.onset, 1e-3)
    return m


# --- pulse trains: the same element reiterated faster than notes are counted ---

TRAIN_MIN_RATE = 7.0     # Hz; below this the pulses are countable notes
TRAIN_SPLIT_RATE = 40.0  # Hz; reiterations above this are heard as a buzz (flutter)
TRAIN_MAX_RATE = 150.0   # Hz; above this the pulses fuse into pitch
TRAIN_MIN_PULSES = 5


def _pulse_runs(env: np.ndarray, hop: float, lo: float, hi: float, floor: float) -> list[tuple[int, int, float]]:
    from scipy.signal import find_peaks

    if hi <= lo:
        return []
    peaks, _ = find_peaks(env, prominence=3.0, distance=max(1, int(0.8 / hi / hop)))
    peaks = peaks[env[peaks] > floor]
    out: list[tuple[int, int, float]] = []
    if len(peaks) < TRAIN_MIN_PULSES:
        return out
    ioi = np.diff(peaks) * hop
    ok = (ioi >= 1.0 / hi) & (ioi <= 1.0 / lo)
    i = 0
    while i < len(ioi):
        if not ok[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(ioi) and ok[j + 1] and 0.7 <= ioi[j + 1] / ioi[j] <= 1.43:
            j += 1
        seg = ioi[i : j + 1]
        # regular: no interval strays far from the run's median
        if j - i + 2 >= TRAIN_MIN_PULSES and np.all(np.abs(seg / np.median(seg) - 1.0) <= 0.35):
            half = int(round(0.5 * np.median(seg) / hop))
            out.append((max(0, peaks[i] - half), min(len(env) - 1, peaks[j + 1] + half),
                        float(1.0 / np.median(seg))))
        i = j + 1
    return out


def _train_spans(a) -> list[tuple[int, int, float]]:
    """Runs of regular loudness pulses: (first frame, last frame, rate in Hz).

    A wren's rattle, a bird's repeated syllable or a frog's pulsed buzz shows
    up as a loudness envelope beating regularly; that beat is what a listener
    hears as reiteration, whatever the pitch tracker makes of each pulse.
    Countable-but-fast reiterations (7-40 Hz) are looked for on a lightly
    smoothed envelope, buzzes (40-150 Hz) on the raw one; neither can be
    faster than the loudness window resolves.
    """
    from scipy.ndimage import uniform_filter1d

    hop = a.hop_s
    resolvable = 1.0 / (1.5 * a.profile.loud_win_s)
    floor = max(a.gate_db + 6.0, float(np.percentile(a.loud, 99.5)) - 35.0)
    k = max(1, int(round(0.008 / hop)))
    slow_env = uniform_filter1d(a.loud, size=k, mode="nearest") if k > 1 else a.loud
    spans = _pulse_runs(slow_env, hop, TRAIN_MIN_RATE, min(TRAIN_SPLIT_RATE, resolvable), floor)
    fast = _pulse_runs(a.loud, hop, TRAIN_SPLIT_RATE, min(TRAIN_MAX_RATE, resolvable), floor)
    for f in fast:
        if all(f[1] < s[0] or f[0] > s[1] for s in spans):
            spans.append(f)
    return sorted(spans)


def pulse_trains(a, events: list[Event]) -> list[Event]:
    """Replace the events inside each pulse train by one tremolo note.

    The note sits at the train's typical pitch (loudness-weighted median of the
    pitch track); a train that clearly travels is written as two tremolo notes
    joined by a glissando; a train with too little periodicity is unpitched.
    """
    spans = _train_spans(a)
    if not spans:
        return events
    hop = a.hop_s
    out = list(events)
    for f0, f1, rate in spans:
        t0, t1 = float(a.times[f0]), float(a.times[f1])
        inside = [e for e in out if not e.grace and e.onset < t1 and e.offset > t0
                  and min(e.offset, t1) - max(e.onset, t0) >= 0.5 * e.dur]
        if not inside:
            continue
        t0 = min(t0, inside[0].onset)
        t1 = max(t1, inside[-1].offset)
        f0, f1 = int(round(t0 / hop)), min(len(a.times), int(round(t1 / hop)) + 1)
        p = a.pitch[f0:f1]
        amp = 10.0 ** (a.loud[f0:f1] / 20.0)
        ok = ~np.isnan(p)
        first = inside[0]
        base = dict(loud=float(max(e.loud for e in inside)), group=first.group,
                    centroid=float(np.median(a.centroid[f0:f1])))
        new: list[Event] = []
        if ok.mean() < 0.3 or ok.sum() < 6:
            m = Event(onset=t0, offset=t1, pitch=None, **base)
            new.append(m)
        else:
            pv, w = p[ok], amp[ok]
            med = _wmedian(pv, w)
            tv = a.times[f0:f1][ok]
            third = (t1 - t0) / 3.0
            head = pv[tv < t0 + third]
            tail = pv[tv > t1 - third]
            travel = (np.median(tail) - np.median(head)) if len(head) >= 3 and len(tail) >= 3 else 0.0
            if abs(travel) >= 2.5:
                mid = 0.5 * (t0 + t1)
                m1 = Event(onset=t0, offset=mid, pitch=float(np.median(head)), gliss=True, **base)
                m2 = Event(onset=mid, offset=t1, pitch=float(np.median(tail)), **base)
                new.extend([m1, m2])
            else:
                new.append(Event(onset=t0, offset=t1, pitch=med, **base))
        for m in new:
            m.tremolo = True
            m.rate = rate
        ids = {id(e) for e in inside}
        out = [e for e in out if id(e) not in ids and not (e.grace and t0 <= e.onset < t1)]
        out.extend(new)
        out.sort(key=lambda e: (e.onset, not e.grace))
    return out


def _wmedian(x: np.ndarray, w: np.ndarray) -> float:
    o = np.argsort(x)
    cw = np.cumsum(w[o])
    return float(x[o][np.searchsorted(cw, 0.5 * cw[-1])])
