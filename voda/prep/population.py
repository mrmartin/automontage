"""Population history 1961-2025 per catchment unit (driver of a time-varying water-use term).

Czech part (about 91 % of the basin population): MUNICIPALITY DATA from ČSÚ
  * Historický lexikon obcí 1869-2011 (ČSÚ 2015, territory of 1 Jan 2016): census population of
    every municipality 1961, 1970, 1980, 1991, 2001, 2011.
  * "Počet obyvatel v obcích" at 1 January 2014-2025 (ČSÚ yearly tables; 1 Jan 2021 in the
    version re-based on the 2021 census; 2014-2020 get the re-basing spread back linearly).
  * Databáze demografických údajů za obce (31 Dec 1971-2025): district sums give the yearly shape
    between the censuses (ddu_adjust).
  * Census 2021 per municipality (sldb2021_pohlavi.csv): check only (usual residence; see muni_series).
  Municipalities are located by their point coordinates (33bcdd/souradnice-mest, GitHub, state
  1 Jan 2018). The territory of a municipality is approximated by a multiplicatively weighted
  Voronoi region of its point, the weights calibrated so that each region gets the official area
  (3 arcsec grid, within Czechia). Inside that region the population is spread like the GlobPOP
  1 km grid (mean of its 1991/2001/2011/2021 patterns, fixed in time), so a municipality's people
  fall where its houses are, and every municipality keeps its counted total exactly.

Austrian and Slovak parts: GlobPOP v2 counts (30 arcsec, Liu et al., Zenodo
  10.5281/zenodo.11179644, CC BY 4.0): per-unit linear trend through the nine GlobPOP years
  1990-2022; 1961-1980 carried back with the relative change of HYDE 3.3 (5 arcmin, Klein
  Goldewijk et al., mirror Zenodo 10.5281/zenodo.23208896, CC BY); 2023-2025 held at 2022.

Yearly values are annual means (value at mid-year), linear between data points.
All downloads are under data/raw/population/ (see the README there and
data/human/population/README_population.md).

    python -m voda.prep.population municipalities   # tidy municipality table
    python -m voda.prep.population weights          # unit / municipality / grid overlaps (cached)
    python -m voda.prep.population build            # population_units.parquet, summary csv
"""
from __future__ import annotations

import glob
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/population"
OUT = ROOT / "data/human/population"
MODEL = ROOT / "data/model"

FINE = 1 / 1200                       # 3 arcsec working grid
BOX = (14.75, 48.5, 19.0, 50.5)       # lon0, lat0, lon1, lat1; units extent plus margin, on the 5' grid
YEARS = np.arange(1961, 2026)
GP_REF = [1991, 2001, 2011, 2021]     # GlobPOP patterns used inside municipalities
GP_FOREIGN = [1990, 1991, 2000, 2001, 2010, 2011, 2020, 2021, 2022]
HYDE_YEARS = [1961, 1970, 1980]
COUNTRY_CODE = {"CZ": 1, "AT": 2, "SK": 3, "PL": 4}
CENSUS_DATE = {1961: 1961 + 59 / 365, 1970: 1970 + 334 / 365, 1980: 1980 + 304 / 365,
               1991: 1991 + 61 / 365, 2001: 2001 + 59 / 365, 2011: 2011 + 84 / 365,
               2021: 2021 + 84 / 365}  # 1 Mar 1961, 1 Dec 1970, 1 Nov 1980, 3 Mar 1991, 1 Mar 2001, 26 Mar 2011/2021
LEX_COL = {1961: 21, 1970: 22, 1980: 23, 1991: 24, 2001: 25, 2011: 26}
# Czechia year-end 2024 and 2025 (ČSÚ releases, quoted): used to carry 1 Jan 2025 to 1 Jan 2026.
CZ_END_2024, CZ_END_2025 = 10_909_500, 10_915_839


