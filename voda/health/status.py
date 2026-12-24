"""Official Water Framework Directive record of the Czech Morava and Dyje water bodies (strand `status`).

Steps (run in this order; `parse` reads untrusted PDFs, so run it isolated):
  python voda/health/status.py download      plan documents -> data/raw/status/
  python -I voda/health/status.py parse      ruled tables of the plan PDFs -> data/raw/status/parsed/*.jsonl (about 40 min)
  python voda/health/status.py maps          status classes read from the colours of the draft plan's maps
  python voda/health/status.py build         tidy tables -> data/health/status/

Three rounds of the official assessment, named after the last year of their monitoring:
  2012  plan 2016-2021 (monitoring 2010-2012), tables III.2.1a, III.2.1b and III.2.2 of the two sub-basin plans
  2018  plan 2021-2027 (monitoring 2016-2018), HEIS VUV and chapters IV and V of the National plan of the Danube basin
  2024  DRAFT plan 2027-2033 (monitoring 2022-2024), published 31 August 2026 for comments
Codes: ecological status 1 high, 2 good, 3 moderate, 4 poor, 5 bad; chemical and groundwater status 2 good, 3 failing.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import unicodedata
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "status"
HEIS = ROOT / "data" / "raw" / "heis"
OUT = ROOT / "data" / "health" / "status"
PARSED = RAW / "parsed"

MZE = "https://mze.gov.cz/public/portal/mze/"
FILES = {
    "npp_dunaj_2021_2027/q364051_uvod.pdf": "-q364051---ILf2d5YV/x",
    "npp_dunaj_2021_2027/q364053_kap1.pdf": "-q364053---DO6xlWDD/x",
    "npp_dunaj_2021_2027/q364045_kap2.pdf": "-q364045---JKJlunyL/x",
    "npp_dunaj_2021_2027/q364039_kap3.pdf": "-q364039---Mi7O9WpM/x",
    "npp_dunaj_2021_2027/q364047_kap4.pdf": "-q364047---8TDmJ6dM/x",
    "npp_dunaj_2021_2027/q364043_kap5.pdf": "-q364043---lCX1puEC/x",
    "npp_dunaj_2021_2027/q364055_kap6.pdf": "-q364055---UbU7noDB/x",
    "vhp_2026/vhp_dunaj_2026.pdf": "-a100640---qubaBMbq/x",
    "npp_dunaj_2027_2033_draft/navrh_npp_dunaj.zip": "-a100442---i_EC8Xsi/navrh-narodniho-planu-povodi-dunaje",
    "vhp_2026/prilohy.zip": "-a100642---dHOvCWqu/predbezny-prehled-vyznamnych-problemu-nakladani-s-vodami-zjistenych-v-casti-mezinarodni-oblasti-povodi-dunaje-na-uzemi-cr-prilohy",
}
# Eight single named files of the 2016-2021 sub-basin plans; they exist nowhere else. Never crawl this host.
PMO = "https://pop.pmo.cz/download/web_PDP_{0}_kraje/kapitola-iii/"
CYCLE2 = ["iii_2_1a_hod_ekol_stavu_potencialu", "iii_2_1b_hod_chem_stavu", "iii_2_2_hodn_pzv"]
DRAFT = RAW / "npp_dunaj_2027_2033_draft"
DRAFT_TABLES = {"IV.1.1_": "d4_sw", "2.2b_": "d4_done", "V.1a_": "d4_measures", "IV.1.2_": "d4_gw", "IV.6c_": "d4_ex_gwq",
                "IV.6d_": "d4_ex_gwc", "IV.6a_": "d4_ex_eco", "IV.6b_": "d4_ex_chem"}
MAPS = {"III.2.1": "chem", "III.2.2a": "eco", "III.2.2b": "biology", "III.2.2c": "hydromorphology", "III.2.2d": "physchem",
        "III.2.2e": "specific"}

ELEMENTS = {  # code in table IV.1.1 -> column
    "BIO_RYBY": "fish", "BIO_MZB": "invertebrates", "BIO_FB": "phytobenthos", "BIO_MF": "macrophytes",
    "BIO_FP": "phytoplankton", "FCH_VK": "oxygen", "FCH_VT": "temperature", "FCH_VA": "acidity",
    "FCH_VZN": "nitrogen", "FCH_VZP": "phosphorus", "FCH_VS": "salinity", "FCH_VP": "transparency",
    "FCH_SZL": "specific_pollutants", "HMF": "hydromorphology", "SL": "priority_substances", "KOVY": "priority_substances",
}
PRESSURES = [  # name, code prefixes of the EU list
    ("sewage_works", ("1.1",)), ("storm_overflows", ("1.2",)), ("industry", ("1.3", "1.4")),
    ("contaminated_sites", ("1.5", "1.6")), ("mine_water", ("1.7",)), ("fish_ponds", ("1.8",)),
    ("other_point", ("1.9",)), ("urban_runoff", ("2.1",)), ("farming", ("2.2",)), ("forestry", ("2.3",)),
    ("households_without_sewer", ("2.6",)), ("air_deposition", ("2.7",)), ("other_diffuse", ("2.4", "2.5", "2.8", "2.9", "2.10")),
    ("abstraction", ("3",)), ("channel_works", ("4.1",)), ("barriers", ("4.2",)), ("flow_change", ("4.3", "4.4", "4.5")),
    ("alien_species", ("5",)), ("groundwater_level", ("6",)), ("other_human", ("7",)), ("unknown", ("8",)), ("legacy", ("9",)),
]
VHP_COLS = ["sewage_below_2000", "sewage_above_2000", "storm_overflows", "industry", "contaminated_sites", "mine_water",
            "fish_ponds", "farm_fertiliser", "farm_pesticides", "households_without_sewer", "air_deposition", "abstraction",
            "flow_change", "hydropower", "barriers", "channel_works", "drought", "mining", "flood_risk", "other"]
VHP_GW = ["sewage", "farm_fertiliser", "farm_pesticides", "contaminated_sites", "deep_wells", "low_recharge", "drought",
          "mining", "other"]


# ---------------------------------------------------------------- download and parse
def download() -> None:
    for name, url in FILES.items():
        p = RAW / name
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            subprocess.run(["curl", "-sS", "-f", "-L", "-A", "voda-morava-research/0.1", "-m", "900", "--retry", "3",
                            "-o", str(p), MZE + url], check=True)
    for sub, k in (("Morava", "mov"), ("Dyje", "dyj")):
        for t in CYCLE2:
            p = RAW / "pdp_2016_2021" / f"{t}_{k}.pdf"
            p.parent.mkdir(parents=True, exist_ok=True)
            if not p.exists():
                subprocess.run(["curl", "-sS", "-f", "-A", "voda-morava-research/0.1", "-m", "120", "-o", str(p),
                                PMO.format(sub) + f"tabulky/{t}_{k}.pdf"], check=True)
                time.sleep(11)


def _tables(pdf: Path, first: int, last: int, out: Path) -> None:
    """Every ruled table row of the pages, one JSON line {page, row}."""
    import pymupdf
    doc = pymupdf.open(pdf)
    with open(out, "w", encoding="utf8") as o:
        for p in range(first, min(last, len(doc)) + 1):
            for t in doc[p - 1].find_tables().tables:
                for r in t.extract():
                    row = [None if c is None else re.sub(r"\s*\n\s*", "\n", c.strip()) for c in r]
                    o.write(json.dumps({"page": p, "row": row}, ensure_ascii=False) + "\n")
            pymupdf.TOOLS.store_shrink(100)


def parse() -> None:
    PARSED.mkdir(parents=True, exist_ok=True)
    plan = RAW / "npp_dunaj_2021_2027"
    jobs = [("kap4_gw", plan / "q364047_kap4.pdf", 365, 379), ("kap5", plan / "q364043_kap5.pdf", 41, 171),
            ("kap4_sw", plan / "q364047_kap4.pdf", 45, 364)]
    x = RAW / "vhp_2026" / "x"
    if not x.exists():  # only the four table PDFs, with safe names
        x.mkdir()
        z = zipfile.ZipFile(RAW / "vhp_2026" / "prilohy.zip")
        for n in z.namelist():
            if n.startswith("02_") and n.endswith(".pdf"):
                (x / Path(n).name.replace(" ", "_")).write_bytes(z.read(n))
    jobs += [("vhp26_sw", x / "Tabulka_I.1_VHP_UPOV_Dunaj.pdf", 1, 99), ("vhp26_gw", x / "Tabulka_I.3_VHP_UPZV_Dunaj.pdf", 1, 9)]
    for k in ("mov", "dyj"):
        jobs += [(f"c2_{t.split('_hod')[0]}_{k}", RAW / "pdp_2016_2021" / f"{t}_{k}.pdf", 1, 99) for t in CYCLE2]
    x = DRAFT / "x"
    if not x.exists():
        x.mkdir()
        z = zipfile.ZipFile(DRAFT / "navrh_npp_dunaj.zip")
        for n in z.namelist():
            if ("/TABULKY/" in n or "/TEXT/" in n) and n.endswith(".pdf"):
                f = unicodedata.normalize("NFKD", n.split("/")[-1]).encode("ascii", "ignore").decode()
                (x / (re.sub(r"[^A-Za-z0-9.]+", "_", f)[:56].removesuffix(".pdf") + ".pdf")).write_bytes(z.read(n))
        (DRAFT / "maps").mkdir(exist_ok=True)
        import pymupdf
        for n in z.namelist():
            m = re.search(r"GRAFICKE/(III\.2\.1|III\.2\.2[a-e])\b.*\.pdf$", n)
            if m:
                d = pymupdf.open(stream=z.read(n), filetype="pdf")
                img = d.extract_image(d[0].get_images()[0][0])
                (DRAFT / "maps" / f"{m.group(1)}.{img['ext']}").write_bytes(img["image"])
    jobs += [(name, next(x.glob(k + "*")), 1, 999) for k, name in DRAFT_TABLES.items()]
    for name, pdf, a, b in jobs:
        out = PARSED / f"{name}.jsonl"
        if not out.exists():
            _tables(pdf, a, b, out)
            print(name, "done", flush=True)


def maps() -> None:
    """Status class of each water body from the fill colour inside its outline on the draft plan's raster maps (17 m error)."""
    import geopandas as gpd
    import numpy as np
    import pandas as pd
    import shapely
    from PIL import Image
    from rasterio.features import rasterize
    from scipy import ndimage as nd

    cat = gpd.read_file(HEIS / "utvary_pov/E_HEIS_UPOV_HLGPCR_P3/E_HEIS$UPOV_HLGPCR#P3.shp").set_crs(5514, allow_override=True)
    cat = cat[cat.UPOV_ID.str[:3].isin(["MOV", "DYJ"])].reset_index(drop=True)
    im = np.asarray(Image.open(DRAFT / "maps/III.2.2a.png").convert("RGB")).astype(int)
    edge = np.abs(im - 35).max(2) <= 6  # outlines of the bodies are drawn in one dark grey
    edge[2245:] = False
    edge[:, 3895:] = False
    dist, idx = nd.distance_transform_edt(~edge, return_indices=True)
    pts = np.vstack([shapely.get_coordinates(g.boundary)[::12] for g in cat.geometry])
    P = np.c_[pts / 1000, np.ones(len(pts))]
    T = np.array([[11.6956, 0], [0, -11.6956], [8813.5, -12125.3]])  # first guess: km in S-JTSK -> pixel
    for it in range(60):  # nearest-outline fit of a full affine transform
        q = P @ T
        r = np.clip(np.round(q[:, 1]).astype(int), 0, im.shape[0] - 1)
        k = np.clip(np.round(q[:, 0]).astype(int), 0, im.shape[1] - 1)
        ok = dist[r, k] < max(25 - it * 0.6, 4)
        T = np.linalg.lstsq(P[ok], np.c_[idx[1][r, k], idx[0][r, k]][ok].astype(float), rcond=None)[0]
    print("outline fit: %.0f %% of points, mean error %.2f pixel" % (100 * ok.mean(), dist[r, k][ok].mean()))
    geo = [shapely.transform(g, lambda c: np.c_[c / 1000, np.ones(len(c))] @ T) for g in cat.geometry]
    small = [g.buffer(-3) for g in geo]
    lab = rasterize([(b if not b.is_empty else g, i + 1) for i, (g, b) in enumerate(zip(geo, small))], out_shape=im.shape[:2], fill=0, dtype="int32")
    five = {1: (0, 153, 255), 2: (81, 230, 49), 3: (241, 240, 2), 4: (234, 144, 18), 5: (234, 32, 18)}
    out = pd.DataFrame(index=pd.Index(cat.UPOV_ID, name="wb_id"))
    for name, col in MAPS.items():
        im = np.asarray(Image.open(DRAFT / f"maps/{name}.png").convert("RGB")).astype(int)
        pal = {2: (158, 208, 235), 3: (235, 134, 140)} if col == "chem" else five
        q = np.zeros(im.shape[:2], int)
        for c, rgb in pal.items():
            q[np.abs(im - np.array(rgb)).max(2) <= 6] = c
        n = np.zeros((len(cat) + 1, 6), int)
        np.add.at(n, (lab.ravel(), q.ravel()), 1)
        n = n[1:, 1:]
        out[col] = np.where(n.sum(1) >= 5, n.argmax(1) + 1, 0)
        out[col + "_purity"] = (n.max(1) / np.maximum(n.sum(1), 1)).round(2)
    out.to_csv(PARSED / "d4_classes.csv")


