# Reach layer (`python -m voda.prep.reaches`)

Generated 2026-12-03; runtime 135 s.

## Files
* `reaches.parquet` – one row per reach (no geometry): rid (0..n-1), source (dibavod | dem | synthetic),
  utokj_id / piece / tok_id (DIBAVOD ids, -1 otherwise; piece = part of an A02 segment cut at unit
  boundaries), name, uid (unit holding most of the reach length; for DEM
  and synthetic reaches the unit they lie in), next_rid (-1 = leaves the domain or terminal), next_uid,
  length_m, local_area_km2 (from the label raster), up_area_km2 (accumulated along next_rid), strahler,
  elev_up_m / elev_down_m (min of the 3x3 DEM cells at the end points; Copernicus DSM, EGM2008), slope (m/m,
  floor 1e-4), is_unit_outlet (per unit the reach leaving it into unit `down` – or the domain – with the largest
  up_area; fallback: largest leaving reach), in_pond / pond_area_ha (largest A05 water body >= 0.5 ha the reach crosses),
  topo_fix (repair flag), has_fork (A02 bifurcation at the reach end).
* `reaches.gpkg` – lines (EPSG:3035, simplified 5 m) with key attributes.
* `reach_catchments_25m.tif` – int32 rid of the reach each 25 m cell drains to directly (nodata -1),
  same grid as `data/interim/grids/dem_30m.tif`.
* `reach_unit_check.parquet` – per unit: raster area, Σ local area, outlet reach, its up_area vs. the
  unit `area_up_km2`, `outlet_ok` (|rel. err| ≤ 5 % or |abs. err| ≤ 0.5 km²), `next_unit_match`
  (outlet reach drains into unit `down`), number of reach links leaving the unit to a unit other than
  `down`.

## Method
1. **A02 reaches.** DIBAVOD A02 (1:10 000, state 2005) read in S-JTSK (cp1250), reprojected to EPSG:3035.
   Each segment is sampled every 10 m against the 25 m unit raster; kept if ≥ 50 % of the samples are in
   the domain; `uid` = majority unit. `UTOKJN_ID` = downstream segment (verified: segment end point ==
   start point of the UTOKJN_ID segment in 99.94 % of cases, i.e. lines are digitised downstream).
   `UTOKJN_F` is a second downstream pointer at bifurcations (PRPROP_Z=2 at the fork); the side arm
   starts at the fork node and has no upstream pointer, so the A02 pointer set is already a tree.
2. **Topology repair** (counts below): pointers to segments outside the domain are followed through the
   outside segments (≤ 50 steps) until they re-enter; pointers whose target does not touch the end node
   are re-pointed to the segment the end node touches (start node first, same TOK_ID first, no cycles);
   missing pointers whose end touches a segment are added; bifurcations keep the single A02 pointer
   (= continuation of the same TOK_ID, i.e. the main channel; switched to UTOKJN_F where only that one
   continues the same stream); side arms / mill races / canals remain separate branches that start at
   the fork node and receive only their own local area (no flow split is modelled); cycles are broken at
   the link with the largest geometric gap; remaining terminal reaches (incl. A02 streams ending at the
   state border) are linked by tracing D8 downstream on the 100 m DEM (all reaches burned 15 m) for up to
   3 km to the first other reach that is not upstream; if the trace leaves the domain the reach stays
   terminal (next_rid = -1); terminal reaches ending ≤ 500 m from their unit's `down` unit are linked to
   the nearest reach there (≤ 1 km).
   Finally A02 segments are cut where they cross a unit boundary (runs < 100 m merged into the neighbour
   run; a unit that would otherwise get no piece keeps its run on the line with most length inside it),
   so every piece lies in one unit (`piece` = 0,1,.. along the segment; `utokj_id` repeats).
