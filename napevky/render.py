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


def _toolkit(mei: str, width: int | None = None) -> "verovio.toolkit":
    verovio.enableLog(verovio.LOG_ERROR)
    tk = verovio.toolkit()
    opts = dict(_OPTIONS)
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
    return tk.renderToSVG(1)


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
