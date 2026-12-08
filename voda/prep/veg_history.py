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
    python -m voda.prep.veg_history landuse   # change of land-cover shares by unit and year (HILDA+)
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
    "winter rapeseed": (1.5, 1.00), "grain maize": (1.8, 0.33), "silage maize": (1.8, 0.33),   # silage maize: canopy follows the grain-maize yield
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


# ---------------------------------------------------------------------------------------------
# crop mix of the Czech lands, 1961-2025
# statistics name -> crop group of KC_CROP (anything not listed is left to the remainder)
GROUP = {
    "winter_wheat": "winter wheat", "spring_wheat": "spring wheat", "winter_barley": "winter barley",
    "spring_barley": "spring barley", "rye": "rye", "triticale": "triticale", "oats": "oats",
    "other_cereals": "oats", "cereal_mixtures": "oats", "grain_maize": "grain maize",
    "rapeseed_total": "winter rapeseed", "sunflower": "sunflower", "soybean": "sunflower",
    "poppy": "poppy", "mustard": "poppy", "linseed": "poppy", "sugar_beet": "sugar beet",
    "fodder_roots": "sugar beet", "potatoes": "potatoes", "pulses": "pulses", "vegetables": "vegetables",
}
SPLIT = {"wheat_total": ("winter_wheat", "spring_wheat"), "barley_total": ("winter_barley", "spring_barley")}
# neighbouring regions abroad take the crop pattern of the Czech region they resemble
ANALOG = {"SK021": "CZ064", "SK022": "CZ072", "SK031": "CZ072", "SK023": "CZ064", "SK010": "CZ064",
          "AT125": "CZ064", "AT124": "CZ063", "AT126": "CZ064", "AT123": "CZ063", "AT313": "CZ031"}
YEARS = np.arange(1961, 2026)


def _series(a, region, crop):
    """One crop of one territory by year: sown area where there is one, otherwise harvested."""
    d = a[(a.region_code == region) & (a.crop == crop)]
    sown = d[d.area_type == "sown"].groupby("year").area_ha.mean()
    harv = d[d.area_type.isin(["harvested", "land_use"])].groupby("year").area_ha.mean()
    return sown.combine_first(harv).reindex(YEARS)


def national_mix() -> pd.DataFrame:
    """Area by crop group (ha) in the Czech lands for every year 1961-2025.

    From 1982 (cereals) or 1989 (other crops) the Czech figures. Before that the figures for the
    whole of Czechoslovakia, each crop scaled with the Czech share in the first three years both
    exist. What is left of the arable land after the listed crops is fodder and fallow: annual
    fodder (mostly silage maize) from its own series (1989, 1994-2009, 2017-2021, interpolated
    between and held outside), fallow from the land-use statistics (2001 on), the rest perennial
    fodder (clover, alfalfa, grass on arable land)."""
    a = pd.read_csv(VEG / "crop_areas.csv")
    a = a[a.region_level == "country"]
    cz, cs = {}, {}
    names = set(GROUP) | set(SPLIT) | {"arable_land", "annual_fodder", "fallow"}
    for c in names:
        cz[c], cs[c] = _series(a, "CZ", c), _series(a, "CS", c)
    full = {}
    for c in names:
        x = cz[c].copy()
        both = x.notna() & cs[c].notna()
        if both.any() and cs[c].notna().sum() > 5:
            yy = x.index[both][:3]
            x = x.combine_first(cs[c] * (x[yy].sum() / cs[c][yy].sum()))
        full[c] = x
    # arable land of the Czech lands before 1993: Czechoslovak series scaled at the join
    ar = cz["arable_land"].copy()
    ar = ar.combine_first(cs["arable_land"] * (ar[1993] / cs["arable_land"][1992]))
    ar = ar.interpolate(limit_direction="both")
    # winter / spring forms where only the total is known: the split of the nearest five known years
    for tot, (w, sp) in SPLIT.items():
        share = full[w] / (full[w] + full[sp])
        y0 = share.first_valid_index()
        share = share.interpolate(limit_direction="both")
        share.loc[:y0 - 1] = share.loc[y0:y0 + 4].mean()
        t = full[tot].combine_first(full[w] + full[sp])
        full[w], full[sp] = t * share, t * (1 - share)
    g = pd.DataFrame(0.0, index=YEARS, columns=list(KC_CROP))
    for c, grp in GROUP.items():
        x = full[c]
        if c in ("triticale", "soybean", "other_cereals", "mustard", "linseed", "cereal_mixtures", "fodder_roots"):
            x = x.interpolate(limit_area="inside").fillna(0.0)          # minor crops: absent before their series start
        else:
            x = x.interpolate(limit_direction="both")
        g[grp] += x
    # silage maize by NUTS2 2017-2021 summed to the country
    r = pd.read_csv(VEG / "crop_areas.csv")
    sm = r[(r.region_level == "nuts2") & r.region_code.str.startswith("CZ") & (r.crop == "silage_maize")].groupby("year").area_ha.sum()
    af = cz["annual_fodder"].combine_first(sm.reindex(YEARS)).interpolate(limit_direction="both")
    fallow = cz["fallow"].interpolate(limit_area="inside").ffill().fillna(0.0)
    rest = (ar - g.sum(axis=1)).clip(lower=0.0)
    g["annual fodder"] = 0.0
    g["silage maize"] = np.minimum(af, rest)
    g["fallow"] = np.minimum(fallow, rest - g["silage maize"])
    g["perennial fodder"] = rest - g["silage maize"] - g["fallow"]
    g.index.name = "year"
    return g


