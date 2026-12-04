"""Curated reservoir operating rules for data/human/reservoir_operation.csv.

Called by ``voda/prep/resoperation.py rules``. ``build(reservoirs)`` takes the rows of
data/human/reservoirs.csv (dict keyed by name) and returns a list of row dicts with columns COLS.

Every number below was transcribed from a public document named in ``source`` (quality
``quoted``), read off a graph image (``digitised``, uncertainty in ``note``), computed from
other published numbers (``derived``) or, where explicitly said, ``estimated``. Vocabulary of
``item`` is documented in data/human/README_operation.md. Downloaded documents are in
data/raw/pm/rules/ and data/raw/pm/vhb/ (git-ignored).
"""
from __future__ import annotations

import csv
import statistics
from collections import defaultdict
from pathlib import Path

COLS = ["reservoir", "item", "zone", "month", "date_from", "date_to", "value", "unit", "value2", "unit2",
        "valid_from", "valid_to", "source", "quality", "note"]

ROOT = Path(__file__).resolve().parents[2]
PMO = "https://pmo.cz"
DYJE = "https://mzp.gov.cz/system/files/2025-11/OOV-P6_DD_2025_Bilance_vody_anonym-20251121.pdf"


def pm(path: str, date: str) -> str:
    """Source string for a pmo.cz page (date = publication date shown on the page)."""
    return f"{PMO}{path} ({date})"


def vhb(edition: int) -> str:
    from human import VHB_FILES, VHB_TEXT_ONLY, vhb_url  # same directory (voda/prep)

    fn = VHB_TEXT_ONLY.get(edition) or VHB_FILES[edition][1]
    return f"{vhb_url(fn)} (VHB {edition}, text part)"


P_BRNO23 = pm("/pro-media/tiskove-zpravy/hladina-vodni-nadrze-brno-jde-pred-zimou-dolu/", "20.11.2023")
P_BRNO11 = pm("/rekonstrukce-a-cisteni-vodnich-nadrzi/brnenska-prehrada-se-chysta-na-zimni-rezim-hladina-vody-"
              "klesne-o-ctyri-metry/", "27.10.2011")
P_BRNO17 = pm("/pro-media/tiskove-zpravy/vodohospodari-preventivne-snizi-hladinu-vody-v-brnenske-prehrade-muze-"
              "dojit-k-popraskani-ledu/", "6.2.2017")
P_BRNO09 = pm("/aktuality/manipulace-snizovani-hladiny/", "24.5.2010")
P_SUCHO26 = pm("/pro-media/tiskove-zpravy/povodi-moravy-letos-podruhe-svolalo-pracovni-skupinu-k-suchu-pro-vranov-"
               "navrhlo-mimoradnou-manipulaci/", "20.10.2026")
P_SUCHO18A = pm("/pro-media/tiskove-zpravy/povodi-moravy-svolalo-jednani-pracovni-skupiny-sucho-2018/", "24.5.2018")
P_SUCHO18B = pm("/pro-media/tiskove-zpravy/povodi-moravy-svolalo-uz-druhe-jednani-pracovni-skupiny-sucho-2018/",
                "25.7.2018")
P_FLOOD23 = pm("/pro-media/tiskove-zpravy/deste-zvednou-hladiny-rek-nadrze-jsou-pripravene/", "23.2.2024")
P_VRANOV90 = pm("/pro-media/tiskove-zpravy/vranovska-prehrada-slavi-90/", "11.4.2024")
P_ZNOJMO26 = pm("/pro-media/tiskove-zpravy/kvalita-vody-v-nadrzi-znojmo-odpovida-kvalite-vody-pred-znecistenim-"
                "klicove-bylo-rizeni-odtoku-z-vranova/", "25.1.2026")
P_REFILL24 = pm("/pro-media/tiskove-zpravy/hladiny-vody-v-nadrzich-jdou-po-zime-nahoru/", "6.3.2024")
P_NM_RESTORE = pm("/pro-media/tiskove-zpravy/obnova-zasobniho-prostoru-zajisti-vice-vody-i-biodiverzitu/", "13.5.2021")
P_NM_9MIL = pm("/pro-media/tiskove-zpravy/navyseni-hladiny-v-novych-mlynech-je-technicky-mozne-je-ale-potreba-vse-"
               "radne-projednat/", "15.8.2018")
P_NM30 = pm("/pro-media/tiskove-zpravy/nove-mlyny-chrani-pred-povodnemi-a-zajistuji-vodu-pro-jizni-moravu-uz-30-let/",
            "28.2.2019")
