"""Pitch decisions that belong to the page: tuning, spelling, key, clef."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_LOF_LETTERS = "FCGDAEB"
_STEP_INDEX = {"C": 0, "D": 1, "E": 2, "F": 3, "G": 4, "A": 5, "B": 6}


@dataclass(frozen=True)
class Spelled:
    step: str      # 'C'..'B'
    alter: int     # -2..2
    octave: int

    @property
    def diatonic(self) -> int:
        return 7 * self.octave + _STEP_INDEX[self.step]

    @property
    def name(self) -> str:
        acc = {0: "", 1: "♯", -1: "♭", 2: "𝄪", -2: "𝄫"}[self.alter]
        return f"{self.step}{acc}{self.octave}"


def tuning_offset(pitches: np.ndarray, weights: np.ndarray) -> tuple[float, float]:
    """Circular mean of the fractional parts: (offset in semitones, concentration 0..1)."""
    if len(pitches) == 0:
        return 0.0, 0.0
    z = np.sum(weights * np.exp(2j * np.pi * pitches)) / (np.sum(weights) + 1e-12)
    return float(np.angle(z) / (2 * np.pi)), float(np.abs(z))


def choose_key(midis: list[int], weights: list[float]) -> tuple[int, float]:
    """Best-fitting diatonic collection: (fifths -6..6, weight fraction inside it)."""
    if not midis:
        return 0, 0.0
    hist = np.zeros(12)
    for m, w in zip(midis, weights):
        hist[m % 12] += w
    total = hist.sum()
    best = (0, -1.0)
    for k in sorted(range(-6, 7), key=abs):
        inside = sum(hist[(p * 7) % 12] for p in range(k - 1, k + 6))
        if inside > best[1] + 1e-9:
            best = (k, inside)
    return best[0], float(best[1] / total)


def spell(midi: int, key: int) -> Spelled:
    """Spell a MIDI pitch on the line of fifths, in a window centred on the key."""
    pc = midi % 12
    # the key's own seven notes always take the key's spelling (C-flat in G-flat major)
    for p in range(key - 1, key + 6):
        if (p * 7) % 12 == pc:
            break
    else:
        low = min(max(key - 5, -6), 0)   # never reach for double accidentals
        for p in range(low, low + 12):
            if (p * 7) % 12 == pc:
                break
    letter = _LOF_LETTERS[(p + 1) % 7]
    alter = (p + 1) // 7
    octave = (midi - alter) // 12 - 1
    return Spelled(letter, alter, octave)


@dataclass(frozen=True)
class Clef:
    name: str
    shape: str
    line: int
    dis: int | None       # 8, 15, 22
    dis_place: str | None  # 'above' | 'below'
    bottom: int           # diatonic index of the bottom staff line (sounding)
    written_shift: int = 0   # octaves the notes are written below their sound, beyond what the clef shows
    remark: str = ""         # said in words on the page when the clef cannot say it

    def ledgers(self, diatonic: int) -> int:
        if diatonic < self.bottom:
            return (self.bottom - diatonic) // 2
        if diatonic > self.bottom + 8:
            return (diatonic - self.bottom - 8) // 2
        return 0


CLEFS = [
    Clef("treble", "G", 2, None, None, 30),
    Clef("bass", "F", 4, None, None, 18),
    Clef("treble8va", "G", 2, 8, "above", 37),
    Clef("treble15ma", "G", 2, 15, "above", 44),
    # engravers have no clef for three octaves up: a plain treble clef and a remark
    Clef("treble22ma", "G", 2, None, None, 51, 3, "sounding three octaves higher"),
    Clef("bass8vb", "F", 4, 8, "below", 11),
]
CLEF_BY_NAME = {c.name: c for c in CLEFS}


def choose_clef(spelled: list[Spelled], weights: list[float]) -> Clef:
    if not spelled:
        return CLEFS[0]
    best, best_cost = CLEFS[0], float("inf")
    for i, clef in enumerate(CLEFS):
        cost = sum(w * clef.ledgers(s.diatonic) ** 1.5 for s, w in zip(spelled, weights))
        cost = cost / (sum(weights) + 1e-12) + (0.0, 0.3, 0.3, 0.35, 0.4, 0.6)[i]   # prefer the plainer clef
        if cost < best_cost - 1e-9:
            best, best_cost = clef, cost
    return best