def national_yield() -> pd.DataFrame:
    """Yield by crop group (t/ha), Czech lands, smoothed over seven years: the canopy follows the
    level of farming, not the weather of single years (the model's soil moisture does that)."""
    y = pd.read_csv(VEG / "crop_yields.csv")
    y = y[y.region_level == "country"]
    src = {"winter wheat": "wheat_total", "spring wheat": "wheat_total", "winter barley": "barley_total",
           "spring barley": "barley_total", "rye": "rye", "triticale": "wheat_total", "oats": "oats",
           "winter rapeseed": "rapeseed_total", "grain maize": "grain_maize", "sugar beet": "sugar_beet",
           "potatoes": "potatoes", "silage maize": "grain_maize"}
    out = {}
    for grp, c in src.items():
        y = y[y.yield_t_ha < 150]                    # one misprinted value in the source tables
        z = y[(y.region_code == "CZ") & (y.crop == c)].groupby("year").yield_t_ha.mean().reindex(YEARS)
        s_ = y[(y.region_code == "CS") & (y.crop == c)].groupby("year").yield_t_ha.mean().reindex(YEARS)
        both = z.notna() & s_.notna()
        if both.any():
            yy = z.index[both][:5]
            z = z.combine_first(s_ * (z[yy].mean() / s_[yy].mean()))
        z = z.interpolate(limit_direction="both")
        out[grp] = z.rolling(7, center=True, min_periods=3).mean()
    return pd.DataFrame(out)


def region_pattern() -> pd.DataFrame:
    """How the crop mix of each region differs from the country: ratio of the crop's share among
    the crops reported at that level (kraje 2024; NUTS2 2017-2021 for the crops the kraj tables lack)."""
    a = pd.read_csv(VEG / "crop_areas.csv")
    pat = {}
    k = a[(a.region_level == "kraj") & (a.year == 2024) & a.crop.isin(["wheat_total", "barley_total", "rye", "oats", "triticale",
                                                                    "grain_maize", "rapeseed_total", "poppy", "pulses", "soybean"])]
    k = k.groupby(["region_code", "crop"]).area_ha.mean().unstack().fillna(0.0)
    sh = k.div(k.sum(axis=1), axis=0)
    nat = k.sum(axis=0) / k.sum(axis=0).sum()
    rk = sh.div(nat, axis=1)
    n = a[(a.region_level == "nuts2") & a.region_code.str.startswith("CZ") & a.crop.isin(["barley_total", "rapeseed_total", "silage_maize",
                                                                                          "sugar_beet", "sunflower", "potatoes"])]
    n = n.groupby(["region_code", "crop"]).area_ha.mean().unstack().fillna(0.0)
    shn = n.div(n[["barley_total", "rapeseed_total"]].sum(axis=1), axis=0)
    natn = n.sum(axis=0) / n[["barley_total", "rapeseed_total"]].sum(axis=1).sum()
    rn = shn.div(natn, axis=1)
    to_group = {"wheat_total": ["winter wheat", "spring wheat"], "barley_total": ["winter barley", "spring barley"], "rye": ["rye"],
                "oats": ["oats"], "triticale": ["triticale"], "grain_maize": ["grain maize"], "rapeseed_total": ["winter rapeseed"],
                "poppy": ["poppy"], "pulses": ["pulses"]}
    to_group2 = {"silage_maize": ["silage maize"], "sugar_beet": ["sugar beet"], "sunflower": ["sunflower"], "potatoes": ["potatoes"]}
    for reg in rk.index:
        row = {c: 1.0 for c in KC_CROP}
        for c, gs in to_group.items():
            for grp in gs:
                row[grp] = float(rk.loc[reg, c])
        n2 = reg[:4]
        if n2 in rn.index:
            for c, gs in to_group2.items():
                if c not in rn.columns or not np.isfinite(rn.loc[n2, c]):
                    continue
                for grp in gs:
                    row[grp] = float(rn.loc[n2, c])
        pat[reg] = row
    return pd.DataFrame(pat).T.clip(0.2, 5.0)


