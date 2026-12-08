"""Checks behind the rebuilt evaporative demand and the snow term.

    python -m voda.model.demandtest

Writes data/results/tables/
    demand_inputs.csv   humidity, wind, sunshine, temperature and demand by period: the model field and
                        the mean of the long-record stations (April-September)
    demand_pan.csv      measured pan evaporation against the demand variants at the same stations and days
    snow_days.csv       days with snow on the ground, stations against the model, by altitude
The demand variants are data/cache/pet_<A|B|C>.npy (python -m voda.prep.forcing pet) and PET_V1 in forcing.nc.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from . import project
from .basin import Basin

OBS = project.ROOT / "data/interim/obs"
MODEL = project.ROOT / "data/model"
CACHE = project.ROOT / "data/cache"
TAB = project.RES / "tables"
PER = {"1961-1990": ("1961", "1990"), "1991-2002": ("1991", "2002"), "2003-2017": ("2003", "2017"), "2011-2025": ("2011", "2025")}


def _stations():
    return pd.read_parquet(OBS / "stations_clim.parquet").drop_duplicates("WSI").set_index("WSI")


def _nearest(units, st, ids):
    import geopandas as gpd
    g = gpd.GeoSeries(gpd.points_from_xy(st.lon.reindex(ids), st.lat.reindex(ids)), crs=4326).to_crs(3035)
    return cKDTree(np.c_[units.x.values, units.y.values]).query(np.c_[g.x.values, g.y.values])


def inputs() -> pd.DataFrame:
    import xarray as xr
    ds = xr.open_dataset(MODEL / "forcing.nc")
    u = pd.read_parquet(MODEL / "units.parquet").sort_values("uid")
    w = (u.area_km2 / u.area_km2.sum()).values
    time = pd.DatetimeIndex(ds.time.values)
    warm = lambda s: s[(s.index.month >= 4) & (s.index.month <= 9)]      # noqa: E731
    rows = []
    for v, lab in (("H", "relative humidity, %"), ("F", "wind, m/s"), ("SSV", "sunshine, hours a day"), ("T", "temperature, °C"),
                   ("PET_V1", "demand as first built, mm a day"), ("PET", "demand now, mm a day")):
        f = warm(pd.Series((ds[v].values * w[:, None]).sum(0), index=time))
        rows.append(dict(variable=lab, source="model field", n=len(u), **{p: float(f.loc[a:b].mean()) for p, (a, b) in PER.items()}))
        if v.startswith("PET"):
            continue
        d = pd.read_parquet(OBS / f"clim_{v}.parquet")
        ok = d.notna().groupby(d.index.year).mean().gt(0.9)
        long = ok.columns[(ok.loc[1961:1990].sum() >= 27) & (ok.loc[1991:2010].sum() >= 18) & (ok.loc[2011:2025].sum() >= 14)]
        m = warm(d[long].mean(axis=1))
        rows.append(dict(variable=lab, source="long-record stations", n=len(long), **{p: float(m.loc[a:b].mean()) for p, (a, b) in PER.items()}))
    t = pd.DataFrame(rows)
    t["change_pct"] = 100 * (t["2011-2025"] / t["1961-1990"] - 1)
    return t


def pan() -> pd.DataFrame:
    import xarray as xr
    st = _stations()
    V = pd.read_parquet(OBS / "clim_VY.parquet")
    u = pd.read_parquet(MODEL / "units.parquet").sort_values("uid")
    d, i = _nearest(u, st, V.columns)
    index = pd.date_range("1960-01-01", "2025-12-31", freq="D")
    pets = {"before": xr.open_dataset(MODEL / "forcing.nc").PET_V1.values}
    for k, lab in (("A", "interpolation"), ("B", "now"), ("C", "now_wind_constant")):
        pets[lab] = np.load(CACHE / f"pet_{k}.npy", mmap_mode="r")
    rows = []
    for j, s in enumerate(V.columns):
        v = V[s].reindex(index)
        m = (index.month >= 5) & (index.month <= 9) & v.notna().values
        e, l = m & (index >= "1971") & (index <= "1990-12-31"), m & (index >= "2011") & (index <= "2025-12-31")
        if d[j] > 25000 or e.sum() < 600 or l.sum() < 600:
            continue
        row = dict(station=st.name[s], days_1971_1990=int(e.sum()), days_2011_2025=int(l.sum()),
                   pan=100 * (v.values[l].mean() / v.values[e].mean() - 1))
        for k, a in pets.items():
            x = np.asarray(a[i[j]])
            row[k] = 100 * (x[l].mean() / x[e].mean() - 1)
        rows.append(row)
    return pd.DataFrame(rows)


def snow() -> pd.DataFrame:
    b = Basin("1960-01-01", "2025-12-31")
    swe = b.run(project.load_theta(), outputs=("swe",))["swe"]
    st = _stations()
    S = pd.read_parquet(OBS / "clim_SCE.parquet").reindex(b.time)
    ok = S.notna().groupby(S.index.year).mean().gt(0.95)
    long = [s for s in ok.columns[(ok.loc[1961:1990].sum() >= 25) & (ok.loc[2011:2025].sum() >= 12)] if s in st.index]
    d, i = _nearest(b.units, st, long)
    rows = []
    for s, j, dist in zip(long, i, d):
        de = st.elev[s] - b.units.elev.values[j]
        if dist > 8000 or abs(de) > 80:                       # the unit must be near and at the station's altitude
            continue
        o = (S[s] >= 1).astype(float).where(S[s].notna())
        m = pd.Series((swe[j] > 1.0).astype(float), index=b.time).where(S[s].notna())
        row = dict(station=st.name[s], elev=float(st.elev[s]))
        for p, (a, z) in dict(e=("1961", "1990"), l=("2011", "2025")).items():
            ny = o.loc[a:z].notna().sum() / 365.25
            row[f"obs_{a}_{z}"], row[f"model_{a}_{z}"] = o.loc[a:z].sum() / ny, m.loc[a:z].sum() / ny
        rows.append(row)
    t = pd.DataFrame(rows)
    t["band"] = pd.cut(t.elev, [0, 250, 400, 550, 1700], labels=["under 250 m", "250-400 m", "400-550 m", "over 550 m"])
    g = t.groupby("band", observed=True).mean(numeric_only=True).drop(columns="elev")
    g.insert(0, "stations", t.groupby("band", observed=True).size())
    return g


def main():
    for name, f in (("demand_inputs", inputs), ("demand_pan", pan), ("snow_days", snow)):
        t = f()
        t.round(2).to_csv(TAB / f"{name}.csv", index=name == "snow_days")
        print(name)
        print(t.round(1).to_string())
        if name == "demand_pan":
            print("median:", t.median(numeric_only=True).round(1).to_dict())


if __name__ == "__main__":
    main()
