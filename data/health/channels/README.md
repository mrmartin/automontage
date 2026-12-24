# channels: straightened channels, valley floors, storage gain, bank trees

Script: `voda/health/channels.py` (stages download, lines, sample, rule, floodplain, shade, tables). Raw data and
caches: `data/raw/channels/` (not in git). Made 24 December 2026. Czech part only for channel shape: abroad the
model's streams are terrain-derived lines, so straightness and gain are blank there (248 units).

## Sources
| what | source | licence |
|---|---|---|
| terrain DMR5G, flown 2009-2013, height error 0.18 m open / 0.30 m forest: whole basin at 25 m; 792 windows at 2 m; 749 tiles of 2 km at 5 m along the rivers | ČÚZK, ags.cuzk.gov.cz/arcgis2/rest/services/dmr5g/ImageServer | © ČÚZK |
| surface DMP1G, 211 windows (tree check) | ČÚZK, same server, dmp1g | © ČÚZK |
| current stream axes, piped stretches | ČÚZK, ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS, layer 93 | © ČÚZK |
| flood zones D01-D05 ("orientation only") | VÚV TGM, dibavod.cz/data/download/dib_D01...D05 | cite VÚV TGM |
| trees, land cover | ESA WorldCover 2021, 10 m (on disk) | CC BY 4.0 |

About 830 MB came from the ČÚZK server, over the 700 MB set for it; the last 49 river tiles were therefore not
fetched. Missing: the Vsetínská Bečva, 45 % of the Bečva, 17 % of the Morava and 23 % of the Dyje (partly Austrian bank).

## Files
* `reach_channels.parquet` - one row per `rid`. sinuosity; straight_share (0-1) and `straightened` (over half);
  piped_share; bank_height_m, top_width_m, bottom_width_m, channel_area_m2 (lidar regression, as lidar sees them, to the
  level of the land beside the channel); channel_depth_m (corrected, see below); valley_floor_1m/2m_ha (draining straight to
  the reach); tree_share_10m/20m, `_cal`, no_tree_share; restorable_m, extra_length_m, bed_rise_m, soil_water_gain_m3
  (central case); `mapped` False = abroad.
* `unit_channels.csv` - the same per `uid` (2,918 rows), with land cover of the floor, flood zones, dikes, low/central/high.
* `basin_totals.csv`, `by_order_and_landscape.csv` - sums. `kind` says measured or derived.
* `lidar_sections.csv` (791 points, `rid`), `section_regression.csv` (coefficients on ln), `natural_reference.csv`,
  `lidar_bias.csv`, `label_check.csv` (112 hillshade labels: S straightened, N natural, U unsure).

