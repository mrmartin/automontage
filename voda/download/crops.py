"""Agricultural statistics (crop areas, yields, fertiliser) for the Morava + Dyje basin.

Usage:  python -m voda.download.crops [group ...]
Groups (default: all, in this order):

  zenodo   FAOSTAT bulk zips (pinned mirrors on Zenodo, SHA-256 checked against the
           upstream manifest), EU-27 regional crop dataset (NUTS2 2017-2021), CropMED
  mze      Czech Ministry of Agriculture (mze.gov.cz) "Situační a výhledové zprávy"
           (SVZ: obiloviny, olejniny, brambory, cukr a cukrová řepa, luskoviny, půda,
           krmiva) and "Zpráva o stavu zemědělství" (Zelená zpráva) 1997-2025 PDFs
  parse    parse everything in data/raw/crops/ into data/veg/*.csv

Raw files go to data/raw/crops/ (git-ignored). Downloads are idempotent (existing
files are skipped). Downloaded files are untrusted: they are only read as data
(zip/csv/xlsx/pdf text), never executed. Hosts are fetched sequentially with a pause.

Hosts that were refused by the session's egress policy (csu.gov.cz, czso.cz,
vdb.czso.cz, data.gov.cz, bulks-faostat.fao.org, ec.europa.eu, statistik.at,
gruenerbericht.at, ...) are listed in data/veg/README.md; nothing here tries them.
"""
from __future__ import annotations

import hashlib
import re
import sys
import time
from pathlib import Path

from ._http import fetch, get

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "crops"
OUT = ROOT / "data" / "veg"
PAUSE = 1.0

# --------------------------------------------------------------------------- zenodo
ZENODO = "https://zenodo.org/api/records"
ZENODO_FILES = [
    # (record, file name, expected sha256 or None)
    ("21694233", "faostat_vintages.yaml", None),
    ("21694233", "faostat_QCL.zip",
     "c5835418c18f9322e7decbd6800f93a216eaae3cdfa31acb08f0518c0c6d6853"),
    ("21694233", "faostat_RL.zip",
     "a74c87b4c5faf2d9d755ef6ff202bd06cf05e52a7385ae288dc5e188f12dfb0c"),
    ("13941470", "Inputs_FertilizersNutrient_E_All_Data_(Normalized).zip", None),
    ("13941470", "Environment_Cropland_nutrient_budget_E_All_Data_(Normalized).zip", None),
    ("15657862", "EU_CROP_dataset.xlsx", None),
    ("15657862", "Data_sources.pdf", None),
    ("15657862", "NUTS_changes.xlsx", None),
    ("21672597", "CropMED_dataset.csv", None),
]


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def zenodo():
    d = RAW / "zenodo"
    for rec, name, sha in ZENODO_FILES:
        dest = d / name
        st = fetch(f"{ZENODO}/{rec}/files/{name}/content", dest)
        if st != "skip":
            time.sleep(PAUSE)
        if sha and dest.exists():
            ok = _sha256(dest) == sha
            st += " sha256-ok" if ok else " SHA256-MISMATCH"
        print(f"  [zenodo] {st:10s} {name}", flush=True)


# --------------------------------------------------------------------------- mze
MZE = "https://mze.gov.cz"
MZE_SECTIONS = {
    # local dir: portal path
    "svz-obiloviny": "/public/portal/mze/publikace/situacni-vyhledove-zpravy/rostlinne-komodity/obiloviny",
    "svz-olejniny": "/public/portal/mze/publikace/situacni-vyhledove-zpravy/rostlinne-komodity/olejniny",
    "svz-brambory": "/public/portal/mze/publikace/situacni-vyhledove-zpravy/rostlinne-komodity/brambory",
    "svz-cukr": "/public/portal/mze/publikace/situacni-vyhledove-zpravy/rostlinne-komodity/cukr-a-cukrova-repa",
    "svz-luskoviny": "/public/portal/mze/publikace/situacni-vyhledove-zpravy/rostlinne-komodity/luskoviny",
    "svz-puda": "/public/portal/mze/publikace/situacni-vyhledove-zpravy/puda",
    "svz-krmiva": "/public/portal/mze/publikace/situacni-vyhledove-zpravy/krmiva",
    "zelena-zprava": "/public/portal/mze/publikace/publikace-zemedelstvi/zpravy-o-stavu-zemedelstvi",
}
_ATT = re.compile(r'href="(/public/portal/mze/-[aq]\d+---[^"/]+/([^"?/]+)\?_linka=[^"]*)"')
_SKIP = re.compile(r"favicon|apple-touch|webmanifest|logo|ikona|icon")