def rows(name: str, width: int, header: str, brk: str = " ") -> list[list[str]]:
    """Rows of one width from a parsed file, line breaks replaced by `brk`, header rows dropped."""
    out = []
    for line in open(PARSED / f"{name}.jsonl", encoding="utf8"):
        r = json.loads(line)["row"]
        if len(r) == width and r[0] and not r[0].replace("\n", " ").startswith(header):
            out.append([(c or "").replace("\n", brk).strip() for c in r])
    return out


def pressure(code: str) -> str:
    """Plain name of an EU pressure code ('viz text' in the draft means unknown)."""
    for name, pre in PRESSURES:
        if any(code == p or code.startswith(p + ".") for p in pre):
            return name
    return "unknown"


# plain names of the substances most often named, the same for both rounds (first match wins)
SUBSTANCES = [(r"fluoranten$", "fluoranthene"), (r"b-ghi|benzo\[ghi", "benzo(ghi)perylene"), (r"b-b-fl|benzo\[b\]", "benzo(b)fluoranthene"),
              (r"b-k-fl|benzo\[k\]", "benzo(k)fluoranthene"), (r"b-a-pyr|benzo\[a\]", "benzo(a)pyrene"), (r"fe-|železo", "iron"), (r"mn-|mangan", "manganese"),
              (r"edta|kyselina etylen", "EDTA"), (r"nta$|kyselina nitril", "NTA"), (r"aox|halogeny ads", "AOX"), (r"alachlor-mb|metabolity alach", "alachlor metabolites"),
              (r"metolachlor", "metolachlor and metabolites"), (r"bfenol|bisfenol", "bisphenol A"), (r"hg-r-bio", "mercury in biota"), (r"hg-r|rtuť", "mercury"),
              (r"4-nonyl|nonyl", "nonylphenol"), (r"pfos|kyselina perfl", "PFOS"), (r"brom", "brominated diphenyl ethers"), (r"mcpa", "MCPA"), (r"b$|bor$", "boron"), (r"se$|selen", "selenium")]


