"""A tiny deterministic synthesiser for ground-truth tests.

A melody is a list of (midi | None, beats): ``None`` is a rest.  Every note
is an additive tone (harmonics falling as 1/k) with an attack, a gentle decay
and a release; vibrato, portamento between notes, a pitch offset in cents and
background noise are optional.
"""
from __future__ import annotations

import numpy as np

SR = 22050


def hz(m: float) -> float:
    return 440.0 * 2.0 ** ((m - 69.0) / 12.0)


def render(melody, bpm: float = 100.0, *, sr: int = SR, lead: float = 0.3, tail: float = 0.4,
           legato: float = 0.92, cents: float = 0.0, vibrato_cents: float = 0.0,
           vibrato_hz: float = 5.5, partials: int = 6, glide_s: float = 0.0, noise_db: float | None = None,
           accent_first: bool = True, attack_s: float = 0.015, seed: int = 0) -> np.ndarray:
    """Render ``melody`` to float32 samples.

    With ``glide_s`` > 0 consecutive notes are joined (no gap) by a pitch slide of
    that length at the end of the earlier note: a portamento.
    """
    beat = 60.0 / bpm
    total_beats = sum(b for _, b in melody)
    n = int((lead + total_beats * beat + tail) * sr)
    y = np.zeros(n)
    t = lead
    notes = []
    for m, b in melody:
        if m is not None:
            notes.append((t, b * beat, m))
        t += b * beat
    if glide_s > 0:
        # one continuous tone with a piecewise pitch curve per run of joined notes
        f = np.zeros(n)
        amp = np.zeros(n)
        for i, (t0, d, m) in enumerate(notes):
            i0, i1 = int(t0 * sr), int((t0 + d) * sr)
            f[i0:i1] = m
            amp[i0:i1] = 1.0
            if i + 1 < len(notes) and abs(notes[i + 1][0] - (t0 + d)) < 1e-6:
                g0 = int((t0 + d - glide_s) * sr)
                f[g0:i1] = np.linspace(m, notes[i + 1][2], i1 - g0)
        env = _smooth(amp, int(0.02 * sr))
        y += _tone(f + cents / 100.0, env, sr, partials, vibrato_cents, vibrato_hz)
    else:
        for i, (t0, d, m) in enumerate(notes):
            sound = d * legato
            i0 = int(t0 * sr)
            k = int(sound * sr)
            tt = np.arange(k) / sr
            env = np.minimum(1.0, tt / attack_s) * np.exp(-tt * 0.8)
            rel = min(int(0.03 * sr), k // 2)
            env[k - rel:] *= np.linspace(1.0, 0.0, rel)
            gain = 1.0 if (i == 0 and accent_first) else 0.8
            f = np.full(k, float(m)) + cents / 100.0
            y[i0:i0 + k] += gain * _tone(f, env, sr, partials, vibrato_cents, vibrato_hz, phase0=t0)
    if noise_db is not None:
        y += 10 ** (noise_db / 20.0) * np.random.default_rng(seed).standard_normal(n)
    y = y / (np.max(np.abs(y)) + 1e-9) * 0.5
    return y.astype(np.float32)


def _smooth(x: np.ndarray, w: int) -> np.ndarray:
    if w < 2:
        return x
    k = np.hanning(w)
    return np.convolve(x, k / k.sum(), mode="same")


def _tone(midi_curve, env, sr, partials, vib_c, vib_hz, phase0: float = 0.0):
    t = np.arange(len(midi_curve)) / sr + phase0
    m = midi_curve + (vib_c / 100.0) * np.sin(2 * np.pi * vib_hz * t)
    f = 440.0 * 2.0 ** ((m - 69.0) / 12.0)
    ph = 2 * np.pi * np.cumsum(f) / sr
    out = np.zeros(len(f))
    for k in range(1, partials + 1):
        out += np.where(k * f < 0.45 * sr, np.sin(k * ph) / k, 0.0)
    return out * env


def clicks(onsets_s, *, sr: int = SR, dur: float | None = None, seed: int = 0) -> np.ndarray:
    """Short noise bursts (a woodblock-ish click) at the given times."""
    dur = dur or (max(onsets_s) + 0.6)
    y = np.zeros(int(dur * sr))
    rng = np.random.default_rng(seed)
    k = int(0.04 * sr)
    burst = rng.standard_normal(k) * np.exp(-np.arange(k) / (0.006 * sr))
    for t in onsets_s:
        i = int(t * sr)
        y[i:i + k] += burst[: len(y) - i]
    return (y / (np.max(np.abs(y)) + 1e-9) * 0.5).astype(np.float32)
