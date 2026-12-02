"""Rhythm: from event times in seconds to a tempo, a grid and a metre.

Time is counted in units of 1/24 beat so that binary (1/2, 1/4, 1/8) and
ternary (1/3, 1/6) subdivisions of a beat are all integers.  Each beat is
either binary or ternary, never both, which keeps the result writable.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .segment import Event

UNIT = 24
DIVS = np.array([1, 2, 4, 8, 3, 6])
DIV_COST = np.array([0.0, 0.35, 1.0, 2.6, 1.3, 2.6])
# in compound time the beat's own division is ternary: triplets are cheap, duplets dear
DIV_COST_COMPOUND = np.array([0.0, 1.3, 2.6, 2.6, 0.35, 1.0])
BINARY = (1, 2, 4, 8)
TERNARY = (3, 6)


@dataclass
class QNote:
    start: int
    dur: int
    ev: Event
    graces: list[Event] = field(default_factory=list)
    staccato: bool = False
    origin_s: float = 0.0      # when unit 0 falls, by the clock of this note's phrase
    # filled in later stages
    midi: int | None = None
    spelled: object = None
    artic: list[str] = field(default_factory=list)
    dynam: str | None = None
    hairpin: tuple[str, int] | None = None   # (form, index of the note where it ends)
    fermata: bool = False
    breath: bool = False

    @property
    def end(self) -> int:
        return self.start + self.dur


@dataclass
class Rhythm:
    beat_s: float
    origin_s: float                 # time of unit 0
    notes: list[QNote]
    divs: dict[int, int]            # beat index -> subdivision
    total: int                      # units
    compound: bool
    meter: tuple[int, int] | None   # (count, unit) or None for senza misura
    bar_beats: int
    pickup_beats: int
    err_rel: float                  # rms onset error / beat
    pulse_conf: float
    # a steadily changing pulse (accel./rit.): the grid lives in warped time, see TempoCurve
    curve: "TempoCurve | None" = None

    @property
    def bpm(self) -> float:
        return 60.0 / self.beat_s

    @property
    def tempo_change(self) -> str | None:
        if self.curve is None:
            return None
        return "accel." if self.curve.ratio > 1.0 else "rit."

    @property
    def bpm_end(self) -> float:
        """Tempo at the last attack (equal to ``bpm`` without a tempo change)."""
        return self.bpm * (self.curve.ratio if self.curve is not None else 1.0)

    def seconds(self, units: float, origin_s: float | None = None) -> float:
        """Clock time of a grid position (``origin_s``: the phrase's own unit 0)."""
        w = (self.origin_s if origin_s is None else origin_s) + units * self.beat_s / UNIT
        return float(self.curve.unwarp(w)) if self.curve is not None else float(w)


@dataclass(frozen=True)
class TempoCurve:
    """Clock time t <-> warped time w, in which a steadily changing pulse is steady.

    w advances at the local tempo relative to the opening tempo, so w is
    measured in seconds of the opening tempo; ``ratio`` is the tempo at the
    last attack over the tempo at the first.
    """
    ts: np.ndarray
    ws: np.ndarray
    ratio: float

    def warp(self, t):
        return np.interp(t, self.ts, self.ws)

    def unwarp(self, w):
        return np.interp(w, self.ws, self.ts)


def tempo_curve(onsets: np.ndarray) -> TempoCurve | None:
    """A steady accelerando or ritardando, or None.

    Only a near-isochronous series is read this way: the log inter-onset
    intervals must follow a smooth monotonic curve in time closely (a straight
    line or a gentle parabola), and the tempo must change by at least a third.
    Anything rhythmically varied is left to the ordinary grid.
    """
    if len(onsets) < 7:
        return None
    ioi = np.diff(onsets)
    if np.any(ioi <= 0.05):
        return None
    tm = onsets[:-1] + ioi / 2
    li = np.log(ioi)
    deg = 2 if len(ioi) >= 8 else 1
    coef = np.polyfit(tm, li, deg)
    resid = li - np.polyval(coef, tm)
    f0, f1 = np.polyval(coef, tm[0]), np.polyval(coef, tm[-1])
    change = float(f1 - f0)
    slope = np.polyval(np.polyder(coef), np.linspace(tm[0], tm[-1], 32))
    if (np.std(resid) > 0.12 or abs(change) < np.log(1.35) or np.std(resid) > 0.3 * abs(change)
            or np.any(slope * np.sign(change) < 0)):
        return None
    ts = np.linspace(onsets[0] - 30.0, onsets[-1] + 30.0, 6001)
    rate = np.exp(f0 - np.polyval(coef, np.clip(ts, tm[0], tm[-1])))   # tempo / opening tempo
    ws = np.concatenate([[0.0], np.cumsum((rate[1:] + rate[:-1]) / 2 * np.diff(ts))])
    ws += onsets[0] - np.interp(onsets[0], ts, ws)
    return TempoCurve(ts, ws, float(np.exp(f0 - f1)))


def salience(events: list[Event]) -> np.ndarray:
    """How strongly each event asks to sit on a beat: long, loud, high."""
    if not events:
        return np.zeros(0)
    loud = np.array([e.loud for e in events])
    dur = np.log(np.array([max(e.dur, 0.02) for e in events]))
    z = lambda x: (x - x.mean()) / (x.std() + 1e-6)
    return 0.6 * z(loud) + 0.6 * z(dur)


def _evaluate(x: np.ndarray, w: np.ndarray, sal: np.ndarray, T: float, sigma: float, allowed: np.ndarray,
              div_cost: np.ndarray = DIV_COST):
    b = np.floor(x + 1e-9).astype(int)
    fr = x - b
    nb = int(b.max()) + 2
    k = np.round(fr[:, None] * DIVS[None, :])
    err = (fr[:, None] - k / DIVS[None, :]) * T / sigma
    cost_on = w[:, None] * err ** 2
    beat_cost = np.zeros((nb, len(DIVS)))
    np.add.at(beat_cost, b, cost_on)
    occupied = np.zeros(nb, dtype=bool)
    occupied[b] = True
    beat_cost += np.where(occupied[:, None], div_cost[None, :], 0.0)
    beat_cost[:, ~allowed] = np.inf
    choice = beat_cost.argmin(axis=1)
    n = DIVS[choice][b]
    kk = np.round(fr * n)
    pos = b * UNIT + np.round(kk * UNIT / n).astype(int)
    cost = float(beat_cost[np.arange(nb), choice].sum())
    collisions = len(pos) - len(np.unique(pos))
    on_beat = pos % UNIT == 0
    # salient (long, loud) events off the beat cost; nothing is earned by pushing weak
    # events off it, which would favour any grid that skips notes
    cost += 4.0 * collisions + 0.6 * float(np.sum(np.maximum(sal[~on_beat], 0.0)))
    e_s = (x - pos / UNIT) * T
    return cost, pos, float(np.sqrt(np.sum(w * e_s ** 2) / np.sum(w)))


def _phrases(on: np.ndarray, off: np.ndarray, gap_s: float, ioi_ref: float) -> list[tuple[int, int]]:
    """Index ranges of events not separated by a real silence.

    A silence only breaks the phrase when it also stretches the pulse: the
    onset-to-onset time across it must be clearly longer than usual.  Short
    struck sounds (knocks, drums) leave long silences between regular attacks
    and those are rests inside one pulse, not breaths.
    """
    out, start = [], 0
    for i in range(1, len(on)):
        if on[i] - off[i - 1] >= gap_s and on[i] - on[i - 1] >= 1.6 * ioi_ref:
            out.append((start, i))
            start = i
    out.append((start, len(on)))
    return out


def quantise(events: list[Event], *, bpm: float | None = None, meter: str = "auto",
             fast: bool = False) -> Rhythm:
    main = [e for e in events if not e.grace]
    if not main:
        return Rhythm(0.6, 0.0, [], {}, 0, False, None, 2, 0, 0.0, 0.0)
    t_real = np.array([e.onset for e in main])
    # a steady accelerando or ritardando is written as steady values under "accel."/"rit.":
    # the grid is laid in time measured by the changing pulse itself
    curve = tempo_curve(t_real) if bpm is None else None
    W = (lambda x: curve.warp(x)) if curve is not None else (lambda x: np.asarray(x, dtype=float))
    t = W(t_real)
    sal = salience(main)
    w = np.clip(1.0 + 0.35 * sal, 0.4, 2.0)
    ioi_all = np.diff(t)
    ioi_all = ioi_all[ioi_all > 0.02]
    ioi = ioi_all[ioi_all < 1.0]
    m = float(np.median(ioi)) if len(ioi) else 0.4
    # read every inter-onset interval as the quarter, eighth, sixteenth or thirty-second
    # that puts the beat nearest a walking pace; the middle of those readings is the prior
    if len(ioi):
        k = np.array([1.0, 2.0, 4.0, 8.0])
        reads = ioi[:, None] * k[None, :]
        pick = np.abs(np.log2(reads / 0.67)).argmin(axis=1)
        T0 = float(np.median(reads[np.arange(len(ioi)), pick]))
    else:
        T0 = 0.67
    T0 = float(np.clip(T0, 0.33, 1.2))
    allowed = np.ones(len(DIVS), dtype=bool)
    if not fast and m > 0.11:
        allowed[[3, 5]] = False      # no 32nds or sextuplets for unhurried material
    sigma = 0.03
    tempi = np.array([60.0 / bpm]) if bpm else np.geomspace(0.3, 1.5, 113)
    phase_set = np.array([0, 3, 4, 6, 8, 9, 12, 15, 16, 18, 20, 21]) / UNIT
    # nobody keeps time through a breath: every phrase finds its own footing on the beat
    spans = _phrases(t, W(np.array([e.offset for e in main])), float(np.clip(4.0 * m, 0.3, 0.4)),
                     float(np.median(ioi_all)) if len(ioi_all) else m)
    # two readings compete, each with its own prior: simple time around T0, and compound
    # time whose dotted beat is half as long again (three of the quaver pulse, not two)
    forced_compound = meter.endswith("/8") and int(meter.split("/")[0]) % 3 == 0
    hypotheses = []
    if not forced_compound:
        hypotheses.append((T0, DIV_COST, False))
    if forced_compound or (meter in ("auto", "free") and not bpm):
        hypotheses.append((float(np.clip(1.5 * T0, 0.45, 1.5)), DIV_COST_COMPOUND, True))
    best = None
    for T_prior, div_cost, comp_h in hypotheses:
        for T in tempi:
            total = 0.6 * len(t) * (np.log2(T / T_prior) / 0.5) ** 2 if not bpm else 0.0
            if comp_h and not forced_compound:
                total += 1.0 + 0.1 * len(t)   # simple time is the plainer reading: compound must earn it
            parts = []
            sq = 0.0
            for a, b in spans:
                pbest = None
                for ph in phase_set:
                    x = (t[a:b] - t[a]) / T + ph
                    c, pos, err = _evaluate(x, w[a:b], sal[a:b], T, sigma, allowed, div_cost)
                    if ph:
                        # entering off the beat's own division is rare
                        u = round(ph * UNIT)
                        native = (u % 8 == 0) if comp_h else (u % 3 == 0)
                        c += 0.3 if native else 1.3
                    if pbest is None or c < pbest[0]:
                        pbest = (c, ph, pos, err)
                total += pbest[0]
                sq += pbest[3] ** 2 * float(np.sum(w[a:b]))
                parts.append(pbest)
            if best is None or total < best[0]:
                best = (total, T, parts, float(np.sqrt(sq / np.sum(w))))
    _, T, parts, err = best

    # --- lay the phrases end to end; the silences between them stretch to whole beats
    pos = np.zeros(len(main), dtype=int)
    origins = np.zeros(len(main))
    start_units, origin_prev = 0, None
    for (a, b), (_, ph, ppos, _) in zip(spans, parts):
        o = t[a] - ph * T                      # time of this phrase's own unit 0
        if origin_prev is not None:
            beats = (o - origin_prev[0]) / T + origin_prev[1] / UNIT
            start_units = int(round(beats)) * UNIT
            floor_units = int(np.ceil((pos[a - 1] + 1) / UNIT)) * UNIT
            start_units = max(start_units, floor_units)
        pos[a:b] = start_units + ppos
        origins[a:b] = o - start_units * T / UNIT   # time of global unit 0 as this phrase hears it
        origin_prev = (o, start_units)
    origin = float(origins[0])

    # --- collisions: earlier arrivals on a slot become grace notes ------------
    order = np.argsort(pos, kind="stable")
    slots: dict[int, list[int]] = {}
    for i in order:
        slots.setdefault(int(pos[i]), []).append(int(i))
    pending_graces: dict[int, list[Event]] = {}
    g_buf: list[Event] = []
    for e in events:
        if e.grace:
            g_buf.append(e)
        else:
            if g_buf:
                pending_graces[id(e)] = g_buf
                g_buf = []
    kept: list[tuple[int, Event, list[Event], float]] = []
    for p in sorted(slots):
        idx = slots[p]
        lead = max(idx, key=lambda i: (main[i].dur, main[i].loud))
        graces = []
        for i in idx:
            if i < lead:
                graces.extend(pending_graces.get(id(main[i]), []))
                graces.append(main[i])
            elif i > lead:
                main[lead].offset = max(main[lead].offset, main[i].offset)
        graces = graces + pending_graces.get(id(main[lead]), [])
        graces = [g for g in graces if g.pitch is not None] if main[lead].pitch is not None else []
        # an ornament on the pitch of its own main note says nothing
        if main[lead].pitch is not None:
            graces = [g for g in graces if round(g.pitch) != round(main[lead].pitch)]
        kept.append((p, main[lead], graces[-3:], float(origins[lead])))

    # --- beat subdivisions from the onsets -----------------------------------
    def family_div(beat_positions: list[int]) -> int:
        for n in (1, 2, 4, 8, 3, 6):
            step = UNIT // n
            if all(q % step == 0 for q in beat_positions):
                return n
        return 8

    onset_div: dict[int, int] = {}
    by_beat: dict[int, list[int]] = {}
    for p, *_ in kept:
        by_beat.setdefault(p // UNIT, []).append(p % UNIT)
    for bidx, ps in by_beat.items():
        onset_div[bidx] = family_div(ps)

    def snap_end(time_s: float, org: float) -> int:
        x = (float(W(time_s)) - org) / T
        bidx = int(np.floor(x + 1e-9))
        n = onset_div.get(bidx, 2)
        n = n if n in (4, 8, 3, 6) else 2
        return bidx * UNIT + int(round((x - bidx) * n)) * (UNIT // n)

    notes: list[QNote] = []
    rest_gap = max(0.14, 0.3 * T)
    for j, (p, e, graces, org) in enumerate(kept):
        nxt = kept[j + 1][0] if j + 1 < len(kept) else None
        nxt_t = kept[j + 1][1].onset if j + 1 < len(kept) else None
        n_here = onset_div.get(p // UNIT, 2)
        slot = UNIT // max(n_here, 2)
        end = max(snap_end(e.offset, org), p + slot)
        stacc = False
        if e.pitch is None:
            # struck, unpitched sounds do not sustain: percussion writes the time to the next
            # attack (no rests, no staccato) and lets a lone or last stroke fill its beat
            beat_end = (p // UNIT + 1) * UNIT
            if nxt is not None and nxt - p <= 2 * UNIT:
                end = nxt
            else:
                end = max(end, beat_end) if nxt is None else min(max(end, beat_end), nxt)
        elif nxt is not None:
            gap = nxt_t - e.offset
            if gap >= rest_gap and nxt - end >= 6 and end < nxt:
                pass
            else:
                end = nxt
                sounded = e.dur / max(nxt_t - e.onset, 1e-3)
                stacc = sounded < 0.5 and (nxt_t - e.onset) > 0.12 and not e.gliss
        notes.append(QNote(start=p, dur=end - p, ev=e, graces=graces, staccato=stacc, origin_s=org))

    total = int(np.ceil(notes[-1].end / UNIT)) * UNIT

    # --- final per-beat subdivisions including note ends ----------------------
    marks: dict[int, list[int]] = {}
    for q in notes:
        for u in (q.start, q.end):
            if u % UNIT:
                marks.setdefault(u // UNIT, []).append(u % UNIT)
    divs = {bidx: family_div(ps) for bidx, ps in marks.items()}

    tern = sum(1 for n in divs.values() if n in TERNARY)
    bina = sum(1 for n in divs.values() if n in BINARY and n > 1)
    # compound time only when the ternary division is the norm, not an occasional triplet
    n_on = len({q.start // UNIT for q in notes})
    compound = tern >= 2 and tern >= bina and tern >= 0.4 * n_on

    # --- metre ----------------------------------------------------------------
    n_beats = total // UNIT
    # share of attacks on the beat or its main division (half in simple, third in compound time)
    main_div = (0, 8, 16) if compound else (0, 12)
    simple_share = float(np.mean([(q.start % UNIT) in main_div for q in notes]))
    err_rel = err / T
    conf = 0.0
    if len(notes) >= 8 and n_beats >= 6:
        conf = float(np.clip((0.05 - err_rel) / 0.03, 0, 1)) * simple_share
    bar_beats, pickup, mtr = 2, 0, None
    want_meter = meter != "free" and (meter != "auto" or conf >= 0.5)
    if want_meter:
        if meter not in ("auto", "free"):
            cnt, unit = (int(v) for v in meter.split("/"))
            if unit == 8 and cnt % 3 == 0 and cnt >= 6:
                compound, bar_beats = True, cnt // 3
            else:
                compound, bar_beats = False, cnt
            pickup = _best_phase(notes, sal_of(notes), bar_beats, n_beats)[0]
        else:
            bar_beats, pickup = _infer_bar(notes, n_beats)
        mtr = (bar_beats * 3, 8) if compound else (bar_beats, 4)
    return Rhythm(beat_s=T, origin_s=origin, notes=notes, divs=divs, total=total, compound=compound,
                  meter=mtr, bar_beats=bar_beats, pickup_beats=pickup, err_rel=err_rel,
                  pulse_conf=conf if meter == "auto" else float(want_meter), curve=curve)


def sal_of(notes: list[QNote]) -> np.ndarray:
    return salience([q.ev for q in notes])


def _best_phase(notes, sal, bar, n_beats):
    acc = np.zeros(n_beats + 1)
    for q, s in zip(notes, sal):
        if q.start % UNIT == 0:
            acc[q.start // UNIT] += max(s, 0.0) + 0.5 + 0.25 * min(q.dur / UNIT, 2.0)
    best = (0, -np.inf)
    for ph in range(bar):
        down = acc[ph::bar]
        rest = np.delete(acc, np.arange(ph, len(acc), bar))
        score = down.mean() - (rest.mean() if len(rest) else 0.0)
        if ph == 0:
            score += 0.15   # prefer no upbeat when it is a toss-up
        if score > best[1]:
            best = (ph, score)
    return best


def _infer_bar(notes, n_beats):
    sal = sal_of(notes)
    cands = {bar: _best_phase(notes, sal, bar, n_beats) for bar in (2, 3, 4)}
    bar = 3 if cands[3][1] > cands[2][1] + 0.25 else 2
    if bar == 2 and n_beats >= 8 and cands[4][1] > cands[2][1] + 0.1:
        bar = 4
    return bar, cands[bar][0]