3. **Foreign part.** Domain land outside Czechia (B01 river-basin districts = Czech territory) gets DEM
   streams. *Threshold*: per 3rd-order basin (chp_3) window (+5 km), D8 by priority-flood
   (`pyflwdir.from_dem`) on the unburned DEM masked to the domain; the accumulation threshold is chosen so
   that the DEM stream length per km² in the Czech units of the window (foreign_frac < 5 %, within 15 km
   of the foreign land, fully inside the window) equals the A02 length per km² there (log-interpolated,
   clipped to 0.1–1.0 km²; windows without Czech reference units use the median). *Extraction* is done
   unit by unit (upstream units first) so that DEM reaches respect the ČHMÚ unit topology: D8 on the DEM
   masked to the unit with a single outlet (lowest edge cell), A02 cells lowered by 15 m (OSM
   waterways by half of that, if present under `data/raw/osm/`); accumulation = own cell areas plus the
   `area_up_km2` of every upstream unit injected at the unit cell nearest to that unit's outlet; stream
   cells = foreign cells with accumulation ≥ threshold, continued downstream until an A02 cell or the unit
   outlet; split at confluences into reaches (source = "dem"). A DEM reach ending at the unit outlet is
   linked to the reach occupying the entry cell in unit `down` (else the nearest reach of `down`).
   Applied to every unit with ≥ 4 foreign cells, i.e. to all domain land abroad, not only units with
   foreign_frac > 0.3.
4. **Direct contributing areas.** Reaches are rasterised (DEM reaches by their cells). For every unit, the
   DEM is masked to the unit, own-reach cells are lowered by 15 m, D8 is computed
   (`pyflwdir.from_dem`, outlets at the unit edge) and every cell gets the rid of the first own reach cell
   downstream (`basins`). Cells draining out of the unit before meeting an own reach get the nearest own
   reach cell (Euclidean allocation). Thus each cell is credited to a reach of its own unit and
   Σ local area = unit raster area exactly. Units with no reach get one synthetic reach along the D8 main
   flow path (outlet = lowest edge cell, upstream along max-accumulation cells while accumulation ≥ 2 % of
   the unit), linked to the nearest reach of unit `down`. Units with reaches of which none is rasterised
   inside the unit give all cells to their longest reach.

## Topology diagnostics
```
{
 "a02_read_bbox": 99101,
 "a02_touching_domain": 48631,
 "a02_kept": 48627,
 "a02_dropped_mostly_outside": 4,
 "dup_ids_dropped": 1,
 "multilines": 19,
 "ptr_self": 0,
 "ptr_absent": 178,
 "ptr_outside_followed": 0,
 "ptr_leaves_domain": 0,
 "geom_mismatch": 26,
 "geom_mismatch_repointed": 0,
 "geom_mismatch_kept_near": 7,
 "geom_mismatch_kept_gap": 19,
 "ptr_added_geom": 8,
 "bifurcations_utokjn_f": 2566,
 "bifurc_main_same_tok": 2561,
 "bifurc_neither_same_tok": 5,
 "bifurc_main_switched": 0,
 "side_arms_offtakes": 2570,
 "cycles_broken": 0,
 "a02_segments_split_at_unit_boundaries": 421,
 "orphan_units_given_a_piece": 48,
 "a02_pieces": 49198,
 "sinks_before_dem_link": 200,
 "sinks_linked_dem100": 173,
 "terminal_reaches_after": 27,
 "sinks_linked_down_unit": 0,
 "terminal_reaches_final": 27,
 "dem_units_processed": 299,
 "dem_unit_outlets_linked_at_entry": 169,
 "dem_unit_outlets_linked_nearest": 4,
 "units_reaches_not_rasterised": [
  102,
  327,
  332,
  488,
  529,
  1146,
  1297,
  1362,
  2064,
  2284,
  2687
 ],
 "synthetic_reaches": 39
}
```
Cross-unit reach links (next reach in another unit), by relation to the unit network:
`{"to_down_unit": 2927, "to_unrelated_unit": 447, "to_upstream_unit": 84, "skips_downstream": 30}`

Examples of kept pointers with a geometric gap > 50 m (UTOKJ_ID, name, gap m):
`[(409460000800, 'nan', 70), (420203707100, 'Vlárka', 479), (412050000300, 'Dyjsko-mlýnský náhon', 204), (412040000100, 'Dyjsko-mlýnský náhon', 4344), (409460100100, 'Sudoměřický p.', 3724), (420200000100, 'Dyje', 223), (411910000100, 'Dyje', 1506), (409460100300, 'Sudoměřický p.', 2843), (419902100300, 'nan', 1005), (412050000200, 'Farská strouha', 491), (412610200100, 'Polní p.', 3138), (401740002200, 'nan', 1082), (420200702600, 'nan', 1849), (419902300109, 'Dyje', 2362), (419902100200, 'nan', 1017)]`

