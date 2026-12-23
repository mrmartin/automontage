"""Model parameters: one global vector, mapped to per-unit arrays by transfer functions.

Spatial variability comes from mapped properties (soil water capacity, land cover, tile
drainage, hydrogeological group, elevation through the forcing); the calibrated numbers are
global coefficients of those relations, so ungauged units and tiny streams get parameters by
the same rule as gauged ones (the idea of multiscale parameter regionalisation).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .core import CROP, CROP_DRAINED, FOREST, GRASS, K_CLASSES, URBAN, WATER

# hydrogeological response groups (from the ČHMÚ basic HGR "SKUP_HGR" attribute)
GEO_GROUPS = ["crystalline", "flysch", "neogene", "culm", "cretaceous_perm"]
GEO_OF = {
    "Krystalinikum Českomoravské vrchoviny": 0,
    "Krystalinikum Sudetské soustavy": 0,
    "Flyšové sedimenty": 1,
    "Sedimenty tektonických bradel": 1,
    "Neogenní sedimenty vněkarpatských a vnitrokarpatských pánví": 2,
    "Sedimenty moravskoslezského devonu a spodního karbonu": 3,
    "Východočeská křída": 4,
    "Permokarbon limnických brázd": 4,
}
NG = len(GEO_GROUPS)


@dataclass
class P:
    name: str
    default: float
    lo: float
    hi: float
    doc: str = ""


def _geo(name, default, lo, hi, doc):
    return [P(f"{name}_{g}", default, lo, hi, f"{doc} [{g}]") for g in GEO_GROUPS]


PARAMS: list[P] = [
    P("tsnow", 0.5, -1.0, 2.0, "rain/snow threshold degC"),
    P("tmelt", 0.0, -1.0, 2.0, "melt threshold degC"),
    P("ddf", 3.0, 1.5, 5.0, "degree-day factor, open land mm/K/d"),
    P("ddf_forest", 0.7, 0.4, 1.0, "forest/open ratio of degree-day factor"),
    P("scf", 1.05, 1.0, 1.4, "snowfall undercatch correction"),
    P("rcf", 1.0, 0.95, 1.12, "rainfall undercatch correction"),
    P("esnow", 0.25, 0.0, 1.0, "evaporative demand under a snow cover, share of the snow-free demand (ASSUMED, not fitted)"),
    P("smax_mult", 1.8, 0.5, 3.5, "soil store = AWC(0-1 m) x root factor x this"),
    P("root_forest", 1.5, 1.0, 2.5, "forest root-zone factor"),
    P("root_grass", 0.9, 0.6, 1.3, "grass root-zone factor"),
    P("beta", 2.0, 0.8, 5.0, "soil non-linearity"),
    P("beta_forest", 1.0, 0.6, 2.0, "forest multiplier of beta"),
    P("lp", 0.7, 0.4, 0.95, "relative soil moisture below which ET is limited"),
    P("kc_forest", 1.15, 0.8, 1.4, "forest transpiration coefficient"),
    P("kc_grass", 1.0, 0.7, 1.25, "grass coefficient"),
    P("kc_crop", 1.1, 0.7, 1.3, "cropland seasonal-mean coefficient"),
    P("imax_forest", 1.5, 0.5, 3.0, "forest interception capacity mm/d"),
    P("imperv", 0.35, 0.15, 0.6, "impervious share of built-up class"),
    P("k0", 0.25, 0.05, 0.6, "quickflow coefficient 1/d"),
    P("uzl", 20.0, 3.0, 60.0, "upper zone threshold mm"),
    P("k1", 0.08, 0.01, 0.3, "interflow coefficient 1/d"),
    *_geo("cperc", 1.5, 0.2, 6.0, "max percolation mm/d"),
    *_geo("k2", 0.03, 0.005, 0.15, "fast base-flow coefficient 1/d"),
    *_geo("fslow", 0.3, 0.0, 0.8, "share of recharge to the slow store"),
    P("k3", 0.002, 0.0003, 0.01, "slow base-flow coefficient 1/d"),
    P("kd", 0.15, 0.02, 0.5, "tile-drain coefficient 1/d"),
    P("fd", 0.75, 0.5, 0.95, "relative soil moisture above which drains flow"),
    P("celerity", 1.0, 0.3, 2.5, "flood-wave celerity m/s"),
    P("quat_cperc", 1.5, 0.5, 4.0, "percolation multiplier on Quaternary alluvium"),
    P("rip", 0.0, 0.0, 0.12, "share of a unit where vegetation draws on shallow groundwater (valley floors)"),
    P("rip_quat", 0.0, 0.0, 0.5, "additional such share on Quaternary alluvium (per unit fraction of alluvium)"),
    P("rain_cap", 20.0, 8.0, 50.0, "heavy rain: mm of rain and melt a day the soil takes in before part of the rest runs off"),
    P("rain_share", 0.0, 0.0, 0.7, "heavy rain: share of the water above rain_cap that goes straight to the fast store (0 = off)"),
    P("soil_step", 0.0, 0.0, 20.0, "mm; more water than this in a day fills the soil in steps (0 = one step a day; SET, not fitted)"),
]
NAMES = [p.name for p in PARAMS]
FIXED = np.array([n in ("esnow", "soil_step") for n in NAMES])      # kept at their value in the calibration
DEFAULT = np.array([p.default for p in PARAMS])
LO = np.array([p.lo for p in PARAMS])
HI = np.array([p.hi for p in PARAMS])

# monthly shapes (Jan..Dec), multiplied by the calibrated class coefficient
KC_SHAPE = np.array([
    [0.75, 0.75, 0.85, 1.00, 1.10, 1.15, 1.15, 1.10, 1.00, 0.90, 0.80, 0.75],   # forest (mixed)
    [0.60, 0.60, 0.75, 0.95, 1.10, 1.15, 1.15, 1.10, 1.00, 0.85, 0.70, 0.60],   # grass
    [0.40, 0.40, 0.55, 0.80, 1.10, 1.30, 1.25, 0.95, 0.70, 0.60, 0.50, 0.40],   # cropland (cereal/rape/maize mix)
    [0.40, 0.40, 0.55, 0.80, 1.10, 1.30, 1.25, 0.95, 0.70, 0.60, 0.50, 0.40],   # drained cropland
    [0.50, 0.50, 0.60, 0.75, 0.85, 0.90, 0.90, 0.85, 0.75, 0.65, 0.55, 0.50],   # built-up (pervious part)
    [1.05, 1.05, 1.05, 1.05, 1.05, 1.05, 1.05, 1.05, 1.05, 1.05, 1.05, 1.05],   # water
], dtype=np.float32)
IMAX_SHAPE = np.array([
    [0.6, 0.6, 0.7, 0.85, 1.0, 1.0, 1.0, 1.0, 0.9, 0.8, 0.65, 0.6],             # forest
    [0.2, 0.2, 0.3, 0.5, 0.7, 0.7, 0.7, 0.7, 0.6, 0.4, 0.3, 0.2],               # grass
    [0.0, 0.0, 0.1, 0.3, 0.6, 0.8, 0.8, 0.4, 0.1, 0.1, 0.0, 0.0],               # crop
    [0.0, 0.0, 0.1, 0.3, 0.6, 0.8, 0.8, 0.4, 0.1, 0.1, 0.0, 0.0],
    [0.3, 0.3, 0.3, 0.4, 0.5, 0.5, 0.5, 0.5, 0.4, 0.3, 0.3, 0.3],               # built-up (wetting loss)
    [0.0] * 12,
], dtype=np.float32)


def as_dict(theta) -> dict:
    return dict(zip(NAMES, np.asarray(theta, float)))


def build(theta, attrs) -> dict:
    """theta (len(PARAMS),) -> arrays for core.run_units and routing.

    attrs: dict of per-unit arrays: frac (N,K), awc_mm (N,), geo (N,) int group, quat_frac (N,),
           river_len_m (N,)
    """
    p = as_dict(theta)
    n = len(attrs["awc_mm"])
    f32 = np.float32
    geo = attrs["geo"].astype(int)
    awc = attrs["awc_mm"].astype(f32)
    root = np.array([p["root_forest"], p["root_grass"], 1.0, 1.0, 0.6, 1.0], f32)
    smax = awc[:, None] * root[None, :] * f32(p["smax_mult"])
    smax[:, WATER] = 150.0                                  # wetland / pond detention depth mm
    smax = np.clip(smax, 15.0, None).astype(f32)
    beta = np.full((n, K_CLASSES), p["beta"], f32)
    beta[:, FOREST] *= p["beta_forest"]
    ddf = np.full((n, K_CLASSES), p["ddf"], f32)
    ddf[:, FOREST] *= p["ddf_forest"]
    kc = KC_SHAPE.copy()
    kc[FOREST] *= p["kc_forest"]
    kc[GRASS] *= p["kc_grass"]
    kc[CROP] *= p["kc_crop"]
    kc[CROP_DRAINED] *= p["kc_crop"]
    imax = IMAX_SHAPE.copy()
    imax[FOREST] *= p["imax_forest"]
    imperv = np.zeros(K_CLASSES, f32)
    imperv[URBAN] = p["imperv"]
    kd = np.zeros((n, K_CLASSES), f32)
    kd[:, CROP_DRAINED] = p["kd"]
    fd = np.full((n, K_CLASSES), p["fd"], f32)
    g = lambda nm: np.array([p[f"{nm}_{x}"] for x in GEO_GROUPS], f32)[geo]  # noqa: E731
    cperc = g("cperc") * (1.0 + (p["quat_cperc"] - 1.0) * attrs["quat_frac"].astype(f32))
    kch = np.exp(-1.0 / np.clip(attrs["river_len_m"] / (p["celerity"] * 86400.0), 1e-3, None))
    kch = np.where(attrs["river_len_m"] / (p["celerity"] * 86400.0) < 0.02, 0.0, kch)
    return dict(
        frac=attrs["frac"].astype(f32), smax=smax, beta=beta, lp=np.full(n, p["lp"], f32), kc=kc, imax=imax,
        ddf=ddf, imperv=imperv, snow_p=np.array([p["tsnow"], p["tmelt"], p["scf"], p["rcf"], p["esnow"], p["soil_step"], p["rain_cap"], p["rain_share"],
                                                       0.0, 0.0, 0.0, 0.0, 1.0], f32),   # [9:12] retention store and soak-away: measures only (rcap per unit); [12] both obey the percolation limit
        k0=np.full(n, p["k0"], f32), uzl=np.full(n, p["uzl"], f32), k1=np.full(n, p["k1"], f32),
        cperc=cperc.astype(f32), k2=g("k2"), k3=np.full(n, p["k3"], f32), fslow=g("fslow"),
        kd=kd, fd=fd, loss=np.zeros(n, f32), rcap=np.zeros(n, f32), kch=kch,
        rip=(p["rip"] + p["rip_quat"] * attrs["quat_frac"]).astype(f32),
    )
