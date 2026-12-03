"""Hand-curated facts for data/human/ (rules, measures, transfers, planned reservoirs, climate, reference numbers).

Every row quotes a document passage (URL + page/table). Numbers are copied as printed; where a
row is an interpretation, `quality` says `derived` and `note` explains. Empty = not found.
Used by voda/prep/human.py (part `curated`).
"""
from __future__ import annotations

MZP25 = "https://mzp.gov.cz/system/files/2025-11/"
D = MZP25 + "OOV-P6_DD_2025_Bilance_vody_anonym-20251121.pdf"           # PM: Vodní bilance v povodí řeky Dyje
T = MZP25 + "OOV-DD_2024_Trendy_a_bilance-20251121.pdf"                 # Trendy a bilance (Dunaj-Dyje)
P1 = MZP25 + "OOV-P1_DD_2025_Vliv_mnozstvi_vody-anonym-20251121.pdf"    # vliv odběru na bilanci Dunaje
P3 = MZP25 + "OOV-P3_DD_2025_Kvalita%20vody_anonym-20211121.pdf"
P5 = MZP25 + "OOV-P5a_DD_2025_Ramcova_smernice_anonymR-20251121.pdf"
P4 = MZP25 + "OOV-P4_DD_2025_Mezinarodni_pravo-anonym-20251121.pdf"
BIO = MZP25 + "OOV-P_%20DD_2025_Biologie_druhu-anonym-20251121.pdf"
PR = "https://pmo.cz/pro-media/tiskove-zpravy/"
VIR_PR = PR + "virska-prehrada-snizi-odtok-na-mimoradne-minimum/"
VRA_PR = PR + "vranovska-prehrada-omezila-odtok-na-mimoradne-minimum/"
NM_PG = "https://pmo.cz/hydrologicka-situace/vd-nove-mlyny-dyje/"


def _rows(cols: list[str], data: list[tuple]) -> list[dict]:
    out = []
    for t in data:
        assert len(t) == len(cols), (len(t), len(cols), t)
        out.append(dict(zip(cols, t)))
    return out


# ------------------------------------------------------------------ reservoir_rules.csv
RULE_COLS = ["reservoir", "rule_type", "rule", "value", "unit", "value2", "unit2", "valid_from", "valid_to",
             "source", "quality", "note"]
