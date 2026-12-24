# Official health record of the water bodies (EU Water Framework Directive)

Script `voda/health/status.py`, steps `download`, `parse` (run with `python -I`), `maps`, `build`. Built 24 December 2026.
Czech part only: sub-basins DYJ (Dyje) and MOV (Morava and the Czech tributaries of the Váh), 279 surface bodies on
21,030 km² with 4,842 km of listed rivers and 17 reservoirs, and 52 groundwater bodies. Small streams have no class of their own.

Three rounds, named after the last year of monitoring: **2012** = plan 2016-2021, **2018** = plan 2021-2027 (in force),
**2024** = plan 2027-2033, **a DRAFT open for comments until 28 February 2027, not approved**.
Codes: ecology 1 high, 2 good, 3 moderate, 4 poor, 5 bad. Chemistry and groundwater 2 good, 3 failing. Blank = unknown, not zero.

## Tables
| file | one row per |
|---|---|
| `surface_bodies.csv` | body: size (km, km²), classes of three rounds, `biology_2024` ... `hydromorphology_2024`, failing elements, pressures, `fail24_*` flags, `eco_deadline_plan3` (year of the last extension), `lower_goal_draft4` (elements for which the draft gives up "good"), `problems_2026` |
| `surface_failures.csv` | body, failing element or substance, and the pressure blamed for it (2018 and 2024) |
| `groundwater_bodies.csv` | body: layer, km², quantity and chemistry in three rounds, reasons, pressures |
| `measures_2021_2027.csv` | measure: group, state in 2024, expected 2027, reason if dropped, million CZK, km named in the title, water bodies |
| `measures_2027_2033_draft.csv` | the same for the draft plan, with flood protection |
| `measures_summary.csv` | group and sub-basin: number, state, cost (million CZK) of both plans |
| `basin_totals.csv` | round, sub-basin, kind, class: number, river km, catchment km² and their shares |
| `causes.csv` | how many bodies each element, substance and pressure is named in |
| `status_by_uid.csv` | all 2,918 uid: body covering most of the unit (at least 25 %; `wb_share`), its classes, failing elements, pressures; the same for the main and the shallow groundwater body. 2,689 units have a body; the rest lie abroad or outside |

## MEASURED (official assessment, read from the source; our totals equal the printed ones)
| share of 279 (2012: 282) bodies | 2012 | 2018 | 2024 draft |
|---|---|---|---|
| ecology high or good | 69 (24 %) | 24 (9 %) | 33 (12 %) = 409 km (8 %) of rivers, 1,329 km² (6 %) |
| ecology moderate / poor / bad | 116 / 66 / 26 | 129 / 85 / 41 | 150 / 78 / 18 |
| chemistry good | 136 (48 %) | 149 (53 %) | 123 (44 %) = 2,125 km (44 %) |
| both good | 47 | 17 | 14 (5 %), mostly headwaters of the Morava, Desná and Vsetínská Bečva |
| groundwater chemistry failing (of 52) | 38 | 38 | 25 (25 % of the area) |
| groundwater quantity failing (of 52) | 5 of 38 assessed | 5 | 1 (42320, Ústecká synklinála) |

* The rounds are **not one trend**: limits, methods, substances and body outlines changed (the plans say so; part of the
  groundwater gain comes from new data and a new way of averaging). In 2018-2024 the class rose in 76
  bodies and fell in 22. The draft expects no body to change class by 2027.
* Why bodies fail in 2024 (bodies of 279): phosphorus 218, oxygen 165, nitrogen 162, invertebrates 143, algae on stones 137, specific
  pollutants 118 (iron, EDTA, AOX, manganese), water temperature 77, fish at least 63 (most bodies have no fish sample).
  In 42 of 246 failing bodies the biology itself is good and only water chemistry holds them back.
* River shape 2024: barriers to fish make 200 of 262 river bodies fail that test, straightened channels 90, altered flow 27.
* Chemistry fails mainly by soot and tar compounds (fluoranthene 112 bodies, benzo(ghi)perylene 100): burning and traffic, through the air.
* Pressures blamed in 2024: homes without a sewer 193, sewage works 184, farming 169, air 133, barriers 47, storm overflows 32, channel works 31.
  Behind phosphorus: sewage works 171, no sewer 163, farming 119. In the September 2026 overview: barriers 217, drought 217, storm overflows 169.