# ---------------------------------------------------------------- municipality table
def _num(s):
    return pd.to_numeric(s.astype(str).str.replace(r"[^\d.]", "", regex=True).replace("", np.nan),
                         errors="coerce")


def municipalities():
    lex = pd.read_excel(RAW / "csu_lexikon/13008415.xlsx", header=None, skiprows=3)
    o = lex[lex[3] == 4].copy()
    m = pd.DataFrame({"kod_obec": o[5].astype(int).values, "name": o[1].str.strip().values,
                      "lau1": o[4].values, "area_ha": _num(o[11]).values})
    for y, c in LEX_COL.items():
        m[f"c{y}"] = _num(o[c]).values
    s = pd.read_csv(RAW / "csu_sldb2021/sldb2021_pohlavi.csv", dtype=str)
    s = s[(s.uzemi_cis == "43") & s.pohlavi_kod.isna()]
    m["c2021"] = m.kod_obec.map(pd.Series(s.hodnota.astype(float).values, s.uzemi_kod.astype(int).values))
    for f in sorted(glob.glob(str(RAW / "csu_obce_yearly/*.xlsx"))):
        v = pd.read_excel(f, header=None)
        y = int(re.search(r"(20\d\d)\s*$", str(v.iloc[0, 0])).group(1))
        tag = f"j{y}" + ("n" if f.endswith("n03.xlsx") else "")
        ok = pd.to_numeric(v[1], errors="coerce").notna() & pd.to_numeric(v[3], errors="coerce").notna()
        ser = pd.Series(v.loc[ok, 3].astype(float).values, v.loc[ok, 1].astype(int).values)
        m[tag] = m.kod_obec.map(ser)
        miss = ser[~ser.index.isin(m.kod_obec)]
        print(f"{tag}: {ok.sum()} municipalities, {len(miss)} codes not in the 2016 list ({miss.sum():.0f} people)")
    xy = pd.read_csv(RAW / "github_souradnice/souradnice.csv")
    xy = xy.drop_duplicates("Kód obce").set_index("Kód obce")
    m["lat"] = m.kod_obec.map(xy.Latitude)
    m["lon"] = m.kod_obec.map(xy.Longitude)
    OUT.mkdir(parents=True, exist_ok=True)
    m.to_csv(OUT / "municipality_population.csv", index=False)
    print(m[[c for c in m if c[0] in "cj" and c[1].isdigit()]].sum().round(0).to_string())
    print("without coordinates:", m.lat.isna().sum())


def muni_series(m: pd.DataFrame) -> np.ndarray:
    """Annual-mean population (len(YEARS)) per municipality from census and 1 Jan points."""
    t_old = [2014, 2015, 2016, 2017, 2018, 2019, 2020]
    out = np.full((len(m), len(YEARS)), np.nan)
    for i, r in enumerate(m.itertuples(index=False)):
        r = r._asdict()
        # census 2021 (usual residence) is NOT used as a point: at municipality level it differs
        # from the register-based 1 Jan series it sits in (students, commuters: Olomouc 106 063 at
        # the census vs 99 885 on 1 Jan 2021 and 99 496 on 1 Jan 2022); it is kept as a check.
        pts = [(CENSUS_DATE[y], r[f"c{y}"]) for y in (1961, 1970, 1980, 1991, 2001, 2011)]
        # 1 Jan 2014-2020 rest on the 2011 census; spread the 2021 re-basing back linearly
        old21, new21 = r.get("j2021"), r.get("j2021n")
        f = new21 / old21 if (old21 and new21 and old21 > 0) else 1.0
        for y in t_old:
            v = r.get(f"j{y}")
            if v == v and v is not None:
                w = (y - CENSUS_DATE[2011]) / (2021.0 - CENSUS_DATE[2011])
                pts.append((float(y), v * (1 + (f - 1) * w)))
        for y in (2021, 2022, 2023, 2024, 2025):
            v = r.get(f"j{y}n") if y == 2021 else r.get(f"j{y}")
            if v == v and v is not None:
                pts.append((float(y), v))
        if r.get("j2025") == r.get("j2025"):
            pts.append((2026.0, r["j2025"] * CZ_END_2025 / CZ_END_2024))
        pts = sorted((t, v) for t, v in pts if v == v and v is not None)
        if pts:
            t, v = zip(*pts)
            out[i] = np.interp(YEARS + 0.5, t, v)
    return out