RULES = _rows(RULE_COLS, [
    ("Vír I", "guaranteed_abstraction", "Guaranteed (zaručené) abstraction in the operating-rule regulation design",
     0.85, "m3/s", None, None, None, None, f"{D} p.47 (4.5.1 VD Vír)", "quoted", ""),
    ("Vír I", "permit_change", "Permitted abstraction for Vírský oblastní vodovod reduced (value2 = before)",
     1.0, "m3/s", 1.9, "m3/s", "2025", None, f"{D} p.47 (4.5.1 VD Vír); p.45", "quoted",
     "study says permit cut in May 2025 to real needs"),
    ("Vír I", "permit_change", "Permitted abstraction for svaz vodovodů Žďársko reduced (value2 = before)",
     100, "l/s", 200, "l/s", None, None, f"{D} p.47 (4.5.1 VD Vír)", "quoted", "date not stated ('v minulosti')"),
    ("Vír I", "rule_basis", "Regulation stages in the valid operating rule derived from the real flow series 1989-2018; "
     "manipulation/abstraction changes made in 2020 after the 2014-2018 drought",
     None, None, None, None, "2020", None, f"{D} p.47", "quoted", ""),
    ("Vír I", "extraordinary_release", "Extraordinary manipulation (drought committee Vysočina): release to Svratka "
     "cut from 650 to 500 l/s immediately, down to 400 l/s if the level keeps falling (value=500, value2=400)",
     500, "l/s", 400, "l/s", "2026-11", "2027-03", VIR_PR, "quoted",
     "baseline release 650 l/s; expected saving 2-3 mil. m3; active storage ~41 % full at the time"),
    ("Vranov", "extraordinary_release", "Extraordinary manipulation (drought committee JMK): outflow 2.4 m3/s in Nov 2026, "
     "down to ~2 m3/s Dec 2026-Feb 2027, ~3 m3/s in Mar 2027 (irrigation canal demand)",
     2.4, "m3/s", 2.0, "m3/s", "2026-11", "2027-03", VRA_PR, "quoted",
     "expected saving ~4.5 mil. m3; active storage ~27 % full, level 10.8 m below full; Q3 2026 inflow 5.1 mil. m3 (~11 % of normal)"),
    ("Vranov", "abstraction_typical", "Average abstraction for WTP Štítary (approx. 100 municipalities, Znojmo/Třebíč)",
     100, "l/s", None, None, None, None, VRA_PR, "quoted", "'v průměru cca 100 l/s'"),
    ("Vranov", "reliability_scenario", "Vranov-Znojmo system: total release at 99.5 % reliability (value) and 97.5 % "
     "(value2), scenario Bilan-1995-HIST-History, mean flow 8.945 m3/s; new regulation reliability 100 %",
     4.5, "m3/s", 5.3, "m3/s", None, None, f"{D} p.64 Tab.26", "quoted", ""),
    ("Vranov", "reliability_scenario", "Same, scenario Bilan-2050-rcp85-miroc (mean flow 5.054 m3/s); "
     "new regulation reliability 97.92 %", 3.0, "m3/s", 3.3, "m3/s", None, None, f"{D} p.64 Tab.26", "quoted", ""),
    ("Vranov", "reliability_scenario", "Same, scenario Bilan-2050-rcp85-mpi (mean flow 6.615 m3/s); "
     "new regulation reliability 100 %", 2.9, "m3/s", 3.6, "m3/s", None, None, f"{D} p.64 Tab.26", "quoted", ""),
    ("Vranov", "dispatch_graph", "New dispatch graph (Interreg CZ-AT) designed; old and new graphs shown as "
     "Graf 15/16 (images only, levels not extractable)", None, None, None, None, None, None,
     f"{D} p.63-66 Graf 15, Graf 16", "quoted", "digitising the graphs would be needed for a rule curve"),
    ("Nová Říše", "regulation_stage", "Valid operating rule reduces abstraction from 55 l/s down to 25 l/s in the "
     "regulation stages (4th stage limits today's abstraction)", 55, "l/s", 25, "l/s", None, None,
     f"{D} p.47 (VD Nová Říše)", "quoted", ""),
    ("Nová Říše", "abstraction_typical", "Current abstraction ~30 l/s (value); can be raised to max 40 l/s (value2)",
     30, "l/s", 40, "l/s", None, None, f"{D} p.45, p.47", "quoted", ""),
    ("Nová Říše", "permitted_abstraction", "Permitted abstraction 80 l/s, reliability only 85 %", 80, "l/s", 85, "%",
     None, None, f"{D} p.45, p.47", "quoted", ""),
    ("Nová Říše", "min_release_proposal", "Minimum release below the dam could be lowered to 5 l/s (value); "
     "currently 10 l/s (value2)", 5, "l/s", 10, "l/s", None, None, f"{D} p.47; p.38", "quoted", ""),
    ("Hubenov", "abstraction_typical", "Current abstraction average 113 l/s; permitted max 220 l/s, average 141 l/s "
     "(value2 = permitted average)", 113, "l/s", 141, "l/s", None, None, f"{D} p.46 (VD Hubenov)", "quoted",
     "permitted max 220 l/s"),
    ("Hubenov", "climate_secured_abstraction", "Under the climate-change scenario only 145 l/s sufficiently secured "
     "(incl. feeder canals); MQ could be cut to minimum 7 l/s (value2)", 145, "l/s", 7, "l/s", None, None,
     f"{D} p.46", "quoted", ""),
    ("Mostiště", "abstraction_typical", "Current abstraction 100 l/s, permitted 200 l/s, both 100 % reliable incl. "
     "climate scenario", 100, "l/s", 200, "l/s", None, None, f"{D} p.45-46", "quoted", ""),
    ("Boskovice", "status", "No abstractions at present (reserve drinking source); augmented release goes through "
     "the small HPP; permitted abstraction 'on the edge' of reliability", None, None, None, None, None, None,
     f"{D} p.46 (VD Boskovice)", "quoted", ""),
    ("Koryčany", "min_release", "MZP below the dam 13 l/s; MZP in profile Kyjov 68 l/s (value2)", 13, "l/s", 68, "l/s",
     None, None, f"{D} p.38", "quoted", "Tab.18 gives Kyjov MZP 0.064 m3/s"),
    ("Jevišovice + Výrovice", "min_release", "MZP below the system 50 l/s; MZP in profile Božice 120 l/s (value2)",
     50, "l/s", 120, "l/s", None, None, f"{D} p.38", "quoted", ""),
    ("Mohelno", "min_release", "Flow in Jihlava below Mohelno must stay >= 1.2 m3/s (= current MZP) with Pt >= 98.5 % "
     "(value2) for EDU1-4 and new nuclear unit abstractions", 1.2, "m3/s", 98.5, "%", None, None, f"{D} p.63", "quoted", ""),
    ("Dalešice/Mohelno", "return_flow", "Of the Dukovany cooling abstraction (>50 mil. m3/yr) roughly half returns to "
     "the Dalešice reservoir", 0.5, "fraction", None, None, None, None, f"{D} p.28", "quoted", "'přibližně polovina'"),
    ("Nové Mlýny dolní", "regulation_stage", "Level above 168.90 m a.s.l. = 2nd regulation stage; outflow kept at "
     "8.3 m3/s (value2); minimum flow in Dyje secured", 168.90, "m a.s.l.", 8.3, "m3/s", "2026-09-18", None, NM_PG,
     "quoted", "situation report of 18.9.2026, not the operating-rule table itself"),
    ("Nové Mlýny dolní+střední", "storage_level", "Current top of active storage 170.00 m a.s.l.; designed 170.35 m "
     "(restoration +35 cm in progress since 2018)", 170.00, "m a.s.l.", 170.35, "m a.s.l.", "2018", None,
     f"{D} p.67 (5.1)", "quoted", ""),
    ("Nové Mlýny", "floodplain_flooding", "Controlled flooding of Soutok floodplain forests through intakes Pohansko, "
     "Podkova, Brána needs Dyje flows of at least 90-100 m3/s (value=90, value2=100); ~1.0 mil. m3 must be let in",
     90, "m3/s", 100, "m3/s", None, None, f"{D} p.72 (5.4)", "quoted", ""),
    ("Landštejn, Nová Říše, Vranov, Hubenov, Mostiště, Vír, Boskovice", "reliability_real",
     "Reliability of real abstractions and MZP below these 7 reservoirs, 1991-2020", 100, "%", None, None, None, None,
     f"{D} p.38", "quoted", ""),
    ("Nová Říše", "reliability_permitted", "Reliability at maximum permitted abstraction, 1991-2020", 79.66, "%",
     None, None, None, None, f"{D} p.45", "quoted", ""),
    ("Boskovice", "reliability_permitted", "Reliability at maximum permitted abstraction, 1991-2020", 97.45, "%",
     None, None, None, None, f"{D} p.45", "quoted", ""),
    ("Hubenov", "reliability_permitted", "Reliability at maximum permitted abstraction, 1991-2020", 98.54, "%",
     None, None, None, None, f"{D} p.45", "quoted", ""),
    ("all PM reservoirs", "general", "Operating rules (manipulační řády) and dispatch graphs reduce releases step-wise "
     "with storage (regulation stages); levels drop in drought by design", None, None, None, None, None, None,
     VIR_PR + " ; " + VRA_PR, "quoted", "the rule curves themselves are not published on pmo.cz"),
] + [
    (res, "reliability_2050", f"Reliability (Pt) 2050 (2040-2070): real abstractions (value) / permitted (value2); "
     f"Vzás = {vz} mil. m3", 100, "%", perm, "%", None, None, f"{D} p.45 Tab.22", "quoted", note)
    for res, vz, perm, note in [("Landštejn", 2.59, 92.11, ""), ("Nová Říše", 2.237, 84.49, ""),
                                ("Hubenov", 2.395, 97.54, ""), ("Mostiště", 9.339, 100, ""),
                                ("Vír I", 44.056, 95.06, "computed before the 2025 permit cut"),
                                ("Boskovice", 6.152, 97.18, "")]
])

