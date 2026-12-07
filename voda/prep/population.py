"""Population history 1961-2025 per catchment unit (time-varying water-use driver).

Inputs (downloaded, untrusted, under data/raw/population/):
  globpop/globpop_count_<year>_bbox.tif   GlobPOP v2 counts, 30 arcsec, 1990-2022 (Liu et al.,
                                          Zenodo 10.5281/zenodo.11179644, CC BY 4.0), cropped to
                                          lon 12-19 E, lat 48-51.1 N (whole of Czechia).
  hyde33/hyde33_population_bbox.nc        HYDE 3.3 population, 5 arcmin, yearly 1950-2023
                                          (Klein Goldewijk et al.; mirror Zenodo
                                          10.5281/zenodo.23208896, CC BY), same crop.
National totals for Czechia (census and year-end counts, ČSÚ) are quoted in CZ_TOTAL below.

Method (details and caveats in data/human/population/README_population.md):
  1. Units and NUTS-3 regions are rasterised on a 3 arcsec grid; every GlobPOP / HYDE cell is
     split between units (and countries) by area, population assumed uniform within a cell.
  2. 1991-2022 (GlobPOP years 1991, 2001, 2011, 2021, 2022): unit population from GlobPOP. The
     Czech part is scaled so that the GlobPOP sum over all of Czechia equals the census total
     (1991/2001/2011/2021) or the mean of the ČSÚ year-end counts (2022).
  3. 1961/1970/1980: the 1991 unit field is carried back with HYDE's relative change per unit,
     P_u(y) = P_u(1991) * H_u(y)/H_u(1991); the Czech part is then rescaled so that Czechia
     follows the census totals (relative change of the national HYDE sum replaced by the census
     ratio). Austria and Slovakia keep HYDE's own change.
  4. 2023-2025: 2022 pattern; the Czech part scaled to ČSÚ year-end counts (yearly mean);
     Austrian and Slovak parts held at 2022 (estimated).
  5. Yearly values between anchor years by linear interpolation.

    python -m voda.prep.population weights   # unit x grid-cell overlap tables (cached)
    python -m voda.prep.population build     # population_units.parquet, population_summary.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/population"
OUT = ROOT / "data/human/population"
MODEL = ROOT / "data/model"

FINE = 1 / 1200                      # 3 arcsec
BOX = (15.0, 48.5, 19.0, 50.25)      # lon0, lat0, lon1, lat1 (units extent, snapped to 5')
YEARS = np.arange(1961, 2026)
GLOBPOP_YEARS = [1991, 2001, 2011, 2021, 2022]
HYDE_YEARS = [1961, 1970, 1980]
COUNTRY_CODE = {"CZ": 1, "AT": 2, "SK": 3, "PL": 4}

# Czechia, total population used to scale the Czech part (persons).
# Census: ČSÚ, https://csu.gov.cz/docs/107508/333e40e9-c805-69ea-80dd-96945cfa1d1a/130055260102.pdf
#   (1961-2001 permanently resident, 2011/2021 usually resident).
# Year-end: ČSÚ "Pohyb obyvatelstva" releases (end 2022 = 10 900 555 - 73 026; end 2023, 2024,
#   2025), https://csu.gov.cz/rychle-informace/pohyb-obyvatelstva-rok-2023 ,
#   https://csu.gov.cz/rychle-informace/pohyb-obyvatelstva-4-ctvrtleti-2024 ,
#   https://csu.gov.cz/produkty/cesko-melo-v-roce-2025-rekordni-pocet-obyvatel-ale-minimum-narozenych
CZ_CENSUS = {1961: 9_571_531, 1970: 9_807_697, 1980: 10_291_927, 1991: 10_302_215,
             2001: 10_230_060, 2011: 10_436_560, 2021: 10_524_167}
CZ_YEAR_END = {2022: 10_827_529, 2023: 10_900_555, 2024: 10_909_500, 2025: 10_915_839}


def cz_total(year: int) -> float:
    """Czech total for an anchor year: census, or the mean of two year-end counts (derived);
    for 2022 the census 2021 count stands in for the end of 2021."""
    if year in CZ_CENSUS:
        return float(CZ_CENSUS[year])
    prev = CZ_YEAR_END.get(year - 1, CZ_CENSUS[2021])
    return 0.5 * (prev + CZ_YEAR_END[year])


# ---------------------------------------------------------------- rasterising / overlap weights
def _fine_rasters():
    import geopandas as gpd
    from rasterio import features
    from rasterio.transform import from_origin

    lon0, lat0, lon1, lat1 = BOX
    nx, ny = round((lon1 - lon0) / FINE), round((lat1 - lat0) / FINE)
    tr = from_origin(lon0, lat1, FINE, FINE)
    u = gpd.read_file(MODEL / "units.gpkg").to_crs(4326)
    uid = features.rasterize(((g, int(i) + 1) for g, i in zip(u.geometry, u.uid)),
                             out_shape=(ny, nx), transform=tr, fill=0, dtype="int32")
    n = gpd.read_file(ROOT / "data/raw/admin/nutsrg_3_03M.json").set_crs(4326, allow_override=True)
    n = n[n.id.str[:2].isin(COUNTRY_CODE)]
    cty = features.rasterize(((g, COUNTRY_CODE[i[:2]]) for g, i in zip(n.geometry, n.id)),
                             out_shape=(ny, nx), transform=tr, fill=0, dtype="uint8")
    return uid, cty


def _pairs(uid, cty, agg: int, col0: int, row0: int):
    """Overlap of fine pixels with coarse cells of `agg` fine pixels; coarse cell (r, c) counted
    from (row0, col0) in the coarse raster. Returns DataFrame row, col, uid, country, frac."""
    ny, nx = uid.shape
    r = np.arange(ny) // agg + row0
    c = np.arange(nx) // agg + col0
    rr, cc = np.meshgrid(r, c, indexing="ij")
    m = uid > 0
    key = pd.DataFrame({"row": rr[m], "col": cc[m], "uid": uid[m] - 1, "cty": cty[m]})
    g = key.groupby(["row", "col", "uid", "cty"]).size().rename("n").reset_index()
    g["frac"] = g.n / agg ** 2
    return g.drop(columns="n")


def weights():
    import rasterio
    import xarray as xr

    uid, cty = _fine_rasters()
    lon0, lat0, lon1, lat1 = BOX
    with rasterio.open(RAW / "globpop/globpop_count_1991_bbox.tif") as s:
        t = s.transform
        assert abs(t.a - 1 / 120) < 1e-9
        col0 = round((lon0 - t.c) / t.a)
        row0 = round((t.f - lat1) / -t.e)
    gp = _pairs(uid, cty, 10, col0, row0)
    h = xr.open_dataset(RAW / "hyde33/hyde33_population_bbox.nc")
    hlon0 = float(h.lon[0]) - 1 / 24
    hlat1 = float(h.lat[0]) + 1 / 24
    hy = _pairs(uid, cty, 100, round((lon0 - hlon0) * 12), round((hlat1 - lat1) * 12))
    gp.to_parquet(RAW / "w_globpop.parquet")
    hy.to_parquet(RAW / "w_hyde.parquet")
    print("globpop pairs", len(gp), "hyde pairs", len(hy))


# ---------------------------------------------------------------- national masks on coarse grids
def _country_of_cells(transform, shape):
    import geopandas as gpd
    from rasterio import features
    n = gpd.read_file(ROOT / "data/raw/admin/nutsrg_3_03M.json").set_crs(4326, allow_override=True)
    return n, lambda prefix: features.rasterize(
        ((g, 1) for g, i in zip(n.geometry, n.id) if i.startswith(prefix)),
        out_shape=shape, transform=transform, fill=0, dtype="uint8").astype(bool)


def _read_globpop(year):
    import rasterio
    with rasterio.open(RAW / f"globpop/globpop_count_{year}_bbox.tif") as s:
        a = s.read(1).astype("float64")
        a[a < 0] = 0.0
        return a, s.transform


def _read_hyde():
    import xarray as xr
    from rasterio.transform import from_origin
    h = xr.open_dataset(RAW / "hyde33/hyde33_population_bbox.nc")
    tr = from_origin(float(h.lon[0]) - 1 / 24, float(h.lat[0]) + 1 / 24, 1 / 12, 1 / 12)
    return h.population.fillna(0.0), tr


def _to_units(arr, w, nunits):
    """Unit x country population from a coarse array and an overlap table."""
    v = arr[w.row.values, w.col.values] * w.frac.values
    out = np.zeros((nunits, 4))
    np.add.at(out, (w.uid.values, np.clip(w.cty.values, 0, 3).astype(int)), v)
    # country code 0 (outside the NUTS polygons, border slivers) goes to the unit's main country
    return out


def build():
    units = pd.read_parquet(MODEL / "units.parquet").sort_values("uid").reset_index(drop=True)
    nu = len(units)
    wg = pd.read_parquet(RAW / "w_globpop.parquet")
    wh = pd.read_parquet(RAW / "w_hyde.parquet")
    wg.loc[wg.cty == 4, "cty"] = 1          # Polish slivers on the Jeseníky ridge: count as CZ
    wh.loc[wh.cty == 4, "cty"] = 1

    # --- GlobPOP anchor years, Czech part scaled to national totals
    anchors, notes = {}, {}
    _, tr = _read_globpop(1991)
    a91, _ = _read_globpop(1991)
    nuts, mask = _country_of_cells(tr, a91.shape)
    cz_mask = mask("CZ")
    regions = {k: mask(k) for k in ["CZ064", "CZ071", "CZ072", "CZ063"]}
    checks = []
    for y in GLOBPOP_YEARS:
        a, _ = _read_globpop(y)
        nat = a[cz_mask].sum()
        k = cz_total(y) / nat
        p = _to_units(a, wg, nu)
        p = _fix_unassigned(p)
        p[:, 1] *= k
        anchors[y] = p
        notes[y] = f"GlobPOP {y}; CZ part x{k:.4f} (CZ GlobPOP sum {nat:,.0f} -> {cz_total(y):,.0f})"
        checks.append({"year": y, "source": "GlobPOP", "cz_grid_sum": nat, "cz_target": cz_total(y),
                       "factor": k, **{f"{r}_scaled": a[m].sum() * k for r, m in regions.items()}})

    # --- HYDE back-casting 1961-1980
    h, htr = _read_hyde()
    cz_h = _country_of_cells(htr, h.shape[1:])[1]("CZ")
    hu = {y: _fix_unassigned(_to_units(h.sel(year=y).values, wh, nu)) for y in HYDE_YEARS + [1991]}
    tot = lambda y: hu[y].sum(axis=1)
    hnat = {y: float(h.sel(year=y).values[cz_h].sum()) for y in HYDE_YEARS + [1991]}
    for y in HYDE_YEARS:
        ratio = np.where(tot(1991) > 0, tot(y) / np.maximum(tot(1991), 1e-9), 1.0)
        p = anchors[1991] * ratio[:, None]
        kcz = (CZ_CENSUS[y] / CZ_CENSUS[1991]) / (hnat[y] / hnat[1991])
        p[:, 1] *= kcz
        anchors[y] = p
        notes[y] = (f"GlobPOP 1991 x HYDE 3.3 change {y}/1991 per unit; CZ part x{kcz:.4f} so CZ follows "
                    f"census (HYDE CZ {hnat[y]:,.0f} vs 1991 {hnat[1991]:,.0f})")
        checks.append({"year": y, "source": "HYDE", "cz_grid_sum": hnat[y], "cz_target": CZ_CENSUS[y],
                       "factor": kcz})

    # --- 2023-2025
    for y in (2023, 2024, 2025):
        p = anchors[2022].copy()
        p[:, 1] *= cz_total(y) / cz_total(2022)
        anchors[y] = p
        notes[y] = "2022 pattern; CZ part scaled to ČSÚ year-end counts (mean of year), AT/SK held at 2022"

    # --- yearly interpolation, per country part
    ay = sorted(anchors)
    cube = np.stack([anchors[y] for y in ay])                 # (n_anchor, nu, 4)
    yearly = np.empty((len(YEARS), nu, 4))
    for i in range(nu):
        for c in range(4):
            yearly[:, i, c] = np.interp(YEARS, ay, cube[:, i, c])
    _write(units, yearly, ay, notes, checks, hu)


def _fix_unassigned(p):
    """Move population on pixels outside the NUTS polygons (code 0) to the unit's dominant country."""
    main = np.argmax(p[:, 1:], axis=1) + 1
    p[np.arange(len(p)), main] += p[:, 0]
    p[:, 0] = 0.0
    return p