DDU_ANCHORS = [1971, 1980, 1991, 2001, 2011, 2014]


def ddu_adjust(m: pd.DataFrame, P: np.ndarray) -> np.ndarray:
    """Give the years between censuses the yearly shape of the district totals.

    ČSÚ "Databáze demografických údajů za obce" (csu_ddu_obce/czXXXX.xlsx, one file per current
    district) has every municipality's population at 31 Dec 1971-2025 on the territory of the
    time. Summed per district, municipal boundary changes inside the district cancel. For each
    district the ratio r(y) = DDU mid-year total / our interpolated total is normalised by its
    value interpolated between the anchor years (censuses and 2014), so census years stay exact,
    and the municipalities of the district are multiplied by it in the in-between years.
    Districts without a file are left linear."""
    years = pd.Index(YEARS)
    P = P.copy()
    for f in sorted(glob.glob(str(RAW / "csu_ddu_obce/cz0*.xlsx"))):
        lau = Path(f).name[:6].upper()
        sel = (m.lau1 == lau).values
        if not sel.any():
            continue
        v = pd.read_excel(f, sheet_name=0)
        v = v[pd.to_numeric(v["Rok"], errors="coerce").notna()]
        rok = v["Rok"].astype(int)
        end = pd.to_numeric(v["Stav 31.12."], errors="coerce").groupby(rok).sum()
        start = pd.to_numeric(v["Stav 1.1."], errors="coerce").groupby(rok).sum()
        mid = (start + end) / 2                     # Stav 1.1. of year y = territory of year y
        ours = pd.Series(np.nansum(P[sel], axis=0), index=years)
        r = (mid / ours).reindex(years)
        anc = [y for y in DDU_ANCHORS if y in r.index and r[y] == r[y]]
        base = np.interp(YEARS, anc, r[anc].values)
        fac = (r.values / base)
        between = (YEARS > anc[0]) & (YEARS < anc[-1]) & ~np.isin(YEARS, anc) & np.isfinite(fac)
        P[np.ix_(sel, between)] *= fac[between][None, :]
    return P


# ---------------------------------------------------------------- rasters and overlaps
def _fine_grid():
    lon0, lat0, lon1, lat1 = BOX
    nx, ny = round((lon1 - lon0) / FINE), round((lat1 - lat0) / FINE)
    from rasterio.transform import from_origin
    return nx, ny, from_origin(lon0, lat1, FINE, FINE)


def _fine_rasters():
    import geopandas as gpd
    from rasterio import features
    nx, ny, tr = _fine_grid()
    u = gpd.read_file(MODEL / "units.gpkg").to_crs(4326)
    uid = features.rasterize(((g, int(i) + 1) for g, i in zip(u.geometry, u.uid)),
                             out_shape=(ny, nx), transform=tr, fill=0, dtype="int32") - 1
    n = gpd.read_file(ROOT / "data/raw/admin/nutsrg_3_03M.json").set_crs(4326, allow_override=True)
    n = n[n.id.str[:2].isin(COUNTRY_CODE)]
    cty = features.rasterize(((g, COUNTRY_CODE[i[:2]]) for g, i in zip(n.geometry, n.id)),
                             out_shape=(ny, nx), transform=tr, fill=0, dtype="uint8")
    return uid, cty


