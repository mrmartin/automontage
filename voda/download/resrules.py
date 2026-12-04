"""Reservoir operating-rule documents and operation records (Povodí Moravy area).

Usage:  python -m voda.download.resrules [group ...]
Groups: pages sap   (default: both)

  pages   specific pmo.cz pages / press releases that quote operating rules, seasonal levels,
          releases or extraordinary manipulations (list PAGES below, each with the reason
          it is fetched) -> data/raw/pm/rules/pages/<slug>.html
  sap     the SAP "Mereni" page of every reservoir in sap.pmo.cz/portal/Nadrze: last ~24 hourly
          and ~7 daily (07:00) values of level and outflow, plus current inflow and volume.
          Saved with a UTC timestamp, so every run adds a snapshot
          -> data/raw/pm/rules/sap/mereni_<id>_<ts>.html .
          The portal has no history endpoint: the "bilanční data (měsíc)" view is a one-row
          table plus a PNG chart of the last month, so history accumulates only by repeated runs.

Documents already fetched by voda.download.pm (VHB reports with the monthly reservoir tables,
the MŽP Dunaj-Dyje study with the Vranov dispatch graphs, dam pages, SAP volume table) are
reused from data/raw/pm/ and not downloaded again.

Hosts that the network policy of the build environment refused (HTTP 403 from the proxy) are
listed in UNREACHABLE; they hold documents that would be worth fetching where allowed.

Politeness: pmo.cz robots.txt disallows AI crawlers. The repository owner authorised polite
retrieval of these specific public documents: sequential requests, >= 1.5 s pause, generic UA.
Downloaded files are untrusted: never execute them; parse with `python -I`.
"""
from __future__ import annotations

import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from ._http import get, session

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "pm" / "rules"
PMO = "https://pmo.cz"
PAUSE = 1.5

