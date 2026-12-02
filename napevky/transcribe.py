"""The whole road from samples to a score."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import expression, notation, spelling
from .analysis import Analysis, analyse
from .gestures import consolidate
from .rhythm import Rhythm, quantise
from .segment import Event, segment


@dataclass
class Options:
    register: str = "auto"       # auto | voice | high
    meter: str = "auto"          # auto | free | 2/4, 3/4, 6/8 ...
    bpm: float | None = None
    key: str = "auto"            # auto | none | number of fifths (-7..7)
    clef: str = "auto"
    tuning: str = "auto"         # auto | fixed (A = 440 Hz)
    title: str = ""
    subtitle: str = ""
    character: bool = True
    dynamics: bool = True


@dataclass
class Transcription:
    analysis: Analysis
    events: list[Event]
    rhythm: Rhythm
    mei: str
    key_fifths: int
    show_key: bool
    clef: spelling.Clef
    tuning_st: float
    tempo_word: str
    character: str
    stats: dict = field(default_factory=dict)

    @property
    def empty(self) -> bool:
        return not self.rhythm.notes


def transcribe(y: np.ndarray, sr: int, opts: Options | None = None) -> Transcription:
    opts = opts or Options()
    a = analyse(y, sr, opts.register)
    events = consolidate(segment(a), a.profile.name)

    # --- tuning: speech is not tuned to anything, music usually is -----------
    pitched = [e for e in events if e.pitch is not None]
    shift = 0.0
    if opts.tuning == "auto" and pitched:
        steady = [e for e in pitched if not e.grace]
        off, conc = spelling.tuning_offset(
            np.array([e.pitch for e in steady]),
            np.array([e.dur / (1.0 + 4.0 * e.stability) for e in steady]),
        )
        # only a source that holds its pitches (an instrument, a singer) has a tuning to follow
        held = float(np.median([e.stability for e in steady]))
        if conc > 0.7 and len(steady) >= 5 and held < 0.25:
            shift = off

    r = quantise(events, bpm=opts.bpm, meter=opts.meter, fast=a.profile.name == "high")

    # --- pitch spelling -------------------------------------------------------
    all_ev: list[Event] = []
    for q in r.notes:
        all_ev.extend(q.graces)
        all_ev.append(q.ev)
    for e in all_ev:
        e._midi = None if e.pitch is None else int(round(e.pitch - shift))
    # an event tied in pitch to its predecessor in the same slur reads as a repeat; merge
    r.notes = _merge_repeats(r)
    midis = [q.ev._midi for q in r.notes if q.ev._midi is not None]
    weights = [q.dur for q in r.notes if q.ev._midi is not None]
    fifths, fit = spelling.choose_key(midis, weights)
    if opts.key not in ("auto", "none"):
        fifths, show_key = int(opts.key), True
    else:
        show_key = (opts.key == "auto" and fit >= 0.93 and len(midis) >= 10
                    and len(set(m % 12 for m in midis)) >= 5 and r.meter is not None)
    for q in r.notes:
        q.midi = q.ev._midi
        q.spelled = spelling.spell(q.midi, fifths) if q.midi is not None else None
        for g in q.graces:
            g._spelled = spelling.spell(g._midi, fifths)
    spelled = [q.spelled for q in r.notes if q.spelled is not None]
    clef = spelling.CLEF_BY_NAME[opts.clef] if opts.clef != "auto" else spelling.choose_clef(spelled, weights)

    # --- expression -----------------------------------------------------------
    expression.mark_articulation(r)
    if opts.dynamics:
        expression.mark_dynamics(r)
    stats = expression.describe(r, a.profile.name)
    word = expression.tempo_word(r.bpm) if r.notes else ""
    char = expression.character_word(stats, a.profile.name) if opts.character else ""

    measures = notation.layout(r)
    footer = _footer(stats, r, shift, a)
    subtitle = "  ·  ".join(x for x in (opts.subtitle, clef.remark if spelled else "") if x)
    info = notation.ScoreInfo(
        title=opts.title, subtitle=subtitle, footer=footer, tempo_word=word, character=char,
        key_fifths=fifths, show_key=show_key, clef=clef, percussion=not spelled,
    )
    mei = notation.to_mei(r, measures, info)
    return Transcription(a, events, r, mei, fifths, show_key, clef, shift, word, char, stats)


def _merge_repeats(r: Rhythm):
    """Inside one slurred gesture, adjacent notes that round to the same pitch are one note."""
    out = []
    for q in r.notes:
        if out and out[-1].ev.group == q.ev.group and out[-1].ev._midi is not None \
                and out[-1].ev._midi == q.ev._midi and out[-1].end == q.start and not q.graces:
            out[-1].dur += q.dur
            out[-1].ev.gliss = q.ev.gliss
            out[-1].staccato = False
            continue
        out.append(q)
    return out


def _footer(stats: dict, r: Rhythm, shift: float, a: Analysis) -> str:
    if not r.notes:
        return ""
    parts = [f"{stats['duration']:.2f}″"]
    if stats.get("pitched", 0) > 1:
        parts.append(f"ambitus {stats['highest'].midi - stats['lowest'].midi} semitones")
    parts.append(f"{stats['rate']:.1f} notes/s")
    if abs(shift) >= 0.05:
        parts.append(f"a′ = {440.0 * 2 ** (shift / 12):.0f} Hz")
    return "  ·  ".join(parts)
