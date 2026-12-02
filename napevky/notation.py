"""Layout: quantised notes -> measures, beats, written values -> MEI.

Verovio engraves the MEI; everything that makes the rhythm *readable*
(splitting at beats, ties, tuplets, beams, accidentals) is decided here.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from .rhythm import BINARY, TERNARY, UNIT, QNote, Rhythm
from .spelling import Clef, Spelled

MEI_NS = "http://www.music-encoding.org/ns/mei"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
SLOT_DUR = {2: 8, 3: 8, 4: 16, 6: 16, 8: 32}
_KEY_ORDER_SHARP = "FCGDAEB"
_KEY_ORDER_FLAT = "BEADGCF"


@dataclass
class Atom:
    kind: str                 # 'note' | 'rest' | 'mrest' (whole-bar rest)
    start: int
    length: int
    dur: int = 4
    dots: int = 0
    q: QNote | None = None
    first: bool = False
    last: bool = False
    id: str = ""


@dataclass
class Group:
    atoms: list[Atom] = field(default_factory=list)
    tuplet: tuple[int, int] | None = None


@dataclass
class Measure:
    start: int
    end: int
    groups: list[Group] = field(default_factory=list)


# --------------------------------------------------------------------------- rhythm spelling

def _decompose_slots(s: int, k: int, n: int) -> list[tuple[int, int, int, int]]:
    """Split k slots starting at slot s (beat of n slots) into (s, k, dur, dots)."""
    base = SLOT_DUR[n]
    if n in TERNARY:
        ok = (
            k == 1
            or (n == 3 and k == 2)
            or (n == 6 and s % 2 == 0 and k in (2, 4))
            or (n == 6 and k == 3 and s in (0,))
        )
        if ok:
            if k == 3:
                return [(s, k, base // 2, 1)]
            return [(s, k, base // k, 0)]
        cut = s + 1 if (n == 3 or s % 2) else s + 2 * ((k - 1) // 2 if k > 2 else 1)
        if n == 6 and s % 2 == 0:
            cut = s + (k // 2) * 2 if k % 2 else s + 2
        return _decompose_slots(s, cut - s, n) + _decompose_slots(cut, s + k - cut, n)
    # binary
    if k & (k - 1) == 0 and s % k == 0:
        return [(s, k, base // k, 0)]
    if k >= 2 and k & (k - 1) == 0 and s % (2 * k) == k // 2:
        # a value centred in a span twice its length needs no tie: 16th-8th-16th
        return [(s, k, base // k, 0)]
    if k % 3 == 0:
        a = k // 3
        if a & (a - 1) == 0 and s % a == 0:
            block = 4 * a
            if s // block == (s + k - 1) // block and (s % block == 0 or (s + k) % block == 0):
                return [(s, k, base // (2 * a), 1)]
    best, best_w = s + 1, -1
    for p in range(s + 1, s + k):
        w = (p & -p)
        if w > best_w:
            best, best_w = p, w
    return _decompose_slots(s, best - s, n) + _decompose_slots(best, s + k - best, n)


def _tuplet_for(n: int, compound: bool) -> tuple[int, int] | None:
    if not compound and n in TERNARY:
        return (3, 2) if n == 3 else (6, 4)
    if compound and n in BINARY and n > 1:
        return {2: (2, 3), 4: (4, 6), 8: (8, 12)}[n]
    return None


def _beats_value(k: int, compound: bool) -> tuple[int, int]:
    if compound:
        return {1: (4, 1), 2: (2, 1), 4: (1, 1)}[k]
    return {1: (4, 0), 2: (2, 0), 3: (2, 1), 4: (1, 0)}[k]


def free_barlines(r: Rhythm) -> list[int]:
    """Invisible bar boundaries for unmetred music: at breaths, every few beats."""
    n_beats = r.total // UNIT
    sounding = set()
    rest_before = set()
    covered = [False] * (r.total + 1)
    for q in r.notes:
        for b in range(q.start // UNIT + 1, (q.end - 1) // UNIT + 1):
            sounding.add(b)
        for u in range(q.start, q.end):
            covered[u] = True
    for b in range(1, n_beats):
        if not covered[b * UNIT - 1] or not covered[b * UNIT]:
            rest_before.add(b)
    # the invisible barlines are where lines may break: offer one every few beats,
    # at a breath where possible, never through a sounding note
    bounds = [0]
    for b in range(1, n_beats):
        length = b - bounds[-1]
        if b in sounding and length < 10:
            continue
        if n_beats - b < 2:
            break
        if (length >= 2 and b in rest_before) or length >= 4:
            bounds.append(b)
    bounds.append(n_beats)
    return [b * UNIT for b in bounds]


def layout(r: Rhythm) -> list[Measure]:
    if not r.notes:
        return []
    total = r.total
    if r.meter:
        bar = r.bar_beats * UNIT
        bounds = [0]
        if r.pickup_beats:
            bounds.append(r.pickup_beats * UNIT)
        while bounds[-1] < total:
            bounds.append(bounds[-1] + bar)
        total = bounds[-1]
    else:
        bounds = free_barlines(r)

    # timeline of notes and rests
    items: list[tuple[int, int, QNote | None]] = []
    pos = 0
    for q in r.notes:
        if q.start > pos:
            items.append((pos, q.start, None))
        items.append((q.start, q.end, q))
        pos = q.end
    if pos < total:
        items.append((pos, total, None))

    measures = _fill(r, bounds, items)
    # a struck, unpitched sound cannot be tied: keep the attack's first written value
    # and let rests take the rest of the time
    first_len: dict[int, int] = {}
    split = set()
    for m in measures:
        for g in m.groups:
            for at in g.atoms:
                if at.q is not None and at.q.midi is None:
                    if id(at.q) in first_len:
                        split.add(id(at.q))
                    else:
                        first_len[id(at.q)] = at.length
    if split:
        new_items: list[tuple[int, int, QNote | None]] = []
        for s, e, q in items:
            if q is not None and id(q) in split:
                new_items.append((s, s + first_len[id(q)], q))
                new_items.append((s + first_len[id(q)], e, None))
            else:
                new_items.append((s, e, q))
        merged: list[tuple[int, int, QNote | None]] = []
        for it in new_items:
            if merged and it[2] is None and merged[-1][2] is None:
                merged[-1] = (merged[-1][0], it[1], None)
            else:
                merged.append(it)
        measures = _fill(r, bounds, merged)

    seen: set[int] = set()
    last: dict[int, Atom] = {}
    for m in measures:
        for g in m.groups:
            for at in g.atoms:
                if at.q is not None:
                    if id(at.q) not in seen:
                        at.first = True
                        seen.add(id(at.q))
                    last[id(at.q)] = at
    for at in last.values():
        at.last = True
    return measures


def _rest_beats(p: int, nfull: int, m: Measure, compound: bool) -> int:
    """How many whole beats one rest may cover from beat-aligned ``p``.

    Rests show the beat: no dotted rests in simple time, and a half rest only
    on an odd-numbered beat of the bar (1 or 3 in 4/4), so the middle stays visible.
    """
    if compound or nfull < 2:
        return 1
    off = (p - m.start) // UNIT
    return 2 if off % 2 == 0 else 1


def _fill(r: Rhythm, bounds: list[int], items) -> list[Measure]:
    measures = [Measure(a, b) for a, b in zip(bounds[:-1], bounds[1:])]
    for m in measures:
        beat_groups: dict[int, Group] = {}
        for s, e, q in items:
            s, e = max(s, m.start), min(e, m.end)
            if s >= e:
                continue
            if q is None and s == m.start and e == m.end and r.meter:
                # a bar of silence is a whole-bar rest, whatever the metre
                m.groups.append(Group([Atom("mrest", s, e - s, 1, 0, None)]))
                continue
            p = s
            while p < e:
                b = p // UNIT
                if p % UNIT == 0 and e - p >= UNIT:
                    nfull = (e - p) // UNIT
                    rem = (e - p) - nfull * UNIT
                    if q is None:
                        k = _rest_beats(p, nfull, m, r.compound)
                        dur, dots = _beats_value(k, r.compound)
                        m.groups.append(Group([Atom("rest", p, k * UNIT, dur, dots, None)]))
                        p += k * UNIT
                        continue
                    if not r.compound and nfull == 1 and rem == 12:
                        m.groups.append(Group([Atom("note", p, 36, 4, 1, q)]))
                        p += 36
                        continue
                    k = max(c for c in ((4, 2, 1) if r.compound else (4, 3, 2, 1)) if c <= nfull)
                    dur, dots = _beats_value(k, r.compound)
                    m.groups.append(Group([Atom("note", p, k * UNIT, dur, dots, q)]))
                    p += k * UNIT
                    continue
                end = min(e, (b + 1) * UNIT)
                n = r.divs.get(b, 2)
                if n == 1:
                    n = 2
                step = UNIT // n
                if (p % UNIT) % step or (end % UNIT) % step:
                    n = 8 if n in BINARY else 6
                    step = UNIT // n
                grp = beat_groups.get(b)
                if grp is None:
                    grp = Group(tuplet=_tuplet_for(n, r.compound))
                    beat_groups[b] = grp
                    m.groups.append(grp)
                for cs, ck, dur, dots in _decompose_slots((p % UNIT) // step, (end - p) // step, n):
                    grp.atoms.append(Atom("note" if q else "rest", b * UNIT + cs * step, ck * step, dur, dots, q))
                p = end
        m.groups.sort(key=lambda g: g.atoms[0].start)
    return measures


# --------------------------------------------------------------------------- MEI

def _key_alter(fifths: int) -> dict[str, int]:
    out = {s: 0 for s in "CDEFGAB"}
    if fifths > 0:
        for s in _KEY_ORDER_SHARP[:fifths]:
            out[s] = 1
    elif fifths < 0:
        for s in _KEY_ORDER_FLAT[:-fifths]:
            out[s] = -1
    return out


_ACCID = {0: "n", 1: "s", -1: "f", 2: "x", -2: "ff"}
_NOTE_GLYPH = {4: "", 8: "", 2: ""}


def _el(parent, tag, **attrs):
    e = ET.SubElement(parent, tag)
    for k, v in attrs.items():
        if v is None:
            continue
        k = k.replace("__", ":").replace("_", ".")
        if k == "id":
            e.set(XML_ID, str(v))
        else:
            e.set(k, str(v))
    return e


_TEXT_GLYPHS = {"♭": "\uE260", "♯": "\uE262", "♮": "\uE261"}


def _rich(parent, text: str) -> None:
    """Text with accidentals set in the music font."""
    last = None
    buf = ""
    for ch in text:
        if ch in _TEXT_GLYPHS:
            if last is None:
                parent.text = (parent.text or "") + buf
            else:
                last.tail = (last.tail or "") + buf
            buf = ""
            last = ET.SubElement(parent, "rend")
            last.set("fontfam", "smufl")
            last.set("fontsize", "70%")
            last.text = _TEXT_GLYPHS[ch]
        else:
            buf += ch
    if last is None:
        parent.text = (parent.text or "") + buf
    else:
        last.tail = (last.tail or "") + buf


@dataclass
class ScoreInfo:
    title: str
    subtitle: str
    footer: str
    tempo_word: str
    character: str
    key_fifths: int
    show_key: bool
    clef: Clef
    percussion: bool = False


def unpitched_position(q: QNote, lo: float, hi: float, clef: Clef) -> Spelled:
    c = q.ev.centroid
    off = 4
    if hi - lo > 4.0:
        rel = (c - lo) / (hi - lo)
        off = 1 if rel < 0.34 else (7 if rel > 0.66 else 4)
    d = clef.bottom + off
    return Spelled("CDEFGAB"[d % 7], 0, d // 7)


def to_mei(r: Rhythm, measures: list[Measure], info: ScoreInfo) -> str:
    ET.register_namespace("", MEI_NS)
    mei = ET.Element("mei", {"xmlns": MEI_NS, "meiversion": "5.0"})
    head = _el(mei, "meiHead")
    fd = _el(head, "fileDesc")
    _el(_el(fd, "titleStmt"), "title").text = info.title
    _el(fd, "pubStmt")
    score = _el(_el(_el(_el(mei, "music"), "body"), "mdiv"), "score")
    sd_attrs = {}
    if r.meter:
        sd_attrs = {"meter_count": r.meter[0], "meter_unit": r.meter[1]}
    if not r.meter:
        sd_attrs["mnum_visible"] = "false"     # invisible barlines: their numbers mean nothing
    score_def = _el(score, "scoreDef", **sd_attrs)
    if info.show_key and info.key_fifths:
        score_def.set("keysig", f"{abs(info.key_fifths)}{'s' if info.key_fifths > 0 else 'f'}")
    pg = _el(score_def, "pgHead")
    block = _el(pg, "rend", halign="center", valign="top")
    _el(block, "rend", fontsize="x-large").text = info.title
    if info.subtitle:
        # on a line of its own: beside the title it collides with a long one
        _el(block, "lb")
        _el(block, "rend", fontsize="small", fontstyle="italic").text = info.subtitle
    if info.footer:
        pf = _el(score_def, "pgFoot")
        _el(pf, "rend", halign="center", valign="bottom", fontsize="small").text = info.footer
    grp = _el(score_def, "staffGrp")
    clef = info.clef
    n_unp = sum(1 for q in r.notes if q.midi is None)
    # a staff is either pitched or not: a stray pitch among knocks is a resonance, not a melody
    perc = info.percussion or (r.notes and n_unp >= 0.75 * len(r.notes))
    if perc:
        # one unpitched source: the one-line percussion staff
        _el(grp, "staffDef", n=1, lines=1, clef_shape="perc", clef_line=1)
    else:
        _el(grp, "staffDef", n=1, lines=5, clef_shape=clef.shape, clef_line=clef.line,
            clef_dis=clef.dis, clef_dis_place=clef.dis_place)
    section = _el(score, "section")

    key_alt = _key_alter(info.key_fifths if info.show_key else 0)
    unp = [q.ev.centroid for q in r.notes if q.midi is None or perc]
    lo, hi = (min(unp), max(unp)) if unp else (0.0, 0.0)

    first_id: dict[int, str] = {}
    last_id: dict[int, str] = {}
    grace_id: dict[int, str] = {}
    counter = 0
    prev_state: dict[tuple[str, int], int] = {}
    free_mem: dict = {}      # senza misura: what the reader last saw, for the unbarred accidental rule
    controls: list[tuple[int, ET.Element]] = []   # (measure index, element)
    measure_els = []
    note_measure: dict[int, int] = {}
    last_measure: dict[int, int] = {}

    for mi, m in enumerate(measures):
        attrs = {"n": mi + 1}
        if not r.meter:
            attrs["metcon"] = "false"
            attrs["right"] = "invis"
        elif (mi == 0 and r.pickup_beats):
            attrs["metcon"] = "false"
        if mi == len(measures) - 1:
            attrs["right"] = "end"
        mel = _el(section, "measure", **attrs)
        measure_els.append(mel)
        layer = _el(_el(mel, "staff", n=1), "layer", n=1)
        state: dict[tuple[str, int], int] = {}
        for g in m.groups:
            parent = layer
            if g.tuplet:
                parent = _el(layer, "tuplet", num=g.tuplet[0], numbase=g.tuplet[1],
                             bracket_visible="true" if any(a.kind == "rest" or a.dur < 8 for a in g.atoms) else "false",
                             num_format="count")
            beam = None
            for ai, a in enumerate(g.atoms):
                counter += 1
                a.id = f"n{counter}"
                flagged = a.kind == "note" and a.dur >= 8
                if flagged:
                    nxt_flagged = ai + 1 < len(g.atoms) and g.atoms[ai + 1].kind == "note" and g.atoms[ai + 1].dur >= 8
                    if beam is None and nxt_flagged:
                        beam = _el(parent, "beam")
                else:
                    beam = None
                holder = beam if (beam is not None and flagged) else parent
                if a.kind == "mrest":
                    _el(holder, "mRest", id=a.id)
                    continue
                if a.kind == "rest":
                    _el(holder, "rest", id=a.id, dur=a.dur, dots=a.dots or None)
                    continue
                q = a.q
                note_measure.setdefault(id(q), mi)
                if a.first:
                    first_id[id(q)] = a.id
                    if q.graces and not perc:
                        gh = _el(holder, "beam") if len(q.graces) > 1 else holder
                        for gi, ge in enumerate(q.graces):
                            counter += 1
                            gid = f"g{counter}"
                            if gi == 0:
                                grace_id[id(q)] = gid
                            sp = ge._spelled
                            gattrs = dict(id=gid, grace="unacc", dur=16 if len(q.graces) > 1 else 8,
                                          pname=sp.step.lower(), oct=sp.octave - clef.written_shift, oct_ges=sp.octave if clef.written_shift else None,
                                          stem_mod="1slash" if len(q.graces) == 1 else None)
                            if r.meter:
                                _accidental(gattrs, sp, state, prev_state, key_alt)
                            else:
                                _free_accidental(gattrs, sp, free_mem)
                            _el(gh, "note", **gattrs)
                if a.last:
                    last_id[id(q)] = a.id
                    last_measure[id(q)] = mi
                tie = None
                if not (a.first and a.last):
                    tie = "i" if a.first else ("t" if a.last else "m")
                nattrs = dict(id=a.id, dur=a.dur, dots=a.dots or None, tie=tie)
                if perc:
                    # on the line; above it for a clearly brighter stroke, below for a darker one
                    sp = unpitched_position(q, lo, hi, _PERC_CLEF)
                    nattrs.update(pname=sp.step.lower(), oct=sp.octave, head_shape="x", stem_dir="up",
                                  loc=(sp.diatonic - _PERC_CLEF.bottom - 4) // 3)
                elif q.midi is None:
                    sp = unpitched_position(q, lo, hi, clef)
                    nattrs.update(pname=sp.step.lower(), oct=sp.octave - clef.written_shift, oct_ges=sp.octave if clef.written_shift else None, head_shape="x")
                else:
                    sp = q.spelled
                    nattrs.update(pname=sp.step.lower(), oct=sp.octave - clef.written_shift, oct_ges=sp.octave if clef.written_shift else None)
                    if r.meter:
                        _accidental(nattrs, sp, state, prev_state, key_alt, tied=not a.first)
                    else:
                        _free_accidental(nattrs, sp, free_mem, tied=not a.first)
                if a.first:
                    art = list(q.artic)
                    if q.staccato and "stacc" not in art and a.last and not perc:   # strokes are short anyway
                        art.append("stacc")
                    if art:
                        nattrs["artic"] = " ".join(art)
                if a.last and q.fermata:
                    nattrs["fermata"] = "above"
                tremolo = getattr(q.ev, "tremolo", False)
                if tremolo:
                    nattrs["stem_mod"] = "3slash"
                    _el(_el(holder, "bTrem"), "note", **nattrs)
                else:
                    _el(holder, "note", **nattrs)
                if holder is beam and not (ai + 1 < len(g.atoms) and g.atoms[ai + 1].kind == "note" and g.atoms[ai + 1].dur >= 8):
                    beam = None
        prev_state = state

    # ---- control events -----------------------------------------------------
    def ctl(q: QNote, tag: str, text: str | None = None, **attrs):
        e = ET.SubElement(measure_els[note_measure[id(q)]], tag)
        for k, v in attrs.items():
            if v is not None:
                e.set(k.replace("_", "."), str(v))
        if text is not None:
            e.text = text
        return e

    notes = r.notes
    if notes and measure_els:
        t = ET.SubElement(measure_els[0], "tempo")
        t.set("tstamp", "1")
        t.set("staff", "1")
        t.set("place", "above")
        bpm = int(round(r.bpm))
        t.set("mm", str(bpm))
        t.set("mm.unit", "4")
        if r.compound:
            t.set("mm.dots", "1")
        words = info.tempo_word + (f", {info.character}" if info.character else "")
        t.text = (words + "  ") if words else ""
        g1 = ET.SubElement(t, "rend")
        g1.set("fontfam", "smufl")
        g1.text = "" + ("" if r.compound else "")
        g1.tail = f" = {bpm}"
        if r.tempo_change and len(notes) > 1:
            d = ET.SubElement(measure_els[0], "dir")
            for k, v in (("staff", "1"), ("place", "above"), ("startid", "#" + first_id[id(notes[0])]),
                         ("endid", "#" + first_id[id(notes[-1])]), ("extender", "true")):
                d.set(k, v)
            rd = ET.SubElement(d, "rend")
            rd.set("fontstyle", "italic")
            rd.text = r.tempo_change
            # the tempo reached, where it is reached
            t2 = ctl(notes[-1], "tempo", None, staff=1, place="above", startid="#" + first_id[id(notes[-1])],
                     mm=int(round(r.bpm_end)), mm_unit=4, mm_dots=1 if r.compound else None)
            g2 = ET.SubElement(t2, "rend")
            g2.set("fontfam", "smufl")
            g2.text = g1.text
            g2.tail = f" = {int(round(r.bpm_end))}"

    by_group: dict[int, list[QNote]] = {}
    for q in notes:
        by_group.setdefault(q.ev.group, []).append(q)
    for q in notes:
        if q.dynam:
            ctl(q, "dynam", q.dynam, startid="#" + first_id[id(q)], staff=1, place="below")
        if q.hairpin:
            form, end_i = q.hairpin
            ctl(q, "hairpin", None, form=form, startid="#" + first_id[id(q)],
                endid="#" + first_id[id(notes[end_i])], staff=1, place="below")
        if q.breath:
            # a breath goes where the note ends, not over its head
            mi = last_measure[id(q)]
            per_beat = (3 if r.meter else 1.5) if r.compound else 1
            ts = 1 + (q.end - measures[mi].start) / UNIT * per_beat
            e = ET.SubElement(measure_els[mi], "breath")
            for k, v in (("tstamp", f"{ts:.4g}"), ("staff", "1"), ("place", "above")):
                e.set(k, v)
        if getattr(q.ev, "trill", False):
            ctl(q, "trill", None, startid="#" + first_id[id(q)], staff=1, place="above")
    for gid, qs in by_group.items():
        qs = [q for q in qs if q.midi is not None]
        if not qs or perc:
            continue
        if len(qs) > 1:
            start = grace_id.get(id(qs[0]), first_id[id(qs[0])])
            ctl(qs[0], "slur", None, startid="#" + start, endid="#" + last_id[id(qs[-1])])
        elif qs[0].graces:
            ctl(qs[0], "slur", None, startid="#" + grace_id[id(qs[0])], endid="#" + first_id[id(qs[0])])
        for a, b in zip(qs[:-1], qs[1:]):
            if a.ev.gliss and a.midi != b.midi:
                ctl(a, "gliss", None, startid="#" + last_id[id(a)], endid="#" + first_id[id(b)], lform="solid")

    ET.indent(mei, space=" ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(mei, encoding="unicode")


_PERC_CLEF = Clef("perc", "G", 2, None, None, 30)


def _accidental(attrs: dict, sp: Spelled, state: dict, prev_state: dict, key_alt: dict, tied: bool = False) -> None:
    """Barred music: an accidental holds to the end of its bar (on its own line or space)."""
    pos = (sp.step, sp.octave)
    current = state.get(pos, key_alt[sp.step])
    if tied:
        # a tie carries the accidental across the barline for the tied note only: the bar's
        # state is left alone, so a later note on that line in the new bar shows it again
        if sp.alter != key_alt[sp.step]:
            attrs["accid_ges"] = _ACCID[sp.alter]
        return
    show = sp.alter != current
    if not show and pos not in state and prev_state.get(pos, sp.alter) != sp.alter:
        show = True   # courtesy: the previous bar altered this very line or space
    if show:
        attrs["accid"] = _ACCID[sp.alter]
    elif sp.alter != 0:
        attrs["accid_ges"] = _ACCID[sp.alter]
    state[pos] = sp.alter


def _free_accidental(attrs: dict, sp: Spelled, mem: dict, tied: bool = False) -> None:
    """Unbarred music (the invisible barlines are for line breaking only): an accidental
    applies to its own note and to immediate repetitions of it; a natural is shown as a
    courtesy whenever the last note on the same letter was altered."""
    alter = sp.alter
    if tied:
        if alter:
            attrs["accid_ges"] = _ACCID[alter]
        return
    pos = (sp.step, sp.octave)
    repeat = mem.get("last") == (sp.step, sp.octave, alter)
    by_step = mem.setdefault("step", {})
    by_pos = mem.setdefault("pos", {})
    if alter:
        show = not repeat
    else:
        show = not repeat and (by_step.get(sp.step, 0) != 0 or by_pos.get(pos, 0) != 0)
    if show:
        attrs["accid"] = _ACCID[alter]
    else:
        # spelled out for playback, which counts bars the reader cannot see
        attrs["accid_ges"] = _ACCID[alter]
    by_step[sp.step] = alter
    by_pos[pos] = alter
    mem["last"] = (sp.step, sp.octave, alter)
