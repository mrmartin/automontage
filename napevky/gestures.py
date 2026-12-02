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
               and events[j + 1].onset - events[j].offset < FAST_IOI):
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
