"""Barriers, piped streams, drainage canals, wetlands and sites for new wetlands (strand `barriers`).

Steps (each can be run alone, in this order):
  python -m voda.health.barriers download   ZABAGED layers from the ČÚZK map service -> data/raw/barriers/zabaged/
  python -m voda.health.barriers streams    piped, intermittent and canal km per uid; check of modelled dry streams
  python -m voda.health.barriers weirs      barrier points on the reach network, density, free-flowing length, greedy list
  python -m voda.health.barriers wetlands   marsh, peat, ponds and springs per uid
  python -m voda.health.barriers lost_ponds ponds of 1836-1852 that are gone, read off the VÚV map (needs data/raw/barriers/heis_rybniky)
  python -m voda.health.barriers sites      flat, drained or ditched valley floors next to small streams (upper bound)
  python -m voda.health.barriers table      one row per uid from the steps above, and basin totals

Results: data/health/barriers/. All lengths are in the EPSG:3035 plane (error below 0.3 % in the basin).
"""
from __future__ import annotations

import gzip
import json
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "barriers"
OUT = ROOT / "data" / "health" / "barriers"
MODEL = ROOT / "data" / "model"
GRIDS = ROOT / "data" / "interim" / "grids"
DIB = ROOT / "data" / "raw" / "dibavod"
PARTS = RAW / "parts"          # per-uid tables of the single steps, joined by `table`

SERVICE = "https://ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer"
UA = {"User-Agent": "voda-morava-research/0.1"}
BOX = "4690500,2849000,4970500,3039500"  # EPSG:3035, the basin plus 1 km
LAYERS = {
    22: "weirs", 91: "locks", 92: "dry_reservoirs", 90: "aqueducts", 65: "culvert_points", 78: "culvert_lines",
    93: "watercourses", 94: "gullies", 131: "marsh", 17: "peat_points", 18: "peat", 19: "springs", 132: "water",
    147: "natura_sites", 148: "bird_areas", 4: "large_protected", 5: "small_protected",
}
PAGE = 2000


# ---------------------------------------------------------------- download
def _query(layer: int, last: int) -> dict:
    q = dict(where=f"OBJECTID>{last}", geometry=BOX, geometryType="esriGeometryEnvelope", inSR=3035, outSR=3035,
             outFields="*", orderByFields="OBJECTID", resultRecordCount=PAGE, geometryPrecision=1, f="geojson")
    if layer in (93, 131, 132, 147, 148, 4, 5):
        q["maxAllowableOffset"] = 1
    url = f"{SERVICE}/{layer}/query?" + urllib.parse.urlencode(q)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
                d = json.load(r)
            if "features" in d:
                return d
            raise RuntimeError(str(d)[:200])
        except Exception as e:  # noqa: BLE001 - every failure is retried, the last one is raised
            if attempt == 4:
                raise
            print(f"  layer {layer} after {last}: {e}; retry", flush=True)
            time.sleep(5 * (attempt + 1))
    raise AssertionError


def _fetch_layer(item) -> None:
    layer, name = item
    d = RAW / "zabaged" / name
    if (d / "DONE").exists():
        return
    d.mkdir(parents=True, exist_ok=True)
    last, n, k = 0, 0, 0
    while True:
        page = _query(layer, last)["features"]
        if not page:
            break
        with gzip.open(d / f"page_{k:04d}.json.gz", "wt") as f:
            json.dump({"type": "FeatureCollection", "features": page}, f)
        last, n, k = max(f["id"] for f in page), n + len(page), k + 1
        if len(page) < PAGE:
            break
        time.sleep(0.4)
    (d / "DONE").write_text(f"{n} features, {time.strftime('%Y-%m-%d')}\n")
    print(f"{layer} {name}: {n}", flush=True)


def download() -> None:
    small = [(k, v) for k, v in LAYERS.items() if k != 93]
    with ThreadPoolExecutor(2) as ex:  # two requests at a time
        jobs = [ex.submit(_fetch_layer, (93, LAYERS[93]))] + [ex.submit(_fetch_layer, i) for i in small]
        for j in jobs:
            j.result()


def zabaged(name: str) -> gpd.GeoDataFrame:
    parts = []
    for p in sorted((RAW / "zabaged" / name).glob("page_*.json.gz")):
        with gzip.open(p, "rt") as f:
            parts.append(gpd.GeoDataFrame.from_features(json.load(f)["features"], crs=3035))
    g = pd.concat(parts, ignore_index=True)
    return g[g.geometry.notna() & ~g.geometry.is_empty].reset_index(drop=True)

# ---------------------------------------------------------------- helpers
def units() -> pd.DataFrame:
    return pd.read_parquet(MODEL / "units.parquet").set_index("uid")


def reaches(geom: bool = True) -> gpd.GeoDataFrame | pd.DataFrame:
    p = pd.read_parquet(MODEL / "reaches.parquet")
    if not geom:
        return p
    g = gpd.read_file(MODEL / "reaches.gpkg", columns=["rid"])
    g["geometry"] = shapely.line_merge(g.geometry.values)
    return g.merge(p, on="rid")


class RidGrid:
    """Reach catchment (rid) and catchment unit (uid) under a point, from the 25 m raster."""

    def __init__(self):
        with rasterio.open(MODEL / "reach_catchments_25m.tif") as d:
            self.rid, self.t = d.read(1), d.transform
        r = pd.read_parquet(MODEL / "reaches.parquet", columns=["rid", "uid"]).set_index("rid").uid
        self.uid_of = r.reindex(np.arange(r.index.max() + 1)).to_numpy()

    def __call__(self, x, y):
        c = np.floor((np.asarray(x) - self.t.c) / self.t.a).astype(int)
        r = np.floor((np.asarray(y) - self.t.f) / self.t.e).astype(int)
        ok = (r >= 0) & (c >= 0) & (r < self.rid.shape[0]) & (c < self.rid.shape[1])
        rid = np.full(len(c), -1, np.int32)
        rid[ok] = self.rid[r[ok], c[ok]]
        return rid, np.where(rid >= 0, self.uid_of[np.maximum(rid, 0)], -1).astype(int)


def pieces(g: gpd.GeoDataFrame, grid: RidGrid, step: float = 20.0) -> pd.DataFrame:
    """Lines cut into pieces of about `step` m: line index, length, midpoint, rid and uid of the raster cell."""
    g = g.explode(index_parts=False)
    geo, length = g.geometry.values, g.length.to_numpy()
    n = np.maximum(1, np.ceil(length / step).astype(int))
    line = np.repeat(np.arange(len(g)), n)
    k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
    seg = length[line] / n[line]
    pt = shapely.line_interpolate_point(geo[line], (k + 0.5) * seg)
    x, y = shapely.get_x(pt), shapely.get_y(pt)
    rid, uid = grid(x, y)
    d = pd.DataFrame(dict(line=g.index.to_numpy()[line], m=seg, x=x, y=y, rid=rid, uid=uid))
    return d[d.uid >= 0].reset_index(drop=True)


def sample_raster(path, x, y):
    with rasterio.open(path) as d:
        a, t = d.read(1), d.transform
    c = np.clip(np.floor((np.asarray(x) - t.c) / t.a).astype(int), 0, a.shape[1] - 1)
    r = np.clip(np.floor((np.asarray(y) - t.f) / t.e).astype(int), 0, a.shape[0] - 1)
    return a[r, c]