# ------------------------------------------------------------------ planned_reservoirs.csv
PLAN_COLS = ["name", "river", "sub_basin", "kind", "purpose", "status", "total_volume_mil_m3",
             "active_storage_gain_mil_m3", "level_change_m", "expected_operation_year", "source", "quality", "note"]
PLANNED = _rows(PLAN_COLS, [
    ("Nové Mlýny dolní - obnova zásobního prostoru", "Dyje", "Dyje", "storage restoration", "multipurpose",
     "in preparation since 2018 (compensation measures, Natura 2000)", None, 5.165, 0.35, None,
     f"{D} p.67 (5.1)", "quoted", "170.00 -> 170.35 m a.s.l."),
    ("Nové Mlýny dolní + střední - obnova zásobního prostoru", "Dyje", "Dyje", "storage restoration", "multipurpose",
     "in preparation since 2018", None, 8.742, 0.35, None, f"{D} p.67 (5.1); p.77 ('8,7 mil m3')", "quoted",
     "includes the lower-reservoir gain"),
    ("Vlachovice", "Vlára", "Morava", "new reservoir", "drinking water, flood protection, low-flow augmentation",
     "planned; transboundary EIA with Slovakia", None, None, None, 2034,
     "https://pmo.cz/vodarenska-nadrz-vlachovice/ ; " + PR + "ve-vlachovicich-na-zlinsku-by-mohla-stat-nova-prehrada/ ; "
     + P4 + " p.7 (§24)", "quoted",
     "2015 press release: total volume '20-30 mil. m3' (early concept, not a design value); project site "
     "vdvlachovice.pmo.cz not reachable from here"),
    ("Skalička", "Bečva", "Morava", "lateral dry polder (flood only)", "flood protection", "pre-project preparation",
     None, None, None, None, PR + "povodi-moravy-zahajilo-predprojektovou-pripravu-vodniho-dila-skalicka/", "quoted",
     "dry polder: no water-supply storage, no low-flow augmentation; volumes not on the reachable page "
     "(skalicka.pmo.cz not fetched)"),
    ("Borovnice (LAPV)", None, "Dyje", "LAPV site", None, "Generel LAPV site, case study in PDP Dyje", None, None, None,
     None, f"{D} p.75", "quoted", "volume/river not given in the study; Generel LAPV (mze.gov.cz) not reachable"),
    ("Brodce (LAPV)", None, "Dyje", "LAPV site", None, "Generel LAPV site, case study in PDP Dyje", None, None, None,
     None, f"{D} p.75", "quoted", "volume/river not given; Generel LAPV not reachable"),
    ("Kuřimské Jestřabí (LAPV)", None, "Dyje", "LAPV site", None, "Generel LAPV site, case study in PDP Dyje", None,
     None, None, None, f"{D} p.75", "quoted", "volume/river not given; Generel LAPV not reachable"),
    ("Plaveč (LAPV)", None, "Dyje", "LAPV site", None, "Generel LAPV site, case study in PDP Dyje", None, None, None,
     None, f"{D} p.75", "quoted", "volume/river not given; Generel LAPV not reachable"),
    ("Vysočany (LAPV)", None, "Dyje", "LAPV site", None, "Generel LAPV site, case study in PDP Dyje", None, None, None,
     None, f"{D} p.75", "quoted", "volume/river not given; Generel LAPV not reachable"),
    ("VN Horní Bojanovice", None, "Dyje", "irrigation reservoir (planned)", "irrigation (Hustopečsko)",
     "feasibility study 2020 (SPÚ)", None, None, None, None, f"{D} p.67 (4.5.4.2)", "quoted",
     "end point of the main irrigation pipelines from Nové Mlýny dolní; volume not given"),
    ("Vrch Žebrák; U Žerotínského vrchu", None, "Dyje", "compensation tanks (planned)", "irrigation (Hustopečsko)",
     "feasibility study 2020", None, None, None, None, f"{D} p.67", "quoted", "volumes not given"),
])

