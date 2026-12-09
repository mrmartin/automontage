"""Large rain floods: is the model short of rain, or short of runoff from the rain it has?

    python -m voda.model.floodtest events                       flood_events.csv, flood_gauges.csv, flood_by_rain.csv
    python -m voda.model.floodtest trial calib_flood/theta.json  flood_test.csv (other parameter sets against the model)

For every flood and every gauge the catchment rainfall of the model's field is compared with two
other rainfall products (ERA5 reanalysis, 0.25 deg; E-OBS station grid, 0.1 deg), and the measured
flood volume with the modelled one. Flood volume = flow above the level of the five days before the
rain, summed from the first rain day to 15 days after the last, in mm over the catchment.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import project, validate as V
from .basin import Basin
from .foresttest import upstream

TAB = project.RES / "tables"
CLIM = project.RES.parent / "interim" / "climate"
MODEL = project.RES.parent / "model"

# first and last day of the rain
EVENTS = {
    "July 1997": ("1997-07-04", "1997-07-22"),
    "August 2002": ("2002-08-06", "2002-08-14"),
    "May-June 2010": ("2010-05-12", "2010-06-04"),
    "June 2013": ("2013-05-29", "2013-06-26"),
    "June 2020": ("2020-06-07", "2020-06-30"),
    "October 2020": ("2020-10-10", "2020-10-16"),
    "September 2024": ("2024-09-11", "2024-09-16"),
}
TAIL = 15          # days of flood volume after the last rain day
MIN_RAIN = 60.0    # mm in the catchment for a gauge to count in an event


def _unit_rain(b, a, z):
    """Rain sums of every unit in the padded window, mm: model field, ERA5, E-OBS."""
    import xarray as xr
    a, z = pd.Timestamp(a) - pd.Timedelta(days=1), pd.Timestamp(z) + pd.Timedelta(days=1)
    out = {}
    f = xr.open_dataset(MODEL / "forcing.nc")
    out["model"] = f.P.sel(time=slice(a, z)).values.sum(1)
    f.close()
    for name, fn, var in (("era5", "era5_daily_domain.nc", "tp_sum"), ("eobs", "eobs_rr_domain.nc", "rr")):
        d = xr.open_dataset(CLIM / fn)
        i = np.abs(d.latitude.values[:, None] - b.units.lat.values[None, :]).argmin(0)
        j = np.abs(d.longitude.values[:, None] - b.units.lon.values[None, :]).argmin(0)
        out[name] = d[var].sel(time=slice(a, z)).values[:, i, j].sum(0)
        d.close()
    return out


def _volume(q, a, z, area):
    """Flood volume (mm) and peak (m3/s) of a table of daily flows, columns = gauges."""
    a, z = pd.Timestamp(a), pd.Timestamp(z)
    before = q.loc[a - pd.Timedelta(days=6):a - pd.Timedelta(days=2)].mean()
    w = q.loc[a:z + pd.Timedelta(days=TAIL)]
    vol = (w - before).clip(lower=0).sum() * 86.4 / area
    vol[w.isna().any() | before.isna()] = np.nan
    return vol, w.max(), before


def events(sim=None, name="flood"):
    b = Basin("2020-01-01", "2020-12-31")
    g = b.gauges.drop_duplicates("id").set_index("id")
    skip = V._artificial(b.gauges)
    obs = V.load_obs_q("1996-01-01", "2025-12-31")
    sim = pd.read_parquet(project.RES / "hist_gauges_daily_actual.parquet") if sim is None else sim
    ids = [i for i in obs.columns if i in g.index and i in sim and i not in skip and not str(i).startswith("ehyd")
           and g.area_km2[i] > 0]
    obs, sim = obs[ids], sim[ids].reindex(obs.index)
    area = g.area_km2[ids].astype(float)
    uid = g.uid[ids].astype(int).values
    A = upstream(b, b.area.astype(float))
    rows = []
    for ev, (a, z) in EVENTS.items():
        rain = {k: pd.Series((upstream(b, v * b.area) / A)[uid], index=ids) for k, v in _unit_rain(b, a, z).items()}
        vo, po, bo = _volume(obs, a, z, area)
        vs, ps, _ = _volume(sim, a, z, area)
        d = pd.DataFrame(dict(event=ev, gauge=g.name[ids], river=g.river[ids], area_km2=area.round(0),
                              rain_model=rain["model"], rain_era5=rain["era5"], rain_eobs=rain["eobs"],
                              flood_measured=vo, flood_model=vs, peak_measured=po, peak_model=ps))
        rows.append(d[(d.rain_model >= MIN_RAIN) & d.flood_measured.notna() & (d.flood_measured >= 5)])
    G = pd.concat(rows).rename_axis("id").reset_index()
    G["share_measured"] = G.flood_measured / G.rain_model
    G["share_model"] = G.flood_model / G.rain_model
    G.round(2).to_csv(TAB / f"{name}_gauges.csv", index=False)
    med = lambda c: (c, "median")      # noqa: E731
    E = G.groupby("event", sort=False).agg(
        gauges=("id", "size"), rain_model=med("rain_model"), rain_era5=med("rain_era5"), rain_eobs=med("rain_eobs"),
        flood_measured=med("flood_measured"), flood_model=med("flood_model"),
        share_measured=med("share_measured"), share_model=med("share_model"))
    E["model_to_measured_volume"] = G.groupby("event", sort=False).apply(
        lambda x: np.exp(np.log(x.flood_model.clip(lower=0.5) / x.flood_measured).median()))
    E["model_to_measured_peak"] = G.groupby("event", sort=False).apply(
        lambda x: np.exp(np.log(x.peak_model / x.peak_measured).median()))
    E["total_measured_mm"] = G.groupby("event", sort=False).apply(lambda x: np.average(x.flood_measured, weights=x.area_km2))
    E["total_model_mm"] = G.groupby("event", sort=False).apply(lambda x: np.average(x.flood_model, weights=x.area_km2))
    E["more_flood_than_rain"] = G.groupby("event", sort=False).apply(lambda x: int((x.share_measured > 0.9).sum()))
    E.round(2).to_csv(TAB / f"{name}_events.csv")
    print(E.round(2).T.to_string())
    # by size of the event at the gauge: does the shortfall grow with the rain?
    G["rain_class"] = pd.cut(G.rain_model, [0, 80, 120, 180, 1000], labels=["60-80", "80-120", "120-180", "over 180"])
    C = G.groupby("rain_class", observed=True).agg(
        cases=("id", "size"), share_measured=med("share_measured"), share_model=med("share_model"),
        era5_to_model=("rain_era5", lambda x: np.nan), eobs_to_model=("rain_eobs", lambda x: np.nan))
    C["era5_to_model"] = G.groupby("rain_class", observed=True).apply(lambda x: (x.rain_era5 / x.rain_model).median())
    C["eobs_to_model"] = G.groupby("rain_class", observed=True).apply(lambda x: (x.rain_eobs / x.rain_model).median())
    C.round(2).to_csv(TAB / f"{name}_by_rain.csv")
    print(C.round(2).to_string())
    return G


def trial(*theta_files):
    """History with other parameter sets (paths below data/model, e.g. calib_flood/theta.json), compared
    with the model's stored run: floods, fit by period, change of flow, five-year blocks. Writes flood_test.csv
    and keeps the daily series in data/cache/flood_trial_<n>.parquet."""
    import contextlib
    import io
    import json
    from . import gaptest as G, metrics as M, params
    obs = V.load_obs_q("1961-01-01", "2025-12-31")
    sims = {"model now": pd.read_parquet(project.RES / "hist_gauges_daily_actual.parquet").loc["1961-01-01":]}
    b = Basin("1960-01-01", "2025-12-31")
    for n, f in enumerate(theta_files):
        d = json.loads((MODEL / f).read_text())["theta"]
        theta = np.array([d.get(nm, df) for nm, df in zip(params.NAMES, params.DEFAULT)])
        warm = b.run(theta, tslice=slice(0, 3653))["state"]
        nat = b.run(theta, outputs=project.OUTPUTS, state=warm)
        r = b.run(theta, human=project._routing(project.present_system(b, history=True)), outputs=project.OUTPUTS, generated=nat)
        sims[f] = b.gauge_series(r).loc["1961-01-01":]
        sims[f].astype(np.float32).to_parquet(project.RES.parent / "cache" / f"flood_trial_{n}.parquet")
        w = b.area / b.area.sum(); t = r["time"]
        ro = pd.Series((nat["runoff"] * w[:, None]).sum(0), index=t).groupby(t.year).sum()
        print(f, "basin runoff mm 1961-1990, 2011-2025:", round(ro.loc[1961:1990].mean(), 1), round(ro.loc[2011:2025].mean(), 1), flush=True)
    cal = set(pd.read_parquet(MODEL / "calib" / "calib_gauges.parquet").id)
    ev = G.evaluate(b, sims)
    rows = []
    for nm, sim in sims.items():
        r = dict(case=nm)
        for k, (a, e) in dict(kge_1981_2010=("1981", "2010"), kge_1962_1980=("1962", "1980"), kge_2011_2025=("2011", "2025")).items():
            for grp, test in (("fitted", lambda i: i in cal), ("other", lambda i: i not in cal)):
                v = [M.kge(sim[i].loc[a:e].values, obs[i].loc[a:e].values) for i in obs.columns
                     if i in sim and test(i) and obs[i].loc[a:e].notna().sum() > 3650]
                r[f"{k}_{grp}"] = float(np.nanmedian(v))
        bl = G.blocks(sim, name=None)
        for y in bl.index[6:]:
            r["gap_" + y] = float(bl.loc[y, "year"])
        with contextlib.redirect_stdout(io.StringIO()):
            events(sim=sim, name="flood_trial")
        E = pd.read_csv(TAB / "flood_trial_events.csv", index_col=0)
        for e_ in E.index:
            r["volume " + e_] = E.model_to_measured_volume[e_]
            r["peak " + e_] = E.model_to_measured_peak[e_]
        rows.append(r)
    for f_ in ("flood_trial_events.csv", "flood_trial_gauges.csv", "flood_trial_by_rain.csv"):
        (TAB / f_).unlink(missing_ok=True)
    keep = {"mean_2011-2025": "mean_flow_change", "summer_2011-2025": "summer_flow_change", "q355_2011-2025": "q355_change"}
    out = ev[list(keep)].rename(columns=keep).join(pd.DataFrame(rows).set_index("case")).round(3)
    out.to_csv(TAB / "flood_test.csv")
    print(out.T.to_string())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "events"
    {"events": events, "trial": trial}[cmd](*sys.argv[2:])