def _html(url: str) -> str:
    r = get(url)
    time.sleep(PAUSE)
    return r.text if r.status_code == 200 else ""


def _mze_attachments(section_path: str) -> dict[str, str]:
    """{slug: url} of all attachments of an MZe list page (with paging + detail pages)."""
    found: dict[str, str] = {}
    details: set[str] = set()
    for off in range(0, 100, 10):
        html = _html(f"{MZE}{section_path}?offset={off}")
        n0 = len(found) + len(details)
        for href, slug in _ATT.findall(html):
            if not _SKIP.search(slug):
                found.setdefault(slug, MZE + href.replace("&amp;", "&"))
        for m in re.findall(r'href="(' + re.escape(section_path) + r'/[^"?#]+)"', html):
            details.add(m)
        if len(found) + len(details) == n0:
            break
    for dp in sorted(details):
        html = _html(MZE + dp)
        for href, slug in _ATT.findall(html):
            if not _SKIP.search(slug):
                found.setdefault(slug, MZE + href.replace("&amp;", "&"))
    return found


def mze(sections: list[str] | None = None):
    for name, path in MZE_SECTIONS.items():
        if sections and name not in sections:
            continue
        d = RAW / "mze" / name
        d.mkdir(parents=True, exist_ok=True)
        idx = d / "_index.tsv"
        if idx.exists():
            atts = dict(line.split("\t", 1) for line in idx.read_text().splitlines() if "\t" in line)
        else:
            atts = _mze_attachments(path)
            idx.write_text("".join(f"{k}\t{v}\n" for k, v in sorted(atts.items())))
        print(f"[mze] {name}: {len(atts)} attachments", flush=True)
        for slug, url in sorted(atts.items()):
            dest = d / f"{slug}.pdf"
            st = fetch(url, dest, min_bytes=1000)
            if st != "skip":
                time.sleep(PAUSE)
                print(f"  {st:8s} {dest.relative_to(RAW)}", flush=True)


# =========================================================================== parse
AREA_COLS = ["year", "region_level", "region_code", "region_name", "crop", "crop_source_name",
             "area_type", "area_ha", "source", "quality"]
YIELD_COLS = ["year", "region_level", "region_code", "region_name", "crop", "crop_source_name",
              "yield_t_ha", "source", "quality"]
INPUT_COLS = ["year", "region_level", "region_code", "region_name", "variable", "value", "unit",
              "source", "quality"]

COUNTRY = {
    # FAOSTAT area name -> (region_code, region_name)
    "Czechia": ("CZ", "Czechia (Czech lands / Czech Republic)"),
    "Czechoslovakia": ("CS", "Czechoslovakia (whole CSSR incl. Slovakia)"),
    "Austria": ("AT", "Austria"),
    "Slovakia": ("SK", "Slovakia"),
}