def _cell_index(agg_deg, origin_lon, origin_lat_top):
    """Row/col of the coarse cell (size agg_deg) holding each fine-pixel row/column."""
    nx, ny, _ = _fine_grid()
    lon0, _, _, lat1 = BOX
    lon = lon0 + (np.arange(nx) + 0.5) * FINE
    lat = lat1 - (np.arange(ny) + 0.5) * FINE
    return (np.floor((origin_lat_top - lat) / agg_deg).astype(int),
            np.floor((lon - origin_lon) / agg_deg).astype(int))


def weights():
    import rasterio
    import xarray as xr
    from scipy.spatial import cKDTree

    uid, cty = _fine_rasters()
    ny, nx = uid.shape
    lon0, _, _, lat1 = BOX
    lon = lon0 + (np.arange(nx) + 0.5) * FINE
    lat = lat1 - (np.arange(ny) + 0.5) * FINE

    # --- municipality Voronoi (Czech pixels only)
    m = pd.read_csv(OUT / "municipality_population.csv")
    # Multiplicatively weighted Voronoi: a pixel goes to the municipality with the smallest
    # distance / r, r = radius of a circle of the municipality's official area. A plain Voronoi
    # gives large towns far too little land (Brno 53 km2 instead of 230 km2).
    k = np.cos(np.radians(49.5))
    tree = cKDTree(np.c_[m.lon.values * k, m.lat.values] * 111.32)
    area = m.area_ha.fillna(m.area_ha.median()).values / 100
    r = np.sqrt(area / np.pi)
    P = np.c_[m.lon.values * k, m.lat.values] * 111.32
    big = np.where(area > 30)[0]                 # always candidates (large towns reach far)

    def assign(q, r):
        dd, ii = tree.query(q, k=32, workers=-1)
        db = np.sqrt(((q[:, None, :] - P[big][None, :, :]) ** 2).sum(-1))
        dd = np.concatenate([dd, db], axis=1)
        ii = np.concatenate([ii, np.broadcast_to(big, (len(q), len(big)))], axis=1)
        b = np.argmin(dd / r[ii], axis=1)
        s_ = np.arange(len(q))
        return dd[s_, b], ii[s_, b]

    # calibrate r so that the regions get the official areas (15" grid, Czech pixels; only
    # municipalities well inside the box are adjusted)
    cl = 1 / 240
    clon = np.arange(BOX[0] + cl / 2, BOX[2], cl)
    clat = np.arange(BOX[3] - cl / 2, BOX[1], -cl)
    CL, CA = np.meshgrid(clon, clat)
    cq = np.c_[CL.ravel() * k, CA.ravel()] * 111.32
    okc = np.isin(cty[::5, ::5], (0, 1, 4)).ravel()
    cq = cq[okc]
    inner = ((m.lon > BOX[0] + 0.3) & (m.lon < BOX[2] - 0.3) & (m.lat > BOX[1] + 0.2)
             & (m.lat < BOX[3] - 0.2)).values
    pix_km2 = (cl * 111.32) ** 2 * k
    for it in range(20):
        best = np.concatenate([assign(cq[i:i + 100000], r)[1] for i in range(0, len(cq), 100000)])
        got = np.bincount(best, minlength=len(m)) * pix_km2
        adj = np.where(inner & (got > 0), np.sqrt(area / np.maximum(got, pix_km2)), 1.0)
        r = r * np.clip(adj, 0.8, 1.25) ** 0.8
    print("weighted Voronoi calibration: median area ratio", np.median((got / area)[inner]),
          "10-90 %", np.percentile((got / area)[inner], [10, 90]))
    del CL, CA, cq
    d = np.empty((ny, nx))
    idx = np.empty((ny, nx), dtype=np.int64)
    for i0 in range(0, ny, 20):
        LON, LAT = np.meshgrid(lon, lat[i0:i0 + 20])
        q = np.c_[LON.ravel() * k, LAT.ravel()] * 111.32
        dd, ii = assign(q, r)
        d[i0:i0 + 20] = dd.reshape(-1, nx)
        idx[i0:i0 + 20] = ii.reshape(-1, nx)
    del LON, LAT
    m["voronoi_r_km"] = r
    # Czech = NUTS CZ (or PL slivers on the ridge, or no NUTS polygon) and a municipality within 6 km
    cz = ((cty == 1) | (cty == 4) | (cty == 0)) & (d < np.maximum(6.0, 2.0 * r[idx]))
    muni = np.where(cz, idx, -1)
    cty = np.where(cz, 1, np.where(cty == 1, 0, cty)).astype("uint8")

    # --- GlobPOP cell of each pixel
    with rasterio.open(RAW / "globpop/globpop_count_1991_bbox.tif") as s:
        t = s.transform
    gr, gc = _cell_index(1 / 120, t.c, t.f)
    h = xr.open_dataset(RAW / "hyde33/hyde33_population_bbox.nc")
    hr, hc = _cell_index(1 / 12, float(h.lon[0]) - 1 / 24, float(h.lat[0]) + 1 / 24)

    R = np.broadcast_to(gr[:, None], (ny, nx))
    C = np.broadcast_to(gc[None, :], (ny, nx))
    HR = np.broadcast_to(hr[:, None], (ny, nx))
    HC = np.broadcast_to(hc[None, :], (ny, nx))
    keep = (muni >= 0) | (uid >= 0)
    px = pd.DataFrame({"uid": uid[keep], "muni": muni[keep], "cty": cty[keep],
                       "gr": R[keep], "gc": C[keep], "hr": HR[keep], "hc": HC[keep]})
    # one row per distinct (unit, municipality, country, GlobPOP cell, HYDE cell) with pixel count
    g = px.groupby(["uid", "muni", "cty", "gr", "gc", "hr", "hc"]).size().rename("n").reset_index()
    g.to_parquet(RAW / "w_pixels.parquet")
    vor = px.groupby("muni").size()
    m["voronoi_km2"] = m.index.map(vor).fillna(0) * (FINE * 111.32) ** 2 * k
    m.to_csv(OUT / "municipality_population.csv", index=False)
    print("pixel groups", len(g))


