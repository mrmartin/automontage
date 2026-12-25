# Soils: erosion, compaction, drainage, and what soil care really changes

Collected 24 December 2026. Script `voda/health/soils.py` (stages: download, fields, slopes, erosion, drainage, state, tables, literature).

| file | what it holds |
|---|---|
| `soils_units.csv` | 2,918 catchments: soil loss (t/ha and t a year), mud and phosphorus to streams (low, central, high), field size, steep long fields, official erosion class, drained area, carbon, clay, compaction risk, `runoff_cut_central`, priority for soil care A-D. Blank = no arable land, or abroad |
| `basin_totals.csv` | totals, each marked measured, derived or literature |
| `field_blocks_by_district.csv` | arable field blocks of 25 districts, only the part inside the basin |
| `drainage_by_decade.csv`, `drainage_units.parquet` | drained land, irrigated land, regulated streams and canals by decade built; the same per catchment (decade 0 = unknown) |
| `field_ladder.csv`, `field_ladder.json`, `slope_banks_units.csv` | fields over 9 t/ha: soil care, then grassed banks across the slope, then meadow; soil loss along the fields (worst first) at each step, totals, amounts per catchment. Made by `voda/health/targets.py soil` |
| `history_landuse_crops.csv`, `history_rain_erosivity.csv` | 1961-2025: land use of the basin, crops (whole Czechia), crop factor C; rain erosivity by period |
| `plots_austria.csv` | runoff, soil, N and P loss on ploughed, mulched and untilled plots, mean per year |
| `soil_care_studies.csv` | 40 published effects; `read_how` = data, report, page, abstract, extract, from memory |
| `soil_care_multipliers.csv` | low / central / high for the daily model, basis, time to build up |
| `compaction.csv` | published shares and measured effects |

## Measured (by others)
- **Field blocks (LPIS, 19 Dec 2026):** 98,426 arable blocks, 786,700 ha; mean 8.0 ha, but half of the land lies in blocks over 21 ha and 31 % in blocks over 30 ha.
  Official erosion class: strong (SEO) 5.4 %, mild with higher risk 35 %, with lower risk 25.5 %. Only 4.6 % is organic or in conversion.
- **Drainage register (ZVHS):** 222,400 ha drained in the basin, 164,000 ha of it in the 1950s-1980s; 4,240 km of streams regulated or piped, 3,110 km in 1950-1989.
- **Plots in Lower Austria** (Klik and Rosner 2020; Mistelbach lies 8 km from the basin). Mulch tillage and cover crop against the plough: runoff -55 % and -25 % on
  silt loam, +13 % (not significant) on silty clay loam; soil loss -90, -70, -38 %; phosphorus -88, -71, -44 %. The water saved is small: **11, 9 and -3 mm a year.**
  Wide-row crops (maize, sunflower, beet) gave 98 % of the soil loss; four plot years out of 42 gave 78 %.
- **Lysimeters in Reckenholz** (Holzkaemper et al. 2026, our sums): chisel instead of plough gave 35 mm a year more seepage (+10 %, p = 0.02, 3 years, 18 lysimeters).
- **Suspended load leaving the basin** 1999-2008: 107,000 t (Morava) + 30,000 t (Dyje) a year, from monthly samples (strand `quality`), so floods are missed.

## Derived by us
- **Soil loss, RUSLE on a 25 m grid:** 8.9 t/ha a year on arable land (range 4.0-13.8), 8.6 mil. t a year; 3.9 t/ha on all land. 54 % of arable land loses over 4 t/ha, 27 % over 10.
  Checks: mean 26.7 t/ha on official SEO blocks, 14.0 and 6.5 on MEO, 2.9 on the rest; Czech total of the ministry 20.858 mil. t (about 8 t/ha of arable land);
  field measurements 6.9-13.8 (Kapicka et al. 2025, abstract); Krasa et al. 2019: 2.73 t/ha on all land above 58 reservoirs.
- **It is concentrated:** 19 % of arable land gives half of the loss. Steep long blocks (5 % or more, 300 m downhill or more) are 42 % of the land and 73 % of the loss.
  Priority A and B: 899 catchments, 381,000 ha of arable land, 65 % of the loss.
- **What would cut it:** crop rules DZES 5 fully kept, 6.8 t/ha; banks or strips every 100 m, 7.3; every 50 m, 5.9.
- **Mud into streams** 2.1 mil. t a year (1.4-3.2), **phosphorus on it** 1,560 t (850-2,630). This is what reaches any ditch or stream. The rivers carry out about 15 times
  less mud: most of it stays in beds, ponds, reservoirs and flood plains. Do not add this phosphorus to river loads (see strand `quality`).
