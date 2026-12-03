"""Daily meteorological forcing per catchment unit from station observations.

    python -m voda.prep.forcing

Method (per variable):
  * P     : daily ratio to the station's monthly normal, inverse-distance weighted from the
            nearest available stations, multiplied by the unit's normal. Normals come from a
            per-month regression of station normals on elevation and position plus IDW of the
            regression residuals, so orography is carried by the climatology and the day-to-day
            pattern by the ratios.
  * T, TMA, TMI : same with additive anomalies (the regression gives the monthly lapse rate).
  * H (rel. humidity), F (wind), SSV (sunshine): IDW of raw values (few stations); gaps before
            the instruments existed are filled with the unit's day-of-year climatology.
  * PET   : FAO-56 Penman-Monteith from the above (voda.prep.pet).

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
    # the rare unit-days with no station in reach: no rain / normal temperature
    np.nan_to_num(out, copy=False, nan=0.0)
    if mode == "ratio":
        out *= un_n[:, month].astype(np.float32)
        np.clip(out, 0, None, out=out)
    else:
        out += un_n[:, month].astype(np.float32)
    return out, un_n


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
                        ("H", "raw", 4), ("F", "raw", 4), ("SSV", "raw", 4)):
        if not (OBS / f"clim_{el}.parquet").exists():
            print("WARNING:", el, "not parsed yet - Penman-Monteith will use its fallback for it")
            continue
        res[el], normals = interpolate(el, units, stations, index, mode, k)
        a = res[el]
        print(el, "mean", float(np.nanmean(a)), "nan", int(np.isnan(a).sum()), flush=True)
    # physical consistency
    res["TMA"] = np.maximum(res["TMA"], res["T"])
    res["TMI"] = np.minimum(res["TMI"], res["T"])
    doy = index.dayofyear.values
    pet = np.empty_like(res["T"])
    step = 400
    for i in range(0, len(units), step):
        sl = slice(i, i + step)
        pet[sl] = penman_monteith(res["T"][sl], res["TMI"][sl], res["TMA"][sl], units.elev.values[sl, None],
                                  units.lat.values[sl, None], doy,
                                  rh=res["H"][sl] if "H" in res else None,
                                  wind10=res["F"][sl] if "F" in res else None,
                                  sunshine=res["SSV"][sl] if "SSV" in res else None)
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
    main()