# ---------------------------------------------------------------- build
def _globpop(year):
    import rasterio
    with rasterio.open(RAW / f"globpop/globpop_count_{year}_bbox.tif") as s:
        a = s.read(1).astype("float64")
    a[a < 0] = 0.0
    return a


def build():
    import xarray as xr
    units = pd.read_parquet(MODEL / "units.parquet").sort_values("uid").reset_index(drop=True)
    nu = len(units)
    m = pd.read_csv(OUT / "municipality_population.csv")
    nm = len(m)
    g = pd.read_parquet(RAW / "w_pixels.parquet")
    frac = g.n.values / 100.0                       # share of a 30" cell held by the group

    # ---------- Czech part: municipality totals spread by GlobPOP inside each Voronoi region
    P = muni_series(m)                              # (nm, years)
    P = ddu_adjust(m, P)
    czg = g[g.muni >= 0]
    fz = czg.n.values / 100.0
    shares = {}                                     # ref year -> (pairs index, share of municipality)
    pair = pd.MultiIndex.from_arrays([czg.muni.values, czg.uid.values])
    pairs_u = pair.unique()
    pid = pairs_u.get_indexer(pair)
    pm = pairs_u.get_level_values(0).values
    pu = pairs_u.get_level_values(1).values
    npx = np.bincount(pid, weights=czg.n.values, minlength=len(pairs_u))
    for y in GP_REF:
        a = _globpop(y)
        v = a[czg.gr.values, czg.gc.values] * fz
        pv = np.bincount(pid, weights=v, minlength=len(pairs_u))
        tot = np.bincount(pm, weights=pv, minlength=nm)
        totpx = np.bincount(pm, weights=npx, minlength=nm)
        sh = np.where(tot[pm] > 0, pv / np.maximum(tot[pm], 1e-12), npx / np.maximum(totpx[pm], 1))
        shares[y] = sh
    in_basin = pu >= 0
    # One fixed pattern inside each municipality: the mean of the 1991/2001/2011/2021 GlobPOP
    # shares. GlobPOP's year-to-year pattern changes are mostly changes of its input mix (its
    # 2021-2022 grids are much more concentrated than 2011), not real moves, so they are not
    # used; all change over time comes from the municipality counts.
    sh = np.mean([shares[y] for y in GP_REF], axis=0)
    cz = np.zeros((len(YEARS), nu))
    for j in range(len(YEARS)):
        val = np.nan_to_num(P[pm, j]) * sh
        cz[j] = np.bincount(pu[in_basin], weights=val[in_basin], minlength=nu)
    # share of each municipality inside the basin, for the municipality table
    m["share_in_basin"] = np.bincount(pm[in_basin], weights=sh[in_basin], minlength=nm)

    # ---------- Austrian / Slovak part: GlobPOP trend 1990-2022, HYDE change before 1991
    # GlobPOP's single years scatter by 5-10 % around a trend (input mix changes), so each unit
    # gets a least-squares line through the nine GlobPOP years; held at its 2022 value after 2022.
    fg = g[(g.muni < 0) & (g.uid >= 0) & g.cty.isin([2, 3])]
    ff = fg.n.values / 100.0
    gp = []
    for y in GP_FOREIGN:
        a = _globpop(y)
        v = a[fg.gr.values, fg.gc.values] * ff
        gp.append(np.stack([np.bincount(fg.uid.values, weights=v * (fg.cty.values == c), minlength=nu)
                            for c in (2, 3)], axis=1))
    gp = np.stack(gp)                                           # (n_years, nu, 2)
    ty = np.array(GP_FOREIGN, float) - 2006.0
    A = np.c_[np.ones_like(ty), ty]
    coef = np.linalg.lstsq(A, gp.reshape(len(ty), -1), rcond=None)[0].reshape(2, nu, 2)
    fit = lambda year: np.clip(coef[0] + coef[1] * (min(year, 2022) - 2006.0), 0, None)
    h = xr.open_dataset(RAW / "hyde33/hyde33_population_bbox.nc").population.fillna(0.0)
    fh = g[g.uid >= 0]
    hcell = {}
    for y in HYDE_YEARS + [1991]:
        a = h.sel(year=y).values
        v = a[fh.hr.values, fh.hc.values] * fh.n.values / 10000.0
        hcell[y] = np.bincount(fh.uid.values, weights=v, minlength=nu)
    anchors = {}
    for y in HYDE_YEARS:
        r = np.where(hcell[1991] > 0, hcell[y] / np.maximum(hcell[1991], 1e-9), 1.0)
        anchors[y] = fit(1991) * r[:, None]
    for y in range(1991, 2027):
        anchors[y] = fit(y)
    ay = sorted(anchors)
    cube = np.stack([anchors[y] for y in ay])
    t_anchor = np.array([CENSUS_DATE[y] if y in HYDE_YEARS else y + 0.5 for y in ay])
    fo = np.empty((len(YEARS), nu, 2))
    for c in range(2):
        for i in range(nu):
            fo[:, i, c] = np.interp(YEARS + 0.5, t_anchor, cube[:, i, c])

    yearly = np.concatenate([cz[:, :, None], fo], axis=2)      # (years, units, [cz, at, sk])
    _write(units, m, yearly)


