"""Vegetation history: how much water the land cover asked for in each year, relative to 1981-2010.

The runoff model describes each land class by a seasonal crop coefficient (params.KC_SHAPE) that
stands for the 1981-2010 average. Here that coefficient gets a history, a factor by unit, class,
year and month (1 = the 1981-2010 mean), written to data/model/veg_history.npz and read by
voda/model/basin.py. Nothing in it is fitted to river flow.

Cropland (classes crop and drained crop), bottom-up from statistics:
  * crop mix: sown areas by crop, region and year (data/veg/crop_areas.csv) weighted with a
    seasonal coefficient curve per crop (KC_CROP below; FAO-56 values on a Central European
    calendar). More winter rapeseed and winter cereals means more water use in April-June and
    bare stubble in August-September; less perennial fodder, beet and potatoes means less in
    late summer.
  * canopy density: the part of the coefficient above bare soil scales with ground cover,
    1 - exp(-K_EXT * LAI), and peak leaf area follows yield (LAI_OF_YIELD). Yields doubled
    between the 1960s and the 2010s.

Forest and grass, top-down from satellite leaf area (1982 on): the monthly leaf-area anomaly of
forest- and grass-dominated cells, turned into a coefficient factor with the same ground-cover
relation. Before 1982 the factor is held at its 1982-1986 mean.

    python -m voda.prep.veg_history crops     # cropland factors from statistics
    python -m voda.prep.veg_history lai       # forest / grass factors and the cropland cross-check from satellite LAI
    python -m voda.prep.veg_history build     # write data/model/veg_history.npz
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
VEG = ROOT / "data/veg"
MODEL = ROOT / "data/model"
REF = (1981, 2010)
K_EXT = 0.6                      # light extinction: ground cover = 1 - exp(-K_EXT * LAI)
KC_BARE = 0.35                   # bare or stubble field, average wetting (FAO-56 Kc ini)

#                    J     F     M     A     M     J     J     A     S     O     N     D
KC_CROP = {
    "winter wheat":     [0.50, 0.50, 0.65, 0.95, 1.15, 1.15, 0.75, 0.35, 0.35, 0.45, 0.50, 0.50],
    "winter barley":    [0.50, 0.50, 0.70, 1.00, 1.15, 1.05, 0.50, 0.35, 0.35, 0.50, 0.50, 0.50],
    "rye":              [0.50, 0.50, 0.65, 0.95, 1.15, 1.15, 0.75, 0.35, 0.35, 0.45, 0.50, 0.50],
    "triticale":        [0.50, 0.50, 0.65, 0.95, 1.15, 1.15, 0.75, 0.35, 0.35, 0.45, 0.50, 0.50],
    "spring barley":    [0.35, 0.35, 0.35, 0.55, 0.95, 1.15, 0.80, 0.35, 0.35, 0.35, 0.35, 0.35],
    "spring wheat":     [0.35, 0.35, 0.35, 0.50, 0.90, 1.15, 0.90, 0.40, 0.35, 0.35, 0.35, 0.35],
    "oats":             [0.35, 0.35, 0.35, 0.50, 0.90, 1.15, 0.90, 0.40, 0.35, 0.35, 0.35, 0.35],
    "winter rapeseed":  [0.60, 0.60, 0.75, 1.05, 1.15, 1.10, 0.60, 0.35, 0.50, 0.70, 0.65, 0.60],
    "grain maize":      [0.35, 0.35, 0.35, 0.35, 0.45, 0.85, 1.20, 1.20, 0.95, 0.60, 0.35, 0.35],
    "silage maize":     [0.35, 0.35, 0.35, 0.35, 0.45, 0.85, 1.20, 1.20, 0.80, 0.40, 0.35, 0.35],
    "sugar beet":       [0.35, 0.35, 0.35, 0.40, 0.60, 1.00, 1.20, 1.20, 1.10, 0.80, 0.35, 0.35],
    "potatoes":         [0.35, 0.35, 0.35, 0.40, 0.60, 1.05, 1.15, 1.00, 0.60, 0.35, 0.35, 0.35],
    "perennial fodder": [0.55, 0.55, 0.70, 0.95, 1.05, 1.05, 1.05, 1.05, 1.00, 0.85, 0.65, 0.55],
    "annual fodder":    [0.35, 0.35, 0.35, 0.50, 0.90, 1.10, 0.95, 0.50, 0.35, 0.35, 0.35, 0.35],
    "pulses":           [0.35, 0.35, 0.35, 0.50, 0.90, 1.10, 0.95, 0.50, 0.35, 0.35, 0.35, 0.35],
    "sunflower":        [0.35, 0.35, 0.35, 0.35, 0.50, 0.90, 1.15, 1.05, 0.60, 0.35, 0.35, 0.35],
    "poppy":            [0.35, 0.35, 0.35, 0.55, 0.95, 1.15, 0.80, 0.35, 0.35, 0.35, 0.35, 0.35],
    "vegetables":       [0.35, 0.35, 0.40, 0.60, 0.90, 1.05, 1.05, 1.00, 0.80, 0.50, 0.35, 0.35],
    "fallow":           [0.50, 0.50, 0.55, 0.70, 0.85, 0.90, 0.90, 0.85, 0.75, 0.65, 0.55, 0.50],
}
# peak leaf area index as a function of yield (t/ha): LAI = a + b * yield. Cereals: about 3 at
# 3 t/ha and 5-5.5 at 6-7 t/ha. Crops without a yield series keep a fixed peak LAI.
LAI_OF_YIELD = {
    "winter wheat": (1.2, 0.65), "winter barley": (1.2, 0.70), "rye": (1.5, 0.70), "triticale": (1.2, 0.70),
    "spring barley": (1.2, 0.65), "spring wheat": (1.2, 0.65), "oats": (1.3, 0.75),
    "winter rapeseed": (1.5, 1.00), "grain maize": (1.8, 0.33), "silage maize": (1.8, 0.065),
    "sugar beet": (2.0, 0.045), "potatoes": (2.0, 0.08),
}
LAI_FIXED = {"perennial fodder": 4.0, "annual fodder": 3.5, "pulses": 3.5, "sunflower": 3.0, "poppy": 3.0,
             "vegetables": 3.0, "fallow": 2.0}


def cover(lai):
    return 1.0 - np.exp(-K_EXT * np.asarray(lai, float))


def crop_kc(crop: str, lai_peak: float, lai_ref: float) -> np.ndarray:
    """Monthly coefficient of one crop with peak leaf area lai_peak; KC_CROP holds for lai_ref."""
    base = np.asarray(KC_CROP[crop], float)
    return KC_BARE + np.clip(base - KC_BARE, 0, None) * cover(lai_peak) / cover(lai_ref) + np.clip(base - KC_BARE, None, 0)


def units_regions() -> pd.DataFrame:
    """Model units -> NUTS3 region (Czech kraj, Austrian NUTS3, Slovak kraj) by centroid."""
    import geopandas as gpd
    f = VEG / "units_nuts3.csv"
    if f.exists():
        return pd.read_csv(f)
    u = gpd.read_file(MODEL / "units.gpkg")[["uid", "geometry"]]
    n = gpd.read_file(ROOT / "data/raw/admin/nutsrg_3_03M.json").set_crs(4326, allow_override=True).to_crs(u.crs)
    c = gpd.GeoDataFrame(u[["uid"]], geometry=u.geometry.representative_point(), crs=u.crs)
    j = gpd.sjoin(c, n[["id", "na", "geometry"]], how="left", predicate="within")
    miss = j.id.isna()
    if miss.any():                                  # centroids just outside the generalised boundary
        near = gpd.sjoin_nearest(c[miss.values], n[["id", "na", "geometry"]], how="left")
        j.loc[miss, ["id", "na"]] = near[["id", "na"]].values
    out = j[["uid", "id", "na"]].rename(columns={"id": "nuts3", "na": "nuts3_name"}).drop_duplicates("uid")
    VEG.mkdir(exist_ok=True)
    out.to_csv(f, index=False)
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "regions":
        r = units_regions()
        print(r.groupby(["nuts3", "nuts3_name"]).size())
