"""Daily meteorological forcing per catchment unit from station observations.

    python -m voda.prep.forcing

Method (per variable):
  * P     : daily ratio to the station's monthly normal, inverse-distance weighted from the
            nearest available stations, multiplied by the unit's normal. Normals come from a
            per-month regression of station normals on elevation and position plus IDW of the
            regression residuals, so orography is carried by the climatology and the day-to-day
            pattern by the ratios.
  * T, TMA, TMI : same with additive anomalies (the regression gives the monthly lapse rate).
  * H (rel. humidity): anomalies, F (wind), SSV (sunshine): ratios to the station normals, like
            temperature and precipitation, so that stations entering and leaving do not move the field.
  * PET   : FAO-56 Penman-Monteith from the above (voda.prep.pet). Radiation from sunshine
            (Angstrom), scaled year by year with measured global radiation (radiation_factor).
            The file also keeps PET_V1, the demand as first built (raw interpolation, no scaling).

Stations: ČHMÚ (Czechia + buffer); outside Czechia the network is completed with Austrian
eHYD stations and E-OBS grid cells used as pseudo-stations (only cells whose centre lies
outside Czechia), so that the Austrian and Slovak units are not extrapolated.

Output: data/model/forcing.nc  (unit, time) float32: P, T, TMI, TMA, PET, plus H, F, SSV
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit, prange
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
OBS = ROOT / "data/interim/obs"
MODEL = ROOT / "data/model"
START, END = "1960-01-01", "2025-12-31"
REF = ("1991-01-01", "2020-12-31")
NNB = 40


@njit(parallel=True, cache=True)
def _idw(D, nb_idx, nb_w, k, out):
    """D (ns, nt) with NaN; nb_idx/nb_w (nu, nnb) sorted by distance; first k available neighbours."""
    nu, nnb = nb_idx.shape
    nt = D.shape[1]
    for u in prange(nu):
        for t in range(nt):
            sw = 0.0
            sv = 0.0
            c = 0
            for j in range(nnb):
                v = D[nb_idx[u, j], t]
                if v == v:
                    w = nb_w[u, j]
                    sw += w
                    sv += w * v
                    c += 1
                    if c == k:
                        break
            out[u, t] = sv / sw if c > 0 else np.nan


def neighbours(sx, sy, ux, uy, nnb=NNB, power=2.0, d0=2000.0):
    tree = cKDTree(np.c_[sx, sy])
    nnb = min(nnb, len(sx))
    d, i = tree.query(np.c_[ux, uy], k=nnb)
    w = 1.0 / (d + d0) ** power
    return i.astype(np.int32), w.astype(np.float64)


def monthly_normals(df: pd.DataFrame, how: str, min_years=15) -> pd.DataFrame:
    """Station x 12 normals over REF; stations with too little data in REF get NaN."""
    ref = df.loc[REF[0]:REF[1]]
    ok = ref.notna().groupby(ref.index.year).sum()          # days per year
    good_years = (ok > 330).sum()
    mon = ref.groupby(ref.index.month).mean()               # mean daily value per calendar month
    mon.loc[:, good_years < min_years] = np.nan
    return mon.T                                             # (station, 12)


def fit_field(norm: pd.DataFrame, sx, sy, sz, ux, uy, uz, log: bool):
    """Per month: regression of normals on (elev, x, y) + IDW of residuals -> normals at stations
    without their own normal and at units. Returns (station_normals_filled (ns,12), unit_normals (nu,12))."""
    ns = len(sx)
    st_out = np.full((ns, 12), np.nan)
    un_out = np.full((len(ux), 12), np.nan)
    for m in range(12):
        y = norm.iloc[:, m].values.astype(float)
        have = np.isfinite(y) & np.isfinite(sz)
        yy = np.log(np.clip(y[have], 1e-3, None)) if log else y[have]
        A = np.c_[np.ones(have.sum()), sz[have] / 1000.0, (sx[have] - sx.mean()) / 1e5, (sy[have] - sy.mean()) / 1e5]
        # robust fit: two passes dropping 3-sigma outliers
        coef = np.linalg.lstsq(A, yy, rcond=None)[0]
        res = yy - A @ coef
        keep = np.abs(res) < 3 * res.std()
        coef = np.linalg.lstsq(A[keep], yy[keep], rcond=None)[0]
        res = yy - A @ coef
        tree = cKDTree(np.c_[sx[have], sy[have]])

        def predict(px, py, pz):
            d, i = tree.query(np.c_[px, py], k=min(8, have.sum()))
            w = 1.0 / (d + 3000.0) ** 2
            r = (w * res[i]).sum(1) / w.sum(1)
            base = np.c_[np.ones(len(px)), pz / 1000.0, (px - sx.mean()) / 1e5, (py - sy.mean()) / 1e5] @ coef
            v = base + r
            return np.exp(v) if log else v

        st = predict(sx, sy, np.where(np.isfinite(sz), sz, np.nanmean(sz)))
        st[have] = y[have]
        st_out[:, m] = st
        un_out[:, m] = predict(ux, uy, uz)
    return st_out, un_out


def load_stations():
    """All station tables in one frame: id, x, y (EPSG:3035), elev, source."""
    import geopandas as gpd
    st = pd.read_parquet(OBS / "stations_clim.parquet").rename(columns={"WSI": "id"})
    st["source"] = "chmi"
    frames = [st[["id", "lon", "lat", "elev", "source"]]]
    extra = OBS / "stations_extra.parquet"          # eHYD + E-OBS pseudo-stations (voda.prep.forcing_extra)
    if extra.exists():
        frames.append(pd.read_parquet(extra)[["id", "lon", "lat", "elev", "source"]])
    st = pd.concat(frames, ignore_index=True).drop_duplicates("id")
    g = gpd.GeoSeries(gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(3035)
    st["x"], st["y"] = g.x.values, g.y.values
    return st.set_index("id")


def load_var(el: str, index: pd.DatetimeIndex) -> pd.DataFrame:
    df = pd.read_parquet(OBS / f"clim_{el}.parquet")
    extra = OBS / f"extra_{el}.parquet"
    if extra.exists():
        df = df.join(pd.read_parquet(extra), how="outer")
    return df.reindex(index).astype("float32")


def interpolate(el: str, units: pd.DataFrame, stations: pd.DataFrame, index, mode: str, k: int):
    """mode: 'ratio' (P), 'anom' (temperatures), 'raw'."""
    df = load_var(el, index)
    df = df.loc[:, df.notna().sum() > 365]
    df = df.loc[:, df.columns.isin(stations.index)]
    s = stations.loc[df.columns]
    ux, uy, uz = units.x.values, units.y.values, units.elev.values
    nb_i, nb_w = neighbours(s.x.values, s.y.values, ux, uy)
    out = np.empty((len(units), len(index)), np.float32)
    month = index.month.values - 1
    if mode == "raw":
        D = np.ascontiguousarray(df.values.T, dtype=np.float32)
        _idw(D, nb_i, nb_w, k, out)
        # fill periods without any observation with the day-of-year climatology of the unit
        clim = pd.DataFrame(out.T, index=index).groupby(index.dayofyear).mean()
        nanmask = ~np.isfinite(out)
        if nanmask.any():
            fill = clim.reindex(index.dayofyear).values.T
            out[nanmask] = fill[nanmask]
        return out, None
    norm = monthly_normals(df, mode)
    st_n, un_n = fit_field(norm, s.x.values, s.y.values, s.elev.values.astype(float), ux, uy, uz, log=(mode == "ratio"))
    vals = df.values.T.astype(np.float64)                       # (ns, nt)
    if mode == "ratio":
        D = vals / np.clip(st_n[:, month], 0.05, None)
    else:
        D = vals - st_n[:, month]
    D = np.ascontiguousarray(D, dtype=np.float32)
    _idw(D, nb_i, nb_w, k, out)
    # the rare unit-days with no station in reach: no rain / the normal of the month
    np.nan_to_num(out, copy=False, nan=1.0 if (mode == "ratio" and el != "SRA") else 0.0)
    if mode == "ratio":
        out *= un_n[:, month].astype(np.float32)
        np.clip(out, 0, None, out=out)
    else:
        out += un_n[:, month].astype(np.float32)
    return out, un_n


def radiation_factor(index=None) -> pd.DataFrame:
    """Measured global radiation against the sunshine-based (Angstrom) estimate, by year and half-year.

    Stations with a pyranometer and a sunshine recorder (11, of which Hradec Kralove from 1964 and the
    rest from 1984). Each station's yearly ratio is shifted to the level of Hradec Kralove over their
    common years, so that stations entering do not make steps; the median over stations is smoothed
    with a 5-year running mean and held at its first ten years before the record begins.
    Writes data/model/radiation_factor.csv; with index returns the daily factor (nt,).
    """
    from .pet import extraterrestrial
    st = pd.read_parquet(OBS / "stations_clim.parquet").drop_duplicates("WSI").set_index("WSI")
    R, S = pd.read_parquet(OBS / "clim_RGLB_D.parquet"), pd.read_parquet(OBS / "clim_SSV.parquet")
    out = {}
    for s in R.columns:
        if s not in S.columns:
            continue
        r = R[s].dropna()
        ra, nday = extraterrestrial(float(st.lat[s]), r.index.dayofyear.values)
        d = pd.DataFrame({"rs": r.values / 1000.0, "ra": ra,
                          "est": (0.25 + 0.5 * np.clip(S[s].reindex(r.index).values / nday, 0, 1)) * ra}, index=r.index).dropna()
        d = d[d.rs > 0.03 * d.ra]
        warm = (d.index.month >= 4) & (d.index.month <= 9)
        for nm, m in (("warm", warm), ("cold", ~warm)):
            g = d[m].groupby(d[m].index.year)
            out[(nm, s)] = (g.rs.sum() / g.est.sum())[g.rs.count() > 150]
    t = pd.DataFrame(out)
    res = {}
    for nm in ("warm", "cold"):
        x = t[nm]
        ref = x.notna().sum().idxmax()                           # the longest record
        adj = x - (x.sub(x[ref], axis=0)).mean()                 # every station at the level of the longest
        res[nm], res[f"{nm}_stations"] = adj.median(axis=1), adj.notna().sum(axis=1)
    f = pd.DataFrame(res).reindex(range(int(START[:4]), int(END[:4]) + 1))
    for nm in ("warm", "cold"):
        v = f[nm].interpolate(limit_area="inside").rolling(5, center=True, min_periods=3).mean()
        first = v.first_valid_index()
        f[nm] = v.fillna(v.loc[first:first + 9].mean()).ffill()
    f[["warm_stations", "cold_stations"]] = f[["warm_stations", "cold_stations"]].fillna(0).astype(int)
    f.index.name = "year"
    f.round(4).to_csv(MODEL / "radiation_factor.csv")
    if index is None:
        return f
    warm = (index.month >= 4) & (index.month <= 9)
    return np.where(warm, f.warm.reindex(index.year).values, f.cold.reindex(index.year).values).astype(np.float32)


def wind_correction(index):
    """Yearly factor on the interpolated wind (data/model/wind_factor.csv, from voda.model.windtest): from 1991
    the field follows the professional stations, because most of the fall at the volunteer climate stations
    comes from changes of site, instrument and observing practice. 1.0 if the table is missing."""
    f = MODEL / "wind_factor.csv"
    if not f.exists():
        return np.ones(len(index), np.float32)
    t = pd.read_csv(f, index_col="year").factor
    t = t.reindex(range(index.year.min(), index.year.max() + 1)).bfill().ffill()
    return t.reindex(index.year).values.astype(np.float32)


def adopt_wind():
    """Put the corrected wind and its demand into forcing.nc without interpolating everything again:
    F <- uncorrected field (data/cache/met_F.npy) x wind_correction, PET <- data/cache/pet_D.npy
    (voda.model.windtest demand). Same result as main()."""
    import os
    import xarray as xr
    CACHE = ROOT / "data/cache"
    ds = xr.open_dataset(MODEL / "forcing.nc").load()
    ds.close()
    index = pd.DatetimeIndex(ds.time.values)
    F = np.load(CACHE / "met_F.npy")
    assert F.shape == ds.F.shape
    ds["F"] = (("unit", "time"), F * wind_correction(index)[None, :])
    ds["PET"] = (("unit", "time"), np.load(CACHE / "pet_D.npy"))
    ds.attrs["wind"] = "F scaled by data/model/wind_factor.csv from 1991 (professional stations); PET computed with it"
    enc = {v: dict(zlib=True, complevel=4, dtype="float32") for v in ds.data_vars}
    ds.to_netcdf(MODEL / "forcing.tmp.nc", encoding=enc)
    os.replace(MODEL / "forcing.tmp.nc", MODEL / "forcing.nc")
    w = pd.read_parquet(MODEL / "units.parquet").sort_values("uid").area_km2.values
    yr = pd.Series((ds.PET.values * (w / w.sum())[:, None]).sum(0), index=index).groupby(index.year).sum()
    print("PET mm 1961-1990", round(float(yr.loc[1961:1990].mean())), "2011-2025", round(float(yr.loc[2011:2025].mean())))


def pet_variants(which=("A", "B", "C")):
    """Evaporative demand rebuilt from the station records, written to data/cache/pet_<variant>.npy (unit, time).

    A: humidity as anomalies and wind and sunshine as ratios to the station normals (as temperature and
       precipitation), so that stations entering and leaving do not move the field
    B: A + radiation scaled by the measured-radiation factor of the year            <- the model until 8 Dec 2026;
       since then B with the wind of wind_correction() (variant D, voda.model.windtest demand)
    C: B + wind held at its 1961-1990 monthly mean (what if the measured drop of wind is instrumental)
    """
    import xarray as xr
    from .pet import penman_monteith
    units = pd.read_parquet(MODEL / "units.parquet")
    attrs = pd.read_parquet(MODEL / "unit_attrs.parquet")
    units = units.merge(attrs[["uid", "elev"]], on="uid").sort_values("uid")
    stations = load_stations()
    index = pd.date_range(START, END, freq="D")
    ds = xr.open_dataset(MODEL / "forcing.nc")
    T, TMI, TMA = (np.asarray(ds[v].values, np.float32) for v in ("T", "TMI", "TMA"))
    res = {}
    for el, mode in (("H", "anom"), ("F", "ratio"), ("SSV", "ratio")):
        res[el], _ = interpolate(el, units, stations, index, mode, 4)
        w = units.area_km2.values / units.area_km2.sum()
        s = pd.Series((res[el] * w[:, None]).sum(0), index=index)
        print(el, "area mean by period:", {p: round(float(s.loc[a:b].mean()), 2) for p, (a, b) in
              dict(p6190=("1961", "1990"), p9102=("1991", "2002"), p0317=("2003", "2017"), p1125=("2011", "2025")).items()}, flush=True)
    res["H"] = np.clip(res["H"], 20, 100)
    rf = radiation_factor(index)
    early = (index.year >= 1961) & (index.year <= 1990)
    mon = index.month.values - 1
    Fc = np.stack([res["F"][:, early & (mon == m)].mean(1) for m in range(12)], 1)[:, mon]        # (n, nt)
    doy = index.dayofyear.values
    CACHE = ROOT / "data/cache"
    for name in which:
        pet = np.empty_like(T)
        for i in range(0, len(units), 400):
            sl = slice(i, i + 400)
            pet[sl] = penman_monteith(T[sl], TMI[sl], TMA[sl], units.elev.values[sl, None], units.lat.values[sl, None], doy,
                                      rh=res["H"][sl], wind10=Fc[sl] if name == "C" else res["F"][sl], sunshine=res["SSV"][sl],
                                      rs_factor=None if name == "A" else rf[None, :])
        np.save(CACHE / f"pet_{name}.npy", pet)
        w = units.area_km2.values / units.area_km2.sum()
        a = pd.Series((pet * w[:, None]).sum(0), index=index)
        yr = a.groupby(a.index.year).sum()
        print(name, "PET mm:", {p: round(float(yr.loc[x:y].mean())) for p, (x, y) in
              dict(p6190=(1961, 1990), p9102=(1991, 2002), p0317=(2003, 2017), p1125=(2011, 2025), p1925=(2019, 2025)).items()}, flush=True)
    for el in ("H", "F", "SSV"):
        np.save(CACHE / f"met_{el}.npy", res[el])


def main():
    import xarray as xr
    from .pet import penman_monteith
    units = pd.read_parquet(MODEL / "units.parquet")
    attrs = pd.read_parquet(MODEL / "unit_attrs.parquet")
    units = units.merge(attrs[["uid", "elev"]], on="uid").sort_values("uid")
    stations = load_stations()
    index = pd.date_range(START, END, freq="D")
    res = {}
    for el, mode, k in (("SRA", "ratio", 5), ("T", "anom", 5), ("TMA", "anom", 5), ("TMI", "anom", 5),
                        ("H", "anom", 4), ("F", "ratio", 4), ("SSV", "ratio", 4)):
        if not (OBS / f"clim_{el}.parquet").exists():
            print("WARNING:", el, "not parsed yet - Penman-Monteith will use its fallback for it")
            continue
        res[el], normals = interpolate(el, units, stations, index, mode, k)
        a = res[el]
        print(el, "mean", float(np.nanmean(a)), "nan", int(np.isnan(a).sum()), flush=True)
    # physical consistency
    res["TMA"] = np.maximum(res["TMA"], res["T"])
    res["TMI"] = np.minimum(res["TMI"], res["T"])
    if "H" in res:
        res["H"] = np.clip(res["H"], 20, 100)
    if "F" in res:
        res["F"] = res["F"] * wind_correction(index)[None, :]
    rf = radiation_factor(index)[None, :] if "SSV" in res else None
    doy = index.dayofyear.values
    pet = np.empty_like(res["T"])
    step = 400
    for i in range(0, len(units), step):
        sl = slice(i, i + step)
        pet[sl] = penman_monteith(res["T"][sl], res["TMI"][sl], res["TMA"][sl], units.elev.values[sl, None],
                                  units.lat.values[sl, None], doy,
                                  rh=res["H"][sl] if "H" in res else None,
                                  wind10=res["F"][sl] if "F" in res else None,
                                  sunshine=res["SSV"][sl] if "SSV" in res else None, rs_factor=rf)
    res["PET"] = pet
    ds = xr.Dataset({("P" if k == "SRA" else k): (("unit", "time"), v) for k, v in res.items()},
                    coords={"unit": units.uid.values, "time": index})
    enc = {v: dict(zlib=True, complevel=4, dtype="float32") for v in ds.data_vars}
    ds.to_netcdf(MODEL / "forcing.nc", encoding=enc)
    w = units.area_km2.values / units.area_km2.sum()
    ann = pd.DataFrame({v: (ds[v].values * w[:, None]).sum(0) for v in ("P", "T", "PET")}, index=index)
    yr = ann.groupby(ann.index.year).agg({"P": "sum", "T": "mean", "PET": "sum"})
    print(yr.loc[1961:].describe().round(1))
    print("1991-2020:", yr.loc[1991:2020].mean().round(1).to_dict())


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "pet":
        pet_variants()
    elif len(sys.argv) > 1 and sys.argv[1] == "adopt_wind":
        adopt_wind()
    else:
        main()