## DEM-stream threshold calibration
| window   |   n_cz_units |   cz_area_km2 |   a02_density_km_km2 |   threshold_km2 |   foreign_km2 |   threshold_used_km2 |
|:---------|-------------:|--------------:|---------------------:|----------------:|--------------:|---------------------:|
| 4-10-01  |           51 |         370.5 |                1.695 |           0.137 |           1   |                0.137 |
| 4-11-01  |          109 |         590   |                2.155 |           0.083 |           6.8 |                0.1   |
| 4-13-02  |          125 |         885   |                1.146 |           0.508 |         219.3 |                0.508 |
| 4-13-03  |           25 |         237.3 |                1.378 |           0.304 |         723.8 |                0.304 |
| 4-14-01  |           53 |         438   |                1.432 |           0.261 |         739.9 |                0.261 |
| 4-14-02  |          160 |        1222.2 |                0.98  |           0.743 |        1265.9 |                0.743 |
| 4-14-03  |           98 |         423.1 |                0.809 |           1.294 |          32.4 |                1     |
| 4-17-01  |           80 |         546.9 |                1.144 |           0.588 |         201.9 |                0.588 |
| 4-17-02  |           29 |         221.5 |                1.206 |           0.434 |         175.8 |                0.434 |
| 4-21-06  |            1 |           0   |              nan     |         nan     |         290.8 |                0.282 |
| 4-21-07  |           33 |         152.7 |                2.112 |           0.087 |         140.5 |                0.1   |
| 4-21-08  |           46 |         396.7 |                1.7   |           0.147 |         170.7 |                0.147 |
| 4-21-09  |           22 |         214.6 |                1.39  |           0.241 |         237.9 |                0.241 |

Default (median) threshold 0.282 km². OSM lines used: 0.

## Checks
(a) Σ local area per unit vs unit area: total 25379.4 km² (units) vs
25367.3 km² (reaches); relative error quantiles (units ≥ 1 km²):
{0.01: -0.0027, 0.05: -0.0012, 0.5: 0.0, 0.95: 0.0012, 0.99: 0.0029}; within 1 %: 2292/2294 units >= 1 km2 (2626/2918 incl. slivers).
The residual is purely the 25 m rasterisation of the unit polygons (plus a few units reaching beyond the DEM
grid edge); within a unit the bookkeeping is exact.

(b) Outlet reach up_area vs unit area_up_km2: relative error quantiles {0.05: -0.0478, 0.1: -0.0029, 0.25: -0.0003, 0.5: -0.0, 0.75: 0.0002, 0.9: 0.0018, 0.95: 0.0385};
abs. error ≤ 1 %: 2512, ≤ 5 %: 2636, outlet_ok: 2678 of 2918;
outlet reach drains into unit `down`: 2773.

Worst 30 units:

|   uid | chp                  | river                                            |   area_km2 |   area_up_km2 |   outlet_up_km2 |   outlet_rel_err |   down |   outlet_next_uid |   n_inconsistent_links_out |
|------:|:---------------------|:-------------------------------------------------|-----------:|--------------:|----------------:|-----------------:|-------:|------------------:|---------------------------:|
|   552 | 4-11-01-0412-0-10-00 | Mlýnský náhon                                    |   0.0391   |       0.0391  |      264        |         6.73e+03 |    553 |               543 |                          2 |
|  1679 | 4-14-02-0883-0-10-00 | kanál Krhovice-Hevlín                            |   3.82     |       3.82    |        2.55e+03 |       667        |   1680 |              1634 |                          2 |
|  1321 | 4-13-02-0612-0-10-00 | bezejmenný tok                                   |   0.00859  |       0.00859 |        5.34     |       621        |   1322 |              1322 |                          0 |
|  1322 | 4-13-02-0612-0-20-00 | bezejmenný tok                                   |   0.00721  |       0.0158  |        5.34     |       337        |   1323 |              1323 |                          0 |
|  2216 | 4-15-03-0850-0-20-00 | Hostěradský potok                                |   0.498    |       2.16    |      463        |       214        |   2217 |              2217 |                          0 |
|   736 | 4-11-02-0630-0-00-00 | Libuška                                          |   7.55     |       7.55    |        1.52e+03 |       201        |    737 |               735 |                          2 |
|  1323 | 4-13-02-0613-0-00-00 | Baťův kanál (Plavební a závlahový kanál)         |   0.014    |       0.0339  |        5.36     |       157        |   1326 |              1326 |                          0 |
|  2054 | 4-15-02-0722-0-00-00 | Palava                                           |   0.000615 |       5.94    |      799        |       134        |   2055 |              2055 |                          0 |
|  1223 | 4-13-02-0013-0-10-00 | bezejmenný tok                                   |   0.473    |       0.473   |       62.9      |       132        |   1224 |              1252 |                          3 |
|  1087 | 4-13-01-0352-0-00-30 | náhon                                            |   0.00432  |       0.00432 |        0.545    |       125        |   1088 |              1073 |                          1 |
|   248 | 4-10-02-0992-0-10-00 | bezejmenný tok                                   |   1.73     |       1.73    |      178        |       102        |    249 |               226 |                          2 |
|   785 | 4-12-01-0230-0-00-00 | Vrbátecký náhon                                  |   2.81     |       2.81    |      268        |        94.3      |    786 |               786 |                          0 |
|   249 | 4-10-02-0992-0-20-00 | bezejmenný tok                                   |   1.24     |       2.97    |      232        |        77.2      |    250 |               247 |                          4 |
|   291 | 4-10-03-0101-0-00-00 | Mlýnský potok                                    |   0.141    |       0.141   |        6.97     |        48.6      |    293 |               293 |                          0 |
|  1464 | 4-13-03-0820-0-00-00 | Kuklovská Kopánka                                |  16.1      |      16.1     |      722        |        44        |   1465 |              1465 |                          0 |
|   982 | 4-12-02-1011-0-10-00 | Mlýnský náhon                                    |   0.0204   |       0.0204  |        0.846    |        40.4      |    983 |               983 |                          2 |
|  1298 | 4-13-02-0530-0-00-00 | Baťův kanál (Plavební a závlahový kanál)         |   0.00712  |       4.45    |      177        |        38.8      |   1299 |              1299 |                          0 |
|   285 | 4-10-03-0081-0-20-00 | Malá voda (Mlýnský potok)                        |   0.13     |       0.132   |        4.99     |        36.7      |    286 |               286 |                          0 |
|  1246 | 4-13-02-0180-0-00-00 | odlehčovací rameno Moravy Vnorovy-Uherský Ostroh |   0.0689   |       0.0689  |        1.93     |        26.9      |   1256 |              1256 |                          0 |
|  2578 | 4-16-03-0560-0-00-00 | Dobřínský potok                                  |  24.4      |      24.4     |      527        |        20.6      |   2579 |              2579 |                          0 |
|  1361 | 4-13-02-0923-0-10-00 | odlehčovací rameno Kyjovky                       |   1.36     |       1.36    |       26.7      |        18.6      |   1362 |              2792 |                          1 |
|  2745 | 4-17-01-0790-0-00-00 | Mistřínská svodnice                              |   8.17     |       8.17    |      148        |        17.1      |   2746 |              2746 |                          0 |
|  2896 | 4-21-08-0760-0-00-00 | Vlárka                                           |  20.3      |      20.3     |      324        |        15        |   2897 |              2897 |                          0 |
|  1770 | 4-14-03-0631-0-10-00 | bezejmenný přítok                                |   1.45     |       1.45    |       20.3      |        13        |   1771 |              1694 |                          3 |
|  1740 | 4-14-03-0360-2-00-00 | Únanovka                                         |  13.1      |      36.5     |      509        |        12.9      |   1741 |              1747 |                          2 |
|  1468 | 4-13-03-0850-0-20-00 | Myjava                                           |   4.79     |     742       |        9.69e+03 |        12.1      |   1469 |              1469 |                          0 |
|   635 | 4-11-01-1070-0-00-00 | Vermířovský potok                                |   9.71     |       9.71    |      125        |        11.9      |    636 |               636 |                          0 |
|  2810 | 4-17-02-0530-0-00-00 | Kopčiansky kanál                                 |  11        |      11       |      126        |        10.4      |   2812 |              1336 |                          3 |
|   329 | 4-10-03-0350-0-20-00 | Dražůvka                                         |   0.0128   |      14.8     |      141        |         8.53     |    330 |               327 |                          1 |
|  1362 | 4-13-02-0923-0-20-00 | odlehčovací rameno Kyjovky                       |   0.00201  |       1.36    |       12.1      |         7.89     |   1363 |              1363 |                          0 |

