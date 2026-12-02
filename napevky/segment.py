"""From frame-level tracks to sound events: syllables, notes, glides, knocks.

The unit Janacek wrote down was the syllable.  Without the text we find
syllables the way a phonetician's script does - loudness peaks separated by
valleys inside stretches of voicing - and then describe the pitch movement
inside each one as a short chain of plateaus and glides.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import find_peaks, medfilt

from .analysis import Analysis


@dataclass
class Event:
    onset: float
    offset: float
    pitch: float | None        # MIDI float; None = unpitched
    loud: float                # dB
    group: int                 # syllable / gesture id: notes sharing it are slurred
    gliss: bool = False        # audible slide into the next event of the same group
    grace: bool = False        # ornamental: takes no time of its own
    centroid: float = 60.0     # brightness, MIDI scale (places unpitched noteheads)
    pitch_end: float | None = None
    stability: float = 0.0     # st, spread of pitch inside the event

    @property
    def dur(self) -> float:
        return self.offset - self.onset


@dataclass
class Piece:
    i0: int
    i1: int       # exclusive
    s0: float
    s1: float
    glide: bool


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    if not mask.any():
        return []
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def voiced_runs(a: Analysis) -> list[tuple[int, int]]:
    """Stretches of continuous pitch, split at leaps."""
    p = a.profile
    hop = a.hop_s
    pitch = a.pitch.copy()
    voiced = ~np.isnan(pitch)
    # bridge very short dropouts when the pitch carries straight through
    gaps = _runs(~voiced)
    max_gap = int(round(p.bridge_s / hop))
    for g0, g1 in gaps:
        if g0 == 0 or g1 == len(pitch) or g1 - g0 > max_gap:
            continue
        if abs(pitch[g1] - pitch[g0 - 1]) < 1.0:
            pitch[g0:g1] = np.linspace(pitch[g0 - 1], pitch[g1], g1 - g0 + 2)[1:-1]
    a.pitch = pitch
    voiced = ~np.isnan(pitch)
    out = []
    min_len = max(2, int(round(p.min_note_s / hop)))
    for r0, r1 in _runs(voiced):
        seg = pitch[r0:r1]
        cuts = np.flatnonzero(np.abs(np.diff(seg)) > p.jump_st) + 1
        bounds = [0, *cuts.tolist(), r1 - r0]
        for b0, b1 in zip(bounds[:-1], bounds[1:]):
            if b1 - b0 >= min_len:
                out.append((r0 + b0, r0 + b1))
    return out


def split_syllables(a: Analysis, r0: int, r1: int) -> list[tuple[int, int]]:
    """Cut a voiced run at loudness valleys.

    A sonorant consonant between two vowels (e-le-ven) barely dips in the full
    voice band but darkens the spectrum: the vowel band drops by much more.
    Such a valley counts too; one where both bands fall alike is just a
    sound getting softer and stays under the full-band rule.
    """
    p = a.profile
    min_len = max(2, int(round(p.min_note_s / a.hop_s)))
    n = r1 - r0
    if n < 2 * min_len:
        return [(r0, r1)]
    full = -a.loud_smooth[r0:r1]
    fv, fprops = find_peaks(full, prominence=0.0)
    fprom = fprops["prominences"]
    cuts = [int(v) for v, pr in zip(fv, fprom) if pr >= p.dip_db]
    if a.loud_vowel is not None:
        vv, vprops = find_peaks(-a.loud_vowel[r0:r1], prominence=p.dip_db, distance=min_len)
        for v, pr in zip(vv, vprops["prominences"]):
            near = np.abs(fv - v) <= min_len // 2
            full_drop = float(fprom[near].max()) if near.any() else 0.0
            if pr - full_drop >= p.dip_db:
                cuts.append(int(v))
    merged: list[int] = []
    for v in sorted(c for c in cuts if min_len <= c <= n - min_len):
        if merged and v - merged[-1] < min_len:
            continue    # the same valley seen twice
        merged.append(v)
    bands = [a.loud_smooth[r0:r1]] + ([a.loud_vowel[r0:r1]] if a.loud_vowel is not None else [])
    bounds = _drop_slopes(bands, [0, *merged, n])
    return [(r0 + b0, r0 + b1) for b0, b1 in zip(bounds[:-1], bounds[1:])]


def _drop_slopes(bands: list[np.ndarray], bounds: list[int]) -> list[int]:
    """A stretch whose loudness peaks at the same edge in every band has no vowel
    of its own: it is the slope of its neighbour (cuts found in different bands)."""
    changed = True
    while changed and len(bounds) > 2:
        changed = False
        for k in range(len(bounds) - 1):
            b0, b1 = bounds[k], bounds[k + 1]
            edge = max(2, (b1 - b0) // 6)
            peaks = [b0 + int(np.argmax(L[b0:b1])) for L in bands]
            if all(j - b0 < edge for j in peaks) and k > 0:
                del bounds[k]          # falling away from the cut before: join the left
            elif all(b1 - 1 - j < edge for j in peaks) and k + 1 < len(bounds) - 1:
                del bounds[k + 1]      # rising into the cut after: join the right
            else:
                continue
            changed = True
            break
    return bounds


def fit_pieces(t: np.ndarray, s: np.ndarray, min_len: int, sigma: float = 0.3,
               lam: float = 0.30, lam_lin: float = 0.15) -> list[Piece]:
    """Optimal piecewise constant/linear description of a pitch contour (DP)."""
    n = len(s)
    if n < 2 * min_len:
        return [_one_piece(t, s, 0, n, sigma, lam_lin)]
    step = max(1, n // 400)
    if step > 1:
        idx = np.arange(0, n, step)
        pcs = fit_pieces(t[idx], s[idx], max(2, min_len // step), sigma, lam, lam_lin)
        return [Piece(pc.i0 * step, min(n, pc.i1 * step) if k < len(pcs) - 1 else n, pc.s0, pc.s1, pc.glide)
                for k, pc in enumerate(pcs)]
    dt = float(np.median(np.diff(t))) if n > 1 else 1.0
    x = t - t[0]
    c1 = np.concatenate([[0.0], np.cumsum(np.ones(n))])
    cx = np.concatenate([[0.0], np.cumsum(x)])
    cs = np.concatenate([[0.0], np.cumsum(s)])
    cxx = np.concatenate([[0.0], np.cumsum(x * x)])
    cxs = np.concatenate([[0.0], np.cumsum(x * s)])
    css = np.concatenate([[0.0], np.cumsum(s * s)])
    best = np.full(n + 1, np.inf)
    best[0] = 0.0
    prev = np.zeros(n + 1, dtype=int)
    kind = np.zeros(n + 1, dtype=bool)
    scale = dt / sigma ** 2
    for j in range(min_len, n + 1):
        i = np.arange(0, j - min_len + 1)
        N = c1[j] - c1[i]
        Sx, Ss = cx[j] - cx[i], cs[j] - cs[i]
        Sxx, Sxs, Sss = cxx[j] - cxx[i], cxs[j] - cxs[i], css[j] - css[i]
        sse_c = np.maximum(Sss - Ss * Ss / N, 0.0)
        den = Sxx - Sx * Sx / N
        num = Sxs - Sx * Ss / N
        sse_l = np.maximum(sse_c - np.where(den > 1e-12, num * num / np.where(den > 1e-12, den, 1.0), 0.0), 0.0)
        cc = best[i] + sse_c * scale + lam
        cl = best[i] + sse_l * scale + lam + lam_lin
        use_l = cl < cc
        c = np.where(use_l, cl, cc)
        k = int(np.argmin(c))
        best[j], prev[j], kind[j] = c[k], i[k], use_l[k]
    if not np.isfinite(best[n]):
        return [_one_piece(t, s, 0, n, sigma, lam_lin)]
    pieces = []
    j = n
    while j > 0:
        i = prev[j]
        pieces.append(_make_piece(t, s, i, j, bool(kind[j])))
        j = i
    return pieces[::-1]


def _make_piece(t, s, i, j, linear) -> Piece:
    seg = s[i:j]
    if linear and j - i >= 3:
        x = t[i:j] - t[i]
        b, c = np.polyfit(x, seg, 1)
        return Piece(i, j, float(c), float(c + b * x[-1]), True)
    m = float(np.mean(seg))
    return Piece(i, j, m, m, False)


def _one_piece(t, s, i, j, sigma, lam_lin) -> Piece:
    seg = s[i:j]
    if j - i >= 4:
        x = t[i:j] - t[i]
        b, c = np.polyfit(x, seg, 1)
        res_l = float(np.sum((seg - (c + b * x)) ** 2))
        res_c = float(np.sum((seg - seg.mean()) ** 2))
        dt = float(np.median(np.diff(t)))
        if (res_c - res_l) * dt / sigma ** 2 > lam_lin:
            return Piece(i, j, float(c), float(c + b * x[-1]), True)
    m = float(np.mean(seg))
    return Piece(i, j, m, m, False)


def _staircases(pieces: list[Piece], hop: float, max_shelf_s: float) -> list[Piece]:
    """Inside one unbroken sound, a run of small steps in one direction is a slide.

    Nothing re-articulates between the steps, so writing them out would turn a
    meow or a sigh into a chromatic scale.
    """
    out: list[Piece] = []
    i, k = 0, len(pieces)
    while i < k:
        j = i
        sign = 0.0
        while j + 1 < k:
            a, b = pieces[j], pieces[j + 1]
            if any((not x.glide) and (x.i1 - x.i0) * hop >= max_shelf_s for x in (a, b)):
                break
            if abs(b.s0 - a.s1) > 1.3:
                break
            moves = [a.s1 - a.s0, b.s0 - a.s1, b.s1 - b.s0]
            if any(m * sign < -0.3 * abs(sign) for m in moves if sign):
                break
            total = b.s1 - pieces[i].s0
            if sign == 0.0:
                if any(m1 * m2 < -0.09 for m1 in moves for m2 in moves):
                    break
                sign = np.sign(total) if abs(total) > 0.3 else 0.0
            elif total * sign <= 0:
                break
            j += 1
        if j - i >= 2 and abs(pieces[j].s1 - pieces[i].s0) >= 2.0:
            out.append(Piece(pieces[i].i0, pieces[j].i1, pieces[i].s0, pieces[j].s1, True))
        else:
            j = i
            out.append(pieces[i])
        i = j + 1
    return out


def _simplify(pieces: list[Piece], hop: float, min_plateau_s: float, max_shelf_s: float) -> list[Piece]:
    """A brief shelf on the way from one pitch to another is part of the slide, not a note."""
    k = len(pieces)
    for q in range(1, k - 1):
        pc = pieces[q]
        if pc.glide or (pc.i1 - pc.i0) * hop >= min_plateau_s:
            continue
        before, after = pieces[q - 1].s1, pieces[q + 1].s0
        lo, hi = min(before, after), max(before, after)
        if hi - lo >= 1.0 and lo - 0.3 <= pc.s0 <= hi + 0.3:
            pieces[q] = Piece(pc.i0, pc.i1, before, after, True)
    # the scoop into a long note and the droop out of it belong to the note
    edge_s = 2.2 * min_plateau_s
    if len(pieces) >= 2:
        a, b = pieces[0], pieces[1]
        if not a.glide and not b.glide and (a.i1 - a.i0) * hop < edge_s \
                and abs(a.s0 - b.s0) <= 1.5 and (b.i1 - b.i0) >= 2.5 * (a.i1 - a.i0):
            pieces = [Piece(a.i0, b.i1, b.s0, b.s1, False)] + pieces[2:]
    if len(pieces) >= 2:
        a, b = pieces[-2], pieces[-1]
        if not a.glide and not b.glide and (b.i1 - b.i0) * hop < edge_s \
                and abs(a.s0 - b.s0) <= 1.5 and (a.i1 - a.i0) >= 2.5 * (b.i1 - b.i0):
            pieces = pieces[:-2] + [Piece(a.i0, b.i1, a.s0, a.s1, False)]
    k = len(pieces)
    # a shelf too short to be a note at the very start or end of the syllable
    if k >= 2 and not pieces[0].glide and (pieces[0].i1 - pieces[0].i0) * hop < min_plateau_s:
        pieces[0] = Piece(pieces[0].i0, pieces[0].i1, pieces[0].s0, pieces[1].s0, True)
    if k >= 2 and not pieces[-1].glide and (pieces[-1].i1 - pieces[-1].i0) * hop < min_plateau_s:
        last, before = pieces[-1], pieces[-2]
        if abs(last.s0 - before.s1) < 2.0 and not before.glide:
            pieces = pieces[:-2] + [Piece(before.i0, last.i1, before.s0, before.s1, False)]
    pieces = _staircases(pieces, hop, max_shelf_s)
    out: list[Piece] = []
    for pc in pieces:
        if out and out[-1].glide and pc.glide and (out[-1].s1 - out[-1].s0) * (pc.s1 - pc.s0) > 0:
            out[-1] = Piece(out[-1].i0, pc.i1, out[-1].s0, pc.s1, True)
        else:
            out.append(pc)
    return out


def _audible_glide(delta_st: float, dur_s: float, min_st: float) -> bool:
    """'t Hart's glissando threshold (0.16/T^2 st/s), with a floor in semitones."""
    return abs(delta_st) >= max(min_st, 2.0 * 0.16 / max(dur_s, 1e-3))


def _nucleus(a: Analysis, i0: int, i1: int) -> tuple[int, int]:
    """The loud core of a syllable, where its pitch is heard (Mertens' Prosogram).

    The pitch of a fading tail or of the onset before the vowel is at full
    strength is barely perceived; it should not become a note of its own.
    """
    left_db, right_db = a.profile.nucleus_db
    L = a.loud_smooth[i0:i1]
    k = int(np.argmax(L))
    lo, hi = k, k + 1
    while lo > 0 and L[lo - 1] >= L[k] - left_db:
        lo -= 1
    while hi < len(L) and L[hi] >= L[k] - right_db:
        hi += 1
    # an edge that lasts long enough to be a note of its own (a held, fading
    # note at the end of a melisma) is heard as such
    long_edge = int(round(0.12 / a.hop_s))
    if lo >= long_edge:
        lo = 0
    if len(L) - hi >= long_edge:
        hi = len(L)
    return i0 + lo, i0 + hi


def syllable_events(a: Analysis, i0: int, i1: int, group: int) -> list[Event]:
    """Describe one syllable as one or more notes, timed over the whole syllable."""
    if a.profile.nucleus_db is None:
        return _contour_events(a, i0, i1, group)
    n0, n1 = _nucleus(a, i0, i1)
    if (n1 - n0) * a.hop_s < a.profile.min_note_s:
        n0, n1 = i0, i1
    events = _absorb_crumbs(_contour_events(a, n0, n1, group), 1.4 * a.profile.min_note_s)
    if events:
        t0, t1 = float(a.times[i0]), float(a.times[i0] + (i1 - i0) * a.hop_s)
        for e in events:
            if e.onset <= events[0].onset + 1e-9:
                e.onset = t0
        events[-1].offset = max(events[-1].offset, t1)
    return events


def _absorb_crumbs(events: list[Event], min_heard: float) -> list[Event]:
    """A pitch held too briefly inside a syllable to be heard as a tone of its
    own belongs to its neighbour (the one nearer in pitch)."""
    events = list(events)
    while len(events) > 1:
        cands = [k for k, e in enumerate(events) if not e.grace and e.dur < min_heard]
        if not cands:
            break
        k = min(cands, key=lambda q: events[q].dur)
        e = events[k]
        nbrs = [q for q in (k - 1, k + 1) if 0 <= q < len(events) and not events[q].grace]
        if not nbrs:
            break
        q = min(nbrs, key=lambda q: abs(events[q].pitch - e.pitch))
        keep = events[q]
        keep.onset, keep.offset = min(keep.onset, e.onset), max(keep.offset, e.offset)
        if q < k:
            keep.gliss = e.gliss
        del events[k]
    return events


def _contour_events(a: Analysis, i0: int, i1: int, group: int) -> list[Event]:
    """Describe the pitch contour of frames i0..i1 as one or more notes."""
    p = a.profile
    hop = a.hop_s
    t = a.times[i0:i1]
    s = a.pitch[i0:i1].copy()
    if len(s) >= 5:
        s = medfilt(s, 5 if len(s) >= 5 else 3)
    min_len = max(2, int(round(p.min_piece_s / hop)))
    pieces = fit_pieces(t, s, min_len)
    for pc in pieces:
        dur = (pc.i1 - pc.i0) * hop
        if pc.glide and not _audible_glide(pc.s1 - pc.s0, dur, p.glide_min_st):
            # a drifting plateau: hearers weight the later part of a vowel more
            seg = s[pc.i0:pc.i1]
            w = np.linspace(0.6, 1.4, len(seg))
            m = float(np.sum(seg * w) / np.sum(w))
            pc.s0 = pc.s1 = m
            pc.glide = False

    pieces = _simplify(pieces, hop, 1.4 * p.min_note_s, 4.0 * p.min_piece_s)

    def ev(j0: int, j1: int, pitch: float, pitch_end: float | None = None) -> Event:
        j0, j1 = int(j0), int(max(j1, j0 + 1))
        seg = a.loud[i0 + j0 : i0 + j1]
        return Event(
            onset=float(a.times[i0] + j0 * hop), offset=float(a.times[i0] + j1 * hop),
            pitch=float(pitch), loud=float(np.percentile(seg, 80)), group=group,
            centroid=float(np.median(a.centroid[i0 + j0 : i0 + j1])),
            pitch_end=pitch_end, stability=float(np.std(s[j0:j1])) if j1 - j0 > 1 else 0.0,
        )

    edge = max(1, int(round(0.012 / hop)))

    def at(j: int) -> float:
        """The contour's own value around frame j (fitted lines overshoot at turning points)."""
        lo, hi = max(0, j - edge), min(len(s), j + edge + 1)
        return float(np.median(s[lo:hi]))

    events: list[Event] = []
    k = len(pieces)
    grace_max = 0.09 if p.name == "voice" else 0.02
    gliss_min = 0.06 if p.name == "voice" else 0.012
    for q, pc in enumerate(pieces):
        prev_flat = q > 0 and not pieces[q - 1].glide
        next_flat = q < k - 1 and not pieces[q + 1].glide
        mid = (pc.i0 + pc.i1) // 2
        dur = (pc.i1 - pc.i0) * hop
        if not pc.glide:
            j0 = pc.i0
            j1 = pc.i1
            if q > 0 and pieces[q - 1].glide:
                j0 = (pieces[q - 1].i0 + pieces[q - 1].i1) // 2
            if q < k - 1 and pieces[q + 1].glide:
                nxt = pieces[q + 1]
                j1 = (nxt.i0 + nxt.i1) // 2
            events.append(ev(j0, j1, pc.s0))
            continue
        loud_slide = dur >= gliss_min and abs(pc.s1 - pc.s0) >= 2.0
        # a glide joins two vertices; write whichever ends are not plateaus
        if not prev_flat:
            if q == 0 or not pieces[q - 1].glide:
                # nothing before: the glide's start is a vertex of its own
                if next_flat and dur <= grace_max:
                    if abs(pc.s1 - pc.s0) >= 2.0:
                        g = ev(pc.i0, mid, at(pc.i0))
                        g.grace = True
                        events.append(g)
                    # the main note should sound from the start of the scoop
                    pieces[q + 1] = Piece(pc.i0, pieces[q + 1].i1, pieces[q + 1].s0, pieces[q + 1].s1, False)
                    pieces[q] = Piece(pc.i0, pc.i0, pc.s0, pc.s1, True)
                    continue
                events.append(ev(pc.i0, mid, at(pc.i0)))
            # (if the previous piece was a glide, the shared vertex was written by it)
        if events:
            events[-1].gliss = events[-1].gliss or loud_slide
        if not next_flat:
            if q < k - 1 and pieces[q + 1].glide:
                nxt = pieces[q + 1]
                events.append(ev(mid, (nxt.i0 + nxt.i1) // 2, at(pc.i1)))
            else:
                events.append(ev(mid, pc.i1, at(pc.i1 - 1)))
    return events


def unpitched_events(a: Analysis, taken: list[tuple[float, float]], group0: int) -> list[Event]:
    """Knocks, claps, bursts: onset-strength peaks outside the pitched events."""
    hop = a.hop_s
    flux = a.flux
    if flux.max() <= 0:
        return []
    k = max(1, int(round(0.012 / hop)))
    fl = np.convolve(flux, np.ones(k) / k, mode="same")
    base = np.median(fl)
    spread = np.median(np.abs(fl - base)) + 1e-9
    min_dist = max(1, int(round(0.07 / hop)))
    peaks, _ = find_peaks(fl, height=base + 6 * spread, prominence=4 * spread, distance=min_dist)
    peak_loud = float(np.percentile(a.loud, 99.5))
    out: list[Event] = []
    g = group0
    look = max(1, int(round(0.05 / hop)))
    for pk in peaks:
        t = a.times[pk]
        seg = a.loud[pk : pk + look]
        lmax = float(seg.max())
        if lmax < max(a.gate_db + 6.0, peak_loud - 30.0):
            continue
        if any(t0 - 0.12 <= t <= t1 + 0.08 for t0, t1 in taken):
            continue
        # decay to 12 dB below its peak, or the next peak
        j = pk + int(np.argmax(seg))
        end = j
        limit = min(len(a.loud), j + int(round(0.6 / hop)))
        while end < limit and a.loud[end] > lmax - 12.0:
            end += 1
        out.append(Event(onset=float(t), offset=float(a.times[min(end, len(a.times) - 1)]) + hop,
                         pitch=None, loud=lmax, group=g,
                         centroid=float(np.median(a.centroid[pk : pk + look]))))
        g += 1
    for e, nxt in zip(out[:-1], out[1:]):
        e.offset = min(e.offset, nxt.onset)
    return out


def segment(a: Analysis) -> list[Event]:
    from .gestures import pulse_trains

    high = a.profile.name == "high"
    events: list[Event] = []
    group = 0
    for r0, r1 in voiced_runs(a):
        run_group = group
        for s0, s1 in split_syllables(a, r0, r1):
            evs = syllable_events(a, s0, s1, group)
            if high:
                # a bird's element is one unbroken trace: its loudness ripples are
                # not articulations, so the whole trace is one slurred gesture
                for e in evs:
                    e.group = run_group
            events.extend(evs)
            group += 1
    events = _tidy(events, a)
    if high:
        events = _merge_flutter(events, a)
    events = _drop_tails(events, a)
    events = _slides(events, a)
    events = _rough_calls(events, a)
    pitched = [e for e in events if e.pitch is not None]
    rough = [e for e in events if e.pitch is None]
    pitched_time = sum(e.dur for e in pitched)
    # a rough call owns its own attack, not every attack that follows inside its span
    taken = [(e.onset, e.offset) for e in pitched] + [(e.onset, e.onset + 0.03) for e in rough]
    group = max([e.group for e in events], default=-1) + 1
    perc = unpitched_events(a, taken, group)
    for r in rough:
        later = [p.onset for p in perc if r.onset + 0.03 < p.onset < r.offset]
        if later:
            r.offset = min(later)
    perc_time = sum(e.dur for e in perc)
    # consonant bursts in speech are not percussion: keep unpitched events only
    # when they are isolated from the voice or dominate the recording
    if perc and pitched_time > 0 and perc_time < 0.5 * pitched_time:
        ptaken = [(e.onset, e.offset) for e in pitched]
        perc = [e for e in perc if all(e.onset < t0 - 0.25 or e.onset > t1 + 0.25 for t0, t1 in ptaken)]
    events.extend(perc)
    if a.profile.nucleus_db is not None:
        events.extend(toneless_syllables(a, events, group + len(perc)))
    events.sort(key=lambda e: (e.onset, not e.grace))
    events = pulse_trains(a, events)
    events.sort(key=lambda e: (e.onset, not e.grace))
    return events


def toneless_syllables(a: Analysis, events: list[Event], group0: int) -> list[Event]:
    """Syllables inside an utterance whose voice is too rough or creaky to give a
    pitch (a creaky "o'clock" at the end of a statement).  They still take their
    place in the rhythm, written without a definite pitch.
    """
    p = a.profile
    pitched = [e for e in events if e.pitch is not None]
    if len(pitched) < 2:
        return []
    hop = a.hop_s
    L = a.loud_smooth
    peak_loud = float(np.percentile(a.loud, 99.5))
    min_len = max(2, int(round(p.min_note_s / hop)))
    peaks, props = find_peaks(L, prominence=p.dip_db, height=max(a.gate_db + 10.0, peak_loud - 20.0),
                              distance=min_len)
    first, last = min(e.onset for e in pitched), max(e.offset for e in pitched)
    out: list[Event] = []
    for k, lb, rb in zip(peaks, props["left_bases"], props["right_bases"]):
        t = float(a.times[k])
        if not first - 0.3 <= t <= last + 0.5:
            continue        # outside the utterance
        if any(e.onset - 0.03 <= t <= e.offset + 0.03 for e in events):
            continue
        # a vowel lasts; a burst or a click does not
        n0, n1 = _nucleus(a, int(lb), int(rb) + 1)
        if (n1 - n0) * hop < p.min_note_s:
            continue
        # the syllable reaches from valley to valley, but never into a neighbour
        t0 = max([float(a.times[lb])] + [e.offset for e in events if e.offset <= t])
        t1 = min([float(a.times[rb])] + [e.onset for e in events if e.onset >= t])
        if t1 - t0 < p.min_note_s:
            continue
        out.append(Event(onset=t0, offset=t1, pitch=None, loud=float(L[k]), group=group0 + len(out),
                         centroid=float(np.median(a.centroid[n0:n1]))))
    return out


def _frames(a: Analysis, t0: float, t1: float) -> tuple[int, int]:
    n = len(a.times)
    i0 = int(np.clip(round(t0 / a.hop_s), 0, n - 1))
    i1 = int(np.clip(round(t1 / a.hop_s), i0 + 1, n))
    return i0, i1


def _line(a: Analysis, e: Event, core: float = 1.0) -> tuple[float, float] | None:
    """Least-squares line through the pitch inside an event: (slope st/s, rms
    residual st), or None if too few frames.

    ``core`` < 1 measures only the middle of the event, away from the
    transitions into its neighbours.
    """
    trim = 0.5 * (1.0 - core) * e.dur
    i0, i1 = _frames(a, e.onset + trim, e.offset - trim)
    s = a.pitch[i0:i1]
    ok = ~np.isnan(s)
    if ok.sum() < 4:
        return None
    t = a.times[i0:i1][ok]
    if t[-1] - t[0] <= 0:
        return None
    x = t - t[0]
    y = s[ok]
    if len(y) >= 5:
        y = medfilt(y, 5)   # frame jitter is not structure
    b, c = np.polyfit(x, y, 1)
    return float(b), float(np.sqrt(np.mean((y - (c + b * x)) ** 2)))


def _slope(a: Analysis, e: Event, core: float = 1.0) -> float | None:
    ln = _line(a, e, core)
    return None if ln is None else ln[0]


def _contiguous(e: Event, f: Event, a: Analysis) -> bool:
    return f.onset - e.offset <= max(2.5 * a.hop_s, 0.006)


def _drop_tails(events: list[Event], a: Analysis) -> list[Event]:
    """A faint short fragment just after a much louder sound at the same pitch
    is its decay or echo (and forward-masked besides), not a new note."""
    out: list[Event] = []
    for e in events:
        if e.pitch is not None and not e.grace and e.dur < 0.12:
            src = [x for x in out if x.pitch is not None and 0.0 <= e.onset - x.offset <= 0.25
                   and abs(x.pitch - e.pitch) <= 2.0 and x.loud - e.loud >= 20.0]
            if src:
                # ... unless it is the start of a new sound swelling up out of the decay
                x = max(src, key=lambda q: q.offset)
                j0, _ = _frames(a, x.offset, x.offset + a.hop_s)
                i0, i1 = _frames(a, e.onset, e.offset + 0.05)
                if float(a.loud_smooth[i0:i1].max()) <= float(a.loud_smooth[j0]) + 3.0:
                    continue
        out.append(e)
    return out


def _merge_flutter(events: list[Event], a: Analysis) -> list[Event]:
    """Semitone wobbles inside one bird note are timbre, not melody.

    Above about 4-5 kHz, and for elements of a few tens of milliseconds, the
    ear no longer hears small intervals as melodic steps (pitch chroma fades
    out at the top of the musical range and short-tone pitch discrimination
    is coarse), so neighbouring notes of one unbroken trace that differ by
    less than this are written as one note.
    """
    def limit(p: float, q: float) -> float:
        return 1.6 if 440.0 * 2 ** ((max(p, q) - 69) / 12) < 4000 else 2.1

    # a flick of less than that before a note is not an ornament either
    events = [e for i, e in enumerate(events)
              if not (e.grace and i + 1 < len(events) and events[i + 1].pitch is not None
                      and e.pitch is not None and events[i + 1].group == e.group
                      and abs(events[i + 1].pitch - e.pitch) < limit(e.pitch, events[i + 1].pitch))]
    out: list[Event] = []
    for e in events:
        if out and e.pitch is not None and out[-1].pitch is not None and not e.grace and not out[-1].grace \
                and out[-1].group == e.group and _contiguous(out[-1], e, a):
            prev = out[-1]
            if abs(prev.pitch - e.pitch) < limit(prev.pitch, e.pitch) and not prev.gliss:
                w0, w1 = prev.dur, e.dur
                prev.pitch = (prev.pitch * w0 + e.pitch * w1) / (w0 + w1)
                prev.stability = max(prev.stability, e.stability, abs(prev.pitch - e.pitch) / 2)
                prev.offset = e.offset
                prev.loud = max(prev.loud, e.loud)
                prev.gliss = e.gliss
                continue
        out.append(e)
    return out


def _slides(events: list[Event], a: Analysis) -> list[Event]:
    """Notes that only cut a continuous glide into steps become one glissando.

    Inside an unbroken sound (no gap between the notes), a monotone chain of
    notes whose inner members are themselves moving - not plateaus - is a
    slide: a meow falling, a siren rising, a howl sinking.  It is written as
    its first note with a glissando line to its last.  Chains of steady
    plateaus (a sung scale) are left alone.
    """
    n = len(events)
    out: list[Event] = []
    relabel: dict[int, int] = {}
    i = 0

    def usable(e: Event) -> bool:
        return e.pitch is not None and not e.grace

    while i < n:
        e = events[i]
        if not usable(e):
            out.append(e)
            i += 1
            continue
        # longest monotone, contiguous chain starting here
        j = i
        d = 0.0
        while j + 1 < n and usable(events[j + 1]) and _contiguous(events[j], events[j + 1], a):
            step = events[j + 1].pitch - events[j].pitch
            if abs(step) < 0.25 or abs(step) > 12.0:
                break
            if d == 0.0:
                d = float(np.sign(step))
            elif step * d < 0:
                break
            j += 1
        # inner members must slide along with the chain; cut at the first plateau
        # (cutting shortens the chain, so its pace is re-measured each time)
        cut = True
        while cut and j > i + 1:
            cut = False
            rate = abs(events[j].pitch - e.pitch) / max(events[j].onset - e.onset, 1e-3)
            for m in range(i + 1, j):
                # moving at the chain's pace, and smoothly: a run of little
                # steps inside one note is a staircase (a melisma), not a slide
                ln = _line(a, events[m], core=0.6)
                travel = 0.0 if ln is None else abs(ln[0]) * 0.6 * events[m].dur
                if ln is None or ln[0] * d < 0.5 * rate or ln[1] > max(0.3, 0.12 * travel):
                    j, cut = m, True
                    break
        total = abs(events[j].pitch - e.pitch) if j > i else 0.0
        first_slides = False
        if j == i + 1:
            # two notes: the first must itself be travelling towards the second
            sl = _slope(a, e, core=0.6)
            span = events[j].onset - e.onset
            first_slides = sl is not None and sl * d >= 0.7 * total / max(span, 1e-3)
        if (j - i >= 2 and total >= 2.0) or (j == i + 1 and total >= 1.5 and first_slides):
            last = events[j]
            head = e
            head.offset = last.onset
            head.gliss = True
            head.stability = 0.0
            for m in range(i + 1, j):
                head.loud = max(head.loud, events[m].loud)
            if last.group != head.group:
                relabel[last.group] = head.group
            out.append(head)
            i = j
            continue
        out.append(e)
        i += 1
    if relabel:
        def root(g: int) -> int:
            while g in relabel:
                g = relabel[g]
            return g
        for e in out:
            e.group = root(e.group)
    return out


def _rough_calls(events: list[Event], a: Analysis) -> list[Event]:
    """Harsh calls whose periodicity is only a glimmer are noise with a colour.

    A caw or a rasp may give the pitch tracker a few periodic frames, enough to
    produce notes, while most of the call is broadband noise.  When the
    voiced frames are only a small part of the sounding call around them, the
    honest notation is one unpitched (x) note for the whole call, placed by its
    approximate pitch (kept in ``rough_pitch``).
    """
    if not events:
        return events
    hop = a.hop_s
    L = a.loud_smooth
    n = len(L)
    voiced = ~np.isnan(a.pitch)
    out: list[Event] = []
    i = 0
    while i < len(events):
        e = events[i]
        if e.pitch is None:
            out.append(e)
            i += 1
            continue
        j = i
        while j + 1 < len(events) and events[j + 1].pitch is not None \
                and events[j + 1].onset - events[j].offset < 0.05:
            j += 1
        cl = events[i : j + 1]
        c0, c1 = _frames(a, cl[0].onset, cl[-1].offset)
        peak = float(L[c0:c1].max())
        floor = max(a.gate_db, peak - 15.0)
        # the call around the notes: where its loudness holds up, but no further
        # than a call's length - a ringing or noisy background is not the call
        reach = int(round((0.1 + 2.0 * (cl[-1].offset - cl[0].onset)) / hop))
        b0, b1 = c0, c1
        while b0 > max(0, c0 - reach) and L[b0 - 1] > floor:
            b0 -= 1
        while b1 < min(n, c1 + reach) and L[b1] > floor:
            b1 += 1
        frac = float(voiced[b0:b1].mean())
        # a call rises out of and falls back into something quieter; a sound that
        # never does (ringing bells, a noisy background) is not one call
        bounded = (b0 == 0 or L[b0 - 1] <= floor) and (b1 >= n or L[b1] <= floor)
        # even its "voiced" frames are only weakly periodic (a clean note
        # followed by breath or noise keeps its pitch)
        vv = voiced[b0:b1]
        weak = not vv.any() or float(np.mean(a.voiced_prob[b0:b1][vv])) < 0.72
        if bounded and weak and (b1 - b0) * hop >= 0.10 and frac < 0.3 and not any(x.gliss for x in cl):
            w = np.array([x.dur for x in cl])
            rp = float(np.average([x.pitch for x in cl], weights=w))
            r = Event(onset=float(a.times[b0]), offset=float(a.times[min(b1, n - 1)]), pitch=None,
                      loud=max(x.loud for x in cl), group=cl[0].group,
                      centroid=float(np.median(a.centroid[b0:b1])))
            r.rough_pitch = rp
            if out and out[-1].offset > r.onset:
                r.onset = max(r.onset, out[-1].offset)
            out.append(r)
        else:
            out.extend(cl)
        i = j + 1
    return out


def _tidy(events: list[Event], a: Analysis) -> list[Event]:
    """Merge same-pitch neighbours inside a syllable; drop crumbs."""
    p = a.profile
    out: list[Event] = []
    for e in events:
        if out and out[-1].group == e.group and not e.grace and not out[-1].grace \
                and round(out[-1].pitch) == round(e.pitch) and abs(out[-1].pitch - e.pitch) < 0.8:
            prev = out[-1]
            w0, w1 = prev.dur, e.dur
            prev.pitch = (prev.pitch * w0 + e.pitch * w1) / (w0 + w1)
            prev.offset = e.offset
            prev.loud = max(prev.loud, e.loud)
            prev.gliss = e.gliss
            continue
        out.append(e)
    # a lone grace note with nothing after it is just a short note
    for i, e in enumerate(out):
        if e.grace and (i + 1 >= len(out) or out[i + 1].group != e.group):
            e.grace = False
    groups: dict[int, float] = {}
    for e in out:
        groups[e.group] = groups.get(e.group, 0.0) + e.dur
    out = [e for e in out if groups[e.group] >= p.min_note_s]
    for i, e in enumerate(out):
        if e.gliss and (i + 1 >= len(out) or out[i + 1].group != e.group):
            e.gliss = False
    return out
