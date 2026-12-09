"""What do the clear-cuts, the rebuilt evaporative demand and the snow cover do to the drying the model misses?

    python -m voda.model.gaptest [cases...]

All cases use the parameters fitted before these changes (calib/theta_before_demand.json), so the table
shows what each change does by itself. A case is a demand variant followed by options joined with '+':

    v1   demand as first built (PET_V1 in forcing.nc)
    A    humidity, wind and sunshine interpolated as departures from station normals
    B    A + radiation scaled with measured global radiation              (the model now)
    C    B + wind held at its 1961-1990 mean (if the measured drop of wind were instrumental)
    +cut[c]    clear-cuts on the forest class, c = share of evaporation missing on a fresh clear-cut
    +snow[e]   evaporative demand under a snow cover reduced to the share e

Every demand variant is scaled per unit to the 1981-2010 mean of v1, so only its course over time differs.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from . import core, foresttest as F, params, project, validate as V
from .basin import Basin
from ..prep import veg_history as VH

TAB = project.RES / "tables"
CACHE = project.RES.parent / "cache"
MODEL = project.RES.parent / "model"
PERIODS = {"1991-2002": ("1991", "2002"), "2003-2017": ("2003", "2017"), "2011-2025": ("2011", "2025"), "2019-2025": ("2019", "2025")}
DEFAULT_CASES = ["v1", "v1+cut", "A", "B", "C", "v1+snow", "B+snow", "B+snow+cut", "C+snow+cut"]


FLOOD_YEARS = (2013, 2020, 2024)      # large summer floods (June 2013, June and October 2020, September 2024)

def old_theta():
    d = json.loads((MODEL / "calib" / "theta_before_demand.json").read_text())["theta"]
    th = np.array([d.get(n, df) for n, df in zip(params.NAMES, params.DEFAULT)])
    th[params.NAMES.index("esnow")] = 1.0
    return th


def demand(b, name):
    import xarray as xr
    t0 = int((b.time[0] - pd.Timestamp("1960-01-01")).days)
    if not hasattr(b, "_pet_v1"):
        ds = xr.open_dataset(MODEL / "forcing.nc")
        b._pet_v1 = np.ascontiguousarray(ds.PET_V1.values[:, t0:t0 + len(b.time)], np.float32)
        ds.close()
    if name == "v1":
        return dict(P=b.P, T=b.T, PET=b._pet_v1)
    pet = np.array(np.load(CACHE / f"pet_{name}.npy", mmap_mode="r")[:, t0:t0 + len(b.time)], np.float32)
    ref = (b.time.year >= 1981) & (b.time.year <= 2010)
    pet *= (b._pet_v1[:, ref].mean(1) / pet[:, ref].mean(1))[:, None].astype(np.float32)
    return dict(P=b.P, T=b.T, PET=pet)


def veg_without_cut(b):
    veg = b.veg.copy()
    veg[:, core.FOREST] /= VH.clearcut(b.veg_years, b.units.f_forest.values)[:, :, None]
    return veg


def simulate(b, case):
    theta = old_theta()
    name, *opts = case.split("+")
    base = veg_without_cut(b)
    kw = dict(forcing=demand(b, name), veg=base)
    for o in opts:
        if o.startswith("cut"):
            kw["veg"] = VH.with_clearcut(base, b.veg_years, b.units.f_forest.values, c=float(o[3:]) if o[3:] else VH.CUT_ET,
                                         until=int(b.veg_years[-1]))[0]
        elif o.startswith("snow"):
            theta[params.NAMES.index("esnow")] = float(o[4:]) if o[4:] else 0.25
    warm = b.run(theta, tslice=slice(0, 3653), **kw)["state"]
    nat = b.run(theta, outputs=project.OUTPUTS, state=warm, **kw)
    h = project.present_system(b, history=True)
    r = b.run(theta, human=project._routing(h), outputs=project.OUTPUTS, generated=nat, **kw)
    return b.gauge_series(r).loc["1961-01-01":]


def evaluate(b, sims: dict) -> pd.DataFrame:
    obs = V.load_obs_q("1961-01-01", "2025-12-31")
    g = b.gauges.drop_duplicates("id").set_index("id")
    skip = V._artificial(b.gauges)
    L = F.loss_units(b).set_index("uid")
    A = F.upstream(b, b.area)
    cut = F.upstream(b, L[[str(y) for y in range(2018, 2024)]].sum(axis=1).values * b.area) / A
    q355 = lambda x: float(np.nanquantile(x, 1 - 355 / 365.25))      # noqa: E731
    summer = lambda s: s[(s.index.month >= 6) & (s.index.month <= 9)]      # noqa: E731
    rows = []
    for case, sim in sims.items():
        long, cs = [], []
        for i in obs.columns:
            if i not in sim or i in skip or i not in g.index:
                continue
            o, s = obs[i], sim[i].where(obs[i].notna().values)
            a = o.loc["1961":"1990"]
            if a.notna().sum() >= 25 * 365:
                row = dict(runoff_mm=float(a.mean()) * 86400 * 365.25 / (g.area_km2[i] * 1e6) * 1000)
                for nm, (y0, y1) in PERIODS.items():
                    z = o.loc[y0:y1]
                    if z.notna().sum() >= 0.8 * len(z):
                        for k, f in (("mean", lambda x: x.mean()), ("summer", lambda x: summer(x).mean()), ("q355", q355)):
                            row[f"obs_{k}_{nm}"] = 100 * (f(z) / max(f(a), 1e-6) - 1)
                            row[f"sim_{k}_{nm}"] = 100 * (f(s.loc[y0:y1]) / max(f(s.loc["1961":"1990"]), 1e-6) - 1)
                long.append(row)
            o1, o2 = o.loc["2003":"2017"], o.loc["2019":"2025"]
            if o1.notna().sum() >= 12 * 365 and o2.notna().sum() >= 6 * 365:
                r = lambda f: 100 * ((f(o2) / max(f(o1), 1e-6)) / max(f(s.loc["2019":"2025"]) / max(f(s.loc["2003":"2017"]), 1e-6), 1e-6) - 1)      # noqa: E731
                cs.append(dict(cut=cut[int(g.uid[i])], mean=r(lambda x: x.mean()), summer=r(lambda x: summer(x).mean())))
        t, c = pd.DataFrame(long), pd.DataFrame(cs)
        row = dict(case=case, n=len(t))
        for nm in PERIODS:
            for k in ("mean", "summer", "q355"):
                row[f"{k}_{nm}"] = t[f"sim_{k}_{nm}"].median()
                row[f"gap_{k}_{nm}"] = (t[f"obs_{k}_{nm}"] - t[f"sim_{k}_{nm}"]).median()
            row[f"gap_mm_{nm}"] = ((t[f"obs_mean_{nm}"] - t[f"sim_mean_{nm}"]) / 100 * t.runoff_mm).median()
        for k in ("mean", "summer"):
            row[f"cut_rho_{k}"] = spearmanr(c.cut, c[k])[0]
            row[f"cut_slope_{k}"] = np.polyfit(c.cut, c[k].clip(-80, 80), 1)[0]
            q = c.groupby(pd.qcut(c.cut, 4, labels=False))[k].median()
            row[f"cut_q1_{k}"], row[f"cut_q4_{k}"] = q.iloc[0], q.iloc[-1]
        rows.append(row)
        if case == list(sims)[0]:
            o = dict(case="measured", n=len(t))
            for nm in PERIODS:
                for k in ("mean", "summer", "q355"):
                    o[f"{k}_{nm}"] = t[f"obs_{k}_{nm}"].median()
            rows.insert(0, o)
    return pd.DataFrame(rows).set_index("case")


def blocks(sim=None, name="gap_blocks.csv") -> pd.DataFrame:
    """Measured against modelled flow in five-year blocks, relative to 1961-1990 (%), for the year and
    the four seasons; median of the gauges with long records. sim: daily series at gauges (default: the
    historical run of the model as it is, data/results/hist_gauges_daily_actual.parquet)."""
    b = Basin("2020-01-01", "2020-12-31")
    sim = pd.read_parquet(project.RES / "hist_gauges_daily_actual.parquet").loc["1961-01-01":] if sim is None else sim
    obs = V.load_obs_q("1961-01-01", "2025-12-31")
    g = b.gauges.drop_duplicates("id").set_index("id")
    skip = V._artificial(b.gauges)
    ids = [i for i in obs.columns if i in g.index and i in sim and i not in skip
           and obs[i].loc["1961":"1990"].notna().sum() >= 25 * 365 and obs[i].loc["1991":"2025"].notna().sum() >= 30 * 365]
    o = obs[ids]
    s = sim[ids].reindex(o.index).where(o.notna().values)
    out = {}
    for nm, ms in dict(year=range(1, 13), winter=(12, 1, 2), spring=(3, 4, 5), summer=(6, 7, 8), autumn=(9, 10, 11)).items():
        m = np.isin(o.index.month, list(ms))
        blk = ((o.index.year - 1961) // 5)[m]
        r = o[m].groupby(blk).mean() / s[m].groupby(blk).mean()
        r = r / r.iloc[:6].mean()
        out[nm] = 100 * (r.median(axis=1) - 1)
    t = pd.DataFrame(out)
    t.index = [f"{1961 + 5 * k}-{min(1965 + 5 * k, 2025)}" for k in t.index]
    t.index.name = "years"
    t.attrs["n"] = len(ids)
    if name:
        t.round(1).to_csv(TAB / name)
    return t


def months(sim=None, name="gap_months.csv") -> pd.DataFrame:
    """Change of flow by calendar month, 1961-1990 to 2011-2025 (%), measured and modelled, median of the
    gauges with long records: mean flow, mean flow without the flood years 2013, 2020 and 2024, and the
    typical (median) daily flow. Last columns: September mean flow of 2024 over its 1961-1990 mean."""
    b = Basin("2020-01-01", "2020-12-31")
    sim = pd.read_parquet(project.RES / "hist_gauges_daily_actual.parquet").loc["1961-01-01":] if sim is None else sim
    obs = V.load_obs_q("1961-01-01", "2025-12-31")
    g = b.gauges.drop_duplicates("id").set_index("id")
    skip = V._artificial(b.gauges)
    ids = [i for i in obs.columns if i in g.index and i in sim and i not in skip
           and obs[i].loc["1961":"1990"].notna().sum() >= 25 * 365 and obs[i].loc["2011":"2025"].notna().sum() >= 12 * 365]
    o = obs[ids]
    s = sim[ids].reindex(o.index).where(o.notna().values)

    def ch(x, stat="mean", drop=()):
        a, z = x.loc["1961":"1990"], x.loc["2011":"2025"]
        z = z[~z.index.year.isin(drop)]
        return (100 * (getattr(z.groupby(z.index.month), stat)() / getattr(a.groupby(a.index.month), stat)() - 1)).median(axis=1)

    t = pd.DataFrame(dict(measured=ch(o), model=ch(s), measured_no_flood_years=ch(o, drop=FLOOD_YEARS), model_no_flood_years=ch(s, drop=FLOOD_YEARS),
                          measured_typical=ch(o, "median"), model_typical=ch(s, "median")))
    sep = lambda x: (x[(x.index.year == 2024) & (x.index.month == 9)].mean()      # noqa: E731
                     / x.loc["1961":"1990"][x.loc["1961":"1990"].index.month == 9].mean()).median()
    t["sep_2024_measured"], t["sep_2024_model"] = sep(o), sep(s)
    t.index.name = "month"
    t.attrs["n"] = len(ids)
    if name:
        t.round(2).to_csv(TAB / name)
    return t


def main(cases):
    import time
    b = Basin("1960-01-01", "2025-12-31")
    sims = {}
    for c in cases:
        t0 = time.time()
        sims[c] = simulate(b, c)
        print(c, f"{time.time() - t0:.0f} s", flush=True)
    t = evaluate(b, sims)
    f = TAB / "gap_test.csv"
    if f.exists() and cases != DEFAULT_CASES:
        old = pd.read_csv(f, index_col=0)
        t = pd.concat([old[~old.index.isin(t.index)], t])
    t.round(3).to_csv(f)
    pd.set_option("display.width", 250)
    cols = [c for c in t.columns if c.startswith(("mean_2011", "q355_2011", "gap_mean", "gap_mm", "gap_q355_2011", "cut_"))]
    print(t[cols].round(1).T.to_string())


if __name__ == "__main__":
    if sys.argv[1:] == ["blocks"]:
        print(blocks().round(1).to_string())
    elif sys.argv[1:] == ["months"]:
        print(months().round(1).to_string())
    else:
        main(sys.argv[1:] or DEFAULT_CASES)