FAO_ITEMS = {
    "Wheat": "wheat_total", "Barley": "barley_total", "Rye": "rye", "Oats": "oats",
    "Triticale": "triticale", "Maize (corn)": "grain_maize", "Mixed grain": "cereal_mixtures",
    "Buckwheat": "buckwheat", "Millet": "millet", "Sorghum": "sorghum",
    "Cereals n.e.c.": "other_cereals", "Cereals, primary": "cereals_total",
    "Rape or colza seed": "rapeseed_total", "Sunflower seed": "sunflower",
    "Poppy seed": "poppy", "Mustard seed": "mustard", "Linseed": "linseed",
    "Soya beans": "soybean", "Hempseed": "hempseed", "Other oil seeds, n.e.c.": "other_oilseeds",
    "Sugar beet": "sugar_beet", "Potatoes": "potatoes", "Chicory roots": "chicory",
    "Pulses, Total": "pulses", "Peas, dry": "peas", "Beans, dry": "beans",
    "Broad beans and horse beans, dry": "field_beans", "Lupins": "lupins", "Vetches": "vetches",
    "Lentils, dry": "lentils",
    "Vegetables Primary": "vegetables", "Fruit Primary": "fruit", "Grapes": "vineyards",
    "Hop cones": "hops", "Unmanufactured tobacco": "tobacco",
    "Flax, raw or retted": "fibre_flax", "True hemp, raw or retted": "fibre_hemp",
}
FAO_LAND = {
    "Agricultural land": "agricultural_land", "Arable land": "arable_land",
    "Cropland": "cropland", "Temporary crops": "temporary_crops",
    "Temporary meadows and pastures": "temporary_grassland", "Temporary fallow": "fallow",
    "Permanent crops": "permanent_crops", "Permanent meadows and pastures": "permanent_grassland",
}
FAO_IRR = {
    "Land area equipped for irrigation": "irrigation_equipped_area",
    "Agriculture area actually irrigated": "irrigated_area_actual",
    "Cropland area actually irrigated": "irrigated_cropland_actual",
}
SRC_QCL = ("FAOSTAT QCL (Production: Crops and livestock products), bulk file vintage 2025-12-31, "
           "mirror zenodo.org/records/21694233 (SHA-256 = upstream)")
SRC_RL = ("FAOSTAT RL (Land use), bulk file vintage 2026-07-17, mirror zenodo.org/records/21694233 "
          "(SHA-256 = upstream)")
SRC_RFN = ("FAOSTAT RFN (Fertilizers by nutrient), bulk download 2024-10-16, "
           "mirror zenodo.org/records/13941470")
SRC_ESB = ("FAOSTAT ESB (Cropland nutrient budget), bulk download 2024-10-16, "
           "mirror zenodo.org/records/13941470")


def _fao_csv(zname: str):
    import zipfile

    import pandas as pd
    z = zipfile.ZipFile(RAW / "zenodo" / zname)
    n = [x for x in z.namelist() if "All_Data" in x and x.endswith(".csv")][0]
    df = pd.read_csv(z.open(n), encoding="latin1", low_memory=False)
    return df[df["Area"].isin(COUNTRY)].copy()