# ---------------------------------------------------------------- build
def _causes(raw, ids, cols: list[str]):
    """Failing elements table (body, pressure, element, indicator) with plain names."""
    import pandas as pd
    f = pd.DataFrame(raw, columns=cols)
    f["wb_id"] = f.wb_id.str.replace(" ", "")
    f = f[f.wb_id.isin(ids)].copy()
    f["code"] = f.code.str.replace(" ", "").str.strip(".")
    e = f.element.str.replace(" ", "")
    f["element"] = [next((v for k, v in ELEMENTS.items() if x.startswith(k)), x) for x in e]
    f["pressure"] = f.code.map(pressure)
    f["indicator"] = [next((v for k, v in SUBSTANCES if re.match(k, x, re.I)), x) for x in f.indicator]
    return f[["wb_id", "element", "indicator", "code", "pressure"]].drop_duplicates()


def _join(f, col: str, index):
    return f.groupby("wb_id")[col].agg(lambda s: ";".join(sorted(set(s)))).reindex(index)


def build() -> None:
    import geopandas as gpd
    import numpy as np
    import pandas as pd

    OUT.mkdir(parents=True, exist_ok=True)

    # --- surface water bodies: size and the 2018 classes (HEIS)
    st = pd.read_csv(HEIS / "utvary_pov/E_ISVS_UPOV_STAV/e_isvs$upov_stav.txt", sep="\t", encoding="cp1250", dtype=str)
    st = st[st.UPOV_ID.str[:3].isin(["MOV", "DYJ"])]
    riv = gpd.read_file(HEIS / "utvary_pov/ISVS_UtvaryPOV/E_ISVS$UPOV_R.shp")
    lak = gpd.read_file(HEIS / "utvary_pov/ISVS_UtvaryPOV/E_ISVS$UPOV_J.shp")
    cat = gpd.read_file(HEIS / "utvary_pov/E_HEIS_UPOV_HLGPCR_P3/E_HEIS$UPOV_HLGPCR#P3.shp").set_crs(5514, allow_override=True)
    sw = pd.DataFrame({
        "wb_id": st.UPOV_ID, "name": st.NAZ_UTVAR, "subbasin": st.UPOV_ID.str[:3],
        "kind": st.KTGUPOV_Z.map({"R": "river", "J": "reservoir"}), "modified": (st.UPMU_Z != "N").astype(int),
        "type": st.TYP_UPOV}).set_index("wb_id").sort_index()
    sw["river_km"] = (riv.assign(km=riv.length / 1000).groupby("UPOV_ID").km.sum()).reindex(sw.index).round(2)
    sw["water_km2"] = (lak.assign(a=lak.area / 1e6).groupby("UPOV_ID").a.sum()).reindex(sw.index).round(3)
    sw["catchment_km2"] = cat.set_index("UPOV_ID").PLOCHA.reindex(sw.index).round(2)

    # --- classes of the three rounds
    c2 = pd.DataFrame([r[:8] + (r[8:11] + r[12:] if len(r) == 16 else r[8:]) for k in ("mov", "dyj")
                       for r in rows(f"c2_iii_2_1a_{k}", 16 if k == "mov" else 15, "Pracovní")])
    c2.columns = ["no", "wb_id", "name", "site", "river", "site_name", "cat", "modified", "bio", "phys", "spec", "eco", "bio_fail", "phys_fail", "spec_fail"]
    c2["wb_id"] = c2.wb_id.str.replace(" ", "")
    c2 = c2.drop_duplicates("wb_id").set_index("wb_id")
    word = [("velmi", 1), ("dobr", 2), ("střed", 3), ("poškoz", 4), ("znič", 5)]
    c2["eco"] = c2.eco.map(lambda t: next((n for w, n in word if t.lower().startswith(w)), None)).astype("Int64")
    h2 = pd.DataFrame([r for k in ("mov", "dyj") for r in rows(f"c2_iii_2_1b_{k}", 11, "Pracovní")])
    h2 = h2.assign(wb_id=h2[1].str.replace(" ", "")).drop_duplicates("wb_id").set_index("wb_id")
    c2["chem"] = h2[8].map(lambda t: 3 if t.startswith("nedos") else 2 if t.startswith("dobr") else None).astype("Int64").reindex(c2.index)
    d4 = pd.read_csv(PARSED / "d4_classes.csv").set_index("wb_id")
    # two border bodies are hidden under the state border on the maps; their class follows from the totals of tables III.2.1a and III.2.2a
    d4.loc["DYJ_1300", ["eco", "chem"]] = [4, 3]
    d4.loc["MOV_1400", ["eco", "chem"]] = [3, 2]
    for c in ("eco", "chem"):
        c2[c] = c2[c].astype("Int64")
    sw["eco_2012"], sw["eco_2018"], sw["eco_2024"] = c2.eco.reindex(sw.index), st.set_index("UPOV_ID").STUPEKO_Z.astype(int), d4.eco
    sw["chem_2012"], sw["chem_2018"], sw["chem_2024"] = c2.chem.reindex(sw.index), st.set_index("UPOV_ID").STUPCHE_Z.astype(int), d4.chem

    # what drags the class down in 2024 (hydromorphology only decides between high and good); blank for the two hidden bodies
    for c in ("biology", "physchem", "specific", "hydromorphology"):
        sw[c + "_2024"] = d4[c].replace(0, pd.NA).astype("Int64").reindex(sw.index)

    # --- why they fail
    f18 = _causes(rows("kap4_sw", 8, "ID"), sw.index, ["wb_id", "n", "mod", "cat", "code", "part", "element", "indicator"])
    f24 = _causes(rows("d4_sw", 9, "ID"), sw.index, ["wb_id", "n", "sub", "mod", "cat", "code", "part", "element", "indicator"])
    both = pd.concat([f18.assign(round=2018), f24.assign(round=2024)]).rename(columns={"code": "pressure_code"})
    both.sort_values(["round", "wb_id", "element", "indicator"])[["round", "wb_id", "element", "indicator", "pressure", "pressure_code"]].to_csv(OUT / "surface_failures.csv", index=False)
    sw["failing_2012"] = c2[["bio_fail", "phys_fail", "spec_fail"]].agg(lambda r: "; ".join(x for x in r if x), axis=1).reindex(sw.index)
    sw["failing_2018"], sw["failing_2024"] = _join(f18, "element", sw.index), _join(f24, "element", sw.index)
    for e in dict.fromkeys(ELEMENTS.values()):
        if (f24.element == e).any():
            sw["fail24_" + e] = sw.index.isin(f24[f24.element == e].wb_id).astype(int)
    sw["fail24_fish"] = sw.fail24_fish.astype("Int64").where(sw.subbasin == "MOV")  # the draft's table IV.1.1 leaves fish out for the Dyje (its table III.2.2 counts 31 failing)
    sw["pressures_2018"], sw["pressures_2024"] = _join(f18, "pressure", sw.index), _join(f24, "pressure", sw.index)

    # --- exemptions: last year granted, and in the draft whether the goal itself is lowered (codes MP_*)
    ex = pd.DataFrame(rows("kap4_sw", 6, "ID"), columns=["wb_id", "n", "what", "kind", "code", "year"])
    ex = ex.assign(wb_id=ex.wb_id.str.replace(" ", ""), year=ex.year.str.extract(r"(20\d\d)")[0].astype(float))
    eco = ex.what.str.contains("BIO|FCH|HMF")
    sw["eco_deadline_plan3"] = ex[eco].groupby("wb_id").year.max().reindex(sw.index).astype("Int64")
    e4 = pd.DataFrame(rows("d4_ex_eco", 6, "ID"), columns=["wb_id", "n", "what", "kind", "code", "year"])
    e4["wb_id"] = e4.wb_id.str.replace(" ", "")
    low = e4[e4.kind.str.startswith("MP")]
    sw["lower_goal_draft4"] = low.groupby("wb_id").what.agg(lambda s: ";".join(sorted({next((v for k, v in ELEMENTS.items() if x.startswith(k)), x) for x in s}))).reindex(sw.index)

    # --- significant problems named in September 2026 for the plan 2027-2033
    v = pd.DataFrame(rows("vhp26_sw", 27, "Dílčí"), columns=["sub", "wb_id", "n", "stream", "cat", "mod"] + VHP_COLS + ["count"])
    v = v.assign(wb_id=v.wb_id.str.replace(" ", "")).drop_duplicates("wb_id").set_index("wb_id")
    hit = v[VHP_COLS].apply(lambda c: c.str.upper().eq("X"))
    sw["problems_2026"] = hit.apply(lambda r: ";".join(r.index[r]), axis=1).reindex(sw.index)
    sw.to_csv(OUT / "surface_bodies.csv")

    # --- groundwater bodies
    g = pd.read_csv(HEIS / "utvary_pzv/E_ISVS_UtvaryPZVStav/e_isvs$upzv_stav.txt", sep=";", encoding="utf8", dtype=str)
    g = g[g.NAZ_OBLAST.isin(["Dyje", "Morava a přítoky Váhu"])].set_index("UPZV_ID")
    poly = gpd.read_file(HEIS / "utvary_pzv/E_ISVS_UTV_PZV/E_ISVS$UTV_PZV.shp").set_index("UPZV_ID")
    gw = pd.DataFrame({"name": g.NAZ_UTVAR, "subbasin": np.where(g.NAZ_OBLAST == "Dyje", "DYJ", "MOV"),
                       "layer": g.HORIZON_Z.map({"1": "upper", "2": "main", "3": "deep"}),
                       "area_km2": (poly.area / 1e6).reindex(g.index).round(1)}).sort_index()
    gw.index.name = "gwb_id"
    o2 = pd.DataFrame([r for k in ("mov", "dyj") for r in rows(f"c2_iii_2_2_{k}", 8, "ID")]).set_index(0).reindex(gw.index)
    cl = lambda c: c.map(lambda t: 3 if str(t).startswith("nevyh") else 2 if str(t).startswith(("dobr", "vyhov")) else None).astype("Int64")
    g4 = pd.DataFrame(rows("d4_gw", 6, "ID"), columns=["id", "n", "sub", "code", "part", "indicator"])
    chem4, quant4 = (g4[g4.part.str.startswith(x)] for x in ("chem", "kvant"))
    gw["quantity_2012"], gw["quantity_2018"] = cl(o2[2]), g.STUZMNO_Z.astype(int)
    gw["quantity_2024"] = np.where(gw.index.isin(quant4.id), 3, 2)
    gw["chem_2012"], gw["chem_2018"] = cl(o2[3]), g.STUZCHE_Z.astype(int)
    gw["chem_2024"] = np.where(gw.index.isin(chem4.id), 3, 2)
    g3 = pd.DataFrame(rows("kap4_gw", 6, "ID"), columns=["id", "n", "code", "part", "indicator", "sub"])
    chem3 = g3[g3.part.str.startswith("chem")]
    agg = lambda d, col: d.groupby("id")[col].agg(lambda s: ";".join(sorted(set(s)))).reindex(gw.index)
    gw["chem_reasons_2018"], gw["chem_reasons_2024"] = agg(chem3, "indicator"), agg(chem4, "indicator")
    gw["pressures_2018"] = agg(g3[g3.part.str.startswith(("chem", "kvant"))].assign(p=lambda d: d.code.map(pressure)), "p")
    gw["pressures_2024"] = agg(g4.assign(p=g4.code.str.strip(".").map(pressure)), "p")
    vg = pd.DataFrame(rows("vhp26_gw", 15, "Dílčí"), columns=["sub", "id", "n", "layer", "risk"] + VHP_GW + ["count"]).set_index("id")
    gh = vg[VHP_GW].apply(lambda c: c.str.upper().eq("X"))
    gw["problems_2026"] = gh.apply(lambda r: ";".join(r.index[r]), axis=1).reindex(gw.index)
    gw.to_csv(OUT / "groundwater_bodies.csv")

    # --- measures of the plan 2021-2027 with their state at the end of 2024 (draft plan, table 2.2b)
    num = lambda c: pd.to_numeric(c.str.replace("[\\s\u00a0]", "", regex=True).str.replace(",", "."), errors="coerce")

    def to_million(v: float) -> float:
        """Table 2.2b mixes units: entries of 1e5 and more are plain CZK, one (61,489) is thousand CZK."""
        return v / 1e6 if v >= 1e5 else v / 1e3 if v >= 1e4 else v

    ours = ("MOV_", "DYJ_")
    bodies = lambda s: ";".join(dict.fromkeys(x.replace(" ", "") for x in s if x.startswith(ours)))
    state = {"nezahájeno": "not started", "probíhá": "under way", "probíhající": "under way", "dokončeno": "finished", "zrušeno": "cancelled"}
    m = pd.DataFrame(rows("d4_done", 14, "ID"), columns=["wb_id", "id", "name", "kind", "scope", "since_plan", "programme", "chapter", "s24", "s27", "stage", "reason", "cost", "new_id"])
    m = m[m.id.str.match(r"(DYJ|MOV)\d+")].assign(cost_mczk=lambda d: num(d.cost.str.strip(" ,")).map(to_million))
    m.loc[m.id == "MOV30702132", "cost_mczk"] = np.nan  # 1.8 billion CZK for one village sewage works: an error in the source, the plan had 5 million
    p3 = pd.DataFrame(rows("kap5", 15, "ID"), columns=["wb_id", "wb_name", "id", "name", "kind", "sub", "ktm", "scope", "chapter", "programme", "state", "cost", "problem", "region", "orp"])
    p3["cost_plan"] = pd.to_numeric(p3.cost.str.replace("[\\s\u00a0]", "", regex=True), errors="coerce")
    one = m.groupby("id").agg(name=("name", "first"), scope=("scope", "first"), since_plan=("since_plan", "first"), chapter=("chapter", "first"),
                              programme=("programme", "first"), state_2024=("s24", "first"), state_2027_expected=("s27", "first"),
                              stage=("stage", "first"), reason_not_done=("reason", "first"), cost_2024_mczk=("cost_mczk", "max"), water_bodies=("wb_id", bodies))
    one.insert(1, "subbasin", one.index.str[:3])
    one["cost_plan_mczk"] = p3.groupby("id").cost_plan.max().reindex(one.index)
    one["cost_mczk"] = one.cost_2024_mczk.where(one.cost_2024_mczk > 0).fillna(one.cost_plan_mczk)
    one["programme"] = one.programme.map({"program": 1}).fillna(0).astype(int)
    for c in ("state_2024", "state_2027_expected"):
        one[c] = one[c].map(lambda t: next((e for k, e in state.items() if t.startswith(k)), t))
    one["reason_not_done"] = one.reason_not_done.str.extract(r"^(\d)")[0].map(REASONS).fillna(one.reason_not_done)
    n4 = pd.DataFrame(rows("d4_measures", 18, "ID", "\n"), columns=["wb_id", "wb_name", "id", "name", "kind", "sub", "ktm", "scope", "chapter", "programme", "nrl", "state", "cost", "problem", "mkox", "region", "orp", "note"])
    n4 = n4[n4.id.str.match(r"(DYJ|MOV)\d+")].assign(cost_mczk=lambda d: [sum(num(pd.Series(x.split("\n"))).fillna(0)) / 1000 if x.strip() else None for x in d.cost], name=lambda d: d["name"].str.replace("\n", " "))
    n4.loc[n4.cost_mczk >= 1e5, "cost_mczk"] /= 1000  # MOV40701134: 120 million CZK written in CZK instead of thousands
    new = n4.groupby("id").agg(name=("name", "first"), scope=("scope", "first"), chapter=("chapter", "first"), key_type=("ktm", "first"), state=("state", "first"),
                               cost_mczk=("cost_mczk", "max"), water_bodies=("wb_id", bodies))
    new.insert(1, "subbasin", new.index.str[:3])
    new["state"] = new.state.map(lambda t: next((e for k, e in state.items() if t.startswith(k)), t))
    for t in (one, new):
        t["group"] = [_group(i, r) for i, r in t.iterrows()]
        t["km_in_name"] = _km(t["name"]).where(t["group"] == "river restoration")
    one.to_csv(OUT / "measures_2021_2027.csv")
    new.to_csv(OUT / "measures_2027_2033_draft.csv")
    a = one.groupby(["group", "subbasin"]).agg(n=("name", "size"), in_programme=("programme", "sum"), finished_2024=("state_2024", lambda x: (x == "finished").sum()),
        under_way_2024=("state_2024", lambda x: (x == "under way").sum()), not_started_2024=("state_2024", lambda x: (x == "not started").sum()),
        finished_2027_expected=("state_2027_expected", lambda x: (x == "finished").sum()), cancelled_2027_expected=("state_2027_expected", lambda x: (x == "cancelled").sum()),
        n_with_cost=("cost_mczk", "count"), cost_mczk=("cost_mczk", "sum"))
    fin = one[one.state_2024 == "finished"].groupby(["group", "subbasin"]).cost_mczk.sum()
    a["cost_of_finished_mczk"] = fin.reindex(a.index).fillna(0)
    b = new.groupby(["group", "subbasin"]).agg(draft4_n=("name", "size"), draft4_n_with_cost=("cost_mczk", "count"), draft4_cost_mczk=("cost_mczk", "sum"))
    a.join(b, how="outer").round(1).to_csv(OUT / "measures_summary.csv")

    # --- one row per model unit
    units = gpd.read_file(ROOT / "data/model/units.gpkg")[["uid", "area_km2", "geometry"]]
    area = units.set_index("uid").area_km2.sort_index()

    def largest(layer, key: str, floor: float):
        """The polygon that covers most of each unit, and the share it covers."""
        layer = layer[[key, "geometry"]].to_crs(3035)
        layer["geometry"] = layer.buffer(0)
        o = gpd.overlay(units, layer, how="intersection", keep_geom_type=True)
        o["a"] = o.area / 1e6
        o = o.groupby(["uid", key]).a.sum().reset_index().sort_values("a").groupby("uid").tail(1).set_index("uid")
        share = (o.a / area).reindex(area.index)
        return o[key].reindex(area.index).where(share >= floor), share.where(share >= floor).clip(upper=1).round(2)

    u = pd.DataFrame(index=area.index)
    u["wb_id"], u["wb_share"] = largest(cat[cat.UPOV_ID.isin(sw.index)], "UPOV_ID", 0.25)  # below 25 % the unit lies abroad or outside
    cols = ["name", "kind", "modified", "eco_2012", "eco_2018", "eco_2024", "chem_2012", "chem_2018", "chem_2024", "failing_2018", "failing_2024",
            "pressures_2018", "pressures_2024", "problems_2026", "lower_goal_draft4"]
    u = u.join(sw[cols].rename(columns={"name": "wb_name", "kind": "wb_kind"}), on="wb_id")
    gp = poly.reindex(gw.index).reset_index()
    for layer, tag, floor in (("main", "gw", 0.25), ("upper", "gw_upper", 0.10)):
        u[tag + "_id"], u[tag + "_share"] = largest(gp[(gw.layer == layer).values], "gwb_id", floor)
        for c in ("quantity_2018", "quantity_2024", "chem_2018", "chem_2024", "chem_reasons_2024"):
            u[f"{tag}_{c}"] = u[tag + "_id"].map(gw[c])
    for c in u.columns:
        if re.search(r"modified|eco_20|chem_20|quantity_20|gw_id|gw_upper_id", c):
            u[c] = pd.to_numeric(u[c]).astype("Int64")
    u.to_csv(OUT / "status_by_uid.csv")

    # --- basin totals of the three rounds
    t = []
    full2 = c2.assign(subbasin=c2.index.str[:3], kind=np.where(c2.cat.str.startswith("jez"), "reservoir", "river"), river_km=sw.river_km.reindex(c2.index),
                      catchment_km2=sw.catchment_km2.reindex(c2.index))[["subbasin", "kind", "river_km", "catchment_km2", "eco", "chem"]]
    rounds = {2012: full2, **{y: sw[["subbasin", "kind", "river_km", "catchment_km2"]].assign(eco=sw[f"eco_{y}"], chem=sw[f"chem_{y}"]) for y in (2018, 2024)}}
    for y, d in rounds.items():
        for sub in ("DYJ", "MOV", "both"):
            for kind in ("river", "reservoir", "all"):
                k = d[((d.subbasin == sub) | (sub == "both")) & ((d.kind == kind) | (kind == "all"))]
                for label, mask in [("ecology high or good", k.eco <= 2), ("ecology moderate", k.eco == 3), ("ecology poor", k.eco == 4), ("ecology bad", k.eco == 5),
                                    ("ecology not assessed", k.eco.isna()), ("chemistry good", k.chem == 2), ("chemistry failing", k.chem == 3), ("both good", (k.eco <= 2) & (k.chem == 2)), ("all bodies", k.kind != "")]:
                    x = k[mask.fillna(False).astype(bool)]
                    t.append((y, sub, kind, label, len(x), round(100 * len(x) / len(k), 1), round(x.river_km.sum(), 1), round(100 * x.river_km.sum() / k.river_km.sum(), 1) if k.river_km.sum() else None,
                              round(x.catchment_km2.sum(), 1), round(100 * x.catchment_km2.sum() / k.catchment_km2.sum(), 1)))
    pd.DataFrame(t, columns=["round", "subbasin", "kind", "status", "n", "n_pct", "river_km", "river_km_pct", "catchment_km2", "catchment_pct"]).to_csv(OUT / "basin_totals.csv", index=False)

    # --- how often each element, substance and pressure is named
    r = []
    for sub in ("DYJ", "MOV", "both"):
        d = sw[(sw.subbasin == sub) | (sub == "both")]
        add = lambda rnd, what, key, w: r.append((rnd, sub, what, key, len(w), round(100 * len(w) / len(d), 1), round(100 * d.loc[w].catchment_km2.sum() / d.catchment_km2.sum(), 1)))
        for y, src in ((2018, f18), (2024, f24)):
            ff = src[src.wb_id.isin(d.index)]
            for what, col, part in [("failing element", "element", ff), ("pressure", "pressure", ff), ("substance", "indicator", ff[ff.element.isin(["priority_substances", "specific_pollutants"])]),
                                    ("pressure behind phosphorus", "pressure", ff[ff.element == "phosphorus"]), ("pressure behind biology", "pressure", ff[ff.element.isin(["fish", "invertebrates", "phytobenthos", "macrophytes", "phytoplankton"])])]:
                for key, w in part.groupby(col).wb_id.unique().items():
                    add(y, what, key, list(w))
        for key in VHP_COLS:
            add(2026, "significant problem", key, list(d.index.intersection(hit.index[hit[key]])))
    pd.DataFrame(r, columns=["round", "subbasin", "list", "item", "n_bodies", "bodies_pct", "catchment_pct"]).sort_values(["list", "round", "subbasin", "n_bodies"], ascending=[True, True, True, False]).to_csv(OUT / "causes.csv", index=False)
    # the plans print the same totals (tables III.2.1a, III.2.2a, III.2.2b and III.4.1 of plan and draft); stop if we do not reproduce them
    got = {"eco18 good": (sw.eco_2018 <= 2).sum(), "eco24 good": (sw.eco_2024 <= 2).sum(), "eco24 bad": (sw.eco_2024 == 5).sum(), "chem18 good": (sw.chem_2018 == 2).sum(),
           "chem24 good": (sw.chem_2024 == 2).sum(), "gw18 failing": (gw.chem_2018 == 3).sum(), "gw24 failing": (gw.chem_2024 == 3).sum(), "gw24 quantity": (gw.quantity_2024 == 3).sum()}
    want = {"eco18 good": 24, "eco24 good": 33, "eco24 bad": 18, "chem18 good": 149, "chem24 good": 123, "gw18 failing": 38, "gw24 failing": 25, "gw24 quantity": 1}
    assert got == want, (got, want)
    print("built", len(sw), "surface,", len(gw), "groundwater,", len(one), "+", len(new), "measures,", int(u.wb_id.notna().sum()), "units with a body")


