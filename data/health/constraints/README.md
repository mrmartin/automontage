# constraints: what forbids, limits or helps holding water

Strand `constraints`, 24 December 2026. Code: `voda/health/constraints.py` (download, grids, counts, parcels, tables).

## Sources (all open map services or files, read 24 Dec 2026)
| what | source | note |
|---|---|---|
| slope deformations: 15,353 polygons, 5,089 points in the box around the basin | Czech Geological Survey (CGS), mapy.geology.cz, `Geohazardy/svahove_nestability` | (c) CGS; activity: active / temporarily calmed ("dormant") / calmed ("stabilised") |
| map sheets surveyed for slides at 1:10 000 (598) | CGS, `Prozkoumanost/prehled_mapovani_svahove_deformace` | elsewhere the register is incomplete |
| susceptibility to sliding, 3 classes | CGS, `Geohazardy/sesuvna_nachylnost`, drawn as an image at 25 m | a model of the CGS, not a survey |
| young valley fills | CGS, geological map 1:50 000, `Geologie/geologicka_mapa50` | |
| parks, reserves, Natura 2000, 17,080 springs and wells | CUZK, ZABAGED layers 4, 5, 147, 148, 19 (129 landslide/scree: 1.2 km2 only, not used) | licence not checked |
| land parcels | CUZK, RUIAN layer 0, counts only | plan catchments |
| forest ownership 2025 | forestry institute NLI, gpc.nli.gov.cz tiles `ILES/majd/2025` | no licence stated; its vector service timed out |
| protection zones, CHOPAV, spa waters | DIBAVOD C09-C12 on disk | cite VUV TGM |
| wells | Geofond points on disk | about 9 % of the wells in use |

## Tables
* `constraints_units.csv`: all 2,918 units, 76 columns. Shares in % of the unit unless named otherwise; blank = unknown (abroad: no slide, water or nature register) or unit under 1 ha.
* `plan_catchments_verdict.csv`: the 306 (108 core) with verdict, reason, revised core flag, dry days, names of reserves and water zones.
* `totals.csv`: basin, Czech part, flysch, plan, core. Shares are of the Czech part. `verdict_totals.csv`, `verdict_sensitivity.csv`, `slides_by_slope.csv`.

## Rules (OURS)
* Small stream here: Strahler 1-3. Corridor: 100 m each side. Dry days as in the project: orders 1-2.
* Valley floor: in the corridor and (young valley fill under 7 deg, or terrain at most 1.5 m above the stream and under 5 deg). 10 m cells; terrain 25 m, includes tree tops.
* No-go: any mapped deformation, or within 50 m of an active or dormant one.
* Usable floor: valley floor, not no-go, 25 m from built-up cells, 50 m from a mapped well or spring, outside water zone stage 1.
* Slopes for valley-floor measures only: flysch over 8 deg (78 % of the mapped slide area in the flysch lies there; slides cover 9-12 % of that ground, 0.5-3 % below 6 deg); other rock over 15 deg; or high susceptibility.
* Class **avoid**: a third or more of the corridor is no-go. **Free**: under 1 % no-go and under a third of the unit on slopes as above. **Valley floor only**: the rest.
* Retention: 3 mm over the unit (6 mm x half effort, `feasible.py`; confirmed: 8.15 mil. m3 in the 306, 2.87 in the core), 0.5 m deep. ASSUMPTION: 25 % (10-50 %) of the usable floor can become pools.
* Verdict: **drop** (the retention, not the other measures) = class avoid, or room for under half of the volume. **Limits** = valley floors only, volume cut, 25 % or more of the unit in water zone stage 1-2, or 25 % or more of the usable floor in a reserve or Natura site. **Go** = the rest. Abroad: not assessed.
* `dry_days_limited`: plan at half effort plus the lost effect of retention, read between the runs with 2 and 6 mm. An estimate, not a new model run.

## Key numbers
MEASURED (registers)
* Czech part: 3,968 active, 9,079 dormant, 2,595 stabilised slides, 437 km2, 2.1 % of the land. Flysch: 7.1 %. The 306: 6.4 %. Core: 9.5 %.
* 38 % of the Czech part was surveyed for slides at 1:10 000; flysch 86 %, core 86 %.
* Protected nature: 17.6 % of the Czech part, 47 % of the core (landscape area 43 %, Natura sites 36 %).
* CHOPAV: 15 % of the Czech part, 42 % of the core. Water zones stage 1-2: 8 % and 17 %; old stage 3: 4 % and 21 %.
* State holds 53 % of the registered forest of the basin, 38 % in the core.

