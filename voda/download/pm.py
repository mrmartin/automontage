"""Human water system documents: Povodí Moravy s.p. (pmo.cz), MŽP Dunaj–Dyje studies, DIBAVOD.

Usage:  python -m voda.download.pm [group ...]
Groups: vd sap vhb mzp dibavod pages iz   (default: all but `iz` = drought bulletins)

  vd       pmo.cz "Vodní díla" pages (one HTML per dam; parameters, hydrology, MZP)
  sap      live reservoir-volume table sap.pmo.cz/portal/Nadrze/cz/pc/Objemy.aspx
           (saved with a UTC timestamp in the file name, so every run adds a snapshot)
  vhb      annual "Vodohospodářská bilance" pages + PDFs, editions 2014-2025
  mzp      MŽP 2025 Dunaj–Dyje study package (incl. PM "Vodní bilance v povodí řeky Dyje")
  dibavod  VÚV DIBAVOD A05 reservoir polygons (used only to locate dams)
  pages    a few pmo.cz project / press pages (planned reservoirs, Nové Mlýny, drought manipulations)
  iz       pmo.cz drought "Informační zpráva" PDFs linked from news posts (optional)

Everything goes to data/raw/pm/ . Downloads are idempotent (existing files are skipped).
The parsing into data/human/*.csv is done by voda.prep.human (see data/human/README.md).
Downloaded files are untrusted: never execute them; parse with `python -I`.
Politeness: pmo.cz is fetched sequentially with a pause between requests.
"""
from __future__ import annotations

import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

from ._http import fetch, get, session

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "pm"
PMO = "https://pmo.cz"
PAUSE = 1.5  # s between pmo.cz requests


def _save_html(url: str, dest: Path, force: bool = False) -> str:
    if dest.exists() and dest.stat().st_size > 1000 and not force:
        return "skip"
    r = get(url)
    if r.status_code != 200:
        return f"fail:{r.status_code}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    time.sleep(PAUSE)
    return "ok"


def _fetch_polite(url: str, dest: Path) -> str:
    st = fetch(url, dest, min_bytes=1000)
    if st != "skip":
        time.sleep(PAUSE)
    print(f"  {st:8s} {dest.relative_to(RAW)}", flush=True)
    return st


# ---------------------------------------------------------------- vodní díla
def vd():
    xml = get(f"{PMO}/wp-sitemap-posts-vodni_dila-1.xml").text
    urls = re.findall(r"<loc>([^<]+)</loc>", xml)
    print(f"[vd] {len(urls)} dam pages")
    for u in urls:
        slug = u.rstrip("/").rsplit("/", 1)[-1]
        st = _save_html(u, RAW / "vodni_dila" / f"{slug}.html")
        if st != "skip":
            print(f"  {st:8s} {slug}")


# ---------------------------------------------------------------- SAP volumes
def sap():
    """The page is an ASP.NET WaitPage: first GET returns a shell, the data come with
    the post-back fired by the RefreshTimer."""
    import bs4

    u = "https://sap.pmo.cz/portal/Nadrze/cz/pc/Objemy.aspx"
    s = session()
    r = s.get(u, timeout=120)
    soup = bs4.BeautifulSoup(r.text, "lxml")
    form = soup.find("form")
    data = {i["name"]: i.get("value", "") for i in form.find_all("input") if i.get("name")}
    data["__EVENTTARGET"] = "ctl00$ObsahCPH$RefreshTimer"
    data["__EVENTARGUMENT"] = ""
    time.sleep(1)
    r2 = s.post(urljoin(r.url, form["action"]), data=data, timeout=120)
    if "Zásobní prostor" not in r2.text:
        print("[sap] FAIL: table not in response", file=sys.stderr)
        return
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    dest = RAW / "sap" / f"objemy_{ts}.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(r2.text, encoding="utf-8")
    print(f"[sap] ok {dest.relative_to(RAW)}")


# ---------------------------------------------------------------- VHB
# Files not linked (or mis-linked) from the edition pages but present on the server.
VHB_EXTRA = [
    "/wp-content/uploads/download/vhb2022-textova-zprava.pdf",
    "/wp-content/uploads/download/vhb2020-povodi-moravy-textova-cast.pdf",
    "/wp-content/uploads/download/vhb2018-textova-cast.pdf",
]


def vhb():
    links = set(VHB_EXTRA)
    for y in range(2014, 2026):
        u = f"{PMO}/vodohospodarska-bilance/vodohospodarska-bilance-{y}/"
        dest = RAW / "vhb" / f"vhb_page_{y}.html"
        _save_html(u, dest)
        if dest.exists():
            html = dest.read_text(encoding="utf-8", errors="replace")
            links |= set(re.findall(r'href="([^"]+\.pdf)"', html))
    links = {l for l in links if re.search(r"vhb|hvb", l.lower())}
    print(f"[vhb] {len(links)} PDFs")
    for l in sorted(links):
        url = urljoin(PMO, l)
        _fetch_polite(url, RAW / "vhb" / url.rsplit("/", 1)[-1])