# ---------------------------------------------------------------- piped, intermittent, canals
def streams() -> None:
    grid, u, p = RidGrid(), units(), reaches(geom=False)
    w = zabaged("watercourses")
    w["under"] = w.typtoku_p.fillna("").str.startswith("podzemní")
    w["inter"] = w.vydattok_p.eq("občasný")
    w["registered"] = w.typcevt_p.eq("evidovaný vodní tok")
    d = pieces(w[["under", "inter", "registered", "geometry"]], grid)
    d = d.join(w[["under", "inter", "registered", "utokj_id"]], on="line")
    d["cover"] = sample_raster(GRIDS / "landcover_25m.tif", d.x, d.y)
    d["km"] = d.m / 1000

    # length of each continuous underground run (segments are cut at junctions, so they are merged first)
    un = w[w.under]
    runs = shapely.get_parts(shapely.line_merge(shapely.multilinestrings(shapely.get_parts(un.geometry.values))))
    run_len = pd.Series(shapely.length(runs))
    tree = shapely.STRtree(runs)
    du = d[d.under]
    near = tree.nearest(shapely.points(du.x, du.y))
    d["run_m"] = 0.0
    d.loc[du.index, "run_m"] = run_len.to_numpy()[near]

    by = d.groupby("uid").km
    out = pd.DataFrame(index=u.index)
    out["stream_km"] = by.sum()
    for name, m in {"piped": d.under, "piped_over50m": d.under & (d.run_m > 50), "intermittent": d.inter,
                    "registered": d.registered}.items():
        out[f"{name}_km"] = d[m].groupby("uid").km.sum()
    for name, cl in {"field": [40], "grass": [30], "built": [50], "forest": [10, 20]}.items():
        out[f"piped_{name}_km"] = d[d.under & d.cover.isin(cl)].groupby("uid").km.sum()

    # drainage canals (1:50 000 map, 1986-1999) and how many of them the 1:10 000 map shows as water lines today
    c = gpd.read_file(DIB / "dib_A04zvm_Melioracni_kanaly" / "A04zvm_Melioracni_kanaly.shp", encoding="cp1250").to_crs(3035)
    dc = pieces(c, grid)
    dc["km"] = dc.m / 1000
    st = shapely.STRtree(w.geometry.values)
    idx, dist = st.query_nearest(shapely.points(dc.x, dc.y), max_distance=30, return_distance=True, all_matches=False)
    dc["seen"] = False
    dc.loc[dc.index[idx[0]], "seen"] = True
    dc["seen_as"] = ""
    ww = w.iloc[idx[1]]
    dc.loc[dc.index[idx[0]], "seen_as"] = np.where(ww.under, "piped", np.where(ww.registered, "registered", "other line"))
    out["canal_km"] = dc.groupby("uid").km.sum()
    out["canal_on_10k_map_km"] = dc[dc.seen].groupby("uid").km.sum()
    print("canals by what the 1:10 000 map shows within 30 m, km:", dc.groupby("seen_as").km.sum().round(0).to_dict())

    covered = out.stream_km.notna()
    out.loc[covered] = out.loc[covered].fillna(0.0)
    out["piped_share"] = out.piped_km / out.stream_km
    out["intermittent_share"] = out.intermittent_km / out.stream_km
    # Units mostly abroad have only the Czech strip mapped
    out.insert(0, "czech_km2", u.area_km2 * (1 - u.foreign_frac))
    out.reset_index().round(4).to_csv(PARTS / "streams_by_uid.csv", index=False)

    s = out.sum()
    print(s.round(0).to_string())
    print("piped share", round(s.piped_km / s.stream_km, 4), "intermittent share", round(s.intermittent_km / s.stream_km, 4))
    rl = d[d.under].groupby(pd.cut(d[d.under].run_m, [0, 20, 50, 100, 300, 1000, 1e6])).km.sum()
    print("piped km by length of the run:", rl.round(0).to_dict())

    # per reach: mapped as intermittent or piped, against modelled days without groundwater-fed flow
    key = d[d.utokj_id.notna()].copy()
    key["utokj"] = pd.to_numeric(key.utokj_id, errors="coerce")
    a = key.groupby(["utokj", "uid"])[["m"]].sum()
    a["inter_m"] = key[key.inter].groupby(["utokj", "uid"]).m.sum()
    a["piped_m"] = key[key.under].groupby(["utokj", "uid"]).m.sum()
    a = a.fillna(0.0).reset_index()
    r = p[p.utokj_id > 0].drop_duplicates(["utokj_id", "uid"])
    r = r.merge(a, left_on=["utokj_id", "uid"], right_on=["utokj", "uid"], how="inner")
    r["map_intermittent"] = r.inter_m / r.m
    r["map_piped"] = r.piped_m / r.m
    dry = pd.read_parquet(ROOT / "data/results/feasible/today_reaches.parquet").dry_base
    r["dry_days_today"] = dry.reindex(r.rid).to_numpy()
    dry60 = pd.read_parquet(ROOT / "data/results/feasible/ref60_reaches.parquet").dry_base
    r["dry_days_1960s"] = dry60.reindex(r.rid).to_numpy()
    r = r[["rid", "uid", "strahler", "up_area_km2", "length_m", "map_intermittent", "map_piped", "dry_days_today",
           "dry_days_1960s"]]
    r.round(3).to_parquet(OUT / "reach_map_flags.parquet", index=False)
    check_dry(r, out)


def check_dry(r: pd.DataFrame, out: pd.DataFrame) -> None:
    """Modelled dry streams against the streams the 1:10 000 map draws as intermittent."""
    from scipy.stats import spearmanr
    from sklearn.metrics import roc_auc_score
    r = r.dropna(subset=["dry_days_today"]).copy()
    r["km"] = r.length_m / 1000
    rows = []
    for o in [1, 2, 3, 4, 5]:
        q = r[r.strahler == o] if o < 5 else r[r.strahler >= 5]
        i = q.map_intermittent > 0.5
        rows.append(dict(strahler=o if o < 5 else "5+", km=q.km.sum(), map_intermittent_pct=100 * q.km[i].sum() / q.km.sum(),
                         model_dry_over30_pct=100 * q.km[q.dry_days_today > 30].sum() / q.km.sum(),
                         model_dry_over90_pct=100 * q.km[q.dry_days_today > 90].sum() / q.km.sum(),
                         model_dry_over180_pct=100 * q.km[q.dry_days_today > 180].sum() / q.km.sum(),
                         model_days_if_mapped_intermittent=np.average(q.dry_days_today[i], weights=q.km[i]) if i.sum() > 20 else np.nan,
                         model_days_if_mapped_permanent=np.average(q.dry_days_today[~i], weights=q.km[~i]),
                         auc=roc_auc_score(i, q.dry_days_today, sample_weight=q.km) if i.sum() > 20 else np.nan))
    t = pd.DataFrame(rows).round(3)
    t.to_csv(OUT / "check_dry_streams.csv", index=False)
    print(t.to_string())
    s = r[r.strahler <= 2]
    g = s.assign(a=s.km * s.map_intermittent, b=s.km * s.dry_days_today, c=s.km * s.dry_days_1960s).groupby("uid")[["km", "a", "b", "c"]].sum()
    g = g[g.km > 2]
    f = pd.DataFrame(dict(map_share=g.a / g.km, days=g.b / g.km, days60=g.c / g.km))
    print("catchments with >2 km of small streams:", len(f), "| Spearman map share against modelled days:",
          round(spearmanr(f.map_share, f.days).statistic, 3), "1960s days:", round(spearmanr(f.map_share, f.days60).statistic, 3))
    f["class"] = pd.qcut(f.days, 5, labels=False)
    print(f.groupby("class").agg(days=("days", "mean"), map_share=("map_share", "mean")).round(3).to_string())

