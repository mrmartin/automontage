"""Rhythm spelling, layout, accidentals and MEI validity, on hand-made rhythms."""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET

import pytest

from napevky import notation, render, spelling
from napevky.notation import SLOT_DUR, _decompose_slots, layout, to_mei
from napevky.rhythm import BINARY, UNIT, QNote, Rhythm
from napevky.segment import Event

NS = "{http://www.music-encoding.org/ns/mei}"


# ----------------------------------------------------------------------------- helpers

def written_units(dur: int, dots: int, tuplet, compound: bool) -> float:
    """Length in grid units of a written value inside an optional tuplet."""
    quarters = 4.0 / dur * (1.5 if dots else 1.0)
    units = quarters * (UNIT if not compound else UNIT * 2 / 3)
    if tuplet:
        units *= tuplet[1] / tuplet[0]
    return units


def family(positions):
    for n in (1, 2, 4, 8, 3, 6):
        if all(p % (UNIT // n) == 0 for p in positions):
            return n
    return 8


def make_rhythm(spec, *, meter=None, compound=False, pickup=0, pitched=True, seed=0):
    """spec: list of (start, dur) in units (None dur entries not allowed)."""
    rng = random.Random(seed)
    notes = []
    for i, (s, d) in enumerate(spec):
        midi = 60 + rng.choice([0, 2, 4, 5, 7, 9, 11, 1, 6]) if pitched else None
        ev = Event(onset=s / UNIT * 0.5, offset=(s + d) / UNIT * 0.5, pitch=midi, loud=-20.0, group=i,
                   centroid=60.0 + 10 * rng.random())
        q = QNote(start=s, dur=d, ev=ev, midi=midi)
        q.spelled = spelling.spell(midi, 0) if pitched else None
        notes.append(q)
    marks = {}
    for q in notes:
        for u in (q.start, q.end):
            if u % UNIT:
                marks.setdefault(u // UNIT, []).append(u % UNIT)
    divs = {b: family(ps) for b, ps in marks.items()}
    total = -(-notes[-1].end // UNIT) * UNIT
    bar = (meter[0] // 3 if compound else meter[0]) if meter else 2
    return Rhythm(0.5, 0.0, notes, divs, total, compound, meter, bar, pickup, 0.0, 1.0)


def random_spec(rng: random.Random, n_beats: int, compound: bool):
    """Random onsets, one subdivision family per beat, notes to the next onset or short with rests."""
    starts = []
    fams = (1, 2, 4, 3) if not compound else (1, 3, 6, 2)
    for b in range(n_beats):
        n = rng.choice(fams)
        step = UNIT // n
        slots = [k for k in range(n) if rng.random() < 0.6]
        starts += [b * UNIT + k * step for k in slots]
    starts = sorted(set(starts)) or [0]
    spec = []
    for i, s in enumerate(starts):
        nxt = starts[i + 1] if i + 1 < len(starts) else n_beats * UNIT
        d = nxt - s
        # sometimes stop at the end of the beat, leaving a rest
        beat_end = (s // UNIT + 1) * UNIT
        if rng.random() < 0.25 and beat_end < nxt:
            d = beat_end - s
        spec.append((s, d))
    return spec


def check_layout(r: Rhythm):
    measures = layout(r)
    assert measures, "notes must give measures"
    covered = {}
    for m in measures:
        total = 0
        for g in m.groups:
            glen = sum(a.length for a in g.atoms)
            if g.tuplet:
                assert glen == UNIT, f"tuplet group {g.tuplet} spans {glen} units, not a beat"
            for a in g.atoms:
                if a.kind == "mrest":
                    assert a.length == m.end - m.start
                    continue
                assert a.dur in (1, 2, 4, 8, 16, 32, 64) and a.dots in (0, 1)
                assert written_units(a.dur, a.dots, g.tuplet, r.compound) == pytest.approx(a.length), \
                    f"{a.kind} {a.dur}{'.' * a.dots} in {g.tuplet} does not last {a.length} units"
                if a.q is not None:
                    covered[id(a.q)] = covered.get(id(a.q), 0) + a.length
            total += glen
        assert total == m.end - m.start, f"measure {m.start}-{m.end} holds {total} units"
        starts = [a.start for g in m.groups for a in g.atoms]
        assert starts == sorted(starts) and starts[0] == m.start
    for q in r.notes:
        if q.midi is not None:
            assert covered[id(q)] == q.dur, "a pitched note keeps its whole duration (tied)"
        else:
            assert covered[id(q)] <= q.dur
    return measures


INFO = notation.ScoreInfo(title="t", subtitle="", footer="f", tempo_word="Andante", character="",
                          key_fifths=0, show_key=False, clef=spelling.CLEFS[0])


def mei_of(r: Rhythm, info=INFO) -> str:
    return to_mei(r, layout(r), info)


def notes_of(mei: str):
    root = ET.fromstring(mei.split("?>", 1)[1])
    return [n for n in root.iter(NS + "note") if n.get("grace") is None]


# ----------------------------------------------------------------------------- _decompose_slots

@pytest.mark.parametrize("n", [2, 4, 8, 3, 6])
def test_decompose_slots_covers_and_writes_every_span(n):
    base = SLOT_DUR[n]
    for s in range(n):
        for k in range(1, n - s + 1):
            parts = _decompose_slots(s, k, n)
            assert parts[0][0] == s
            assert sum(p[1] for p in parts) == k
            for (ps, pk, dur, dots), nxt in zip(parts, parts[1:] + [None]):
                if nxt:
                    assert nxt[0] == ps + pk
                assert dots in (0, 1)
                assert pk * (dur / base) == pytest.approx(1.5 if dots else 1.0), (s, k, n, parts)


@pytest.mark.parametrize("s,k,n,want", [
    (0, 3, 4, [(0, 3, 8, 1)]),          # dotted eighth + sixteenth
    (1, 3, 4, [(1, 3, 8, 1)]),          # sixteenth + dotted eighth
    (1, 2, 4, [(1, 2, 8, 0)]),          # 16th-8th-16th: no tie
    (0, 2, 3, [(0, 2, 4, 0)]),          # triplet quarter + eighth
    (2, 4, 8, [(2, 4, 8, 0)]),           # 32nd grid: 16th-8th-16th
    (0, 3, 6, [(0, 3, 8, 1)]),
])
def test_decompose_slots_known_spellings(s, k, n, want):
    assert _decompose_slots(s, k, n) == want


def test_decompose_slots_never_hides_the_middle_of_the_beat():
    # a value straddling the half beat is split there
    assert _decompose_slots(1, 2, 8) == [(1, 2, 16, 0)]
    parts = _decompose_slots(3, 2, 8)
    assert [p[0] for p in parts] == [3, 4]


# ----------------------------------------------------------------------------- layout

@pytest.mark.parametrize("meter,compound", [((2, 4), False), ((3, 4), False), ((4, 4), False),
                                            ((6, 8), True), (None, False), (None, True)])
@pytest.mark.parametrize("seed", range(12))
def test_layout_random_rhythms_add_up(meter, compound, seed):
    rng = random.Random(seed * 31 + (meter or (0,))[0])
    spec = random_spec(rng, rng.randint(3, 14), compound)
    r = make_rhythm(spec, meter=meter, compound=compound, seed=seed)
    check_layout(r)


@pytest.mark.parametrize("seed", range(6))
def test_layout_percussion_never_ties(seed):
    rng = random.Random(seed)
    spec = random_spec(rng, 10, False)
    r = make_rhythm(spec, meter=(4, 4), pitched=False)
    measures = check_layout(r)
    for m in measures:
        for g in m.groups:
            for a in g.atoms:
                if a.q is not None:
                    assert a.first and a.last
    mei = mei_of(r, notation.ScoreInfo(**{**INFO.__dict__, "percussion": True}))
    assert "tie=" not in mei


def test_layout_pickup_measure():
    r = make_rhythm([(0, 12), (12, 12), (24, 24), (48, 24), (72, 48)], meter=(2, 4), pickup=1)
    ms = check_layout(r)
    assert ms[0].end - ms[0].start == UNIT


def test_rests_show_the_beat():
    # a note on beat 2 of 4/4 then silence: rests are quarter + half, never a dotted half
    r = make_rhythm([(0, 24), (24, 24), (96, 96)], meter=(4, 4))
    ms = check_layout(r)
    rests = [(a.start, a.dur, a.dots) for g in ms[0].groups for a in g.atoms if a.kind == "rest"]
    assert rests == [(48, 2, 0)]
    r = make_rhythm([(0, 24), (96, 24)], meter=(4, 4))
    rests = [(a.start, a.dur, a.dots) for g in layout(r)[0].groups for a in g.atoms if a.kind == "rest"]
    assert rests == [(24, 4, 0), (48, 2, 0)]


def test_whole_bar_of_silence_is_a_bar_rest():
    r = make_rhythm([(0, 48), (96, 48)], meter=(2, 4))
    ms = check_layout(r)
    assert [a.kind for a in ms[1].groups[0].atoms] == ["mrest"]
    assert "<mRest" in mei_of(r)


def test_free_barlines_are_invisible_and_unnumbered():
    r = make_rhythm([(i * 12, 12) for i in range(40)], meter=None)
    mei = mei_of(r)
    root = ET.fromstring(mei.split("?>", 1)[1])
    ms = list(root.iter(NS + "measure"))
    assert len(ms) > 1
    assert all(m.get("right") in ("invis", "end") for m in ms)
    assert root.find(f".//{NS}scoreDef").get("mnum.visible") == "false"


# ----------------------------------------------------------------------------- accidentals

def spelled_rhythm(spec_pitches, meter):
    """spec_pitches: list of (start, dur, (step, alter, octave))"""
    notes = []
    for i, (s, d, (step, alter, octv)) in enumerate(spec_pitches):
        sp = spelling.Spelled(step, alter, octv)
        midi = 12 * (octv + 1) + {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[step] + alter
        ev = Event(onset=s * 0.02, offset=(s + d) * 0.02, pitch=midi, loud=-20.0, group=i)
        notes.append(QNote(start=s, dur=d, ev=ev, midi=midi, spelled=sp))
    total = -(-notes[-1].end // UNIT) * UNIT
    return Rhythm(0.5, 0.0, notes, {}, total, False, meter, meter[0] if meter else 2, 0, 0.0, 1.0)


FS4, F4, G4 = ("F", 1, 4), ("F", 0, 4), ("G", 0, 4)


def accids(mei):
    return [(n.get("pname"), n.get("accid"), n.get("accid.ges")) for n in notes_of(mei)]


def test_barred_accidental_holds_for_the_bar_and_tie_does_not_extend_it():
    # 2/4: F#4 (beat 1) G4 | F#4 tied over from... : F#4 half tied into bar 2, then F#4 again
    r = spelled_rhythm([(0, 24, FS4), (24, 48, FS4), (72, 24, FS4)], (2, 4))
    a = accids(mei_of(r))
    assert a[0] == ("f", "s", None)
    assert a[1][1] is None                     # same bar: the sharp holds
    assert a[2][1] is None and a[2][2] == "s"  # the tied continuation shows nothing
    assert a[3] == ("f", "s", None)            # bar 2, after the tie: the sharp again


def test_barred_courtesy_natural_after_previous_bar():
    r = spelled_rhythm([(0, 48, FS4), (48, 24, F4), (72, 24, F4)], (2, 4))
    a = accids(mei_of(r))
    assert a[1][1] == "n"                       # courtesy in the bar after the sharp
    assert a[2][1] is None


def test_unbarred_accidentals_apply_to_one_note_and_its_repetitions():
    r = spelled_rhythm([(0, 12, FS4), (12, 12, FS4), (24, 12, G4), (36, 12, FS4), (48, 12, F4), (60, 12, F4)], None)
    a = accids(mei_of(r))
    assert a[0][1] == "s"
    assert a[1][1] is None and a[1][2] == "s"   # immediate repetition
    assert a[3][1] == "s"                       # after another note: shown again
    assert a[4][1] == "n"                       # natural after the sharp
    assert a[5][1] is None                      # and not again on its repetition


# ----------------------------------------------------------------------------- MEI validity

@pytest.mark.parametrize("meter,compound,pitched", [((2, 4), False, True), ((4, 4), False, True), ((6, 8), True, True),
                                                    (None, False, True), (None, True, True), ((3, 4), False, False),
                                                    (None, False, False)])
def test_generated_mei_loads_in_verovio_on_one_page(meter, compound, pitched):
    rng = random.Random(7)
    spec = random_spec(rng, 24, compound)
    r = make_rhythm(spec, meter=meter, compound=compound, pitched=pitched)
    r.notes[0].dynam = "mf"
    r.notes[0].hairpin = ("cres", min(4, len(r.notes) - 1))
    r.notes[-1].fermata = True
    if len(r.notes) > 2:
        r.notes[1].breath = True
    info = notation.ScoreInfo(**{**INFO.__dict__, "percussion": not pitched})
    mei = to_mei(r, layout(r), info)
    ET.fromstring(mei.split("?>", 1)[1])     # well-formed XML
    svg = render.svg(mei)                    # raises unless exactly one page
    assert svg.count('class="measure"') >= 1


# ----------------------------------------------------------------------------- page layout

def test_long_unbarred_score_breaks_into_even_systems():
    rng = random.Random(3)
    r = make_rhythm(random_spec(rng, 90, False), meter=None)
    mei = mei_of(r)
    svg = render.svg(mei)
    systems = svg.count('class="system"')
    assert systems >= 2
    balanced = render._balanced_breaks(mei, systems)
    assert balanced.count("<sb") == systems - 1


def test_breath_sits_at_the_end_of_its_note():
    r = make_rhythm([(0, 24), (24, 12), (36, 12), (48, 48)], meter=(4, 4))
    r.notes[1].breath = True
    root = ET.fromstring(mei_of(r).split("?>", 1)[1])
    br = root.find(f".//{NS}breath")
    assert br is not None and float(br.get("tstamp")) == pytest.approx(1 + 36 / UNIT)


# ----------------------------------------------------------------------------- expression

def loud_rhythm(louds, step=UNIT, secs_per_unit=0.5 / UNIT):
    notes = []
    for i, db in enumerate(louds):
        s = i * step
        ev = Event(onset=s * secs_per_unit, offset=(s + step) * secs_per_unit, pitch=60.0, loud=db, group=i)
        notes.append(QNote(start=s, dur=step, ev=ev, midi=60))
    return Rhythm(0.5, 0.0, notes, {}, len(louds) * step, False, None, 2, 0, 0.0, 0.0)


def test_hairpins_agree_with_the_dynamics_they_reach():
    from napevky.expression import LEVELS, mark_dynamics
    for louds in ([-40, -36, -32, -28, -24, -20, -18, -30, -30, -30],
                  [-10, -14, -18, -22, -26, -30, -34, -20, -20, -20],
                  [-30, -20, -30, -26, -22, -18, -14, -30, -30, -30, -30, -30]):
        r = loud_rhythm(louds)
        mark_dynamics(r)
        level = None
        pending = None
        for i, q in enumerate(r.notes):
            if pending and pending[1] == i and q.dynam:
                up = LEVELS.index(q.dynam) > level
                assert up == (pending[0] == "cres"), (louds, pending, q.dynam)
            if q.dynam:
                level = LEVELS.index(q.dynam)
            if q.hairpin:
                pending = q.hairpin
                n_beats = (r.notes[q.hairpin[1]].start - q.start) / UNIT
                assert n_beats >= 2


def test_short_snippet_gets_one_dynamic_and_no_hairpin():
    from napevky.expression import mark_dynamics
    r = loud_rhythm([-40, -30, -20, -10, -5], step=6)     # five notes in 0.6 s
    mark_dynamics(r)
    assert sum(1 for q in r.notes if q.dynam) == 1
    assert not any(q.hairpin for q in r.notes)
