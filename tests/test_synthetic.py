"""Ground truth: synthesised melodies with known pitches, rhythm, tempo and metre."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pytest

import synthkit as sk
from napevky import render
from napevky.rhythm import UNIT
from napevky.transcribe import Options, transcribe

C4, D4, E4, F4, G4, A4, B4 = 60, 62, 64, 65, 67, 69, 71

MELODIES = {
    # name: (melody, render options)
    "diatonic44": ([(C4, 1), (D4, 1), (E4, 1), (F4, 1), (G4, 2), (E4, 1), (C4, 1),
                    (D4, 1), (F4, 1), (E4, 1), (D4, 1), (C4, 4)], dict(bpm=100)),
    "repeated": ([(G4, 1), (G4, 1), (G4, 1), (G4, 1), (A4, 1), (A4, 1), (G4, 2)], dict(bpm=90, legato=0.85)),
    "triplet": ([(C4, 1), (D4, 1 / 3), (E4, 1 / 3), (F4, 1 / 3), (G4, 1), (E4, 1), (C4, 1),
                 (D4, 1 / 3), (E4, 1 / 3), (F4, 1 / 3), (G4, 2)], dict(bpm=80)),
    # 6/8 at dotted quarter = 80: durations below in quarters (quaver = 0.5)
    "six_eight": ([(C4, 1), (D4, .5), (E4, 1), (F4, .5), (G4, 1.5), (E4, 1.5),
                   (D4, 1), (E4, .5), (F4, 1), (D4, .5), (C4, 3)], dict(bpm=120)),
    "dotted": ([(C4, 1.5), (D4, .5), (E4, 1.5), (F4, .5), (G4, 1), (A4, .75), (G4, .25), (E4, 1), (C4, 2)],
               dict(bpm=90)),
    "sharp30": ([(C4, 1), (D4, 1), (E4, 1), (F4, 1), (G4, 1), (A4, 1), (G4, 1), (E4, 1), (C4, 2)],
                dict(bpm=100, cents=30)),
    "whistle": ([(96, 1), (98, 1), (100, 1), (98, 1), (96, 1), (103, 1), (100, 2)], dict(bpm=110, partials=2)),
    "gliss": ([(C4, 2), (G4, 2)], dict(bpm=80, glide_s=0.25)),
    "rests": ([(C4, 1), (E4, 1), (None, 1), (G4, 1), (E4, 1), (None, 2), (C4, 1), (D4, 1), (C4, 2)],
              dict(bpm=100)),
}


@lru_cache(maxsize=None)
def tr_of(name: str):
    melody, kw = MELODIES[name]
    return transcribe(sk.render(melody, **kw), sk.SR, Options(title=name))


def written(name):
    r = tr_of(name).rhythm
    return [q.midi for q in r.notes], [q.start for q in r.notes], [q.dur for q in r.notes]


def expected_grid(melody, beats_per_unit=1.0):
    """Starts of the sounding notes, in grid units, counted from the first one."""
    starts, t = [], 0.0
    for m, b in melody:
        if m is not None:
            starts.append(round(t * beats_per_unit * UNIT))
        t += b
    return [s - starts[0] for s in starts]


def test_diatonic_tune_in_four_four():
    tr = tr_of("diatonic44")
    r = tr.rhythm
    melody = MELODIES["diatonic44"][0]
    midis, starts, durs = written("diatonic44")
    assert midis == [m for m, _ in melody]
    assert starts == expected_grid(melody)
    assert durs[:-1] == [round(b * UNIT) for _, b in melody][:-1]
    assert durs[-1] >= 3 * UNIT              # the final whole note may lose its release
    assert r.bpm == pytest.approx(100, rel=0.03)
    assert r.meter is not None and r.meter[1] == 4 and not r.compound
    assert [q.spelled.name for q in r.notes][:5] == ["C4", "D4", "E4", "F4", "G4"]


def test_repeated_notes_with_short_rearticulation():
    midis, starts, _ = written("repeated")
    melody = MELODIES["repeated"][0]
    assert midis == [m for m, _ in melody]
    assert starts == expected_grid(melody)


def test_triplet_figure_stays_simple_time():
    r = tr_of("triplet").rhythm
    melody = MELODIES["triplet"][0]
    midis, starts, durs = written("triplet")
    assert midis == [m for m, _ in melody]
    assert starts == expected_grid(melody)
    assert durs[1:4] == [UNIT // 3] * 3
    assert not r.compound, "two triplet beats among plain quarters are triplets, not 9/8"
    assert r.bpm == pytest.approx(80, rel=0.03)


def test_six_eight_is_compound():
    r = tr_of("six_eight").rhythm
    melody = MELODIES["six_eight"][0]
    midis, starts, _ = written("six_eight")
    assert midis == [m for m, _ in melody]
    assert r.compound
    assert r.bpm == pytest.approx(80, rel=0.03)          # dotted quarter
    assert starts == expected_grid(melody, beats_per_unit=1 / 1.5)
    assert r.meter is not None and r.meter[1] == 8 and r.meter[0] % 3 == 0


def test_dotted_rhythms():
    melody = MELODIES["dotted"][0]
    midis, starts, durs = written("dotted")
    assert midis == [m for m, _ in melody]
    assert starts == expected_grid(melody)
    assert durs[:-1] == [round(b * UNIT) for _, b in melody][:-1]


def test_sharp_tuning_is_detected_and_spelling_unaffected():
    tr = tr_of("sharp30")
    assert tr.tuning_st == pytest.approx(0.30, abs=0.05)
    assert [q.spelled.name for q in tr.rhythm.notes] == ["C4", "D4", "E4", "F4", "G4", "A4", "G4", "E4", "C4"]
    assert "a′ = 448 Hz" in tr.mei or "a′ = 447 Hz" in tr.mei


def test_high_whistle_uses_high_profile():
    tr = tr_of("whistle")
    assert tr.analysis.profile.name == "high"
    melody = MELODIES["whistle"][0]
    midis, starts, _ = written("whistle")
    assert midis == [m for m, _ in melody]
    assert starts == expected_grid(melody)
    assert tr.clef.name in ("treble15ma", "treble22ma")


def test_glissando_between_two_held_notes():
    r = tr_of("gliss").rhythm
    assert [q.midi for q in r.notes] == [C4, G4], "a slide is two notes and a line, not a scale"
    assert r.notes[0].ev.gliss
    assert "<gliss" in tr_of("gliss").mei


def test_rests_of_one_and_two_beats():
    tr = tr_of("rests")
    melody = MELODIES["rests"][0]
    midis, starts, durs = written("rests")
    assert midis == [m for m, _ in melody if m is not None]
    assert starts == expected_grid(melody)
    gaps = [b - (a + d) for a, d, b in zip(starts[:-1], durs[:-1], starts[1:])]
    assert sorted(g for g in gaps if g) == [UNIT, 2 * UNIT]


def test_silence_is_empty():
    tr = transcribe(np.zeros(sk.SR * 2, dtype=np.float32), sk.SR)
    assert tr.empty


def test_white_noise_has_no_pitched_notes():
    y = (0.1 * np.random.default_rng(1).standard_normal(sk.SR * 2)).astype(np.float32)
    tr = transcribe(y, sk.SR)
    assert tr.empty or all(q.midi is None for q in tr.rhythm.notes)


def test_click_track_lands_on_the_grid():
    tr = transcribe(sk.clicks([0.3 + 0.5 * i for i in range(8)]), sk.SR)
    r = tr.rhythm
    assert len(r.notes) == 8 and all(q.midi is None for q in r.notes)
    steps = np.diff([q.start for q in r.notes])
    assert len(set(steps)) == 1 and steps[0] in (UNIT // 2, UNIT, 2 * UNIT)
    assert 120 * UNIT / steps[0] == pytest.approx(r.bpm, rel=0.03)
    assert 'head.shape="x"' in tr.mei and 'lines="1"' in tr.mei   # one-line percussion staff
    assert 'tie=' not in tr.mei                                    # strokes are never tied


def test_accelerating_clicks_are_steady_values_under_accel():
    on, ioi = [0.3], 0.8
    for _ in range(11):
        on.append(on[-1] + ioi)
        ioi *= 0.92
    tr = transcribe(sk.clicks(on), sk.SR)
    r = tr.rhythm
    assert r.tempo_change == "accel."
    assert r.bpm == pytest.approx(60 / 0.8, rel=0.05)
    assert r.bpm_end == pytest.approx(60 / (0.8 * 0.92 ** 10), rel=0.08)
    assert len(set(np.diff([q.start for q in r.notes]))) == 1
    assert "accel." in tr.mei


@pytest.mark.parametrize("name", sorted(MELODIES))
def test_every_synthetic_score_engraves_on_one_page(name):
    out = render.svg(tr_of(name).mei)
    assert out.lstrip().startswith("<svg") and 'class="system"' in out