# (path on pmo.cz, reason)
PAGES = [
    # Brno: seasonal (winter) drawdown
    ("/pro-media/tiskove-zpravy/hladina-vodni-nadrze-brno-jde-pred-zimou-dolu/", "Brno winter drawdown"),
    ("/rekonstrukce-a-cisteni-vodnich-nadrzi/brnenska-prehrada-se-chysta-na-zimni-rezim-hladina-vody-klesne-o-ctyri-metry/", "Brno winter regime -4 m"),
    ("/pro-media/tiskove-zpravy/vodohospodari-preventivne-snizi-hladinu-vody-v-brnenske-prehrade-muze-dojit-k-popraskani-ledu/", "Brno ice drawdown"),
    ("/pro-media/tiskove-zpravy/vodohospodari-preventivne-snizuji-hladinu-vodnich-nadrzi/", "preventive drawdowns"),
    # Vranov / Znojmo
    ("/pro-media/tiskove-zpravy/povodi-moravy-letos-podruhe-svolalo-pracovni-skupinu-k-suchu-pro-vranov-navrhlo-mimoradnou-manipulaci/", "Vranov extraordinary manipulation"),
    ("/pro-media/tiskove-zpravy/kvalita-vody-v-nadrzi-znojmo-odpovida-kvalite-vody-pred-znecistenim-klicove-bylo-rizeni-odtoku-z-vranova/", "Vranov-Znojmo release management"),
    ("/pro-media/tiskove-zpravy/uhyn-zpusobil-kyanid-lze-ho-pouze-naredit-zvysenim-odtoku-z-prehrad/", "dilution releases"),
    ("/pro-media/tiskove-zpravy/vranovska-prehrada-slavi-90/", "Vranov facts"),
    ("/pro-media/tiskove-zpravy/povodi-moravy-zahajilo-rekonstrukci-vranovske-prehrady/", "Vranov reconstruction drawdown"),
    ("/pro-media/tiskove-zpravy/rekonstrukce-hraze-vodni-nadrze-vranov-bezi-podle-harmonogramu/", "Vranov reconstruction"),
    # drought working groups 2018
    ("/pro-media/tiskove-zpravy/povodi-moravy-svolalo-pracovni-skupinu-sucho/", "drought working group"),
    ("/pro-media/tiskove-zpravy/povodi-moravy-svolalo-jednani-pracovni-skupiny-sucho-2018/", "drought 2018 #1"),
    ("/pro-media/tiskove-zpravy/povodi-moravy-svolalo-uz-druhe-jednani-pracovni-skupiny-sucho-2018/", "drought 2018 #2"),
    ("/pro-media/tiskove-zpravy/povodi-moravy-svolalo-treti-jednani-pracovni-skupiny-sucho-2018/", "drought 2018 #3"),
    ("/pro-media/tiskove-zpravy/velke-prehrady-jsou-na-sucho-pripraveny-kvuli-nedostatku-snehu-muze-na-jare-chybet-voda-v-tocich/", "reservoir state / drought"),
    ("/pro-media/tiskove-zpravy/nadrze-mirni-sucho-v-rekach/", "augmentation releases"),
    ("/pro-media/tiskove-zpravy/sucho-zasahuje-povodi-moravy-i-dyje-nizke-prutoky-se-promitaji-take-do-zasob-vody-v-nadrzich/", "reservoir state"),
    ("/pro-media/tiskove-zpravy/plnime-nadrze-hladiny-rek-jsou-nizko/", "refill"),
    ("/pro-media/tiskove-zpravy/hladiny-vody-v-nadrzich-jdou-po-zime-nahoru/", "spring refill"),
    ("/pro-media/tiskove-zpravy/hladiny-vody-v-nadrzich-jdou-po-zime-nahoru-x/", "spring refill"),
    ("/pro-media/aktuality/hladiny-vody-v-nadrzich-jdou-po-zime-nahoru-x-x/", "spring refill"),
    ("/pro-media/tiskove-zpravy/hladiny-rek-klesaji-vodni-nadrze-se-plni/", "refill"),
    ("/pro-media/tiskove-zpravy/hladiny-vodnich-nadrzi-stoupaji-konec-roku-prinesl-destove-i-snehove-srazky/", "reservoir state"),
    ("/pro-media/tiskove-zpravy/srazky-doplnily-zasoby-vody-ve-vodnich-nadrzich/", "reservoir state"),
    ("/pro-media/aktuality/obleva-a-srazky-doplnuji-zasoby-vody-ve-vodnich-nadrzich/", "reservoir state"),
    ("/pro-media/tiskove-zpravy/malo-zasob-vody-ve-snehu-vesti-dalsi-suche-obdobi/", "reservoir state"),
    ("/pro-media/tiskove-zpravy/deste-zvednou-hladiny-rek-nadrze-jsou-pripravene/", "flood preparedness"),
    # Nové Mlýny
    ("/pro-media/tiskove-zpravy/navyseni-hladiny-v-novych-mlynech-je-technicky-mozne-je-ale-potreba-vse-radne-projednat/", "NM 170.35"),
    ("/pro-media/tiskove-zpravy/zvyseni-hladiny-v-novych-mlynech-muze-prinest-jizni-morave-9-mil-m3-vody-navic/", "NM 170.35"),
    ("/pro-media/tiskove-zpravy/obnova-zasobniho-prostoru-zajisti-vice-vody-i-biodiverzitu/", "NM storage restoration"),
    ("/pro-media/tiskove-zpravy/nove-mlyny-chrani-pred-povodnemi-a-zajistuji-vodu-pro-jizni-moravu-uz-30-let/", "NM facts"),
    ("/pro-media/tiskove-zpravy/luzni-lesy-na-soutoku-zaplavi-voda-z-novych-mlynu/", "Soutok flooding"),
    ("/pro-media/tiskove-zpravy/novomlynske-nadrze-i-v-letosnim-roce-pomuzou-luznim-lesum/", "Soutok flooding"),
    ("/pro-media/tiskove-zpravy/voda-z-novych-mlynu-pomuze-luznim-lesum-na-jizni-morave/", "Soutok flooding"),
    ("/pro-media/tiskove-zpravy/vodni-nadrz-nove-mlyny-zajisti-vodu-pro-luzni-lesy/", "Soutok flooding"),
    ("/pro-media/tiskove-zpravy/zachycene-srazky-v-nadrzich-opet-pomahaji-luznim-lesum/", "Soutok flooding"),
    ("/pro-media/tiskove-zpravy/povodnovani-luznich-lesu-zlepsilo-vodni-rezim-v-cele-oblasti-pod-novymi-mlyny/", "Soutok flooding"),
    ("/pro-media/tiskove-zpravy/povodnovani-zlepsilo-vodni-rezim-od-novych-mlynu-az-po-soutok-s-moravou/", "Soutok flooding"),
    ("/pro-media/tiskove-zpravy/povodi-moravy-zahajilo-boj-se-suchem-v-soutokove-oblasti/", "Soutok drought"),
    ("/pro-media/tiskove-zpravy/aktualni-situace-na-rece-dyji-a-nadrzi-nove-mlyny/", "NM release"),
    ("/pro-media/tiskove-zpravy/aktualni-stav-na-rece-dyji-pod-vd-nove-mlyny/", "NM release"),
    ("/pro-media/tiskove-zpravy/povodi-moravy-realizuje-doporuceni-odborniku-po-lonskem-uhynu-ryb-na-novych-mlynech/", "NM fish-kill rules"),
    ("/pro-media/tiskove-zpravy/pracovni-skupina-cili-na-opatreni-ktera-by-snizila-riziko-uhynu/", "NM fish-kill rules"),
    ("/povodnovani-luznich-lesu/", "Soutok flooding page"),
    # Vír, Letovice, others
    ("/nizky-stav-vody-na-vd-vir-i/", "Vír low level"),
    ("/testovani-vodniho-dila-vir/", "Vír test"),
    ("/pro-media/tiskove-zpravy/postup-praci-na-letovicich-umoznil-navysit-hladinu/", "Letovice level"),
    ("/pro-media/tiskove-zpravy/vodni-nadrz-boskovice-je-po-rekonstrukci-a-plna/", "Boskovice refill"),
    ("/pro-media/tiskove-zpravy/povodi-moravy-rusi-vypousteni-vody-z-nadrzi-ve-prospech-vodackych-akci/", "canoe releases"),
    ("/vodacke-akce/vodacke-akce-na-vd-mohelno/", "Mohelno canoe releases"),
    ("/povodnove-zpravodajstvi/operativni-predpousteni-vybranych-vodnich-nadrzi/", "flood pre-release"),
    ("/pro-media/tiskove-zpravy/retencni-prostory-v-nadrzich-jsou-uvolnene-povodi-moravy-s-p-je-proto-na-vystrahy-meteorologu-pripraveny/", "flood space"),
    ("/pro-media/tiskove-zpravy/predpousteni-vodnich-del-v-povodi-becvy/", "flood pre-release Bečva"),
    ("/aktuality/povodi-moravy-reaguje-na-predpoved-pocasi-predpousti-bystricku/", "Bystřička pre-release"),
    ("/pro-media/tiskove-zpravy/vd-bystricka-transformace-extremni-povodne/", "Bystřička flood 2024"),
    ("/vodohospodarsky-dispecink/vodni-nadrz-frystak-zkrotila-dvousetletou-vodu-na-neskodnou-dvouletou-luhacovicka-nadrz-je-zaplnena-vodou/", "Fryšták/Luhačovice flood"),
    ("/pro-media/tiskove-zpravy/povodi-moravy-zahajilo-napousteni-plumlovske-prehrady/", "Plumlov refill"),
    ("/aktuality/manipulace-snizovani-hladiny/", "drawdown manipulation"),
    # general information pages
    ("/vodohospodarske-informace/vodohospodarsky-dispecink/", "dispatch centre"),
    ("/vodohospodarske-informace/vodni-elektrarny/", "hydropower list"),
    ("/vodohospodarske-informace/planovani-v-oblasti-vod/", "river basin plans"),
    ("/o-podniku/informace-dle-zakona-c-106-1999-sb/", "FOI answers"),
    ("/o-podniku/vyrocni-zpravy/", "annual reports"),
    ("/hydrologicka-situace/zimni-zpravodajstvi/", "winter reports"),
]