def parse_faostat():
    areas, yields, inputs = [], [], []
    q = _fao_csv("faostat_QCL.zip")
    q = q[q["Item"].isin(FAO_ITEMS) & q["Element"].isin(["Area harvested", "Yield"])]
    q = q[q["Value"].notna()]
    for r in q.itertuples(index=False):
        code, name = COUNTRY[r.Area]
        flag = r.Flag if isinstance(r.Flag, str) else ""
        qual = "quoted" if flag in ("A", "") else f"quoted(FAO flag {flag})"
        base = [int(r.Year), "country", code, name, FAO_ITEMS[r.Item], r.Item]
        if r.Element == "Area harvested":
            areas.append(base + ["harvested", float(r.Value), SRC_QCL, qual])
        else:
            assert r.Unit == "kg/ha", r.Unit
            yields.append(base + [round(float(r.Value) / 1000.0, 4), SRC_QCL, qual])
    rl = _fao_csv("faostat_RL.zip")
    rl = rl[rl["Element"] == "Area"]
    for r in rl.itertuples(index=False):
        code, name = COUNTRY[r.Area]
        flag = r.Flag if isinstance(r.Flag, str) else ""
        qual = "quoted" if flag in ("A", "") else f"quoted(FAO flag {flag})"
        assert r.Unit == "1000 ha", r.Unit
        if r.Item in FAO_LAND:
            areas.append([int(r.Year), "country", code, name, FAO_LAND[r.Item], r.Item,
                          "land_use", float(r.Value) * 1000.0, SRC_RL, qual])
        if r.Item in FAO_IRR:
            inputs.append([int(r.Year), "country", code, name, FAO_IRR[r.Item],
                           float(r.Value) * 1000.0, "ha", SRC_RL, qual])
    # fertiliser N
    fn = _fao_csv("Inputs_FertilizersNutrient_E_All_Data_(Normalized).zip")
    fn = fn[fn["Item"] == "Nutrient nitrogen N (total)"]
    agl = {(r.Area, int(r.Year)): float(r.Value) * 1000.0 for r in rl.itertuples(index=False)
           if r.Item == "Agricultural land"}
    for r in fn.itertuples(index=False):
        code, name = COUNTRY[r.Area]
        flag = r.Flag if isinstance(r.Flag, str) else ""
        qual = "quoted" if flag in ("A", "") else f"quoted(FAO flag {flag})"
        if r.Element == "Agricultural Use":
            inputs.append([int(r.Year), "country", code, name, "mineral_N_use_total",
                           float(r.Value), "t N", SRC_RFN, qual])
            a = agl.get((r.Area, int(r.Year)))
            if a:
                inputs.append([int(r.Year), "country", code, name, "mineral_N_per_ha_agricultural_land",
                               round(float(r.Value) * 1000.0 / a, 2), "kg N/ha agricultural land",
                               SRC_RFN + " / " + SRC_RL, "derived"])
        elif r.Element == "Use per area of cropland":
            inputs.append([int(r.Year), "country", code, name, "mineral_N_per_ha_cropland",
                           float(r.Value), "kg N/ha cropland", SRC_RFN, qual])
    nb = _fao_csv("Environment_Cropland_nutrient_budget_E_All_Data_(Normalized).zip")
    keep = {("Mineral fertilizers", "Cropland nitrogen per unit area"): "budget_mineral_N_per_ha_cropland",
            ("Manure applied to Soils", "Cropland nitrogen per unit area"): "budget_manure_N_per_ha_cropland",
            ("Biological Fixation", "Cropland nitrogen per unit area"): "budget_biofix_N_per_ha_cropland",
            ("Crop Removal", "Cropland nitrogen per unit area"): "budget_crop_removal_N_per_ha_cropland"}
    for r in nb.itertuples(index=False):
        k = keep.get((r.Item, r.Element))
        if k:
            code, name = COUNTRY[r.Area]
            flag = r.Flag if isinstance(r.Flag, str) else ""
            inputs.append([int(r.Year), "country", code, name, k, float(r.Value), "kg N/ha cropland",
                           SRC_ESB, "quoted" if flag in ("A", "") else f"quoted(FAO flag {flag})"])
    return areas, yields, inputs


# ---------------------------------------------------------------- EU_CROP (NUTS2)
EUCROP_MAP = {"C1300": "barley_total", "C1410": "oats", "C1120": "durum_wheat",
              "G3000": "silage_maize", "R1000": "potatoes", "R2000": "sugar_beet",
              "I1110": "rapeseed_total", "I1120": "sunflower", "W1100": "vineyards_wine"}
NUTS2_NAMES = {
    "CZ01": "Praha", "CZ02": "Střední Čechy", "CZ03": "Jihozápad", "CZ04": "Severozápad",
    "CZ05": "Severovýchod", "CZ06": "Jihovýchod (Vysočina + Jihomoravský)",
    "CZ07": "Střední Morava (Olomoucký + Zlínský)", "CZ08": "Moravskoslezsko",
    "AT11": "Burgenland", "AT12": "Niederösterreich", "AT13": "Wien", "AT21": "Kärnten",
    "AT22": "Steiermark", "AT31": "Oberösterreich", "AT32": "Salzburg", "AT33": "Tirol",
    "AT34": "Vorarlberg", "SK01": "Bratislavský kraj", "SK02": "Západné Slovensko",
    "SK03": "Stredné Slovensko", "SK04": "Východné Slovensko",
}