P_SOUTOK17 = pm("/pro-media/tiskove-zpravy/povodi-moravy-zahajilo-boj-se-suchem-v-soutokove-oblasti/", "27.3.2017")
P_SOUTOK19 = pm("/pro-media/tiskove-zpravy/vodni-nadrz-nove-mlyny-zajisti-vodu-pro-luzni-lesy/", "4.3.2019")
P_SOUTOK20A = pm("/pro-media/tiskove-zpravy/novomlynske-nadrze-i-v-letosnim-roce-pomuzou-luznim-lesum/", "2.3.2020")
P_SOUTOK20B = pm("/pro-media/tiskove-zpravy/povodnovani-zlepsilo-vodni-rezim-od-novych-mlynu-az-po-soutok-s-moravou/",
                 "9.3.2020")
P_SOUTOK22 = pm("/pro-media/tiskove-zpravy/povodnovani-luznich-lesu-zlepsilo-vodni-rezim-v-cele-oblasti-pod-novymi-"
                "mlyny/", "1.4.2022")
P_SOUTOK23 = pm("/pro-media/tiskove-zpravy/luzni-lesy-na-soutoku-zaplavi-voda-z-novych-mlynu/", "28.2.2023")
P_NM_FISH26 = pm("/pro-media/tiskove-zpravy/aktualni-stav-na-rece-dyji-pod-vd-nove-mlyny/", "2.7.2026")
P_CYANIDE = pm("/pro-media/tiskove-zpravy/uhyn-zpusobil-kyanid-lze-ho-pouze-naredit-zvysenim-odtoku-z-prehrad/",
               "24.9.2020")
P_MOHELNO = pm("/vodacke-akce/vodacke-akce-na-vd-mohelno/", "17.4.2012")
P_BYST10 = pm("/pro-media/tiskove-zpravy/vd-bystricka-transformace-extremni-povodne/", "18.5.2010")
P_BYST14 = pm("/aktuality/povodi-moravy-reaguje-na-predpoved-pocasi-predpousti-bystricku/", "14.5.2014")
P_FRYSTAK = pm("/vodohospodarsky-dispecink/vodni-nadrz-frystak-zkrotila-dvousetletou-vodu-na-neskodnou-dvouletou-"
               "luhacovicka-nadrz-je-zaplnena-vodou/", "16.8.2011")
P_LETOVICE = pm("/pro-media/tiskove-zpravy/postup-praci-na-letovicich-umoznil-navysit-hladinu/", "8.2.2022")
P_PLUMLOV = pm("/pro-media/tiskove-zpravy/povodi-moravy-zahajilo-napousteni-plumlovske-prehrady/", "28.8.2013")
P_HPP = pm("/vodohospodarske-informace/vodni-elektrarny/", "page undated, read 2026-12")

MONTHS_NOV_OCT = [11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]


def r(reservoir, item, value="", unit="", *, zone="", month="", date_from="", date_to="", value2="", unit2="",
      valid_from="", valid_to="", source="", quality="quoted", note=""):
    return dict(reservoir=reservoir, item=item, zone=zone, month=month, date_from=date_from, date_to=date_to,
                value=value, unit=unit, value2=value2, unit2=unit2, valid_from=valid_from, valid_to=valid_to,
                source=source, quality=quality, note=note)


# ------------------------------------------------------------------ static zones from reservoirs.csv
STATIC = [  # item, value column, unit, value2 column, unit2
    ("dead_level", "dead_storage_level_m", "m a.s.l.", "dead_storage_mil_m3", "mil. m3"),
    ("active_top_level", "active_storage_level_m", "m a.s.l.", "active_storage_mil_m3", "mil. m3"),
    ("flood_ctrl_top_level", "flood_ctrl_level_m", "m a.s.l.", "flood_ctrl_storage_mil_m3", "mil. m3"),
    ("flood_unctrl_top_level", "flood_unctrl_level_m", "m a.s.l.", "flood_unctrl_storage_mil_m3", "mil. m3"),
    ("min_release", "min_release_m3s", "m3/s", "", ""),
    ("harmless_outflow", "harmless_outflow_m3s", "m3/s", "", ""),
    ("augmented_release", "augmented_outflow_qn_m3s", "m3/s", "", ""),
]


