"""Forest data from the NLI data store (Národní lesnický institut, "Datový sklad NLI").

Self-contained on purpose (no imports from the voda package) so that it can run with ``python -I``
on untrusted downloads. See data/veg/forest/README_forest.md for the service map.

    python -I voda/prep/forest.py tiles  [layer ...]   # download map tiles over the basin (polite, cached)
    python -I voda/prep/forest.py lho                  # LHO summary tables (LhpoService) for Moravian LHO
    python -I voda/prep/forest.py parse  [layer ...]   # classify tiles -> data/veg/forest/*.csv
    python -I voda/prep/forest.py lhoparse             # LHO tables -> data/veg/forest/lho_*.csv

Raw files go to data/raw/forest/nli/ (git-ignored). Tile layers (rendered maps, colour-classified):
  kuro   NLI "Kůrovcová mapa" (bark-beetle map), state 08/2024: conifer clear-cuts by year 9/2019..8/2024,
         dry conifers 8/2024, fire. PlanetScope 6-8 m. Lossy WebP, classified by nearest colour. z12.
  dete   NLI "Detekce těžeb" 2003-2019: clear-cuts detected from nDSM (aerial stereo) time series and,
         from 2016, Sentinel-2. Palette PNG. z12.
  drpo1950, drpo2022  NLI "Dřevinný pokryv" (tree cover: forest, other land with trees, linear,
         small patches, solitary trees) for 1950 and 2022. Palette PNG. z11.
  ledr2017, ledr2022  NLI "Lesní dřeviny" (Sentinel-2 tree species: spruce, pine, beech, oaks, ...).
         Lossy WebP from apollo.nli.gov.cz. z11.
Areas are computed on the ground (Web-Mercator pixel area x cos^2(lat)) inside zones: the Czech part
of the Morava + Dyje basin (DIBAVOD A09, RAD_II 410-417), Morava (410-413), Dyje (414-417), each kraj
intersected with the basin, and the whole kraje Jihomoravský, Olomoucký, Zlínský, Vysočina.
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/forest/nli"
OUT = ROOT / "data/veg/forest"
UA = "voda-morava-research/0.1"
PAUSE = 0.7
RETRIEVED = time.strftime("%Y-%m-%d")

GPC = "https://gpc.nli.gov.cz/tiles/mercator/"
APOLLO = "https://apollo.nli.gov.cz/wmts_dpz/service.svc/static/r/"
LAYERS = {
    "kuro": dict(url=GPC + "dpze/kuro/2024_08/{z}/{y}/{x}.webp", z=12, lossy=True,
                 app="https://ga.nli.gov.cz/DsNli/Dpz/ (Stav a vývoj lesa pomocí DPZ -> Kůrovcová mapa, stav k 08/2024)",
                 # legend colours are these solid tile colours at 50 % opacity over white
                 classes={"clearcut_conifer_2018-09_2019-09": (203, 179, 215),
                          "clearcut_conifer_2019-09_2020-09": (255, 255, 0),
                          "clearcut_conifer_2020-09_2021-09": (0, 249, 249),
                          "clearcut_conifer_2021-09_2022-09": (255, 171, 111),
                          "clearcut_conifer_2022-09_2023-09": (0, 0, 255),
                          "clearcut_conifer_2023-09_2024-08": (109, 79, 11),
                          "dry_conifer_2024-08": (255, 0, 0),
                          "fire_2022-09": (0, 109, 0)}),
    "dete": dict(url=GPC + "DPZE/DETE/2019/{z}/{y}/{x}.png", z=12, lossy=False,
                 app="https://ga.nli.gov.cz/DsNli/Dpz/ (Detekce těžeb 2003-2019)",
                 classes={"clearcut_survey_2003-2005": (0xA6, 0xCE, 0xE3),
                          "clearcut_survey_2006-2008": (0x1F, 0x78, 0xB4),
                          "clearcut_survey_2009-2011": (0xFF, 0xFF, 0x99),
                          "clearcut_survey_2012-2013": (0x33, 0xA0, 0x2C),
                          "clearcut_survey_2014": (0xFB, 0x9A, 0x99),
                          "clearcut_2015": (0xE3, 0x1A, 0x1B),
                          "clearcut_2016": (0xFF, 0x7F, 0x00),
                          "clearcut_2017": (0x6A, 0x3D, 0x9A),
                          "clearcut_2018": (0xB1, 0x59, 0x28),
                          "clearcut_2019": (0xB2, 0xDF, 0x8A)}),
    "drpo1950": dict(url=GPC + "DPZE/DRPO/1950/{z}/{y}/{x}.png", z=11, lossy=False,
                     app="https://ga.nli.gov.cz/DsNli/Dpz/ (Dřevinný pokryv 1950)"),
    "drpo2022": dict(url=GPC + "DPZE/DRPO/2022/{z}/{y}/{x}.png", z=11, lossy=False,
                     app="https://ga.nli.gov.cz/DsNli/Dpz/ (Dřevinný pokryv 2022)"),
    "ledr2017": dict(url=APOLLO + "135F0DC01683789887EF1F747C2D123D/transparent/GoogleMapsCompatibleExt:epsg:3857/{z}/{y}/{x}",
                     z=11, lossy=True, app="https://ga.nli.gov.cz/DsNli/Dpz/ (Lesní dřeviny 2017)"),
    "ledr2022": dict(url=APOLLO + "F0F574DABABEB542EC7BA88FE71F0431/transparent/GoogleMapsCompatibleExt:epsg:3857/{z}/{y}/{x}",
                     z=11, lossy=True, app="https://ga.nli.gov.cz/DsNli/Dpz/ (Lesní dřeviny 2022)"),
}
DRPO_CLASSES = {"forest": (0x33, 0xA0, 0x2C), "other_land_with_trees": (0xBB, 0xA0, 0x54),
                "linear_tree_stands": (0x93, 0x93, 0x92), "small_tree_patches_0.25-0.5ha": (0xB2, 0xDF, 0x8A),
                "solitary_trees_groups": (0xDF, 0x6E, 0x1D)}
LEDR_CLASSES = {"spruce": (0x2c, 0x6f, 0x1b), "beech": (0xf4, 0x96, 0x09), "pine": (0x15, 0x25, 0x8b),
                "other_broadleaved": (0xf1, 0xe4, 0x23), "oaks": (0xac, 0xbe, 0x07), "felling": (0x05, 0xfd, 0xed),
                "mixed_uncertain": (0x5d, 0x5a, 0x54), "young_plantation": (0xa1, 0xf3, 0x07),
                "dwarf_pine": (0x2f, 0x2f, 0x53), "other": (0xff, 0xff, 0xff)}
LAYERS["drpo2022"]["classes"] = DRPO_CLASSES
# the 1950 layer has a single class, drawn in orange (verified from tile palette: only RGB 239,121,10 occurs)
LAYERS["drpo1950"]["classes"] = {"forest": (239, 121, 10)}
for k in ("ledr2017", "ledr2022"):
    LAYERS[k]["classes"] = LEDR_CLASSES

KRAJE = {"CZ063": "Vysočina", "CZ064": "Jihomoravský", "CZ071": "Olomoucký", "CZ072": "Zlínský",
         "CZ053": "Pardubický", "CZ080": "Moravskoslezský", "CZ031": "Jihočeský", "CZ052": "Královéhradecký"}
CORE_KRAJE = ("CZ063", "CZ064", "CZ071", "CZ072")


# ----------------------------------------------------------------------------- network
def _ctx():
    ca = "/root/.ccr/ca-bundle.crt"
    return ssl.create_default_context(cafile=ca) if os.path.exists(ca) else ssl.create_default_context()


def fetch(url: str, dest: Path, accept: str | None = None, timeout: int = 90) -> str:
    """Download url to dest unless it exists. Returns 'cached', 'ok' or an error string."""
    if dest.exists():
        return "cached"
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ctx()) as r:
            data = r.read()
    except Exception as e:  # noqa: BLE001 - record and continue
        return f"error: {e}"
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(dest)
    time.sleep(PAUSE)
    return "ok"


# ----------------------------------------------------------------------------- geometry
def zones():
    """Zone polygons in EPSG:3857: name -> shapely geometry."""
    import geopandas as gpd
    a09 = gpd.read_file(ROOT / "data/raw/dibavod/dib_A09_Povodi_II/A09_Povodi_II.shp")
    a09 = a09[(a09.RAD_II >= 410) & (a09.RAD_II <= 417)].to_crs(3857)
    morava = a09[a09.RAD_II <= 413].union_all()
    dyje = a09[a09.RAD_II >= 414].union_all()
    nuts = gpd.read_file(ROOT / "data/raw/admin/nutsrg_3_03M.json").to_crs(3857)
    # DIBAVOD A09 polygons include the Austrian/Slovak parts of the basins; NLI layers cover Czechia only
    cz = nuts[nuts.id.str.startswith("CZ")].union_all()
    morava, dyje = morava.intersection(cz), dyje.intersection(cz)
    basin = morava.union(dyje)
    z = {"basin_CZ": basin, "Morava_CZ": morava, "Dyje_CZ": dyje}
    for code, name in KRAJE.items():
        g = nuts[nuts.id == code].union_all()
        part = g.intersection(basin)
        if part.area > 1e7:
            z[f"{name}_in_basin"] = part
        if code in CORE_KRAJE:
            z[f"{name}_kraj"] = g
    return z


R = 6378137.0
ORIGIN = math.pi * R


def tile_bounds(x: int, y: int, z: int):
    size = 2 * ORIGIN / 2 ** z
    return -ORIGIN + x * size, ORIGIN - (y + 1) * size, -ORIGIN + (x + 1) * size, ORIGIN - y * size


def tile_list(z: int, geom):
    from shapely.geometry import box
    size = 2 * ORIGIN / 2 ** z
    x0, y0, x1, y1 = geom.bounds
    tiles = []
    for x in range(int((x0 + ORIGIN) // size), int((x1 + ORIGIN) // size) + 1):
        for y in range(int((ORIGIN - y1) // size), int((ORIGIN - y0) // size) + 1):
            if geom.intersects(box(*tile_bounds(x, y, z))):
                tiles.append((x, y))
    return tiles


def union_zone(zs):
    from shapely.ops import unary_union
    return unary_union(list(zs.values())).buffer(0)


# ----------------------------------------------------------------------------- download
def cmd_tiles(names):
    zs = union_zone(zones())
    for name in names or LAYERS:
        L = LAYERS[name]
        tl = tile_list(L["z"], zs)
        log = RAW / "tiles" / name / "_log.tsv"
        log.parent.mkdir(parents=True, exist_ok=True)
        n_err = 0
        with open(log, "a") as fh:
            for i, (x, y) in enumerate(tl):
                ext = ".webp" if L["lossy"] else ".png"
                dest = RAW / "tiles" / name / str(L["z"]) / str(y) / f"{x}{ext}"
                url = L["url"].format(z=L["z"], x=x, y=y)
                st = fetch(url, dest)
                if st != "cached":
                    fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')}\t{url}\t{st}\n")
                if st.startswith("error"):
                    n_err += 1
                    time.sleep(3)
                if i % 100 == 0:
                    print(name, i, len(tl), st, flush=True)
        print(name, "done", len(tl), "tiles,", n_err, "errors", flush=True)


# ----------------------------------------------------------------------------- parse tiles
def classify(rgba, classes: dict, lossy: bool):
    """Return an int array (-1 = none) of class indices for an RGBA tile."""
    import numpy as np
    cols = np.array(list(classes.values()), float)
    px = rgba[..., :3].astype(float)
    d = ((px[..., None, :] - cols[None, None]) ** 2).sum(-1) ** 0.5
    k = d.argmin(-1)
    dmin = d.min(-1)
    ok = (rgba[..., 3] >= 128) & (dmin < (60 if lossy else 12))
    return np.where(ok, k, -1)


def cmd_parse(names):
    import numpy as np
    from PIL import Image
    from rasterio.features import rasterize
    from rasterio.transform import from_bounds
    zs = zones()
    znames = list(zs)
    rows = []
    for name in names or LAYERS:
        L = LAYERS[name]
        z = L["z"]
        cls = list(L["classes"])
        acc = np.zeros((len(znames), len(cls) + 1))     # last column: zone area covered by tiles
        base = RAW / "tiles" / name / str(z)
        tl = tile_list(z, union_zone(zs))
        missing = 0
        msize = 2 * ORIGIN / 2 ** z / 256
        for x, y in tl:
            f = base / str(y) / (f"{x}.webp" if L["lossy"] else f"{x}.png")
            if not f.exists():
                missing += 1
                continue
            b = tile_bounds(x, y, z)
            try:
                im = np.array(Image.open(f).convert("RGBA").resize((256, 256), Image.NEAREST))
            except Exception:  # noqa: BLE001
                missing += 1
                continue
            k = classify(im, L["classes"], L["lossy"])
            tr = from_bounds(*b, 256, 256)
            ymerc = b[3] - (np.arange(256) + 0.5) * msize
            lat = np.degrees(2 * np.arctan(np.exp(ymerc / R)) - np.pi / 2)
            parea = (msize * np.cos(np.radians(lat))) ** 2 / 1e4          # ha per pixel, per row
            pa = np.repeat(parea[:, None], 256, 1)
            for zi, zn in enumerate(znames):
                m = rasterize([(zs[zn], 1)], out_shape=(256, 256), transform=tr, fill=0, dtype="uint8").astype(bool)
                if not m.any():
                    continue
                acc[zi, -1] += pa[m].sum()
                kk = k[m]
                aa = pa[m]
                for ci in range(len(cls)):
                    acc[zi, ci] += aa[kk == ci].sum()
        for zi, zn in enumerate(znames):
            zone_area = zs[zn].area  # mercator area, only used for a coverage check
            for ci, c in enumerate(cls):
                rows.append(dict(layer=name, zone=zn, cls=c, area_ha=round(acc[zi, ci], 1),
                                 zone_area_ha=round(acc[zi, -1], 1), missing_tiles=missing, zoom=z))
        print(name, "parsed;", missing, "tiles missing", flush=True)
    out = RAW / "tiles" / "_parsed_areas.csv"
    old = []
    if out.exists():
        with open(out) as fh:
            old = [r for r in csv.DictReader(fh) if r["layer"] not in (names or LAYERS)]
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(old + rows)
    print("wrote", out)


# ----------------------------------------------------------------------------- LHO tables
LHPO = "https://gp.nli.gov.cz/DsNli.Lhpo.Service/LhpoService.svc"
MOR_KRAJE = ("CZ063", "CZ064", "CZ071", "CZ072", "CZ080", "CZ053")


def cmd_lho():
    d = RAW / "lhpo"
    st = fetch(f"{LHPO}/DsSeznamLhc?Jid=islh_lhc_data", d / "DsSeznamLhc_islh_lhc_data.json", "application/json", 180)
    print("list", st)
    lst = json.loads((d / "DsSeznamLhc_islh_lhc_data.json").read_text(encoding="utf-8"))["SeznamLhc"]
    sel = [e for e in lst if any(k["KRAJ_KOD"] in MOR_KRAJE for k in e["KRAJs"])]
    print(len(sel), "LHO in Moravian kraje")
    for e in sel:
        jid = "islh_lhc_data-" + e["U_JID"]
        for tab in ("0", "3ab", "3c"):
            st = fetch(f"{LHPO}/LhcTab?Jid={jid}&Tab={tab}", d / "LhcTab" / f"{e['U_JID']}_{tab}.json",
                       "application/json", 180)
            if st.startswith("error"):
                print(e["U_JID"], tab, st)


def _html_rows(html: str):
    import html as H
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = [H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c))).strip()
                 for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if cells:
            out.append(cells)
    return out


def _num(s):
    s = s.replace(" ", "").replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def cmd_lhoparse():
    """LHO table 3c (by species: site index, growing stock m3, area ha) and the PLO/ORP/kraj of each LHO."""
    d = RAW / "lhpo"
    lst = json.loads((d / "DsSeznamLhc_islh_lhc_data.json").read_text(encoding="utf-8"))["SeznamLhc"]
    meta = {e["U_JID"]: e for e in lst}
    rows = []
    for f in sorted((d / "LhcTab").glob("*_3c.json")):
        jid = f.name[:-8]
        e = meta.get(jid)
        js = json.loads(f.read_text(encoding="utf-8"))
        if not js.get("Dokonceno") or not js.get("Tabulka"):
            continue
        for cells in _html_rows(js["Tabulka"]):
            if len(cells) >= 6 and (cells[0].startswith("(") or cells[0].lower().startswith(("celkem", "jehl", "list"))):
                vals = [_num(c) for c in cells[1:6]]
                if vals[1] is None and vals[3] is None:
                    continue
                rows.append(dict(lho=jid, lho_name=e["LHC_NAZ"] if e else "", plan_from=e["LHP_OD"] if e else "",
                                 plan_to=e["LHP_DO"] if e else "",
                                 kraj=";".join(k["KRAJ_KOD"] for k in e["KRAJs"]) if e else "",
                                 plo=";".join(p["PLO_KOD"] for p in e["PLOs"]) if e else "",
                                 orp=";".join(str(o["ORP_KOD"]) for o in e["ORPs"]) if e else "",
                                 species=cells[0], site_index=vals[0], stock_m3=vals[1], stock_pct=vals[2],
                                 area_ha=vals[3], area_pct=vals[4]))
    OUT.mkdir(parents=True, exist_ok=True)
    out = RAW / "lhpo" / "_lho_3c_parsed.csv"
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", out, len(rows))


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    {"tiles": cmd_tiles, "parse": cmd_parse, "lho": lambda a: cmd_lho(), "lhoparse": lambda a: cmd_lhoparse()}.get(
        cmd, lambda a: print(__doc__))(args)