def parse_eucrop():
    import pandas as pd
    df = pd.read_excel(RAW / "zenodo" / "EU_CROP_dataset.xlsx", "DATASET")
    df = df[df["NUTS0_CODE"].isin(["CZ", "AT", "SK"]) & (df["NUTS_LEVEL"] == "NUTS2")]
    areas, yields = [], []
    for r in df.itertuples(index=False):
        crop = EUCROP_MAP.get(r.CROP_CODE)
        if crop is None or pd.isna(r.YEAR):
            continue
        src = (f"EU-27 harmonized regional crop dataset (zenodo.org/records/15657862), "
               f"origin {r.DATA_ORIGIN} {r.SOURCE_ID}")
        flg = "" if pd.isna(r.AREA_FLG) else str(r.AREA_FLG)
        if flg.startswith("estmt"):
            continue  # gap-filled by the dataset authors: not used
        name = NUTS2_NAMES.get(r.NUTS2_CODE, r.NUTS2_NAME)
        if pd.notna(r.AREA):
            areas.append([int(r.YEAR), "nuts2", r.NUTS2_CODE, name, crop, r.CROP_NAME, "harvested",
                          round(float(r.AREA) * 1000.0, 1), src, "quoted"])
        yf = "" if pd.isna(r.YIELD_FLG) else str(r.YIELD_FLG)
        if pd.notna(r.YIELD) and not yf.startswith("estmt"):
            yields.append([int(r.YEAR), "nuts2", r.NUTS2_CODE, name, crop, r.CROP_NAME,
                           round(float(r.YIELD), 3), src + " (yield = production/area, computed by dataset authors)",
                           "derived"])
    return areas, yields


# ---------------------------------------------------------------- MZe SVZ PDFs
# crop title (lower-case regex) -> crop group; first match wins
SVZ_TITLES = [  # searched anywhere in the lower-cased title (captions use genitive forms)
    (r"pšenic\w* ozim", "winter_wheat"), (r"pšenic\w* jar", "spring_wheat"),
    (r"pšenic\w* tvrd", "durum_wheat"), (r"pšenic", "wheat_total"),
    (r"\bžit[oa]\b", "rye"), (r"ječmen\w* ozim", "winter_barley"), (r"ječmen\w* jar", "spring_barley"),
    (r"ječmen", "barley_total"), (r"\bov(es|sa)\b", "oats"),
    (r"triticale|žitovec", "triticale"), (r"kukuřic\w* na zrno", "grain_maize"),
    (r"kukuřic\w* na (siláž|zeleno|zelené)", "silage_maize"),
    (r"pohank", "buckwheat"), (r"ostatní\w* obil", "other_cereals"), (r"směs\w* obil", "cereal_mixtures"),
    (r"obil\w* (na zrno )?celkem", "cereals_total"),
    (r"řepk\w* (olejn\w* )?ozim", "winter_rapeseed"), (r"řepk\w* (olejn\w* )?jar", "spring_rapeseed"),
    (r"řepk", "rapeseed_total"), (r"slunečnic", "sunflower"), (r"\bmák", "poppy"),
    (r"hořčic", "mustard"), (r"\bl(en|nu) olejn", "linseed"), (r"\bsó(ja|ji|je)\b", "soybean"),
    (r"ostatní\w* olejnin", "other_oilseeds"), (r"olejnin", "oilseeds_total"),
    # potato tables mix agricultural sector / household estimates and sub-categories
    # (early, ware, starch, seed): only explicit totals are used
    (r"průmysl|sadb|škrob|domácnost|ran[éý]ch|ostatních|pozdní", None),
    (r"brambor\w* celkem", "potatoes"), (r"cukrovk|cukrov\w* řep", "sugar_beet"),
    (r"hrách|hrachu", "peas"), (r"\bbob", "field_beans"), (r"lupin", "lupins"),
    (r"vikv|vikev", "vetches"), (r"čočk", "lentils"), (r"luskovin", "pulses"),
]
_YEAR = re.compile(r"^((?:19|20)\d\d)(?:/(\d\d))?\s*(\*|\d\))?$")
_HDR_START = re.compile(r"^(rok( sklizně)?|marketingový rok|hospodářský rok)$", re.I)
_PAGEHDR = re.compile(r"^(přílohy|\d{1,3}|)$", re.I)


