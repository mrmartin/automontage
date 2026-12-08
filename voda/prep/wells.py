"""Wells and unregistered groundwater use: parse downloaded statistics into data/human/wells/.

Run with the isolated interpreter because the inputs are untrusted downloads:

    python -I voda/prep/wells.py [census housing gw curated all]

Inputs (data/raw/wells/, downloaded once with curl, user agent voda-morava-research/0.1):
  czso/ZV21KR029_<kraj>.html   SLDB 2021 Tab. 27 occupied dwellings by water source, per okres (vdb.czso.cz)
  czso/ZVKR019_<kraj>.html     SLDB 2011 Tab. 19 occupied houses with mains connection, per okres
  czso/ZV21KR020_<kraj>.html   SLDB 2021 Tab. 19 occupied houses by construction period, per okres
  czso/dokoncene_byty/x/*.CSV  ČSÚ dataset 200068 completed dwellings by municipality 1997-2024
  czso/obce/x/1300722503.xlsx  ČSÚ population of municipalities 1.1.2025 (municipality -> okres)
Outputs: data/human/wells/{census_okres.csv, housing_by_year.csv, gw_trend_builtup.csv}
The curated tables (wells_by_year.csv, unregistered_use_estimates.csv) are written by `curated` from
the rows in voda/prep/wells_curated.py.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/wells"
OUT = ROOT / "data/human/wells"
VDB = "https://vdb.czso.cz/vdbvo2/faces/cs/index.jsf?page=vystup-objekt&z=T&f=TABULKA&pvo={pvo}&pvokc=100&pvoch={k}"
KRAJE = {3026: "Středočeský", 3034: "Jihočeský", 3093: "Pardubický", 3107: "Vysočina", 3115: "Jihomoravský",
         3123: "Olomoucký", 3131: "Zlínský", 3140: "Moravskoslezský"}

# Share of each okres (district) lying in the model domain (CZ part). `estimated`: judged from the river
# network (which okres drains to Morava/Dyje vs Elbe/Odra/Váh) and checked against the NUTS3 x unit
# overlay (kraj area fractions inside the domain: JMK 1.00, Zlín 1.00, Olomouc 0.81, Vysočina 0.56,
# Pardubice 0.27, Jihočeský 0.05, Moravskoslezský 0.04). Weighted by area, not population.
BASIN_FRAC = {
    # Jihomoravský: whole kraj
    "Blansko": 1, "Brno-město": 1, "Brno-venkov": 1, "Břeclav": 1, "Hodonín": 1, "Vyškov": 1, "Znojmo": 1,
    # Zlínský: whole kraj (Vlára part of Zlín okres drains to the Váh, inside the domain)
    "Kroměříž": 1, "Uherské Hradiště": 1, "Vsetín": 1, "Zlín": 1,
    # Olomoucký: Jeseník is mostly Odra
    "Olomouc": 1, "Prostějov": 1, "Přerov": 0.95, "Šumperk": 1, "Jeseník": 0.05,
    # Vysočina: Elbe (Sázava, Želivka) in the north-west
    "Jihlava": 0.85, "Třebíč": 1, "Žďár nad Sázavou": 0.7, "Havlíčkův Brod": 0.12, "Pelhřimov": 0.05,
    # Pardubický: Moravská Sázava, Třebůvka, Svitava headwaters
    "Svitavy": 0.65, "Ústí nad Orlicí": 0.25, "Chrudim": 0.0,
    # Moravskoslezský: Jičínka/Luha (Bečva) part of Nový Jičín
    "Nový Jičín": 0.2, "Bruntál": 0.01,
    # Jihočeský: Dačice/Slavonice (Moravská Dyje)
    "Jindřichův Hradec": 0.26,
}
SUB = {k: "Dyje" for k in ["Brno-město", "Brno-venkov", "Břeclav", "Znojmo", "Jihlava", "Třebíč",
                           "Žďár nad Sázavou", "Havlíčkův Brod", "Pelhřimov", "Jindřichův Hradec", "Blansko"]}


def _vdb_table(path):
    t = pd.read_html(path, thousands=" ", decimal=",")
    x = max(t, key=len)
    x.columns = [c[-1] if isinstance(c, tuple) else c for c in x.columns]
    first = x.columns[0]
    x = x.rename(columns={first: "name"})
    rows, sec = [], None
    for _, r in x.iterrows():
        n = str(r["name"]).strip()
        if n.startswith("v tom okres"):
            sec = "okres"; continue
        if n.startswith("v tom správní obvod") or n.startswith("v tom velikost"):
            sec = None; continue
        if sec == "okres":
            rows.append(r)
    d = pd.DataFrame(rows)
    for c in d.columns[1:]:
        d[c] = pd.to_numeric(d[c].astype(str).str.replace("\xa0", "").str.replace(" ", "").replace("-", "0"),
                             errors="coerce")
    return d


def census():
    out = []
    for k, kraj in KRAJE.items():
        a = _vdb_table(RAW / f"czso/ZV21KR029_{k}.html").set_index("name")
        b = _vdb_table(RAW / f"czso/ZVKR019_{k}.html").set_index("name")
        c = _vdb_table(RAW / f"czso/ZV21KR020_{k}.html").set_index("name")
        for o in a.index:
            r = dict(kraj=kraj, okres=o, basin_frac=BASIN_FRAC.get(o, 0.0), sub_basin=SUB.get(o, "Morava"),
                     dw21_total=a.loc[o, "Obydlené byty celkem"], dw21_water_in_dwelling=a.loc[o, "vodovod v bytě"],
                     dw21_public_only=a.loc[o, "pouze z veřejné sítě"],
                     dw21_private_only=a.loc[o, "pouze ze soukromého zdroje"],
                     dw21_public_and_private=a.loc[o, "z veřejné sítě i soukromého zdroje"])
            if o in b.index:
                r.update(houses11_total=b.loc[o, "Obydlené domy celkem"], houses11_mains=b.loc[o, "vodovod"])
            if o in c.index:
                r.update(houses21_total=c.loc[o, "Obydlené domy celkem"],
                         houses21_built_2011_2015=c.loc[o, "2011 - 2015"],
                         houses21_built_2016_later=c.loc[o, "2016 a později"])
            r["source"] = ("SLDB 2021 Tab.27 " + VDB.format(pvo="ZV21KR029", k=k) + " ; SLDB 2011 Tab.19 "
                           + VDB.format(pvo="ZVKR019", k=k) + " ; SLDB 2021 Tab.19 " + VDB.format(pvo="ZV21KR020", k=k))
            out.append(r)
    d = pd.DataFrame(out)
    d.loc[d.basin_frac == 0, "sub_basin"] = ""
    pop = _okres_pop()
    d["pop2025"] = d.okres.map(pop)
    d["houses11_no_mains"] = d.houses11_total - d.houses11_mains
    d["quality"] = "quoted"
    d["note"] = ("counts quoted; basin_frac and sub_basin are estimated (area share of the okres in the model "
                 "domain); dw21 = occupied dwellings 26.3.2021 (usual residence), houses11 = occupied houses "
                 "26.3.2011; 'vodovod' in 2011 = house connected to water mains")
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_csv(OUT / "census_okres.csv", index=False)
    w = d.basin_frac
    s = {c: float((d[c] * w).sum()) for c in ["pop2025", "dw21_total", "dw21_private_only", "dw21_public_and_private",
                                               "dw21_water_in_dwelling", "houses11_total", "houses11_no_mains",
                                               "houses21_total", "houses21_built_2016_later"]}
    print("census_okres", d.shape, {k: round(v) for k, v in s.items()})
    return d


def _okres_obce():
    x = pd.read_excel(RAW / "czso/obce/x/1300722503.xlsx", header=None, skiprows=6)
    cur, names = None, []
    for v in x[0]:
        if isinstance(v, str) and v.startswith("Okres "):
            cur = v[6:].strip()
        names.append(cur)
    x["okres"] = names
    x = x.dropna(subset=[1])
    x = x[[0, 1, 2, 3, "okres"]]
    x.columns = ["okres_code", "obec", "name", "pop2025", "okres"]
    x.loc[x.okres_code == "CZ0100", "okres"] = "Praha"
    x.loc[x.okres_code == "CZ0642", "okres"] = "Brno-město"
    x["obec"] = x.obec.astype(int).astype(str)
    return x


def _okres_pop():
    return _okres_obce().groupby("okres").pop2025.sum()


def housing():
    """Completed dwellings per year in family houses (rodinné domy), basin-weighted by okres share."""
    ob = _okres_obce()
    f = next((RAW / "czso/dokoncene_byty/x").glob("*.CSV"))
    d = pd.read_csv(f, dtype=str)
    d["hodnota"] = pd.to_numeric(d.hodnota, errors="coerce")
    d["kind"] = d.tb_txt.fillna("all").map({"all": "all", "Rodinný dům": "family_house", "Bytový dům": "apartment"})
    d = d.merge(ob[["obec", "okres", "pop2025"]], left_on="vuzemi_kod", right_on="obec", how="left")
    miss = d.okres.isna().mean()
    d["w"] = d.okres.map(BASIN_FRAC).fillna(0.0)
    d["sub_basin"] = d.okres.map(SUB).fillna("Morava")
    g = (d.assign(v=d.hodnota * d.w).groupby(["rok", "kind"]).v.sum().unstack())
    gs = (d.assign(v=d.hodnota * d.w).groupby(["rok", "sub_basin", "kind"]).v.sum().unstack())
    cz = d.groupby(["rok", "kind"]).hodnota.sum().unstack()
    rows = []
    src = ("ČSÚ dataset 200068 'Dokončené byty v obcích' https://csu.gov.cz/docs/107508/f1c51fa3-594b-4cc2-c61d-"
           "3511620fed26/200068-25data090825.zip ; municipality->okres from https://csu.gov.cz/docs/107508/"
           "31d73e49-141b-ecbc-3bcc-4089cac638c3/13007225_data.zip (1300722503.xlsx)")
    for y in g.index:
        for kind in ["all", "family_house", "apartment"]:
            rows.append(dict(year=int(y), kind=kind, area="CZ", completed_dwellings=cz.loc[y, kind],
                             source=src, quality="quoted", note="sum over municipalities"))
            rows.append(dict(year=int(y), kind=kind, area="basin", completed_dwellings=round(g.loc[y, kind], 1),
                             source=src, quality="derived",
                             note="municipal counts x estimated okres share in the domain (BASIN_FRAC in voda/prep/wells.py)"))
            for sb in ["Morava", "Dyje"]:
                if (y, sb) in gs.index:
                    rows.append(dict(year=int(y), kind=kind, area=sb,
                                     completed_dwellings=round(gs.loc[(y, sb), kind], 1), source=src,
                                     quality="derived", note="okres assigned wholly to Morava or Dyje (estimated)"))
    h = pd.DataFrame(rows)
    h.to_csv(OUT / "housing_by_year.csv", index=False)
    print("housing_by_year", h.shape, "unmatched municipality rows", round(miss, 4))
    print(h[(h.area == "basin") & (h.kind == "family_house")].set_index("year").completed_dwellings.round().to_dict())
    return h


def gw():
    """Optional check: trends of ČHMÚ borehole levels vs the built-up share of the model unit around them."""
    import geopandas as gpd
    from scipy import stats
    s = pd.read_parquet(ROOT / "data/interim/obs/stations_gw.parquet")
    m = pd.read_parquet(ROOT / "data/interim/obs/gw_monthly.parquet")
    meta = pd.read_parquet(ROOT / "data/interim/obs/gw_monthly_meta.parquet")
    lev = meta[meta["var"] == "level"].id
    u = gpd.read_file(ROOT / "data/model/units.gpkg")[["uid", "subbasin", "geometry"]]
    a = pd.read_parquet(ROOT / "data/model/unit_attrs.parquet")[["uid", "f_builtup"]]
    u = u.merge(a, on="uid")
    p = gpd.GeoDataFrame(s, geometry=gpd.points_from_xy(s.lon, s.lat), crs=4326).to_crs(u.crs)
    p = gpd.sjoin(p[p.id.isin(lev)], u, predicate="within", how="inner")
    # built-up share within 2 km of the borehole, from the unit polygons (area-weighted f_builtup)
    buf = p.copy(); buf["geometry"] = p.buffer(2000)
    ov = gpd.overlay(buf[["id", "geometry"]], u[["f_builtup", "geometry"]], how="intersection")
    ov["a"] = ov.area
    bu = ov.groupby("id").apply(lambda g: np.average(g.f_builtup, weights=g.a), include_groups=False)
    p["builtup_2km"] = p.id.map(bu)
    rows = []
    for per in [(1981, 2025), (2000, 2025), (2010, 2025)]:
        ann = m.loc[str(per[0]):str(per[1])].resample("YS").mean()
        cnt = m.loc[str(per[0]):str(per[1])].resample("YS").count()
        ann = ann.where(cnt >= 10)
        for _, r in p.iterrows():
            yv = ann[r.id].dropna()
            if len(yv) < 0.8 * (per[1] - per[0] + 1):
                continue
            sl = stats.theilslopes(yv.values, yv.index.year)[0] * 10
            rows.append(dict(id=r.id, period=f"{per[0]}-{per[1]}", n_years=len(yv), slope_m_per_decade=sl,
                             builtup_2km=r.builtup_2km, uid=r.uid, subbasin=r.subbasin, alt=r.alt))
    t = pd.DataFrame(rows)
    # remove the regional (climate) signal: subtract the median slope of all boreholes in the same subbasin
    t["slope_minus_subbasin_median"] = t.slope_m_per_decade - t.groupby(["period", "subbasin"]).slope_m_per_decade.transform("median")
    t["builtup_class"] = pd.cut(t.builtup_2km, [-1, 0.03, 0.08, 1], labels=["<3%", "3-8%", ">8%"])
    t.to_csv(OUT / "gw_trend_boreholes.csv", index=False)
    summ = (t.groupby(["period", "builtup_class"], observed=True)
            .agg(n=("id", "size"), median_slope_m_per_decade=("slope_m_per_decade", "median"),
                 median_rel_slope=("slope_minus_subbasin_median", "median"))
            .reset_index())
    rho = []
    for per, g in t.groupby("period"):
        r1 = stats.spearmanr(g.builtup_2km, g.slope_m_per_decade)
        r2 = stats.spearmanr(g.builtup_2km, g.slope_minus_subbasin_median)
        rho.append(dict(period=per, builtup_class="all", n=len(g), spearman_builtup_vs_slope=r1.statistic,
                        p_slope=r1.pvalue, spearman_builtup_vs_rel_slope=r2.statistic, p_rel=r2.pvalue))
    summ = pd.concat([summ, pd.DataFrame(rho)], ignore_index=True)
    summ["source"] = "ČHMÚ borehole levels (data/interim/obs/gw_monthly.parquet); built-up share from data/model/unit_attrs.parquet"
    summ["quality"] = "derived"
    summ.to_csv(OUT / "gw_trend_builtup.csv", index=False)
    print(summ.to_string())
    return t


# --------------------------------------------------------------------------- Geofond (mapy.geology.cz)
GEOFOND = "https://mapy.geology.cz/arcgis/rest/services/Prozkoumanost/Vrtna_prozkoumanost/MapServer/1/query"
GEOFOND_FIELDS = "objectid,klic,druh_obj,hloubka,z,ucel_obj,rok_obj,e_hydro,ee_hydro"
# domain envelope in S-JTSK (EPSG:5514), from data/model/units.gpkg total bounds, rounded outwards
GEOFOND_ENV = "-720000,-1237000,-423000,-1047000"


def geofond_download(page=2000, pause=1.0):
    """Page through layer 1 'Vrty' of the ČGS borehole map service inside the domain envelope.

    Keyset paging (where objectid > last, ordered by objectid) because deep resultOffset queries became
    slow and were reset; sequential requests `pause` s apart, retries with back-off. Raw JSON pages are
    saved gzipped under data/raw/wells/cgs_map/vrty/ (page_<offset>.json.gz from the first offset-paged
    run, then after_<objectid>.json.gz). Resumes from the highest objectid already saved.
    """
    import gzip, json, time
    import requests
    out = RAW / "cgs_map/vrty"; out.mkdir(parents=True, exist_ok=True)
    s = requests.Session(); s.headers["User-Agent"] = "voda-morava-research/0.1"
    base = dict(geometry=GEOFOND_ENV, geometryType="esriGeometryEnvelope", inSR="5514",
                spatialRel="esriSpatialRelIntersects", f="json")
    last = 0
    for f in out.glob("*.json.gz"):
        j = json.loads(gzip.decompress(f.read_bytes()))
        if j["features"]:
            last = max(last, max(ft["attributes"]["objectid"] for ft in j["features"]))
    print("resume after objectid", last)
    while True:
        for attempt in range(6):
            try:
                r = s.get(GEOFOND, params=dict(base, where=f"objectid > {last}", outFields=GEOFOND_FIELDS,
                                                returnGeometry="true", orderByFields="objectid",
                                                resultRecordCount=page, outSR="5514"), timeout=300)
                j = r.json()
                if "features" in j:
                    break
                print("bad response", last, r.status_code, str(j)[:200])
            except Exception as e:  # connection reset etc.
                print("retry", last, type(e).__name__)
            time.sleep(15 * (attempt + 1))
        else:
            raise RuntimeError(f"giving up after objectid {last}")
        if not j["features"]:
            break
        (out / f"after_{last:08d}.json.gz").write_bytes(gzip.compress(r.content))
        last = max(ft["attributes"]["objectid"] for ft in j["features"])
        time.sleep(pause)
    print("done, last objectid", last)


def _geofond_class(druh, ucel):
    druh = druh or ""; ucel = ucel or ""
    if druh in ("pramen", "povrchový tok nebo nádrž", "drenáž nebo zářez"):
        return "spring_surface"
    if druh == "studna" or ucel.startswith("hydrogeologický"):
        return "water_well"
    if ucel == "pozorovací":
        return "gw_observation"
    if ucel == "pro tepelné čerpadlo":
        return "heat_pump"
    if ucel == "monitorovací, indikační, sanační":
        return "monitoring_remediation"
    if ucel == "inženýrskogeologický":
        return "geotechnical"
    return "other"


def geofond_parse():
    """Parse the Geofond pages: wells_points.parquet (water-related objects), wells_units.parquet (all
    classes x depth class x year per unit) and basin/Morava/Dyje counts per year for wells_by_year."""
    import gzip, json
    import geopandas as gpd
    rows = []
    for f in sorted((RAW / "cgs_map/vrty").glob("*.json.gz")):
        j = json.loads(gzip.decompress(f.read_bytes()))
        for ft in j["features"]:
            a = ft["attributes"]; g = ft.get("geometry") or {}
            rows.append((a["objectid"], a["klic"], a["druh_obj"], a["ucel_obj"], a["hloubka"], a["rok_obj"], a["z"],
                         a["e_hydro"], g.get("x"), g.get("y")))
    d = pd.DataFrame(rows, columns=["objectid", "gdo_id", "druh_obj", "ucel_obj", "depth_m", "year", "z_m",
                                    "e_hydro", "x5514", "y5514"]).drop_duplicates("objectid")
    d["cls"] = [_geofond_class(a, b) for a, b in zip(d.druh_obj, d.ucel_obj)]
    d["year"] = pd.to_numeric(d.year, errors="coerce")
    d.loc[(d.year < 1800) | (d.year > 2026), "year"] = np.nan
    d["depth_class"] = pd.cut(d.depth_m, [-0.01, 30, 100, 1e5], labels=["<30 m", "30-100 m", ">100 m"]).astype(str)
    d.loc[d.depth_m.isna(), "depth_class"] = "unknown"
    u = gpd.read_file(ROOT / "data/model/units.gpkg")[["uid", "subbasin", "foreign_frac", "geometry"]]
    p = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.x5514, d.y5514), crs=5514).to_crs(u.crs)
    p = gpd.sjoin(p, u[["uid", "subbasin", "geometry"]], predicate="within", how="left").drop(columns="index_right")
    ll = p.to_crs(4326)
    p["lon"] = ll.geometry.x.round(5); p["lat"] = ll.geometry.y.round(5)
    p = pd.DataFrame(p.drop(columns="geometry"))
    print("objects in envelope", len(p), "in units", p.uid.notna().sum())
    p.to_parquet(ROOT / "data/interim/geofond_points_all.parquet", index=False)
    b = p[p.uid.notna()].copy()
    b["uid"] = b.uid.astype(int)
    b["decade"] = (b.year // 10 * 10).astype("Int64")
    print(b.cls.value_counts().to_dict())
    print("water wells without year", int(b[(b.cls == "water_well")].year.isna().sum()))
    wp = b[b.cls.isin(["water_well", "gw_observation", "heat_pump", "spring_surface"])][
        ["objectid", "gdo_id", "lon", "lat", "year", "depth_m", "z_m", "druh_obj", "ucel_obj", "cls", "depth_class", "e_hydro", "uid", "subbasin"]]
    wp.to_parquet(OUT / "wells_points.parquet", index=False)
    wu = (b.assign(year=b.year.astype("Int64")).groupby(["uid", "cls", "depth_class", "year"], dropna=False)
          .size().rename("count").reset_index())
    wu["decade"] = (wu.year // 10 * 10).astype("Int64")
    wu.to_parquet(OUT / "wells_units.parquet", index=False)
    print("wells_points", wp.shape, "wells_units", wu.shape)
    return b


def geofond_summary():
    """Yearly counts of Geofond objects in the domain by class and area -> data/human/wells/geofond_by_year.csv."""
    b = pd.read_parquet(OUT / "wells_points.parquet")
    a = pd.read_parquet(ROOT / "data/interim/geofond_points_all.parquet")
    a = a[a.uid.notna()]
    src = ("ČGS borehole database, map service https://mapy.geology.cz/arcgis/rest/services/Prozkoumanost/"
           "Vrtna_prozkoumanost/MapServer/1 (layer 'Vrty'), downloaded 2026-12-08; raw pages data/raw/wells/cgs_map/vrty/")
    rows = []
    a["sb"] = a.subbasin.replace({"Morava_dolni": "Morava", "Váh": "Morava"})
    for cls in ["water_well", "gw_observation", "heat_pump", "all_objects"]:
        x = a if cls == "all_objects" else a[a.cls == cls]
        for area, g in [("basin", x)] + [(sb, x[x.sb == sb]) for sb in ["Morava", "Dyje"]]:
            yy = g.year.dropna().astype(int).value_counts().sort_index()
            cum = yy.cumsum()
            for y in range(1900, 2027):
                if y in yy.index:
                    rows.append(dict(year=y, **{"class": f"Geofond {cls}"}, new_in_year=int(yy[y]), cumulative=int(cum[y]),
                                     area=area, source=src, quality="derived",
                                     note=f"objects with recorded year in the domain units (CZ part only); {int(g.year.isna().sum())} of {len(g)} in this class/area have no year; year = rok_obj (year of the object/record)"))
    d = pd.DataFrame(rows)
    d.to_csv(OUT / "geofond_by_year.csv", index=False)
    print("geofond_by_year", d.shape)


def baseflow_units():
    """ČGS base-flow map (HydroGeologie/zakladni_odtok, 1 km² model output for the 1991-2020 normal) ->
    area-weighted mean per model unit (band midpoints, l/s/km²). Layer 0 = mean base flow, layer 1 =
    base flow in drought."""
    import json, re
    import geopandas as gpd
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    u = gpd.read_file(ROOT / "data/model/units.gpkg")[["uid", "area_km2", "geometry"]]
    res = u[["uid"]].copy()
    for lay, fld, name in [(0, "PRUMER", "zo_mean_ls_km2"), (1, "SUCHO", "zo_drought_ls_km2")]:
        j = json.loads((RAW / f"cgs_map/zakladni_odtok/layer{lay}.json").read_text())
        geoms, vals = [], []
        for ft in j["features"]:
            rings = ft["geometry"]["rings"]
            # esri rings: clockwise = outer, counter-clockwise = hole; build by even-odd union
            polys = [Polygon(r) for r in rings if len(r) >= 4]
            outer = [q for q in polys if not Polygon(q.exterior.coords).exterior.is_ccw]
            holes = [q for q in polys if Polygon(q.exterior.coords).exterior.is_ccw]
            g = unary_union(outer).difference(unary_union(holes)) if holes else unary_union(outer)
            nums = [float(x.replace(",", ".")) for x in re.findall(r"\d+,\d+|\d+", ft["attributes"][fld])]
            vals.append(np.mean(nums) if nums else np.nan); geoms.append(g)
        g = gpd.GeoDataFrame({"v": vals}, geometry=geoms, crs=5514).to_crs(u.crs)
        g["geometry"] = g.buffer(0)
        ov = gpd.overlay(u[["uid", "geometry"]], g, how="intersection")
        ov["a"] = ov.area
        agg = ov.groupby("uid").apply(lambda x: pd.Series({name: np.average(x.v, weights=x.a), name + "_cover": x.a.sum()}),
                                      include_groups=False)
        res = res.merge(agg, on="uid", how="left")
        res[name + "_cover"] = res[name + "_cover"] / (u.set_index("uid").loc[res.uid].geometry.area.values)
    res["source"] = ("ČGS https://mapy.geology.cz/arcgis/rest/services/HydroGeologie/zakladni_odtok/MapServer layers 0 "
                     "(Základní průměrný odtok 1991-2020) and 1 (Základní odtok za sucha); band midpoints, area-weighted")
    res["quality"] = "derived"
    res.to_parquet(OUT / "baseflow_cgs_units.parquet", index=False)
    print(res.describe().T)


def curated():
    from voda.prep.wells_curated import write_all
    write_all(OUT)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    jobs = sys.argv[1:] or ["all"]
    if "all" in jobs:
        jobs = ["census", "housing", "gw", "curated"]
    for j in jobs:
        globals()[j]()