def static_rows(res: dict) -> list[dict]:
    out = []
    for name, row in res.items():
        for item, col, unit, col2, unit2 in STATIC:
            v = (row.get(col) or "").strip()
            v2 = (row.get(col2) or "").strip() if col2 else ""
            if not v and not v2:
                continue
            out.append(r(name, item, v, unit if v else "", value2=v2, unit2=unit2 if v2 else "",
                         source=row.get("source", ""), quality=row.get("quality") or "quoted",
                         note="copied from data/human/reservoirs.csv (storage in value2 is the volume of that zone, "
                              "not cumulative)" if col2 else "copied from data/human/reservoirs.csv"))
    return out


# ------------------------------------------------------------------ Vranov dispatch graphs
VRANOV_OLD_LEVEL = {  # line labelled RSk = upper boundary of zone RSk; months Nov..Oct
    "RS1": [344.30, 344.31, 346.61, 347.02, 347.02, 348.30, 348.45, 347.71, 347.98, 347.45, 346.58, 345.40],
    "RS2": [344.30, 344.31, 346.61, 347.02, 346.97, 347.02, 347.02, 345.26, 345.94, 345.45, 344.59, 345.39],
    "RS3": [344.30, 344.31, 346.61, 347.02, 346.90, 345.86, 345.45, 345.02, 344.41, 343.20, 341.73, 345.28],
    "RS4": [344.30, 344.31, 346.61, 347.02, 346.78, 344.59, 344.59, 343.67, 342.72, 341.73, 340.69, 343.30],
    "RS5": [344.30, 344.31, 346.61, 347.02, 346.26, 341.73, 341.73, 340.69, 339.59, 338.42, 337.18, 340.69],
}
VRANOV_OLD_RELEASE = {  # "odtok z nádrže", m3/s, months Nov..Oct
    "RS0": [4.75, 4.15, 4.15, 4.15, 4.65, 8.75, 9.05, 9.15, 9.15, 9.20, 9.05, 9.25],
    "RS1": [3.85, 3.40, 3.40, 3.40, 4.45, 8.55, 8.85, 8.95, 8.95, 8.95, 8.85, 9.05],
    "RS2": [3.65, 3.40, 3.40, 3.40, 3.90, 6.75, 7.00, 7.05, 7.05, 7.05, 6.95, 7.30],
    "RS3": [3.45, 3.40, 3.40, 3.40, 3.40, 4.60, 4.70, 4.75, 4.75, 4.75, 4.70, 5.10],
    "RS4": [3.40, 3.40, 3.40, 3.40, 3.40, 3.80, 3.90, 3.90, 3.90, 3.90, 3.90, 4.35],
    "RS5": [3.40] * 12,
}
# New (proposed, CliOP) graph: four boundary lines digitised from the figure, months Jan..Dec.
# Line k is the upper boundary of zone R(k+1); zone R1 lies above line 1 (up to the storage top).
VRANOV_NEW_LINES = {
    "R2": [344.0, 344.8, 345.7, 346.5, 346.5, 346.5, 346.5, 346.5, 345.6, 344.8, 344.0, 344.0],
    "R3": [342.0, 342.8, 343.6, 344.4, 344.4, 344.4, 344.4, 344.4, 343.6, 342.75, 342.0, 342.0],
    "R4": [340.0, 340.9, 341.8, 342.6, 342.6, 342.6, 342.6, 342.5, 341.7, 340.8, 340.0, 340.0],
    "R5": [337.1, 338.0, 338.8, 339.6, 339.6, 339.6, 339.6, 339.6, 338.75, 337.9, 337.1, 337.1],
}
VRANOV_NEW_RELEASE = {  # read from the low-resolution table under the figure, months Jan..Dec
    "R1": [3.5, 3.6, 3.6, 5.2, 5.9, 6.5, 6.4, 6.1, 5, 3.8, 4.2, 3.5],
    "R2": [3.3, 3.4, 3.4, 4.6, 5.3, 5.9, 5.8, 5.5, 4.4, 3.6, 4, 3.3],
    "R3": [2.7, 2.7, 2.7, 3.9, 4.6, 4.7, 4.7, 4.4, 3.6, 2.9, 3.3, 2.7],
    "R4": [2.7, 2.7, 2.7, 3.6, 3.8, 4, 4, 3.9, 3.5, 3, 2.9, 2.7],
    "R5": [2.5, 2.5, 2.5, 2.9, 3.1, 3.1, 3.1, 3, 3, 2.5, 2.7, 2.5],
}
# months whose line value was interpolated between read-off points (Feb, Mar on lines 2-4 etc.)
NEW_INTERP = {("R3", 2), ("R3", 3), ("R3", 5), ("R3", 6), ("R3", 7), ("R4", 2), ("R4", 5), ("R4", 6), ("R4", 7),
              ("R5", 2), ("R5", 5), ("R5", 6), ("R5", 7)}


