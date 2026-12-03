"""Czech hydrography and land-drainage vector data.

Usage:  python -m voda.download.dibavod [group ...]
Groups: dibavod heis drainage osm   (default: all)

dibavod  - VÚV TGM DIBAVOD shapefile zips (A, B, C, E, G, I series; flood D series
           skipped) from https://www.dibavod.cz/27/struktura-dibavod.html, plus the
           per-layer description pages (attribute definitions) as HTML.
heis     - HEIS VÚV datasets that are offered for download (water bodies,
           groundwater bodies, CHOPAV, updated DIBAVOD stream network 2021, ...).
drainage - agricultural drainage (MZe/ZVHS "meliorace"): HEIS has no download;
           tries the MZe/eAGRI and VÚMOP endpoints and records what happened.
osm      - OSM waterways / water polygons for the AT+SK part of the basin bbox
           (Overpass API, fallback Geofabrik shapefile extracts).

Raw files go to data/raw/{dibavod,heis,drainage,osm}/; zips are unpacked next to
themselves into a directory of the same stem. Re-running skips existing files.
Downloaded content is treated as data only (zip members are path-checked).
"""
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

from ._http import fetch, fetch_many, get

ROOT = Path(__file__).resolve().parents[2] / "data" / "raw"
BBOX = (14.7, 48.2, 18.7, 50.4)  # lon_min, lat_min, lon_max, lat_max (WGS84)

DIB = "https://www.dibavod.cz"
DIB_INDEX = f"{DIB}/27/struktura-dibavod.html"
DIB_SKIP = re.compile(r"dib_D\d")  # flood zones: not needed

HEIS = "https://heis.vuv.cz/data/webmap/datovesady"
HEIS_FILES = {
    # stream network (DIBAVOD as maintained in HEIS, 7.4.2021)
    "toky/TOK.zip": f"{HEIS}/HEIS/Toky/Download/TOK.zip",
    "toky/U_TOKH.zip": f"{HEIS}/HEIS/Toky/Download/U_TOKH.zip",
    "toky/U_TOKJ.zip": f"{HEIS}/HEIS/Toky/Download/U_TOKJ.zip",
    "toky/MD_HEIS_Toky.xml": f"{HEIS}/HEIS/Toky/Metadata/MD_HEIS$Toky.xml",
    "toky/E_HEIS_TokyVyzn.zip": f"{HEIS}/HEIS/TokyVyzn/E_HEIS$TokyVyzn.zip",
    # surface water bodies
    "utvary_pov/ISVS_UtvaryPOV.zip": f"{HEIS}/isvs/utvarypov/ISVS$UtvaryPOV.zip",
    "utvary_pov/E_HEIS_UPOV_HLGPCR_P3.zip": f"{HEIS}/heis/utvarypov$plan3/E_HEIS$UPOV_HLGPCR_P3.zip",
    "utvary_pov/E_ISVS_UPOV_STAV.zip": f"{HEIS}/isvs/utvarypovstav/E_ISVS$UPOV_STAV.zip",
    # groundwater bodies
    "utvary_pzv/E_ISVS_UTV_PZV.zip": f"{HEIS}/isvs/utvarypzv/E_ISVS$UTV_PZV.zip",
    "utvary_pzv/E_ISVS_UPZV_SV.zip": f"{HEIS}/isvs/UtvaryPZV/E_ISVS$UPZV_SV.zip",
    "utvary_pzv/E_ISVS_UPZV_ZA.zip": f"{HEIS}/isvs/UtvaryPZV/E_ISVS$UPZV_ZA.zip",
    "utvary_pzv/E_ISVS_UPZV_HL.zip": f"{HEIS}/isvs/UtvaryPZV/E_ISVS$UPZV_HL.zip",
    "utvary_pzv/UtvaryPZVjedn.zip": f"{HEIS}/db/UtvaryPZVJedn/UtvaryPZVjedn.zip",
    "utvary_pzv/E_ISVS_UtvaryPZVStav.zip": f"{HEIS}/isvs/utvarypzvstav/E_ISVS$UtvaryPZVStav.zip",
    # protected areas for water accumulation
    "chopav/E_ISVS_CHOPAV.zip": f"{HEIS}/isvs/chopav/E_ISVS$CHOPAV.zip",
    # reservoirs and their catchments, gauging-station catchments
    "nadrze/E_HEIS_NadrzeISVS.zip": f"{HEIS}/HEIS/NadrzeISVS/E_HEIS$NadrzeISVS.zip",
    "nadrze/MD_HEIS_NadrzeISVS.xml": f"{HEIS}/HEIS/NadrzeISVS/MD_HEIS$NadrzeISVS.xml",
    # E_HEIS$Nadrze.zip ("Významné vodní nádrže") is linked but returns 404 (2026-12-03)
    "nadrze/MD_HEIS_Nadrze.xml": f"{HEIS}/HEIS/Nadrze/MD_HEIS$Nadrze.xml",
    "nadrze/E_HEIS_NA_HLGPX.zip": f"{HEIS}/HEIS/NadrzePovodi/E_HEIS$NA_HLGPX.zip",
    "povodi/E_HEIS_HYSTA_HLGPX.zip": f"{HEIS}/HEIS/MonitPOVMnozstviPovodi/E_HEIS$HYSTA_HLGPX.zip",
    "povodi/E_HEIS_Povodi.zip": f"{HEIS}/HEIS/Povodi/E_HEIS$Povodi.zip",
    # land cover per 4th-order catchment (tables)
    "povodi/E_HEIS_HLGPSRUzemi.zip": f"{HEIS}/HEIS/HydrologPovodi/E_HEIS$HLGPSRUzemi.zip",
    "povodi/E_HEIS_HLGPSRXUzemi.zip": f"{HEIS}/HEIS/HydrologPovodi/E_HEIS$HLGPSRXUzemi.zip",
    # documentation
    "doc/DOK_HEIS_HEISVUVKatalogDatASluzeb.pdf": f"{HEIS}/HEIS/DOK_HEIS$HEISVUVKatalogDatASluzeb.pdf",
    "doc/DOK_ISVS_KatalogEvidenciVUV.pdf": f"{HEIS}/DOK_ISVS$KatalogEvidenciVUV.pdf",
}
# info pages kept as provenance for datasets that are NOT downloadable
HEIS_PAGES = {
    "doc/OdvodZemPud_info.html": f"{HEIS}/HEIS/OdvodZemPud/HTML_HEIS$OdvodZemPud$info.asp",
    "doc/OdberyPOV_info.html": f"{HEIS}/HEIS/OdberyPOV/HTML_zdroj$OdberyPOV$info.asp",
    "doc/OdberyPZV_info.html": f"{HEIS}/HEIS/OdberyPZV/HTML_zdroj$OdberyPZV$info.asp",
    "doc/VypousteniPOV_info.html": f"{HEIS}/HEIS/VypousteniPOV/HTML_zdroj$VypousteniPOV$info.asp",
    "doc/HydroGeologRajony_info.html": f"{HEIS}/HEIS/HydroGeologRajony/HTML_HEIS$HydroGeologRajony$info.asp",
    "doc/ObjektyNaTocich_info.html": f"{HEIS}/HEIS/ObjektyNaTocich/HTML_HEIS$ObjektyNaTocich$info.asp",
    "doc/Toky_stazeni.html": f"{HEIS}/HEIS/Toky/HTML_HEIS$Toky$stazeni.asp",
}