- **Rain erosivity** on arable land: 471 (1961-90), 577 (1991-2020), 605 (2011-25), from daily rain. Part of the rise may come from changes in the gauges.
- **Crops and land:** arable land fell from 59.6 to 44.3 % of the basin (1961-2025), wide-row crops from 31 to 17.5 % of the crops (Czechia); land x crop factor fell by 38 %.
  So the choice of crops did not raise erosion since 1961. Rain pushed the other way (+22 %, above). Longer fields did too, but we have no measured field size before LPIS. Perennial fodder fell from 17 to 12 %.
- **Compaction risk:** 34 % of arable land high, 28 % middle (subsoil density of SoilGrids against critical limits, plus drained land). A risk from texture, not a measurement.

## Can soil care add 15 % plant-available water? No.
Cover crops add about 0.32 t of carbon per ha a year (Poeplau and Don 2015). After 20 years that is +2 g/kg in the plough layer, worth 0.5 mm (Minasny and McBratney 2018)
to 1.4 mm (Bagnall et al. 2022) of our 131 mm: **+0.4 to +1.1 %.** 15 % would need +22 to +57 g/kg of carbon, more than the soils hold today. Deeper roots through a
broken plough pan could add more; we found no number for it, so the high value of 5 % is an assumption.

## From literature, and how sure
- **Compaction shares do not agree:** 33 % at risk (State of the Environment 2016), 40 % (ministry web page), 49 % (ministry report 2018), "up to 90 %" compacted below the plough layer (monitoring 2017).
  The ministry says no current national survey exists. No regional numbers were found. In a smooth wheel track 74 % of a cloudburst ran off, beside it 9 % (VUZT, read).
- **No-till alone does not open the soil:** +6 % infiltration, not significant (89 studies); less than after the plough in north-west Europe; a Czech trial fell after three years.
  Living cover does: cover crops +35 %, perennials +59 % (Basche and DeLonge 2019, extract).
- **Seepage:** lysimeters say +8 to +10 %, the field model of OPTAIN says -10 to -25 %. The sign is open. Cover crops cost 27 mm of seepage a year (28 studies) where they grow till spring.
- **Before 1948:** hedgerows in the Plzen region lost 71 % of their length 1950-2005 (extract). 145,000 ha of field banks, 120,000 km of field roads, 35,000 ha of groves and 30,000 km of
  tree lines gone in Czechia: Vasku 2011 quoted by Fanta in Ziva 5/2011 (extract). No such count was found for Moravia, nor a measured field size for 1948.

## Weak points
- C values of crops (Czech handbook, Janecek et al. 2012) and the critical densities of Lhotsky were typed from memory; no reachable source showed the tables. C moves the result in proportion.
- R: level 640 for Czechia (Hanel et al. 2016, abstract), pattern from our daily rain. The Czech farm guideline uses 400, which gives 38 % less.
- Slopes: our 25 m grid is 21 % too flat on arable land; Czech blocks were scaled to the official slope, abroad the mean factor 1.27 was used. Gullies, wind and snowmelt are not included.
- Delivery ratio 15.3 % (Borrelli et al. 2018), 22.8 % (Krasa et al. 2019), high = size formula of Vanoni 1975 (from memory). Phosphorus 0.59-0.83 kg per t: the three Austrian plots.
- SoilGrids carbon (23 g/kg in 0-30 cm) is too high: most Czech monitoring sites have 10-20. Use it to rank only.
- `runoff_cut_central` (40 % up to 25 % clay, none at 35 %) is our rule from three plots and one meta-analysis.

## Sources and licences (raw data in `data/raw/soils/`, not in git)
- LPIS field blocks: mze.gov.cz/public/app/eagriapp/lpisdata, open data of the Ministry of Agriculture. Drainage register: mze.gov.cz "Data melioraci ve formatu SHP", free with the source named; not updated since it was digitised.
- Zenodo 3660940 (plots) and 20825203 (lysimeters), CC BY 4.0. SoilGrids 2.0, ESA WorldCover, Copernicus DEM: already in the project.
- Ministry reports read: Puda 11/2018; analysis for goal E; DZES 5 change 2025; slides of J. Vopravil 22 Oct 2025; three VUZT methods. No licence stated: cite, do not republish.
- Not reachable: VUMOP (erosion and compaction maps), HESS, PubMed, most journals. 19 of the 40 study rows rest on abstracts, search extracts or memory: check them before print.
