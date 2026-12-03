"""Parse Povodí Moravy / MŽP documents (data/raw/pm/) into tidy tables in data/human/.

Usage:  python -I voda/prep/human.py [part ...]   (-I: inputs are untrusted downloads)
Parts:  reservoirs dyje vhb curated   (default: all)

Inputs are produced by `python -m voda.download.pm`. Every output row carries a
`source` (URL + page/table) and, where relevant, `quality` (quoted/derived/estimated)
and `note`. Nothing is invented: if a number is not in a document the cell is empty.
Hand-curated tables (rules, measures, transfers, planned reservoirs, reference
numbers) are defined in voda/prep/human_curated.py, each row with its quote source.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "pm"
OUT = ROOT / "data" / "human"

PMO = "https://pmo.cz"
DYJE_URL = "https://mzp.gov.cz/system/files/2025-11/OOV-P6_DD_2025_Bilance_vody_anonym-20251121.pdf"
SAP_URL = "https://sap.pmo.cz/portal/Nadrze/cz/pc/Objemy.aspx"
DIBAVOD_URL = "https://www.dibavod.cz/data/download/dib_A05_Vodni_nadrze.zip"

VHB_FILES = {  # edition (= evaluated year): (tables pdf, text pdf)
    2020: ("vhb2020-povodi-moravy-vysledkova-cast-a-grafy.pdf", "vhb2020-povodi-moravy-textova-cast.pdf"),
    2021: ("vhb2021-povodi-moravy-vysledkova-cast-tabulky-a-grafy.pdf", "vhb2021-povodi-moravy-textova-cast.pdf"),
    2022: ("vhb2022-tabulky.pdf", "vhb2022-textova-zprava.pdf"),
    2023: ("vhb2023-tabulky.pdf", "vhb2023-textova-zprava.pdf"),
    2024: ("vhb2024-tabulky.pdf", "vhb2024-textova-zprava.pdf"),
    2025: ("HVB2025_tabulky.pdf", "VHB2025_zprava.pdf"),
}
VHB_TEXT_ONLY = {
    2014: "vhb2014-textova-cast.pdf", 2015: "2016-10-13-vhb2015-textova-cast.pdf",
    2016: "vhb2016-textova-cast.pdf", 2017: "vhb2017-textova-cast.pdf",
    2018: "vhb2018-textova-cast.pdf", 2019: "vhb2019-textova-cast.pdf",
}


def vhb_url(fname: str) -> str:
    if fname.startswith(("HVB2025", "VHB2025")):
        return f"{PMO}/wp-content/uploads/2026/10/{fname}"
    return f"{PMO}/wp-content/uploads/download/{fname}"


# ---------------------------------------------------------------- helpers
def num(s) -> float | None:
    """Czech number '1 234,56' -> 1234.56 ; '-', '', None -> None."""
    if s is None:
        return None
    s = str(s).replace("\xa0", " ").strip()
    s = re.sub(r"(?<=\d) (?=\d)", "", s)
    m = re.search(r"-?\d+(?:,\d+)?", s)
    if not m:
        return None
    return float(m.group(0).replace(",", "."))


def write_csv(name: str, rows: list[dict], cols: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="raise")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})
    print(f"  wrote {p.relative_to(ROOT)} ({len(rows)} rows)")


def r3(x, nd=3):
    return None if x is None else round(x, nd)


def sub_basin_from_chp(chp: str | None) -> str | None:
    """PM dílčí povodí: 4-10..4-13 = Morava a přítoky Váhu ; 4-14..4-17 = Dyje."""
    if not chp:
        return None
    m = re.match(r"4-1(\d)", chp)
    if not m:
        return None
    return "Morava" if int(m.group(1)) <= 3 else "Dyje"


def pdf_text_pages(path: Path) -> list[str]:
    import pymupdf

    with pymupdf.open(path) as d:
        return [p.get_text() for p in d]


# ================================================================ reservoirs
VD_LABELS = [
    "Nádrž", "Tok", "Správce", "Závod", "Účel", "Uvedení do provozu",
    "Stálé nadržení", "Hladina stálého nadržení", "Zásobní prostor", "Hladina zásobního prostoru",
    "Prostor retenční ovladatelný", "Hladina retenčního ovladatelného prostoru",
    "Prostor retenční neovladatelný", "Hladina retenčního neovladatelného prostoru",
    "Celkový objem", "Typ hráze", "Kóta koruny", "Výška hráze nade dnem",
    "Počet turbín, typ", "Výkon elektrárny", "Hltnost", "Provozovatel",
    "Číslo hydrologického pořadí", "Plocha povodí", "Průměrný dlouhodobý roční průtok",
    "Neškodný odtok", "Minimální odtok", "Kraj", "Okres", "Obec", "Katastrální území",
    "Naposledy aktualizováno",
]


def parse_vd_page(path: Path) -> dict:
    import bs4

    s = bs4.BeautifulSoup(path.read_bytes(), "lxml")
    for t in s(["script", "style", "nav", "header", "footer"]):
        t.decompose()
    m = s.find("main") or s.body
    lines = [x.strip() for x in m.get_text("\n", strip=True).split("\n") if x.strip()]
    title = lines[1] if len(lines) > 1 else path.stem
    i0 = lines.index("Základní údaje") if "Základní údaje" in lines else 0
    desc = " ".join(lines[2:i0])
    d: dict = {"_title": title, "_desc": desc}
    L = lines[i0:]
    for i, ln in enumerate(L[:-1]):
        if ln in VD_LABELS and ln not in d:
            d[ln] = L[i + 1]
        if ln == "Q" and i + 2 < len(L):
            if L[i + 1] == "100":
                d["Q100"] = L[i + 2]
            elif L[i + 1] == "355d":
                d["Q355d"] = L[i + 2]
    # free-text note at the end (after 'Naposledy aktualizováno' value)
    if "Naposledy aktualizováno" in L:
        j = L.index("Naposledy aktualizováno")
        d["_tail"] = " ".join(L[j + 2:])
    return d


def parse_mw(s: str | None) -> float | None:
    """'4 x 112,5 MW' -> 450 ; '18,9 + 1,12 MW' -> 20.02 ; '1 x 6,0; 1 x 1,15; 1 x 0,56 MW'."""
    if not s:
        return None
    s = s.replace("MW", "")
    tot = 0.0
    found = False
    for part in re.split(r"[;+]", s):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"(\d+)\s*x\s*(\d+(?:,\d+)?)", part)
        if m:
            tot += int(m.group(1)) * float(m.group(2).replace(",", "."))
            found = True
        else:
            v = num(part)
            if v is not None:
                tot += v
                found = True
    return round(tot, 3) if found else None


def sap_snapshot() -> list[dict]:
    """Parse the newest sap.pmo.cz Objemy snapshot."""
    import bs4

    files = sorted((RAW / "sap").glob("objemy_*.html"))
    if not files:
        return []
    f = files[-1]
    ts = f.stem.split("_", 1)[1]
    s = bs4.BeautifulSoup(f.read_text(encoding="utf-8"), "lxml")
    rows = []
    for tr in s.find_all("tr"):
        tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(tds) >= 16 and tds[0].startswith("VD "):
            name, river, purpose, dt = tds[:4]
            vals = tds[4:16]
            v = [None if x in ("-", "") else num(x) for x in vals]
            rec = {
                "reservoir": name, "river": river, "purpose_type": purpose, "data_time_local": dt,
                "active_filled_mil_m3": v[0], "active_filled_pct": v[1],
                "active_free_mil_m3": v[2], "active_free_pct": v[3],
                "flood_ctrl_filled_mil_m3": v[4], "flood_ctrl_filled_pct": v[5],
                "flood_ctrl_free_mil_m3": v[6], "flood_ctrl_free_pct": v[7],
                "flood_unctrl_filled_mil_m3": v[8], "flood_unctrl_filled_pct": v[9],
                "flood_unctrl_free_mil_m3": v[10], "flood_unctrl_free_pct": v[11],
            }
            for k in ("active", "flood_ctrl", "flood_unctrl"):
                a, b = rec[f"{k}_filled_mil_m3"], rec[f"{k}_free_mil_m3"]
                rec[f"{k}_capacity_mil_m3"] = None if a is None or b is None else round(a + b, 3)
            rec["snapshot_utc"] = ts
            rec["source"] = f"{SAP_URL} (snapshot data/raw/pm/sap/{f.name})"
            rows.append(rec)
    return rows


def vuv_register():
    """VÚV DIBAVOD A05 'doplňující charakteristiky' (reservoir register, ~2006): dam
    coordinates SOUR_X/SOUR_Y in S-JTSK; plus A05 polygons for reservoirs without them."""
    import zipfile, tempfile
    import geopandas as gpd
    import pandas as pd

    z = RAW / "dibavod" / "dib_A05_Vodni_nadrze.zip"
    if not z.exists():
        return None, None
    tmp = Path(tempfile.mkdtemp(prefix="dib_"))
    with zipfile.ZipFile(z) as zf:
        zf.extractall(tmp)
    reg = pd.DataFrame(gpd.read_file(tmp / "A05_doplnujici_charakteristiky.dbf", encoding="cp1250"))
    reg = reg.drop(columns="geometry", errors="ignore")
    reg = reg[reg["CHP"].fillna("").str.startswith("4-1")].copy()
    pol = gpd.read_file(tmp / "A05_Vodni_nadrze.shp", encoding="cp1250")
    pol = pol[pol["NADR_GID"].notna()]
    pol["gid"] = pol["NADR_GID"].astype("int64").astype(str)
    pol = pol[pol["gid"].str.startswith("41")]
    return reg, pol


def _sjtsk_to_wgs(x, y):
    from pyproj import Transformer

    t = Transformer.from_crs("EPSG:5514", "EPSG:4326", always_xy=True)
    return t.transform(x, y)


def chp_key(chp: str | None) -> str | None:
    """'4-14-02-051' / '4-14-02-0530-1-00' -> '4-14-02-05' style 3-digit stem key."""
    if not chp:
        return None
    m = re.match(r"(4-\d\d-\d\d-\d{3})", chp.replace(" ", ""))
    return m.group(1) if m else None


# Dyje study Tab. 6 water-supply reservoirs + Morava VHB Tab. 3 surface water-supply abstractions.
DRINKING = {
    # slug: (status, note)
    "vir-i": ("yes", "Vírský oblastní vodovod (BVaK ÚV Švařec) + SV Žďársko; Dyje study Tab. 6/11"),
    "mostiste": ("yes", "SV Velké Meziříčí–Třebíč (VAS Žďár n. S.); Dyje study Tab. 6/11"),
    "nova-rise": ("yes", "ÚV Nová Říše, SV Třešť–Telč; Dyje study Tab. 6/11"),
    "hubenov": ("yes", "ÚV Hosov, Jihlava; Dyje study Tab. 6/11"),
    "landstejn": ("yes", "ÚV Staré Město p. L.; Dyje study Tab. 6/11"),
    "znojmo": ("yes", "VAS Znojmo; Dyje study Tab. 6/11"),
    "vranov": ("yes", "ÚV Štítary (VAS Třebíč/Znojmo), pontoon intake; not on the official list of water-supply reservoirs"),
    "korycany": ("yes", "SV Kyjov (VaK Hodonín); Dyje study Tab. 6/11"),
    "boskovice": ("reserve", "listed water-supply reservoir but abstraction suspended (reserve source); Dyje study p.19, pmo.cz page"),
    "frystak": ("suspended", "water-supply abstraction out of operation (pmo.cz page)"),
    "karolinka": ("yes", "ÚV Karolinka, Vsetínsko/Vlársko; VHB 2024 Morava Tab. 3"),
    "slusovice": ("yes", "Vodárna Zlín, ÚV Klečůvka; VHB 2024 Morava Tab. 3"),
    "opatovice": ("yes", "VaK Vyškov; VHB 2024 Morava Tab. 3"),
    "bojkovice": ("yes", "SV Uherský Brod (pmo.cz page)"),
    "ludkovice": ("yes", "SV Luhačovice (pmo.cz page)"),
    "letovice": ("no", "pmo.cz page: 'Odběr pitné vody Ne' (compensation releases for Březová groundwater abstraction)"),
    "luhacovice": ("no", "pmo.cz page: 'Odběr pitné vody Ne'"),
    "plumlov": ("no", "pmo.cz page: 'Odběr pitné vody Ne'"),
    "vyrovice": ("no", "pmo.cz page: 'Odběr pitné vody Ne' (irrigation)"),
}

# Drinking-water abstraction in l/s quoted on pmo.cz pages, or derived from annual volumes.
DRINK_LS = {
    "karolinka": (250, "quoted", "pmo.cz page: 'dodávku surové vody v průměrném množství 250 litrů za vteřinu'"),
    "opatovice": (round(2e6 / 3.15576e7 * 1000), "derived", "pmo.cz page: 'přibližně 2 mil. m3 vody ročně' -> l/s"),
    "hubenov": (113, "quoted", "Dyje study p.46: 'současné odběry (prům. 113 l/s)', permitted max 220 / avg 141 l/s"),
    "mostiste": (100, "quoted", "Dyje study p.45: current 100 l/s, permitted 200 l/s"),
    "nova-rise": (30, "quoted", "Dyje study p.45: current ~30 l/s, permitted 80 l/s"),
}
# Dyje study Tab. 11, 2024 abstraction (mil. m3/yr) per reservoir -> l/s (derived)
DYJE_TAB11_2024 = {
    "vir-i": (5.06 + 0.90, "BVaK Švařec 5.06 + VAS Žďár (SV Žďársko) 0.90 mil. m3 in 2024"),
    "vranov": (3.33, "VAS Třebíč – Štítary 3.33 mil. m3 in 2024"),
    "znojmo": (2.59, "VAS Znojmo 2.59 mil. m3 in 2024"),
    "landstejn": (0.64, "ČEVAK – VN Landštejn 0.64 mil. m3 in 2024"),
    "korycany": (0.83, "VaK Hodonín – VN Koryčany 0.83 mil. m3 in 2024"),
}
# Morava VHB 2024 Tab. 3 (tis. m3 in 2024)
MORAVA_TAB3_2024 = {
    "slusovice": (4047.1, "Vodárna Zlín – Slušovice (VN), RM 2024 = 4047.1 tis. m3"),
}

# VHB 2024 Tab. 11: augmented (guaranteed) outflow QN in m3/s
VHB_TAB11_QN = {
    "vranov": 3.400, "dalesice": 3.500, "nove-mlyny-dolni": 8.500, "vir-i": 2.300, "brno": 2.400,
    "mostiste": 0.400, "letovice": 0.860, "boskovice": 0.120, "vyrovice": 1.110, "landstejn": 0.062,
    "hubenov": 0.168, "nova-rise": 0.038, "korycany": 0.068,
    "opatovice": 0.137, "slusovice": 0.276, "karolinka": 0.230, "plumlov": 0.152, "nemilka": 0.087,
}

# flooded area quoted in descriptions on pmo.cz pages (approximate wording kept in note)
AREA_PATTERNS = [
    (r"zatopená plocha (?:přesahuje|dosahuje(?: téměř)?|tohoto vodního díla je téměř) ([\d ]+(?:,\d+)?)\s*(?:hektar|ha)", None),
    (r"zatopenou plochou o rozloze přes ([\d ]+) ha", None),
    (r"zatopila plochu ([\d ]+) hektar", None),
    (r"nádrž o ploše ([\d ]+) hektar", None),
]


# slug -> (regex for VÚV register NAZ_NA, regex for A05 polygon NAZ_NA); matched within the 3rd-order basin
NAME_RX = {
    "vranov": (r"vranov", r"v\.n\.vranov"), "dalesice": (r"dalešice", r"dalešice"),
    "vir-i": (r"vír i\b", r"vír i$"), "vir-ii": (r"vír ii", r"^v\.n\.vír$"),
    "nove-mlyny-dolni": (r"nové mlýny - dolní", r"nové mlýny-dolní"),
    "nove-mlyny-horni": (r"nové mlýny - horní", r"nové mlýny-horní"),
    "nove-mlyny-stredni": (r"nové mlýny - střední", r"nové mlýny-střed"),
    "brno": (r"nádrž brno", r"v\.n\.brno"), "mohelno": (r"mohelno", r"mohelno"),
    "mostiste": (r"mostiště", r"mostiště"), "letovice": (r"letovice", r"letovice"),
    "boskovice": (r"boskovice", r"boskovice"), "vyrovice": (r"výrovice", r"výrovice"),
    "landstejn": (r"landštejn", r"landštejn"), "znojmo": (r"nádrž znojmo", r"v\. ?n\. ?znojmo"),
    "korycany": (r"koryčany", r"koryčany"), "hubenov": (r"hubenov", r"hubenov"), "nova-rise": (r"nová říše", r"nová říše"),
    "novovesky": (r"novoveský", r"novoveský"), "mlynsky": (r"^mlýnský rybník", r"^mlýnský ryb"),
    "veselsky": (r"veselský", r"veselský"), "hlohovecky": (r"hlohovecký", r"hlohovecký"),
    "jaroslavicky": (r"jaroslavický dol", r"dolní jaroslavický"), "matejovsky": (r"matějovský", r"matějovský"),
    "nesyt": (r"nesyt", r"nesyt"), "stary": (r"rybník starý", r"^starý ryb"), "tesetice": (r"těšetice", r"těšetice"),
    "oleksovice": (r"oleksovice", r"oleksovice"), "jarohnevicky": (r"jarohněvický", r"jarohněvický"),
    "jevisovice": (r"jevišovice", r"jevišovice"), "olsovec": (r"olšovec", r"olšovec"),
    "vrkoc": (r"vrkoč", r"vrkoč"), "opatovice": (r"opatovice", r"opatovice"),
    "slusovice": (r"slušovice", r"slušovice"), "karolinka": (r"karolinka", r"karolinka"),
    "plumlov": (r"plumlov", r"plumlov"), "dlouhe-strane-dolni": (r"dlouhé stráně \(dolní", r"dlouhé stráně-do"),
    "dlouhe-strane-horni": (r"dlouhé stráně \(horní", r"dlouhé stráně-ho"), "nemilka": (r"nemilka", r"nemilka"),
    "frystak": (r"fryšták", r"fryšták"), "luhacovice": (r"luhačovice", r"luhačovice"),
    "bystricka": (r"bystřička", r"bystřička"), "bojkovice": (r"bojkovice", r"bojkovice"),
    "ludkovice": (r"ludkovice", r"ludkovice"), "horni-becva": (r"horní bečva", r"horní bečva"),
    "podhradsky": (r"podhradský", r"podhradský"), "moravska-trevoba": (r"třebová", r"moravská třebová"),
}


def reservoirs() -> None:
    print("[reservoirs]")
    reg, pol = vuv_register()
    sap = sap_snapshot()
    sap_names = {r["reservoir"] for r in sap}
    rows = []
    for f in sorted((RAW / "vodni_dila").glob("*.html")):
        slug = f.stem
        d = parse_vd_page(f)
        url = f"{PMO}/vodni-dila/{slug}/"
        tok = d.get("Tok", "")
        river, rkm = (tok.split(", km") + [None])[:2] if ", km" in tok else (tok, None)
        chp = d.get("Číslo hydrologického pořadí")
        name = d.get("Nádrž") or d["_title"]
        desc = d["_desc"]
        rec = {
            "name": name, "slug": slug, "river": river.strip() if river else None,
            "river_km": num(rkm), "chp": chp, "sub_basin": sub_basin_from_chp(chp),
            "year_commissioned": num(d.get("Uvedení do provozu")),
            "catchment_area_km2": num(d.get("Plocha povodí")),
            "mean_inflow_qa_m3s": num(d.get("Průměrný dlouhodobý roční průtok")),
            "q355_m3s": num(d.get("Q355d")), "q100_m3s": num(d.get("Q100")),
            "dead_storage_mil_m3": num(d.get("Stálé nadržení")),
            "dead_storage_level_m": num(d.get("Hladina stálého nadržení")),
            "active_storage_mil_m3": num(d.get("Zásobní prostor")),
            "active_storage_level_m": num(d.get("Hladina zásobního prostoru")),
            "flood_ctrl_storage_mil_m3": num(d.get("Prostor retenční ovladatelný")),
            "flood_ctrl_level_m": num(d.get("Hladina retenčního ovladatelného prostoru")),
            "flood_unctrl_storage_mil_m3": num(d.get("Prostor retenční neovladatelný")),
            "flood_unctrl_level_m": num(d.get("Hladina retenčního neovladatelného prostoru")),
            "total_volume_mil_m3": num(d.get("Celkový objem")),
            "crest_level_m": num(d.get("Kóta koruny")),
            "dam_height_m": num(d.get("Výška hráze nade dnem")),
            "min_release_m3s": num(d.get("Minimální odtok")),
            "harmless_outflow_m3s": num(d.get("Neškodný odtok")),
            "purposes": d.get("Účel"),
            "hydropower_mw": parse_mw(d.get("Výkon elektrárny")),
            "hydropower_text": d.get("Výkon elektrárny"),
            "manager": d.get("Správce"), "pm_division": d.get("Závod"),
            "operator_hpp": d.get("Provozovatel"),
            "municipality": d.get("Obec"), "district": d.get("Okres"),
            "page_updated": d.get("Naposledy aktualizováno"),
        }
        notes, quality = [], ["levels m a.s.l. Balt p.v.; volumes/flows quoted from pmo.cz page"]
        if d.get("_tail"):
            notes.append("page note: " + d["_tail"][:200])
        # flooded area from description
        for pat, _ in AREA_PATTERNS:
            m = re.search(pat, desc)
            if m:
                rec["flooded_area_ha"] = num(m.group(1))
                rec["flooded_area_quality"] = "quoted"
                rec["flooded_area_note"] = "approximate, from page description: '" + m.group(0)[:80] + "'"
                break
        # drinking water
        st = DRINKING.get(slug)
        p = (rec["purposes"] or "").lower()
        if st:
            rec["drinking_water"], dn = st
        elif "vodárensk" in p:
            rec["drinking_water"], dn = "yes", "purpose on pmo.cz page"
        else:
            rec["drinking_water"], dn = "no", "no water-supply purpose listed on pmo.cz page"
        ls = None
        if slug in DRINK_LS:
            ls, q, n = DRINK_LS[slug]
            rec["drinking_abstraction_ls"], rec["drinking_abstraction_quality"] = ls, q
            dn = (dn + "; " if dn else "") + n
        elif slug in DYJE_TAB11_2024:
            v, n = DYJE_TAB11_2024[slug]
            rec["drinking_abstraction_ls"] = round(v * 1e6 / 3.16224e7 * 1000)
            rec["drinking_abstraction_quality"] = "derived"
            dn = (dn + "; " if dn else "") + "Dyje study Tab. 11: " + n + " -> l/s (2024 is a leap year)"
        elif slug in MORAVA_TAB3_2024:
            v, n = MORAVA_TAB3_2024[slug]
            rec["drinking_abstraction_ls"] = round(v * 1e3 / 3.16224e7 * 1000)
            rec["drinking_abstraction_quality"] = "derived"
            dn = (dn + "; " if dn else "") + "VHB 2024 Morava Tab. 3: " + n + " -> l/s"
        rec["drinking_water_note"] = dn
        if slug in VHB_TAB11_QN:
            rec["augmented_outflow_qn_m3s"] = VHB_TAB11_QN[slug]
        # operator: dam owner/manager
        rec["operator"] = rec["manager"] if rec["manager"] not in (None, "-") else None
        # SAP listing
        sapn = [n for n in sap_names if n.lower().startswith(("vd " + name.split(" –")[0]).lower()[:12])]
        rec["in_sap_volume_table"] = "yes" if sapn else "no"
        # coordinates: VÚV register dam point (name + basin match), else A05 polygon
        lon = lat = None
        basin = re.sub(r"\D", "", chp or "")[:5]  # e.g. 41402 for 4-14-02
        rx_reg, rx_pol = NAME_RX.get(slug, (None, None))
        if reg is not None and rx_reg and basin:
            cand = reg[reg["CHP"].fillna("").str.replace("-", "").str[:5] == basin]
            cand = cand[cand["NAZ_NA"].fillna("").str.contains(rx_reg, flags=re.I, regex=True)]
            cand = cand[cand["SOUR_X"].notna()]
            if len(cand):
                x, y = num(cand.iloc[0]["SOUR_X"]), num(cand.iloc[0]["SOUR_Y"])
                if x and y:
                    lon, lat = _sjtsk_to_wgs(x, y)
                    rec["coord_quality"] = "derived"
                    rec["coord_note"] = (f"dam point SOUR_X/Y of VÚV DIBAVOD A05 register entry "
                                         f"'{cand.iloc[0]['NAZ_NA']}' (~2006), S-JTSK->WGS84")
        g = None
        if pol is not None and rx_pol and basin:
            cand = pol[(pol["gid"].str[:5] == basin)
                       & pol["NAZ_NA"].fillna("").str.contains(rx_pol, flags=re.I, regex=True)]
            if len(cand):
                g = cand.sort_values("PLOCHA_M2", ascending=False).iloc[0]
        if g is not None:
            if lon is None:
                c = g.geometry.representative_point()
                lon, lat = _sjtsk_to_wgs(c.x, c.y)
                rec["coord_quality"] = "estimated"
                rec["coord_note"] = (f"point inside DIBAVOD A05 water polygon '{g['NAZ_NA']}' (reservoir, "
                                     "not the dam itself)")
            if rec.get("flooded_area_ha") is None:
                rec["flooded_area_ha"] = round(g["PLOCHA_M2"] / 1e4, 1)
                rec["flooded_area_quality"] = "derived"
                rec["flooded_area_note"] = (f"area of DIBAVOD A05 mapped water polygon '{g['NAZ_NA']}' (ZABAGED, ~2009), "
                                            "not at a defined storage level")
        rec["lon"], rec["lat"] = r3(lon, 5), r3(lat, 5)
        rec["source"] = url + (" ; coords/area: " + DIBAVOD_URL if (lon or g is not None) else "")
        rec["quality"] = "quoted"
        rec["note"] = "; ".join(quality + notes)
        rows.append(rec)
    cols = ["name", "slug", "river", "river_km", "sub_basin", "chp", "lon", "lat", "coord_quality", "coord_note",
            "year_commissioned", "catchment_area_km2", "mean_inflow_qa_m3s", "q355_m3s", "q100_m3s",
            "dead_storage_mil_m3", "dead_storage_level_m", "active_storage_mil_m3", "active_storage_level_m",
            "flood_ctrl_storage_mil_m3", "flood_ctrl_level_m", "flood_unctrl_storage_mil_m3", "flood_unctrl_level_m",
            "total_volume_mil_m3", "crest_level_m", "dam_height_m",
            "flooded_area_ha", "flooded_area_quality", "flooded_area_note",
            "min_release_m3s", "harmless_outflow_m3s", "augmented_outflow_qn_m3s",
            "purposes", "drinking_water", "drinking_abstraction_ls", "drinking_abstraction_quality", "drinking_water_note",
            "hydropower_mw", "hydropower_text", "operator", "operator_hpp", "pm_division", "municipality", "district",
            "in_sap_volume_table", "page_updated", "source", "quality", "note"]
    rows.sort(key=lambda r: (r["sub_basin"] or "", -(r["active_storage_mil_m3"] or 0)))
    write_csv("reservoirs.csv", rows, cols)
    scols = ["snapshot_utc", "reservoir", "river", "purpose_type", "data_time_local",
             "active_capacity_mil_m3", "active_filled_mil_m3", "active_filled_pct", "active_free_mil_m3", "active_free_pct",
             "flood_ctrl_capacity_mil_m3", "flood_ctrl_filled_mil_m3", "flood_ctrl_filled_pct", "flood_ctrl_free_mil_m3",
             "flood_ctrl_free_pct", "flood_unctrl_capacity_mil_m3", "flood_unctrl_filled_mil_m3",
             "flood_unctrl_filled_pct", "flood_unctrl_free_mil_m3", "flood_unctrl_free_pct", "source"]
    write_csv("reservoir_state_snapshot.csv", sap, scols)

# ================================================================ Dyje study (OOV-P6)
DYJE_PDF = RAW / "mzp" / "OOV-P6_DD_2025_Bilance_vody_anonym-20251121.pdf"
YEAR_RX = re.compile(r"^(19|20)\d\d$")
NUM_RX = re.compile(r"^-?\d[\d ]*(?:,\d+)?$")


def _tokens(path: Path) -> list[tuple[str, int]]:
    """All non-empty text lines of a PDF as (token, 1-based page)."""
    out = []
    for i, t in enumerate(pdf_text_pages(path), 1):
        out += [(ln.strip(), i) for ln in t.splitlines() if ln.strip()]
    return out


def _find(tok, title_rx: str, start: int = 0) -> int:
    rx = re.compile(title_rx)
    for i in range(start, len(tok)):
        if rx.search(tok[i][0]):
            return i
    raise ValueError(title_rx)


def _year_rows(tok, i0: int, ncol: int, stop_rx: str = r"^Tab\. \d+:") -> dict:
    """Rows 'YYYY v1 .. vn' (also 'prům.') after a table title, until the next title."""
    rows, i = {}, i0 + 1
    while i < len(tok) and not re.match(stop_rx, tok[i][0]):
        t = tok[i][0]
        if (YEAR_RX.match(t) or t == "prům.") and i + ncol < len(tok):
            vals = [tok[i + k][0] for k in range(1, ncol + 1)]
            if all(NUM_RX.match(v) for v in vals):
                rows[t] = ([num(v) for v in vals], tok[i][1])
                i += ncol
        i += 1
    return rows


def _named_rows(tok, i0: int, ncol: int, stop_rx: str) -> list:
    """Rows 'name v1..vn' (name = non-numeric token) until stop_rx; tracks 'vodárenské:'/'jiné:'."""
    out, grp, i = [], None, i0 + 1
    while i < len(tok) and not re.search(stop_rx, tok[i][0]):
        t = tok[i][0]
        if t.endswith(":") and len(t) < 15:
            grp = t[:-1]
        elif not NUM_RX.match(t) and i + ncol < len(tok):
            vals = [tok[i + k][0] for k in range(1, ncol + 1)]
            if all(NUM_RX.match(v) for v in vals):
                out.append((t, grp, [num(v) for v in vals], tok[i][1]))
                i += ncol
        i += 1
    return out


def dyje() -> None:
    tok = _tokens(DYJE_PDF)
    src = lambda tab, pg: f"{DYJE_URL} p.{pg} {tab}"
    # ---- abstractions by year
    t9 = _year_rows(tok, _find(tok, r"^Tab\. 9: Porovnání odběrů"), 2)
    t10 = _year_rows(tok, _find(tok, r"^Tab\. 10: Přehled sumárních"), 5)
    t13 = _year_rows(tok, _find(tok, r"^Tab\. 13: Přehled odběrů povrchové"), 5)
    t14 = _year_rows(tok, _find(tok, r"^Tab\. 14: Přehled odběrů podzemní"), 5)
    # Graf 6 (irrigation, chart labels): 23 ground values on one line, then 23 surface labels
    ig = _find(tok, r"^Graf 6: Porovnáním", _find(tok, r"^Tab\. 10:"))
    j = next(k for k in range(ig, ig + 200) if re.match(r"^(\d,\d\d ){10,}", tok[k][0]))
    gw_irr = [num(v) for v in tok[j][0].split()]
    sw_irr, k = [], j + 1
    while len(sw_irr) < 23:
        sw_irr += [num(v) for v in tok[k][0].split()]
        k += 1
    assert len(gw_irr) == 23 and len(sw_irr) == 23, (len(gw_irr), len(sw_irr))
    g6pg = tok[j][1]
    sectors = ["public_supply", "agriculture", "industry_energy", "other", "total"]
    rows = []
    for y in range(2002, 2025):
        ys = str(y)
        r = {"year": y, "sub_basin": "Dyje (PM study area)"}
        r["groundwater_mil_m3"], r["surface_water_mil_m3"] = t9[ys][0]
        for pre, tab in (("total", t10), ("sw", t13), ("gw", t14)):
            for s_, v in zip(sectors, tab[ys][0]):
                r[f"{pre}_{s_}_mil_m3"] = v
        r["sw_irrigation_mil_m3"] = sw_irr[y - 2002]
        r["gw_irrigation_mil_m3"] = gw_irr[y - 2002]
        r["source"] = (f"{DYJE_URL} Tab.9 p.{t9[ys][1]}, Tab.10 p.{t10[ys][1]}, Tab.13 p.{t13[ys][1]}, "
                       f"Tab.14 p.{t14[ys][1]}, Graf 6 p.{g6pg} (chart labels)")
        r["quality"] = "quoted"
        r["note"] = ("discharges not given in the study (see abstractions_morava_by_year.csv for VHB VYP totals); "
                     "excludes Lesy CR EHO->floodplain-forest diversion (in VHB POV)")
        rows.append(r)
    cols = ["year", "sub_basin", "groundwater_mil_m3", "surface_water_mil_m3"] + \
        [f"{p}_{s}_mil_m3" for p in ("total", "sw", "gw") for s in sectors] + \
        ["sw_irrigation_mil_m3", "gw_irrigation_mil_m3", "source", "quality", "note"]
    write_csv("abstractions_dyje_by_year.csv", rows, cols)
    r24 = rows[-1]
    chk = {"total": (r24["total_total_mil_m3"], 148.48), "sw": (r24["surface_water_mil_m3"], 89.52),
           "gw": (r24["groundwater_mil_m3"], 58.96), "pub": (r24["total_public_supply_mil_m3"], 72.32),
           "agr": (r24["total_agriculture_mil_m3"], 20.98), "ind": (r24["total_industry_energy_mil_m3"], 54.25),
           "oth": (r24["total_other_mil_m3"], 0.93)}
    bad = {k: v for k, v in chk.items() if abs(v[0] - v[1]) > 1e-6}
    print("  sanity Dyje 2024:", "OK" if not bad else f"MISMATCH {bad}")
    for r in rows:  # internal consistency
        if abs(r["groundwater_mil_m3"] + r["surface_water_mil_m3"] - r["total_total_mil_m3"]) > 0.02:
            print("  warn: Tab9 sum != Tab10 total", r["year"])

    # ---- largest abstractors 2014-2024 (+ outlook 2029, permitted)
    out = []
    for tab, kind, rx, stop in (("Tab.11", "POV", r"^Tab\. 11: Přehled nejvýznam", r"^Tab\. 12:"),
                                ("Tab.12", "POD", r"^Tab\. 12: Přehled nejvýznam", r"^3\.4 Souhrn")):
        for name, grp, vals, pg in _named_rows(tok, _find(tok, rx), 13, stop):
            r = {"name": name.strip(), "kind": kind,
                 "purpose": {"vodárenské": "public_supply", "jiné": "other"}.get(grp, grp)}
            for y, v in zip(range(2014, 2025), vals[:11]):
                r[f"y{y}_mil_m3"] = v
            r["outlook_2029_mil_m3"], r["permitted_mil_m3"] = vals[11], vals[12]
            r["source"], r["quality"] = src(tab, pg), "quoted"
            out.append(r)
    cols = ["name", "kind", "purpose"] + [f"y{y}_mil_m3" for y in range(2014, 2025)] + \
        ["outlook_2029_mil_m3", "permitted_mil_m3", "source", "quality"]
    write_csv("major_users_dyje_series.csv", out, cols)

    # ---- profiles: Tab 18 (MZP, Pt real), Tab 21 (Pt at permitted), Tab 20 (permit use), Tab 23 (DBC)
    prof = {}
    for tab, rx, key in (("Tab.18", r"^Tab\. 18: Přehled profilů", "pt_real_pct"),
                         ("Tab.21", r"^Tab\. 21: Zabezpečenosti", "pt_permitted_pct")):
        i = _find(tok, rx)
        i = _find(tok, r"^Pt \(%\)$", i) + 1
        while True:
            a, b, c, d = (tok[i + k][0] for k in range(4))
            if not (NUM_RX.match(c) and NUM_RX.match(d)) or NUM_RX.match(a):
                if re.match(r"^\d+$", a) or "Vodní bilance" in a:  # page header lines
                    i += 1
                    continue
                break
            p = prof.setdefault(a, {"profile": a, "river": b})
            p["mzp_study_m3s"] = num(c)
            p[key] = num(d)
            p.setdefault("src", []).append(f"{tab} p.{tok[i][1]}")
            i += 4
    i = _find(tok, r"^Tab\. 20: Využití povolení")
    for name in list(prof):
        for k in range(i, i + 200):
            if tok[k][0] == name:
                v = [tok[k + m][0] for m in (1, 2, 3)]
                prof[name]["permit_use_pov_pct"], prof[name]["permit_use_pod_pct"], \
                    prof[name]["permit_use_vyp_pct"] = (num(x) for x in v)
                prof[name]["src"].append(f"Tab.20 p.{tok[k][1]}")
                break
    i = _find(tok, r"^Tab\. 23: Přehled bilančních")
    dbc = {}
    for k in range(i, i + 80):
        if re.match(r"^\d{4}$", tok[k][0]) and not re.match(r"^\d", tok[k + 1][0]):
            dbc[tok[k + 1][0]] = int(tok[k][0])
    write_json_tmp = {"prof": prof, "dbc": dbc}
    global _DYJE_PROFILES
    _DYJE_PROFILES = write_json_tmp
    print(f"  Dyje study profiles: {len(prof)} (Tab.18/21), DBC ids: {len(dbc)}")


_DYJE_PROFILES: dict = {}

# ================================================================ VHB (Vodohospodářská bilance)
VHB_DIR = RAW / "vhb"
TAB_RX = re.compile(r"(Morava|Dyje)\s*-\s*Tabulka\s*(\d+)(?:/(\d+))?")
MONTHS = ["leden", "únor", "březen", "duben", "květen", "červen", "červenec", "srpen", "září", "říjen",
          "listopad", "prosinec"]


def vhb_table_pages(pdf: Path) -> dict:
    """{(basin, table, sub): [0-based page, ...]} from the 'Morava - Tabulka 18/3' page labels."""
    idx: dict = {}
    for i, t in enumerate(pdf_text_pages(pdf)):
        for b, tb, sb in set(TAB_RX.findall(t)):
            idx.setdefault((b, int(tb), int(sb) if sb else None), []).append(i)
    return idx


def _vhb_totals(edition: int, fname: str) -> list[dict]:
    """5-year blocks 'rok YYYY / count / volume x3' (POD, POV, VYP) - first Morava, then Dyje."""
    pages = pdf_text_pages(VHB_DIR / fname)
    numrx = r"\s*([\d ]+|-)\s*\n\s*([\d,]+|-)\s*\n"
    pat = re.compile(r"rok (20\d\d)\s*\n" + numrx * 3)
    hits = []
    for pg, t in enumerate(pages, 1):
        hits += [(pg, m.groups()) for m in pat.finditer(t)]
    if len(hits) != 10:
        print(f"  warn: VHB {edition} totals: {len(hits)} blocks (expected 10)")
    out = []
    for k, (pg, g) in enumerate(hits[:10]):
        basin = "Morava" if k < 5 else "Dyje"
        r = {"sub_basin": basin, "year": int(g[0]), "category": "all", "edition": edition}
        for j, v in enumerate(("pod", "pov", "vyp")):
            r[f"{v}_count"] = num(g[1 + 2 * j])
            r[f"{v}_mil_m3"] = num(g[2 + 2 * j])
        r["source"] = f"{vhb_url(fname)} p.{pg} (Přehled podle let)"
        out.append(r)
    nace = [(pg, m.start()) for pg, t in enumerate(pages, 1) for m in re.finditer("Přehled podle druhu užívání", t)]
    labels = [("public_water_supply", r"Vodárenství"), ("public_sewerage", r"Veřejné\s+kanalizace"),
              ("agriculture", r"Zemědělství"), ("energy", r"Energetika"), ("industry", r"Průmysl"),
              ("other", r"Jiné"), ("total", r"Celkem")]
    X = r"\s+([\d,]+|-)"
    for k, (pg, pos) in enumerate(nace[:2]):
        seg = re.sub(r"\s+", " ", pages[pg - 1][pos:pos + 1500])
        for cat, lab in labels:
            m = re.search(lab + X * 3, seg)
            if not m:
                print(f"  warn: NACE {edition} {cat} not found")
                continue
            r = {"sub_basin": "Morava" if k == 0 else "Dyje", "year": edition, "category": cat,
                 "edition": edition, "source": f"{vhb_url(fname)} p.{pg} (Přehled podle druhu užívání vody, CZ NACE)"}
            for v, x in zip(("pod", "pov", "vyp"), m.groups()):
                r[f"{v}_mil_m3"] = 0.0 if x == "-" else num(x)
            out.append(r)
    return out


def _vhb_profiles(edition: int, pdf: Path, idx: dict) -> tuple[list, list]:
    """Tab.18/x pages: header (Qa, Q330/355/364, MZP, DBC, HyPo) + monthly rows."""
    import pdfplumber

    keep = {"QMO": "QMO", "POD": "users_POD", "POV": "users_POV", "VYP": "users_VYP", "VYPP": "users_VYPP",
            "celkem": "users_total", "ZPNC": "ZPNC", "ZPR": "ZPR", "QMN": "QMN", "QMP": "QMP", "QMM": "QMM",
            "QMX": "QMX"}
    heads, long = [], []
    pages = sorted({(b, sb, pg) for (b, tb, sb), pgs in idx.items() if tb == 18 and sb and sb >= 2 for pg in pgs})
    with pdfplumber.open(pdf) as doc:
        for b, sb, pg in pages:
            page = doc.pages[pg]
            txt = page.extract_text() or ""
            g = lambda rx: (re.search(rx, txt) or [None, None])[1]
            prof = g(r"Profil:\s*(.+?)\s+DBC:")
            if not prof:
                continue
            src = f"{vhb_url(pdf.name)} p.{pg + 1} ({b} - Tabulka 18/{sb})"
            h = {"edition": edition, "sub_basin": b, "profile": prof.strip(), "dbc": g(r"DBC:\s*(\d+)"),
                 "chp": g(r"HyPo:\s*([\d-]+)"), "river": (g(r"Tok:\s*(.+?)\s+km:") or "").strip(),
                 "river_km": num(g(r"km:\s*([\d,]+)")), "qa_m3s": num(g(r"Qa:\s*([\d,]+)")),
                 "q330_m3s": num(g(r"Q330:\s*([\d,]+)")), "q355_m3s": num(g(r"Q355:\s*([\d,]+)")),
                 "q364_m3s": num(g(r"Q364:\s*([\d,]+)")), "mzp_m3s": num(g(r"MZP:\s*([\d,]+)")), "source": src}
            heads.append(h)
            for t in page.extract_tables():
                for row in t:
                    if not row or len(row) < 15:
                        continue
                    lab, code = (row[0] or ""), (row[1] or "").strip()
                    var = None
                    if lab.startswith("bilanční stav"):
                        var = "balance_state"
                    elif lab.startswith("vliv uživatelů"):
                        var = keep.get(lab.split()[-1])
                    elif code in keep and not code.startswith("v %"):
                        var = keep[code]
                    if not var:
                        continue
                    for m, cell in enumerate(row[2:14], 1):
                        if var == "balance_state":
                            mm = re.search(r"BS(\d)", cell or "")
                            v = int(mm.group(1)) if mm else None
                        else:
                            v = num(cell)
                        if v is None:
                            continue
                        long.append({"edition_year": edition, "sub_basin": b, "profile": h["profile"],
                                     "dbc": h["dbc"], "month": m, "variable": var, "value": v,
                                     "unit": "class 1-5" if var == "balance_state" else "m3/s", "source": src})
    return heads, long


def _vhb_tab14(edition: int, pdf: Path, idx: dict) -> list[dict]:
    import pdfplumber

    out = []
    with pdfplumber.open(pdf) as doc:
        for b in ("Morava", "Dyje"):
            for pg in idx.get((b, 14, None), []):
                last = None
                for t in doc.pages[pg].extract_tables():
                    for row in t:
                        if len(row) < 10 or row[5] not in ("1991-2020", "1931-1980"):
                            continue
                        if row[0]:
                            last = {"edition": edition, "sub_basin": b, "profile": row[0].replace("\n", " ").strip(),
                                    "dbc": row[1], "chp": row[2], "river": row[3], "river_km": num(row[4]),
                                    "source": f"{vhb_url(pdf.name)} p.{pg + 1} ({b} - Tabulka 14)"}
                            out.append(last)
                        per = "9120" if row[5] == "1991-2020" else "3180"
                        for k, c in zip(("q330", "q355", "q364", "mzp"), row[6:10]):
                            last[f"{k}_{per}_m3s"] = num(c)
    return out


def _vhb_users(edition: int, pdf: Path, idx: dict) -> list[dict]:
    """Tab.1-4 (largest POD/POV, water supply vs other) and Tab.7 (largest discharges)."""
    import pdfplumber

    kinds = {1: ("POD", "public_supply"), 2: ("POD", "other"), 3: ("POV", "public_supply"),
             4: ("POV", "other"), 7: ("VYP", "discharge")}
    out = []
    with pdfplumber.open(pdf) as doc:
        for b in ("Morava", "Dyje"):
            for tb, (kind, purpose) in kinds.items():
                for pg in sorted(set(idx.get((b, tb, None), []))):
                    for t in doc.pages[pg].extract_tables():
                        if not t or not t[0] or not t[0][0]:
                            continue
                        hdr = [(c or "").replace("\n", " ") for c in t[0]]
                        try:
                            i_prev = next(i for i, c in enumerate(hdr) if re.match(r"RM \d{4}", c))
                        except StopIteration:
                            continue
                        i_cur = i_prev + 13
                        for row in t[3:]:
                            if len(row) <= i_cur or num(row[i_cur]) is None or not row[0]:
                                continue
                            r = {"edition_year": edition, "sub_basin": b, "vhb_table": tb, "kind": kind,
                                 "purpose": purpose, "name": row[0].replace("\n", " ").strip(),
                                 "prev_year_tis_m3": num(row[i_prev]), "year_tis_m3": num(row[i_cur]),
                                 "source": f"{vhb_url(pdf.name)} p.{pg + 1} ({b} - Tabulka {tb})"}
                            for m in range(12):
                                r[f"m{m + 1:02d}_tis_m3"] = num(row[i_prev + 1 + m])
                            if kind == "POD":
                                r["hgr"], r["chp"] = row[1], row[2]
                            elif kind == "POV":
                                col = lambda key: next((i for i, c in enumerate(hdr) if key in c), None)
                                r["source_type"] = row[1]
                                if col("úpravny") is not None:
                                    r["treatment_plant"] = (row[col("úpravny")] or "").replace("\n", " ")
                                r["river"] = (row[col("toku")] or "").replace("\n", " ")
                                r["river_km"] = num(row[col("říční km")])
                            else:
                                r["river"], r["river_km"] = (row[1] or "").replace("\n", " "), num(row[2])
                                r["origin"] = row[-1]
                            out.append(r)
    return out


def _vhb_transfers(edition: int, pdf: Path, idx: dict) -> list[dict]:
    import pdfplumber

    out = []
    with pdfplumber.open(pdf) as doc:
        for b in ("Morava", "Dyje"):
            for pg in idx.get((b, 12, None), []):
                page = doc.pages[pg]
                notes = dict(re.findall(r"(?:Poznámky:\s*)?\b([A-E]) - (.+)", page.extract_text() or ""))
                for t in page.extract_tables():
                    for k in range(len(t) - 1):
                        a, z = t[k], t[k + 1]
                        if len(a) < 9 or not a[0] or a[0].startswith("název") or a[0] is None:
                            continue
                        if num(a[6]) is None:
                            continue
                        out.append({"edition": edition, "sub_basin": b, "name": a[0].replace("\n", " "),
                                    "from_profile": a[1], "from_chp": a[2], "from_river": a[3], "from_river_km": num(a[4]),
                                    "to_profile": z[1], "to_chp": z[2], "to_river": z[3], "to_river_km": num(z[4]),
                                    "length_km": num(a[5]), "capacity_m3s": num(a[6]),
                                    "mean_annual_mil_m3": num(a[7]), "mean_annual_text": a[7],
                                    "type": a[8], "type_note": notes.get(a[8] or "", ""),
                                    "source": f"{vhb_url(pdf.name)} p.{pg + 1} ({b} - Tabulka 12)"})
    return out


def vhb() -> None:
    tot = []
    for ed, f in sorted({**VHB_TEXT_ONLY, **{e: v[1] for e, v in VHB_FILES.items()}}.items()):
        tot += _vhb_totals(ed, f)
    # keep for every (basin, year, category=all) the most recent edition; NACE rows are per edition
    best = {}
    for r in tot:
        if r["category"] == "all":
            k = (r["sub_basin"], r["year"])
            prev = best.get(k)
            if prev:
                diffs = [v for v in ("pod_mil_m3", "pov_mil_m3", "vyp_mil_m3") if prev[v] != r[v]]
                if diffs and r["edition"] > prev["edition"]:
                    r["note"] = (f"revised vs edition {prev['edition']}: " +
                                 ", ".join(f"{v} {prev[v]}->{r[v]}" for v in diffs))
            if not prev or r["edition"] > prev["edition"]:
                if prev and "note" in prev and "note" not in r:
                    r["note"] = prev["note"]
                best[k] = r
    rows = sorted(best.values(), key=lambda r: (r["sub_basin"] != "Morava", r["year"])) + \
        sorted([r for r in tot if r["category"] != "all"], key=lambda r: (r["sub_basin"] != "Morava", r["year"]))
    for r in rows:
        r["quality"] = "quoted"
    cols = ["sub_basin", "year", "category", "pod_count", "pod_mil_m3", "pov_count", "pov_mil_m3",
            "vyp_count", "vyp_mil_m3", "edition", "source", "quality", "note"]
    write_csv("abstractions_morava_by_year.csv", rows, cols)

    heads, long, t14, users, trans = [], [], [], [], []
    for ed, (tabf, _) in sorted(VHB_FILES.items()):
        pdf = VHB_DIR / tabf
        idx = vhb_table_pages(pdf)
        h, l = _vhb_profiles(ed, pdf, idx)
        heads += h
        long += l
        t14 += _vhb_tab14(ed, pdf, idx)
        if ed >= 2024:
            users += _vhb_users(ed, pdf, idx)
        trans += _vhb_transfers(ed, pdf, idx)
        print(f"  VHB {ed}: {len(h)} profile pages, {len(l)} monthly values, tab14 rows so far {len(t14)}")
    # wide per profile-month (the long form edition x profile x month x variable is ~5 MB)
    wide: dict = {}
    for r in long:
        k = (r["edition_year"], r["sub_basin"], r["dbc"], r["profile"], r["month"])
        w = wide.setdefault(k, {"edition_year": k[0], "sub_basin": k[1], "dbc": k[2], "profile": k[3],
                                "month": k[4], "source": r["source"]})
        w[r["variable"] if r["variable"] == "balance_state" else r["variable"] + "_m3s"] = r["value"]
    vcols = ["QMO", "QMN", "users_POD", "users_POV", "users_VYP", "users_VYPP", "users_total", "ZPNC", "ZPR",
             "QMP", "QMM", "QMX"]
    write_csv("vhb_profiles.csv", list(wide.values()),
              ["edition_year", "sub_basin", "dbc", "profile", "month", "balance_state"] +
              [v + "_m3s" for v in vcols] + ["source"])
    write_csv("vhb_profile_headers.csv", heads, ["edition", "sub_basin", "profile", "dbc", "chp", "river", "river_km",
                                                 "qa_m3s", "q330_m3s", "q355_m3s", "q364_m3s", "mzp_m3s", "source"])
    ucols = ["edition_year", "sub_basin", "vhb_table", "kind", "purpose", "name", "hgr", "chp", "source_type",
             "treatment_plant", "river", "river_km", "origin", "prev_year_tis_m3", "year_tis_m3"] + \
        [f"m{m:02d}_tis_m3" for m in range(1, 13)] + ["source"]
    write_csv("major_users.csv", users, ucols)
    global _VHB_T14, _VHB_TRANS
    _VHB_T14, _VHB_TRANS = t14, trans
    mzp_profiles()


_VHB_T14: list = []
_VHB_TRANS: list = []


def mzp_profiles() -> None:
    """Latest-edition VHB Tab.14 (both sub-basins) joined with Dyje-study Tab.18/20/21 and ČHMÚ coordinates."""
    if not _DYJE_PROFILES:
        dyje()
    latest = max(r["edition"] for r in _VHB_T14)
    rows = [dict(r) for r in _VHB_T14 if r["edition"] == latest]
    # ČHMÚ station coordinates by DBC (6-digit = 4-digit DBC + '00')
    coords = {}
    meta = sorted((ROOT / "data" / "raw" / "chmi" / "hydrology" / "recent" / "metadata").glob("meta1-*.json"))
    if meta:
        import json

        d = json.loads(meta[-1].read_text(encoding="utf-8"))["data"]["data"]
        hdr = d["header"].split(",")
        for v in d["values"]:
            x = dict(zip(hdr, v))
            coords[x["DBC"]] = (x["GEOGR2"], x["GEOGR1"], x["STATION_NAME"], meta[-1].name)
    prof, dbc_study = _DYJE_PROFILES["prof"], _DYJE_PROFILES["dbc"]
    norm = lambda s: re.sub(r"[^a-z]", "", __import__("unicodedata").normalize("NFKD", s.lower())
                            .encode("ascii", "ignore").decode())
    study_by_norm = {norm(k): v for k, v in prof.items()}
    alias = {"vir": "virpodvyrovnadrzi", "brno": "brnoporici", "ladna": "breclavladna",
             "zidlochovicesvratka": "zidlochovice"}
    matched = set()
    for r in rows:
        r["dbc"] = int(r["dbc"]) if r["dbc"] else None
        c = coords.get(f"{r['dbc']:04d}00") if r["dbc"] else None
        if c:
            r["lon"], r["lat"] = c[0], c[1]
            r["coord_quality"] = "derived"
            r["coord_note"] = f"ČHMÚ gauging station {c[2]} ({c[3]}); profile assumed at the gauge"
        else:
            r["coord_quality"] = ""
            r["coord_note"] = "computed profile (no gauge) or DBC not in ČHMÚ metadata"
        n = norm(r["profile"].rstrip("*"))
        for k, v in study_by_norm.items():
            if k in matched:
                continue
            if alias.get(k, k) == n and r["sub_basin"] == "Dyje" and not (n == "zidlochovice" and r["river"] != "Svratka"):
                r["study_profile"] = v["profile"]
                r["mzp_study_m3s"] = v.get("mzp_study_m3s")
                for f in ("pt_real_pct", "pt_permitted_pct", "permit_use_pov_pct", "permit_use_pod_pct",
                          "permit_use_vyp_pct"):
                    r[f] = v.get(f)
                r["source"] += f"; {DYJE_URL} " + ", ".join(v["src"])
                matched.add(k)
                break
        r["quality"] = "quoted"
        r["note"] = "* in name = computed profile (no direct measurement)" if r["profile"].endswith("*") else ""
    miss = set(study_by_norm) - matched
    if miss:
        print("  warn: study profiles not matched to VHB Tab.14:", miss)
    cols = ["sub_basin", "profile", "dbc", "chp", "river", "river_km", "lon", "lat", "coord_quality", "coord_note",
            "q330_9120_m3s", "q355_9120_m3s", "q364_9120_m3s", "mzp_9120_m3s",
            "q330_3180_m3s", "q355_3180_m3s", "q364_3180_m3s", "mzp_3180_m3s",
            "study_profile", "mzp_study_m3s", "pt_real_pct", "pt_permitted_pct",
            "permit_use_pov_pct", "permit_use_pod_pct", "permit_use_vyp_pct", "edition", "source", "quality", "note"]
    write_csv("mzp_profiles.csv", rows, cols)

# ================================================================ curated + VHB transfers / HGR
def _vhb_hgr(edition: int, pdf: Path, idx: dict) -> list[dict]:
    """Tab.24: groundwater abstraction per hydrogeological region vs natural resources (PZ), monthly l/s."""
    import pdfplumber

    out = []
    with pdfplumber.open(pdf) as doc:
        for b in ("Morava", "Dyje"):
            for pg in idx.get((b, 24, None), []):
                for t in doc.pages[pg].extract_tables():
                    for row in t:
                        if len(row) < 17 or not re.match(r"^\d{4}$", (row[0] or "").strip()):
                            continue
                        r = {"edition": edition, "sub_basin": b, "hgr": row[0], "name": (row[1] or "").replace("\n", " "),
                             "abstraction_tis_m3": num(row[2]), "abstraction_mean_ls": num(row[3]),
                             "natural_resource_pz_ls": num(row[16]),
                             "source": f"{vhb_url(pdf.name)} p.{pg + 1} ({b} - Tabulka 24)"}
                        for m in range(12):
                            r[f"pz_m{m + 1:02d}_ls"] = num(row[4 + m])
                        out.append(r)
    return out


def curated() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import human_curated as hc

    for name, (rows, cols) in hc.ALL.items():
        write_csv(name, rows, cols)
    # transfers: curated + VHB Tab.12 (all editions; one row per transfer from the latest edition, changes noted)
    if not _VHB_TRANS:
        for ed, (tabf, _) in sorted(VHB_FILES.items()):
            pdf = VHB_DIR / tabf
            _VHB_TRANS.extend(_vhb_transfers(ed, pdf, vhb_table_pages(pdf)))
    latest: dict = {}
    raw: dict = {}
    for r in sorted(_VHB_TRANS, key=lambda r: r["edition"]):
        k = (r["name"], r["from_chp"], r["to_river"])  # Teplý járek is listed in both sub-basin tables
        prev, praw = latest.get(k), raw.get(k)
        note = prev["note"].replace(praw["type_note"], "") if prev else ""
        if praw and (praw["mean_annual_text"], praw["capacity_m3s"]) != (r["mean_annual_text"], r["capacity_m3s"]):
            note += (f"; edition {praw['edition']}: capacity {praw['capacity_m3s']} m3/s, "
                     f"mean {praw['mean_annual_text']} mil. m3/yr")
        raw[k] = r
        latest[k] = {"name": r["name"], "kind": f"VHB transfer type {r['type']}", "from_basin": r["sub_basin"],
                     "from_river": f"{r['from_river']} ({r['from_profile']}, km {r['from_river_km']}, {r['from_chp']})",
                     "to_basin": sub_basin_from_chp(r["to_chp"]),
                     "to_river": f"{r['to_river']} ({r['to_profile'] or ''}, km {r['to_river_km']}, {r['to_chp']})",
                     "status": "existing", "capacity_m3s": r["capacity_m3s"], "mean_annual_mil_m3": r["mean_annual_mil_m3"],
                     "value": r["length_km"], "unit": "km (length)", "edition": r["edition"], "source": r["source"],
                     "quality": "quoted", "note": (r["type_note"] + note).strip("; ")}
    for k, v in latest.items():
        basins = sorted({x["sub_basin"] for x in _VHB_TRANS if (x["name"], x["from_chp"], x["to_river"]) == k})
        if len(basins) > 1:
            v["note"] += "; listed in both Morava and Dyje Tab.12 (one physical transfer)"
    rows = hc.TRANSFERS + list(latest.values())
    write_csv("transfers_interventions.csv", rows, hc.TR_COLS)
    # HGR groundwater (latest edition) + reference numbers
    ed = max(VHB_FILES)
    pdf = VHB_DIR / VHB_FILES[ed][0]
    hgr = _vhb_hgr(ed, pdf, vhb_table_pages(pdf))
    write_csv("hgr_groundwater.csv", hgr, ["edition", "sub_basin", "hgr", "name", "abstraction_tis_m3",
                                           "abstraction_mean_ls"] + [f"pz_m{m:02d}_ls" for m in range(1, 13)] +
              ["natural_resource_pz_ls", "source"])
    ref = list(hc.REFERENCE)
    for b in ("Morava", "Dyje"):
        sel = [h for h in hgr if h["sub_basin"] == b]
        if sel:
            ref.append({"quantity": "groundwater abstraction summed over HGR (Tab.24)", "area": b, "period": str(ed),
                        "value": round(sum(h["abstraction_tis_m3"] or 0 for h in sel) / 1000, 2), "unit": "mil. m3",
                        "source": sel[0]["source"], "quality": "derived", "note": f"sum of {len(sel)} HGR rows"})
    write_csv("balance_reference_numbers.csv", ref, hc.BR_COLS)


PARTS = {"reservoirs": reservoirs, "dyje": dyje, "vhb": vhb, "curated": curated}


def main(argv):
    for p in argv or list(PARTS):
        PARTS[p]()


if __name__ == "__main__":
    main(sys.argv[1:])