MAJOR_CITIES = ["Brno", "Olomouc", "Zlín", "Jihlava", "Prostějov", "Přerov"]   # >= 40 000 in 2021


def _classes(units, pop2021, m):
    """Settlement class of each unit from its 2021 density and position (see README):
    city    density >= 1000 /km2 and within 12 km of the centre of a major city (MAJOR_CITIES)
    town    density >= 1000 /km2 elsewhere (smaller towns)
    suburb  not city/town, within 25 km of a major-city centre (commuter belt)
    rural   the rest."""
    dens = pop2021 / units.area_km2.values
    c = m[m.name.isin(MAJOR_CITIES) & (m.share_in_basin > 0.5)]
    kx = np.cos(np.radians(49.5)) * 111.32
    d = np.sqrt(((units.lon.values[:, None] - c.lon.values[None]) * kx) ** 2
                + ((units.lat.values[:, None] - c.lat.values[None]) * 111.32) ** 2)
    dmin, near = d.min(axis=1), c.name.values[d.argmin(axis=1)]
    dense = dens >= 1000
    cls = np.where(dense & (dmin <= 12), "city", np.where(dense, "town",
                   np.where(dmin <= 25, "suburb", "rural")))
    return cls, dens, dmin, near


def _status(y, cz_data):
    if y in cz_data:
        return "data"
    if DDU_ANCHORS[0] < y < DDU_ANCHORS[-1]:
        return "interp_district_yearly"
    return "interpolated"