# ---------------------------------------------------------------- barriers
SNAP = 60.0          # m, ZABAGED weir line to stream axis
SNAP_I01 = 120.0     # m, weir points of the 1:50 000 map
SAME = 150.0         # m, two records closer than this are one barrier
MIN_POND = 1000.0    # m2, smallest pond counted as a barrier when a stream runs through it
MAIN_KM2 = 50.0
# weirs with a pass or passable step according to documents we read (README): river, lon, lat, name
# Lanžhot (river km 79.5) is a boulder ramp over the full width, repaired in 2022 so that fish can pass (press notes of the river authority, search extract; aerial photo)
PASSABLE = [("Morava", 16.994, 48.689, "Lanžhot, boulder ramp"), ("Morava", 17.378, 48.955, "Veselí nad Moravou"), ("Morava", 17.390, 49.018, "Nedakonice"),
            ("Dyje", 16.886, 48.766, "Břeclav"), ("Dyje", 16.820, 48.817, "Jamborův práh (Lednice)"),
            ("Dyje", 16.770, 48.827, "Bulhary"), ("Dyje", 16.168, 48.814, "Krhovice")]
# weirs only the 1:50 000 map shows, but standing: seen on the aerial photo, and a priority barrier (river km 74.11) in a talk of the nature agency, 2021 (search extract)
STANDING = [("Morava", 16.970, 48.648, "Lanžhot")]
MAIN_RIVERS = ["Morava", "Dyje", "Moravská Dyje", "Bečva", "Vsetínská Bečva", "Rožnovská Bečva", "Svratka", "Svitava", "Jihlava",
               "Oslava", "Rokytná", "Haná", "Kyjovka", "Velička", "Olšava", "Dřevnice", "Moravská Sázava", "Třebůvka",
               "Desná", "Oskava", "Jevišovka", "Litava", "Bobrava", "Loučka", "Želetavka", "Trkmanka", "Romže", "Bystřice"]


def snap(geoms, tok, names, r: gpd.GeoDataFrame, limit: float) -> pd.DataFrame:
    """Nearest reach for each geometry: same stream first, then a reach it crosses, then the nearest."""
    tree = shapely.STRtree(r.geometry.values)
    i, j = tree.query(shapely.buffer(geoms, limit), predicate="intersects")
    c = pd.DataFrame(dict(i=i, j=j, d=shapely.distance(geoms[i], r.geometry.values[j])))
    c["same"] = ((tok[i] > 0) & (tok[i] == r.tok_id.to_numpy()[j])) | \
        ((names[i] != "") & (names[i] == r["name"].fillna("").to_numpy()[j]))
    c["cost"] = c.d - 1000.0 * c.same
    c = c.sort_values(["cost", "d"]).drop_duplicates("i").set_index("i")
    g, line = geoms[c.index], r.geometry.values[c.j]
    cross = shapely.intersection(g, line)
    hit = ~shapely.is_empty(cross)
    pt = np.where(hit, shapely.centroid(cross), shapely.get_point(shapely.shortest_line(line, g), 0))
    c["pos_m"] = shapely.line_locate_point(line, pt)
    c["pt"] = shapely.line_interpolate_point(line, c.pos_m.to_numpy())
    return c


