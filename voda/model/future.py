"""Future climate forcing for the basin from CMIP6 daily model output.

Source: raw CMIP6 (Pangeo cloud archive), subset to the domain by voda.download.cmip6, complete
daily series 1950-2100 on each model's own grid (100-250 km). For a model + scenario this
builds one continuous daily series (historical + SSP) per catchment unit:

  precipitation
    1. bilinear interpolation of the model field to 26 zones (3rd-order basins, ~1000 km2);
    2. quantile mapping per zone and calendar month onto the observed zone precipitation of
       REF (1981-2010). Raw models rain too often and too lightly; the mapping restores the
       observed frequency and intensity. The model's own long-term change in the monthly mean
       (31-year running mean relative to REF) is taken out before the mapping and put back
       after it, so the mapping does not alter the climate-change signal;
    3. zone -> units with the observed monthly ratio (unit normal / zone normal).
    Day-to-day differences between units inside a zone are therefore smoothed in these runs.
  temperature
    bilinear interpolation to units, monthly offset to the observed unit means of REF;
    Tmin/Tmax from the model with the same offset (or the observed monthly half-range).
  PET
    FAO-56 Penman-Monteith with the model's temperatures and the unit's observed
    day-of-year climatology of humidity, wind and sunshine (relative humidity, wind and
    cloudiness assumed unchanged), then a monthly ratio adjustment to the observed PET of REF.
    co2=True adds the stomatal CO2 response (Yang et al. 2019) as a sensitivity case.

Results from these runs are meant to be read as changes relative to the same model's
historical period, not as a reproduction of individual observed years.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CMIP = ROOT / "data/interim/cmip6/pangeo-cmip6"
MODEL = ROOT / "data/model"
REF = ("1981-01-01", "2010-12-31")
# CO2 (ppm) for the stomatal-response sensitivity case (SSP marker values, rounded)
CO2 = {"ssp245": {2020: 414, 2040: 461, 2060: 508, 2080: 569, 2100: 603},
       "ssp585": {2020: 414, 2040: 490, 2060: 630, 2080: 850, 2100: 1135},
       "ssp126": {2020: 414, 2040: 440, 2060: 458, 2080: 450, 2100: 446},
       "ssp370": {2020: 414, 2040: 478, 2060: 580, 2080: 720, 2100: 867}}


EXCLUDE = {"KIOST-ESM"}      # basin-mean temperature 1981-2010 of 1.7 degC: faulty data


def available(scenarios=("ssp245", "ssp585"), need=("pr", "tas")) -> pd.DataFrame:
    """Model/scenario pairs whose historical and scenario files both hold the needed variables."""
    import xarray as xr
    rows = []
    for f in sorted(CMIP.glob("*_historical.nc")):
        m = f.name[: -len("_historical.nc")]
        if m in EXCLUDE:
            continue
        with xr.open_dataset(f) as d:
            hv = set(d.data_vars)
        for s in scenarios:
            g = CMIP / f"{m}_{s}.nc"
            if not g.exists():
                continue
            with xr.open_dataset(g) as d:
                sv = set(d.data_vars)
            both = hv & sv
            if all(v in both for v in need):
                rows.append(dict(model=m, scenario=s, minmax=("tasmin" in both and "tasmax" in both)))
    return pd.DataFrame(rows)


def _bilinear(lon, lat, plon, plat):
    """Weights (npoints, nlat*nlon) for bilinear interpolation on a rectilinear grid (clamped at the edges)."""
    def pos(g, p):
        i = np.clip(np.searchsorted(g, p) - 1, 0, len(g) - 2)
        t = np.clip((p - g[i]) / (g[i + 1] - g[i]), 0, 1)
        return i, t
    ix, tx = pos(np.asarray(lon, float), np.asarray(plon, float))
    iy, ty = pos(np.asarray(lat, float), np.asarray(plat, float))
    n = len(plon)
    W = np.zeros((n, len(lat) * len(lon)), np.float32)
    r = np.arange(n)
    for dy, dx, w in ((0, 0, (1 - ty) * (1 - tx)), (0, 1, (1 - ty) * tx), (1, 0, ty * (1 - tx)), (1, 1, ty * tx)):
        np.add.at(W, (r, (iy + dy) * len(lon) + ix + dx), w)
    return W


def _eqm(ref_mod, ref_obs, x):
    """Empirical quantile mapping of x (model) onto the observed distribution; ratio extrapolation above the range."""
    ms = np.sort(ref_mod) + 1e-9 * np.arange(len(ref_mod))
    os_ = np.sort(ref_obs)
    pm = (np.arange(len(ms)) + 0.5) / len(ms)
    po = (np.arange(len(os_)) + 0.5) / len(os_)
    out = np.interp(np.interp(x, ms, pm), po, os_)
    hi = x > ms[-1]
    if hi.any():
        out[hi] = os_[-1] * x[hi] / max(ms[-1], 1e-6)
    return out


def radiation_factor(time: pd.DatetimeIndex) -> np.ndarray:
    """Measured radiation against the sunshine formula by calendar year (data/model/radiation_factor.csv,
    voda.prep.forcing.radiation_factor); after the record it stays at the mean of its last ten years
    (the clearer air of today is assumed to stay)."""
    f = pd.read_csv(MODEL / "radiation_factor.csv", index_col=0)
    yrs = np.arange(min(int(f.index[0]), time.year.min()), time.year.max() + 1)
    out = {}
    for c in ("warm", "cold"):
        v = f[c].reindex(yrs)
        v.loc[v.index > f.index[-1]] = f[c].iloc[-10:].mean()
        out[c] = v.bfill().reindex(time.year).values
    warm = (time.month >= 4) & (time.month <= 9)
    return np.where(warm, out["warm"], out["cold"]).astype(np.float32)


class Climate:
    """Holds what is needed to turn model fields into unit forcing consistent with the observed forcing."""

    def __init__(self, units: pd.DataFrame):
        import xarray as xr
        self.units = u = units.reset_index(drop=True)
        zid, self.zone_names = pd.factorize(u.chp_3)
        self.zid = zid
        nz = len(self.zone_names)
        area = u.area_km2.values
        self.Z = np.zeros((nz, len(u)), np.float32)                 # zone-mean operator
        self.Z[zid, np.arange(len(u))] = area
        self.Z /= self.Z.sum(1, keepdims=True)
        self.zlon, self.zlat = self.Z @ u.lon.values, self.Z @ u.lat.values
        ds = xr.open_dataset(MODEL / "forcing.nc")
        ref = ds.sel(time=slice(*REF))
        self.ref_time = pd.DatetimeIndex(ref.time.values)
        mon = self.ref_time.month.values - 1
        mm = lambda a: np.stack([a[:, mon == m].mean(1) for m in range(12)], 1)      # noqa: E731
        P = ref["P"].values
        self.obs = {"P": mm(P), "T": mm(ref["T"].values), "PET": mm(ref["PET"].values)}
        self.zP = self.Z @ P                                         # (nz, nt_ref) observed zone precipitation
        zmean = mm(self.zP)
        self.pattern = (self.obs["P"] / np.clip(zmean[zid], 0.01, None)).astype(np.float32)   # (N,12)
        self.half_hi = mm(ref["TMA"].values - ref["T"].values)
        self.half_lo = mm(ref["T"].values - ref["TMI"].values)
        clim = ds.sel(time=slice("1991-01-01", "2020-12-31"))
        doy = np.minimum(clim.time.dt.dayofyear.values, 365) - 1
        self.clim = {}
        k = np.ones(15) / 15
        for v in ("H", "F", "SSV"):
            a = clim[v].values
            c = np.stack([a[:, doy == d].mean(1) for d in range(365)], 1)
            pad = np.concatenate([c[:, -7:], c, c[:, :7]], 1)
            self.clim[v] = np.stack([np.convolve(pad[i], k, mode="valid") for i in range(len(c))]).astype(np.float32)
        ds.close()

    def _load(self, model, scenario, start, end):
        import xarray as xr
        parts = [xr.open_dataset(CMIP / f"{model}_{s}.nc") for s in ("historical", scenario)]
        common = [v for v in parts[0].data_vars if v in parts[1].data_vars]
        ds = xr.concat([p[common] for p in parts], "time")
        t = pd.DatetimeIndex(ds.time.values).normalize()
        ds = ds.assign_coords(time=t).isel(time=~t.duplicated()).sortby("time").sel(time=slice(start, end))
        t = pd.DatetimeIndex(ds.time.values)
        full = pd.date_range(max(pd.Timestamp(start), t[0]), min(pd.Timestamp(end), t[-1]), freq="D")
        if len(full) != ds.sizes["time"]:               # 365- or 360-day calendars: nearest model day
            ds = ds.reindex(time=full, method="nearest", tolerance=pd.Timedelta("4D"))
        return ds.load()

    def forcing(self, model: str, scenario: str, start="1971-01-01", end="2100-12-31", co2=False) -> dict:
        from ..prep.pet import penman_monteith
        ds = self._load(model, scenario, start, end)
        u = self.units
        time = pd.DatetimeIndex(ds.time.values)
        nt = len(time)
        mon = time.month.values - 1
        yr = time.year.values
        refm = (time >= REF[0]) & (time <= REF[1])
        assert refm.sum() > 9000, "model series does not cover the reference period"

        def field(v, W):
            a = ds[v].values.reshape(nt, -1).astype(np.float32)
            bad = ~np.isfinite(a)
            if bad.any():
                rowmean = np.nanmean(np.where(bad, np.nan, a), 1, keepdims=True)
                rowmean = pd.Series(rowmean[:, 0]).interpolate(limit_direction="both").values[:, None]
                a = np.where(bad, rowmean, a)
            return W @ a.T

        Wz = _bilinear(ds.lon.values, ds.lat.values, self.zlon, self.zlat)
        Wu = _bilinear(ds.lon.values, ds.lat.values, u.lon.values, u.lat.values)
        # ---- precipitation: zone-level trend-preserving quantile mapping
        zp = np.clip(field("pr", Wz), 0, None).astype(np.float64)          # (nz, nt)
        years = np.arange(yr.min(), yr.max() + 1)
        omon = self.ref_time.month.values - 1
        for m in range(12):
            sel = mon == m
            ysel = yr[sel] - years[0]
            for z in range(len(zp)):
                x = zp[z, sel]
                annual = np.bincount(ysel, x, len(years)) / np.maximum(np.bincount(ysel, minlength=len(years)), 1)
                run = pd.Series(annual).rolling(31, center=True, min_periods=10).mean().values
                refmean = x[refm[sel]].mean()
                r = np.clip(run / max(refmean, 1e-6), 0.3, 3.0)[ysel]
                y = _eqm((x / r)[refm[sel]], self.zP[z, omon == m], x / r) * r
                # quantile mapping stretches the wet tail, which would inflate the model's change in the
                # mean (by 2-3 points of precipitation on average); scale back so that the 31-year
                # running mean changes exactly as in the model itself
                ann_y = np.bincount(ysel, y, len(years)) / np.maximum(np.bincount(ysel, minlength=len(years)), 1)
                run_y = pd.Series(ann_y).rolling(31, center=True, min_periods=10).mean().values
                ry = run_y / max(y[refm[sel]].mean(), 1e-6)
                rr = np.clip(run / max(refmean, 1e-6), 0.3, 3.0)
                zp[z, sel] = y * np.clip(rr / np.maximum(ry, 1e-6), 0.5, 2.0)[ysel]
        P = zp.astype(np.float32)[self.zid] * self.pattern[:, mon]
        # ---- temperature
        T = field("tas", Wu) if "tas" in ds else 0.5 * (field("tasmin", Wu) + field("tasmax", Wu))
        mm = lambda a: np.stack([a[:, refm & (mon == m)].mean(1) for m in range(12)], 1)  # noqa: E731
        dT = (self.obs["T"] - mm(T)).astype(np.float32)
        T += dT[:, mon]
        # daily minimum and maximum: observed monthly half-ranges around the adjusted mean, for every
        # model alike (a third of the models have no usable tasmin/tasmax, and some have faulty ones)
        tn = T - self.half_lo[:, mon].astype(np.float32)
        tx = T + self.half_hi[:, mon].astype(np.float32)
        # ---- PET
        doy = np.minimum(time.dayofyear.values, 365)
        co2_ppm = None
        if co2:
            ys = np.array(sorted(CO2[scenario]))
            co2_ppm = np.interp(yr, np.r_[1960, 2000, ys], np.r_[317, 370, [CO2[scenario][y] for y in ys]])
        PET = np.empty_like(T)
        PET0 = np.empty_like(T) if co2 else PET
        rf = radiation_factor(time)[None, :]
        for i in range(0, len(u), 300):
            sl = slice(i, i + 300)
            kw = dict(rh=self.clim["H"][sl][:, doy - 1], wind10=self.clim["F"][sl][:, doy - 1],
                      sunshine=self.clim["SSV"][sl][:, doy - 1], rs_factor=rf)
            args = (T[sl], tn[sl], tx[sl], u.elev.values[sl, None], u.lat.values[sl, None], doy)
            PET[sl] = penman_monteith(*args, co2_ppm=co2_ppm, **kw)
            if co2:
                PET0[sl] = penman_monteith(*args, **kw)
        fE = (self.obs["PET"] / np.clip(mm(PET0), 0.01, None)).astype(np.float32)   # factor from the run without CO2 effect
        PET *= fE[:, mon]
        return dict(P=np.ascontiguousarray(P, np.float32), T=np.ascontiguousarray(T, np.float32),
                    PET=np.ascontiguousarray(PET, np.float32), month=mon.astype(np.int64), time=time)
