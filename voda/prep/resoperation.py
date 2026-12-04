"""Reservoir operation records and operating rules -> data/human/reservoir_series.parquet (+ .csv
of the monthly part) and data/human/reservoir_operation.csv.

Usage:  python -I voda/prep/resoperation.py [series rules]   (default: both)

Inputs (untrusted downloads, parsed only):
  data/raw/pm/vhb/*tabulky*.pdf ...  VHB Tab.5/6: level and total volume on the 1st day of each month
  data/raw/pm/rules/sap/mereni_*.html SAP portal: hourly/daily level and outflow of the last ~week
  data/raw/pm/rules/pages/*.html, data/raw/pm/drought_bulletins/posts/*.html
                                      PM press releases / flood reports with reservoir state tables
  data/raw/chmi/hydrology/historical/data/daily/H_0-203-1-<dbc>_DQ_<year>.json
                                      ČHMÚ daily discharge at gauges directly below / above the dams
Curated rule rows (Vranov dispatch graphs etc.) are in voda/prep/resoperation_curated.py.
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "human"
PMO = "https://pmo.cz"

VHB_TABLES = {  # edition = evaluated year
    2020: "vhb2020-povodi-moravy-vysledkova-cast-a-grafy.pdf",
    2021: "vhb2021-povodi-moravy-vysledkova-cast-tabulky-a-grafy.pdf",
    2022: "vhb2022-tabulky.pdf",
    2023: "vhb2023-tabulky.pdf",
    2024: "vhb2024-tabulky.pdf",
    2025: "HVB2025_tabulky.pdf",
}

# VHB / SAP / press-release spelling -> name in reservoirs.csv
NAME_MAP = {
    "VRANOV": "Vranov", "DALEŠICE": "Dalešice", "MOHELNO": "Mohelno", "VÍR I": "Vír I", "VÍR": "Vír I",
    "BRNO": "Brno", "MOSTIŠTĚ": "Mostiště", "LETOVICE": "Letovice", "BOSKOVICE": "Boskovice",
    "VÝROVICE": "Výrovice", "LANDŠTEJN": "Landštejn", "ZNOJMO": "Znojmo", "HUBENOV": "Hubenov",
    "NOVÁ ŘÍŠE": "Nová Říše", "KORYČANY": "Koryčany", "JEVIŠOVICE": "Jevišovice",
    "NOVÉ MLÝNY - HORNÍ": "Nové Mlýny – horní", "NOVÉ MLÝNY - STŘEDNÍ": "Nové Mlýny – střední",
    "NOVÉ MLÝNY - DOLNÍ": "Nové Mlýny – dolní", "NOVÉ MLÝNY - DOLNÍ NÁDRŽ": "Nové Mlýny – dolní",
    "NOVÉ MLÝNY - HORNÍ NÁDRŽ": "Nové Mlýny – horní", "NOVÉ MLÝNY - STŘEDNÍ NÁDRŽ": "Nové Mlýny – střední",
    "NOVÉ MLÝNY – D": "Nové Mlýny – dolní", "NOVÉ MLÝNY": "Nové Mlýny – dolní",
    "OPATOVICE": "Opatovice", "SLUŠOVICE": "Slušovice", "KAROLINKA": "Karolinka", "KAROLÍNKA": "Karolinka",
    "PLUMLOV": "Plumlov", "FRYŠTÁK": "Fryšták", "LUHAČOVICE": "Luhačovice", "BYSTŘIČKA": "Bystřička",
    "BOJKOVICE": "Bojkovice", "LUDKOVICE": "Ludkovice", "HORNÍ BEČVA": "Horní Bečva",
    "NEMILKA": "Nemilka", "DLOUHÉ STRÁNĚ - PVE": "Dlouhé stráně – horní",
}

# ČHMÚ gauges at the dams (distance from the DIBAVOD dam point in brackets, checked 2026-12).
# kind: outflow = gauge directly below the dam (≈ release + spill, tiny intermediate area);
#       inflow  = gauge on the main tributary just above the reservoir (part of the inflow only).
CHMI_GAUGES = [
    ("Vranov", "433000", "outflow", "VD Vranov, 0.35 km; series ends 1990"),
    ("Vranov", "434000", "outflow", "Vranov-Hamry, 1.4 km below the dam (also below the HPP tailrace)"),
    ("Vír I", "443000", "outflow", "Vír pod nádrží, 0.3 km; 1940-1959 only (before Vír I was built, 1957)"),
    ("Vír II", "445000", "outflow", "VD Vír pod vyrovnávací nádrží (below the compensating reservoir Vír II)"),
    ("Nové Mlýny – dolní", "479500", "outflow", "VD Nové Mlýny, 1988-2006 only"),
    ("Mohelno", "469500", "outflow", "VD Mohelno (= release of the Dalešice-Mohelno system to the Jihlava)"),
    ("Mostiště", "471000", "outflow", "VD Mostiště, 0.35 km"),
    ("Letovice", "453000", "outflow", "VD Letovice"),
    ("Boskovice", "455000", "outflow", "VD Boskovice"),
    ("Výrovice", "439000", "outflow", "Výrovice, 0.1 km"),
    ("Landštejn", "429600", "outflow", "VD Landštejn"),
    ("Landštejn", "429500", "inflow", "Landštejn nad nádrží"),
    ("Znojmo", "435000", "outflow", "VD Znojmo"),
    ("Hubenov", "466000", "outflow", "VD Hubenov (Maršovský potok; the feeder canals Jedlov/Jiřín add inflow)"),
    ("Hubenov", "465100", "inflow", "Hubenov nad nádrží (Maršovský potok only)"),
    ("Nová Říše", "427600", "outflow", "VD Nová Říše"),
    ("Nová Říše", "427500", "inflow", "Nová Říše nad nádrží"),
    ("Koryčany", "484000", "outflow", "VD Koryčany"),
    ("Koryčany", "483100", "inflow", "Koryčany nad nádrží"),
    ("Jevišovice", "438000", "outflow", "VD Jevišovice"),
    ("Jevišovice", "437600", "inflow", "Jevišovice nad nádrží"),
    ("Opatovice", "398000", "outflow", "VD Opatovice"),
    ("Opatovice", "397500", "inflow", "Opatovice nad nádrží (Malá Haná; Rakovec 397400 not included)"),
    ("Slušovice", "406000", "outflow", "Slušovice (Dřevnice) ~1.9 km below the dam, above the Všeminka confluence"),
    ("Slušovice", "405500", "inflow", "Kašava (Dřevnice) above the reservoir, from 2000"),
    ("Karolinka", "370500", "outflow", "VD Karolinka, from 2008"),
    ("Plumlov", "396000", "outflow", "VD Plumlov"),
    ("Plumlov", "395000", "inflow", "Plumlov nad nádrží, 1934-1994 (below Podhradský rybník)"),
    ("Fryšták", "410000", "outflow", "VD Fryšták"),
    ("Luhačovice", "415000", "outflow", "VD Luhačovice"),
    ("Luhačovice", "414700", "inflow", "Luhačovice nad nádrží"),
    ("Bystřička", "381000", "outflow", "VD Bystřička"),
    ("Bystřička", "380000", "inflow", "Bystřička nad nádrží"),
    ("Bojkovice", "414500", "outflow", "VD Bojkovice"),
    ("Bojkovice", "414100", "inflow", "Bojkovice nad nádrží (Kolelač; Vasilsko 414200 not included)"),
    ("Horní Bečva", "383000", "outflow", "Horní Bečva gauge 0.4 km from the dam"),
]


def num(s):
    if s is None:
        return None
    s = str(s).replace("\xa0", " ").strip()
    s = re.sub(r"(?<=\d) (?=\d)", "", s)
    m = re.fullmatch(r"-?\d+(?:[,.]\d+)?", s)
    return float(m.group(0).replace(",", ".")) if m else None


def pdf_layout_pages(pdf: Path) -> list[str]:
    txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True,
                         errors="replace").stdout
    return txt.split("\f")


def write_csv(path: Path, rows: list[dict], cols: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})
    print(f"  wrote {path.relative_to(ROOT)} ({len(rows)} rows)")


def reservoirs() -> dict:
    return {r["name"]: r for r in csv.DictReader(open(OUT / "reservoirs.csv", encoding="utf-8"))}


# ------------------------------------------------------------------ VHB monthly tables
BLOCK = re.compile(r"č\.VHB\s+\d+\s+Nádrž\s+(.+?)\s{2,}")


def vhb_monthly() -> list[dict]:
    rows = []
    for ed, fn in VHB_TABLES.items():
        pdf = RAW / "pm" / "vhb" / fn
        if not pdf.exists():
            print(f"  missing {fn}", file=sys.stderr)
            continue
        url = f"{PMO}/wp-content/uploads/2026/10/{fn}" if fn.startswith("HVB2025") else \
            f"{PMO}/wp-content/uploads/download/{fn}"
        for pno, page in enumerate(pdf_layout_pages(pdf), 1):
            if "měsíční hodnoty jsou vztaženy" not in page and "Tabulka 5" not in page and "Tabulka 6" not in page:
                continue
            tab = re.search(r"(Morava|Dyje)\s*-\s*Tabulka\s*(\d+)(?:/(\d+))?", page)
            if not tab or tab.group(2) not in ("5", "6"):
                continue
            lines = page.split("\n")
            for i, ln in enumerate(lines):
                m = BLOCK.search(ln + "  ")
                if not m:
                    continue
                raw = re.sub(r"\s+", " ", m.group(1)).strip().upper()
                name = NAME_MAP.get(raw)
                if not name:
                    print(f"  unmapped VHB name {raw!r}", file=sys.stderr)
                    continue
                for ln2 in lines[i + 1:i + 4]:
                    var = "level_m" if ln2.strip().startswith("hladina") else \
                        "volume_mil_m3" if ln2.strip().startswith("objem") else None
                    if not var:
                        continue
                    vals = re.findall(r"-?\d+(?:,\d+)?", ln2.split(")", 1)[1])
                    if len(vals) != 12:
                        print(f"  {ed} {name} {var}: {len(vals)} values", file=sys.stderr)
                        continue
                    for mo, v in enumerate(vals, 1):
                        rows.append(dict(reservoir=name, date=f"{ed}-{mo:02d}-01", variable=var,
                                         value=num(v), time_step="month_first_day",
                                         source=f"{url} p.{pno} ({tab.group(1)} - Tabulka {tab.group(2)}"
                                                f"{'/' + tab.group(3) if tab.group(3) else ''})",
                                         quality="quoted",
                                         note="value on the 1st day of the month; volume = total volume incl. dead storage"
                                         if var == "volume_mil_m3" else "value on the 1st day of the month"))
    # de-duplicate (a reservoir can be printed twice in an edition)
    seen, out = set(), []
    for r in rows:
        k = (r["reservoir"], r["date"], r["variable"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def filling_from_volume(rows: list[dict], res: dict) -> list[dict]:
    """filling_pct = (V_total - V_dead) / V_active * 100, using reservoirs.csv zones."""
    out = []
    for r in rows:
        if r["variable"] != "volume_mil_m3":
            continue
        z = res.get(r["reservoir"], {})
        vd, va = num(z.get("dead_storage_mil_m3")), num(z.get("active_storage_mil_m3"))
        if vd is None or not va:
            continue
        out.append(dict(r, variable="filling_pct", value=round((r["value"] - vd) / va * 100, 1),
                        quality="derived",
                        note=f"(total volume - dead {vd}) / active {va} mil. m3 from reservoirs.csv (pmo.cz dam page); "
                             "can exceed 100 % (flood space in use) or differ from PM's own % if the "
                             "volume curve was re-surveyed"))
    return out


# ------------------------------------------------------------------ SAP portal
def sap_rows() -> list[dict]:
    from bs4 import BeautifulSoup

    rows = []
    for f in sorted((RAW / "pm" / "rules" / "sap").glob("mereni_*.html")):
        t = f.read_text(encoding="utf-8", errors="replace")
        s = BeautifulSoup(t, "lxml")
        txt = s.get_text(" ", strip=True)
        m = re.search(r"\d{2}:\d{2}:\d{2} VD (.+?) Tok:", txt)
        if not m:
            continue
        raw = m.group(1).upper().replace(" - DOLNÍ NÁDRŽ", " - DOLNÍ").replace(" - HORNÍ NÁDRŽ", " - HORNÍ") \
            .replace(" - STŘEDNÍ NÁDRŽ", " - STŘEDNÍ")
        if "PŘEPOČ" in raw:
            continue
        name = NAME_MAP.get(raw.strip())
        if not name:
            print(f"  unmapped SAP name {raw!r}", file=sys.stderr)
            continue
        src = f"https://sap.pmo.cz/portal/Nadrze/cz/pc/Mereni.aspx (snapshot {f.stem.rsplit('_', 1)[-1]})"
        for tb in s.find_all("table"):
            trs = tb.find_all("tr")
            if not trs:
                continue
            hdr = [c.get_text(" ", strip=True) for c in trs[0].find_all(["th", "td"])]
            if not hdr or hdr[0] != "Datum":
                continue
            cols = {}
            for j, h in enumerate(hdr):
                if h.startswith("Hladina"):
                    cols[j] = "level_m"
                elif h.startswith("Odtok"):
                    cols[j] = "outflow_m3s"
                elif h.startswith("Přítok"):
                    cols[j] = "inflow_m3s"
            for tr in trs[1:]:
                c = [x.get_text(strip=True) for x in tr.find_all("td")]
                dm = re.match(r"(\d{2})\.(\d{2})\.(\d{4}) (\d{2}:\d{2})", c[0] if c else "")
                if not dm:
                    continue
                d = f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}T{dm.group(4)}"
                for j, var in cols.items():
                    v = num(c[j]) if j < len(c) else None
                    if v is not None:
                        rows.append(dict(reservoir=name, date=d, variable=var, value=v, time_step="hour",
                                         source=src, quality="quoted", note="SAP live data, 'bez záruky'"))
            break
        cur = re.search(r"Aktuální hodnoty \( (\d{2})\.(\d{2})\.(\d{4}) (\d{2}:\d{2}) \).*?Objem.*?\] ([\d,]+)"
                        r".*?Přítok.*?\] ([\d,]+)", txt)
        if cur:
            d = f"{cur.group(3)}-{cur.group(2)}-{cur.group(1)}T{cur.group(4)}"
            rows.append(dict(reservoir=name, date=d, variable="volume_mil_m3", value=num(cur.group(5)),
                             time_step="hour", source=src, quality="quoted", note="SAP current value"))
            rows.append(dict(reservoir=name, date=d, variable="inflow_m3s", value=num(cur.group(6)),
                             time_step="hour", source=src, quality="quoted",
                             note="SAP current value ('průměrná bilanční hodnota přítoku')"))
    seen, out = set(), []
    for r in rows:
        k = (r["reservoir"], r["date"], r["variable"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


# ------------------------------------------------------------------ press-release / flood-report tables
def news_rows() -> list[dict]:
    from bs4 import BeautifulSoup

    files = sorted((RAW / "pm" / "rules" / "pages").glob("*.html")) + \
        sorted((RAW / "pm" / "drought_bulletins" / "posts").glob("*.html"))
    rows = []
    for f in files:
        t = f.read_text(encoding="utf-8", errors="replace")
        dm = re.search(r'"datePublished"> *(\d{1,2})\. *(\d{1,2})\. *(\d{4})', t)
        if not dm:
            continue
        pub = f"{dm.group(3)}-{int(dm.group(2)):02d}-{int(dm.group(1)):02d}"
        # the report time is often in the slug: ...-ze-dne-16-5-2014-v-12-00-hod
        sm = re.search(r"dne-(\d{1,2})-(\d{1,2})-(\d{4})-v[e]?-(\d{1,2})-?(\d{2})", f.stem)
        date = f"{sm.group(3)}-{int(sm.group(2)):02d}-{int(sm.group(1)):02d}T{int(sm.group(4)):02d}:{sm.group(5)}" \
            if sm else pub
        url = None
        cm = re.search(r'<link rel="canonical" href="([^"]+)"', t)
        url = cm.group(1) if cm else f"pmo.cz/.../{f.stem}/"
        s = BeautifulSoup(t, "lxml")
        for tb in s.find_all("table"):
            trs = [[c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])] for tr in tb.find_all("tr")]
            head = " ".join(" ".join(r) for r in trs[:3])
            if "Název VD" not in head:
                continue
            typ_b = "Hladina" in head and "Naplnění" in head
            for r in trs:
                if not r or not r[0]:
                    continue
                key = re.sub(r"^VD\s+", "", r[0]).upper().replace(" 1", " I").strip()
                key = {"NOVÉ MLÝNY – D": "NOVÉ MLÝNY - DOLNÍ"}.get(key, key)
                name = NAME_MAP.get(key)
                if not name:
                    continue
                vals = [num(x) for x in r]
                def add(var, v, note=""):
                    if v is not None:
                        rows.append(dict(reservoir=name, date=date, variable=var, value=v, time_step="instant",
                                         source=f"{url} (table, published {pub})", quality="quoted", note=note))
                if typ_b and len(r) >= 6:   # Název | tok | plocha | hladina | naplnění % | odtok
                    add("level_m", vals[3])
                    add("filling_pct", vals[4], "PM: 'naplnění k zásobní hladině' (% of active storage)")
                    add("outflow_m3s", vals[5])
                elif not typ_b and len(r) >= 10:  # Název | tok | zapl. | % | volný | % | celk. | přítok | odtok | neškodný
                    add("volume_mil_m3", vals[2], "PM: filled part of the total volume ('zaplněný')")
                    add("filling_total_pct", vals[3], "PM: % of the total volume incl. flood space ('naplněnost celkem')")
                    add("inflow_m3s", vals[7])
                    add("outflow_m3s", vals[8])
    seen, out = set(), []
    for r in rows:
        k = (r["reservoir"], r["date"], r["variable"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


# ------------------------------------------------------------------ ČHMÚ gauges
def chmi_rows() -> list[dict]:
    d = RAW / "chmi" / "hydrology" / "historical" / "data" / "daily"
    rows = []
    for res, dbc, kind, note in CHMI_GAUGES:
        files = sorted(d.glob(f"H_0-203-1-{dbc}_DQ_*.json"))
        for f in files:
            j = json.loads(f.read_text())
            for ts in j.get("tsList", []):
                if ts.get("tsConID") != "QD":
                    continue
                for dt, v in ts["tsData"]["data"]["values"]:
                    if v is None:
                        continue
                    rows.append(dict(reservoir=res, date=dt[:10], variable=f"{kind}_m3s", value=float(v),
                                     time_step="day",
                                     source=f"ČHMÚ open data, historical daily QD, station {dbc} "
                                            "(https://opendata.chmi.cz/hydrology/historical/data/daily/)",
                                     quality="derived" if kind == "outflow" else "quoted",
                                     note=f"gauge {dbc}: {note}"))
    return rows


def series() -> None:
    import pandas as pd

    res = reservoirs()
    vhb = vhb_monthly()
    rows = vhb + filling_from_volume(vhb, res)
    sap = sap_rows()
    news = news_rows()
    print(f"  vhb {len(vhb)}  sap {len(sap)}  news {len(news)}")
    monthly_cols = ["reservoir", "date", "variable", "value", "time_step", "source", "quality", "note"]
    small = rows + sap + news
    write_csv(OUT / "reservoir_series.csv", sorted(small, key=lambda r: (r["reservoir"], r["date"], r["variable"])),
              monthly_cols)
    chmi = chmi_rows()
    print(f"  chmi daily {len(chmi)}")
    df = pd.DataFrame(small + chmi, columns=monthly_cols)
    for c in ["reservoir", "variable", "time_step", "source", "quality", "note"]:
        df[c] = df[c].astype("category")
    df = df.sort_values(["reservoir", "variable", "date"]).reset_index(drop=True)
    p = OUT / "reservoir_series.parquet"
    df.to_parquet(p, index=False)
    print(f"  wrote {p.relative_to(ROOT)} ({len(df)} rows)")


def rules() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from resoperation_curated import COLS, build  # noqa: E402

    write_csv(OUT / "reservoir_operation.csv", build(reservoirs()), COLS)


def main(argv):
    for part in argv or ["series", "rules"]:
        {"series": series, "rules": rules}[part]()


if __name__ == "__main__":
    main(sys.argv[1:])