def kc_history(mix: pd.DataFrame, yld: pd.DataFrame) -> np.ndarray:
    """Cropland coefficient by year and month for a crop mix (areas, any unit)."""
    share = mix.div(mix.sum(axis=1), axis=0)
    ref = yld.loc[REF[0]:REF[1]].mean()
    out = np.zeros((len(mix), 12))
    for crop in mix.columns:
        if crop in LAI_OF_YIELD and crop in yld.columns:
            a0, b0 = LAI_OF_YIELD[crop]
            lai, lai_ref = a0 + b0 * yld[crop].values, a0 + b0 * ref[crop]
            kc = np.stack([crop_kc(crop, l, lai_ref) for l in lai])
        else:
            kc = np.repeat(np.asarray(KC_CROP[crop], float)[None, :], len(mix), 0)
        out += share[crop].values[:, None] * kc
    return out


def crops(verbose=True):
    """Cropland factors by region, year and month -> data/veg/crop_factor.csv, with the parts
    due to the crop mix, to the canopy (yield) and to rapeseed alone."""
    mix, yld, pat = national_mix(), national_yield(), region_pattern()
    mix.round(0).to_csv(VEG / "crop_mix_cz.csv")
    yld.round(2).to_csv(VEG / "crop_yield_smooth_cz.csv")
    pat.round(2).to_csv(VEG / "crop_region_pattern.csv")
    regs = ["CZ"] + list(pat.index)
    rows = []
    yr = mix.index.values
    refm = (yr >= REF[0]) & (yr <= REF[1])
    yld_const = pd.DataFrame(np.repeat(yld.loc[REF[0]:REF[1]].mean().values[None, :], len(yld), 0), index=yld.index, columns=yld.columns)
    for reg in regs:
        m = mix if reg == "CZ" else mix * pat.loc[reg].reindex(mix.columns).values[None, :]
        m = m.div(m.sum(axis=1), axis=0)
        # rapeseed held at its 1961-1980 share, the other crops filling in proportionally
        nr = m.copy()
        early = m.loc[1961:1980, "winter rapeseed"].mean()
        other = nr.drop(columns="winter rapeseed")
        nr = other.div(other.sum(axis=1), axis=0) * (1 - early)
        nr["winter rapeseed"] = early
        nr = nr[m.columns]
        mix_const = pd.DataFrame(np.repeat(m.loc[REF[0]:REF[1]].mean().values[None, :], len(m), 0), index=m.index, columns=m.columns)
        full = kc_history(m, yld)
        base = full[refm].mean(0)
        variants = {"factor": full, "mix_only": kc_history(m, yld_const), "canopy_only": kc_history(mix_const, yld),
                    "no_rapeseed_growth": kc_history(nr, yld)}
        for name, kc in variants.items():
            f = kc / base[None, :]
            for i, y in enumerate(yr):
                rows.append(dict(region=reg, variant=name, year=int(y), **{f"m{k + 1}": round(float(f[i, k]), 4) for k in range(12)},
                                 kc_year=round(float(kc[i].mean()), 4)))
    out = pd.DataFrame(rows)
    out.to_csv(VEG / "crop_factor.csv", index=False)
    # crop-mix scenarios with the canopy of the last ten years: factor by region and month
    srows = []
    last = slice(int(yr[-10]), int(yr[-1]))
    y_now = pd.DataFrame(np.repeat(yld.loc[last].mean().values[None, :], 1, 0), columns=yld.columns)
    y_all = pd.concat([yld.loc[REF[0]:REF[1]], y_now])               # reference years first, scenario row last
    for reg in regs:
        m = mix if reg == "CZ" else mix * pat.loc[reg].reindex(mix.columns).values[None, :]
        m = m.div(m.sum(axis=1), axis=0)
        now = m.loc[last].mean()
        variants = {"today": now.copy()}
        v = now.copy()                                # half of the rapeseed back to clover, alfalfa and grass on arable land
        v["perennial fodder"] += 0.5 * v["winter rapeseed"]
        v["winter rapeseed"] *= 0.5
        variants["crop_less_rapeseed"] = v
        variants["crop_mix_1989"] = m.loc[1985:1989].mean()
        base = kc_history(m.loc[REF[0]:REF[1]], yld.loc[REF[0]:REF[1]]).mean(0)
        for name, sh in variants.items():
            mm_ = pd.concat([m.loc[REF[0]:REF[1]], sh.to_frame().T])
            kc = kc_history(mm_, y_all)[-1]
            srows.append(dict(region=reg, scenario=name, **{f"m{k + 1}": round(float(kc[k] / base[k]), 4) for k in range(12)},
                              kc_year=round(float(kc.mean()), 4)))
    sc = pd.DataFrame(srows)
    sc.to_csv(VEG / "crop_scenarios.csv", index=False)
    if verbose:
        sh = mix.div(mix.sum(axis=1), axis=0) * 100
        print("crop mix of the Czech lands, % of arable land")
        print(sh.loc[[1961, 1970, 1980, 1989, 2000, 2010, 2020, 2025]].round(1).T.to_string())
        print("\nsmoothed yield, t/ha")
        print(yld.loc[[1961, 1970, 1980, 1989, 2000, 2010, 2020, 2025]].round(1).T.to_string())
        d = out[(out.region == "CZ")]
        for v in ("factor", "mix_only", "canopy_only", "no_rapeseed_growth"):
            x = d[d.variant == v].set_index("year")
            dec = x.groupby((x.index // 10) * 10)[[f"m{k}" for k in range(1, 13)] + ["kc_year"]].mean()
            print(f"\n{v}: factor by decade and month (1 = 1981-2010), last column mean coefficient")
            print(dec.round(3).to_string())
        print("\ncrop-mix scenarios, Czech lands: factor by month and mean coefficient")
        print(sc[sc.region == "CZ"].drop(columns="region").to_string(index=False))
        print("\nregional pattern (share relative to the country)")
        print(pat.loc[[r for r in ("CZ063", "CZ064", "CZ071", "CZ072") if r in pat.index]].round(2).T.to_string())
    return out


# ---------------------------------------------------------------------------------------------
# forest and grass from satellite leaf area
LAI_FILE = "lai_gimms4g.nc"
CLC_CLASS = {"forest": (23, 24, 25, 29), "grass": (18, 26), "crop": (12, 13, 19, 20, 21)}
LAI_REGION = {"CZ063": "CZ063", "CZ064": "CZ064", "CZ071": "CZ071", "CZ072": "CZ072", "CZ053": "CZ053",
              "CZ031": "CZ063", "CZ080": "CZ071", "CZ052": "CZ053", "CZ020": "CZ063",
              "AT124": "AT", "AT125": "AT", "AT123": "AT", "AT126": "AT", "AT313": "AT",
              "SK021": "SK", "SK022": "SK", "SK031": "SK", "SK023": "SK", "SK010": "SK"}
SOIL_SHARE = 0.3                 # part of the evaporation not tied to the canopy
SMOOTH = 5                       # years; trend and disturbance, not the weather of single years


def lai_cells():
    """Land-cover shares (CORINE 2018) and region of every cell of the leaf-area grid."""
    import geopandas as gpd
    import rasterio
    import xarray as xr
    from pyproj import Transformer
    from shapely.geometry import Point
    f = VEG / "lai_cells.csv"
    if f.exists():
        return pd.read_csv(f)
    d = xr.open_dataset(VEG / LAI_FILE)
    lat, lon = d.lat.values, d.lon.values
    dy, dx = abs(lat[1] - lat[0]), abs(lon[1] - lon[0])
    with rasterio.open(VEG / "clc_2018.tif") as r:
        a = r.read(1)
        tr = r.transform
    step = 2                                           # every second pixel is plenty for 1/12-degree cells
    rows, cols = np.meshgrid(np.arange(0, a.shape[0], step), np.arange(0, a.shape[1], step), indexing="ij")
    x = tr.c + (cols + 0.5) * tr.a
    y = tr.f + (rows + 0.5) * tr.e
    lo, la = Transformer.from_crs(3035, 4326, always_xy=True).transform(x.ravel(), y.ravel())
    ci = np.round((lo - lon[0]) / dx).astype(int)
    ri = np.round((lat[0] - la) / dy).astype(int)
    ok = (ci >= 0) & (ci < len(lon)) & (ri >= 0) & (ri < len(lat))
    code = a[rows.ravel(), cols.ravel()]
    ok &= code != 255
    cell = ri[ok] * len(lon) + ci[ok]
    n = np.bincount(cell, minlength=len(lat) * len(lon)).astype(float)
    out = pd.DataFrame({"row": np.repeat(np.arange(len(lat)), len(lon)), "col": np.tile(np.arange(len(lon)), len(lat)),
                        "lat": np.repeat(lat, len(lon)), "lon": np.tile(lon, len(lat)), "n": n})
    for k, codes in CLC_CLASS.items():
        out[k] = np.bincount(cell[np.isin(code[ok], codes)], minlength=len(n)) / np.maximum(n, 1)
    nuts = gpd.read_file(ROOT / "data/raw/admin/nutsrg_3_03M.json").set_crs(4326, allow_override=True)
    pts = gpd.GeoDataFrame(out[["row", "col"]], geometry=[Point(xy) for xy in zip(out.lon, out.lat)], crs=4326)
    j = gpd.sjoin(pts, nuts[["id", "geometry"]], how="left", predicate="within").drop_duplicates(["row", "col"])
    out["nuts3"] = j.id.values
    out["region"] = out.nuts3.map(LAI_REGION)
    out.round(4).to_csv(f, index=False)
    return out


def season_position() -> pd.DataFrame:
    """Where in its season the model's vegetation stands, by year and month: the mean effective
    day of year after the temperature shift of voda/model/pheno.py (columns nat, crop)."""
    f = VEG / "pheno_position.csv"
    if f.exists():
        return pd.read_csv(f, index_col=[0, 1])
    from voda.model import pheno
    from voda.model.basin import Basin
    b = Basin(start="1961-01-01", end="2025-12-31")
    tb = (b.area / b.area.sum()).astype(b.T.dtype) @ b.T
    eff = pheno.shifts(b.time, tb)
    d = pd.DataFrame({"nat": eff[0], "crop": eff[1]}, index=b.time)
    out = d.groupby([d.index.year, d.index.month]).mean().round(2)
    out.index.names = ["year", "month"]
    out.to_csv(f)
    return out


def lai():
    """Leaf area by land cover, region, year and month from the cells dominated by one cover,
    and the factors for forest and grass -> data/veg/lai_factor.npz, data/veg/lai_class_region.csv.

    The model already moves its vegetation season with temperature (pheno.py), so the factor is
    the observed leaf area against the leaf area the model's shifted season expects: what is left
    is the change of canopy density, and whatever the temperature rule misses of the timing."""
    import xarray as xr
    cells = lai_cells()
    d = xr.open_dataset(VEG / LAI_FILE)
    L = d.LAI.resample(time="MS").mean().values           # month, lat, lon
    t = pd.date_range(str(d.time.values[0])[:7], periods=L.shape[0], freq="MS")
    yrs = np.arange(t.year.min(), t.year.max() + 1)
    L = L.reshape(len(yrs), 12, -1)
    rows = []
    series = {}
    for cls, thr in (("forest", 0.6), ("crop", 0.7), ("grass", 0.25)):
        for reg in sorted(cells.region.dropna().unique()) + ["all"]:
            m = (cells[cls] >= thr) & (cells.n > 0) & (cells.region.notna() if reg == "all" else cells.region == reg)
            if cls == "grass":
                m &= cells.crop < 0.35                # grassland cells: little arable land in them
            if m.sum() < 8:
                continue
            w = cells[cls].values[m.values] ** 2
            x = L[:, :, m.values]
            lai_rm = np.nansum(x * w, axis=2) / np.nansum(np.where(np.isfinite(x), w, 0.0), axis=2)   # year, month
            series[(cls, reg)] = (lai_rm, int(m.sum()))
            for i, y in enumerate(yrs):
                rows.append(dict(cover=cls, region=reg, cells=int(m.sum()), year=int(y), **{f"m{k + 1}": round(float(lai_rm[i, k]), 3) for k in range(12)}))
    pd.DataFrame(rows).to_csv(VEG / "lai_class_region.csv", index=False)

    from voda.model.pheno import MID
    pos = season_position()

    def factor(lai_rm, kind, shifted=True):
        """Leaf area (year, month) -> coefficient factor for 1961-2025."""
        obs = pd.DataFrame(lai_rm, index=yrs)
        ref = obs.loc[max(REF[0], yrs[0]):REF[1]].mean().values
        exp = np.repeat(ref[None, :], len(yrs), 0)
        if shifted:                                   # the reference season read where the model stands in it
            x = np.r_[MID[-1] - 365.0, MID, MID[0] + 365.0]
            y = np.r_[ref[-1], ref, ref[0]]
            e = pos[kind].unstack().reindex(yrs).values
            exp = np.interp(e, x, y)
        sm = obs.rolling(SMOOTH, center=True, min_periods=3).mean().values
        ex = pd.DataFrame(exp, index=yrs).rolling(SMOOTH, center=True, min_periods=3).mean().values
        f = SOIL_SHARE + (1 - SOIL_SHARE) * cover(sm) / cover(ex)
        f[:, [10, 11, 0, 1, 2]] = 1.0                 # November-March: snow and low sun, no usable signal
        f = pd.DataFrame(f, index=yrs).reindex(YEARS)
        f.loc[:yrs[0] - 1] = f.loc[yrs[0]:yrs[0] + 4].mean().values       # before the satellite record
        f.loc[yrs[-1] + 1:] = f.loc[yrs[-1] - 2:yrs[-1]].mean().values     # after it
        return f.values

    reg = units_regions()
    ureg = reg.nuts3.map(LAI_REGION).fillna("all").values
    out = {"years": YEARS}
    tab = []
    for cls in ("forest", "grass", "crop"):
        kind = "crop" if cls == "crop" else "nat"
        fr = {r: factor(series[(c, r)][0], kind) for (c, r) in series if c == cls}
        raw = factor(series[(cls, "all")][0], kind, shifted=False)
        for i, y in enumerate(YEARS):
            tab.append(dict(cover=cls, region="all, calendar months", year=int(y), **{f"m{k + 1}": round(float(raw[i, k]), 4) for k in range(12)}))
        arr = np.ones((int(reg.uid.max()) + 1, len(YEARS), 12), np.float32)
        for uid, r in zip(reg.uid.values, ureg):
            arr[int(uid)] = fr.get(r, fr["all"])
        out[cls] = arr
        for r, f in fr.items():
            for i, y in enumerate(YEARS):
                tab.append(dict(cover=cls, region=r, year=int(y), **{f"m{k + 1}": round(float(f[i, k]), 4) for k in range(12)}))
    tab = pd.DataFrame(tab)
    tab.to_csv(VEG / "lai_factor.csv", index=False)
    np.savez_compressed(VEG / "lai_factor.npz", **out)
    mm = [f"m{k}" for k in range(3, 11)]
    print("cells used:", {k: v[1] for k, v in series.items()})
    for cls in ("forest", "grass", "crop"):
        x = tab[(tab.cover == cls) & (tab.region == "all")].set_index("year")
        print(f"\n{cls}: leaf area index of the reference years by month (Mar-Oct):",
              np.round(np.nanmean(series[(cls, 'all')][0][:29], axis=0)[2:10], 2))
        print(f"{cls}: factor by decade, March-October, against the model's temperature-shifted season")
        print(x.groupby((x.index // 10) * 10)[mm].mean().round(3).to_string())
        x = tab[(tab.cover == cls) & (tab.region == "all, calendar months")].set_index("year")
        print(f"{cls}: the same against fixed calendar months (includes the shift of the season)")
        print(x.groupby((x.index // 10) * 10)[mm].mean().round(3).to_string())
    # the cropland history from statistics against the satellite, same months
    cf = VEG / "crop_factor.csv"
    if cf.exists():
        c = pd.read_csv(cf)
        c = c[(c.region == "CZ") & (c.variant == "factor")].set_index("year")
        print("\ncropland from crop statistics, for comparison (coefficient factor, not damped by the soil share)")
        print(c.groupby((c.index // 10) * 10)[mm].mean().round(3).to_string())


# ---------------------------------------------------------------------------------------------
# land use by year
HILDA = {"forest": (441, 442), "grass": (33, 55, 66), "crop": (22,), "urban": (11,), "water": (77,)}
LU_SMOOTH = 15                   # years; the source follows the national statistics, whose 2002
                                 # change of method puts ten years of grassing-over into one year


def landuse():
    """Change of the land-cover shares of every unit against 2020, 1961-2025, from the HILDA+
    annual land-use history (1 km) -> data/veg/landuse_units.npz (dfrac: unit, class, year).
    The model's own shares (ESA WorldCover, about 2020) stay the reference; only the change is
    taken from HILDA+. Arable land lost goes to or comes from both cropland classes in the
    unit's own proportion (done at run time, see basin.py)."""
    import geopandas as gpd
    import xarray as xr
    from rasterio import features
    from rasterio.transform import from_origin
    from voda.model import core
    d = xr.open_dataset(VEG / "hildaplus_v2b_1960_2020_lulc.nc")
    lat, lon = d.lat.values, d.lon.values
    dy, dx = abs(lat[1] - lat[0]), abs(lon[1] - lon[0])
    u = gpd.read_file(MODEL / "units.gpkg")[["uid", "geometry"]].to_crs(4326)
    tr = from_origin(lon[0] - dx / 2, lat[0] + dy / 2, dx, dy)
    zone = features.rasterize(((g, int(i) + 1) for g, i in zip(u.geometry, u.uid)), out_shape=(len(lat), len(lon)),
                              transform=tr, fill=0, dtype="int32")
    n = int(u.uid.max()) + 1
    cnt = np.bincount(zone.ravel(), minlength=n + 1)[1:].astype(float)
    a = d.lulc.values
    hy = pd.to_datetime(d.time.values).year.values
    cls = list(HILDA)
    sh = np.zeros((n, len(cls), len(hy)))
    for i in range(len(hy)):
        for k, c in enumerate(cls):
            sh[:, k, i] = np.bincount(zone.ravel(), weights=np.isin(a[i], HILDA[c]).ravel().astype(float), minlength=n + 1)[1:]
    sh /= np.maximum(cnt, 1)[:, None, None]
    small = cnt < 4                                    # units smaller than a few cells: the mean change of the basin
    tot = (sh * cnt[:, None, None]).sum(0) / cnt.sum()
    sh[small] = tot[None, :, :]
    sm = pd.DataFrame(sh.reshape(-1, len(hy)).T, index=hy).rolling(LU_SMOOTH, center=True, min_periods=LU_SMOOTH // 2 + 1).mean()
    sm = sm.reindex(YEARS).ffill().bfill()
    sm = sm.values.T.reshape(n, len(cls), len(YEARS))
    d5 = sm - sm[:, :, [list(YEARS).index(2020)]]
    dfrac = np.zeros((n, core.K_CLASSES, len(YEARS)), np.float32)
    for k, c in enumerate(cls):
        dfrac[:, {"forest": core.FOREST, "grass": core.GRASS, "crop": core.CROP, "urban": core.URBAN, "water": core.WATER}[c]] = d5[:, k]
    np.savez_compressed(VEG / "landuse_units.npz", dfrac=dfrac, years=YEARS)
    area = gpd.read_file(MODEL / "units.gpkg", ignore_geometry=True).set_index("uid").area_km2.reindex(range(n)).values
    w = area / area.sum()
    basin = pd.DataFrame({c: (sm[:, k] * w[:, None]).sum(0) * 100 for k, c in enumerate(cls)}, index=YEARS)
    basin.round(2).to_csv(VEG / "landuse_basin.csv")
    print("land use of the model area, % (HILDA+, smoothed)")
    print(basin.loc[[1961, 1970, 1980, 1990, 2000, 2010, 2020]].round(1).T.to_string())


def unit_keys() -> pd.DataFrame:
    """uid -> region key of the crop tables (Czech region, the analogue abroad, or the country)."""
    reg = units_regions()
    have = set(pd.read_csv(VEG / "crop_region_pattern.csv", index_col=0).index)
    key = [ANALOG.get(r, r) for r in reg.nuts3]
    reg["key"] = [k if k in have else "CZ" for k in key]
    return reg[["uid", "key"]]


def scenario_veg(basin, name: str, from_year=2001) -> np.ndarray:
    """Vegetation history with the cropland of a crop-mix scenario from from_year on."""
    from voda.model import core
    sc = pd.read_csv(VEG / "crop_scenarios.csv")
    sc = sc[sc.scenario == name].set_index("region")[[f"m{k}" for k in range(1, 13)]]
    uk = unit_keys()
    veg = basin.veg.copy()
    i0 = int(np.searchsorted(basin.veg_years, from_year))
    f = np.clip(sc.loc[uk.key.values].values, 0.8, 1.2).astype(np.float32)
    for c in (core.CROP, core.CROP_DRAINED):
        veg[uk.uid.values, c, i0:, :] = f[:, None, :]
    return veg


CUT_ET = 0.45           # share of forest evaporation missing on a fresh clear-cut (FITTED to the gauges, foresttest)
CUT_RECOVERY = 15       # years until the young stand evaporates like the old one (ASSUMED, linear)
CUT_BASE = (2001, 2015)  # years whose mean loss counts as ordinary forestry


def clearcut(years, f_forest, c=CUT_ET, recover=CUT_RECOVERY) -> np.ndarray:
    """Factor on the forest class by unit and year (n, ny) from tree-cover loss (Hansen GFC by unit,
    data/veg/forest/gfc_loss_units.parquet, written by voda.model.foresttest.loss_units).

    Open ground of a year = loss of that year (half weight) and of earlier years, fading linearly over
    `recover` years. Only what exceeds the steady state of the mean loss of CUT_BASE counts, relative to
    the forest area of the unit. Before the record and after it the loss is taken as that mean, so the
    factor is 1 before 2001 and returns to 1 `recover` years after the last record year.
    """
    L = pd.read_parquet(VEG / "forest" / "gfc_loss_units.parquet").set_index("uid")
    ly = np.array([int(k) for k in L.columns])
    L = L.values                                                     # % of the unit area, (n, nl)
    base = L[:, (ly >= CUT_BASE[0]) & (ly <= CUT_BASE[1])].mean(1)
    r = lambda a: np.where(a == 0, 0.5, np.clip(1.0 - a / recover, 0.0, 1.0))      # noqa: E731
    steady = base * r(np.arange(0, recover + 1)).sum()
    years = np.asarray(years)
    out = np.ones((L.shape[0], len(years)), np.float32)
    ff = np.maximum(np.asarray(f_forest, float) * 100.0, 1.0)          # forest, % of the unit area
    for j, t in enumerate(years):
        ages = t - np.arange(t - recover, t + 1)                     # loss years t-recover .. t
        yy = t - ages
        loss = np.stack([L[:, list(ly).index(y)] if y in ly else base for y in yy], 1)
        x = ((loss * r(ages)[None, :]).sum(1) - steady) / ff
        out[:, j] = 1.0 - c * np.clip(x, -0.2, 0.9)
    return out


def with_clearcut(factor, years, f_forest, c=CUT_ET, recover=CUT_RECOVERY, until=None):
    """Vegetation table with the clear-cut factor on the forest class; the table is extended beyond its
    last slab until the cut areas have recovered. Returns (factor, years)."""
    from voda.model import core
    years = np.asarray(years)
    until = int(years[-1] + recover + 1) if until is None else until
    if until > years[-1]:
        add = np.arange(years[-1] + 1, until + 1)
        factor = np.concatenate([factor, np.repeat(factor[:, :, -1:], len(add), axis=2)], axis=2)
        years = np.append(years, add)
    else:
        factor = factor.copy()
    factor[:, core.FOREST] *= clearcut(years, f_forest, c, recover)[:, :, None]
    return factor, years


MIXED_ET = 0.12         # a mixed or broadleaved stand evaporates this much less than spruce over the year (ASSUMED,
                        # the range of paired stand studies is 10-15 %: less interception, above all in winter)
CALAMITY = (2018, 2025)


def cut_share(f_forest) -> np.ndarray:
    """Share of each unit's forest that lost its tree cover in the calamity years."""
    L = pd.read_parquet(VEG / "forest" / "gfc_loss_units.parquet").set_index("uid")
    x = L[[str(y) for y in range(CALAMITY[0], CALAMITY[1] + 1)]].sum(axis=1).values
    return np.clip(x / np.maximum(np.asarray(f_forest, float) * 100.0, 1.0), 0.0, 1.0)


def mixed_forest_veg(basin) -> np.ndarray:
    """Vegetation history with mixed stands in place of spruce on the areas cleared in the calamity,
    as if in place throughout (like the other measures)."""
    from voda.model import core
    veg = basin.veg.copy()
    veg[:, core.FOREST] *= (1.0 - MIXED_ET * cut_share(basin.units.f_forest.values))[:, None, None].astype(np.float32)
    return veg


def build():
    """data/model/veg_history.npz: factor (unit, class, year, month) and years."""
    from voda.model import core
    reg = units_regions()
    f = pd.read_csv(VEG / "crop_factor.csv")
    f = f[f.variant == (sys.argv[2] if len(sys.argv) > 2 else "factor")]
    have = set(f.region)
    yrs = np.sort(f.year.unique())
    tab = {r: g.sort_values("year")[[f"m{k}" for k in range(1, 13)]].values for r, g in f.groupby("region")}
    n = len(reg)
    K = core.K_CLASSES
    fac = np.ones((n, K, len(yrs), 12), np.float32)
    ci = [core.CROP, core.CROP_DRAINED]
    key = [ANALOG.get(r, r) for r in reg.nuts3]
    key = [k if k in have else "CZ" for k in key]
    order = np.argsort(reg.uid.values)
    for row, k in zip(order, np.asarray(key)[order]):
        for c in ci:
            fac[int(reg.uid.values[row]), c] = tab[k]
    lf = VEG / "lai_factor.npz"                       # forest and grass from satellite leaf area, if built
    if lf.exists():
        z = np.load(lf)
        for cname in ("forest", "grass"):
            if cname in z:
                c = {"forest": core.FOREST, "grass": core.GRASS}[cname]
                yi = np.searchsorted(yrs, z["years"])
                fac[:, c][:, yi, :] = z[cname]
    fac = np.clip(fac, 0.8, 1.2)
    # one more slab after the last year: the mean of the final ten years, used for all later years
    fac = np.concatenate([fac, fac[:, :, -10:].mean(2, keepdims=True)], axis=2)
    yrs = np.append(yrs, yrs[-1] + 1)
    # bark-beetle clear-cuts and their regrowth on the forest class; the table runs on until they have recovered
    attrs = pd.read_parquet(MODEL / "unit_attrs.parquet").sort_values("uid")
    fac, yrs = with_clearcut(fac, yrs, attrs.f_forest.values)
    extra = {}
    lu = VEG / "landuse_units.npz"
    if lu.exists():
        df = np.load(lu)["dfrac"]
        df = np.concatenate([df, df[:, :, -1:]], axis=2)
        extra["dfrac"] = np.concatenate([df, np.repeat(df[:, :, -1:], len(yrs) - df.shape[2], axis=2)], axis=2).astype(np.float32)
    np.savez_compressed(MODEL / "veg_history.npz", factor=fac, years=yrs, **extra)
    print("veg_history.npz", fac.shape, "crop factor range", fac[:, ci[0]].min().round(3), fac[:, ci[0]].max().round(3),
          "forest", fac[:, core.FOREST].min().round(3), fac[:, core.FOREST].max().round(3), "land use:", "dfrac" in extra)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "regions":
        r = units_regions()
        print(r.groupby(["nuts3", "nuts3_name"]).size())
    elif cmd == "crops":
        crops()
    elif cmd == "lai":
        lai()
    elif cmd == "landuse":
        landuse()
    elif cmd == "build":
        build()