REASONS = {"1": "land ownership", "2": "money", "3": "not feasible", "4": "no longer needed", "6": "moved to the next plan, changed"}  # table 2.2b


def _km(names):
    """Stream length (km) named in the title of a measure, e.g. 'ř. km 4,65 - 5,448'; several ranges are added up."""
    rng = re.compile(r"(\d+(?:[,.]\d+)?)\s*(?:-|–|až)\s*(?:ř\.?\s?km\s*)?(\d+(?:[,.]\d+)?)")

    def one(n: str):
        i = re.search(r"\bk?km\s*\d", n)
        d = [abs(float(y.replace(",", ".")) - float(x.replace(",", "."))) for x, y in rng.findall(n[i.start():])] if i else []
        d = [x for x in d if 0.05 <= x <= 45]
        return round(sum(d), 2) if d else None

    return names.map(one).astype(float)


def _group(mid: str, r) -> str:
    """Plain group of a measure from its chapter, catalogue number and name."""
    n = r["name"].lower()
    ch = int(re.findall(r"\d+", r["chapter"])[-1]) if re.search(r"\d", r["chapter"]) else 0
    if ch == 12:
        return "fish passage" if mid[6:8] == "08" or "migrační prostupnost" in n else "river restoration"
    if ch == 7:
        if "čov" in n or "čistír" in n:
            return "sewage works"
        if "odlehč" in n or "dešť" in n:
            return "storm overflows"
        return "sewers and other point sources"
    if ch == 17:
        return "flood protection"
    if ch == 19:
        if re.search(r"poldr|mokřad|tůn|rybní|nádrž|malé vodní|srážkov|retenc", n) and not re.search(r"vodovod|vodojem|úv ", n):
            return "drought: small retention and reservoirs"
        return "drought: drinking water supply"
    return {10: "contaminated sites", 15: "landscape and protected species", 18: "small retention and water regime", 8: "diffuse pollution"}.get(ch, "other general")


if __name__ == "__main__":
    {"download": download, "parse": parse, "maps": maps, "build": build}[sys.argv[1]]()