def find_barriers(r: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    cz = r[r.source != "dem"].reset_index(drop=True)
    w = zabaged("weirs")
    parts = []
    c = snap(w.geometry.values, np.zeros(len(w)), w.nazevtoku.fillna("").to_numpy(), cz, SNAP)
    a = cz.iloc[c.j][["rid", "uid"]].reset_index(drop=True)
    a["type"] = np.where(w.typvod_p.iloc[c.index] == "jez", "weir", "dam")
    a["name"] = w.jmeno.iloc[c.index].fillna("").to_numpy()
    a["pos_m"], a["geometry"], a["snap_m"] = c.pos_m.to_numpy(), c.pt.to_numpy(), c.d.to_numpy()
    a["source"] = "ZABAGED"
    print("ZABAGED weirs and dams in the box:", len(w), "| on streams of the basin:", len(a))
    # one weir can be drawn as several lines
    a = a.sort_values(["rid", "pos_m"]).reset_index(drop=True)
    a = a[~((a.rid == a.rid.shift()) & (a.pos_m - a.pos_m.shift() < 15) & (a["type"] == a["type"].shift()))]
    parts.append(a)

    # ponds and reservoirs a stream runs through: the dam stands where the stream leaves the water
    wa = zabaged("water")
    wa = wa[wa.typ_vp_p.isin(["rybník", "přehradní nádrž", "antropogenní jezero"]) & (wa.Shape_Area >= MIN_POND)].reset_index(drop=True)
    tree = shapely.STRtree(cz.geometry.values)
    i, j = tree.query(wa.geometry.values, predicate="intersects")
    line, poly = cz.geometry.values[j], wa.geometry.values[i]
    inside = shapely.length(shapely.intersection(line, poly))
    end_in = shapely.intersects(shapely.get_point(line, -1), poly)
    ok = (inside > 15) & ~end_in
    i, j, line, poly = i[ok], j[ok], line[ok], poly[ok]
    # last point of the stream inside the pond
    last = [max((shapely.line_locate_point(ln, shapely.points(q)) for q in
                 shapely.get_coordinates(shapely.intersection(ln, shapely.boundary(pg)))), default=np.nan)
            for ln, pg in zip(line, poly)]
    q = pd.DataFrame(dict(pond=i, rid=cz.rid.to_numpy()[j], uid=cz.uid.to_numpy()[j], pos_m=last,
                          up=cz.up_area_km2.to_numpy()[j], line=line)).dropna(subset=["pos_m"])
    q = q.sort_values("up", ascending=False).drop_duplicates("pond")
    q["geometry"] = shapely.line_interpolate_point(q.line.to_numpy(), q.pos_m.to_numpy())
    q["type"] = np.where(wa.typ_vp_p.iloc[q.pond] == "přehradní nádrž", "dam", "pond dam")
    q["name"] = wa.jmeno.iloc[q.pond].fillna("").to_numpy()
    q["pond_ha"] = wa.Shape_Area.iloc[q.pond].to_numpy() / 1e4
    q["source"] = "derived from ZABAGED water"
    zt = shapely.STRtree(w.geometry.values)
    d = zt.query_nearest(q.geometry.to_numpy(), return_distance=True, all_matches=False)[1]
    print("ponds and reservoirs on streams:", len(q), "| with a weir or dam line already there:", int((d <= SAME).sum()))
    parts.append(q[d > SAME].drop(columns=["pond", "up", "line"]))

    # weirs of the 1:50 000 map that ZABAGED does not have
    b = pd.concat(parts, ignore_index=True)
    j1 = gpd.read_file(DIB / "dib_I01zvm_Jezy" / "I01zvm_Jezy.shp", encoding="cp1250").to_crs(3035)
    j1 = j1[j1.within(shapely.box(*map(float, BOX.split(","))))].reset_index(drop=True)
    c = snap(j1.geometry.values, pd.to_numeric(j1.TOK_ID, errors="coerce").fillna(0).to_numpy(), np.full(len(j1), ""), cz, SNAP_I01)
    e = cz.iloc[c.j][["rid", "uid"]].reset_index(drop=True)
    e["type"], e["name"], e["source"] = "weir (old map)", "", "DIBAVOD I01"
    e["pos_m"], e["geometry"], e["snap_m"] = c.pos_m.to_numpy(), c.pt.to_numpy(), c.d.to_numpy()
    d = shapely.STRtree(b.geometry.values).query_nearest(e.geometry.to_numpy(), return_distance=True, all_matches=False)[1]
    print("weirs of the 1:50 000 map on streams of the basin:", len(e), "| also in the newer map:", int((d <= SAME).sum()))
    b = pd.concat([b, e[d > SAME]], ignore_index=True)
    b = gpd.GeoDataFrame(b, geometry="geometry", crs=3035)
    m = r.set_index("rid").loc[b.rid, ["name", "strahler", "up_area_km2", "tok_id", "length_m"]].reset_index(drop=True)
    b["river"], b["strahler"], b["up_area_km2"], b["tok_id"] = m["name"].fillna("").to_numpy(), m.strahler, m.up_area_km2, m.tok_id
    b["pos_m"] = np.minimum(b.pos_m, m.length_m)
    return b


def weirs() -> None:
    r = reaches()
    b = find_barriers(r)
    to = r.set_index("rid")
    # distance to the outlet of the basin along the network
    down, length = to.next_rid.to_dict(), to.length_m.to_dict()
    dist = {}
    for start in to.index:
        path, k = [], start
        while k != -1 and k not in dist:
            path.append(k)
            k = down[k]
        base = dist[k] + length[k] if k in dist else 0.0      # the upper end of the reach already known
        for k in reversed(path):
            dist[k] = base            # at the lower end of the reach
            base += length[k]
    b["to_outlet_km"] = [(dist[k] + length[k] - p) / 1000 for k, p in zip(b.rid, b.pos_m)]
    b = b.sort_values(["tok_id", "to_outlet_km"]).reset_index(drop=True)
    b.insert(0, "bid", b.index)
    ll = b.to_crs(4326).geometry
    b["fish_pass_known"] = False
    for rv, lon, lat, nm in PASSABLE:
        k = ((ll.x - lon) ** 2 + (1.5 * (ll.y - lat)) ** 2)[b.river == rv].idxmin()
        assert abs(ll.x[k] - lon) < 0.003 and abs(ll.y[k] - lat) < 0.003, nm
        b.loc[k, "fish_pass_known"] = True
        b.loc[k, "name"] = nm
    for rv, lon, lat, nm in STANDING:
        k = ((ll.x - lon) ** 2 + (1.5 * (ll.y - lat)) ** 2)[b.river == rv].idxmin()
        assert abs(ll.x[k] - lon) < 0.003 and abs(ll.y[k] - lat) < 0.003, nm
        b.loc[k, ["type", "name"]] = "weir", nm
    t = pd.DataFrame(b.drop(columns="geometry")).assign(x=b.geometry.x.round(0), y=b.geometry.y.round(0), lon=ll.x.round(5), lat=ll.y.round(5))
    t.round(3).to_csv(OUT / "barriers.csv", index=False)
    print(b.groupby(["type", "source"]).agg(n=("bid", "size")).to_string())
    r["to_outlet_km"] = r.rid.map(dist) / 1000        # of the lower end of the reach
    t["name"] = t["name"].fillna("")
    by_uid_and_river(t, pd.DataFrame(r.drop(columns="geometry")))
    d = priorities(t, pd.DataFrame(r.drop(columns="geometry")))
    print(d.sort_values("rank_any").head(20).round(1).to_string())
    print(d.sort_values("rank_from_sea").head(20).round(1).to_string())
    d2 = priorities(t, pd.DataFrame(r.drop(columns="geometry")), with_old=True, write=False)
    print("with the weirs found only on the old map:")
    print(d2.sort_values("rank_from_sea").head(15).round(1).to_string())

def by_uid_and_river(b: pd.DataFrame, r: pd.DataFrame) -> None:
    """Counts per uid; number, density and free lengths per river (main stem inside Czechia)."""
    cz = r[r.source != "dem"]
    u = units()
    o = pd.DataFrame(index=u.index)
    o["mapped_stream_km"] = cz.groupby("uid").length_m.sum() / 1000
    for k, t in {"n_weirs": "weir", "n_dams": "dam", "n_pond_dams": "pond dam", "n_weirs_old_map_only": "weir (old map)"}.items():
        o[k] = b[b["type"] == t].groupby("uid").size()
    grid = RidGrid()
    cp = pd.concat([zabaged("culvert_points"), zabaged("culvert_lines")], ignore_index=True)
    pt = shapely.centroid(cp.geometry.values)
    w = zabaged("watercourses")
    i = shapely.STRtree(w.geometry.values).query(pt, predicate="dwithin", distance=6)[0]
    pt = pt[np.unique(i)]
    q = pd.Series(grid(shapely.get_x(pt), shapely.get_y(pt))[1])
    o["n_road_culverts_on_streams"] = q[q >= 0].value_counts()
    ok = o.mapped_stream_km.notna()
    o.loc[ok] = o.loc[ok].fillna(0.0)
    o["barriers_per_km"] = (o.n_weirs + o.n_dams + o.n_pond_dams) / o.mapped_stream_km
    o["weirs_per_km"] = (o.n_weirs + o.n_dams) / o.mapped_stream_km
    o.reset_index().round(4).to_csv(PARTS / "barriers_by_uid.csv", index=False)
    s = o.sum()
    print(s.round(0).to_string())
    print("per km: weirs and dams", round((s.n_weirs + s.n_dams) / s.mapped_stream_km, 3), "with pond dams",
          round((s.n_weirs + s.n_dams + s.n_pond_dams) / s.mapped_stream_km, 3), "with old-map weirs",
          round((s.n_weirs + s.n_dams + s.n_pond_dams + s.n_weirs_old_map_only) / s.mapped_stream_km, 3))
    for lo, hi in [(0, 10), (10, 50), (50, 500), (500, 1e6)]:
        km = cz[(cz.up_area_km2 >= lo) & (cz.up_area_km2 < hi)].length_m.sum() / 1000
        q = b[(b.up_area_km2 >= lo) & (b.up_area_km2 < hi)].groupby("type").size()
        print(f"upstream area {lo}-{hi:.0f} km2: {km:.0f} km;", (q / km).round(3).to_dict())

    # free lengths on the main stem of each river
    rows = []
    tk = cz[cz["name"].notna() & (cz.tok_id > 0)].groupby(["name", "tok_id"]).agg(km=("length_m", "sum"), up=("up_area_km2", "max")).reset_index()
    tk = tk[tk.up >= MAIN_KM2].sort_values("up", ascending=False)
    for _, z in tk.iterrows():
        stem = cz[cz.tok_id == z.tok_id].sort_values("up_area_km2", ascending=False)
        q = b[b.tok_id == z.tok_id]
        rec = dict(river=z["name"], tok_id=int(z.tok_id), up_area_km2=z.up, length_km=z.km / 1000)
        for tag, m in {"": q["type"] != "weir (old map)", "_with_old_map": q["type"] != "x"}.items():
            p = np.sort(q[m & ~q.fish_pass_known].to_outlet_km.to_numpy())
            p = p[np.r_[True, np.diff(p) > SAME / 1000]] if len(p) else p
            lo = stem.to_outlet_km.min()
            f = np.diff(np.r_[lo, p, lo + rec["length_km"]])
            rec[f"n_sites{tag}"], rec[f"per_10km{tag}"] = len(p), 10 * len(p) / rec["length_km"]
            rec[f"mean_free_km{tag}"], rec[f"longest_free_km{tag}"] = f.mean(), f.max()
            rec[f"lenweighted_free_km{tag}"] = np.average(f, weights=f) if f.sum() else np.nan
        rows.append(rec)
    t = pd.DataFrame(rows)
    t.round(2).to_csv(OUT / "rivers_free_length.csv", index=False)
    print(t[t.river.isin(MAIN_RIVERS)][["river", "up_area_km2", "length_km", "n_sites", "per_10km", "mean_free_km", "longest_free_km",
                                        "n_sites_with_old_map", "mean_free_km_with_old_map"]].round(1).to_string())
    print("all rivers over 50 km2: length", round(t.length_km.sum()), "sites", t.n_sites.sum(), "mean free",
          round(t.length_km.sum() / (t.n_sites.sum() + len(t)), 2))


def priorities(b: pd.DataFrame, r: pd.DataFrame, n_steps: int = 40, with_old: bool = False, write: bool = True) -> pd.DataFrame:
    """Weirs whose removal or fish pass joins most river, on streams with over 50 km2 upstream.

    The network is cut at every barrier without a known pass. `rank_any`: at each step the weir that raises the
    connectivity index DCIp = sum(l_i^2)/L^2 most (Cote et al. 2009, passability 0 or 1). `rank_from_sea`: at each step the
    weir touching the part connected with the Danube that opens most river above it. Dams and pond dams stay.
    """
    net = r[r.up_area_km2 >= MAIN_KM2].set_index("rid")
    q = b[b.rid.isin(net.index) & ~b.fish_pass_known]
    if not with_old:
        q = q[q["type"] != "weir (old map)"]
    # cluster records closer than SAME along one reach chain into one site
    q = q.sort_values(["tok_id", "to_outlet_km"]).copy()
    new = (q.tok_id != q.tok_id.shift()) | (q.to_outlet_km - q.to_outlet_km.shift() > SAME / 1000)
    q["site"] = new.cumsum()
    q["fixed"] = q["type"].isin(["dam", "pond dam"])
    comp, km = {}, []                      # piece id of the lower and upper end of each reach
    def node(length):
        km.append(length)
        return len(km) - 1
    edges = []
    at = {k: g for k, g in q.groupby("rid")}
    low, piece = {}, {}
    for rid, z in net.iterrows():
        cz = z.source != "dem"
        L = z.length_m / 1000 if cz else 0.0
        if rid not in at:
            n = node(L)
            low[rid] = comp[rid] = n
            piece[rid] = (np.array([0.0, L]), [n])
            continue
        g = at[rid].sort_values("pos_m")
        cuts = np.r_[0, np.clip(g.pos_m / 1000, 0, L), L]
        ns = [node(x) for x in np.diff(cuts)]
        comp[rid], low[rid] = ns[0], ns[-1]              # upper end, lower end
        piece[rid] = (cuts, ns)
        for k, (_, h) in enumerate(g.iterrows()):
            edges.append((ns[k], ns[k + 1], h.site))
    parent = list(range(len(km)))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    size = list(km)
    def join(a, c):
        a, c = find(a), find(c)
        if a != c:
            parent[a] = c
            size[c] += size[a]
    for rid, z in net.iterrows():
        if z.next_rid in comp:
            join(low[rid], comp[z.next_rid])
    e = pd.DataFrame(edges, columns=["up", "down", "site"])
    e = e.join(q.groupby("site").agg(fixed=("fixed", "max"), to_outlet_km=("to_outlet_km", "min")), on="site")
    sites = {k: [(a, c) for a, c in zip(g.up, g.down)] for k, g in e.groupby("site")}
    fixed = e.groupby("site").fixed.max()
    roots = net[~net.next_rid.isin(net.index)]
    outlet = roots.up_area_km2.idxmax()
    L = sum(km)
    total = lambda: sum(size[k] ** 2 for k in range(len(km)) if find(k) == k) / L ** 2
    # first look: free river above and below each site
    old = b[(b["type"] == "weir (old map)") & b.rid.isin(net.index)]
    n_old = pd.Series([find(piece[k][1][min(np.searchsorted(piece[k][0], p / 1000, "right") - 1, len(piece[k][1]) - 1)])
                       for k, p in zip(old.rid, old.pos_m)]).value_counts()
    info = {}
    for k, ed in sites.items():
        tops = {find(a) for a, _ in ed}
        lows = {find(c) for _, c in ed}
        above = (tops | lows) - (lows - tops)
        info[k] = (sum(size[t] for t in above), sum(size[t] for t in lows - tops), sum(n_old.get(t, 0) for t in above))
    base = total()
    saved = (parent[:], size[:])
    out = {}
    for mode in ["any", "sea"]:
        parent, size = saved[0][:], saved[1][:]
        left = {k for k in sites if not fixed[k]}
        for step in range(1, n_steps + 1):
            best, gain = None, 0.0
            main = find(low[outlet])
            for k in left:
                c = {find(v) for ed in sites[k] for v in ed}
                if mode == "sea" and main not in c:
                    continue
                s_ = [size[v] for v in c]
                g = sum(s_) ** 2 - sum(v ** 2 for v in s_) if mode == "any" else sum(s_) - size[main]
                if g > gain:
                    best, gain = k, g
            if best is None:
                break
            before = size[main]
            for a, c in sites[best]:
                join(a, c)
            left.discard(best)
            out.setdefault(best, {}).update({f"rank_{mode}": step} | (
                {"dci_pct_after": 100 * total()} if mode == "any" else
                {"opened_from_sea_km": gain, "connected_to_danube_km": before + gain}))
    d = pd.DataFrame(out).T
    d["free_above_km"] = [info[k][0] for k in d.index]
    d["free_below_km"] = [info[k][1] for k in d.index]
    d["old_map_weirs_in_free_above"] = [info[k][2] for k in d.index]
    g = q.groupby("site").agg(river=("river", "first"), name=("name", lambda v: next((x for x in v if x), "")), type=("type", "first"),
                              to_outlet_km=("to_outlet_km", "min"), up_area_km2=("up_area_km2", "max"), lon=("lon", "first"),
                              lat=("lat", "first"), bid=("bid", "first"), uid=("uid", "first"), records=("bid", "size"))
    d = g.join(d, how="inner").sort_values(["rank_any", "rank_from_sea" if "rank_from_sea" in d else "rank_sea"])
    d = d.rename(columns={"rank_sea": "rank_from_sea"})
    print(f"network over 50 km2: {L:.0f} km in Czechia, {len(sites)} sites ({int((~fixed).sum())} weirs), DCIp now {100 * base:.2f} %, "
          f"connected to the Danube now {saved[1][find_in(saved[0], low[outlet])]:.0f} km")
    if write:
        d.round(2).to_csv(OUT / "priority_barriers.csv", index=False)
    return d


def find_in(parent, a):
    while parent[a] != a:
        a = parent[a]
    return a

# ---------------------------------------------------------------- wetlands, ponds, springs
def ha_by_uid(poly: gpd.GeoDataFrame, grid: RidGrid, cell: float = 10.0) -> pd.Series:
    """Area per uid. Small polygons go to the uid of an inside point, polygons over 1 ha are split on a 10 m point grid."""
    poly = poly[~poly.geometry.is_empty]
    a = poly.area.to_numpy()
    small = a < 1e4
    pt = shapely.point_on_surface(poly.geometry.values[small])
    parts = [pd.DataFrame(dict(uid=grid(shapely.get_x(pt), shapely.get_y(pt))[1], m2=a[small]))]
    for g, ar in zip(poly.geometry.values[~small], a[~small]):
        x0, y0, x1, y1 = g.bounds
        step = max(cell, np.sqrt((x1 - x0) * (y1 - y0) / 40000))
        xx, yy = np.meshgrid(np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step))
        m = shapely.contains_xy(g, xx.ravel(), yy.ravel())
        if not m.any():
            continue
        parts.append(pd.DataFrame(dict(uid=grid(xx.ravel()[m], yy.ravel()[m])[1], m2=ar / m.sum())))
    d = pd.concat(parts)
    return d[d.uid >= 0].groupby("uid").m2.sum() / 1e4