# ------------------------------------------------------------------ transfers_interventions.csv
TR_COLS = ["name", "kind", "from_basin", "from_river", "to_basin", "to_river", "status", "capacity_m3s",
           "mean_annual_mil_m3", "value", "unit", "edition", "source", "quality", "note"]
TRANSFERS = _rows(TR_COLS, [
    ("Danube -> Dyje (Altenwörth/Krems -> Vranov)", "proposed inter-state transfer", "Danube", "Dunaj", "Dyje",
     "Dyje (head of VN Vranov)", "idea / pre-feasibility", 4.0, None, 2.0, "m3/s (value = lower bound to CZ)", None,
     f"{P3} p.7, p.15; {P5} p.5; {BIO} p.11", "quoted",
     "2-4 m3/s to CZ (P3), up to 4 m3/s (P5a, BIO); total ~22 m3/s incl. ~18 m3/s for Austrian irrigation"),
    ("Danube -> Weinviertel irrigation", "proposed transfer (Austria)", "Danube", "Dunaj", "Weinviertel (AT)", None,
     "study", 18.0, None, None, None, None, f"{T} p.4; {P3} p.15", "quoted",
     "irrigated area 100 -> ~124 thous. ha arable + ~35 thous. ha vineyards"),
    ("Danube -> Dyje: geometry", "proposed transfer (parameters)", "Danube", "Dunaj", "Dyje", "Dyje",
     "idea", None, None, 60, "km (length 60-80 km)", None, f"{T} p.5; {P4} p.5", "quoted",
     "Danube at Krems ~200 m a.s.l., Vranov operating level ~350 m a.s.l., terrain up to 500 m; pumping unavoidable"),
    ("Danube MZP at ID 1007 (CZ method)", "constraint", "Danube", "Dunaj", None, None, "assessment", None, None,
     789.4, "m3/s", None, f"{P1} p.22", "quoted", "AT method: 1067.1 m3/s"),
    ("Švihov (Želivka) -> Vysočina", "proposed inter-basin supply transfer", "Labe (Želivka)", "Želivka", "Dyje",
     None, "study (Propojování vodárenských soustav JMK+VYS, 2024)", None, None, 0.233, "m3/s (scenario 1)", None,
     f"{D} p.60-62", "quoted", "scenario 2: 0.277 m3/s; scenario 3: 0.308 m3/s (maximum considered)"),
    ("JMK <-> Vysočina water-supply interconnection", "proposed supply transfer", "Dyje", None, "Dyje", None,
     "study 2024", None, None, 0.651, "m3/s (scenario 1)", None, f"{D} p.60-62", "quoted",
     "scenario 2: 0.630 m3/s; scenario 3: 0.544 m3/s; balance surplus 0.64 / 0.86 / 0.85 m3/s"),
    ("Kanál Krhovice-Hevlín -> VN Božice (pumping)", "transfer", "Dyje", "Dyje (kanál K-H)", "Dyje", "Jevišovka",
     "existing", None, 1.61, 1.61, "mil. m3 permitted", None, f"{D} p.38", "quoted", "permitted volume, not actual"),
    ("Lesy ČR - EHO canal -> floodplain forests (2024)", "diversion (fed by Teplý járek)", "Morava", "Teplý járek",
     "Dyje", "floodplain forests", "existing", None, 60.57, 93.3, "mil. m3 permitted", None,
     f"{D} p.30 Tab.11", "quoted", "2024 actual 60.57, 2029 outlook 40, permitted 93.3 mil. m3"),
    ("Jez Pohansko (Dyje below Břeclav)", "intervention (weir for floodplain flooding)", "Dyje", "Dyje", "Dyje",
     "Soutok floodplain", "under construction (Lesy ČR)", 10.0, None, 30.0, "m3/s Dyje flow needed", None,
     f"{D} p.72 (5.4)", "quoted", "10 m3/s into forests already at ~30 m3/s in Dyje (now 90-100 m3/s needed)"),
    ("Březová nad Svitavou groundwater (BVK I+II)", "groundwater abstraction affecting Svitava", "Dyje", "Svitava",
     None, None, "existing", 0.8, None, 800, "l/s (2024 average)", None, f"{D} p.38", "quoted",
     "compensated by VD Letovice (Křetínka) below profile Rozhraní"),
    ("JE Dukovany cooling (VD Mohelno)", "abstraction with partial return", "Dyje", "Jihlava", "Dyje", "Jihlava (Dalešice)",
     "existing", None, 49.92, 0.5, "fraction returned to Dalešice (approx.)", None, f"{D} p.28; p.30 Tab.11", "quoted",
     "2024 abstraction 49.92 mil. m3; outlook 2029 60, permitted 63"),
])