# Hosts refused by the build environment's network policy (proxy 403) during the 2026-12
# search; documents there were identified by web search but could not be fetched.
UNREACHABLE = [
    "theses.cz", "dspace.vut.cz", "dspace.vutbr.cz", "invenio.nusl.cz", "is.muni.cz", "dspace.cvut.cz",
    "ftp.pmo.cz", "pop.pmo.cz", "avd.pmo.cz", "portal.cenia.cz", "www.edpp.cz", "www.portalobce.cz", "vtei.cz",
    "www.vodnihospodarstvi.cz", "www.cez.cz", "voda.brno.cz", "www.kr-vysocina.cz", "www.jmk.cz",
    "zlinskykraj.cz", "www.olkraj.cz", "www.povis.cz", "web.archive.org", "cs.wikipedia.org",
]

SAP = "https://sap.pmo.cz/portal/Nadrze/cz/pc/"


def _slug(path: str) -> str:
    return path.strip("/").rsplit("/", 1)[-1][:120] or "index"


def pages(force: bool = False) -> None:
    out = RAW / "pages"
    out.mkdir(parents=True, exist_ok=True)
    for path, why in PAGES:
        dest = out / f"{_slug(path)}.html"
        if dest.exists() and dest.stat().st_size > 1000 and not force:
            continue
        try:
            r = get(PMO + path, timeout=60, retries=2)
            st = r.status_code
            if st == 200:
                dest.write_bytes(r.content)
        except Exception as e:  # noqa: BLE001
            st = f"err {str(e)[:60]}"
        print(f"  {st}  {_slug(path)}  ({why})", flush=True)
        time.sleep(PAUSE)


