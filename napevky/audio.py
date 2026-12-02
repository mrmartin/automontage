"""Audio loading: anything ffmpeg or libsndfile can read -> mono float32."""
from __future__ import annotations

import io
import shutil
import subprocess
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly


def load(path: str | Path, sr: int = 44100) -> tuple[np.ndarray, int]:
    """Return (mono samples in [-1, 1], sample rate == sr)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    try:
        y, native = sf.read(str(path), dtype="float32", always_2d=True)
    except Exception:
        y, native = _ffmpeg_read(path)
    y = y.mean(axis=1)
    if native != sr:
        g = gcd(native, sr)
        y = resample_poly(y, sr // g, native // g).astype(np.float32)
    return np.ascontiguousarray(y, dtype=np.float32), sr


def _ffmpeg_read(path: Path) -> tuple[np.ndarray, int]:
    if not shutil.which("ffmpeg"):
        raise RuntimeError(f"cannot decode {path.name}: libsndfile failed and ffmpeg is not installed")
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "wav", "-acodec", "pcm_f32le", "-"],
        capture_output=True,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"cannot decode {path.name}: {proc.stderr.decode(errors='replace').strip()}")
    return sf.read(io.BytesIO(proc.stdout), dtype="float32", always_2d=True)


def save(path: str | Path, y: np.ndarray, sr: int) -> None:
    sf.write(str(path), np.clip(y, -1.0, 1.0), sr, subtype="PCM_16")