def _classes(units, pop2021):
    """Present-day settlement class: city core / suburban belt / rural (see README)."""
    from scipy.spatial import cKDTree
    dens = pop2021 / units.area_km2.values
    city = dens >= 1000
    xy = units[["x", "y"]].values
    d = cKDTree(xy[city]).query(xy)[0] / 1000 if city.any() else np.full(len(units), np.inf)
    sub = ~city & ((d <= 12) | (dens >= 300))
    cls = np.where(city, "city", np.where(sub, "suburban", "rural"))
    return cls, dens, d


def _write(units, yearly, anchor_years, notes, checks, hu):
    OUT.mkdir(parents=True, exist_ok=True)
    pop = yearly.sum(axis=2)
    y2021 = list(YEARS).index(2021)
    cls, dens, dist = _classes(units, pop[y2021])
    data_years = set(anchor_years)
    rows = []
    for j, y in enumerate(YEARS):
        status = ("data" if y in data_years else "interpolated")
        rows.append(pd.DataFrame({
            "uid": units.uid.values, "year": y, "pop": pop[j],
            "pop_cz": yearly[j, :, 1], "pop_at": yearly[j, :, 2], "pop_sk": yearly[j, :, 3],
            "status": status}))
    long = pd.concat(rows, ignore_index=True)
    long["status"] = long.status.astype("category")
    long.to_parquet(OUT / "population_units.parquet", index=False)
    pd.DataFrame({"uid": units.uid, "subbasin": units.subbasin, "area_km2": units.area_km2,
                  "dens_2021": dens, "class_2021": cls, "dist_city_km": dist}).to_csv(
        OUT / "population_unit_classes.csv", index=False, float_format="%.3f")

    sb = units.subbasin.replace({"Morava_dolni": "Morava"}).values
    summ = []
    for j, y in enumerate(YEARS):
        p = pop[j]
        summ.append({
            "year": y, "status": "data" if y in data_years else "interpolated",
            "total": p.sum(), "morava": p[sb == "Morava"].sum(), "dyje": p[sb == "Dyje"].sum(),
            "vah_tributaries": p[sb == "Váh"].sum(),
            "czech_part": yearly[j, :, 1].sum(), "austrian_part": yearly[j, :, 2].sum(),
            "slovak_part": yearly[j, :, 3].sum(),
            "city": p[cls == "city"].sum(), "suburban": p[cls == "suburban"].sum(),
            "rural": p[cls == "rural"].sum()})
    summ = pd.DataFrame(summ)
    summ.round(0).to_csv(OUT / "population_summary.csv", index=False)
    pd.DataFrame(checks).to_csv(OUT / "population_calibration.csv", index=False, float_format="%.4f")
    pd.Series(notes).sort_index().to_csv(OUT / "population_anchor_notes.csv", header=["note"])
    print(summ.loc[summ.status == "data"].round(0).to_string())


if __name__ == "__main__":
    {"weights": weights, "build": build}[sys.argv[1]]()