# ------------------------------------------------------------------ pm_measures.csv
ME_COLS = ["measure", "category", "sub_basin", "status", "value", "unit", "description", "source", "quality"]
MEASURES = _rows(ME_COLS, [
    ("Obnova zásobního prostoru VD Nové Mlýny (+35 cm)", "storage", "Dyje", "in preparation", 8.742, "mil. m3",
     "lower + middle reservoir to 170.35 m a.s.l. (lower alone +5.165 mil. m3)", f"{D} p.67", "quoted"),
    ("Jez Pohansko", "floodplain water management", "Dyje", "under construction", 10, "m3/s",
     "flooding of Soutok floodplain forests with 10 m3/s at ~30 m3/s in Dyje", f"{D} p.72", "quoted"),
    ("PDP Dyje drought measures type A", "drought / water supply", "Dyje", "plan", 231, "measures",
     "concrete measures, mostly municipal drinking-water supply (wells, reservoirs, pipelines); plus 1 type B and "
     "1 type C measure", f"{D} p.70", "quoted"),
    ("Small water bodies (JMK spatial analysis)", "retention", "Dyje", "plan", 800, "sites",
     "proposed small reservoirs, ponds, pools in PDP Dyje (type B list)", f"{D} p.71", "quoted"),
    ("Propojování vodárenských soustav JMK + Kraj Vysočina", "water-supply interconnection", "Dyje", "study 2024",
     33, "technical measures", "Tab.25 lists measures 1-33 (e.g. 15 VN Vranov new intake tower, 20 ÚV Švařec - ČS Vír, "
     "29 intensification ÚV Švařec); 78 sources >= 10 l/s analysed, 12 surface", f"{D} p.57-63 Tab.25", "quoted"),
    ("VN Vranov new fixed intake", "water supply", "Dyje", "proposed", None, None,
     "floating pontoon intake to be replaced by a fixed intake tower (measure 15)", f"{D} p.63; Obr.27", "quoted"),
    ("Vír permit reduction", "permits", "Dyje", "done 2025", 1.0, "m3/s",
     "Vírský oblastní vodovod permit cut 1.9 -> 1.0 m3/s", f"{D} p.47", "quoted"),
    ("Závlahy Hustopečsko", "irrigation", "Dyje", "feasibility study 2020", 39.38, "km main pipelines",
     "abstraction from Nové Mlýny dolní (ČS Strachotín), 34 cadastral areas, assumes level 170.35 m", f"{D} p.67", "quoted"),
    ("PM recommended order of measures", "policy", "Dyje", "recommendation", None, None,
     "1) max use of existing sources (operating rules, storage zones, permits, MZP); 2) loss/consumption reduction; "
     "3) new sources (LAPV, intra-basin transfers); 4) transfers from other basins (Danube)", f"{D} p.77", "quoted"),
    ("Vir extraordinary manipulation 2026/27", "drought operation", "Dyje", "approved 2026-11", 3, "mil. m3 saved (up to)",
     "release 650 -> 500 -> 400 l/s, Nov 2026 - Mar 2027", VIR_PR, "quoted"),
    ("Vranov extraordinary manipulation 2026/27", "drought operation", "Dyje", "approved 2026", 4.5, "mil. m3 saved",
     "outflow 2.4 -> ~2 -> ~3 m3/s, Nov 2026 - Mar 2027", VRA_PR, "quoted"),
])