def wetlands() -> None:
    grid, u = RidGrid(), units()
    o = pd.DataFrame(index=u.index)
    marsh, peat, wa = zabaged("marsh"), zabaged("peat"), zabaged("water")
    o["marsh_ha"] = ha_by_uid(marsh, grid)
    o["peat_ha"] = ha_by_uid(peat, grid)
    kinds = {"pond_ha": ["rybník"], "reservoir_ha": ["přehradní nádrž"], "pit_lake_ha": ["antropogenní jezero"],
             "natural_lake_oxbow_ha": ["jezero přírodního původu", "výhonová tůně"],
             "other_standing_ha": ["ostatní vodní plocha", "neurčená vodní plocha", "koupaliště", "rybniční sádka", "sedimentační nádrž"]}
    st = wa[wa.stojvoda == "A"]
    for k, v in kinds.items():
        o[k] = ha_by_uid(st[st.typ_vp_p.isin(v)], grid)
    o["river_water_ha"] = ha_by_uid(wa[wa.stojvoda == "N"], grid)
    pt = shapely.point_on_surface(st.geometry.values)
    uid = grid(shapely.get_x(pt), shapely.get_y(pt))[1]
    tab = pd.DataFrame(dict(uid=uid, k=st.typ_vp_p.to_numpy(), ha=st.area.to_numpy() / 1e4)).query("uid>=0")
    o["n_ponds"] = tab[tab.k == "rybník"].groupby("uid").size()
    o["n_small_pools_under_1000m2"] = tab[(tab.ha < 0.1) & tab.k.isin(["ostatní vodní plocha", "jezero přírodního původu"])].groupby("uid").size()
    sp = zabaged("springs")
    sp = sp[sp.typzdroj_p == "pramen"]
    q = pd.Series(grid(sp.geometry.x, sp.geometry.y)[1])
    o["n_springs"] = q[q >= 0].value_counts()
    a6 = gpd.read_file(DIB / "dib_A06_Bazina_mocal" / "A06_Bazina_mocal.shp", encoding="cp1250").to_crs(3035)
    a6["geometry"] = shapely.make_valid(a6.geometry.values)
    o["marsh_2005_ha"] = ha_by_uid(a6[a6.intersects(shapely.box(*map(float, BOX.split(","))))], grid)
    cz = (u.area_km2 * (1 - u.foreign_frac)) > 0.05
    o.loc[cz] = o.loc[cz].fillna(0.0)
    o.reset_index().round(3).to_csv(PARTS / "wetlands_by_uid.csv", index=False)
    print(o.sum().round(0).to_string())
    prot = pd.concat([zabaged("small_protected"), zabaged("natura_sites")])
    pu = shapely.union_all(shapely.make_valid(prot.geometry.values), grid_size=1.0)
    shapely.prepare(pu)
    m = marsh[grid(*shapely.get_coordinates(shapely.point_on_surface(marsh.geometry.values)).T)[1] >= 0]
    pin = shapely.contains(pu, shapely.point_on_surface(m.geometry.values))
    print("marsh polygons:", len(m), "median ha", round(m.area.median() / 1e4, 2), "| area inside small protected areas or Natura sites:",
          round(m.area[pin].sum() / m.area.sum(), 2))
    cover = sample_raster(GRIDS / "landcover_25m.tif", *shapely.get_coordinates(shapely.point_on_surface(m.geometry.values)).T)
    print("marsh area by land cover:", (pd.Series(m.area.to_numpy()).groupby(cover).sum() / m.area.sum()).round(2).to_dict())