DRAINAGE_CANDIDATES = [
    "https://eagri.cz/public/web/mze/farmar/LPIS/data-melioraci",
    "https://eagri.cz/public/portal/mze/farmar/LPIS/data-melioraci",
    "https://mze.gov.cz/public/portal/mze/farmar/LPIS/data-melioraci",
    "https://meliorace.vumop.cz/?core=app",
    "https://www.vumop.cz/",
]

OVERPASS = "https://overpass-api.de/api/interpreter"
GEOFABRIK = {
    "austria-latest-free.shp.zip": "https://download.geofabrik.de/europe/austria-latest-free.shp.zip",
    "slovakia-latest-free.shp.zip": "https://download.geofabrik.de/europe/slovakia-latest-free.shp.zip",
}


# ---------------------------------------------------------------- helpers
def unzip(zp: Path) -> Path | None:
    """Extract zp into zp.with_suffix('') unless already done. Rejects unsafe members."""
    out = zp.with_suffix("")
    if (out / ".unzipped").exists():
        return out
    try:
        with zipfile.ZipFile(zp) as z:
            out.mkdir(exist_ok=True)
            base = out.resolve()
            for m in z.infolist():
                name = m.filename.replace("\\", "/")
                tgt = (out / name).resolve()
                if not str(tgt).startswith(str(base)):
                    print("unsafe zip member skipped:", m.filename, file=sys.stderr)
                    continue
                if m.is_dir():
                    tgt.mkdir(parents=True, exist_ok=True)
                    continue
                tgt.parent.mkdir(parents=True, exist_ok=True)
                with z.open(m) as src, open(tgt, "wb") as dst:
                    while chunk := src.read(1 << 20):
                        dst.write(chunk)
        (out / ".unzipped").touch()
        # nested zips (some providers zip per-layer zips)
        for inner in out.rglob("*.zip"):
            unzip(inner)
        return out
    except zipfile.BadZipFile:
        print("bad zip:", zp, file=sys.stderr)
        return None


def _save_text(url: str, dest: Path, encoding: str | None = None) -> str:
    if dest.exists():
        return "skip"
    r = get(url)
    if r.status_code != 200:
        return f"fail:{r.status_code}"
    if encoding:
        r.encoding = encoding
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(r.text, encoding="utf-8")
    return "ok"