def vranov_rows() -> list[dict]:
    out = []
    old_src = f"{DYJE} p.65 (Graf 15: Dispečerský graf VD Vranov - starý)"
    old_note = ("graph in force per the 2025 study ('současně platné regulační stupně'); level of the line labelled "
                "{z} at the start of the month; zone {z} lies between this line and the next lower line; "
                "transcribed from the table printed in the figure")
    out.append(r("Vranov", "zone_upper_level", 348.45, "m a.s.l.", zone="RS0", source=old_src,
                 note="RS0 = 'volná manipulace' zone up to the top of active storage, the same all year"))
    for z, vals in VRANOV_OLD_LEVEL.items():
        for m, v in zip(MONTHS_NOV_OCT, vals):
            out.append(r("Vranov", "zone_upper_level", v, "m a.s.l.", zone=z, month=m, source=old_src,
                         note=old_note.format(z=z) + ("; Nov-Feb all lines coincide (no regulation stages in "
                                                      "winter)" if m in (11, 12, 1, 2) else "")))
    for z, vals in VRANOV_OLD_RELEASE.items():
        for m, v in zip(MONTHS_NOV_OCT, vals):
            out.append(r("Vranov", "zone_release", v, "m3/s", zone=z, month=m, source=old_src,
                         note="'odtok z nádrže' prescribed while the level is in zone " + z +
                              " (release to the Dyje; whether abstractions are included is not stated in the figure)"))
    new_src = f"{DYJE} p.66 (Graf 16: Dispečerský graf VD Vranov - nový)"
    new_status = ("proposed graph from the Interreg CZ-AT project CliOP, 'schválený i ze strany rakouského partnera' "
                  "but not stated to be in force; approval date unknown")
    for z, vals in VRANOV_NEW_LINES.items():
        for m, v in enumerate(vals, 1):
            interp = (z, m) in NEW_INTERP
            out.append(r("Vranov", "zone_upper_level", v, "m a.s.l.", zone=z, month=m, source=new_src,
                         quality="digitised", valid_from="proposed",
                         note=f"read off the figure at the start of the month, +/-0.2 m"
                              f"{' (between read-off points, linear)' if interp else ''}; zone {z} lies below this "
                              f"line; {new_status}"))
    for z, vals in VRANOV_NEW_RELEASE.items():
        for m, v in enumerate(vals, 1):
            out.append(r("Vranov", "zone_release", v, "m3/s", zone=z, month=m, source=new_src, quality="digitised",
                         valid_from="proposed",
                         note="read from the low-resolution release table in the figure; digits 6/8 and 3/8 are "
                              f"ambiguous (+/-0.2 m3/s); {new_status}"))
    out += [
        r("Vranov", "graph_label", 331.45, "m a.s.l.", value2=31.840, unit2="mil. m3", zone="dead", source=old_src,
          note="dead storage top (range 306.65-331.45) as labelled in the old graph"),
        r("Vranov", "graph_label", 350.10, "m a.s.l.", value2=11.157, unit2="mil. m3", zone="flood_ctrl",
          source=old_src, note="controllable flood space up to the spillway crest; old graph labels active "
                               "storage 78.668 (page text 79.668)"),
        r("Vranov", "graph_label", 351.46, "m a.s.l.", value2=10.031, unit2="mil. m3", zone="flood_unctrl",
          source=old_src, note="maximum level in the old graph; new graph labels Hmax 352.00 and uncontrollable "
                               "flood space 14.125 mil. m3"),
        r("Vranov", "graph_label", 352.00, "m a.s.l.", value2=14.125, unit2="mil. m3", zone="flood_unctrl",
          source=new_src, valid_from="proposed", note="Hmax and uncontrollable flood space in the new graph "
                                                     "(crest 354.94)"),
        r("Vranov", "simulation_start_level", 348.45, "m a.s.l.", source=f"{DYJE} p.63",
          note="balance runs start at the top of active storage; release and abstraction set by the dispatch graph "
               "from the current level, daily step, ČSN 75 2405"),
    ]
    return out


