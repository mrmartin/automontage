"""Character: dynamics, accents, tempo and expression words.

Everything here is derived from the sound, never from its meaning - how
loud, how fast, how wide, how smooth - and written in the conventional
Italian vocabulary of a score.
"""
from __future__ import annotations

import numpy as np

from .rhythm import UNIT, QNote, Rhythm

LEVELS = ["pp", "p", "mp", "mf", "f", "ff"]

TEMPO_WORDS = [(48, "Largo"), (58, "Lento"), (70, "Adagio"), (88, "Andante"), (108, "Moderato"),
               (122, "Allegretto"), (148, "Allegro"), (172, "Vivace"), (1000, "Presto")]


def tempo_word(bpm: float) -> str:
    for limit, word in TEMPO_WORDS:
        if bpm < limit:
            return word
    return "Presto"


def phrases(r: Rhythm) -> list[list[int]]:
    """Indices of notes grouped into phrases (separated by a beat or more of rest)."""
    out: list[list[int]] = []
    cur: list[int] = []
    for i, q in enumerate(r.notes):
        if cur and q.start - r.notes[cur[-1]].end >= UNIT:
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    return out


HAIRPIN_MIN_BEATS = 2      # shorter wedges are unreadable specks
DYN_MIN_GAP_S = 2.0        # a new dynamic sooner than this is clutter unless the change is large
SHORT_S = 1.5              # a snippet this short gets one dynamic and nothing more