# ---------------------------------------------------------------- groups
def dibavod():
    out = ROOT / "dibavod"
    out.mkdir(parents=True, exist_ok=True)
    idx = out / "doc" / "struktura-dibavod.html"
    _save_text(DIB_INDEX, idx)
    html = idx.read_text(encoding="utf-8")
    zips = sorted(set(re.findall(r'href="(/data/download/[^"]+\.zip)"', html)))
    jobs = [(DIB + z, out / Path(z).name) for z in zips if not DIB_SKIP.search(z)]
    jobs.append((f"{DIB}/data/aktualnost_dat_dibavod.pdf", out / "doc" / "aktualnost_dat_dibavod.pdf"))
    fetch_many(jobs, workers=6, label="dibavod")
    # per-object description pages (attribute definitions)
    for pid in sorted(set(re.findall(r'href="/27/(id_dib-\d+)\.html"', html))):
        _save_text(f"{DIB}/27/{pid}.html", out / "doc" / f"{pid}.html")
    for zp in sorted(out.glob("*.zip")):
        unzip(zp)


def heis():
    out = ROOT / "heis"
    jobs = [(u, out / rel) for rel, u in HEIS_FILES.items()]
    fetch_many(jobs, workers=4, label="heis")
    for rel, u in HEIS_PAGES.items():
        st = _save_text(u, out / rel, encoding="cp1250")
        if st.startswith("fail"):
            print("heis page", st, u, file=sys.stderr)
    for zp in sorted(out.rglob("*.zip")):
        if zp.parent.name.endswith(zp.stem):  # nested zip already handled
            continue
        unzip(zp)


def drainage():
    """MZe/ZVHS drainage polygons. Records reachability of the known sources."""
    out = ROOT / "drainage"
    out.mkdir(parents=True, exist_ok=True)
    log = {}
    for u in DRAINAGE_CANDIDATES:
        try:
            r = get(u, timeout=60, retries=1)
            log[u] = r.status_code
            if r.status_code == 200:
                name = re.sub(r"[^A-Za-z0-9]+", "_", u.split("//", 1)[1])[:80] + ".html"
                (out / name).write_text(r.text, encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            log[u] = f"error: {str(e)[:200]}"
    (out / "access_log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
    for k, v in log.items():
        print("drainage", v, k)
    # DIBAVOD A04 (ZVM 1:50 000 drainage canals = HOZ lines) is fetched by `dibavod`.


def osm():
    out = ROOT / "osm"
    out.mkdir(parents=True, exist_ok=True)
    gpkg = out / "osm_water_at_sk_bbox.gpkg"
    if gpkg.exists():
        print("osm: skip", gpkg)
        return
    s, w, n, e = BBOX[1], BBOX[0], BBOX[3], BBOX[2]
    q = f"""[out:json][timeout:900][maxsize:2000000000];
(area["ISO3166-1"="AT"][admin_level=2];area["ISO3166-1"="SK"][admin_level=2];)->.a;
(way["waterway"](area.a)({s},{w},{n},{e});
 way["natural"="water"](area.a)({s},{w},{n},{e});
 relation["natural"="water"](area.a)({s},{w},{n},{e}););
out geom;"""
    try:
        import requests  # noqa: F401
        from ._http import session
        r = session().post(OVERPASS, data={"data": q}, timeout=1200)
        r.raise_for_status()
        raw = out / "overpass_water_at_sk_bbox.json"
        raw.write_bytes(r.content)
        _overpass_to_gpkg(raw, gpkg)
        return
    except Exception as ex:  # noqa: BLE001
        print("overpass failed:", str(ex)[:300], file=sys.stderr)
    for name, u in GEOFABRIK.items():
        st = fetch(u, out / name)
        print("geofabrik", st, u)
        if st in ("ok", "skip"):
            unzip(out / name)


def _overpass_to_gpkg(raw: Path, gpkg: Path):
    import geopandas as gpd
    from shapely.geometry import LineString, Polygon

    data = json.loads(raw.read_text())
    lines, polys = [], []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        if el["type"] == "way" and "geometry" in el:
            xy = [(p["lon"], p["lat"]) for p in el["geometry"]]
            rec = {"osm_id": el["id"], "waterway": tags.get("waterway"), "natural": tags.get("natural"),
                   "water": tags.get("water"), "name": tags.get("name"), "intermittent": tags.get("intermittent"),
                   "tags": json.dumps(tags, ensure_ascii=False)}
            if tags.get("natural") == "water" and len(xy) >= 4 and xy[0] == xy[-1]:
                polys.append({**rec, "geometry": Polygon(xy)})
            elif "waterway" in tags and len(xy) >= 2:
                lines.append({**rec, "geometry": LineString(xy)})
    if lines:
        gpd.GeoDataFrame(lines, crs=4326).to_file(gpkg, layer="waterways", driver="GPKG")
    if polys:
        gpd.GeoDataFrame(polys, crs=4326).to_file(gpkg, layer="water_polygons", driver="GPKG")


GROUPS = {"dibavod": dibavod, "heis": heis, "drainage": drainage, "osm": osm}


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    for g in argv or list(GROUPS):
        print(f"== {g}", flush=True)
        GROUPS[g]()


if __name__ == "__main__":
    main()