# ---------------------------------------------------------------- sites for wetlands and pools
# height above the nearest small stream (m), distance to it (m), slope: low, central and high reading of "flat valley floor"
FLOOR = {"low": (1.0, 75, 0.02), "central": (2.0, 125, 0.03), "high": (3.0, 200, 0.05)}
MIN_CELLS = 5        # patches under 0.3 ha are left out


def _flag_lines() -> list[tuple[gpd.GeoSeries, int]]:
    """Lines to burn: 1 small stream, 2 piped, 4 canal or unregistered ditch, 8 straight surface stream."""
    p = reaches()
    small = p[(p.strahler <= 3)]
    out = [(small.geometry[small.source == "dem"], 1)]
    w = zabaged("watercourses")
    w["utokj"] = pd.to_numeric(w.utokj_id, errors="coerce")
    order = p[p.utokj_id > 0].groupby("utokj_id").strahler.max()
    w["strahler"] = w.utokj.map(order)
    grid = RidGrid()
    mid = shapely.line_interpolate_point(w.geometry.values, 0.5, normalized=True)
    rid, uid = grid(shapely.get_x(mid), shapely.get_y(mid))
    w = w[uid >= 0].copy()
    # a line without a match in the reach table is a ditch or a brook mapped since 2005
    w = w[w.strahler.fillna(1) <= 3]
    w = w[~w.typcevt_p.isna()]
    out.append((w.geometry, 1))
    under = w.typtoku_p.fillna("").str.startswith("podzemní")
    out.append((w.geometry[under], 2))
    out.append((w.geometry[~under & (w.typcevt_p == "ostatní vodní linie")], 4))
    c = gpd.read_file(DIB / "dib_A04zvm_Melioracni_kanaly" / "A04zvm_Melioracni_kanaly.shp", encoding="cp1250").to_crs(3035)
    out.append((c.geometry, 5))
    # straight: over 300 m of stream the chord is at least 98.5 % of the length along the stream
    ln = shapely.get_parts(shapely.line_merge(shapely.multilinestrings(shapely.get_parts(w.geometry[~under].values))))
    ln = ln[shapely.length(ln) >= 150]
    L = shapely.length(ln)
    n = np.ceil(L / 50).astype(int)
    li = np.repeat(np.arange(len(ln)), n)
    k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
    seg = L[li] / n[li]
    m = (k + 0.5) * seg
    a, b = np.maximum(m - 150, 0), np.minimum(m + 150, L[li])
    chord = shapely.distance(shapely.line_interpolate_point(ln[li], a), shapely.line_interpolate_point(ln[li], b))
    st = chord / (b - a) >= 0.985
    s = shapely.linestrings(np.stack([shapely.get_coordinates(shapely.line_interpolate_point(ln[li[st]], k[st] * seg[st])),
                                      shapely.get_coordinates(shapely.line_interpolate_point(ln[li[st]], (k[st] + 1) * seg[st]))], axis=1))
    print(f"small surface streams: {L.sum() / 1000:.0f} km, straight over 300 m: {shapely.length(s).sum() / 1000:.0f} km")
    out.append((gpd.GeoSeries(s, crs=3035), 8))
    return out


