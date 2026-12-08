"""Is the fall of measured wind real? Station wind against ERA5 reanalysis wind.

    python -m voda.model.windtest

ERA5 does not use anemometers on land, so it does not see a change of instruments. It also does
not see trees and buildings growing around a station. Writes to data/results/tables:
  wind_periods.csv    yearly wind of the long-record stations and of ERA5 at the same places, by period
  wind_stations.csv   per station: change, and the largest step of the station/ERA5 ratio (year, size)
  wind_yearly.csv     yearly series (stations, ERA5, ratio)
  wind_groups.csv     change by kind of station (professional / climatological), exposure, relocation
  wind_test.csv       the model with the wind of the professional stations (python -m voda.model.windtest model)
and data/model/wind_factor.csv (python -m voda.model.windtest demand).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OBS = ROOT / "data/interim/obs"
TAB = ROOT / "data/results/tables"
PER = {"1961-1990": (1961, 1990), "1991-2002": (1991, 2002), "2003-2010": (2003, 2010), "2011-2025": (2011, 2025)}


def load():
    import xarray as xr
    st = pd.read_parquet(OBS / "stations_clim.parquet").drop_duplicates("WSI").set_index("WSI")
    F = pd.read_parquet(OBS / "clim_F.parquet").loc["1961":"2025"]
    ok = F.notna().groupby(F.index.year).sum() >= 330
    long = [s for s in ok.columns[(ok.loc[1961:1990].sum() >= 27) & (ok.loc[1991:2010].sum() >= 18) & (ok.loc[2011:2025].sum() >= 14)] if s in st.index]
    e = xr.open_dataset(ROOT / "data/interim/climate/era5_daily_domain.nc").ws10_mean.sel(time=slice("1961", "2025"))
    E = {}
    for s in long:
        E[s] = e.sel(latitude=st.lat[s], longitude=st.lon[s], method="nearest").to_series()
    E = pd.DataFrame(E).reindex(F.index)
    F = F[long]
    E = E.where(F.notna())                       # same days
    fy = F.groupby(F.index.year).mean().where(ok[long])
    ey = E.groupby(E.index.year).mean().where(ok[long])
    return st.loc[long], fy, ey


def step(r: pd.Series):
    """Largest single step of a yearly series (log ratio): year, size in %, and how much of the
    variance one step explains compared with a straight line."""
    y = np.log(r.dropna()); n = len(y)
    best = (None, 0.0, np.inf)
    for k in range(5, n - 5):
        a, b = y.iloc[:k].mean(), y.iloc[k:].mean()
        sse = ((y.iloc[:k] - a) ** 2).sum() + ((y.iloc[k:] - b) ** 2).sum()
        if sse < best[2]:
            best = (int(y.index[k]), 100 * (np.exp(b - a) - 1), sse)
    x = y.index.values.astype(float)
    p = np.polyfit(x, y.values, 1)
    sse_line = ((y.values - np.polyval(p, x)) ** 2).sum()
    sst = ((y - y.mean()) ** 2).sum()
    return best[0], best[1], 1 - best[2] / sst, 1 - sse_line / sst


def main():
    st, fy, ey = load()
    ratio = fy / ey
    m = lambda d, a, b: d.loc[a:b].mean()          # noqa: E731
    rows = []
    for nm, d in (("stations", fy), ("ERA5 at the stations", ey), ("stations / ERA5", ratio)):
        med = d.median(axis=1)
        r = dict(series=nm, n=d.shape[1], **{p: float(m(med, a, b)) for p, (a, b) in PER.items()})
        r["change_pct"] = 100 * (r["2011-2025"] / r["1961-1990"] - 1)
        r["median_station_change_pct"] = float((100 * (m(d, 2011, 2025) / m(d, 1961, 1990) - 1)).median())
        rows.append(r)
    P = pd.DataFrame(rows).round(3); P.to_csv(TAB / "wind_periods.csv", index=False)
    S = []
    for s in fy.columns:
        yr, size, r2s, r2l = step(ratio[s])
        S.append(dict(station=st["name"][s] if "name" in st else s, alt=float(st.alt[s]) if "alt" in st else np.nan,
                      station_change=100 * (m(fy[s], 2011, 2025) / m(fy[s], 1961, 1990) - 1),
                      era5_change=100 * (m(ey[s], 2011, 2025) / m(ey[s], 1961, 1990) - 1),
                      step_year=yr, step_pct=size, r2_step=r2s, r2_line=r2l, corr_yearly=float(fy[s].corr(ey[s]))))
    S = pd.DataFrame(S).round(2); S.to_csv(TAB / "wind_stations.csv", index=False)
    Y = pd.DataFrame(dict(stations=fy.median(axis=1), era5=ey.median(axis=1), ratio=ratio.median(axis=1), n=fy.notna().sum(axis=1))).round(3)
    Y.to_csv(TAB / "wind_yearly.csv")
    # the same by kind of station, by exposure, and with a series that single steps cannot move
    def fd(d):
        dl = np.log(d).diff().median(axis=1)
        x = np.exp(dl.fillna(0).cumsum())
        return x / x.loc[1961:1990].mean()
    pro = fy.columns.str.startswith("0-20000-")
    w0 = m(fy, 1961, 1990)
    moved = (np.hypot(st.lon_sd * 72e3, st.lat_sd * 111e3) > 50) | ((st.elev_max - st.elev_min) > 3)
    groups = {"all long-record stations": np.ones(len(pro), bool), "professional (synoptic)": pro, "climatological": ~pro,
              "calmest quarter": (w0 <= w0.quantile(.25)).values, "middle half": ((w0 > w0.quantile(.25)) & (w0 < w0.quantile(.75))).values,
              "windiest quarter": (w0 >= w0.quantile(.75)).values, "moved at least once": moved.values, "never moved": ~moved.values}
    G = []
    for nm, k in groups.items():
        c = fy.columns[k]; ch = 100 * (m(fy[c], 2011, 2025) / m(fy[c], 1961, 1990) - 1)
        G.append(dict(group=nm, n=len(c), wind_1961_1990=float(w0[c].median()), change_median=float(ch.median()), change_q25=float(ch.quantile(.25)),
                      change_q75=float(ch.quantile(.75)), change_step_robust=float(100 * (fd(fy[c]).loc[2011:2025].mean() - 1)),
                      era5_change=float((100 * (m(ey[c], 2011, 2025) / m(ey[c], 1961, 1990) - 1)).median())))
    G = pd.DataFrame(G).round(2); G.to_csv(TAB / "wind_groups.csv", index=False)
    print(G.to_string())
    print(P.to_string())
    print("stations falling more than ERA5 by 10 points or more:", int(((S.station_change - S.era5_change) < -10).sum()), "of", len(S))
    print("step explains more than a line:", int((S.r2_step > S.r2_line).sum()), "| median r2 step", S.r2_step.median(), "line", S.r2_line.median())
    print("step years:", S.step_year.value_counts().sort_index().to_dict())
    print("step size by sign: down", int((S.step_pct < -5).sum()), "up", int((S.step_pct > 5).sum()), "small", int((S.step_pct.abs() <= 5).sum()))
    print(S.sort_values("step_pct").head(8).to_string()); print(S.sort_values("step_pct").tail(5).to_string())
    print(Y.loc[[1965, 1975, 1985, 1995, 2000, 2003, 2006, 2010, 2015, 2020, 2024]].T.to_string())


def wind_factor(index=None) -> pd.Series:
    """Yearly factor that brings the wind field of the model to the course of the professional
    (synoptic) stations: their median, each relative to its own 1961-1990, over the same for the
    model field; five-year means. Written to data/model/wind_factor.csv."""
    st, fy, ey = load()
    syn = fy.columns[fy.columns.str.startswith("0-20000-")]
    rel = lambda d: (d / d.loc[1961:1990].mean()).median(axis=1)      # noqa: E731
    F = np.load(ROOT / "data/cache/met_F.npy", mmap_mode="r")
    days = pd.date_range("1960-01-01", periods=F.shape[1], freq="D")
    u = pd.read_parquet(ROOT / "data/model/units.parquet").sort_values("uid")
    w = (u.area_km2 / u.area_km2.sum()).values.astype(np.float32)
    fld = pd.Series(np.asarray(F[::7]).mean(0) if False else (w[:, None] * np.asarray(F)).sum(0), index=days)
    fld = fld.groupby(days.year).mean(); fld = fld / fld.loc[1961:1990].mean()
    sm = lambda x: x.rolling(5, center=True, min_periods=3).mean()      # noqa: E731
    t = pd.DataFrame(dict(professional=sm(rel(fy[syn])), all_stations=sm(rel(fy)), era5=sm(rel(ey)), model_field=sm(fld.loc[1961:2025])))
    t["factor"] = (t.professional / t.model_field)
    t.loc[:1990, "factor"] = 1.0
    t.index.name = "year"
    t.round(4).to_csv(ROOT / "data/model/wind_factor.csv")
    f = t.factor.reindex(range(1960, 2026)).bfill().ffill()
    return f if index is None else pd.Series(f.reindex(index.year).values, index=index)


def demand():
    """Evaporative demand with the wind following the professional stations -> data/cache/pet_D.npy."""
    import xarray as xr
    from ..prep.forcing import radiation_factor
    from ..prep.pet import penman_monteith
    C = ROOT / "data/cache"
    units = pd.read_parquet(ROOT / "data/model/units.parquet")
    attrs = pd.read_parquet(ROOT / "data/model/unit_attrs.parquet")
    units = units.merge(attrs[["uid", "elev"]], on="uid").sort_values("uid")
    ds = xr.open_dataset(ROOT / "data/model/forcing.nc")
    index = pd.DatetimeIndex(ds.time.values)
    T, TMI, TMA = (np.asarray(ds[v].values, np.float32) for v in ("T", "TMI", "TMA"))
    H, F, S = (np.load(C / f"met_{e}.npy", mmap_mode="r") for e in ("H", "F", "SSV"))
    rf = radiation_factor(index); wf = wind_factor(index).values.astype(np.float32)
    doy = index.dayofyear.values
    pet = np.empty_like(T)
    for i in range(0, len(units), 400):
        sl = slice(i, i + 400)
        pet[sl] = penman_monteith(T[sl], TMI[sl], TMA[sl], units.elev.values[sl, None], units.lat.values[sl, None], doy,
                                  rh=np.clip(np.asarray(H[sl]), 20, 100), wind10=np.asarray(F[sl]) * wf[None, :], sunshine=np.asarray(S[sl]),
                                  rs_factor=np.asarray(rf)[None, :])
    np.save(C / "pet_D.npy", pet)
    w = units.area_km2.values / units.area_km2.sum()
    for nm, x in (("model now", np.asarray(ds.PET.values)), ("wind of professional stations", pet)):
        yr = pd.Series((x * w[:, None]).sum(0), index=index).groupby(index.year).sum()
        print(nm, {p: round(float(yr.loc[a:b].mean())) for p, (a, b) in PER.items()}, "change %", round(100 * (yr.loc[2011:2025].mean() / yr.loc[1961:1990].mean() - 1), 1))


def model(*theta_files):
    """History with the corrected demand, for the fitted parameters and for refits made with it
    (theta files in data/model/calib). Writes wind_test.csv."""
    import json
    import os
    from . import gaptest as G, metrics as M, params, project, validate as V
    from .basin import Basin
    obs = V.load_obs_q("1961-01-01", "2025-12-31")
    sims = {"model now": pd.read_parquet(project.RES / "hist_gauges_daily_actual.parquet").loc["1961-01-01":]}
    os.environ["VODA_PET"] = str(ROOT / "data/cache/pet_D.npy")
    b = Basin("1960-01-01", "2025-12-31")
    for f in ("theta.json",) + tuple(theta_files):
        d = json.loads((ROOT / "data/model/calib" / f).read_text())["theta"]
        theta = np.array([d.get(nm, df) for nm, df in zip(params.NAMES, params.DEFAULT)])
        warm = b.run(theta, tslice=slice(0, 3653))["state"]
        nat = b.run(theta, outputs=project.OUTPUTS, state=warm)
        r = b.run(theta, human=project._routing(project.present_system(b, history=True)), outputs=project.OUTPUTS, generated=nat)
        nm = "corrected wind, " + ("same parameters" if f == "theta.json" else f.replace("theta_", "").replace(".json", "").replace("_", " "))
        sims[nm] = b.gauge_series(r).loc["1961-01-01":]
        w = b.area / b.area.sum(); t = r["time"]
        ro = pd.Series((nat["runoff"] * w[:, None]).sum(0), index=t).groupby(t.year).sum()
        print(nm, "basin runoff mm", round(ro.loc[1961:1990].mean(), 1), round(ro.loc[2011:2025].mean(), 1), flush=True)
    ev = G.evaluate(b, sims)
    rows = []
    for nm, sim in sims.items():
        r = dict(case=nm)
        for k, (a, e) in dict(kge_1981_2010=("1981", "2010"), kge_1962_1980=("1962", "1980"), kge_2011_2025=("2011", "2025")).items():
            v = [M.kge(sim[i].loc[a:e].values, obs[i].loc[a:e].values) for i in obs.columns if i in sim and obs[i].loc[a:e].notna().sum() > 3650]
            r[k] = float(np.nanmedian(v))
        bl = G.blocks(sim, name=None)
        for y in bl.index[6:]:
            r["gap_" + y] = float(bl.loc[y, "year"])
        rows.append(r)
    keep = {"mean_2011-2025": "mean_flow_change", "summer_2011-2025": "summer_flow_change", "q355_2011-2025": "q355_change"}
    out = ev[list(keep)].rename(columns=keep).join(pd.DataFrame(rows).set_index("case")).round(3)
    out.to_csv(TAB / "wind_test.csv")
    print(out.T.to_string())


if __name__ == "__main__":
    import sys
    {"main": main, "demand": demand, "model": model}[sys.argv[1] if len(sys.argv) > 1 else "main"](*sys.argv[2:])