def sap() -> None:
    """One SAP 'Mereni' page per reservoir id found on the volume table page."""
    import requests

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    out = RAW / "sap"
    out.mkdir(parents=True, exist_ok=True)
    s = session()
    r = s.get(SAP + "Prehled.aspx", timeout=60)  # overview table of all reservoirs (current values)
    (out / f"prehled_{ts}.html").write_text(r.text, encoding="utf-8")
    ids = sorted({(int(i), int(o)) for i, o in re.findall(r"Mereni\.aspx\?id=(\d+)&(?:amp;)?oid=(\d+)", r.text)})
    print(f"[sap] {len(ids)} reservoirs")
    for i, oid in ids:
        time.sleep(PAUSE)
        # The portal keeps the chosen view in the session, so each reservoir page is requested
        # with a fresh session (otherwise every id returns the overview page).
        try:
            with requests.Session() as fresh:
                fresh.headers.update(s.headers)
                rr = fresh.get(f"{SAP}Mereni.aspx?id={i}&oid={oid}", timeout=60)
        except Exception as e:  # noqa: BLE001
            print(f"  id={i} err {str(e)[:60]}")
            continue
        if rr.status_code == 200 and "Aktuální hodnoty" in rr.text:
            (out / f"mereni_{i:02d}_{ts}.html").write_text(rr.text, encoding="utf-8")
        print(f"  id={i} {rr.status_code}", flush=True)


# PM's published lists of answered FOI (zákon 106/1999 Sb.) requests: they show which operating
# documents (manipulační řády, manipulation data) PM has released on request.
FOI_DOCS = [
    "web-poskytnute-informace-2019-12-2019.docx", "web-poskytnute-informace-2020-2021.docx",
    "web-poskytnute-informace-2022.docx", "web-poskytnute-informace-2023.docx",
    "web-poskytnute-informace-2024.docx", "web-poskytnute-informace-2025.docx",
    "web-poskytnute-informace-2026.docx",
]


def foi(force: bool = False) -> None:
    out = RAW / "foi"
    out.mkdir(parents=True, exist_ok=True)
    for fn in FOI_DOCS:
        dest = out / fn
        if dest.exists() and dest.stat().st_size > 1000 and not force:
            continue
        try:
            r = get(f"{PMO}/wp-content/uploads/download/{fn}", timeout=60, retries=2)
            st = r.status_code
            if st == 200:
                dest.write_bytes(r.content)
        except Exception as e:  # noqa: BLE001
            st = f"err {str(e)[:60]}"
        print(f"  {st}  {fn}", flush=True)
        time.sleep(PAUSE)


def main(argv: list[str]) -> None:
    groups = argv or ["pages", "sap", "foi"]
    for g in groups:
        {"pages": pages, "sap": sap, "foi": foi}[g]()


if __name__ == "__main__":
    main(sys.argv[1:])