def sites() -> None:
    from rasterio.features import rasterize
    from rasterio.windows import Window
    from scipy import ndimage as nd
    u = units()
    lines = _flag_lines()
    uid_of = RidGrid().uid_of
    n = int(u.index.max()) + 1
    files = {k: rasterio.open(f) for k, f in dict(dem=GRIDS / "dem_30m.tif", lc=GRIDS / "landcover_25m.tif",
             rid=MODEL / "reach_catchments_25m.tif", dr=ROOT / "data/interim/drainage_mask_25m.tif").items()}
    H, W = files["dem"].shape
    T, pad, step = files["dem"].transform, 24, 2048
    trees = [(shapely.STRtree(g.values), g.values, f) for g, f in lines]
    acc = {(s, t): np.zeros(n) for s in FLOOR for t in ["floor", "drained", "piped", "ditch", "straight", "changed", "strict"]}
    keep = np.zeros((H, W), np.uint8)      # central case: 1 flat valley floor, 2 of it drained, piped or ditched, 3 of it only straight stream
    for r0 in range(0, H, step):
        for c0 in range(0, W, step):
            ra, ca = max(r0 - pad, 0), max(c0 - pad, 0)
            win = Window(ca, ra, min(c0 + step + pad, W) - ca, min(r0 + step + pad, H) - ra)
            rid = files["rid"].read(1, window=win)
            if (rid < 0).all():
                continue
            dem = files["dem"].read(1, window=win)
            dem[dem < -100] = np.nan
            lc, dr = files["lc"].read(1, window=win), files["dr"].read(1, window=win) == 1
            t = rasterio.windows.transform(win, T)
            box = shapely.box(*rasterio.windows.bounds(win, T))
            flag = np.zeros(rid.shape, np.uint8)
            for tree, g, f in trees:
                i = tree.query(box)
                if len(i):
                    b = rasterize(((g[k], 1) for k in i), out_shape=rid.shape, transform=t, all_touched=False, dtype="uint8")
                    flag |= b * np.uint8(f)
            if not (flag & 1).any():
                continue
            z = np.where(np.isnan(dem), 9999, dem)
            zs = nd.minimum_filter(z, 3)
            # nearest stream cell, its lowest height and its flags (flags spread 1 cell so that a ditch beside a brook counts)
            dist, (ir, ic) = nd.distance_transform_edt(~(flag & 1).astype(bool), return_indices=True)
            hand = z - zs[ir, ic]
            wide = np.zeros_like(flag)
            for bit in (2, 4, 8):
                wide |= nd.maximum_filter(flag & bit, 3).astype(np.uint8)
            fl = wide[ir, ic]
            zm = nd.uniform_filter(z, 3)
            gy, gx = np.gradient(zm, 25.0)
            slope = np.hypot(gx, gy)
            use = np.isin(lc, (30, 40)) & (rid >= 0)
            core = np.zeros(rid.shape, bool)
            core[r0 - ra:min(r0 + step, H) - ra, c0 - ca:min(c0 + step, W) - ca] = True
            uid = np.where(rid >= 0, uid_of[np.maximum(rid, 0)], 0).astype(int)
            for s, (h, dm, sl) in FLOOR.items():
                m = use & (hand <= h) & (hand > -6) & (dist * 25 <= dm) & (slope <= sl)
                lab, k = nd.label(m, np.ones((3, 3)))
                m &= (np.bincount(lab.ravel(), minlength=k + 1) >= MIN_CELLS)[lab]
                m &= core
                piped, ditch, straight = (fl & 2) > 0, (fl & 4) > 0, (fl & 8) > 0
                strict = dr | piped | ditch
                for name, q in dict(floor=m, drained=m & dr, piped=m & piped, ditch=m & ditch, straight=m & straight,
                                    changed=m & (strict | straight), strict=m & strict).items():
                    acc[s, name] += np.bincount(uid[q], minlength=n) * 0.0625
                if s == "central":
                    v = np.where(m & strict, 2, np.where(m & straight, 3, np.where(m, 1, 0))).astype(np.uint8)
                    keep[ra:ra + v.shape[0], ca:ca + v.shape[1]] = np.where(core, v, keep[ra:ra + v.shape[0], ca:ca + v.shape[1]])
    o = pd.DataFrame({f"{t}_ha_{s}": a for (s, t), a in acc.items()}).loc[u.index]
    o.index.name = "uid"
    f = pd.read_csv(ROOT / "data/results/tables/feasible_catchments.csv").set_index("uid")
    plan = f.least_effort_pct <= 50
    o.insert(0, "in_plan", o.index.isin(f.index[plan]))
    o.insert(1, "in_core", o.index.isin(f.index[f.core.astype(bool)]))
    o.insert(2, "czech_share", (1 - u.foreign_frac).round(3))
    # half of the technical maximum is 3 mm of retention; at half a metre of water that is 0.6 ha per km2
    o.insert(3, "plan_need_ha", np.where(o.in_plan, u.area_km2 * 3.0 / 0.5 / 10, 0.0))
    o.reset_index().round(2).to_csv(PARTS / "wetland_sites_by_uid.csv", index=False)
    with rasterio.open(OUT / "wetland_sites_25m.tif", "w", driver="GTiff", height=H, width=W, count=1, dtype="uint8", crs=3035,
                       transform=T, nodata=0, compress="deflate", tiled=True, blockxsize=512, blockysize=512) as d:
        d.write(keep, 1)
        d.update_tags(meaning="1 flat valley floor (crop or grass) beside a small stream; 2 of it drained, piped or ditched; "
                              "3 of it only a straight stream")
    num = o.select_dtypes("number").drop(columns="czech_share")
    for nm, m in {"basin": o.index >= 0, "306 plan catchments": o.in_plan, "core": o.in_core}.items():
        print(nm, "km2:", (num[m].sum() / 100).round(1).to_dict())
    q = o[o.in_plan]
    for t in ["strict", "changed", "floor"]:
        for s in FLOOR:
            print(t, s, "plan catchments with enough room:", int((q[f"{t}_ha_{s}"] >= q.plan_need_ha).sum()), "of", len(q),
                  "| need met km2:", round(np.minimum(q[f"{t}_ha_{s}"], q.plan_need_ha).sum() / 100, 1))

# ---------------------------------------------------------------- lost ponds, read off the printed map
POND_MAP = RAW / "heis_rybniky" / "mapa_130x90_400_130822.pdf"      # VÚV TGM and UP Olomouc 2013, 1:400 000
POND_COLOURS = {"field": (255, 255, 25), "grass": (163, 232, 25), "forest": (107, 148, 87), "built": (255, 71, 71),
                "water": (25, 125, 255), "park": (255, 179, 25), "other": (166, 166, 166), "still a pond": (186, 240, 255)}