# ------------------------------------------------------------------ pm_climate_outlook.csv
CL_COLS = ["variable", "scenario", "period", "area", "value", "unit", "source", "quality", "note"]
CLIMATE = _rows(CL_COLS, [
    ("mean annual temperature trend", "observed", "2001-2020", "whole Dyje basin (CZ+AT)", 0.7, "degC per decade",
     f"{T} p.1", "quoted", ""),
    ("reference evapotranspiration trend", "observed", "2001-2020", "whole Dyje basin", 23.7, "mm per decade",
     f"{T} p.1", "quoted", "'za jednu dekádu' applies to the sentence"),
    ("mean annual runoff trend", "observed", "2001-2020", "whole Dyje basin", -24.8, "mm per decade",
     f"{T} p.1", "quoted", ""),
    ("share of precipitation leaving as evapotranspiration", "observed", "1981-2020", "whole Dyje basin", 86, "%",
     f"{T} p.1", "quoted", "runoff (surface+subsurface) 14 %"),
    ("share of precipitation leaving as evapotranspiration", "observed", "1981-2020",
     "south Moravia + NE Lower Austria (Weinviertel)", 93, "%", f"{T} p.1", "quoted", "runoff 7 %"),
    ("mean annual temperature change", "CMIP5 RCP4.5", "2021-2050", "Dyje basin", 1.0, "degC", f"{T} p.3 Tab.1", "quoted", ""),
    ("mean annual temperature change", "CMIP5 RCP8.5", "2021-2050", "Dyje basin", 1.2, "degC", f"{T} p.3 Tab.1", "quoted", ""),
    ("mean annual temperature change", "CMIP5 RCP4.5", "2071-2100", "Dyje basin", 1.8, "degC", f"{T} p.3 Tab.1", "quoted", ""),
    ("mean annual temperature change", "CMIP5 RCP8.5", "2071-2100", "Dyje basin", 3.4, "degC", f"{T} p.3 Tab.1", "quoted", ""),
    ("mean annual temperature change", "CMIP6 SSP2-4.5", "2035-2064", "Dyje basin", 1.5, "degC", f"{T} p.3 Tab.1", "quoted", ""),
    ("mean annual temperature change", "CMIP6 SSP5-8.5", "2035-2064", "Dyje basin", 1.7, "degC", f"{T} p.3 Tab.1", "quoted",
     "printed as 'SSP55-8.5'"),
    ("mean annual temperature change", "CMIP6 SSP2-4.5", "2071-2100", "Dyje basin", 3.1, "degC", f"{T} p.3 Tab.1", "quoted", ""),
    ("mean annual temperature change", "CMIP6 SSP5-8.5", "2071-2100", "Dyje basin", 5.3, "degC", f"{T} p.3 Tab.1", "quoted", ""),
    ("mean annual precipitation change", "CMIP5 RCP4.5", "2021-2050", "Dyje basin", -2, "%", f"{T} p.3 Tab.2", "quoted", ""),
    ("mean annual precipitation change", "CMIP5 RCP8.5", "2021-2050", "Dyje basin", -1, "%", f"{T} p.3 Tab.2", "quoted", ""),
    ("mean annual precipitation change", "CMIP5 RCP4.5", "2071-2100", "Dyje basin", -10, "%", f"{T} p.3 Tab.2", "quoted", ""),
    ("mean annual precipitation change", "CMIP5 RCP8.5", "2071-2100", "Dyje basin", -12, "%", f"{T} p.3 Tab.2", "quoted", ""),
    ("mean annual precipitation change", "CMIP6 SSP2-4.5", "2035-2064", "Dyje basin", 2, "%", f"{T} p.3 Tab.2", "quoted", ""),
    ("mean annual precipitation change", "CMIP6 SSP5-8.5", "2035-2064", "Dyje basin", 1, "%", f"{T} p.3 Tab.2", "quoted", ""),
    ("mean annual precipitation change", "CMIP6 SSP2-4.5", "2071-2100", "Dyje basin", 4, "%", f"{T} p.3 Tab.2", "quoted", ""),
    ("mean annual precipitation change", "CMIP6 SSP5-8.5", "2071-2100", "Dyje basin", 0, "%", f"{T} p.3 Tab.2", "quoted", ""),
    ("Vranov inflow-driven mean flow", "Bilan-1995-HIST-History", "historical", "VD Vranov-Znojmo", 8.945, "m3/s",
     f"{D} p.64 Tab.26", "quoted", "release at 99.5 % reliability 4.5, at 97.5 % 5.3 m3/s"),
    ("Vranov inflow-driven mean flow", "Bilan-2050-rcp85-miroc", "2050", "VD Vranov-Znojmo", 5.054, "m3/s",
     f"{D} p.64 Tab.26", "quoted", "99.5 %: 3.0, 97.5 %: 3.3 m3/s"),
    ("Vranov inflow-driven mean flow", "Bilan-2050-rcp85-mpi", "2050", "VD Vranov-Znojmo", 6.615, "m3/s",
     f"{D} p.64 Tab.26", "quoted", "99.5 %: 2.9, 97.5 %: 3.6 m3/s"),
    ("water-supply balance surplus JMK+VYS", "scenario 1 (current use, 60 % of permits)", "50-yr outlook",
     "JMK + Kraj Vysočina", 0.64, "m3/s", f"{D} p.60", "quoted", "with 233 l/s from VN Švihov"),
    ("water-supply balance surplus JMK+VYS", "scenario 2 (optimistic)", "50-yr outlook", "JMK + Kraj Vysočina",
     0.86, "m3/s", f"{D} p.61", "quoted", "with 277 l/s from VN Švihov"),
    ("water-supply balance surplus JMK+VYS", "scenario 3 (pessimistic)", "50-yr outlook", "JMK + Kraj Vysočina",
     0.85, "m3/s", f"{D} p.62", "quoted", "with 308 l/s from VN Švihov"),
    ("profile flow-quantile changes P10..P90 for 2050/2085", "VÚV TGM climate series", "2050, 2085",
     "Dyje study profiles", None, "%", f"{D} p.50-56 Tab.24", "quoted",
     "NOT EXTRACTED: Tab.24 is an image heat-map"),
])
CLIMATE += [
    {"variable": "reservoir reliability (Pt) at permitted abstractions", "scenario": "VÚV TGM climate series",
     "period": "2050 (2040-2070)", "area": r["reservoir"], "value": r["value2"], "unit": "%",
     "source": r["source"], "quality": "quoted", "note": r["note"] or "real abstractions: 100 %"}
    for r in RULES if r["rule_type"] == "reliability_2050"
]