Not-ok units by type: {'other': 121, 'canal/mill-race/arm unit': 54, 'sliver_unit<0.01km2': 43, 'foreign (DEM streams)': 22}.
outlet_ok share by foreign_frac class: {'<=5%': '2438/2646', '5-30%': '20/21', '>30%': '220/251'}.

Typical causes (from inspecting the worst cases): (1) *parallel channels* – mill races (náhon), canals
(Baťův kanál, kanál Krhovice–Hevlín), relief arms (odlehčovací rameno) and floodplain arms are separate
ČHMÚ units, while in A02 the main river runs through/along their polygon or feeds them via the single
A02 pointer, so the unit's outlet reach carries the main river's area (huge positive errors) or the main
river unit misses the part routed through the side unit; (2) *confluence position* – A02 joins a
tributary a few hundred metres up-/downstream of the ČHMÚ split point, so the tributary's area enters the
neighbouring unit (e.g. Dyje joins Morava inside unit 1469, ČHMÚ puts the confluence in 2809, +127 %); a
border river running along a foreign unit's polygon (Morava through Myjava unit 1468); (3) *sliver units*
(< 0.01 km², split points at gauges/dams) with no or one raster cell – their outlet cannot carry the
upstream area; (4) *karst* – Punkva/Moravian Karst streams end in swallow holes (A02 terminal reaches,
e.g. Krasovský p.), ČHMÚ counts the surface catchment (−8 %); (5) *DEM streams abroad* in flat
floodplains (Myjava/Záhorie, Thaya lowland) where D8 on the DSM routes across ČHMÚ divides.

(c) 55611 reaches ({'dibavod': 49198, 'dem': 6374, 'synthetic': 39}), total length 32534.4 km
({'dem': 5209.3, 'dibavod': 27321.1, 'synthetic': 3.9}); Strahler-1 (headwater) reaches: 27075;
Strahler counts {1: 27075, 2: 13254, 3: 7324, 4: 4255, 5: 1999, 6: 1139, 7: 421, 8: 142, 9: 2}; local area quantiles (km²) {0.05: 0.0037, 0.25: 0.0537, 0.5: 0.2044, 0.75: 0.5394, 0.95: 1.6831, 0.99: 3.6161},
mean 0.4562, zero-area reaches 840 (segments shorter than a cell or
fully overprinted at confluences); reaches crossing a water body ≥ 0.5 ha: 4481.
Drainage density (km/km²): {'Dyje': 1.13, 'Morava': 1.438, 'Morava_dolni': 1.485, 'Váh': 1.553, 'foreign_frac<=0.3': 1.285, 'foreign_frac>0.3': 1.267, 'source=dem km': 5209.3, 'source=dibavod km': 27321.1, 'source=synthetic km': 3.9}.

## Known limitations
* A02 is from 2005 (1:10 000); many Strahler-1 segments are intermittent ditches; drainage canals (A04)
  are not added. Side arms/mill races/canals keep a single downstream pointer and carry only their own
  local area (no diversion of flow from the main channel is represented).
* Copernicus GLO-30 is a surface model (trees, buildings); elevations/slopes of small reaches are noisy
  (min of 3x3 cells used; slope floored at 1e-4).
* Reach-level accumulation follows A02 topology, which in places routes water to a different unit than the
  ČHMÚ unit network (see `n_inconsistent_links_out`, `next_unit_match`, `outlet_ok`). Where `outlet_ok` is
  False use unit-level routing.
* DEM streams abroad are a calibrated approximation (single threshold per window, no OSM unless present);
  their geometry is a 25 m cell-centre staircase.
* 12.1 km² of the domain lie east of the DEM grid edge (lon > 18.7°, Slovak units 2839/2840) and are not
  labelled (hence Σ local area 12 km² below Σ unit area).
* A few terminal reaches remain inside the domain (karst swallow holes, closed DEM depressions); their
  water does not reach the outlet in reach-level accumulation.
* `local_area_km2` = 0 for reaches shorter than a cell or overprinted at confluences; such reaches only
  pass flow through. Slopes of short reaches are noisy (DSM), up to >1 m/m.
