"""napevky - write down any sound as a melody, the way Janacek did."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, audio, render
from .transcribe import Options, transcribe

FORMATS = ("svg", "pdf", "png", "mei", "mid", "wav", "plot")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="napevky",
        description="Turn a sound snippet - speech, birdsong, anything - into musical notation: "
                    "its melody, rhythm and character, without the words.",
    )
    p.add_argument("audio", nargs="+", type=Path, help="audio file(s): wav, flac, ogg, mp3, m4a ...")
    p.add_argument("-o", "--output", type=Path, help="output file (one input) or directory")
    p.add_argument("-f", "--format", default="svg",
                   help="comma-separated: " + ", ".join(FORMATS) + " (default: svg). "
                        "wav = the notation played back; plot = pitch-track diagnostic")
    p.add_argument("--start", type=float, default=0.0, help="start of the snippet in seconds")
    p.add_argument("--end", type=float, help="end of the snippet in seconds")
    p.add_argument("--register", choices=("auto", "voice", "high"), default="auto",
                   help="voice: 55 Hz-1.1 kHz (speech, song, instruments); high: 0.6-10 kHz (birds, whistles)")
    p.add_argument("--meter", default="auto", help="auto, free (senza misura) or a time signature such as 2/4, 6/8")
    p.add_argument("--bpm", type=float, help="fix the tempo instead of inferring it")
    p.add_argument("--key", default="auto", help="auto, none, or fifths: -3 = three flats, 2 = two sharps")
    p.add_argument("--clef", default="auto",
                   choices=("auto", "treble", "bass", "treble8va", "treble15ma", "treble22ma", "bass8vb"))
    p.add_argument("--tuning", choices=("auto", "fixed"), default="auto",
                   help="auto: follow the source's own tuning when it has one; fixed: a' = 440 Hz")
    p.add_argument("--title", help="heading (default: the file name)")
    p.add_argument("--subtitle", default="", help="small line under the title: place, date, speaker ...")
    p.add_argument("--no-character", action="store_true", help="omit the expression word")
    p.add_argument("--no-dynamics", action="store_true", help="omit dynamics and hairpins")
    p.add_argument("--width", type=int, help="page width in Verovio units (default 2100)")
    p.add_argument("-q", "--quiet", action="store_true")
    p.add_argument("--version", action="version", version=f"napevky {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    formats = [f.strip().lower() for f in args.format.split(",") if f.strip()]
    for f in formats:
        if f not in FORMATS:
            print(f"napevky: unknown format {f!r}", file=sys.stderr)
            return 2
    many = len(args.audio) > 1
    if args.output and many and args.output.suffix:
        print("napevky: with several inputs, --output must be a directory", file=sys.stderr)
        return 2
    status = 0
    for path in args.audio:
        try:
            y, sr = audio.load(path)
        except Exception as exc:
            print(f"napevky: {exc}", file=sys.stderr)
            status = 1
            continue
        i0 = int(max(args.start, 0.0) * sr)
        i1 = int(args.end * sr) if args.end else len(y)
        y = y[i0:i1]
        if len(y) < sr // 10:
            print(f"napevky: {path.name}: less than 0.1 s of audio", file=sys.stderr)
            status = 1
            continue
        opts = Options(
            register=args.register, meter=args.meter, bpm=args.bpm, key=args.key, clef=args.clef,
            tuning=args.tuning, title=args.title if args.title is not None else path.stem,
            subtitle=args.subtitle, character=not args.no_character, dynamics=not args.no_dynamics,
        )
        tr = transcribe(y, sr, opts)
        if tr.empty:
            print(f"napevky: {path.name}: nothing to notate (silence or steady noise)", file=sys.stderr)
            status = 1
            continue
        if args.output and args.output.suffix and not many:
            base = args.output.with_suffix("")
            if args.output.suffix.lstrip(".").lower() in FORMATS and args.format == "svg":
                formats = [args.output.suffix.lstrip(".").lower()]
        elif args.output:
            args.output.mkdir(parents=True, exist_ok=True)
            base = args.output / path.stem
        else:
            base = path.with_suffix("")
        written = []
        for f in formats:
            if f == "wav":
                from .synth import synthesise
                out = base.parent / (base.name + ".notation.wav")
                audio.save(out, synthesise(tr, sr), sr)
            elif f == "plot":
                from .plot import diagnostic
                out = base.parent / (base.name + ".plot.png")
                diagnostic(tr, out)
            else:
                out = base.parent / (base.name + "." + f)
                render.write(tr.mei, out, args.width)
            written.append(out)
        if not args.quiet:
            r = tr.rhythm
            metre = f"{r.meter[0]}/{r.meter[1]}" if r.meter else "senza misura"
            print(f"{path.name}: {len(r.notes)} notes, {tr.tempo_word} {tr.character} "
                  f"({'dotted ' if r.compound else ''}quarter = {r.bpm:.0f}), {metre}, {tr.clef.name} clef, "
                  f"{tr.analysis.profile.name} register -> " + ", ".join(str(w) for w in written))
    return status


if __name__ == "__main__":
    sys.exit(main())