def _num(tok: str):
    t = tok.replace("\xa0", " ").strip()
    est = "*" in t
    t = t.replace("*", "").strip()
    t = re.sub(r"\s+\d\)$", "", t)  # footnote marker
    if t in ("-", "–", ".", "x", "i.d.", ""):
        return None, est, True
    t2 = t.replace(" ", "").replace(",", ".")
    if re.fullmatch(r"-?\d+(\.\d+)?", t2):
        return float(t2), est, True
    return None, est, False


def _hdr_cols(hdr: str) -> list[str]:
    cols = []
    for m in re.finditer(r"plocha osevu|osev\w*\.? plocha|osevní|sklizňov\w* plocha|plocha sklizně|"
                         r"výnos|sklizeň|produkce|výroba", hdr.lower()):
        w = m.group(0)
        if "osev" in w:
            cols.append("sown")
        elif "plocha" in w:
            cols.append("harvested")
        elif w == "výnos":
            cols.append("yield")
        else:
            cols.append("production")
    return cols


def _svz_edition(slug: str) -> tuple:
    yrs = [int(y) for y in re.findall(r"(?<!\d)(20\d\d|19\d\d)(?!\d)", slug)]
    mon = re.search(r"-(\d{1,2})-(?:19|20)\d\d", slug)
    y = max(yrs) if yrs else 0
    return (y + (1 if re.search(r"(19|20)\d\d-(19|20)\d\d", slug) else 0),
            int(mon.group(1)) if mon else 13)


def _svz_tables(pdf: Path):
    """Yield (crop_title, year, {col: value}, page) from 'Rok'-headed series tables."""
    import pymupdf
    doc = pymupdf.open(pdf)
    lines = []
    for i, page in enumerate(doc):
        for ln in page.get_text().splitlines():
            lines.append((i + 1, ln.replace("\xa0", " ").strip()))
    last_title = None
    k = 0
    while k < len(lines):
        pg, ln = lines[k]
        if not _HDR_START.match(ln):
            k += 1
            continue
        # title = nearest non-empty line above
        j = k - 1
        while j >= 0 and lines[j][1] == "":
            j -= 1
        title = lines[j][1] if j >= 0 else ""
        if title.lower() in ("marketingový", "hospodářský"):  # 'Marketingový / rok' split header
            j -= 1
            while j >= 0 and lines[j][1] == "":
                j -= 1
            title = lines[j][1] if j >= 0 else ""
        if _PAGEHDR.match(title):
            title = last_title  # table continued on a new page
        # header
        hdr, m = [], k + 1
        while m < len(lines) and not _YEAR.match(lines[m][1]) and m - k < 12:
            hdr.append(lines[m][1])
            m += 1
        cols = _hdr_cols(" ".join(hdr))
        if not cols or m - k >= 12 or title is None:
            k += 1
            continue
        last_title = title
        # rows
        while m < len(lines):
            ym = _YEAR.match(lines[m][1])
            if not ym:
                break
            year = int(ym.group(1))
            vals, est_any, n, mm = {}, False, 0, m + 1
            ok = True
            while n < len(cols) and mm < len(lines):
                tok = lines[mm][1]
                mm += 1
                if tok == "":
                    continue
                v, est, isnum = _num(tok)
                if not isnum:
                    ok = False
                    break
                if est:
                    est_any = True
                vals[cols[n]] = v
                n += 1
            if not ok or n < len(cols):
                break
            if not est_any and ym.group(3) != "*":
                yield title, year, vals, lines[m][0]
            m = mm
        k = m


