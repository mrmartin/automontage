"""What forbids, limits or helps water-holding measures: landslides, water sources, protected nature, forest owner.

    python -I voda/health/constraints.py download    # data/raw/constraints/ (about 100 MB, resumable)
    python -I voda/health/constraints.py grids       # 25 m grids in data/raw/constraints/grid/
    python -I voda/health/constraints.py counts      # areas per unit on 10 m cells, about 10 minutes
    python -I voda/health/constraints.py parcels     # land parcels along the small streams of the plan catchments
    python -I voda/health/constraints.py tables      # data/health/constraints/*.csv

Sources (all read once, one request at a time, user agent voda-morava-research/0.1):
  mapy.geology.cz  Geohazardy/svahove_nestability (register of slope deformations, polygons and points),
                   Geohazardy/sesuvna_nachylnost (susceptibility to sliding, three classes, drawn as an image),
                   Geologie/geologicka_mapa50 (1:50 000: river, stream and valley-side fills),
                   Prozkoumanost/prehled_mapovani_svahove_deformace (map sheets where slopes were surveyed)
  ags.cuzk.gov.cz  ZABAGED: landslide/scree, national parks and landscape areas, reserves, Natura 2000, water sources
  gpc.nli.gov.cz   map tiles of forest ownership 2025
  on disk          DIBAVOD C09-C12 (water-accumulation areas, protection zones), Geofond wells, terrain, land cover

Rules for slope stability, retention placement and verdicts: constants before `counts` and `tables`, and data/health/constraints/README.md.
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/constraints"
OUT = ROOT / "data/health/constraints"
GRID = RAW / "grid"
UA = "voda-morava-research/0.1"
CGS = "https://mapy.geology.cz/arcgis/rest/services/"
ZAB = "https://ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer/"
ENV = "15.2,48.5,18.6,50.3"                       # lon/lat box around the basin
# window of the 25 m project grid (EPSG:3035) that covers all units
X0, Y1, NX, NY, RES = 4691000, 3039000, 11200, 7600, 25

VECTORS = {       # name: (url of layer, where, outFields)
    "cgs_slope_poly": (CGS + "Geohazardy/svahove_nestability/MapServer/1", "1=1", "objectid,nazev,aktivita,skupina,podskupina"),
    "cgs_slope_point": (CGS + "Geohazardy/svahove_nestability/MapServer/0", "1=1", "objectid,nazev,aktivita,skupina,podskupina"),
    "cgs_slope_sheets": (CGS + "Prozkoumanost/prehled_mapovani_svahove_deformace/MapServer/0", "1=1", "*"),
    "cgs_valley_fill": (CGS + "Geologie/geologicka_mapa50/MapServer/2",
                        "geneze IN ('fluviální','deluviofluviální','fluviální nečlenené + sedimenty vodních nádrží','organická','proluviální')",
                        "objectid,geneze,hor_karto,oddeleni,utvar"),
    "zab_landslide": (ZAB + "129", "1=1", "*"),
    "zab_large_protected": (ZAB + "4", "1=1", "*"),
    "zab_small_protected": (ZAB + "5", "1=1", "*"),
    "zab_natura_sites": (ZAB + "147", "1=1", "*"),
    "zab_natura_birds": (ZAB + "148", "1=1", "*"),
    "zab_water_source": (ZAB + "19", "1=1", "*"),
}
IMAGES = {"susceptibility": CGS + "Geohazardy/sesuvna_nachylnost/MapServer"}
OWNER_TILES = "https://gpc.nli.gov.cz/tiles/mercator/ILES/majd/2025/{z}/{y}/{x}.webp"
OWNER_Z = 12


# ------------------------------------------------------------------------------------------------ download
def _session():
    import requests
    s = requests.Session()
    s.headers["User-Agent"] = UA
    return s


def _get(s, url, tries=10, timeout=180, js=True, **p):
    for i in range(tries):
        try:
            r = s.get(url, params=p or None, timeout=timeout)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            if not js:
                return r.content
            d = r.json()
            if "error" in d:
                raise RuntimeError(d["error"])
            return d
        except Exception as e:  # noqa: BLE001 - the geological server resets connections at times
            print("  retry", i, type(e).__name__, str(e)[:120], flush=True)
            time.sleep(2 + 3 * i)
    raise RuntimeError(url)


def _vector(s, name):
    dest = RAW / "vector" / f"{name}.gpkg"
    if dest.exists():
        return
    import geopandas as gpd
    import pandas as pd
    url, where, fields = VECTORS[name]
    q = url + "/query"
    box = dict(geometry=ENV, geometryType="esriGeometryEnvelope", inSR=4326)
    d = _get(s, q, f="json", where=where, returnIdsOnly="true", **box)
    key, ids = d["objectIdFieldName"], sorted(d["objectIds"] or [])
    print(name, len(ids), "objects", flush=True)
    parts, n = [], 250 if name in ("zab_small_protected", "zab_natura_sites") else 500
    if name in ("zab_large_protected", "zab_natura_birds"):
        n = 4
    if name.endswith("point") or name == "zab_water_source":
        n = 1000
    for i in range(0, len(ids), n):
        a, b = ids[i], ids[min(i + n, len(ids)) - 1]
        f = RAW / "pages" / name / f"{a}_{b}.geojson"
        if not f.exists():
            t = _get(s, q, js=False, f="geojson", where=f"({where}) AND {key}>={a} AND {key}<={b}", outFields=fields, outSR=4326,
                     geometryPrecision=6, maxAllowableOffset="0.00004", **box)
            if b'"error"' in t[:200]:
                raise RuntimeError(t[:300])
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(t)
            time.sleep(0.7)
        g = json.loads(f.read_bytes())
        if g["features"]:
            parts.append(gpd.GeoDataFrame.from_features(g["features"], crs=4326))
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326).to_crs(3035)
    print(name, len(g), "of", len(ids), "read", flush=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    g.to_file(dest, driver="GPKG")


def _image(s, name, px=2800, py=1900):
    """Map drawn by the server on the project grid (dpi 24 = scale 1:24 000); a piece that fails is asked for in quarters."""
    (RAW / f"{name}_layer.json").write_text(json.dumps(_get(s, IMAGES[name] + "/0", f="json"), ensure_ascii=False))

    def piece(j, i, h, w):
        d = RAW / "image" / name
        f = d / f"{j}_{i}_{h}_{w}.png"
        if f.exists():
            return
        q = [(j + b * (h // 2), i + c * (w // 2), h // 2, w // 2) for b in (0, 1) for c in (0, 1)]
        if not (d / "{}_{}_{}_{}.png".format(*q[0])).exists():
            bb = (X0 + i * RES, Y1 - (j + h) * RES, X0 + (i + w) * RES, Y1 - j * RES)
            try:
                t = _get(s, IMAGES[name] + "/export", js=False, tries=2 if h > 500 else 8, timeout=240, f="image", format="png32", transparent="true",
                         dpi=24, bbox=",".join(map(str, bb)), bboxSR=3035, imageSR=3035, size=f"{w},{h}", layers="show:0")
                if t[:4] != b"\x89PNG":
                    raise RuntimeError(t[:200])
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(t)
                print(name, f.stem, len(t), flush=True)
                time.sleep(1)
                return
            except RuntimeError:
                if h <= 500:
                    raise
        for k in q:
            piece(*k)

    for j in range(0, NY, py):
        for i in range(0, NX, px):
            piece(j, i, py, px)


def _tile_range(z):
    """x, y numbers of the web-map tiles over the grid window."""
    from rasterio.warp import transform_bounds
    w, s_, e, n = transform_bounds(3035, 3857, X0, Y1 - NY * RES, X0 + NX * RES, Y1)
    o = np.pi * 6378137.0
    size = 2 * o / 2 ** z
    return [(x, y) for y in range(int((o - n) // size), int((o - s_) // size) + 1) for x in range(int((w + o) // size), int((e + o) // size) + 1)]


def _owner(s):
    for k, (x, y) in enumerate(_tile_range(OWNER_Z)):
        f = RAW / "tiles_owner" / str(OWNER_Z) / f"{x}_{y}.webp"
        if f.exists():
            continue
        t = _get(s, OWNER_TILES.format(z=OWNER_Z, y=y, x=x), js=False, timeout=60)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(t or b"")
        time.sleep(0.12)
    print("owner tiles", k + 1, flush=True)


def download(names=()):
    s = _session()
    for n in VECTORS:
        if not names or n in names:
            _vector(s, n)
    for n in IMAGES:
        if not names or n in names:
            _image(s, n)
    if not names or "owner" in names:
        _owner(s)


# ------------------------------------------------------------------------------------------------ 25 m grids
OWNERS = {1: ("state_lcr", (191, 255, 191)), 2: ("state_army", (182, 182, 0)), 3: ("state_nat_park", (127, 255, 127)),
          4: ("state_region", (0, 235, 0)), 5: ("state_other", (0, 182, 0)), 6: ("state_nature", (0, 109, 0)),
          7: ("state_former", (0, 182, 182)), 8: ("legal_persons", (182, 130, 17)), 9: ("municipal", (70, 70, 255)),
          10: ("church", (255, 182, 25)), 11: ("cooperatives", (226, 0, 127)), 12: ("private_persons", (255, 0, 0)),
          13: ("other", (135, 218, 247))}
SUSC = {1: (56, 168, 0), 2: (255, 255, 0), 3: (255, 0, 0)}             # low, medium, high


def _nearest_colour(rgba, table):
    keys, cols = np.array(list(table), np.uint8), np.array([table[k] for k in table], float)
    c = rgba[..., 0].astype(np.int32) << 16 | rgba[..., 1].astype(np.int32) << 8 | rgba[..., 2]
    v, inv = np.unique(c, return_inverse=True)
    rgb = np.c_[v >> 16, v >> 8 & 255, v & 255].astype(float)
    k = keys[((rgb[:, None, :] - cols[None]) ** 2).sum(2).argmin(1)]
    return np.where(rgba[..., 3] > 127, k[inv.reshape(c.shape)], 0).astype(np.uint8)


def _write(name, a):
    import rasterio
    from rasterio.transform import from_origin
    GRID.mkdir(parents=True, exist_ok=True)
    with rasterio.open(GRID / f"{name}.tif", "w", driver="GTiff", width=NX, height=NY, count=1, dtype=a.dtype, crs="EPSG:3035",
                       transform=from_origin(X0, Y1, RES, RES), compress="deflate", tiled=True) as d:
        d.write(a, 1)


def grids():
    from PIL import Image
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, reproject
    a = np.zeros((NY, NX), np.uint8)
    for f in sorted((RAW / "image/susceptibility").glob("*.png")):
        j, i = map(int, f.stem.split("_")[:2])
        t = _nearest_colour(np.asarray(Image.open(f).convert("RGBA")), SUSC)
        a[j:j + t.shape[0], i:i + t.shape[1]] = t
    _write("susceptibility_25m", a)
    xy = _tile_range(OWNER_Z)
    x0, y0 = min(x for x, _ in xy), min(y for _, y in xy)
    m = np.zeros(((max(y for _, y in xy) - y0 + 1) * 256, (max(x for x, _ in xy) - x0 + 1) * 256), np.uint8)
    for x, y in xy:
        b = (RAW / "tiles_owner" / str(OWNER_Z) / f"{x}_{y}.webp").read_bytes()
        if b:
            t = _nearest_colour(np.asarray(Image.open(io.BytesIO(b)).convert("RGBA")), {k: v[1] for k, v in OWNERS.items()})
            m[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = t
    o = np.pi * 6378137.0
    r = 2 * o / 2 ** OWNER_Z / 256
    a = np.zeros((NY, NX), np.uint8)
    reproject(m, a, src_transform=from_origin(-o + x0 * 256 * r, o - y0 * 256 * r, r, r), src_crs="EPSG:3857",
              dst_transform=from_origin(X0, Y1, RES, RES), dst_crs="EPSG:3035", resampling=Resampling.nearest)
    _write("forest_owner_25m", a)


# ------------------------------------------------------------------------------------------------ counts per unit (10 m cells)
C = 10                    # cell, m
PAD = 200                 # margin around a unit so that slides and streams of the neighbours are seen, m
NEAR = 100                # corridor on each side of a small stream, m
TOE = 50                  # a cell this close to an active or dormant deformation counts as "directly at its foot or edge", m
HOUSE = 25                # distance kept from built-up cells, m
SOURCE = 50               # distance kept from a mapped well or spring in use, m
FLOOR_FILL_DEG = 7.0      # valley floor: young valley fill of the 1:50 000 map with a gentler slope than this
FLOOR_HAND_M, FLOOR_HAND_DEG = 1.5, 5.0     # or terrain within this height above the stream and below this slope


def _load():
    """Vector layers in EPSG:3035 with a spatial index, only the columns needed."""
    import geopandas as gpd
    import pandas as pd
    import shapely
    V = RAW / "vector"

    def rd(p, cols=None, **k):
        g = gpd.read_file(p, engine="pyogrio", columns=cols, **k).to_crs(3035)
        g["geometry"] = shapely.force_2d(g.geometry.values)
        bad = ~g.is_valid
        g.loc[bad, "geometry"] = g.loc[bad, "geometry"].make_valid()
        return g
    L = {}
    d = rd(V / "cgs_slope_poly.gpkg")
    d = d[~d.podskupina.isin([5, 6]) & ~d.skupina.isin([3, 4, 6])]     # gullies, quarries and man-made forms left out
    L["slide"] = d
    p = rd(V / "cgs_slope_point.gpkg")
    p = p[~p.podskupina.isin([5, 6]) & ~p.skupina.isin([3, 4, 6])].copy()
    L["slide_pt"] = p
    L["sheets"] = rd(V / "cgs_slope_sheets.gpkg")
    f = rd(V / "cgs_valley_fill.gpkg").drop_duplicates("objectid")
    L["fill"] = f[(f.oddeleni == "holocén") | (f.geneze == "proluviální")]
    L["zab_slide"] = rd(V / "zab_landslide.gpkg")
    z = rd(V / "zab_large_protected.gpkg")
    L["park"], L["cpla"] = z[z.kategchu_k == "NP"], z[z.kategchu_k != "NP"]
    L["reserve"], L["sac"], L["spa"] = (rd(V / f"zab_{k}.gpkg") for k in ("small_protected", "natura_sites", "natura_birds"))
    L["source"] = rd(V / "zab_water_source.gpkg")
    D = ROOT / "data/raw/dibavod"
    L["chopav"] = rd(D / "dib_C09_CHOPAV/C09_CHOPAV.shp", ["NAZ_CHO"], encoding="cp1250")
    a = rd(D / "dib_C10_OPVZ/OPVZ.shp", ["STUPEN", "VZ_KAT"])
    b = rd(D / "dib_C10_OPVZ/OPVN.shp", ["STUPEN"]).assign(VZ_KAT="povrchový zdroj")
    o = pd.concat([a, b], ignore_index=True)
    L["opvz1"], L["opvz3"] = o[o.STUPEN == "1"], o[o.STUPEN == "3"]          # stage 3: old wide zones over whole catchments
    o = o[~o.STUPEN.isin(["1", "3"])]
    gw = o.VZ_KAT.str.startswith("podzem", na=False)
    L["opvz2g"], L["opvz2s"] = o[gw], o[~gw]
    L["spring_spa"] = pd.concat([rd(D / f"dib_{k}/{k}.shp", ["NAZEV", "TYP"], encoding="cp1250") for k in ("C11_OPPLZ_V", "C12_OPPLZ_M")], ignore_index=True)
    r = gpd.read_file(ROOT / "data/model/reaches.gpkg", engine="pyogrio", columns=["rid", "uid", "strahler", "length_m"]).to_crs(3035)
    L["small"] = r[r.strahler <= 3]
    w = pd.read_parquet(ROOT / "data/interim/geofond_points_all.parquet")
    w = w[w.cls.isin(["water_well"]) & w.uid.notna()]
    L["geofond"] = gpd.GeoDataFrame(w[["depth_m", "cls"]].reset_index(drop=True), geometry=gpd.points_from_xy(w.lon, w.lat), crs=4326).to_crs(3035)
    for g in L.values():
        g.sindex  # noqa: B018 - built once
    return L


def counts(only=None):
    import geopandas as gpd
    import pandas as pd
    import rasterio
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    from rasterio.windows import from_bounds
    from scipy import ndimage as nd
    L = _load()
    U = gpd.read_file(ROOT / "data/model/units.gpkg", engine="pyogrio", columns=["uid"])
    dem = rasterio.open(ROOT / "data/interim/grids/dem_30m.tif")
    lcs = rasterio.open(ROOT / "data/interim/grids/landcover_25m.tif")
    drs = rasterio.open(ROOT / "data/interim/drainage_mask_25m.tif")
    sus = rasterio.open(GRID / "susceptibility_25m.tif")
    own = rasterio.open(GRID / "forest_owner_25m.tif")
    rows, hist = [], np.zeros((2, 6, 61))          # slope of slides and of all ground, by rock group (histogram, degrees)
    geo = pd.read_parquet(ROOT / "data/model/units.parquet").set_index("uid").hgr_geo
    gcode = {g: i for i, g in enumerate(sorted(geo.dropna().unique()))}
    t0 = time.time()
    for u, geom in zip(U.uid, U.geometry):
        if only is not None and u not in only:
            continue
        x0, y0, x1, y1 = geom.bounds
        x0, y0 = np.floor((x0 - PAD) / 50) * 50, np.floor((y0 - PAD) / 50) * 50
        x1, y1 = np.ceil((x1 + PAD) / 50) * 50, np.ceil((y1 + PAD) / 50) * 50
        nx, ny = int((x1 - x0) / C), int((y1 - y0) / C)
        tr = from_origin(x0, y1, C, C)
        ex = (np.arange(nx) + 0.5) * C / 25 - 0.5
        ey = (np.arange(ny) + 0.5) * C / 25 - 0.5

        def ras(g, touched=False, value=1):
            q = g.iloc[g.sindex.query(_box(x0, y0, x1, y1), predicate="intersects")]
            if not len(q):
                return np.zeros((ny, nx), np.uint8)
            return rasterize([(s, value) for s in q.geometry], (ny, nx), transform=tr, all_touched=touched, dtype=np.uint8)

        def grid(src, order=0):
            a = src.read(1, window=from_bounds(x0, y0, x1, y1, src.transform), boundless=True, fill_value=src.nodata if src.nodata is not None else 0)
            if order == 0:
                return a[np.clip(np.rint(ey).astype(int), 0, a.shape[0] - 1)][:, np.clip(np.rint(ex).astype(int), 0, a.shape[1] - 1)]
            a = nd.median_filter(a.astype("float32"), 3)
            return nd.map_coordinates(a, np.meshgrid(ey, ex, indexing="ij"), order=1, mode="nearest")
        inu = rasterize([(geom, 1)], (ny, nx), transform=tr, dtype=np.uint8) == 1
        z = grid(dem, 1)
        void = grid(dem) < -100                   # two units abroad reach past the edge of the terrain grid
        gy, gx = np.gradient(nd.gaussian_filter(z, 1.5), C)
        deg = np.degrees(np.arctan(np.hypot(gx, gy)))
        lc, dr, su, ow = grid(lcs), grid(drs) == 1, grid(sus), grid(own)
        # slope deformations: 1 active, 2 dormant (or no entry), 3 stabilised
        sl = np.zeros((ny, nx), np.uint8)
        for codes, v in (([3], 3), ([2, 10], 2), ([1], 1)):
            m = ras(L["slide"][L["slide"].aktivita.isin(codes)]) == 1
            sl[m] = v
            pt = ras(L["slide_pt"][L["slide_pt"].aktivita.isin(codes)], touched=True) == 1
            if pt.any():        # small deformations kept as points: a disc of 25 m
                sl[nd.distance_transform_edt(~pt) * C <= 25] = v
        live = (sl == 1) | (sl == 2)
        dlive = nd.distance_transform_edt(~live) * C if live.any() else np.full((ny, nx), 1e6)
        nogo = (sl > 0) | (dlive <= TOE)
        st = ras(L["small"], touched=True) == 1
        if st.any():
            ds, (iy, ix) = nd.distance_transform_edt(~st, return_indices=True)
            ds *= C
            hand = z - z[iy, ix]
        else:
            ds, hand = np.full((ny, nx), 1e6), np.full((ny, nx), 1e6)
        cor = inu & (ds <= NEAR)
        fill = ras(L["fill"]) == 1
        f_map = cor & fill & (deg <= FLOOR_FILL_DEG)
        f_ter = cor & (hand <= FLOOR_HAND_M) & (deg <= FLOOR_HAND_DEG)
        floor = (f_map | f_ter) & ~nd.binary_dilation(void, iterations=8)
        built = lc == 50
        nearb = nd.distance_transform_edt(~built) * C <= HOUSE if built.any() else built
        src = ras(L["source"], touched=True) == 1
        nears = nd.distance_transform_edt(~src) * C <= SOURCE if src.any() else src
        z1, z2g, z2s, z3 = ras(L["opvz1"], touched=True) == 1, ras(L["opvz2g"]) == 1, ras(L["opvz2s"]) == 1, ras(L["opvz3"]) == 1
        z2 = z2g | z2s
        lay = {k: ras(L[k]) == 1 for k in ("park", "cpla", "reserve", "sac", "spa", "chopav", "spring_spa", "sheets", "zab_slide")}
        free = floor & ~nearb & (lc != 80)
        ok = free & ~nogo
        ok2 = ok & ~z1 & ~nears
        A = C * C / 1e4
        n = lambda m: float(np.count_nonzero(m)) * A          # noqa: E731 - area in ha
        slope_hi = inu & ~nogo & ~floor
        stu = inu & st
        r = dict(uid=u, unit=n(inu), slide_active=n(inu & (sl == 1)), slide_dormant=n(inu & (sl == 2)), slide_stable=n(inu & (sl == 3)),
                 nogo=n(inu & nogo), zab_slide=n(inu & lay["zab_slide"]), surveyed=n(inu & lay["sheets"]),
                 sus_known=n(inu & (su > 0)), sus_medium=n(inu & (su == 2)), sus_high=n(inu & (su == 3)), steep15=n(inu & (deg > 15)), steep8=n(inu & (deg > 8)),
                 corridor=n(cor), corridor_slide=n(cor & (sl > 0)), corridor_slide_live=n(cor & live), corridor_nogo=n(cor & nogo),
                 stream=n(stu), stream_touch=n(stu & (dlive <= 25)), stream_slide=n(stu & (sl > 0)),
                 floor=n(floor), floor_map=n(f_map), floor_slide=n(floor & (sl > 0)), floor_nogo=n(floor & nogo), floor_built=n(floor & (nearb | (lc == 80))),
                 floor_free=n(free), floor_stable=n(ok), floor_ok=n(ok2), floor_ok_map=n(ok2 & f_map),
                 floor_ok_25=n(free & (sl == 0) & (dlive > 25) & ~z1 & ~nears), floor_ok_100=n(free & (sl == 0) & (dlive > 100) & ~z1 & ~nears),
                 floor_opvz1=n(ok & z1), floor_opvz2=n(ok2 & z2), floor_source=n(ok & nears & ~z1), floor_reserve=n(ok2 & lay["reserve"]),
                 floor_sac=n(ok2 & lay["sac"]), floor_nature=n(ok2 & (lay["reserve"] | lay["sac"] | lay["park"])), floor_crop=n(ok2 & (lc == 40)),
                 floor_grass=n(ok2 & ((lc == 30) | (lc == 20) | (lc == 90))), floor_tree=n(ok2 & (lc == 10)),
                 slope_sus_high=n(slope_hi & (su == 3)), slope_sus_med=n(slope_hi & (su == 2)),
                 slope_high_or_15=n(slope_hi & ((su == 3) | (deg > 15))), slope_highmed_or_8=n(slope_hi & ((su >= 2) | (deg > 8))),
                 slope_high_or_8=n(slope_hi & ((su == 3) | (deg > 8))),
                 built=n(inu & built), built_nogo=n(inu & built & nogo), built_sus_high=n(inu & built & (su == 3) & ~nogo),
                 drained=n(inu & dr), drained_nogo=n(inu & dr & nogo), forest=n(inu & (lc == 10)), forest_nogo=n(inu & (lc == 10) & nogo),
                 crop=n(inu & (lc == 40)), crop_nogo=n(inu & (lc == 40) & nogo),
                 opvz1=n(inu & z1), opvz2=n(inu & z2 & ~z1), opvz2_ground=n(inu & z2g & ~z1), opvz3=n(inu & z3 & ~z1 & ~z2),
                 floor_opvz3=n(ok2 & z3 & ~z2), corridor_foot25=n(cor & ((sl > 0) | (dlive <= 25))), corridor_foot100=n(cor & ((sl > 0) | (dlive <= 100))),
                 **{k: n(inu & lay[k]) for k in ("park", "cpla", "reserve", "sac", "spa", "chopav", "spring_spa")},
                 protected_any=n(inu & (lay["park"] | lay["cpla"] | lay["reserve"] | lay["sac"] | lay["spa"])),
                 strict_any=n(inu & (lay["park"] | lay["reserve"] | lay["sac"])))
        for k, (nm, _) in OWNERS.items():
            r[f"own_{nm}"] = n(inu & (ow == k))
        r["own_any"] = n(inu & (ow > 0))
        r["floor_own_any"] = n(ok2 & (ow > 0))
        r["floor_own_state"] = n(ok2 & (ow > 0) & (ow <= 7))
        r["floor_own_public"] = n(ok2 & (ow > 0) & ((ow <= 7) | (ow == 9)))
        rows.append(r)
        g = gcode.get(geo.get(u))
        if g is not None:
            b = np.clip(deg, 0, 60).astype(int)
            hist[0, g] += np.bincount(b[inu & (sl > 0)], minlength=61)
            hist[1, g] += np.bincount(b[inu], minlength=61)
        if len(rows) % 250 == 0:
            print(len(rows), round(time.time() - t0), "s", flush=True)
    d = pd.DataFrame(rows)
    # objects per unit
    J = lambda g: gpd.sjoin(g[["geometry"]], U, predicate="within")          # noqa: E731
    for k, m in (("active", [1]), ("dormant", [2, 10]), ("stable", [3])):
        q = L["slide"][L["slide"].aktivita.isin(m)]
        c = J(q.set_geometry(q.representative_point())).groupby("uid").size()
        c = c.add(J(L["slide_pt"][L["slide_pt"].aktivita.isin(m)]).groupby("uid").size(), fill_value=0)
        d[f"n_slide_{k}"] = d.uid.map(c).fillna(0).astype(int)
    near = L["small"].geometry.buffer(NEAR).union_all() if only is None else None
    for k, q in (("source_well", L["source"][L["source"].typzdroj_p.str.startswith("studna", na=False)]),
                 ("source_spring", L["source"][~L["source"].typzdroj_p.str.startswith("studna", na=False)]), ("geofond_well", L["geofond"])):
        q = J(q)
        d[f"n_{k}"] = d.uid.map(q.groupby("uid").size()).fillna(0).astype(int)
        if near is not None:
            import shapely
            shapely.prepare(near)
            q = q[shapely.intersects(near, q.geometry.values)]
            d[f"n_{k}_near"] = d.uid.map(q.groupby("uid").size()).fillna(0).astype(int)
    if only is None:
        d.to_parquet(RAW / "counts.parquet")
        np.save(RAW / "slope_hist.npy", hist)
        (RAW / "slope_hist_groups.json").write_text(json.dumps(gcode, ensure_ascii=False))
    return d, hist, gcode


def parcels():
    """Number of land parcels whose definition point lies within 50 m of a small stream, for the plan catchments (RUIAN)."""
    import geopandas as gpd
    import pandas as pd
    f = pd.read_csv(ROOT / "data/results/tables/feasible_catchments.csv")
    f = f[(f.least_effort_pct <= 50) & (f.foreign_frac < 0.5)].sort_values("core", ascending=False)
    r = gpd.read_file(ROOT / "data/model/reaches.gpkg", engine="pyogrio", columns=["uid", "strahler"]).to_crs(5514)
    r = r[r.strahler <= 3]
    dest = RAW / "parcels.json"
    done = json.loads(dest.read_text()) if dest.exists() else {}
    s = _session()
    url = "https://ags.cuzk.gov.cz/arcgis/rest/services/RUIAN/MapServer/0/query"
    for u in f.uid:
        if str(u) in done:
            continue
        g = r[r.uid == u].geometry.buffer(50, quad_segs=2).union_all().simplify(5)
        rings = [[[round(x), round(y)] for x, y in ring.coords] for q in getattr(g, "geoms", [g]) for ring in (q.exterior, *q.interiors)]
        q = dict(f="json", where="1=1", returnCountOnly="true", geometryType="esriGeometryPolygon", inSR=5514,
                 spatialRel="esriSpatialRelIntersects", geometry=json.dumps(dict(rings=rings, spatialReference=dict(wkid=5514))))
        for k in range(5):
            try:
                c = s.post(url, data=q, timeout=90).json()
                done[str(u)] = [c["count"], round(g.area / 1e4, 2)]
                break
            except Exception as e:  # noqa: BLE001
                print(u, type(e).__name__, str(e)[:100], flush=True)
                time.sleep(3 + 3 * k)
        dest.write_text(json.dumps(done))
        time.sleep(0.5)
    print(len(done), "catchments", flush=True)


# ------------------------------------------------------------------------------------------------ rules and tables
PLAN_MM = 3.0                    # half effort of the plan: 6 mm x 0.5 over the unit (voda/model/feasible.py, MAXIMUM["ret"], scaled(0.5))
DEPTH_M = 0.5                    # pool depth of the plan (docs/METHODS.md, lever ret_*)
USABLE = dict(low=0.10, central=0.25, high=0.50)     # ASSUMPTION: share of the stable, unbuilt floor that can become pools
FREE_NOGO, FREE_SLOPE, AVOID_CORRIDOR = 1.0, 33.0, 33.0      # percent, see stability_class
SMALL = (1, 2)                   # Strahler orders whose dry days the project counts (voda/model/reachflow.py); the terrain work here uses 1-3
RATIO = 0.9                      # a catchment is "brought back" when this share of its extra dry days is undone (voda/model/feasible.py)


def _dry(name, re, km):
    import pandas as pd
    x = pd.read_parquet(ROOT / f"data/results/feasible/{name}_reaches.parquet").dry_base.reindex(re.index)
    return (x * re.length_m / 1e3).groupby(re.uid).sum() / km


def _names(layer, col, units, extra=None, top=4):
    """Names of the areas that overlap each unit by at least 1 ha, largest first."""
    import geopandas as gpd
    o = gpd.overlay(layer[[col, *(extra or []), "geometry"]], units, how="intersection", keep_geom_type=True)
    o["ha"] = o.area / 1e4
    o["nm"] = o[col].astype(str).str.strip() + ((" (" + o[extra[0]].astype(str) + ")") if extra else "")
    o = o.groupby(["uid", "nm"]).ha.sum().reset_index()
    o = o[o.ha >= 1].sort_values("ha", ascending=False)
    return o.groupby("uid").nm.apply(lambda v: "; ".join(v.head(top)))


def tables():
    import geopandas as gpd
    import pandas as pd
    OUT.mkdir(parents=True, exist_ok=True)
    d = pd.read_parquet(RAW / "counts.parquet").set_index("uid")
    u = pd.read_parquet(ROOT / "data/model/units.parquet").set_index("uid").reindex(d.index)
    f = pd.read_csv(ROOT / "data/results/tables/feasible_catchments.csv").set_index("uid")
    re = pd.read_parquet(ROOT / "data/model/reaches.parquet").set_index("rid")
    km3 = re[re.strahler <= 3].groupby("uid").length_m.sum() / 1e3
    re = re[re.strahler.isin(SMALL)]
    km = re.groupby("uid").length_m.sum() / 1e3
    pct = lambda a, b: (100 * a / b.where(b > 0)).round(2)                                   # noqa: E731
    t = pd.DataFrame(index=d.index)
    t["chp"], t["river"], t["subbasin"] = u.chp, u.river, u.subbasin
    t["area_km2"], t["foreign_frac"] = u.area_km2.round(3), u.foreign_frac.round(3)
    t["plan"], t["core"] = t.index.isin(f[f.least_effort_pct <= 50].index), t.index.isin(f[f.core].index)
    abroad = u.foreign_frac >= 0.5
    from scipy.spatial import cKDTree
    known = u.hgr_group.notna()              # units abroad without a rock group take that of the nearest unit, as the model does (basin.py)
    rock = u.hgr_group.copy()
    rock[~known] = u.hgr_group[known].values[cKDTree(u.loc[known, ["x", "y"]].values).query(u.loc[~known, ["x", "y"]].values)[1]]
    flysch = rock.isin(["Flyšové sedimenty", "Sedimenty tektonických bradel"])
    t["flysch"] = flysch
    t["small_streams_km"], t["streams_order1_3_km"] = km.reindex(t.index).round(2), km3.reindex(t.index).round(2)
    # 1 landslides
    for k in ("active", "dormant", "stable"):
        t[f"slides_{k}_n"] = d[f"n_slide_{k}"]
        t[f"slides_{k}_ha"] = d[f"slide_{k}"].round(2)
    sl = d.slide_active + d.slide_dormant + d.slide_stable
    t["slides_pct"], t["nogo_pct"] = pct(sl, d.unit), pct(d.nogo, d.unit)
    t["survey_pct"] = pct(d.surveyed, d.unit)
    t["suscept_high_pct"], t["suscept_medium_pct"] = pct(d.sus_high, d.unit), pct(d.sus_medium, d.unit)
    valley_only = d.slope_high_or_8.where(flysch, d.slope_high_or_15)
    t["slope_valley_only_pct"] = pct(valley_only, d.unit)
    t["corridor_in_slide_pct"], t["corridor_at_slide_pct"] = pct(d.corridor_slide, d.corridor), pct(d.corridor_nogo, d.corridor)
    t["stream_at_live_slide_pct"] = pct(d.stream_touch, d.stream)
    t["floor_ha"], t["floor_mapped_ha"] = d.floor.round(2), d.floor_map.round(2)
    t["floor_in_slide_pct"], t["floor_at_slide_pct"] = pct(d.floor_slide, d.floor), pct(d.floor_nogo, d.floor)
    t["floor_built_pct"], t["floor_ok_ha"] = pct(d.floor_built, d.floor), d.floor_ok.round(2)
    cls = np.where(t.corridor_at_slide_pct.fillna(0) >= AVOID_CORRIDOR, "avoid",
                   np.where((t.nogo_pct < FREE_NOGO) & (t.slope_valley_only_pct < FREE_SLOPE), "free", "valley floor only"))
    t["stability_class"] = pd.Series(cls, t.index)
    small = d.unit < 1
    t.loc[small, "stability_class"] = np.nan
    slide_cols = [c for c in t if c.startswith(("slides_", "nogo", "suscept", "corridor_", "stream_at", "floor_in_", "floor_at_"))]
    t[slide_cols] = t[slide_cols].astype(float)
    t.loc[abroad, slide_cols] = np.nan                    # the registers end at the Czech border
    # retention: planned, and what the stable valley floor can take
    need = u.area_km2 * 1e3 * PLAN_MM
    t["planned_m3"] = need.round(0)
    for k, v in USABLE.items():
        t[f"floor_place_{k}_m3"] = np.minimum(need, d.floor_ok * 1e4 * DEPTH_M * v).round(0)
    t["floor_needed_pct"] = (100 * need / (d.floor_ok.where(d.floor_ok > 0) * 1e4 * DEPTH_M)).round(1)
    # 2 water sources
    t["water_zone1_pct"], t["water_zone2_pct"], t["water_zone3_pct"] = pct(d.opvz1, d.unit), pct(d.opvz2, d.unit), pct(d.opvz3, d.unit)
    t["water_zone2_groundwater_pct"] = pct(d.opvz2_ground, d.unit)
    t["floor_ok_in_zone2_pct"] = pct(d.floor_opvz2, d.floor_ok)
    t["spa_water_zone_pct"], t["chopav_pct"] = pct(d.spring_spa, d.unit), pct(d.chopav, d.unit)
    for a, b in (("wells_mapped", "source_well"), ("springs_mapped", "source_spring"), ("wells_geofond", "geofond_well")):
        t[f"{a}_n"], t[f"{a}_near_n"] = d[f"n_{b}"], d[f"n_{b}_near"]
    dens = (t.wells_mapped_near_n + t.springs_mapped_near_n) / t.streams_order1_3_km
    t["sources_near_per_km"] = dens.round(2)
    role = pd.Series("no mapped source affected", t.index)
    role[dens >= 0.5] = "watch wells near streams"
    help_ = t.water_zone1_pct.fillna(0) + t.water_zone2_pct.fillna(0) >= 10
    role[help_] = "recharge helps a public source; consent of the water authority"
    role[help_ & (dens >= 0.5)] = "recharge helps a public source; watch wells near streams"
    role[abroad] = np.nan
    t["water_source_role"] = role
    # 3 protected nature
    for a, b in (("national_park", "park"), ("landscape_area", "cpla"), ("reserve", "reserve"), ("natura_site", "sac"), ("natura_bird", "spa"),
                 ("protected_any", "protected_any"), ("protected_strict", "strict_any")):
        t[f"{a}_pct"] = pct(d[b], d.unit)
    t["floor_ok_strict_pct"] = pct(d.floor_nature, d.floor_ok)
    # 4 owners of forest
    st = sum(d[f"own_{k}"] for k in ("state_lcr", "state_army", "state_nat_park", "state_region", "state_other", "state_nature", "state_former"))
    t["forest_registered_pct"] = pct(d.own_any, d.unit)
    t["forest_state_pct"], t["forest_municipal_pct"] = pct(st, d.own_any), pct(d.own_municipal, d.own_any)
    t["forest_church_pct"], t["forest_private_pct"] = pct(d.own_church, d.own_any), pct(d.own_private_persons, d.own_any)
    t["floor_ok_forest_state_pct"], t["floor_ok_forest_public_pct"] = pct(d.floor_own_state, d.floor_ok), pct(d.floor_own_public, d.floor_ok)
    t["floor_ok_arable_pct"], t["floor_ok_grass_pct"], t["floor_ok_trees_pct"] = (pct(d[f"floor_{k}"], d.floor_ok) for k in ("crop", "grass", "tree"))
    pa = json.loads((RAW / "parcels.json").read_text()) if (RAW / "parcels.json").exists() else {}
    pa = pd.DataFrame({int(k): v for k, v in pa.items()}, index=["n", "ha"]).T
    if len(pa):
        t["parcels_per_ha_at_streams"] = (pa.n / pa.ha).round(1).reindex(t.index)
    # effects of the other measures on slides
    t["sealed_at_slide_pct"], t["drained_at_slide_pct"], t["forest_at_slide_pct"] = pct(d.built_nogo, d.built), pct(d.drained_nogo, d.drained), pct(d.forest_nogo, d.forest)
    t["sealed_on_suscept_high_pct"] = pct(d.built_sus_high, d.built)
    na = [c for c in t if c.startswith(("water_zone", "floor_ok_in_zone", "spa_water", "chopav", "wells_", "springs_", "sources_", "national", "landscape",
                                        "reserve", "natura", "protected", "floor_ok_strict", "forest_", "floor_ok_forest", "survey", "sealed", "drained"))]
    t[na] = t[na].astype(float)
    t.loc[abroad, na] = np.nan

    # verdict for the plan catchments
    p = t[t.plan].copy()
    f = f.reindex(p.index)
    free = p.stability_class == "free"
    for k in USABLE:
        p[f"place_{k}_m3"] = p.planned_m3.where(free, p[f"floor_place_{k}_m3"])      # on free ground dry basins and swales may also lie on slopes
    avoid = p.stability_class == "avoid"
    for k in USABLE:
        p.loc[avoid & ~abroad.reindex(p.index), f"place_{k}_m3"] = 0.0
    p["retention_factor"] = (p.place_central_m3 / p.planned_m3).clip(upper=1).round(2)
    # days without flow if retention is cut to the factor: effect of retention alone, between the runs with 2 and 6 mm
    dry = {n: _dry(n, re, km) for n in ("ref60", "today", "only_ret", "onlymax_ret", "maximum50_central", "maximum50_low", "maximum50_nopump")}
    e2, e6 = dry["today"] - dry["only_ret"], dry["today"] - dry["onlymax_ret"]
    e3 = (e2 + (e6 - e2) * (PLAN_MM - 2) / 4).clip(lower=0).reindex(p.index)
    lost = (1 - p.retention_factor) * e3
    goal = (dry["today"] - RATIO * (dry["today"] - dry["ref60"])).reindex(p.index)
    p["dry_days_1960s"], p["dry_days_today"] = dry["ref60"].reindex(p.index).round(1), dry["today"].reindex(p.index).round(1)
    p["dry_days_plan"] = dry["maximum50_central"].reindex(p.index).round(1)
    p["dry_days_limited"] = (dry["maximum50_central"].reindex(p.index) + lost).round(1)
    p["still_back"] = dry["maximum50_central"].reindex(p.index) + lost <= goal + 1e-6
    robust = (dry["maximum50_low"].reindex(p.index) + 0.5 * lost <= goal + 1e-6) & (dry["maximum50_nopump"].reindex(p.index) + lost <= goal + 1e-6)
    p["still_core"] = p.core & p.still_back & robust
    ab = abroad.reindex(p.index)
    water = (p.water_zone1_pct.fillna(0) + p.water_zone2_pct.fillna(0) >= 25)
    nature = p.floor_ok_strict_pct.fillna(0) >= 25
    v = pd.Series("go", p.index)
    v[(p.stability_class == "valley floor only") | water | nature | (p.retention_factor < 1)] = "go with limits"
    v[avoid | (p.retention_factor < 0.5)] = "drop"
    v[ab] = "not assessed (abroad)"
    p["verdict"] = v
    p["core_revised"] = p.still_core & v.isin(["go", "go with limits"])

    def why(r):
        if r.verdict.startswith("not"):
            return "no Czech slide, water-source or nature registers there; " + r.stability_class + " by rock and slope"
        o = []
        if r.stability_class == "avoid":
            o.append(f"{r.corridor_at_slide_pct:.0f} % of the ground along small streams lies in or within {TOE} m of slides")
        elif r.retention_factor < 0.5:
            o.append(f"stable valley floor takes only {100 * r.retention_factor:.0f} % of the planned retention")
        else:
            if r.stability_class == "valley floor only":
                o.append("valley floors only")
            if r.retention_factor < 1:
                o.append(f"retention cut to {100 * r.retention_factor:.0f} %")
        if water.loc[r.name]:
            o.append("drinking-water protection zone (stage 1-2): consent of the water authority")
        if nature.loc[r.name]:
            o.append("reserve or Natura 2000 on the valley floor: consent of nature protection")
        return "; ".join(o) if o else "no limit found"
    p["reason"] = p.apply(why, axis=1)
    p["slope_data"] = np.where(ab, "none (abroad)", np.where(p.survey_pct >= 50, "surveyed at 1:10 000", "register only, not surveyed in full"))
    U = gpd.read_file(ROOT / "data/model/units.gpkg", engine="pyogrio", columns=["uid"])
    U = U[U.uid.isin(p.index)]
    L = _load()
    nat = pd.concat([L["park"].assign(k="NP"), L["cpla"].assign(k="CHKO"), L["reserve"].assign(k=L["reserve"].kategchu_k), L["sac"].assign(k="EVL"), L["spa"].assign(k="PO")])
    p["nature_names"] = _names(nat, "nazev", U, ["k"], top=6)
    D = ROOT / "data/raw/dibavod/dib_C10_OPVZ"
    o1 = gpd.read_file(D / "OPVZ.shp", engine="pyogrio", columns=["NAZEV_AKCE", "STUPEN", "VZ_KAT"]).to_crs(3035).rename(columns={"NAZEV_AKCE": "nm"})
    o2 = gpd.read_file(D / "OPVN.shp", engine="pyogrio", columns=["NAZEV", "STUPEN"]).to_crs(3035).rename(columns={"NAZEV": "nm"}).assign(VZ_KAT="povrchový zdroj")
    wz = pd.concat([o1, o2])
    import shapely
    wz["geometry"] = shapely.make_valid(shapely.force_2d(wz.geometry.values))
    wz["kind"] = np.where(wz.VZ_KAT.str.startswith("podzem", na=False), "groundwater", "reservoir or river") + pd.Series(", stage ", wz.index) + wz.STUPEN.astype(str)
    p["water_zone_names"] = _names(wz, "nm", U, ["kind"])

    # 5 totals
    rows = []
    groups = {"basin": t.index == t.index, "basin, Czech part": ~abroad, "Czech flysch": ~abroad & flysch, "plan 306": t.plan, "plan 306, Czech part": t.plan & ~abroad,
              "core 108": t.core, "core 108, Czech part": t.core & ~abroad}
    for g, m in groups.items():
        m = np.asarray(m)
        x, y, c = d[m], t[m], ~abroad[m]
        xc = x[c]
        S = lambda k: float(xc[k].sum())                                              # noqa: E731
        area = S("unit")
        r = dict(units=int(m.sum()), area_km2=u.area_km2[m].sum(), small_streams_km=y.small_streams_km.sum())
        r |= {f"slides_{k}_n": S(f"n_slide_{k}") for k in ("active", "dormant", "stable")}
        r |= {f"slides_{k}_km2": S(f"slide_{k}") / 100 for k in ("active", "dormant", "stable")}
        r |= dict(slides_pct=100 * (S("slide_active") + S("slide_dormant") + S("slide_stable")) / area, nogo_pct=100 * S("nogo") / area,
                  surveyed_pct=100 * S("surveyed") / area, suscept_high_pct=100 * S("sus_high") / area,
                  corridor_in_slide_pct=100 * S("corridor_slide") / S("corridor"), corridor_at_slide_pct=100 * S("corridor_nogo") / S("corridor"),
                  corridor_at_slide_foot25_pct=100 * S("corridor_foot25") / S("corridor"), corridor_at_slide_foot100_pct=100 * S("corridor_foot100") / S("corridor"),
                  stream_at_live_slide_pct=100 * S("stream_touch") / S("stream"), floor_km2=S("floor") / 100, floor_in_slide_pct=100 * S("floor_slide") / S("floor"),
                  floor_at_slide_pct=100 * S("floor_nogo") / S("floor"), floor_built_pct=100 * S("floor_built") / S("floor"), floor_ok_km2=S("floor_ok") / 100)
        for k in ("free", "valley floor only", "avoid"):
            r["class_" + k.replace(" ", "_") + "_n"] = int((y.stability_class[c] == k).sum())
            r["class_" + k.replace(" ", "_") + "_km2"] = float(y.area_km2[c][y.stability_class[c] == k].sum())
        r |= dict(planned_mil_m3=y.planned_m3.sum() / 1e6, planned_czech_mil_m3=y.planned_m3[c].sum() / 1e6)
        r |= {f"floor_place_{k}_mil_m3": y[f"floor_place_{k}_m3"][c].sum() / 1e6 for k in USABLE}
        cap = lambda col, share: float(np.minimum(y.planned_m3[c], xc[col] * 1e4 * DEPTH_M * share).sum() / 1e6)       # noqa: E731
        r |= dict(floor_place_central_mapped_floor_only=cap("floor_ok_map", 0.25), floor_place_central_foot_25m=cap("floor_ok_25", 0.25), floor_place_central_foot_100m=cap("floor_ok_100", 0.25))
        r |= dict(water_zone1_pct=100 * S("opvz1") / area, water_zone2_pct=100 * S("opvz2") / area, water_zone2_groundwater_pct=100 * S("opvz2_ground") / area, water_zone3_pct=100 * S("opvz3") / area, floor_ok_in_zone2_pct=100 * S("floor_opvz2") / S("floor_ok"), floor_lost_zone1_ha=S("floor_opvz1"),
                  chopav_pct=100 * S("chopav") / area, wells_mapped_n=S("n_source_well"), wells_mapped_near_n=S("n_source_well_near"), springs_mapped_n=S("n_source_spring"),
                  springs_mapped_near_n=S("n_source_spring_near"), wells_geofond_n=S("n_geofond_well"), wells_geofond_near_n=S("n_geofond_well_near"))
        r |= {f"{a}_pct": 100 * S(b) / area for a, b in (("national_park", "park"), ("landscape_area", "cpla"), ("reserve", "reserve"), ("natura_site", "sac"), ("natura_bird", "spa"), ("protected_any", "protected_any"), ("protected_strict", "strict_any"))}
        r |= dict(floor_ok_strict_pct=100 * S("floor_nature") / S("floor_ok"))
        r |= {f"forest_{k}_pct": 100 * S(f"own_{k}") / S("own_any") for k in ("state_lcr", "state_army", "municipal", "church", "private_persons", "cooperatives", "legal_persons")}
        r |= dict(forest_registered_km2=S("own_any") / 100, forest_state_pct=100 * float(st[m][c].sum()) / S("own_any"), floor_ok_forest_state_pct=100 * S("floor_own_state") / S("floor_ok"),
                  floor_ok_forest_public_pct=100 * S("floor_own_public") / S("floor_ok"), floor_ok_forest_any_pct=100 * S("floor_own_any") / S("floor_ok"),
                  floor_ok_arable_pct=100 * S("floor_crop") / S("floor_ok"), floor_ok_grass_pct=100 * S("floor_grass") / S("floor_ok"), floor_ok_trees_pct=100 * S("floor_tree") / S("floor_ok"))
        r |= dict(sealed_at_slide_pct=100 * S("built_nogo") / S("built"), sealed_on_suscept_high_pct=100 * S("built_sus_high") / S("built"), drained_km2=S("drained") / 100,
                  drained_at_slide_pct=100 * S("drained_nogo") / S("drained"), forest_at_slide_pct=100 * S("forest_nogo") / S("forest"))
        rows.append(pd.Series(r, name=g))
    tot = pd.concat(rows, axis=1).round(2)
    tot.rename_axis("quantity").to_csv(OUT / "totals.csv")
    w = []
    for g, m in (("plan 306", p.plan), ("core 108", p.core)):
        for k, x in p[m].groupby("verdict"):
            w.append(dict(group=g, verdict=k, catchments=len(x), area_km2=x.area_km2.sum(), small_streams_km=x.small_streams_km.sum(), planned_mil_m3=x.planned_m3.sum() / 1e6,
                          **{f"place_{q}_mil_m3": x[f"place_{q}_m3"].sum() / 1e6 for q in USABLE}, still_back_n=int(x.still_back.sum()), still_core_n=int(x.still_core.sum()),
                          core_revised_n=int(x.core_revised.sum()), core_revised_km=x.small_streams_km[x.core_revised].sum(), flysch_n=int(x.flysch.sum())))
    pd.DataFrame(w).round(2).to_csv(OUT / "verdict_totals.csv", index=False)
    # how the verdict depends on our own thresholds, Czech plan catchments
    q, x = p[~ab], d.reindex(p.index)[~ab]
    base = dict(usable_share=0.25, avoid_corridor_pct=AVOID_CORRIDOR, foot_m=TOE, floor="map or terrain")
    sens = []
    for ch in ({}, dict(usable_share=0.10), dict(usable_share=0.50), dict(avoid_corridor_pct=25.0), dict(avoid_corridor_pct=50.0), dict(foot_m=25), dict(foot_m=100), dict(floor="map only")):
        c = base | ch
        fl = x.floor_ok_map if c["floor"] == "map only" else x[{25: "floor_ok_25", 50: "floor_ok", 100: "floor_ok_100"}[c["foot_m"]]]
        cor = 100 * x[{25: "corridor_foot25", 50: "corridor_nogo", 100: "corridor_foot100"}[c["foot_m"]]] / x.corridor.where(x.corridor > 0)
        av = cor.fillna(0) >= c["avoid_corridor_pct"]
        k = np.minimum(1, fl * 1e4 * DEPTH_M * c["usable_share"] / q.planned_m3).where(q.stability_class != "free", 1.0)
        out_ = av | (k < 0.5)
        for g, m in (("plan 306, Czech part", q.core | True), ("core 108, Czech part", q.core)):
            sens.append(dict(changed=", ".join(f"{a}={b}" for a, b in ch.items()) or "none (as used)", group=g, catchments=int(m.sum()), avoid=int((av & m).sum()), dropped=int((out_ & m).sum()),
                             kept=int((~out_ & m).sum()), retention_cut=int((~out_ & (k < 1) & m).sum()), placed_mil_m3=round(float((q.planned_m3 * k)[~out_ & m].sum()) / 1e6, 2)))
    pd.DataFrame(sens).to_csv(OUT / "verdict_sensitivity.csv", index=False)
    h = np.load(RAW / "slope_hist.npy")
    gc = json.loads((RAW / "slope_hist_groups.json").read_text())
    en = {"Horniny": "crystalline and culm", "Sedimenty paleo": "flysch", "Sedimenty permo": "permo-carboniferous", "Sedimenty svrch": "cretaceous", "Terci": "neogene basins"}
    b = [0, 2, 4, 6, 8, 10, 12, 15, 20, 25, 61]
    pd.DataFrame([dict(rock=next(e for q, e in en.items() if k.startswith(q)), slope_from_deg=lo, slope_to_deg=hi if hi < 61 else 90, ground_km2=h[1, i][lo:hi].sum() / 1e4, slides_km2=h[0, i][lo:hi].sum() / 1e4,
                       slides_pct_of_ground=100 * h[0, i][lo:hi].sum() / max(h[1, i][lo:hi].sum(), 1)) for k, i in gc.items() for lo, hi in zip(b[:-1], b[1:])]).round(2).to_csv(OUT / "slides_by_slope.csv", index=False)
    t.reset_index().to_csv(OUT / "constraints_units.csv", index=False)
    lead = ["chp", "river", "area_km2", "small_streams_km", "foreign_frac", "flysch", "core", "verdict", "reason", "core_revised", "stability_class", "retention_factor", "planned_m3",
            "place_low_m3", "place_central_m3", "place_high_m3", "dry_days_1960s", "dry_days_today", "dry_days_plan", "dry_days_limited", "still_back", "still_core",
            "slides_pct", "nogo_pct", "slope_data", "suscept_high_pct", "corridor_at_slide_pct", "floor_ok_ha", "floor_needed_pct", "water_zone1_pct", "water_zone2_pct", "water_zone2_groundwater_pct", "water_zone3_pct", "wells_mapped_near_n",
            "springs_mapped_near_n", "water_source_role", "chopav_pct", "protected_any_pct", "protected_strict_pct", "floor_ok_strict_pct", "forest_state_pct", "floor_ok_forest_public_pct",
            "parcels_per_ha_at_streams", "nature_names", "water_zone_names"]
    order = {"go": 0, "go with limits": 1, "drop": 2, "not assessed (abroad)": 3}
    p = p.assign(_o=p.verdict.map(order)).sort_values(["core", "_o", "small_streams_km"], ascending=[False, True, False])
    p[lead].reset_index().to_csv(OUT / "plan_catchments_verdict.csv", index=False)
    print(tot.to_string())
    print(pd.DataFrame(w).round(2).to_string())


def _box(*b):
    from shapely.geometry import box
    return box(*b)


if __name__ == "__main__":
    a = sys.argv[1:]
    {"download": lambda: download(a[1:]), "grids": grids, "counts": counts, "parcels": parcels, "tables": tables}[a[0]]()