DERIVED BY US
* 22 % of the ground within 100 m of small streams in the core is no-go (17 % with a 25 m margin, 32 % with 100 m); basin 6 %.
* Usable floor: 186 km2 in the 306, 33 km2 in the core.
* Of 7.07 mil. m3 planned in the Czech part of the 306, 6.5 (5.4-6.9) fit on usable valley floor. Core: 1.9 (1.4-2.1) of 2.22. Abroad 1.07 and 0.65 planned: slides unknown.
* The 306: 81 go, 168 with limits, 35 drop, 22 abroad. After the drops 5.8 mil. m3 remain, in 249 catchments; 245 still come back.
* Core 108: 23 go, 60 with limits (13 with less retention), 14 drop, 11 abroad. Revised core: 83 catchments, 554 km2, 654 km of small streams, 1.6 mil. m3.
* Dropped from the core: uid 2888, 1267, 2903, 607, 2902, 577, 581, 2866, 2912, 1200, 2891 (slides); 1968, 2119, 1855 (no room).
* Mapped within 100 m of small streams, Czech part: 2,348 wells, 2,059 springs, 6,909 Geofond wells.
* Only 6 % of the usable floor in the core is state or town forest; 34 % is grass, 25 % arable, 41 % under trees. Median 7 parcels per ha along core streams: many owners.
* 21 % of the core's forest, 5 % of its drained and 4 % of its sealed land is no-go. Do not close drains or soak roof water there.

FROM LITERATURE (all read as search extracts, not in full)
* Slides of July 1997 (VSB reports, geologie.vsb.cz/svadef): at one, groundwater fell 1.5 m as the rain eased and the slide slowed (site not clear from the extract); at Jablunka, draining the foot helped to calm it.
* Krejci and others 2002, Phys. Chem. Earth, "Slope movements in the Flysch Carpathians ... 1997" (sciencedirect.com/science/article/abs/pii/S147470650200178X): slides set off by the July 1997 rain.
* Infiltration guidance, Ministry for Regional Development 2019 (mmr.gov.cz, "Vsakovani srazkovych vod"): check slope stability where slides are near. A tzb-info.cz article on the draft of CSN 75 9010 names slides with slopes over 15 deg; the standard itself was not read.
* Water Act 254/2001, s. 30: no entry to stage 1; stages 1-2 ban what harms yield or quality. Environment ministry note (mzp.gov.cz, file OOV_sdeleni_OPVZvsPHO_220328): those bans do not apply to old stage 3 zones.
* Water Act s. 28: in CHOPAV draining of forest and farmland and loss of forest are banned to the extent set by government orders (heis.vuv.cz). This supports the plan.
* Nature Act 114/1992, s. 26: changing the water regime is among the basic bans in landscape areas, so consent is needed. Money: AOPK call NPO-POPFK 1/2025 paid for pools and wetlands, up to 250,000 CZK a project; closed.
* Briggs and others 2019, Sci. Total Environ. 685, 357-369: more iron, manganese and arsenic in water returning from beaver ponds (Colorado). Reason to keep pools away from wells; our 50 m is an assumption.

## How sure
* Slides: good where surveyed. 19 of the 83 revised core catchments and 104 of the 249 kept in the plan lie mostly outside surveyed sheets.
* The verdict depends on our thresholds: 10 to 33 of the 97 Czech core catchments dropped (14 as used), see `verdict_sensitivity.csv`. It is a desk filter; each site needs an engineering geologist.
* Valley floor: 1:50 000 map and coarse terrain. With the mapped fills alone 5.8 instead of 6.5 mil. m3 fit.
* The susceptibility map does not replace the register: 41 % of the mapped slide area lies in its low class, 42 % in its high class.
* Buildings from satellite land cover; roads, pipes and flood safety not checked.

## Not obtained
* Slides, water zones and nature abroad (22 of the 306, 11 of the core): no Slovak or Austrian register read.
* Owners of farmland: not in the open services; parcel counts only. Decisions on single protection zones not read.
