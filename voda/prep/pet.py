"""Reference evapotranspiration (FAO-56 Penman-Monteith) and helpers, vectorised numpy.

The same function is used for the observed period (station sunshine -> radiation by
Angstrom-Prescott, or Hargreaves radiation where sunshine is missing) and for climate
projections (rsds given directly), so that the change signal is not an artefact of
switching formulas.
"""
from __future__ import annotations

import numpy as np

GSC = 0.0820  # MJ m-2 min-1
SIGMA = 4.903e-9  # MJ K-4 m-2 day-1


def extraterrestrial(lat_deg, doy):
    """Ra (MJ m-2 d-1) and daylight hours N. lat_deg (n,1) or scalar, doy (nt,) -> (n,nt)."""
    phi = np.deg2rad(np.asarray(lat_deg, dtype=np.float64))
    j = np.asarray(doy, dtype=np.float64)
    dr = 1 + 0.033 * np.cos(2 * np.pi * j / 365.0)
    dec = 0.409 * np.sin(2 * np.pi * j / 365.0 - 1.39)
    ws = np.arccos(np.clip(-np.tan(phi) * np.tan(dec), -1, 1))
    ra = 24 * 60 / np.pi * GSC * dr * (ws * np.sin(phi) * np.sin(dec) + np.cos(phi) * np.cos(dec) * np.sin(ws))
    return ra, 24 / np.pi * ws


def svp(t):
    """Saturation vapour pressure kPa."""
    return 0.6108 * np.exp(17.27 * t / (t + 237.3))


def penman_monteith(tmean, tmin, tmax, elev, lat, doy, ea=None, rh=None, wind10=None, wind2=None,
                    sunshine=None, rs=None, albedo=0.23, co2_ppm=None, rs_factor=None):
    """FAO-56 reference ET0 (mm/d).

    tmean,tmin,tmax (n,nt) degC; elev (n,1) m; lat (n,1) deg; doy (nt,)
    humidity: ea (kPa) or rh (%); wind at 10 m or 2 m (m/s, default 2 m/s at 2 m)
    radiation: rs (MJ m-2 d-1) or sunshine hours (Angstrom a=0.25,b=0.50); else Hargreaves radiation
    rs_factor: optional (nt,) factor on the sunshine-based radiation (measured radiation against the
               Angstrom estimate by year, forcing.radiation_factor)
    co2_ppm: optional scalar/array; applies the Yang et al. (2019) stomatal correction to the
             surface-resistance term (rs/ra factor 0.34 -> 0.34 + 2.4e-4*(CO2-300)).
    """
    ra, nday = extraterrestrial(lat, doy)
    if rs is None:
        if sunshine is not None:
            rs_ang = (0.25 + 0.50 * np.clip(sunshine / nday, 0, 1)) * ra
            if rs_factor is not None:
                rs_ang = rs_ang * rs_factor
        else:
            rs_ang = None
        rs_har = 0.16 * np.sqrt(np.clip(tmax - tmin, 0.5, None)) * ra   # Hargreaves-Samani, interior kRs
        if rs_ang is None:
            rs = rs_har
        else:
            rs = np.where(np.isfinite(rs_ang), rs_ang, rs_har)
    rso = (0.75 + 2e-5 * elev) * ra
    rs = np.minimum(rs, rso)
    es = 0.5 * (svp(tmax) + svp(tmin))
    if ea is None:
        if rh is not None:
            ea = np.clip(rh, 5, 100) / 100.0 * es
        else:
            ea = svp(tmin - 1.0)     # dewpoint ~ Tmin - 1 K (sub-humid correction)
    ea = np.minimum(ea, es)
    if wind2 is None:
        wind2 = 2.0 if wind10 is None else wind10 * 4.87 / np.log(67.8 * 10 - 5.42)
    p = 101.3 * ((293 - 0.0065 * elev) / 293) ** 5.26
    gamma = 0.000665 * p
    delta = 4098 * svp(tmean) / (tmean + 237.3) ** 2
    rns = (1 - albedo) * rs
    tk4 = 0.5 * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4)
    rnl = SIGMA * tk4 * (0.34 - 0.14 * np.sqrt(np.clip(ea, 0.01, None))) * (1.35 * np.clip(rs / np.maximum(rso, 0.1), 0.3, 1.0) - 0.35)
    rn = rns - rnl
    cd = 0.34
    if co2_ppm is not None:
        cd = 0.34 + 2.4e-4 * (np.asarray(co2_ppm) - 300.0)
    et0 = (0.408 * delta * rn + gamma * 900 / (tmean + 273) * wind2 * (es - ea)) / (delta + gamma * (1 + cd * wind2))
    return np.clip(et0, 0, None).astype(np.float32)


def oudin(tmean, lat, doy):
    """Oudin et al. (2005) temperature-based PET (mm/d), used as a structural alternative."""
    ra, _ = extraterrestrial(lat, doy)
    return np.clip(ra / 2.45 * (tmean + 5.0) / 100.0, 0, None).astype(np.float32)