# ------------------------------------------------------------------ other curated facts
def curated() -> list[dict]:
    R = []
    a = R.append
    # --- Vranov ---------------------------------------------------------------
    a(r("Vranov", "first_filling", 345.0, "m a.s.l.", date_from="1935-03-29", source=P_VRANOV90,
        note="full stage 349.00 reached in April 1935"))
    a(r("Vranov", "extraordinary_manipulation", date_from="2017", date_to="2017", source=vhb(2017),
        note="minimum release reduced because of a very low level (nad rámec MŘ)"))
    a(r("Vranov", "extraordinary_manipulation", 10, "mil. m3", date_from="2017-11", date_to="2018-05",
        source=P_SUCHO18A, note="reduced release saved about 10 mil. m3; first time in 40 years Vranov was "
                                "not refilled after winter (2018)"))
    a(r("Vranov", "extraordinary_manipulation", date_from="2018", date_to="2018", source=vhb(2018),
        note="drought manipulation approved for Vranov, Vír, Hubenov, Nová Říše"))
    a(r("Vranov", "extraordinary_manipulation", 2, "m3/s", value2=3, unit2="m3/s", date_from="2026-10",
        date_to="2027-03", source=P_SUCHO26, valid_from="proposed",
        note="proposal to the JMK drought commission: release cut from about 3 (value2) to 2 m3/s at about 28 % "
             "active-storage filling"))
    a(r("Vranov", "pollution_release", 3.5, "m3/s", value2=30, unit2="m3/s", date_from="2026-01-19",
        date_to="2026-01-25", source=P_ZNOJMO26,
        note="pollution on the Dyje: release held at the 'minimum' 3.5 m3/s, then 15, then the 'maximum possible' "
             "30 m3/s (value2), back to 15 and outlet closed; level fell about 0.80 m = about 5 mil. m3; exact "
             "day of each step partly not given"))
    a(r("Vranov", "flood_event", 425, "m3/s", value2=364, unit2="m3/s", date_from="2002-08", source=P_VRANOV90,
        note="peak inflow (value) and peak outflow (value2) of two successive waves; record level reached"))
    a(r("Vranov", "flood_event", 482, "m3/s", value2=305, unit2="m3/s", date_from="2006-03", date_to="2006-04",
        source=P_VRANOV90, note="spring 2006"))
    a(r("Vranov", "flood_event", 577, "m3/s", value2=230, unit2="m3/s", date_from="2006-06", source=P_VRANOV90,
        note="June 2006 (>1000-year inflow), wave volume about 65-70 mil. m3"))
    a(r("Vranov", "flood_event", 115, "m3/s", value2=44, unit2="m3/s", date_from="2023-12", source=P_FLOOD23,
        note="Dec 2023 flood"))
    a(r("Vranov", "flood_reserve", 11.5, "mil. m3", value2=11, unit2="mil. m3", date_from="2024-02-23",
        source=P_FLOOD23, note="free active storage (value) plus controllable flood space (value2); refill "
                               "to the storage top postponed to March"))
    # --- Brno ------------------------------------------------------------------
    a(r("Brno", "winter_level", 225.0, "m a.s.l.", date_from="--11-01", source=P_BRNO23,
        note="annual drawdown from 1 Nov (after the navigation season) by about 4 m below the full level; "
             "active storage stays about 40 % full; in 2011 started 28 Oct to 225 m"))
    a(r("Brno", "winter_level", 224.0, "m a.s.l.", date_from="2023-11-01", source=P_BRNO23,
        valid_from="2023-11", valid_to="2024-03", note="one-off 5 m drawdown for cable works on mixing towers"))
    a(r("Brno", "drawdown_rate", 0.30, "m/day", source=P_BRNO23,
        note="'pozvolný pokles přibližně třicet centimetrů za den', stated to correspond to the MŘ"))
    a(r("Brno", "refill_start", month=3, source=P_BRNO23,
        note="refill starts during March with the spring flows; storage is full all year until the autumn drawdown"))
    a(r("Brno", "drawdown_start", date_from="2011-10-28", value=225, unit="m a.s.l.", source=P_BRNO11,
        note="'téměř o čtyři metry níže než za letního stavu'"))
    a(r("Brno", "extraordinary_manipulation", 224.0, "m a.s.l.", value2=1.3, unit2="mil. m3",
        date_from="2017-02-06", source=P_BRNO17, note="ice-break risk: winter level lowered 225 -> 224, +1.3 mil. m3 "
                                                      "space"))
    a(r("Brno", "extraordinary_manipulation", 219, "m a.s.l.", date_from="2009-06", date_to="2010",
        source=P_BRNO09, note="drawdown for sediment works; daily fall 10-20 then 20-30 cm/day"))
    a(r("Brno", "extraordinary_manipulation", date_from="2026-10", source=P_SUCHO26,
        note="drought: the annual winter drawdown is not being prepared in autumn 2026"))
    a(r("Brno", "flood_event", 90, "m3/s", value2=55, unit2="m3/s", date_from="2023-12", source=P_FLOOD23,
        note="Dec 2023 flood; on 23.2.2024 Brno was at 70 % filling and could hold almost 4 mil. m3"))
    # --- Vír I -----------------------------------------------------------------
    a(r("Vír I", "regulation_stage_release", 1.1, "m3/s", date_from="2018-07-10", source=P_SUCHO18B,
        note="'nezbytné minimum' after the level fell 12 m below the top of active storage; stage number not "
             "stated in this release"))
    a(r("Vír I", "regulation_stage_release", 0.65, "m3/s", zone="RS3", date_from="2026-09-15", source=P_SUCHO26,
        note="lowest (third) regulation stage since mid-September 2026; drinking-water abstractions kept in full"))
    a(r("Vír I", "rule_change", date_from="2020", source=f"{DYJE} p.47",
        note="manipulations and abstractions adjusted in 2020 after the 2014-2018 drought; regulation stages in the "
             "valid MŘ based on the 1989-2018 inflow series; study recommends keeping them"))
    for y, src in ((2017, vhb(2017)), (2018, vhb(2018)), (2019, vhb(2019))):
        a(r("Vír I", "extraordinary_manipulation", date_from=str(y), date_to=str(y), source=src,
            note={2017: "dam repair", 2018: "drought (more economical use of water)",
                  2019: "drought (more economical use of water)"}[y]))
    a(r("Vír I", "flood_event", 80, "m3/s", value2=35, unit2="m3/s", date_from="2023-12", source=P_FLOOD23))
    # --- Nové Mlýny ------------------------------------------------------------
    for nm in ("Nové Mlýny – střední", "Nové Mlýny – dolní"):
        a(r(nm, "active_top_level", 170.00, "m a.s.l.", value2=170.35, unit2="m a.s.l.", source=P_NM_9MIL,
            note="current storage top (value) was lowered administratively by 35 cm from the designed and approved "
                 "level (value2), reducing storage by about 9 mil. m3; date of the lowering not given; still 170.00 "
                 f"per {DYJE} p.67"))
        a(r(nm, "rule_change", 170.35, "m a.s.l.", value2=8.742, unit2="mil. m3", valid_from="proposed",
            source=P_NM_RESTORE,
            note="proposed MŘ: level may range 169.85-170.35, reaching 170.35 'from autumn to winter' and falling "
                 "from mid-May to 169.85 (bird nesting); EIA closed 5.5.2021; value2 = gain for middle+lower "
                 "reservoirs (lower alone 5.165) per the 2025 study; not approved as of 2025"))
    a(r("Nové Mlýny – dolní", "seasonal_level", 169.85, "m a.s.l.", value2=170.35, unit2="m a.s.l.",
        valid_from="proposed", source=P_NM_RESTORE, note="proposed range: min (value) from mid-May, max (value2) "
                                                         "autumn-winter"))
    a(r("Nové Mlýny – dolní", "drought_drawdown", 1.70, "m", value2=52, unit2="%", date_from="2018-08",
        source=P_NM30, note="end of summer 2018: level about 170 cm below the storage top, filling 52 %"))
    a(r("Nové Mlýny – dolní", "flood_event", 400, "m3/s", value2=312, unit2="m3/s", date_from="2002-08",
        source=P_NM30, note="35.5 mil. m3 free volume before the flood"))
    a(r("Nové Mlýny – dolní", "flood_event", 250, "m3/s", value2=180, unit2="m3/s", date_from="2023-12",
        source=P_FLOOD23, note="23.2.2024: 100 % filled but able to hold up to 33 mil. m3"))
    soutok = [  # date_from, date_to, peak release, volume mil m3, source, note
        ("2017-03-28", "2017-03-28", 95, "", P_SOUTOK17, "one day at 95 m3/s (13 before); level raised above the "
                                                         "storage top in the week before"),
        ("2019-03-05", "", "", 9, P_SOUTOK19, "about 9 mil. m3; may lower the level by up to 35 cm back to the "
                                              "storage top"),
        ("2020-03-03", "2020-03-05", 95, 13, P_SOUTOK20B, "filled above the storage top to 170.45 from early Feb; "
                                                         "48 h at up to 95 m3/s; announced 80-90 (max 100) m3/s"),
        ("2022-03-17", "2022-03-19", 100, 13, P_SOUTOK22, "12 m3/s before; level down to about 169.9"),
        ("2023-03-01", "2023-03-03", 110, 12, P_SOUTOK23, "100-110 m3/s about two days until 169.90 (about -50 cm)"),
    ]
    for d0, d1, q, vol, src, note in soutok:
        a(r("Nové Mlýny – dolní", "floodplain_release", q, "m3/s" if q != "" else "", value2=vol,
            unit2="mil. m3" if vol != "" else "", date_from=d0, date_to=d1, source=src,
            note="spring flooding of the Soutok floodplain forest from water stored above the storage top; " + note))
    a(r("Nové Mlýny – dolní", "special_release", date_from="2026-06", date_to="2026-07", source=P_NM_FISH26,
        note="oxygen/fish-kill measures: outflow passed fully through weir segments, small HPP shut down; short "
             "manipulations at Bulhary weir"))
    a(r("Nové Mlýny – dolní", "hydropower", 2210, "kW", source=P_HPP, note="PM small HPP 'Nové Mlýny' on the Dyje"))
    # --- Dalešice / Mohelno ----------------------------------------------------
    a(r("Dalešice", "flood_event", 75, "m3/s", value2=35, unit2="m3/s", date_from="2023-12", source=P_FLOOD23))
    a(r("Dalešice", "extraordinary_manipulation", date_from="2024", date_to="2024", source=vhb(2024),
        note="Dalešice and Mohelno, reason cut off in the report text"))
    a(r("Mohelno", "extraordinary_manipulation", date_from="2024", date_to="2024", source=vhb(2024),
        note="with Dalešice, reason cut off in the report text"))
    a(r("Mohelno", "recreation_release", 12, "m3/s", date_from="2012-06-02", date_to="2012-09-29", source=P_MOHELNO,
        note="canoe releases 08:00-11:00 on set weekend days (2.6, 17.6, 23.6, 8.9, 29.9 2012); run by the owner "
             "ČEZ; cancelled in dry conditions"))
    # --- other reservoirs ------------------------------------------------------
    a(r("Letovice", "extraordinary_manipulation", 347.0, "m a.s.l.", value2=350.50, unit2="m a.s.l.",
        date_from="2020", date_to="2023", source=P_LETOVICE,
        note="reconstruction: level lowered to 347.0 (value), raised to 350.50 by early Feb 2022 (value2); "
             "extraordinary manipulation listed in VHB 2020-2024"))
    for y in range(2014, 2020):
        a(r("Opatovice", "extraordinary_manipulation", date_from=str(y), date_to=str(y), source=vhb(y),
            note="level kept below the storage top after a safety inspection found the core crest lower"
            if y < 2019 else "reconstruction"))
    a(r("Karolinka", "extraordinary_manipulation", date_to="2014-12-31", source=vhb(2014),
        note="verification operation after dam reconstruction ended 31.12.2014"))
    for y in (2017, 2018, 2019, 2020):
        for name in ("Boskovice", "Koryčany"):
            a(r(name, "extraordinary_manipulation", date_from=str(y), date_to=str(y), source=vhb(y),
                note="level lowered for reconstruction / repair"))
    a(r("Boskovice", "refill", date_from="2020-07-01", source=pm("/pro-media/tiskove-zpravy/vodni-nadrz-boskovice-je-"
                                                                 "po-rekonstrukci-a-plna/", "1.7.2020"),
        note="full again after reconstruction"))
    for name in ("Hubenov", "Nová Říše"):
        a(r(name, "extraordinary_manipulation", date_from="2018", date_to="2018", source=vhb(2018),
            note="drought manipulation for more economical use of water"))
    for name in ("Hubenov", "Mostiště"):
        a(r(name, "extraordinary_manipulation", date_from="2025", date_to="2025", source=vhb(2025),
            note="reconstruction"))
    a(r("Nová Říše", "regulation_stage_abstraction", 25, "l/s", value2=55, unit2="l/s", zone="RS4",
        source=f"{DYJE} p.47", note="valid MŘ cuts abstraction from 55 (value2) to 25 l/s in the 4th RS; study "
                                     "suggests MZP could be 5 l/s"))
    for y in (2020, 2021, 2022):
        a(r("Plumlov", "extraordinary_manipulation", date_from=str(y), date_to=str(y), source=vhb(y),
            note="cycle path construction" if y == 2020 else "reconstruction"))
    a(r("Plumlov", "refill", 265, "m a.s.l.", date_from="2013-08-28", source=P_PLUMLOV,
        note="refill started from 265 m after augmentation releases in the dry weeks"))
    a(r("Bystřička", "flood_prerelease", 22, "m3/s", value2=75, unit2="m3/s", date_from="2010-05-18",
        source=P_BYST10, note="pre-release raised the protective space to about 2.9 mil. m3; 5.5 mil. m3 wave "
                              "transformed from 75 (value2) to 22 m3/s"))
    a(r("Bystřička", "flood_prerelease", 4, "m3/s", value2=0.5, unit2="m3/s", date_from="2014-05-14",
        source=P_BYST14, note="release raised from 0.5 (value2) to 4 m3/s before forecast rain"))
    a(r("Fryšták", "flood_event", 80, "m3/s", value2=11, unit2="m3/s", date_from="2011-08", source=P_FRYSTAK,
        note="200-year inflow reduced to a harmless 2-year flow"))
    a(r("Slušovice", "pollution_release", 3.8, "m3/s", value2=0.04, unit2="m3/s", date_from="2020-09-23",
        source=P_CYANIDE, note="cyanide spill dilution: release raised from 0.04 (value2, the normal release then) "
                               "to 3.8 m3/s"))
    a(r("Fryšták", "pollution_release", 1.5, "m3/s", value2=0.05, unit2="m3/s", date_from="2020-09-24",
        source=P_CYANIDE, note="cyanide spill dilution: release raised from 0.05 (value2) to 1.5 m3/s"))
    for name, kw in (("Boskovice", 199), ("Bystřička", 56), ("Slušovice", 48), ("Karolinka", 37), ("Plumlov", 31),
                     ("Luhačovice", 22), ("Horní Bečva", 17), ("Výrovice", 15), ("Opatovice", 6)):
        a(r(name, "hydropower", kw, "kW", source=P_HPP, note="PM small hydropower plant at the dam"))
    # --- all PM reservoirs -----------------------------------------------------
    a(r("all PM reservoirs", "refill_target", 90, "%", value2=100, unit2="%", month=3, source=P_REFILL24,
        note="aim: active storage 90-100 % full after winter; flood spaces kept empty; refill starts Feb-March "
             "depending on the year"))
    return R


