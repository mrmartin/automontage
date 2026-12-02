"""Frame-level description of a sound: pitch, loudness, onset strength, brightness.

Two analysis profiles cover the audible range.  ``voice`` is tuned for
speech, singing, most instruments and mammals (55 Hz - 1.1 kHz, 34 ms
window).  ``high`` is tuned for birdsong, whistling and other small fast
things (600 Hz - 10 kHz, 6 ms window).  ``analyse`` picks whichever finds
more periodic energy unless told otherwise.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, resample_poly, sosfiltfilt, stft

from .pitch import hold_voicing, octave_consistency, pyin


@dataclass(frozen=True)
class Profile:
    name: str
    fmin: float
    fmax: float
    band: tuple[float, float]   # analysis pass-band, Hz
    frame_s: float              # YIN frame
    hop_s: float
    oversample: int
    loud_win_s: float           # RMS window
    smooth_s: float             # loudness smoothing used to find syllable valleys
    min_note_s: float           # shortest event worth writing down
    bridge_s: float             # unvoiced gap that does not break an event
    jump_st: float              # frame-to-frame pitch jump that does
    dip_db: float               # loudness valley that separates two syllables
    min_piece_s: float          # shortest pitch plateau/glide inside a syllable
    glide_min_st: float         # smallest pitch movement notated as a glide
    max_jump_st_per_s: float
    hold_d: float | None = None  # 1 - NCC under which a voiced run may continue (hysteresis)
    seed_d: float = 0.2          # 1 - NCC at which a few agreeing frames start a run by themselves
    vowel_band: tuple[float, float] | None = None  # band whose loudness valleys mark syllables
    nucleus_db: tuple[float, float] | None = None  # dB below a syllable's peak, left/right, still heard as its pitch


VOICE = Profile(
    name="voice", fmin=55.0, fmax=1100.0, band=(50.0, 1500.0),
    frame_s=0.034, hop_s=0.005, oversample=1,
    loud_win_s=0.030, smooth_s=0.035, min_note_s=0.045, bridge_s=0.020,
    jump_st=2.5, dip_db=3.0, min_piece_s=0.035, glide_min_st=2.5,
    max_jump_st_per_s=300.0,
    # Praat calls a frame voiced from an autocorrelation peak of 0.45; we only
    # use that lenient level to continue a run the tracker started confidently
    hold_d=0.55,
    # vowels carry F1/F2 energy here; the sonorants between them (l, m, n, w)
    # are loud below 500 Hz, so only this band dips in "e-le-ven"
    vowel_band=(500.0, 4000.0),
    # Prosogram's loudness nucleus: the onset counts once near full strength,
    # the decay much longer
    nucleus_db=(3.0, 9.0),
)
HIGH = Profile(
    name="high", fmin=600.0, fmax=10000.0, band=(500.0, 12000.0),
    frame_s=0.0058, hop_s=0.00145, oversample=2,
    loud_win_s=0.006, smooth_s=0.008, min_note_s=0.012, bridge_s=0.004,
    jump_st=3.0, dip_db=4.0, min_piece_s=0.010, glide_min_st=1.5,
    max_jump_st_per_s=2500.0,
)
PROFILES = {"voice": VOICE, "high": HIGH}


@dataclass
class Analysis:
    profile: Profile
    sr: int
    duration: float
    times: np.ndarray       # s
    pitch: np.ndarray       # MIDI note number (float), NaN where unvoiced
    voiced_prob: np.ndarray
    loud: np.ndarray        # dB re full scale, band-limited
    loud_smooth: np.ndarray
    flux: np.ndarray        # onset strength, >= 0
    centroid: np.ndarray    # spectral centroid as MIDI note number (full band)
    gate_db: float
    score: float            # fraction of signal energy that is periodic in this band
    loud_vowel: np.ndarray | None = None  # smoothed loudness in the profile's vowel band

    @property
    def hop_s(self) -> float:
        return self.profile.hop_s


def hz_to_midi(f):
    return 69.0 + 12.0 * np.log2(np.asarray(f, dtype=float) / 440.0)


def midi_to_hz(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=float) - 69.0) / 12.0)


def _bandpass(y: np.ndarray, sr: int, lo: float, hi: float) -> np.ndarray:
    hi = min(hi, 0.45 * sr)
    sos = butter(4, [lo, hi], btype="bandpass", fs=sr, output="sos")
    return sosfiltfilt(sos, y)


def _frame_db(y: np.ndarray, sr: int, win_s: float, hop: float, n: int) -> np.ndarray:
    w = max(3, int(round(win_s * sr)))
    p = uniform_filter1d(y.astype(np.float64) ** 2, size=w, mode="constant")
    idx = np.clip(np.round(np.arange(n) * hop * sr).astype(int), 0, len(y) - 1)
    return 10.0 * np.log10(p[idx] + 1e-12)


def analyse_profile(y: np.ndarray, sr: int, prof: Profile) -> Analysis:
    yb = _bandpass(y, sr, *prof.band)
    yo, sro = (resample_poly(yb, prof.oversample, 1), sr * prof.oversample) if prof.oversample > 1 else (yb, sr)
    hop = int(round(prof.hop_s * sro))
    frame = int(round(prof.frame_s * sro))
    frame += frame % 2
    tr = pyin(yo, sro, prof.fmin, prof.fmax, frame, hop, max_jump_st_per_s=prof.max_jump_st_per_s)
    n = len(tr.times)
    hop_s = hop / sro
    times = np.arange(n) * hop_s

    loud = _frame_db(yb, sr, prof.loud_win_s, hop_s, n)
    k = max(1, int(round(prof.smooth_s / hop_s)))
    loud_smooth = uniform_filter1d(loud, size=k, mode="nearest")
    loud_vowel = None
    if prof.vowel_band is not None and prof.vowel_band[0] < 0.4 * sr:
        yv = _bandpass(y, sr, *prof.vowel_band)
        loud_vowel = uniform_filter1d(_frame_db(yv, sr, prof.loud_win_s, hop_s, n), size=k, mode="nearest")
    peak = float(np.percentile(loud, 99.5))
    floor = float(np.percentile(loud, 5))
    gate = max(peak - 45.0, min(floor + 8.0, peak - 25.0))

    # spectral flux and centroid on the full-band signal
    nper = int(2 ** np.ceil(np.log2(max(64, 4 * prof.hop_s * sr * 2))))
    nper = max(nper, 256 if prof is HIGH else 1024)
    hop_n = max(1, int(round(prof.hop_s * sr)))
    f, _, Z = stft(y, fs=sr, nperseg=nper, noverlap=nper - hop_n, boundary="zeros", padded=True)
    mag = np.abs(Z)
    sel = f >= prof.band[0] * 0.8
    logm = np.log1p(1000.0 * mag[sel])
    d = np.diff(logm, axis=1, prepend=logm[:, :1])
    flux = np.maximum(d, 0.0).mean(axis=0)
    cen = (mag[sel] * f[sel, None]).sum(axis=0) / (mag[sel].sum(axis=0) + 1e-9)
    flux = _fit(flux, n)
    centroid = hz_to_midi(np.maximum(_fit(cen, n), 20.0))

    # a frame only counts if the profile's band really carries part of the sound
    e_band = 10.0 ** (loud / 10.0)
    e_full = 10.0 ** (_frame_db(y, sr, prof.loud_win_s, hop_s, n) / 10.0)
    carries = (loud >= gate) & (e_band >= 0.02 * e_full)
    # the register is chosen on what the tracker hears confidently by itself
    explained = ~np.isnan(tr.f0) & carries
    f0 = tr.f0
    if prof.hold_d is not None:
        f0 = hold_voicing(tr, carries, _nuclei(loud_smooth, hop_s), prof.hold_d, prof.seed_d, prof.fmin, prof.fmax)
        f0[loud < gate] = np.nan
        f0 = octave_consistency(tr, f0)
    pitch = hz_to_midi(f0)
    pitch[loud < gate] = np.nan

    # how much of the sound (by amplitude, over time) this profile can explain as pitch
    amp = np.sqrt(e_full)
    score = float((amp * explained).sum() / (amp.sum() + 1e-12))

    return Analysis(
        profile=prof, sr=sr, duration=len(y) / sr, times=times, pitch=pitch,
        voiced_prob=tr.voiced_prob, loud=loud, loud_smooth=loud_smooth, flux=flux,
        centroid=centroid, gate_db=gate, score=score, loud_vowel=loud_vowel,
    )


def _nuclei(loud_smooth: np.ndarray, hop_s: float, span_s: float = 0.06, within_db: float = 3.0) -> np.ndarray:
    """Frames near the loudness peak of their syllable: where a vowel is."""
    k = max(1, int(round(2 * span_s / hop_s)) + 1)
    return loud_smooth >= maximum_filter1d(loud_smooth, size=k, mode="nearest") - within_db


def _fit(a: np.ndarray, n: int) -> np.ndarray:
    if len(a) >= n:
        return a[:n]
    return np.pad(a, (0, n - len(a)), mode="edge")


def analyse(y: np.ndarray, sr: int, register: str = "auto") -> Analysis:
    if register in PROFILES:
        return analyse_profile(y, sr, PROFILES[register])
    if register != "auto":
        raise ValueError(f"unknown register {register!r}")
    a = analyse_profile(y, sr, VOICE)
    b = analyse_profile(y, sr, HIGH)
    # the high profile must win clearly: on a harmonic voice it locks onto overtones
    return b if b.score > 1.5 * a.score else a