## Key numbers
**Straightened** (derived): 10,265 of 26,337 km, 39 %. Plain 69 %, highlands 34 %, flysch 30 %. Corrected for the errors of the
rule 38 % (29-42 %). Rule: the stream is thinned to straight stretches; a node counts if the stretches around it are over
1.5 times those of wooded streams of the same size (2.0 times on slopes over 5 %) and sinuosity is under 1.10, or over 2.0 (2.7) times.
Check by eye on lidar hillshade: 61 of 66 straightened and 28 of 30 natural points right. The first 64 points set the limits; the other
48 were labelled before the rule was run on them (24 of 27 and 11 of 12). The labels are one reader's. The rule finds straightness, not cause.
**Piped** (measured): 904 km.
**Published**: 28.4 % of Czech stream length modified in the 1990s (AOPK journal); 21,568 of 76,000 km (MŽP 1995, cited in a study of the
Otava); a third of the larger and nearly 40 % of small farmland streams (Springer chapter 978-3-030-18363-9_3). Povodí Moravy
keeps over 3,400 km of regulated channel and just under 1,100 km of dikes (annual report 2019). The Morava was about 329 km
long in 1880 and 267 km now (Masaryk University study of the third military survey). Ours: 262 km mapped, 40 km regained (20-70).
**Depth** (lidar, 620 usable points): median 0.4-0.8 m on straightened streams below 20 km² in plain and highlands. Small straightened
streams are NOT deeper than winding ones; from 100 km² in the plain they are (1.4-1.9 m against 0.9-1.3 m).
Regression error: factor 1.8 for depth, 1.5 for top width, 2.2 for area; cross-validated R² 0.44, 0.57, 0.65 (on ln).
**Valley floor** (derived; land less than 1 m above bank level): 3,611 km², 1,666 km² on streams over 5 km². Under 2 m: 4,313 km².
Arable 40 %, trees 33 %, grass 17 %, built 6 %. Holds 976 mil. m³ at 0.3 m and 1,626 at 0.5 m if ALL unbuilt floor were
wet at once: a ceiling, not a plan. The official 100-year zone is 1,354 km² (measured); 86 % of it lies on our 1 m floor.
**Cut off** (derived): of 976 km² of floor checked on rivers over 300 km², 297 km² (30 %) lies behind a dike or road bank and outside the
20-year zone; 155 km² also outside the 100-year zone; 462 km² behind any crest. The crest search finds 431 km of bank.
**Restoring** 9,413 km (straightened, banks not built up), low / central / high:
| | low | central | high |
|---|---|---|---|
| extra channel length, km | 706 | 1,470 | 2,686 |
| bed raised, mean m | 0.07 | 0.20 | 0.45 |
| re-wetted soil water, mil. m³ | 0.24 | 3.9 | 29 |
| the same per restored km, m³ | 26 | 411 | 3,082 |
| bankfull channel volume, mil. m³ | -8 | -21 | -36 |

A natural channel is smaller: the channel itself holds LESS. The room is on the 1,484 km² of unbuilt floor beside these reaches.
**Bank trees**: WorldCover shows trees on 64 % of the 20 m strips. Against lidar heights over 3 m at 211 points it reads too high (54 %
against 39 %); calibrated 45 %. 5,839 km have no tree on either side, 9,457 km at least one bare bank (measured, WorldCover).

## Assumptions
* Natural state = streams the rule does not flag: sinuosity at their 50/75/90 %, depth at their 50/25/10 % quantile. Many of these
  are altered too, so the low case is cautious.
* Lidar flattens narrow ditches: true depth about 0.25 m more in a simulation (point density assumed). In tile-drained farmland it reads 0.5 m,
  less than drains need, so at least 1.0 m (central) or 1.3 m (high) is taken there. This is a guess; field survey would settle it.
* Bed raised by at most 0.5 / 1.0 / 1.5 m. Re-wetted strip 10 / 25 / 45 m a side: measured beside ditches in North Carolina, 12 m and 41 m
  (Skaggs, Chescheir, Phillips 2005). Half the rise on average over the strip.
* Drainable porosity from clay, silt and sand shares with 2, 8 and 21 % (ranges 0-5, 3-19, 10-28; Johnson 1967, USGS WSP 1662-D; quoted
  from memory, the table itself was not seen).

## How sure
Straightened share per unit: good for ranking, about ±10 points (our judgement). Piped length: as good as the map. Depth of small channels: weak. Soil water gain:
order of magnitude. Valley floor on headwaters: too wide, one 25 m cell is the least width; use the column for streams over 5 km².
Our bank level is 0.3 m too high on average
and more than 1 m off at 23 % of the lidar points (41 % on rivers over 100 km²), so the floor is some 200 km² too wide. Dikes: road banks count too; gaps and low crests are missed.

## Not obtained
All literature above was read as search extracts, not in full: casopis.ochranaprirody.cz, link.springer.com, icpdr.org, keep.eu, journals.muni.cz,
pmo.cz and is.muni.cz are outside the allowed network. No published area of cut-off floodplain on the Morava was found. No surveyed
cross-sections. The Danube Floodplain project (keep.eu, deliverable 3.1.3) probably holds the Morava areas.