def _write(units, m, yearly):
    OUT.mkdir(parents=True, exist_ok=True)
    pop = yearly.sum(axis=2)
    j21 = list(YEARS).index(2021)
    cls, dens, dist, near = _classes(units, pop[j21], m)
    cz_data = {1961, 1970, 1980, 1991, 2001, 2011, 2021} | set(range(2014, 2026))
    rows = []
    for j, y in enumerate(YEARS):
        rows.append(pd.DataFrame({
            "uid": units.uid.values, "year": y, "pop": pop[j], "pop_cz": yearly[j, :, 0],
            "pop_at": yearly[j, :, 1], "pop_sk": yearly[j, :, 2],
            "cz_status": _status(y, cz_data)}))
    long = pd.concat(rows, ignore_index=True)
    long["cz_status"] = long.cz_status.astype("category")
    long.to_parquet(OUT / "population_units.parquet", index=False)
    pd.DataFrame({"uid": units.uid, "subbasin": units.subbasin, "area_km2": units.area_km2,
                  "pop_2021": pop[j21], "dens_2021": dens, "class_2021": cls,
                  "dist_major_city_km": dist, "nearest_major_city": near}).to_csv(OUT / "population_unit_classes.csv", index=False,
                                                 float_format="%.3f")
    m.to_csv(OUT / "municipality_population.csv", index=False)

    sb = units.subbasin.values
    summ = []
    for j, y in enumerate(YEARS):
        p = pop[j]
        summ.append({
            "year": y, "cz_status": _status(y, cz_data),
            "total": p.sum(),
            "morava": p[(sb == "Morava") | (sb == "Morava_dolni")].sum(),
            "dyje": p[sb == "Dyje"].sum(), "vah_tributaries": p[sb == "Váh"].sum(),
            "czech_part": yearly[j, :, 0].sum(), "austrian_part": yearly[j, :, 1].sum(),
            "slovak_part": yearly[j, :, 2].sum(),
            "city": p[cls == "city"].sum(), "suburb": p[cls == "suburb"].sum(),
            "town": p[cls == "town"].sum(), "rural": p[cls == "rural"].sum(),
            **{f"{c}_city": p[(cls == "city") & (near == c)].sum() for c in ("Brno", "Olomouc", "Zlín")},
            **{f"{c}_suburb": p[(cls == "suburb") & (near == c)].sum() for c in ("Brno", "Olomouc", "Zlín")}})
    summ = pd.DataFrame(summ)
    summ.round(0).to_csv(OUT / "population_summary.csv", index=False)
    print(summ[summ.year.isin([1961, 1970, 1980, 1991, 2001, 2011, 2021, 2025])].round(0).to_string())


if __name__ == "__main__":
    {"municipalities": municipalities, "weights": weights, "build": build}[sys.argv[1]]()
