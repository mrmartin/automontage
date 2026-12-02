"""Pitch spelling, key and clef choice."""
from __future__ import annotations

import pytest

from napevky.spelling import CLEF_BY_NAME, Spelled, choose_clef, choose_key, spell

PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
SHARPS = "FCGDAEB"


def midi_of(sp: Spelled) -> int:
    return 12 * (sp.octave + 1) + PC[sp.step] + sp.alter


def key_alter(fifths: int) -> dict[str, int]:
    alt = {s: 0 for s in PC}
    for s in (SHARPS[:fifths] if fifths > 0 else SHARPS[::-1][:-fifths]):
        alt[s] = 1 if fifths > 0 else -1
    return alt


@pytest.mark.parametrize("key", range(-6, 7))
def test_spell_round_trips_without_double_accidentals(key):
    for m in range(36, 97):
        sp = spell(m, key)
        assert sp.alter in (-1, 0, 1), f"{m} in {key}: {sp.name}"
        assert midi_of(sp) == m


@pytest.mark.parametrize("key", range(-6, 7))
def test_spell_key_notes_follow_the_signature(key):
    alt = key_alter(key)
    tonic_pc = (7 * key) % 12
    for degree in (0, 2, 4, 5, 7, 9, 11):
        m = 60 + (tonic_pc + degree) % 12
        sp = spell(m, key)
        assert sp.alter == alt[sp.step], f"key {key}: {m} spelled {sp.name}"


@pytest.mark.parametrize("key,midi,name", [
    (0, 61, "D♭4"), (0, 66, "F♯4"), (0, 70, "B♭4"),        # chromatic notes in C: the usual choices
    (2, 66, "F♯4"), (2, 61, "C♯4"), (4, 68, "G♯4"), (4, 63, "D♯4"),
    (-1, 70, "B♭4"), (-3, 63, "E♭4"), (-3, 68, "A♭4"), (-5, 61, "D♭4"), (-6, 66, "G♭4"),
])
def test_spell_sensible_names(key, midi, name):
    assert spell(midi, key).name == name


def test_spell_sharp_keys_prefer_sharps_flat_keys_flats():
    for m in range(60, 72):
        assert spell(m, 5).alter >= 0
        assert spell(m, -5).alter <= 0


def test_choose_key():
    c_major = [60, 62, 64, 65, 67, 69, 71]
    assert choose_key(c_major, [1.0] * 7) == (0, 1.0)
    d_major = [62, 64, 66, 67, 69, 71, 73]
    assert choose_key(d_major, [1.0] * 7)[0] == 2
    bb_major = [70, 72, 74, 75, 77, 79, 81]
    assert choose_key(bb_major, [1.0] * 7)[0] == -2


def _clef_for(midis):
    sp = [spell(m, 0) for m in midis]
    return choose_clef(sp, [1.0] * len(sp)).name


def test_choose_clef():
    assert _clef_for([60, 64, 67, 72, 69, 65]) == "treble"
    assert _clef_for([43, 47, 50, 45, 48]) == "bass"
    assert _clef_for([84, 88, 91, 96, 93]) in ("treble8va", "treble15ma")
    assert _clef_for([100, 103, 105, 108]) in ("treble15ma", "treble22ma")
    assert _clef_for([28, 31, 33, 35]) == "bass8vb"
    assert choose_clef([], []).name == "treble"


def test_clef_ledger_lines():
    treble = CLEF_BY_NAME["treble"]
    assert treble.ledgers(Spelled("E", 0, 4).diatonic) == 0
    assert treble.ledgers(Spelled("F", 0, 5).diatonic) == 0
    assert treble.ledgers(Spelled("C", 0, 4).diatonic) == 1
    assert treble.ledgers(Spelled("C", 0, 6).diatonic) == 2