# ------------------------------------------------------------------ observed medians (VHB tables)
def observed_rows() -> list[dict]:
    path = ROOT / "data" / "human" / "reservoir_series.csv"
    if not path.exists():
        return []
    lev, fil = defaultdict(list), defaultdict(list)
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["time_step"] != "month_first_day" or not ("2020" <= row["date"][:4] <= "2024"):
                continue
            key = (row["reservoir"], int(row["date"][5:7]))
            if row["variable"] == "level_m":
                lev[key].append(float(row["value"]))
            elif row["variable"] == "filling_pct":
                fil[key].append(float(row["value"]))
    out = []
    for key in sorted(lev):
        name, m = key
        fv = fil.get(key, [])
        out.append(r(name, "observed_level_median", round(statistics.median(lev[key]), 2), "m a.s.l.", month=m,
                     value2=round(statistics.median(fv), 1) if fv else "", unit2="% active" if fv else "",
                     date_from="2020-01-01", date_to="2024-12-01",
                     source="data/human/reservoir_series.csv (PM VHB Tabulka 5/6, editions 2020-2024)",
                     quality="derived",
                     note=f"median of {len(lev[key])} first-of-month values; filling = (V - dead)/active; 2025 "
                          "excluded because the 2025 VHB uses a new level-volume curve"))
        if fv:
            out.append(r(name, "observed_filling_min", round(min(fv), 1), "% active", month=m,
                         date_from="2020-01-01", date_to="2024-12-01",
                         source="data/human/reservoir_series.csv (PM VHB Tabulka 5/6, editions 2020-2024)",
                         quality="derived", note=f"minimum of {len(fv)} first-of-month values"))
    return out


def build(reservoirs: dict) -> list[dict]:
    rows = static_rows(reservoirs) + vranov_rows() + curated() + observed_rows()
    known = set(reservoirs) | {"all PM reservoirs"}
    bad = sorted({x["reservoir"] for x in rows} - known)
    if bad:
        raise ValueError(f"unknown reservoir names: {bad}")
    return rows
