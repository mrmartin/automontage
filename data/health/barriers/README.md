# Strand `barriers`: weirs, piped streams, canals, wetlands, and room for new ones

Made on 24 December 2026 with `python -m voda.health.barriers download streams weirs wetlands lost_ponds sites table`.
Everything covers the Czech part only (21,161 of 25,379 km²; 2,708 of 2,918 catchments). Abroad is blank, not zero.

## Files
| file | content |
|---|---|
| `uid_table.csv` | one row per uid (2,918): km of piped, intermittent and canal lines; barrier counts and density per km; ha of marsh, ponds, lakes; springs; lost ponds; ha of possible sites (`_low/_central/_high`); `plan_need_ha` |
| `totals.csv` | the same summed for the basin, the 306 plan catchments and the 108 core ones |
| `barriers.csv` | 6,333 points: `type`, `source`, river, uid, rid, `pos_m` along the reach, `snap_m`, km to the basin outlet, upstream area, `fish_pass_known` |
| `rivers_free_length.csv` | rivers over 50 km²: barrier sites, mean and longest free length on the main stem, without and with old-map weirs |
| `priority_barriers.csv` | 41 weirs by gain: `rank_any` (connectivity of the whole network), `rank_from_sea` (joining on from the Danube side) |
| `reach_map_flags.parquet`, `check_dry_streams.csv` | per rid: share drawn as intermittent or piped, with modelled dry days; summary by stream order |
| `pipes_ground.csv` | laser test of 264 piped runs and 133 open brooks (`voda/health/pipes.py ground`): length, median depth of the channel, share of places with a channel over 0.3 m |
| `lost_ponds_points.csv` | 1,492 ponds over 0.5 ha of 1836-1852, with today's land use (957 still ponds, 535 gone) |
| `wetland_sites_25m.tif` | central case: 1 flat valley floor, 2 of it drained, piped or ditched, 3 of it only beside a straight stream |
| `literature.csv` | published numbers with link and what was read |

## Sources
* ČÚZK ZABAGED 1:10,000, map service `ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS`, © ČÚZK, 24 Dec 2026 (layers in the script).
* DIBAVOD A02, A04, A06, I01 (VÚV TGM; canals and I01 weirs from the 1:50,000 map of 1986-1999), already in `data/raw/dibavod`.
* Map "Současný stav historických rybníků", VÚV TGM and UP Olomouc 2013, 1:400,000 (heis.vuv.cz, project QJ1220233).
* Tile drainage: MZe mask in `data/interim`. Terrain: Copernicus 30 m. Land cover: ESA WorldCover 2021.

## MEASURED (counted from the maps)
* Streams 28,475 km; **1,298 km underground (4.6 %)**, 1,176 km of it in runs over 50 m. It lies under built-up land 326 km, grass 362,
  forest 357, fields 248. Includes natural cave streams of the Moravian Karst (Punkva, 12 km).
* Drainage canals 3,859 km (1986-1999); 1,044 km of them lie within 30 m of a water line on today's map.
* Drawn as intermittent: 2,788 km (9.8 %); 17 % of first-order length.
* Weirs 1,334 (and one more seen on the aerial photo, Lanžhot, river km 74.1), large dams 59. A further 1,169 weirs are only on the old map: gone, small, or on side channels.
* Marsh 2,178 ha (0.10 % of the area, median patch 0.5 ha, 28 % in Natura or small reserves), peat 7 ha. Ponds 9,287 ha (6,738),
  reservoirs 5,600 ha, flooded pits 1,733 ha, natural lakes and oxbows 272 ha. Springs 3,562.

## DERIVED BY US
* 3,771 pond dams: places where a mapped stream leaves a pond of over 0.1 ha.
* Weirs, dams and pond dams: 0.19 per km of stream. On streams over 50 km²: 0.29 per km, against 0.66 per km in the national survey that
  counts steps from 0.2 m. **So our list holds under half of the barriers.** On the Dyje it agrees with the VÚV list (26 and 26, compared by
  number, not one by one); on the Moravská Dyje it has 18 against 25.