def _svz_crop(title: str) -> str | None:
    t = re.sub(r"\s+", " ", title.lower()).strip()
    t = re.sub(r"\s*\d\)$", "", t)
    for rx, crop in SVZ_TITLES:
        if re.search(rx, t):
            return crop
    return None


def parse_svz():
    """National CZ series from the appendix tables of all SVZ editions; latest edition wins."""
    best = {}  # (crop, var, year) -> (edition, value, source, title)
    unknown = {}
    for sec in ["svz-obiloviny", "svz-olejniny", "svz-brambory", "svz-cukr", "svz-luskoviny",
                "svz-krmiva", "svz-puda"]:
        d = RAW / "mze" / sec
        if not d.exists():
            continue
        idx = {}
        if (d / "_index.tsv").exists():
            idx = dict(l.split("\t", 1) for l in (d / "_index.tsv").read_text().splitlines() if "\t" in l)
        for pdf in sorted(d.glob("*.pdf")):
            ed = _svz_edition(pdf.stem)
            try:
                rows = list(_svz_tables(pdf))
            except Exception as e:  # noqa: BLE001
                print(f"  [svz] cannot read {pdf.name}: {e}", file=sys.stderr)
                continue
            for title, year, vals, page in rows:
                crop = _svz_crop(title)
                if crop is None:
                    unknown[title] = unknown.get(title, 0) + 1
                    continue
                url = idx.get(pdf.stem, "")
                src = f"MZe SVZ {pdf.stem} (data ČSÚ), p.{page}, {url}"
                for var, v in vals.items():
                    if v is None:
                        continue
                    key = (crop, var, year)
                    if key not in best or ed > best[key][0]:
                        best[key] = (ed, v, src, title)
    if unknown:
        print("  [svz] unmapped table titles:", sorted(unknown.items(), key=lambda x: -x[1])[:25])
    areas, yields = [], []
    nm = "Czechia (Czech lands / Czech Republic)"
    for (crop, var, year), (ed, v, src, title) in sorted(best.items()):
        if var in ("sown", "harvested"):
            areas.append([year, "country", "CZ", nm, crop, title, var, v, src, "quoted"])
        elif var == "yield":
            yields.append([year, "country", "CZ", nm, crop, title, v, src, "quoted"])
    return areas, yields


def parse():
    import pandas as pd
    OUT.mkdir(parents=True, exist_ok=True)
    A, Y, I = [], [], []
    for name, fn in [("faostat", parse_faostat), ("eucrop", parse_eucrop), ("svz", parse_svz)]:
        res = fn()
        A += res[0]
        Y += res[1]
        if len(res) > 2:
            I += res[2]
        print(f"[parse] {name}: areas {len(res[0])}, yields {len(res[1])}"
              + (f", inputs {len(res[2])}" if len(res) > 2 else ""), flush=True)
    a = pd.DataFrame(A, columns=AREA_COLS).sort_values(["region_level", "region_code", "crop", "area_type", "year", "source"])
    y = pd.DataFrame(Y, columns=YIELD_COLS).sort_values(["region_level", "region_code", "crop", "year", "source"])
    i = pd.DataFrame(I, columns=INPUT_COLS).sort_values(["region_code", "variable", "year"])
    a.to_csv(OUT / "crop_areas.csv", index=False)
    y.to_csv(OUT / "crop_yields.csv", index=False)
    i.to_csv(OUT / "farm_inputs.csv", index=False)
    print(f"[parse] wrote {len(a)} area, {len(y)} yield, {len(i)} input rows to {OUT}")


# --------------------------------------------------------------------------- main
def main(argv: list[str]) -> None:
    groups = argv or ["zenodo", "mze", "parse"]
    for g in groups:
        if g == "zenodo":
            zenodo()
        elif g == "mze":
            mze()
        elif g.startswith("mze:"):
            mze(g[4:].split(","))
        elif g == "parse":
            parse()
        else:
            sys.exit(f"unknown group {g}")


if __name__ == "__main__":
    main(sys.argv[1:])