# ---------------------------------------------------------------- MŽP Dunaj–Dyje
MZP = "https://mzp.gov.cz/system/files/2025-11/"
MZP_FILES = [
    "OOV-P6_DD_2025_Bilance_vody_anonym-20251121.pdf",   # PM: Vodní bilance v povodí řeky Dyje (VI/2025)
    "OOV-P1_DD_2025_Vliv_mnozstvi_vody-anonym-20251121.pdf",
    "OOV-P3_DD_2025_Kvalita%20vody_anonym-20211121.pdf",
    "OOV-DD_2025_Souhrn_zaveru_studii%20P-20251121.pdf",
    "OOV-DD_2024_Trendy_a_bilance-20251121.pdf",
    "OOV-P4_DD_2025_Mezinarodni_pravo-anonym-20251121.pdf",
    "OOV-P5a_DD_2025_Ramcova_smernice_anonymR-20251121.pdf",
    "OOV-P_%20DD_2025_Biologie_druhu-anonym-20251121.pdf",
]


def mzp():
    for f in MZP_FILES:
        st = fetch(MZP + f, RAW / "mzp" / f.replace("%20", "_"), min_bytes=1000)
        print(f"  {st:8s} mzp/{f}")


# ---------------------------------------------------------------- DIBAVOD
def dibavod():
    for f in ("dib_A05_Vodni_nadrze.zip",):
        st = fetch(f"https://www.dibavod.cz/data/download/{f}", RAW / "dibavod" / f, min_bytes=1000)
        print(f"  {st:8s} dibavod/{f}")


# ---------------------------------------------------------------- project / press pages
PAGES = {
    "pripravovane-vodni-nadrze": "/ochrana-pred-povodnemi/pripravovane-vodni-nadrze/",
    "vodarenska-nadrz-vlachovice": "/vodarenska-nadrz-vlachovice/",
    "vd-skalicka": "/vd-skalicka/",
    "skalicka-predprojektova-priprava": "/pro-media/tiskove-zpravy/povodi-moravy-zahajilo-predprojektovou-pripravu-vodniho-dila-skalicka/",
    "vlachovice-nova-prehrada": "/pro-media/tiskove-zpravy/ve-vlachovicich-na-zlinsku-by-mohla-stat-nova-prehrada/",
    "vd-nove-mlyny-dyje": "/hydrologicka-situace/vd-nove-mlyny-dyje/",
    "povodnovani-z-novych-mlynu-2020": "/povodnovani-z-novych-mlynu-2020/",
    "manipulace-na-vodnich-dilech": "/ochrana-pred-povodnemi/manipulace-na-vodnich-dilech/",
    "sucho-v-tocich": "/sucho-v-tocich/",
    "virska-prehrada-snizi-odtok-na-mimoradne-minimum":
        "/pro-media/tiskove-zpravy/virska-prehrada-snizi-odtok-na-mimoradne-minimum/",
    "vranovska-prehrada-omezila-odtok-na-mimoradne-minimum":
        "/pro-media/tiskove-zpravy/vranovska-prehrada-omezila-odtok-na-mimoradne-minimum/",
}


def pages():
    for name, path in PAGES.items():
        st = _save_html(PMO + path, RAW / "news" / f"{name}.html")
        print(f"  {st:8s} news/{name}.html")


# ---------------------------------------------------------------- drought bulletins
def iz():
    """Weekly drought information reports are attached to news posts; there is no
    stable archive index, so collect PDF links from the post sitemaps whose slug
    mentions 'sucho' / 'informacni-zprava'."""
    idx = get(f"{PMO}/wp-sitemap.xml").text
    maps = [m for m in re.findall(r"<loc>([^<]+)</loc>", idx) if "posts-post" in m]
    posts = []
    for m in maps:
        posts += re.findall(r"<loc>([^<]+)</loc>", get(m).text)
        time.sleep(PAUSE)
    posts = [p for p in posts if re.search(r"sucho|informacni-zprav|hydrologick", p)]
    print(f"[iz] {len(posts)} candidate posts")
    for p in posts:
        slug = p.rstrip("/").rsplit("/", 1)[-1]
        dest = RAW / "drought_bulletins" / "posts" / f"{slug}.html"
        _save_html(p, dest)
        if not dest.exists():
            continue
        for l in set(re.findall(r'href="([^"]+\.pdf)"', dest.read_text(errors="replace"))):
            url = urljoin(PMO, l)
            if "pmo.cz" in url:
                _fetch_polite(url, RAW / "drought_bulletins" / url.rsplit("/", 1)[-1])


GROUPS = {"vd": vd, "sap": sap, "vhb": vhb, "mzp": mzp, "dibavod": dibavod, "pages": pages, "iz": iz}
DEFAULT = ["vd", "sap", "vhb", "mzp", "dibavod", "pages"]


def main(argv: list[str]) -> None:
    for g in argv or DEFAULT:
        print(f"== {g}", flush=True)
        GROUPS[g]()


if __name__ == "__main__":
    main(sys.argv[1:])