* Mean free length: Morava 5.6 km, Dyje 8.4, Bečva 5.1, Svratka 4.3, Jihlava 3.1, Svitava 2.9, Oslava 2.9, Haná 3.5, Kyjovka 11.0,
  Velička 1.4. Rivers over 50 km²: 3.8 km. These are upper values, as low steps are missing.
* **About 102 km of river over 50 km² is joined to the Danube today.** Opening eleven weirs (`rank_from_sea` 1-11: the
  lowest on the Kyjovka, nine on the Morava from km 5 to 114, one on its relief channel at Vnorovy) joins 399 km (218 to 431, see the check below). Assumes no barrier on the Slovak-Austrian stretch, and that a pass works fully.
* Lost ponds: 535 of 1,492 (36 %), 418 of them now field or grass; at least 1,125 ha from the size classes. Ponds given up before 1836 are missing.
  Read off the map by colour; position good to about 100 m.
* Possible sites: cropland or grass, at most 2 m above and 125 m from a stream of order 1-3, slope to 3 %, and drained, piped or ditched:
  **621 km² (296 to 1,118)**; 59 km² (31 to 97) in the 306 plan catchments, 6.1 km² (2.8 to 12.1) in the core. Upper bound: roads,
  owners, soils and protected land are not taken out.
* The plan needs 16.3 km² there. **Only 110 of 306 catchments (83 to 161) have room for their own share**, and 7.2 km² (5.4 to 9.5) of
  the 16.3 fits where it is needed. Narrow floors under about 50 m do not show in the 30 m terrain and forest floors are left out, so steep
  flysch valleys are underrated.
* Dry streams: the model has 67 % of first-order length without groundwater-fed flow for over 90 days a year; the map draws 17 % as
  intermittent. Between catchments the two agree weakly (Spearman 0.28; AUC for single first-order reaches 0.63). The map is a surveyor's
  judgement, not a flow record, so this does not refute the model; it gives its level no support.

## FROM LITERATURE
See `literature.csv`. The often-quoted wetland loss (1.3 million ha around 1950, 350,000 ha left) goes back to Just et al. 2003, which we did not
see; no method was found, and another page gives 1.5 % of the country (about 118,000 ha). Use it as an order of magnitude only.

## Not obtained
* **Weir heights**: neither map gives them. ČÚZK's elevation service refused point sampling (403, "administrative rules"); not pursued.
* AOPK barrier database, survey of 25,000 km and priority list (vodnitoky.ochranaprirody.cz, gis.nature.cz): hosts not allowed here. The 2020
  annex on mzp.gov.cz answers 403, the 2026 annexes were not found. The migration studies for Morava and Dyje (zakazky.eagri.cz): not allowed.
* **Fish passes**: only seven known ones are marked (Lanžhot boulder ramp, Břeclav, Lednice, Bulhary, Krhovice, Nedakonice, Veselí). Lednice and
  Lanžhot rest on search extracts. Others may exist, so check the priority list against AOPK before use.
* AMBER figures for Czechia: no country value found. ZABAGED layer 95 "steps" are terrain edges (38 of 1,714 in a test square touch a stream): not used.
* ZABAGED catalogue (geoportal.cuzk.gov.cz) not allowed: the exact rule for "intermittent" and the smallest weir mapped are unknown to us.

## Check of weirs against the laser terrain model (`voda/health/weirsteps.py`, 25 December 2026)

| file | content |
|---|---|
| `weir_steps.csv` | water level step (`step_m`) at every barrier record on rivers over 50 km² that has 5 m laser ground |
| `weir_heads.csv` | the eleven weirs of the plan with their measured head |
| `weir_old_route.csv` | the weirs only the 1:50,000 map shows on the joined rivers; `holds` = step over 0.5 m |
| `weir_hidden.csv` | sharp steps along the route; many of those without a record are errors of the river line (seen on aerial photos), some may be sills |
| `weir_recount.csv` | river length joined with the Danube under different assumptions |

Source: ČÚZK DMR5G and Ortofoto through ags.cuzk.gov.cz. `to_outlet_km` in all tables was one reach too short at every confluence before this date.
