"""The command line end to end, on a synthetic file."""
from __future__ import annotations

import soundfile as sf

import synthkit as sk
from napevky import cli


def test_cli_writes_svg_mei_mid(tmp_path, capsys):
    wav = tmp_path / "tune.wav"
    y = sk.render([(67, 1), (69, 1), (71, 1), (72, 1), (74, 2)], bpm=100, sr=44100)
    sf.write(str(wav), y, 44100)
    out = tmp_path / "out"
    assert cli.main([str(wav), "-o", str(out), "-f", "svg,mei,mid"]) == 0
    for ext in ("svg", "mei", "mid"):
        f = out / f"tune.{ext}"
        assert f.exists() and f.stat().st_size > 60, ext
    assert (out / "tune.svg").read_text().lstrip().startswith("<svg")
    assert (out / "tune.mid").read_bytes()[:4] == b"MThd"
    assert "tune.wav: 5 notes" in capsys.readouterr().out


def test_cli_reports_silence(tmp_path):
    wav = tmp_path / "quiet.wav"
    sf.write(str(wav), [0.0] * 22050, 22050)
    assert cli.main([str(wav), "-o", str(tmp_path), "-q"]) == 1
