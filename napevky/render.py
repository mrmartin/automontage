"""Engraving (Verovio) and file output."""
from __future__ import annotations

import base64
from pathlib import Path

import verovio

_OPTIONS = {
    "pageWidth": 2100,
    "pageHeight": 60000,
    "adjustPageHeight": True,
    "pageMarginLeft": 90,
    "pageMarginRight": 90,
    "pageMarginTop": 70,
    "pageMarginBottom": 70,
    "scale": 45,
    "header": "encoded",
    "footer": "encoded",
    "breaks": "auto",
    "spacingStaff": 10,
    "spacingSystem": 14,
    "spacingNonLinear": 0.58,
    "spacingLinear": 0.28,
    "minLastJustification": 0.6,
    "tupletNumHead": True,
    "svgViewBox": True,
    "font": "Bravura",
    "lyricSize": 4.5,
}


def _toolkit(mei: str, width: int | None = None, **extra) -> "verovio.toolkit":
    verovio.enableLog(verovio.LOG_ERROR)
    tk = verovio.toolkit()
    opts = dict(_OPTIONS, **extra)
    if width:
        opts["pageWidth"] = width
    tk.setOptions(opts)
    if not tk.loadData(mei):
        raise RuntimeError("Verovio could not read the generated MEI")
    return tk


def _ensure_fonts() -> None:
    """Make Verovio's music font visible to cairo (browsers read it from the SVG itself)."""
    import os
    import re

    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "napevky" / "fonts"
    ttf = cache / "Bravura.ttf"
    conf = cache / "fonts.conf"
    if not ttf.exists():
        try:
            from io import BytesIO

            from fontTools.ttLib import TTFont
            css = (Path(verovio.__file__).parent / "data" / "Bravura.css").read_text()
            b64 = re.search(r"base64,([A-Za-z0-9+/=]+)", css).group(1)
            cache.mkdir(parents=True, exist_ok=True)
            font = TTFont(BytesIO(base64.b64decode(b64)))
            font.flavor = None
            font.save(str(ttf))
        except Exception:
            return      # text glyphs fall back to the system font; the notation itself is unaffected
    if not conf.exists():
        conf.write_text(
            '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n'
            ' <include ignore_missing="yes">/etc/fonts/fonts.conf</include>\n'
            f' <dir>{cache}</dir>\n <cachedir>{cache / "fc"}</cachedir>\n</fontconfig>\n')
    os.environ.setdefault("FONTCONFIG_FILE", str(conf))


def svg(mei: str, width: int | None = None) -> str:
    tk = _toolkit(mei, width)
    pages = tk.getPageCount()
    if pages != 1:
        raise RuntimeError(f"expected a single page, got {pages}")
    out = tk.renderToSVG(1)
    systems = out.count('class="system"')
    if width is None and systems == 1:
        # a snippet that fits on one line gets a page as wide as its line (and its headings),
        # not a mostly empty sheet with the music huddled at the left
        fit = _fitted_width(mei)
        if fit < _OPTIONS["pageWidth"]:
            out = _toolkit(mei, fit).renderToSVG(1)
    elif systems >= 2:
        # greedy line filling leaves a stub of a last line; a copyist evens the systems out
        balanced = _balanced_breaks(mei, systems)
        if balanced is not None:
            # evened-out lines are all justified, the last one included
            tk2 = _toolkit(balanced, width, breaks="smart", minLastJustification=0.3)
            if tk2.getPageCount() == 1:
                alt = tk2.renderToSVG(1)
                if alt.count('class="system"') == systems:
                    out = alt
    return out


def _balanced_breaks(mei: str, systems: int) -> str | None:
    """The MEI with system breaks between measures, splitting the music into
    ``systems`` lines of about equal written density."""
    import re

    parts = re.split(r"(?=<measure[ >])", mei)
    head, measures = parts[0], parts[1:]
    if len(measures) < systems:
        return None
    measures[-1], tail = measures[-1].split("</section>", 1)[0], "</section>" + measures[-1].split("</section>", 1)[1]
    w = [1.0 + len(re.findall(r"<(?:note|rest|mRest)[ >/]", m)) + 0.6 * m.count(' accid="')
         + 0.5 * m.count("<tuplet") for m in measures]
    # contiguous partition minimising the heaviest line (small n: plain DP)
    n = len(w)
    pre = [0.0]
    for x in w:
        pre.append(pre[-1] + x)
    inf = float("inf")
    best = [[inf] * (n + 1) for _ in range(systems + 1)]
    cut = [[0] * (n + 1) for _ in range(systems + 1)]
    best[0][0] = 0.0
    for s in range(1, systems + 1):
        for j in range(1, n + 1):
            for i in range(s - 1, j):
                c = max(best[s - 1][i], pre[j] - pre[i])
                if c < best[s][j]:
                    best[s][j], cut[s][j] = c, i
    starts, j = [], n
    for s in range(systems, 0, -1):
        j = cut[s][j]
        starts.append(j)
    starts = set(starts) - {0}
    return head + "".join(("<sb />\n" if i in starts else "") + m for i, m in enumerate(measures)) + tail


def _fitted_width(mei: str) -> int:
    import re
    import xml.etree.ElementTree as ET

    tk = verovio.toolkit()
    tk.setOptions(dict(_OPTIONS, adjustPageWidth=True))
    tk.loadData(mei)
    m = re.search(r'viewBox="0 0 (\d+(?:\.\d+)?) ', tk.renderToSVG(1))
    content = float(m.group(1)) / (_OPTIONS["scale"] / 100.0) if m else _OPTIONS["pageWidth"]
    # headings are centred on the page: leave them room (rough per-character widths)
    ns = "{http://www.music-encoding.org/ns/mei}"
    root = ET.fromstring(mei.split("?>", 1)[-1])
    text_w = 0.0
    for tag, per_char in (("pgHead", 30.0), ("pgFoot", 14.0)):
        for el in root.iter(ns + tag):
            for rend in el:
                text_w = max(text_w, per_char * len("".join(rend.itertext())))
    margins = _OPTIONS["pageMarginLeft"] + _OPTIONS["pageMarginRight"]
    return int(max(content * 1.1, text_w + margins, 1000))


def midi(mei: str) -> bytes:
    return base64.b64decode(_toolkit(mei).renderToMIDI())


def write(mei: str, out: Path, width: int | None = None) -> None:
    ext = out.suffix.lower()
    if ext == ".mei":
        out.write_text(mei, encoding="utf-8")
    elif ext == ".svg":
        out.write_text(svg(mei, width), encoding="utf-8")
    elif ext in (".png", ".pdf"):
        _ensure_fonts()
        import cairosvg
        s = svg(mei, width).encode("utf-8")
        if ext == ".png":
            cairosvg.svg2png(bytestring=s, write_to=str(out), background_color="white", scale=2.0)
        else:
            cairosvg.svg2pdf(bytestring=s, write_to=str(out))
    elif ext in (".mid", ".midi"):
        out.write_bytes(midi(mei))
    else:
        raise ValueError(f"unknown output format {ext!r}")
