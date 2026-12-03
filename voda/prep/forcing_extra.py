"""Stations outside the ČHMÚ network for the forcing interpolation.

    python -m voda.prep.forcing_extra

* Austrian eHYD precipitation and air-temperature stations (data/interim/foreign).
* E-OBS 0.1 degree grid cells used as pseudo-stations where no real station is near
  (i.e. mostly in Austria, Slovakia, Poland), so foreign units are interpolated, not extrapolated.

Writes data/interim/obs/stations_extra.parquet and extra_<EL>.parquet (wide, date x id).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
OBS = ROOT / "data/interim/obs"
FOR = ROOT / "data/interim/foreign"
CLIM = ROOT / "data/interim/climate"

EOBS = {"rr": "SRA", "tg": "T", "tn": "TMI", "tx": "TMA", "hu": "H", "fg": "F"}
MIN_DIST_KM = {"SRA": 14.0, "T": 25.0, "TMI": 25.0, "TMA": 25.0, "H": 40.0, "F": 40.0}


def _xy(lon, lat):
    """Rough local metric coordinates (km) good enough for neighbour distances."""
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    return np.c_[(lon - 16.7) * 111.32 * np.cos(np.deg2rad(49.3)), (lat - 49.3) * 110.57]


def main():
    st_rows = []
    out: dict[str, list[pd.DataFrame]] = {}
    # --- eHYD
    es = pd.read_parquet(FOR / "ehyd_stations.parquet")
    for var, el, fn in (("p_daily", "SRA", "ehyd_p_daily.parquet"), ("t_daily", "T", "ehyd_t_daily.parquet")):
        d = pd.read_parquet(FOR / fn)
        w = d.pivot_table(index="date", columns="station_id", values="value", aggfunc="first").astype("float32")
        w = w.loc[:, w.notna().sum() > 3 * 365]
        if el == "SRA":
            w = w.where((w >= 0) & (w < 400))
        else:
            w = w.where((w > -45) & (w < 45))
        out.setdefault(el, []).append(w)
        meta = es[(es.variable == var) & es.id.isin(w.columns)].drop_duplicates("id")
        elev = meta["elevation_m"] if "elevation_m" in meta else np.nan
        st_rows.append(pd.DataFrame(dict(id=meta.id.values, lon=meta.lon.values, lat=meta.lat.values,
                                         elev=elev, source="ehyd", el=el)))
    # --- reference network for the distance rule: ČHMÚ stations with a long record per element
    cst = pd.read_parquet(OBS / "stations_clim.parquet").set_index("WSI")
    eobs_elev = xr.open_dataset(CLIM / "eobs_elev_domain.nc").elevation
    lon2, lat2 = np.meshgrid(eobs_elev.longitude.values, eobs_elev.latitude.values)
    cells = pd.DataFrame(dict(lon=lon2.ravel(), lat=lat2.ravel(), elev=eobs_elev.values.ravel()))
    cells["id"] = [f"eobs_{la:.2f}_{lo:.2f}" for lo, la in zip(cells.lon, cells.lat)]
    for ev, el in EOBS.items():
        p = CLIM / f"eobs_{ev}_domain.nc"
        if not p.exists():
            print("E-OBS", ev, "not available yet - skipped")
            continue
        real = []
        cp = OBS / f"clim_{el}.parquet"
        if cp.exists():
            c = pd.read_parquet(cp)
            ids = c.columns[c.notna().sum() > 15 * 365]
            real.append(cst.loc[cst.index.intersection(ids), ["lon", "lat"]])
        if el in out:
            m = pd.concat(st_rows)
            real.append(m[m.el == el][["lon", "lat"]])
        real = pd.concat(real) if real else pd.DataFrame(dict(lon=[], lat=[]))
        if len(real):
            d, _ = cKDTree(_xy(real.lon, real.lat)).query(_xy(cells.lon, cells.lat))
        else:
            d = np.full(len(cells), 1e9)
        use = (d > MIN_DIST_KM[el]) & np.isfinite(cells.elev.values)
        da = xr.open_dataset(p)[ev]
        arr = da.values.reshape(da.shape[0], -1)[:, use]
        ok = np.isfinite(arr).mean(0) > 0.5
        w = pd.DataFrame(arr[:, ok], index=pd.DatetimeIndex(da.time.values).normalize(),
                         columns=cells.id.values[use][ok]).astype("float32")
        out.setdefault(el, []).append(w)
        c2 = cells[use][ok]
        st_rows.append(pd.DataFrame(dict(id=c2.id.values, lon=c2.lon.values, lat=c2.lat.values, elev=c2.elev.values,
                                         source="eobs", el=el)))
        print(f"E-OBS {ev}->{el}: {int(ok.sum())} pseudo-stations (>{MIN_DIST_KM[el]} km from a real one)")
    st = pd.concat(st_rows, ignore_index=True)
    # eHYD elevation is often missing: take it from the E-OBS elevation grid (bilinear)
    miss = st.elev.isna()
    if miss.any():
        st.loc[miss, "elev"] = eobs_elev.interp(longitude=xr.DataArray(st.lon[miss].values, dims="p"),
                                                latitude=xr.DataArray(st.lat[miss].values, dims="p")).values
    st.drop(columns="el").drop_duplicates("id").to_parquet(OBS / "stations_extra.parquet", index=False)
    for el, frames in out.items():
        w = pd.concat(frames, axis=1)
        w = w.loc[:, ~w.columns.duplicated()]
        w.index.name = "date"
        w.to_parquet(OBS / f"extra_{el}.parquet")
        print(el, "extra stations:", w.shape[1], w.index.min().date(), w.index.max().date())


if __name__ == "__main__":
    main()
