"""Diagnostic picture: the pitch track with the notes that were read from it."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .rhythm import UNIT


def diagnostic(tr, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    a, r = tr.analysis, tr.rhythm
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(13, 6.5), sharex=True, height_ratios=[3, 1])
    ax.plot(a.times, a.pitch - tr.tuning_st, ".", ms=2, color="#888", label="f0 track")
    for e in tr.events:
        if e.pitch is None:
            ax.axvline(e.onset, color="#c33", lw=0.8, alpha=0.6)
            continue
        ax.hlines(e.pitch - tr.tuning_st, e.onset, e.offset, color="#e80" if e.grace else "#07c", lw=3, alpha=0.55)
    for q in r.notes:
        t0, t1 = r.seconds(q.start, q.origin_s), r.seconds(q.end, q.origin_s)
        if q.midi is not None:
            ax.hlines(q.midi, t0, t1, color="k", lw=1.4)
            ax.plot([t0], [q.midi], "k|", ms=9)
            ax.text(t0, q.midi + 0.5, q.spelled.name.replace("♭", "b").replace("♯", "#"), fontsize=7)
        else:
            ax2.axvline(t0, color="#c33", lw=1.2)
    seen = set()
    for q in r.notes:
        for b in range(q.start // UNIT, (q.end - 1) // UNIT + 2):
            if b not in seen:
                seen.add(b)
                for x in (ax, ax2):
                    x.axvline(r.seconds(b * UNIT, q.origin_s), color="#0a0", lw=0.5, alpha=0.5)
    ax.set_ylabel("MIDI pitch (grey: track, blue: events, black: written)")
    ax.grid(axis="y", alpha=0.2)
    ax2.plot(a.times, a.loud, color="#555", lw=0.8)
    ax2.plot(a.times, a.loud_smooth, color="#07c", lw=0.8)
    ax2.axhline(a.gate_db, color="#c33", lw=0.6, ls="--")
    ax3 = ax2.twinx()
    ax3.plot(a.times, a.voiced_prob, color="#e80", lw=0.6, alpha=0.7)
    ax3.set_ylim(0, 1.05)
    ax3.set_ylabel("periodicity", color="#e80")
    ax2.set_ylabel("dB")
    ax2.set_xlabel("s  (green: beats)")
    metre = f"{r.meter[0]}/{r.meter[1]}" if r.meter else "free"
    tempo = f"{r.bpm:.0f}→{r.bpm_end:.0f} bpm ({r.tempo_change})" if r.tempo_change else f"{r.bpm:.0f} bpm"
    ax.set_title(f"{a.profile.name} register · {tempo} · {metre} · err {r.err_rel:.3f} beat · conf {r.pulse_conf:.2f}",
                 fontsize=9)
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)
