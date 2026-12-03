"""Goodness-of-fit and hydrological signature metrics (NaN-aware, numpy)."""
from __future__ import annotations

import numpy as np


def _pair(sim, obs):
    m = np.isfinite(sim) & np.isfinite(obs)
    return np.asarray(sim, float)[m], np.asarray(obs, float)[m]


def kge(sim, obs, transform=None):
    """Kling-Gupta efficiency (2012 variant with CV ratio). transform: None | 'sqrt' | 'log'."""
    s, o = _pair(sim, obs)
    if len(o) < 30:
        return np.nan
    if transform == "sqrt":
        s, o = np.sqrt(np.clip(s, 0, None)), np.sqrt(np.clip(o, 0, None))
    elif transform == "log":
        eps = 0.01 * max(o.mean(), 1e-9)
        s, o = np.log(np.clip(s, 0, None) + eps), np.log(np.clip(o, 0, None) + eps)
    if o.std() == 0 or s.std() == 0 or o.mean() == 0:
        return np.nan
    r = np.corrcoef(s, o)[0, 1]
    beta = s.mean() / o.mean()
    gamma = (s.std() / s.mean()) / (o.std() / o.mean()) if s.mean() != 0 else np.nan
    return 1 - np.sqrt((r - 1) ** 2 + (beta - 1) ** 2 + (gamma - 1) ** 2)


def kge_parts(sim, obs):
    s, o = _pair(sim, obs)
    if len(o) < 30 or o.std() == 0 or s.std() == 0:
        return np.nan, np.nan, np.nan
    return np.corrcoef(s, o)[0, 1], s.mean() / o.mean(), s.std() / o.std()


def nse(sim, obs, log=False):
    s, o = _pair(sim, obs)
    if len(o) < 30:
        return np.nan
    if log:
        eps = 0.01 * max(o.mean(), 1e-9)
        s, o = np.log(np.clip(s, 0, None) + eps), np.log(np.clip(o, 0, None) + eps)
    den = ((o - o.mean()) ** 2).sum()
    return 1 - ((s - o) ** 2).sum() / den if den > 0 else np.nan


def pbias(sim, obs):
    s, o = _pair(sim, obs)
    return 100 * (s.sum() - o.sum()) / o.sum() if len(o) and o.sum() != 0 else np.nan


def q_exceed(x, days=355):
    """m-day discharge: flow exceeded on `days` days of an average year (Q355 ~ 97.3 % exceedance)."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return np.quantile(x, 1 - days / 365.25) if len(x) else np.nan


def summary(sim, obs):
    return dict(
        kge=kge(sim, obs), kge_sqrt=kge(sim, obs, "sqrt"), kge_log=kge(sim, obs, "log"),
        nse=nse(sim, obs), nse_log=nse(sim, obs, log=True), pbias=pbias(sim, obs),
        q355_sim=q_exceed(_pair(sim, obs)[0]), q355_obs=q_exceed(_pair(sim, obs)[1]),
        n=int((np.isfinite(sim) & np.isfinite(obs)).sum()),
    )


def mann_kendall_sen(y):
    """Mann-Kendall Z and Sen slope per step for a 1-D series (NaNs dropped, no tie correction beyond variance)."""
    y = np.asarray(y, float)
    idx = np.where(np.isfinite(y))[0]
    y = y[idx]
    n = len(y)
    if n < 8:
        return np.nan, np.nan
    d = y[None, :] - y[:, None]
    iu = np.triu_indices(n, 1)
    s = np.sign(d[iu]).sum()
    var = n * (n - 1) * (2 * n + 5) / 18.0
    z = (s - np.sign(s)) / np.sqrt(var) if s != 0 else 0.0
    slopes = d[iu] / (idx[None, :] - idx[:, None])[iu]
    return z, np.median(slopes)