# ------------------------------------------------------------------ balance_reference_numbers.csv
BR_COLS = ["quantity", "area", "period", "value", "unit", "source", "quality", "note"]
REFERENCE = _rows(BR_COLS, [
    ("area of dílčí povodí Dyje (CZ)", "Dyje", None, 11162.7, "km2", f"{D} p.9", "quoted", ""),
    ("active (zásobní) storage of 26 significant reservoirs", "Dyje", None, 308.9, "mil. m3", f"{D} p.18", "quoted",
     "11.2x the active storage of >1 mil. m3 reservoirs in the Morava sub-basin above the Dyje confluence"),
    ("active storage of reservoirs >1 mil. m3, Morava above Dyje", "Morava", None, 27.6, "mil. m3", f"{D} p.18",
     "derived", "308.9 / 11.2. reservoirs.csv (pmo.cz pages) gives 25.0 for the five PM reservoirs >1 mil. m3 "
     "(30.2 incl. Dlouhé Stráně lower+upper, a pumped-storage plant)"),
    ("total abstractions (POD+POV)", "Dyje (study)", "2024", 148.48, "mil. m3", f"{D} p.25 Tab.10", "quoted",
     "excludes Lesy ČR EHO->floodplain diversion"),
    ("total abstractions (POD+POV)", "Dyje (study)", "2002-2024 mean", 146.77, "mil. m3", f"{D} p.25 Tab.10", "quoted", ""),
    ("groundwater share of public supply", "Dyje (study)", "2002-2024", 77, "%", f"{D} p.31 (3.4)", "quoted",
     "'přibližně 77 %'"),
    ("Q90 (90 % duration) natural vs influenced flow, Ladná (Dyje)", "Dyje", "1991-2020", 6.5, "m3/s", f"{D} p.35",
     "quoted", "influenced 12.5 m3/s: reservoirs double the low flow"),
    ("Q355d difference 1931-1960 vs 1991-2020, Znojmo", "Dyje", None, 1.0, "m3/s", f"{D} p.35", "quoted",
     "shows reservoir influence on low flows"),
    ("Pt recommendation", "general", None, 95, "%", f"{D} p.37", "quoted", "99.5 % for the most important purposes"),
    ("count of control profiles with Pt < 95 % (real use)", "Dyje", "1991-2020", 6, "of 19", f"{D} p.38", "quoted", ""),
    ("count of control profiles with Pt < 95 % (permitted use)", "Dyje", "1991-2020", 7, "of 19", f"{D} p.45", "quoted",
     "text lists 8 names"),
    ("Dukovany cooling abstraction", "Dyje", "2024", 49.92, "mil. m3", f"{D} p.30 Tab.11", "quoted", ""),
    ("Březová abstraction (BVK I + II)", "Dyje", "2024", 800, "l/s", f"{D} p.38", "quoted", "22.4-26.9 mil. m3/yr range (p.28)"),
    ("surface irrigation abstraction typical", "Dyje", None, 9.5, "mil. m3/yr", f"{D} p.27", "derived",
     "text: 'kolem 9-10 mil. m3/rok'; midpoint"),
    ("Danube MZP ID 1007 (CZ / AT method)", "Danube at Altenwörth", None, 789.4, "m3/s", f"{P1} p.22", "quoted", "AT: 1067.1"),
])


ALL = {
    "reservoir_rules.csv": (RULES, RULE_COLS),
    "planned_reservoirs.csv": (PLANNED, PLAN_COLS),
    "pm_measures.csv": (MEASURES, ME_COLS),
    "pm_climate_outlook.csv": (CLIMATE, CL_COLS),
}
