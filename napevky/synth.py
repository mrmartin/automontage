"""Play the notation back: a plain additive voice, so eye and ear can be compared."""
from __future__ import annotations

import numpy as np

from .analysis import midi_to_hz


def synthesise(tr, sr: int = 44100) -> np.ndarray:
    r = tr.rhythm
    if not r.notes:
        return np.zeros(sr // 2, dtype=np.float32)
    t_zero = r.seconds(0)
    total = int((r.seconds(r.total) - t_zero + 0.5) * sr)
    y = np.zeros(total)
    loud = np.array([q.ev.loud for q in r.notes])
    ref = float(np.max(loud))
    rng = np.random.default_rng(0)
    for i, q in enumerate(r.notes):
        t0 = r.seconds(q.start) - t_zero
        dur = (r.seconds(q.end) - r.seconds(q.start)) * (0.45 if q.staccato else 0.97)
        n = max(int(dur * sr), 64)
        gain = 10 ** (max(q.ev.loud - ref, -30.0) / 20.0) * 0.5
        env = np.ones(n)
        a, d = min(int(0.012 * sr), n // 2), min(int(0.03 * sr), n // 2)
        env[:a] = np.linspace(0, 1, a)
        env[-d:] = np.linspace(1, 0, d)
        if q.midi is None:
            burst = rng.standard_normal(n) * np.exp(-np.arange(n) / (0.03 * sr))
            seg = burst * gain
        else:
            f = np.full(n, midi_to_hz(q.midi + tr.tuning_st))
            nxt = r.notes[i + 1] if i + 1 < len(r.notes) else None
            if q.ev.gliss and nxt is not None and nxt.midi is not None and nxt.start == q.end:
                k = n // 2
                f[k:] = midi_to_hz(np.linspace(q.midi, nxt.midi, n - k) + tr.tuning_st)
            ph = 2 * np.pi * np.cumsum(f) / sr
            partials = 6 if f[0] < 1500 else 2
            seg = sum(np.sin(k * ph) / k ** 1.5 for k in range(1, partials + 1))
            if getattr(q.ev, "tremolo", False):
                rate = getattr(q.ev, "rate", 20.0)
                seg = seg * (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * rate * np.arange(n) / sr)))
            seg = seg * env * gain
        i0 = int(t0 * sr)
        y[i0 : i0 + n] += seg[: max(0, min(n, total - i0))]
    peak = np.max(np.abs(y)) + 1e-9
    return (y / max(peak, 1.0) * 0.9).astype(np.float32)
