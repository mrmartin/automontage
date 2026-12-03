"""Temperature-driven timing of the vegetation season.

The monthly tables of crop coefficient and interception capacity (params.KC_SHAPE, IMAX_SHAPE)
describe the season as it was on average in 1981-2010. Here the position in that season is
shifted with temperature: a warm spring starts the season earlier, a warm autumn ends it later,
and crops develop and ripen earlier. Without this the model would keep the vegetation calendar
of the past in a warmer climate and miss part of the rise in evapotranspiration.

    shift (days) = sensitivity x (mean basin temperature of the last 60 days - its 1981-2010 normal)

Sensitivities are literature values (European phenological records: leaf unfolding about
2.5-5 days earlier per K, leaf colouring about 1 day later per K, cereals about 5 days per K),
not calibrated. The shift is the same over the whole basin.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
REF_FILE = ROOT / "data/model/pheno_ref.npy"
WINDOW = 60
S_SPRING, S_AUTUMN, S_CROP = 4.0, 1.0, 5.0     # days per K
MAX_SHIFT = 30.0
MID = np.array([15.5, 45.0, 74.5, 105.0, 135.5, 166.0, 196.5, 227.5, 258.0, 288.5, 319.0, 349.5])
NATURAL, CROPS, FIXED = 0, 1, 2
CLASS_KIND = np.array([NATURAL, NATURAL, CROPS, CROPS, NATURAL, FIXED])   # forest, grass, crop, drained crop, built-up, water


def _trailing(tb: np.ndarray) -> np.ndarray:
    return pd.Series(tb).rolling(WINDOW, min_periods=1).mean().values


def make_reference(time: pd.DatetimeIndex, tbasin: np.ndarray, start="1981-01-01", end="2010-12-31"):
    """Day-of-year normal of the trailing mean basin temperature; written to data/model/pheno_ref.npy."""
    s = pd.Series(_trailing(tbasin), index=time).loc[start:end]
    ref = s.groupby(s.index.dayofyear).mean().reindex(range(1, 367)).interpolate().values
    ref = pd.Series(np.r_[ref[-15:], ref, ref[:15]]).rolling(31, center=True).mean().values[15:-15]   # smooth
    np.save(REF_FILE, ref.astype(np.float32))
    return ref


def shifts(time: pd.DatetimeIndex, tbasin: np.ndarray) -> np.ndarray:
    """(2, nt) effective day of year for natural vegetation and for crops."""
    ref = np.load(REF_FILE)
    doy = time.dayofyear.values
    anom = _trailing(np.asarray(tbasin, float)) - ref[doy - 1]
    d = doy.astype(float)
    w_spring = np.clip((200.0 - d) / 30.0, 0.0, 1.0)            # 1 until day 170, 0 from day 200
    w_autumn = np.clip((d - 200.0) / 30.0, 0.0, 1.0)            # 0 until day 200, 1 from day 230
    nat = np.clip(S_SPRING * anom * w_spring - S_AUTUMN * anom * w_autumn, -MAX_SHIFT, MAX_SHIFT)
    w_crop = np.clip((244.0 - d) / 31.0, 0.0, 1.0)              # through July, fading out in August
    crop = np.clip(S_CROP * anom * w_crop, -MAX_SHIFT, MAX_SHIFT)
    return np.vstack([np.clip(d + nat, 1.0, 365.0), np.clip(d + crop, 1.0, 365.0)])


def daily_table(table: np.ndarray, time: pd.DatetimeIndex, tbasin: np.ndarray | None) -> np.ndarray:
    """Monthly table (K,12) -> daily (K,nt), read at the temperature-shifted position in the season.
    tbasin None: calendar position (no shift)."""
    d0 = time.dayofyear.values.astype(float)
    eff = np.vstack([d0, d0]) if tbasin is None else shifts(time, tbasin)
    x = np.r_[MID[-1] - 365.0, MID, MID[0] + 365.0]
    out = np.empty((table.shape[0], len(time)), np.float32)
    for k in range(table.shape[0]):
        y = np.r_[table[k, -1], table[k], table[k, 0]]
        kind = CLASS_KIND[k]
        out[k] = np.interp(d0 if kind == FIXED else eff[kind], x, y)
    return out