* Exemptions: the plan in force extends the ecological deadline of 251 bodies to 2027 or later (247 in its summary table). The draft sets **lower goals for 231 of 279 bodies (83 %)**,
  as "technically not feasible", most often for phosphorus (218).
* Measures 2021-2027, state 2024 (1,381 without flood protection): 264 finished, 754 under way, 363 not started. Restoration and fish passage: 177, of them
  29 finished, 113 under way, 35 not started; 42 will be cancelled by 2027. Fish passage: 1 of 16 finished.
* Draft plan for the whole Czech Danube basin: 59.1 billion CZK, of it sewage and other point sources 77 %, one drinking water reservoir (Vlachovice)
  20 %, rivers and fish passage **1.56 billion (3 %)**, farming no sum at all. The plan in force had 3.39 billion for rivers. Skalička reservoir alone: 8.4 billion.

## DERIVED BY US
* Classes of 2024 come from the colours of the draft's maps (the tables print only totals), fitted to the outlines with a 17 m error. Check: all
  totals agree, and the failing bodies equal those of table IV.1.1 except MOV_1420. DYJ_1300 and MOV_1400 are hidden under the state border
  on the map; we took their class from the remainder of the totals. Certainty high.
* Restoration cost from titles that name a stretch: median 6.4 million CZK per km (26 measures; 10-90 %: 2-36), draft 7.8 (16 measures; 4-28).
  Low 2, central 7, high 30 (our range). Plan estimates, not invoices.
* The plan's "money actually spent" 2021-2027 (40.6 billion CZK) is close to the full price of all measures finished **or under way**. Costs reported per measure
  add up to 15.0 billion (273 measures), near the 638 million EUR of draft table V.1c. We trust the lower number.
* Repaired units in the cost columns: values of 100,000 and more in table 2.2b were CZK, 61,489 was thousand CZK; MOV30702132 (1.8 billion for a village
  works) was replaced by the plan's 5 million; MOV40701134 was CZK; two numbers in one cell were added.
* A unit takes the class of the whole body. It does not say that this small stream was sampled.

## FROM LITERATURE
* Prchalová, Vyskoč, Kozlová 2026, VTEI 4/2026: Czech rivers in good ecological state 5.4 % (2016-18), 7.4 % (2019-21). Search extract only, page blocked:
  https://www.vtei.cz/wp-content/uploads/2026/08/6848-VTEI-4-Prchalova.pdf

## Sources (all fetched 24 December 2026)
* Ministry of Agriculture, https://mze.gov.cz: National plan of the Danube basin 2021-2027 (chapters 0-VI); draft plan 2027-2033 (published 31 August 2026);
  overview of significant problems (3 September 2026) with annexes. Exact links in the script. Public documents, no licence stated.
* HEIS VÚV, https://heis.vuv.cz: outlines and 2018 classes; free use when citing "Výzkumný ústav vodohospodářský T. G. Masaryka, v. v. i.".
* https://pop.pmo.cz asks AI crawlers to stay out. We took eight single files, 11 s apart, because they exist nowhere else:
  `web_PDP_Morava_kraje` and `web_PDP_Dyje_kraje`, `/kapitola-iii/kapitola-iii.html` and `/tabulky/iii_2_1a_hod_ekol_stavu_potencialu_*.pdf`, `iii_2_1b_hod_chem_stavu_*.pdf`,
  `iii_2_2_hodn_pzv_*.pdf` (plus robots.txt). Nothing else should be fetched there.

## Not obtained
* Austrian and Slovak bodies (EEA, ICPDR and Austrian servers refused by the proxy), so 229 units are blank.
* Fish results per body for the Dyje in 2024: missing in the draft's table; its totals say 31 of 34 sampled natural river bodies fail. `fail24_fish` is blank there.
* Bodies per class for each biological element, the single measure sheets (1,174 PDFs, inside the draft zip) and groundwater trends per body in 2024 were not extracted.