def mark_dynamics(r: Rhythm) -> None:
    notes = r.notes
    if not notes:
        return
    loud = np.array([q.ev.loud for q in notes])
    med = float(np.median(loud))
    level = lambda db: int(np.clip(round(3 + (db - med) / 8.0), 0, 5))
    span_s = notes[-1].ev.offset - notes[0].ev.onset
    short = span_s < SHORT_S
    current = None
    last_mark_s = -1e9

    def mark(i: int, lv: int) -> bool:
        nonlocal current, last_mark_s
        t = notes[i].ev.onset
        if current is not None and (short or (t - last_mark_s < DYN_MIN_GAP_S and abs(lv - current) < 2)):
            return False
        notes[i].dynam = LEVELS[lv]
        current, last_mark_s = lv, t
        return True

    for ph in phrases(r):
        L = loud[ph]
        head = float(np.mean(L[: min(3, len(L))]))
        lv = level(head)
        if lv != current:
            mark(ph[0], lv)
        # one hairpin per phrase at most: the longest clear swell or fade
        if len(ph) >= 3 and not short:
            best = None
            for a in range(len(ph) - 2):
                for b in range(a + 2, len(ph)):
                    seg = L[a : b + 1]
                    delta = seg[-1] - seg[0]
                    if abs(delta) < 7.0 or notes[ph[b]].start - notes[ph[a]].start < HAIRPIN_MIN_BEATS * UNIT:
                        continue
                    steps = np.diff(seg)
                    if np.mean(np.sign(steps) == np.sign(delta)) < 0.75:
                        continue
                    fit = np.polyfit(np.arange(len(seg)), seg, 1)
                    resid = np.std(seg - np.polyval(fit, np.arange(len(seg))))
                    if resid > 0.35 * abs(delta):
                        continue
                    score = (b - a) + abs(delta) / 6.0
                    if best is None or score > best[0]:
                        best = (score, a, b, delta)
            if best:
                _, a, b, delta = best
                notes[ph[a]].hairpin = ("cres" if delta > 0 else "dim", ph[b])
                end_lv = level(float(L[b]))
                # the dynamic where the wedge arrives must lie in its direction, never against it
                if current is not None and (end_lv - current) * delta > 0:
                    notes[ph[b]].dynam = LEVELS[end_lv]
                    current, last_mark_s = end_lv, notes[ph[b]].ev.onset
    # accents: a note that jumps out of its surroundings - sparingly, or they mean nothing
    cand = []
    for i, q in enumerate(notes):
        if q.midi is None and len(notes) < 3:
            continue
        nb = [loud[j] for j in (i - 1, i + 1) if 0 <= j < len(notes)]
        if not nb:
            continue
        jump = loud[i] - max(nb)
        if jump >= 4.0 and loud[i] >= med + 2.0 and not q.hairpin:
            cand.append((jump, i))
    for _, i in sorted(cand, reverse=True)[: max(1, len(notes) // 6)]:
        notes[i].artic.append("acc")


def mark_articulation(r: Rhythm) -> None:
    notes = r.notes
    if not notes:
        return
    last = notes[-1]
    durs = np.array([q.ev.dur for q in notes])
    # a hold on the final note: clearly longer than the rest, at least a beat, and something
    # that can be held at all (a knock cannot)
    if (len(notes) >= 4 and last.ev.dur >= 2.2 * float(np.median(durs)) and last.ev.dur > 0.45
            and last.dur >= UNIT and last.ev.pitch is not None):
        last.fermata = True
    # a short hole between phrases is a breath, not a rest
    for a, b in zip(notes[:-1], notes[1:]):
        gap_s = b.ev.onset - a.ev.offset
        if b.start == a.end and 0.10 <= gap_s < 0.30 and a.ev.group != b.ev.group and not a.staccato:
            if gap_s > 2.5 * np.median([max(y.ev.onset - x.ev.offset, 0.0) for x, y in zip(notes[:-1], notes[1:])] + [0.04]):
                a.breath = True


def describe(r: Rhythm, profile_name: str) -> dict:
    """Measurements that summarise the character of the gesture."""
    notes = r.notes
    pitched = [q for q in notes if q.midi is not None]
    stats = {"n": len(notes), "pitched": len(pitched)}
    if not notes:
        return stats
    span = max(notes[-1].ev.offset - notes[0].ev.onset, 1e-3)
    stats["rate"] = len(notes) / span
    stats["duration"] = span
    if pitched:
        p = np.array([q.ev.pitch for q in pitched])
        w = np.array([q.ev.dur for q in pitched])
        stats["range"] = float(np.percentile(p, 95) - np.percentile(p, 5))
        stats["lowest"], stats["highest"] = min(pitched, key=lambda q: q.midi), max(pitched, key=lambda q: q.midi)
        stats["mean_interval"] = float(np.mean(np.abs(np.diff(p)))) if len(p) > 1 else 0.0
        t = np.array([q.ev.onset for q in pitched])
        stats["slope"] = float(np.polyfit(t, p, 1, w=w)[0]) if len(p) > 2 and np.ptp(t) > 0 else 0.0
        stats["gliss_share"] = float(np.mean([q.ev.gliss for q in pitched]))
        k = max(1, len(p) // 3)
        stats["final_rise"] = float(p[-1] - np.median(p))   # a question ends above where the phrase lives
        stats["final_move"] = float(np.mean(p[-k:]) - np.mean(p[:-k])) if len(p) > k else 0.0
    loud = np.array([q.ev.loud for q in notes])
    stats["loud_spread"] = float(np.std(loud))
    stats["staccato_share"] = float(np.mean([q.staccato for q in notes]))
    stats["unpitched_share"] = 1.0 - len(pitched) / len(notes)
    stats["tremolo_share"] = float(np.mean([bool(getattr(q.ev, "tremolo", False) or getattr(q.ev, "trill", False)) for q in notes]))
    return stats


def character_word(stats: dict, profile_name: str) -> str:
    """One expression word for the whole gesture (rule table, in order)."""
    if stats.get("n", 0) < 2:
        return ""
    rate = stats.get("rate", 0.0)
    rng = stats.get("range", 0.0)
    if stats.get("unpitched_share", 0) > 0.6:
        return "secco"
    if stats.get("tremolo_share", 0) > 0.3:
        return "trillando"
    if profile_name == "high":
        if stats.get("gliss_share", 0) > 0.3:
            return "flautando"
        return "leggiero" if rate > 5 else "dolce"
    if stats.get("gliss_share", 0) > 0.3:
        return "lamentoso" if stats.get("slope", 0) < 0 else "portando"
    if stats.get("staccato_share", 0) > 0.5:
        return "secco"
    if rate > 5.5 and rng > 9:
        return "agitato"
    if rate > 5.5 and rng < 4:
        return "parlando"
    if rate > 5.5:
        return "animato"
    if rate < 2.6 and rng < 4:
        return "tranquillo"
    if rate < 2.6 and stats.get("slope", 0) < -1.5:
        return "mesto"
    if rng > 10:
        return "espressivo"
    if rng < 3.5:
        return "monotono"
    if stats.get("final_move", 0) > 2.5 and stats.get("final_rise", 0) > 3.0:
        return "interrogativo"
    return ""