def lost_ponds() -> None:
    """Ponds over 0.5 ha of the second military survey (1836-1852): circles on the 1:400 000 map -> points -> uid.

    The map is a PDF with the circles as pixels. They are found by their fill colour; the size class follows from the
    diameter. The page is placed in S-JTSK by the scale, then shifted so that the ponds that still exist fall on today's ponds.
    """
    import subprocess
    import tempfile
    from PIL import Image
    from scipy import ndimage as nd
    from scipy.spatial import cKDTree
    Image.MAX_IMAGE_PIXELS = None
    dpi, x0, y0, w, h = 288, 6200, 3800, 7900, 5900
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-x", str(x0), "-y", str(y0), "-W", str(w), "-H", str(h), str(POND_MAP), f"{t}/m"],
                       check=True)
        a = np.asarray(Image.open(next(Path(t).glob("m*.ppm")))).astype(np.int16)
    rows = []
    for k, c in POND_COLOURS.items():
        m = np.abs(a - np.array(c, np.int16)).max(axis=2) <= (14 if k != "other" else 3)
        if k == "still a pond":
            m = (np.abs(a - np.array((170, 222, 238), np.int16)).max(axis=2) <= 22) & (a[..., 2] - a[..., 0] > 40)
        m = nd.binary_opening(m, np.ones((3, 3)))
        lab, n = nd.label(m)
        for j, sl in enumerate(nd.find_objects(lab)):
            hh, ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            ar = int((lab[sl] == j + 1).sum())
            d = max(hh, ww)
            if d < 9 or d > 40 or ar < 45:
                continue
            rows.append((k, (sl[1].start + sl[1].stop) / 2, (sl[0].start + sl[0].stop) / 2, d, min(hh, ww) / d, ar / (hh * ww)))
    p = pd.DataFrame(rows, columns=["now", "px", "py", "d", "round", "fill"])
    p = p[(p["round"] > 0.45) & (p.fill > 0.45)].sort_values("d", ascending=False).reset_index(drop=True)
    # pieces of one circle cut by a line or by another circle: keep the largest within 12 pixels
    pairs = cKDTree(p[["px", "py"]].to_numpy()).query_pairs(12, output_type="ndarray")
    same = pairs[p.now.to_numpy()[pairs[:, 0]] == p.now.to_numpy()[pairs[:, 1]]]
    p = p.drop(index=np.unique(same.max(axis=1)))
    if (p.now == "other").any():                 # grey circles against grey shading: only clean ones
        p = p[(p.now != "other") | ((p["round"] > 0.85) & (p.fill > 0.7) & (p.d < 36))]
    mpp = 0.0254 / dpi * 400000
    X = -922650 + (p.px + x0) * mpp
    Y = -891883 - (p.py + y0) * mpp
    wa = zabaged("water").to_crs(5514)
    wa = wa[(wa.stojvoda == "A") & (wa.Shape_Area > 4000)]
    tree = cKDTree(np.c_[wa.centroid.x, wa.centroid.y])
    ok = (p.now == "still a pond").to_numpy()
    q, sh = np.c_[X, Y][ok], np.zeros(2)
    for r in [3000, 1500, 800, 400, 250, 250, 250]:
        if r == 3000:                             # coarse search first
            best = min(((np.minimum(tree.query(q + (dx, dy))[0], 400).mean(), dx, dy) for dx in range(-3000, 3001, 200)
                        for dy in range(-3000, 3001, 200)))
            sh = np.array(best[1:], float)
            continue
        d, j = tree.query(q + sh)
        sh = sh + np.median(tree.data[j[d < r]] - (q + sh)[d < r], axis=0)
    d = tree.query(q + sh)[0]
    print("shift of the page, m:", sh.round(0), "| existing ponds on the map", len(q), "| distance to a pond of today: median",
          round(np.median(d)), "m, share within 200 m", round((d < 200).mean(), 2))
    g = gpd.GeoDataFrame(p[["now", "d"]], geometry=gpd.points_from_xy(X + sh[0], Y + sh[1]), crs=5514).to_crs(3035)
    # the outline takes about a pixel on each side: diameters 14, 24 and 32 inside it
    g["size"] = pd.cut(g.d, [0, 19, 29, 99], labels=["0.5-2 ha", "2-10 ha", "over 10 ha"])
    g["uid"] = RidGrid()(g.geometry.x, g.geometry.y)[1]
    g = g[g.uid >= 0]
    print(g.d.round().value_counts().sort_index().to_dict())
    print(pd.crosstab(g.now, g["size"], margins=True).to_string())
    ll = g.to_crs(4326).geometry
    pd.DataFrame(dict(uid=g.uid, land_use_2013=g.now, size_class=g["size"], lon=ll.x.round(4), lat=ll.y.round(4))).to_csv(
        OUT / "lost_ponds_points.csv", index=False)
    lost = g[g.now != "still a pond"]
    o = pd.DataFrame(index=units().index)
    o["lost_ponds_n"] = lost.groupby("uid").size()
    lo, mid = {"0.5-2 ha": 0.5, "2-10 ha": 2, "over 10 ha": 10}, {"0.5-2 ha": 1.0, "2-10 ha": 4.5, "over 10 ha": 20.0}
    o["lost_ponds_ha_min"] = lost["size"].astype(str).map(lo).groupby(lost.uid).sum()
    o["lost_ponds_ha_guess"] = lost["size"].astype(str).map(mid).groupby(lost.uid).sum()
    op = lost[lost.now.isin(["field", "grass"])]
    o["lost_ponds_on_farmland_n"] = op.groupby("uid").size()
    o["old_ponds_still_there_n"] = g[g.now == "still a pond"].groupby("uid").size()
    o.fillna(0).reset_index().to_csv(PARTS / "lost_ponds_by_uid.csv", index=False)
    print(o.sum().round(0).to_dict())

# ---------------------------------------------------------------- one table
def table() -> None:
    u = units()
    t = u[["chp", "river", "area_km2", "foreign_frac"]].copy()
    drop = {"wetland_sites_by_uid": ["czech_share"], "barriers_by_uid": ["mapped_stream_km"]}
    for f in ["streams_by_uid", "barriers_by_uid", "wetlands_by_uid", "lost_ponds_by_uid", "wetland_sites_by_uid"]:
        d = pd.read_csv(PARTS / f"{f}.csv").set_index("uid").drop(columns=drop.get(f, []))
        t = t.join(d)
    # nothing is mapped abroad: blank, not zero
    abroad = t.stream_km.isna()
    t.loc[abroad, [c for c in t.columns if c.startswith(("lost_ponds", "old_ponds", "drained_ha", "piped_ha", "ditch_ha", "straight_ha",
                                                         "changed_ha", "strict_ha"))]] = np.nan
    assert len(t) == len(u)
    t.reset_index().round(3).to_csv(OUT / "uid_table.csv", index=False)
    num = [c for c in t.select_dtypes("number").columns if not c.endswith(("_share", "_per_km", "frac"))]
    tot = pd.DataFrame({"basin": t[num].sum(), "plan_306": t[t.in_plan][num].sum(), "core_108": t[t.in_core][num].sum()})
    for a, b, c in [("piped_share", "piped_km", "stream_km"), ("intermittent_share", "intermittent_km", "stream_km")]:
        tot.loc[a] = tot.loc[b] / tot.loc[c]
    tot.index.name = "quantity"
    tot.round(3).to_csv(OUT / "totals.csv")
    print(tot.round(2).to_string())
    print("uids with data:", int((~abroad).sum()), "of", len(t))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    PARTS.mkdir(parents=True, exist_ok=True)
    STEPS = dict(download=download, streams=streams, weirs=weirs, wetlands=wetlands, sites=sites, lost_ponds=lost_ponds,
                 table=table)
    for step in sys.argv[1:]:
        STEPS[step]()
