# Methods

How the Morava + Dyje water model is built, what it assumes, and where it is weak.
Results are in [REPORT.md](REPORT.md); data sources and access notes in [DATA.md](DATA.md).

## 1. Domain and spatial structure

The domain is everything that drains to the Morava at its confluence with the Dyje, plus the
Czech tributaries of the Váh: 25,379 km², of which about 21,000 km² are in Czechia and the
rest in Austria (upper Dyje/Thaya, Pulkau) and Slovakia (Myjava, Váh tributaries).

Two nested levels:

| level | count | what happens there |
|---|---|---|
| catchment unit | 2,918 (median 6 km²) | water balance, routing, reservoirs, water use, transfers |
| stream reach | 55,611 (32,534 km, median local area 0.2 km²) | flow statistics of every mapped stream, drying of headwaters |

Units are the ČHMÚ fourth-order catchments with their published downstream pointers, split
at gauges and dams. The reach network is DIBAVOD A02 (1:10 000 streams) in Czechia and
streams derived from the Copernicus 25 m DEM abroad, with the extraction threshold tuned to
the Czech drainage density of neighbouring units. Checks: accumulated unit area reproduces
the ČHMÚ cumulative areas exactly; reach catchments sum to unit areas within 1 % for 2,292
of 2,294 units larger than 1 km² (details in `data/model/REACHES.md`).

## 2. Forcing (1960-2025)

Daily precipitation, mean/min/max temperature, humidity, wind and sunshine are interpolated
from stations to units (`voda/prep/forcing.py`):

* precipitation: daily ratio to the station's monthly normal, inverse-distance weighted
  from the 5 nearest reporting stations, multiplied by the unit's normal. Normals come from
  a monthly regression on elevation and position plus interpolated residuals, so orography
  sits in the climatology and the daily pattern in the ratios. Temperatures the same way
  with anomalies.
* stations: ČHMÚ (1,018 precipitation and 486 temperature stations with data, 370-450 of the precipitation stations reporting in any one year), Austrian
  eHYD stations, and E-OBS grid cells used as pseudo-stations where no real station is
  within 14 km (precipitation) or 25 km (temperature), i.e. mainly abroad.
* humidity, wind and sunshine (about 100, 100 and 55-100 stations): the same way, as
  departures from the station's normal, so that stations entering and leaving the network
  do not move the field.
* wind: from 1991 the interpolated field is scaled by a yearly factor so that it follows
  the professional (synoptic) stations (`wind_correction` in `voda/prep/forcing.py`). Most
  of the 17 % fall of measured wind between 1961-1990 and 2011-2025 sits in the volunteer
  climate stations; the professional stations show -8 %, ERA5 -2 %, and the homogenised
  record of 119 Czech stations (Brázdil and others 2017) -0.061 m/s per decade, which is
  8-9 % between the two periods. The corrected field falls by 6 %, so the correction is
  slightly strong (about half a point of demand). The cause of the larger fall at the
  volunteer stations is not established; 45 of the 52 long-record stations moved. The factor comes from
  `voda/model/windtest.py` (`data/model/wind_factor.csv`): +11 % in 2010, +12 to +16 % in
  2011-2025. Adopted on 9 December 2026. PET is computed with the corrected wind: basin
  demand 633 mm in 1961-1990 and 724 mm in 2011-2025 (+14 %; uncorrected +12 %).
* PET: FAO-56 Penman-Monteith reference evapotranspiration. Radiation comes from sunshine
  duration (Ångström formula) and is scaled year by year with measured global radiation:
  at the 11 stations that have both a pyranometer and a sunshine recorder (Hradec Králové
  from 1964, the others from 1984) the measured radiation of April-September was 97 % of
  the formula's value in 1961-1990 and 101 % in 2011-2025; the winter half-year 90 % and
  96 %. Stations are shifted to the level of the longest record so that newcomers make no
  step; the median is smoothed over five years (`data/model/radiation_factor.csv`). Causes
  on offer are cleaner air and the change from burn-trace to electronic sunshine recorders
  around 2000; either way the pyranometer is the direct measurement. The earlier version
  of the demand is kept in the forcing file as `PET_V1`.

Checks: unit precipitation aggregated to catchments correlates 0.99 with the ČHMÚ gridded
catchment means published in CAMS-CZ (median +5 %); the mean above Strážnice 1991-2020 is
within 2 % of the ČHMÚ value (719 mm).

## 3. Runoff generation

Each unit is split into six land classes (forest, grassland, cropland, tile-drained
cropland, built-up, water) from ESA WorldCover 10 m. Each class runs a daily conceptual
water balance (`voda/model/core.py`, close to HBV/BILAN):

    snow (degree-day)  ->  interception  ->  soil store (non-linear infiltration, ET limited by soil moisture)
       ->  tile drains (drained class only, when the soil is wet)
       ->  upper zone (quick flow, interflow)  ->  percolation
       ->  fast groundwater store  +  slow groundwater store (multi-year memory)  ->  base flow
       ->  uptake by valley-floor vegetation in dry spells
    heavy rain: part of the day's rain and melt above a threshold  ->  fast store

Under a snow cover the evaporative demand is cut to a quarter (snow reflects most of the
radiation and seals the ground; what is left stands for sublimation). The cover counts as
complete from 10 mm of snow water. The quarter is assumed, not fitted. The model's days
with snow agree with snow-depth readings at 37 stations: 44-100 days a year in 1961-1990
depending on altitude (model 40-106), and 23-35 days fewer in 2011-2025 (model 24-36 fewer).

Heavy-rain path (in the model since 9 December 2026). Two terms in the soil step
(`soil_step`, `rain_cap`, `rain_share` in `voda/model/params.py`):

* On a day with more than `soil_step` = 5 mm of rain and melt the soil is filled in steps of
  at most 5 mm instead of once a day, so it wets during the day and passes on more of the later
  water. This is a numerical correction; the 5 mm are set, not fitted.
* A share `rain_share` of the day's rain and melt above `rain_cap` goes straight to the fast
  store of the unit, past the soil. It stands for rain faster than the soil can take in,
  wet valley floors, tracks and drains. Fitted: 21 % (0.214) of the water above 29 mm
  (29.15 mm) a day.

Without these terms the model turned 4-26 % of the rain of seven large floods into flood
water where the gauges show 14-37 %, though its rain field holds as much rain as ERA5 and
E-OBS (`voda/model/floodtest.py`, `flood_events_before.csv`). With them the flood volume of
September 2024 rose from 47 % to 74 % of the measured one, of August 2002 from 36 % to 51 %
and of June 2013 from 28 % to 39 % (`flood_events.csv`). Long wet spells without very heavy
days hardly change.

The vegetation season follows temperature (`voda/model/pheno.py`): the monthly tables of crop
coefficient and interception are read at a position shifted by 4 days per K in spring
(earlier), 1 day per K in autumn (later) and 5 days per K for crop development, relative to
1981-2010 (literature values, not calibrated). The season now starts about 8 days earlier
than in the 1960s. The effect on annual runoff is small (about 1 %), because evaporation in
this basin is limited by water, not by the length of the season.

Vegetation and land cover have a history (`voda/prep/veg_history.py`, read by
`voda/model/basin.py`). None of it is fitted to river flow.

* Cropland: a factor on the crop coefficient and interception by region, year and month
  (1 = the 1981-2010 mean). It comes from the crop mix (sown areas of 19 crop groups,
  1961-2025) weighted with a seasonal coefficient curve per crop (FAO-56 values on a Central
  European calendar), and from canopy density, which follows the yield of each crop (wheat
  2.4 t/ha in 1961, 6.3 in 2025). National series of the Czech lands; before 1982 (cereals)
  or 1989 (other crops) the Czechoslovak series scaled with the Czech share at the join.
  Regions differ from the country by their crop pattern of 2017-2024, held constant over
  time, because regional statistics before 2000 were not reachable. What is left of the
  arable land after the listed crops is counted as fodder and fallow.
* Forest and grassland: the same kind of factor from satellite leaf area (GIMMS LAI4g,
  1982-2020, 1/12 degree), taken from grid cells dominated by one cover, by region, smoothed
  over five years. The factor is the observed leaf area against the leaf area that the
  model's temperature-shifted season expects, so the shift of the season is not counted
  twice. Leaf area becomes a coefficient through ground cover, 1 - exp(-0.6 LAI), with 30 %
  of the evaporation not tied to the canopy. November to March is left at 1 (snow and low
  sun). Before 1982 the factor is held at its 1982-1986 mean, after 2020 at its 2018-2020 mean.
* Land cover: the shares of the six classes in each unit change by year with the HILDA+
  land-use history (1 km, 1960-2020), applied as a change against 2020 on top of the model's
  own shares. HILDA+ follows the national statistics, whose change of method in 2002 puts
  ten years of grassing-over into one year; the shares are therefore smoothed over 15 years.
* All three are limited to 0.8-1.2 (factors) and held at the mean of the last ten years for
  future years.
* Clear-cuts and regrowth: the share of each unit that lost its tree cover in each year
  (Hansen Global Forest Change, 2001-2025) lowers the forest factor. Open ground of a year
  is the loss of that year (half weight) and of earlier years, fading linearly over 15
  years (assumed). Only what exceeds the steady state of the mean loss of 2001-2015 counts,
  relative to the forest area of the unit. On fresh open ground 45 % of the forest's
  evaporation is missing; this number is fitted so that the gauges with much and with
  little cutting upstream deviate alike (`voda/model/foresttest.py`, `gaptest.py`). Basin
  mean of the forest factor: 0.96 in 2021-2023, back to 1 by 2036. The table runs to 2042,
  so future runs carry the fading.

Parameters are not fitted per catchment. One global vector of 46 coefficients, of which 44
are fitted and two are set (`esnow` = 0.25, the demand under snow, assumed; `soil_step` =
5 mm, the step of the heavy-rain path), is mapped to units through
physical attributes (`voda/model/params.py`): soil store = plant-available
water capacity (SoilGrids 250 m + pedotransfer) x root factor of the class; percolation and
groundwater recession by hydrogeological group (crystalline, flysch, Neogene, Culm,
Cretaceous/Permian; from the ČHMÚ hydrogeological regions); extra percolation on Quaternary
alluvium. Ungauged units and tiny streams therefore get parameters by the same rule as
gauged ones.

Valley floors: on a small share of every unit (3 %, more on Quaternary alluvium; two of
the fitted coefficients) vegetation reaches shallow groundwater. The evaporative demand that
the soil could not meet is taken there from base flow, up to 70 % of it. This is what makes
low flows collapse in hot dry summers. Without it the yearly minimum flow varied half as
much between wet and dry years as observed (section 5).

Tile drainage: drained land is taken from the official map of main drainage facilities
(MZe, WMS layer rasterised to 25 m: `voda/download/drainage.py`). It gives 121,757 ha in the
Morava sub-basin against 122,034 ha in the register. Drained cropland is a separate land
class with a fast drain outlet; drained grassland is counted but treated as grassland. The
map shows where drains were built, not whether they still work.

## 4. Routing and the human system

Units are swept in topological order every day (`voda/model/route.py`): channel delay,
reservoirs, abstractions and returns, transfers, optional alluvial-aquifer boxes.

* Reservoirs (39 on the network, from Povodí Moravy dam pages): volumes, flooded area,
  minimum release, harmless outflow, yield and commissioning year are quoted values.
* Operating rules (`voda/prep/res_rules.py`, `data/model/reservoir_rules.json`). Each
  reservoir has a target filling by month, up to five boundaries between release zones by
  month, a release per zone and month, and the share of the direct withdrawal allowed per
  zone. Water above the target is released over a few days, up to the harmless outflow.
  Three sources:
  * Documents. The operating manuals are not public. Public are the dispatch graph of Vranov
    (lines of five regulation stages by month, with a release per stage), the winter
    drawdown of Brno, and for 26 reservoirs the level and volume on the first of each month
    2020-2025 (`data/human/reservoir_operation.csv`, `reservoir_series.parquet`). At Vranov
    the measured level follows the top line of the graph within a few per cent of the
    storage, while the measured outflow stays far below the tabulated releases (median
    3-6 m³/s where the table says 9). The lines are therefore used as they are (top line =
    target filling, the others = stage boundaries); the tabulated releases are upper limits,
    the release of the last stage (3.4 m³/s) is the floor, and the level of the first stage
    is fitted.
  * Fit to measurements, for 22 dams with a gauge below them and at least two days of mean
    inflow in active storage. The reservoir is run on its own with the inflow measured at
    the gauge above it (13 dams; simulated inflow for the rest), scaled so that the water
    balance closes with the measured outflow. Eleven rule values are searched for the best
    match of daily outflow, its duration curve, its seasonal course and the measured storage.
    Rules fitted to the years before 2010 are checked on the years after. No zone may
    release less than the 1st percentile of the measured releases (Nové Mlýny 8.0 m³/s,
    Brno 1.4, Vír 1.1, Dalešice 1.0). The fit cannot see a release in conditions the record
    never had: without the floor, the winter release of Nové Mlýny below a full reservoir
    came out at 3-4.5 m³/s, and in the future runs low flow of the Dyje fell by 39 % for
    that reason alone.
  * The remaining 17 small reservoirs keep a generic rule: release max(minimum flow, yield -
    direct withdrawal), capped at half the mean inflow, save water below 20 % of storage.
* In the full model the releases of a fitted rule are divided by the factor that closed the
  balance in the fit, so that the reservoir fills and empties as observed even where the
  simulated inflow is biased. In the three cascades (Vranov-Znojmo, Vír I-Vír II,
  Dalešice-Mohelno) the upper reservoir follows the rule and also passes on what is
  withdrawn from the lower one, which only evens out the flow.
* Water use (Povodí Moravy water-balance reports, year 2025): 139 named users placed on the
  network with their reported monthly volumes; the rest of the sub-basin totals is spread
  over built-up land. Reported sewage discharges include storm water and groundwater that
  leaks into sewers, which the runoff model already produces, so all discharges are scaled
  by one factor (0.67) so that returns equal 88 % of non-irrigation abstractions.
  Net consumption is about 37 mil. m³/yr (15 of it irrigation) plus about 30 mil. m³/yr at
  the Dukovany plant.
* Groundwater abstraction depletes base flow. A well field is spread over the units of its
  hydrogeological region within 12 km (its capture zone). A stream never loses more than
  30 % of its unpumped flow to wells; the remainder is taken from the streams further down.
  The 30 % is an assumption checked at the Svitava gauges below the Březová well field
  (0.85 m³/s for Brno): published mean flow at Rozhraní 0.69 m³/s, simulated 0.76.
* History of use, 1961-2025 (`human.use_tables`; sources in `data/human/use_history/`,
  `data/human/population/`, `data/human/wells/`). Today's use is kept by sector and each
  sector follows its own volumes:
  * 1998-2025: abstractions of the Povodí Moravy area by sector, from the yearly
    water-management reports of the ministry. 1980-1997: the national course of the same
    sector, joined to the 1998 value. 1961-1979: no figures were found; each sector rises
    linearly from a share of its 1980 volume in 1961 (public supply 0.5, industry 0.6,
    agriculture 0.15; assumed, and varied in the test).
  * Public supply: abstraction and sewage returns scale together (88 % returned). The part
    not tied to a named user moves with the population of each unit (census counts of every
    municipality 1961-2021, yearly counts 2014-2025).
  * Industry took several times more water in the 1980s and returned it at the plant.
    Today's abstractions and discharges stay in place, and only 10 % of the additional
    through-flow is taken as consumed (assumed; national abstraction and discharge of
    industry differ by 0-7 % in 1980-1990).
  * Agriculture: irrigation is not returned. Before 1998 it follows the national volume,
    which puts about 48 mil. m³ a year in the area in 1989 against 17 today.
  * Energy: the Dukovany withdrawal from Mohelno starts in 1985 and is complete in 1987.
  * A withdrawal from a reservoir is taken from the river in the years before the
    reservoir existed.
  * Wells below the reporting threshold: household supply of people not on mains (20 % of
    it lost, the rest returned through septic tanks) and garden, pool and small-farm use
    (lost, pumped in May-September). Volumes are estimates with a low, central and high
    case (`data/human/wells/unregistered_scenarios.csv`); the central case is in the model.
    They are spread over the units by population, weighted towards villages and suburbs
    (weight halved at 300 people per km²). An option (`spread="recorded"`) puts the
    increase since 2010 where the Geological Survey recorded new wells; it changes the
    result at the gauges by 0.1 points or less and is not the default. The water is taken from
    the stream in the month of pumping, which overstates their effect on summer flow.
  * The test of these histories against the gauges is `python -m voda.model.usetest`
    (tables `use_history_*.csv`). Future runs and measures keep today's use.
* Transfers: Hodonín power plant (Morava -> Teplý járek -> Kyjovka, 60 mil. m³/yr).
* Not represented: use in Austria and Slovakia, small feeders (Hubenov, Svitavský náhon,
  Malá Bečva), hydropower peaking, fishpond management.

## 5. Calibration and validation

Calibration (`voda/model/calibrate.py`): DDS search on the 119 gauges whose upstream area is
at most 10 % reservoir-controlled. Objective per gauge: 0.5 KGE(sqrt Q) + 0.3 KGE(log Q) +
0.2 KGE(Q) on daily flow (weight 0.75), and the year-to-year behaviour of the annual minimum
7-day flow, i.e. its correlation with the observed one and the ratio of their spreads
(weight 0.25). The second part was added after a first round: daily scores alone were
satisfied by a model whose dry years were not dry enough (minimum flows 60-80 % too high
in 1992, 2003, 2018, 2022). Two fits:

1. **Split-sample test.** Fitted on 1981-2010 only; 1962-1980 and 2011-2025 are kept aside
   to show how the model performs on years it has not seen.
2. **Final fit.** Started from (1), fitted on 1966-2025 with a penalty on drift (the ratio
   simulated/observed must stay the same in 1966-1990, 1991-2010 and 2011-2025). Reason:
   in the first version the split-sample test showed that the model reproduced only about
   two thirds of the observed decline in mean flow and little of the decline in low flows;
   a model used for climate projections should have seen the 2015-2019 drought. (With the
   changes to demand, snow and clear-cuts, the corrected wind and the heavy-rain path the
   split-sample fit gives -27 % mean flow and -27 % Q355 against -28 % and -31 % observed,
   and the final fit -27 % and -29 %.)
   All experiments use this fit.
   What remains independent for it: gauges not used in calibration, published statistics,
   groundwater, snow.

Results (median KGE of daily flow, calibrated / other gauges): 1981-2010 0.70 / 0.67,
1962-1980 0.68 / 0.62, 2011-2025 0.64 / 0.56; the split-sample fit gives 0.71, 0.67 and
0.64 on the calibrated gauges (`data/logs/validate.log`, `validate_split.log`). Published
1991-2020 statistics at 134 gauges: mean flow median ratio 1.05, 88 % of gauges within
30 %; Q355 median ratio 1.03, 54 % within 30 %, 79 % within a factor of two (catchments
above 300 km²: 0.95, 73 % within 30 %, 88 % within a factor of two). Naturalised monthly
flows: median KGE 0.79 (165 stations). Groundwater: median rank correlation of simulated
storage with observed level 0.49 (544 boreholes) and with spring yield 0.59 (51). Snow
water equivalent: r = 0.89 (113 stations). Annual minimum 7-day flow, year to year: median
correlation 0.70, spread ratio 0.88 (before the valley-floor uptake and the low-flow term:
0.57 and 0.53). Daily KGE is 0.01-0.03 lower than before that
change; this was accepted for the gain in dry years.

The vegetation history (section 3) and the reservoir rules (section 4) were first added
without fitting again: neither is tuned to flow at the calibration gauges, the change in
simulated runoff was below 2 %, and the calibration gauges are by selection hardly
affected by reservoirs. After the changes to evaporative demand, snow and clear-cuts
(sections 2 and 3) both fits were repeated with all of these in place, and once more after
the wind correction (section 2; 9 December 2026), and once more after the heavy-rain path
was switched on (section 3; the same day). Parameters: `data/model/calib/theta.json`
(final fit) and `theta_split_sample.json` (split-sample fit). The fits before the
heavy-rain path are kept as `theta_before_flood.json` and
`theta_split_sample_before_flood.json`, those before the wind correction as
`theta_before_wind.json` and `theta_split_sample_before_wind.json`. The trial fits of the
heavy-rain path are in `data/model/calib_flood/`, a control refit without it in
`data/model/calib_ctrl/`, the comparison in `flood_test.csv`. The scores above are from the
fit with the corrected wind and the heavy-rain path. The wind correction alone had lowered
the daily KGE by 0.00-0.03, most at the gauges not used for calibration in 2011-2025 (0.55
to 0.52); the heavy-rain path raised it again (1981-2010 0.69 / 0.64, 1962-1980
0.68 / 0.63 and 2011-2025 0.61 / 0.52 before it). It lowered two other checks: Q355 within
a factor of two at catchments above 300 km² (98 % before) and the correlation with borehole
levels (0.53 before).

Validation (`voda/model/validate.py`):

* the calibration gauges outside the calibration period (fit 1), and gauges below reservoirs;
* ČHMÚ naturalised monthly flows (191 stations) against the run without reservoirs and use;
* ČHMÚ published 1991-2020 mean flow and Q355 (the legal low-flow reference);
* long-term change: observed against simulated change 1961-1990 -> 2011-2025 at gauges with
  long records, and the ratio simulated/observed in 5-year blocks;
* near-zero flows: share of days below 5 % and 2 % of the observed mean flow, observed
  against simulated, for gauges under and over 150 km² (this check set the 70 % cap on
  valley-floor uptake: without a cap, rivers over 150 km² fell to near zero four times too
  often);
* groundwater: simulated storage against observed borehole levels and spring yields;
* snow water equivalent at climate stations;
* water balance against published figures (ET share of precipitation).

Gauges on mill races and diversion channels are excluded.

## 6. Streams: reach-level flow and drying

Unit flow is distributed to the mapped reaches (`voda/model/reachflow.py`): quick runoff by
the reach's own land-cover mix, base flow by long-term yield of that mix and only where the
channel is active. The flowing network contracts as groundwater storage falls
(L ~ Q^0.35, Godsey & Kirchner 2014): reaches switch off from the smallest upstream area
upward, and their base flow emerges further down. The output is per reach and period: mean
flow, summer flow, Q355, days per year without flow.

This is a rule, not an observation: no dataset of which Czech headwaters dried in which
year was available to fit it. It ranks streams by vulnerability and shows the change between
periods; the absolute number of dry days at a particular stream is uncertain.

## 7. Future climate

Source: raw CMIP6 daily output (Pangeo archive), full series 1950-2100, SSP2-4.5 and
SSP5-8.5, one run per model (`voda/model/future.py`). The NASA NEX-GDDP downscaled set
would be the natural choice but needs every global file in full (about 4 TB); only a sample
of years was fetched for cross-checking.

* 68 model-scenario runs are used (33 SSP2-4.5, 35 SSP5-8.5). KIOST-ESM is left out
  (its archived temperature is wrong, mean 1.7 °C over the basin).
* Precipitation: quantile mapping per calendar month onto observed precipitation of 26
  sub-basins (reference 1981-2010). The model's own long-term change in the monthly mean
  is removed before the mapping and restored after it. Mapping still stretches the change
  when wet days change more than dry ones (it added a median 2-3 percentage points to the
  precipitation change, up to 12 for single models), so the result is rescaled: the 31-year
  running monthly mean changes exactly as in the raw model. Sub-basin values are spread to
  units with observed monthly ratios.
* Temperature: monthly offset per unit. Daily minimum and maximum keep the observed monthly
  range around the mean (some models archive faulty extremes, up to 58 °C).
* PET: Penman-Monteith with model temperatures and the observed seasonal cycle of relative
  humidity, wind and sunshine (assumed unchanged; the 1991-2020 climatology of the forcing,
  for wind the corrected field), then a monthly ratio to the observed PET of 1981-2010.
  The wind correction therefore moves the starting level of the demand a little and not its
  trend (median runoff change 2041-2070: -6.0 % and -14.5 %, before -5.9 % and -14.3 %).
  With the heavy-rain path the change is -6.4 % and -14.6 % (`future_basin_change.csv`).
  The radiation factor follows the
  measurements up to 2025 and then stays at its mean of 2016-2025: the clearer air of
  today is assumed to stay. Most models project slightly drier and
  sunnier summers in Central Europe, so this choice is on the low side for PET. The CO2
  effect on stomata, which works the other way, is available as a switch and is off.

The heavy-rain path (section 3) acts on daily rain above 29 mm. In the future runs the rain
is mapped to the 26 sub-basins (about 1000 km² each) and spread to units with monthly
ratios, so day-to-day rain within a sub-basin is smoothed and the path acts less often than
in the history. Results are changes against the same model's own past, so this is
consistent within a run.

Each model run uses today's reservoirs and water use throughout, so differences between
periods are the effect of climate alone. Results are read as change relative to the same
model's 1981-2010, across the ensemble.

## 8. Interventions

Defined in `voda/model/scenarios.py`; every measure is an edit of the model set-up and can
be combined. Sizes marked "assumed" are illustrative because no design value was available.

| group | measure | representation |
|---|---|---|
| storage, rules | Nové Mlýny +35 cm | +5.165 (lower) and +3.577 (middle) mil. m³ active storage, the added volume released over 150 days as a higher release in all storage zones but the lowest (assumed) |
| | new reservoirs | Vlachovice + 5 sites named in the Dyje study, volumes from the Generel LAPV 2020 (71.5 mil. m³); release target = 85 % of the firm yield of the site (largest constant release the storage sustains over the design period), halved when storage is low |
| | all protected sites | the 28 Generel LAPV sites that could be placed (612 mil. m³): an upper bound |
| | operating rules | no autumn drawdown, earlier hedging (assumed) |
| landscape | controlled drainage | drains closed on half of the drained cropland |
| | soil care | +15 % plant-available water on cropland (assumed) |
| | land cover | 10 % of cropland to grass and forest |
| | ponds and wetlands | 1 % of farmland to open water / wetland (assumed) |
| | less rapeseed | half of the rapeseed area sown with clover and alfalfa, from 2001 on (assumed) |
| | crop mix of 1989 | sown areas of 1989 with today's yields, from 2001 on: more perennial fodder, potatoes and spring crops, less rapeseed and winter wheat |
| | mixed forest on the beetle clearings | mixed and broadleaved stands instead of spruce on the areas cleared in 2018-2025 (14 % of the forest), as if in place throughout; such a stand evaporates 12 % less than spruce over the year (assumed) |
| transfers | Danube -> Dyje | 2 or 4 m³/s into Vranov; releases of Vranov and Nové Mlýny raised by the same amount in every storage zone (assumed) |
| | high-flow skimming + managed recharge | winter high flows of the Morava and Dyje into alluvial aquifers, returned over about 4 months (assumed sizing) |
| demand | -20 % | all abstractions and returns |
| stress cases | irrigation +40 mil. m³/yr, Dukovany +60 % | |

How a measure looks depends on the operating rule that goes with it. More storage or more
inflow brings nothing at low flow if the release target stays as it is; the rules above are
assumptions made here, not the operator's. Measures are run under the observed climate 1991-2020
and under six climate-model runs chosen to span the ensemble (driest to wettest change in
summer flow at the outlet, 2041-2070 against 1981-2010; `voda/model/project.py`,
`data/results/measure_models.csv`).

**Scoring on the two goals** (`voda/model/goals.py`). Each measure is scored against today's
system under the same climate.

* *Water held in the basin*: the daily sum over the basin of water in soils and wetlands
  (all land classes), groundwater (both slow stores and the fast store above them),
  reservoirs and recharge aquifers, in mm and mil. m³ (1 mm = 25.4 mil. m³). Reported as the
  mean of the period and as the mean of the lowest day of each year. A reservoir counts
  from the year it was built. New ponds hold only their detention (150 mm) in the model;
  their standing water is added at an assumed mean depth of 1 m.
* *Small streams*: dry days a year (flow below 0.05 l/s) of the 23,140 km of streams of
  order 1 and 2, from the reach model of section 6, weighted by length; also the length dry
  for more than 90 days. The reference is each reach's own dry days in 1961-1990 of the
  historical run. The rule that switches reaches off uses the base flow of 1961-1990 of the
  historical run in every run, with measures and with climate models alike, so the counts
  are comparable.
* Observed climate: 1986-2025, scored for 1991-2020, 2011-2025 and 2015-2019. Climate
  models: the six selected runs; the measure runs start in 2031 from the state of a run
  with today's system and are scored for 2041-2070.
* Not covered: reaches inside a unit feel land measures in that unit and everything
  upstream of the unit, but not wells or intakes inside it; reservoirs act from their
  unit downstream. Channel and valley-floor storage is not modelled.

**Levers, stand-in and optimiser** (`voda/model/levers.py`, `voda/model/leveropt.py`).

| lever | range (today) | what changes in the model | assumed |
|---|---|---|---|
| drains | 0-1 (0) | share of drained arable land moved to plain arable | |
| forest_mix | 0-1 (0) | share of conifer stands turned broadleaved or mixed: forest coefficient and interception scaled | such a stand evaporates 12 % less than conifers; conifers are 63 % of the forest |
| ret_<rock>, five levers | 0-6 mm over the area of the rock group (0) | a retention store per unit: takes part of the day's fast runoff while there is room, evaporates as open water on its surface, soaks into groundwater | meets half of the fast runoff; a tenth of its content soaks away each day; 0.5 m deep |
| unseal | 0-1 (0) | share of the runoff of sealed surfaces sent to groundwater | no loss on the way |
| soil_cap | 0-0.2 (0) | plant-available water capacity of arable land | only the capacity changes |
| fodder | 0.03-0.30 (0.12) | share of perennial fodder on arable land | FAO-56 coefficients, canopy of 2016-2025; other crops keep their proportions |
| spring | 0.05-0.40 (0.12) | share of spring cereals on arable land | as above |
| to_grass, to_forest | 0-0.3, 0-0.2 (0) | share of arable land moved to the grass or forest class | |
| ponds | 0-0.03 (0) | share of farmland moved to the water class | standing water counted at 1 m depth |

* Evaluation: 1996-2025 from the state of today's system in 1996, scored for 2011-2025. One run takes
  about 15 s.
* Goal 2 is counted here as days on which groundwater does not feed the reach (`dry_base`): the unit's
  fast runoff is left out and inflow from upstream units enters as its lowest value of the last five
  days. The reference of 1961-1990 was recomputed with the same count.
* Sample: today, each lever alone at each end of its range, all at the high end, and a Latin hypercube of
  settings (122 runs in all). Stand-in: per output, a linear model plus a Gaussian process (RBF kernel
  with one length scale per lever) on its residuals, inputs scaled to 0-1. Five-fold cross-validation
  is in `levers_surrogate_fit.csv`.
* Search: SLSQP from 51 starts on the stand-in, for (a) each goal and their sum with every lever limited
  to a quarter, a half, three quarters or all of its range, (b) weights between the goals at full
  range, (c) a fixed volume of retention placed among the rock groups. Each optimum is run with the
  model and added to the training set: two rounds and a last check (39 more runs with the named portfolios).
  Where another run inside the same bounds scored better than the optimum of the stand-in, that run is reported.
* Named portfolios were also run for 2031-2070 under the six climate models (scored 2041-2070) and with
  other retention assumptions (a quarter or three quarters of the fast runoff met; 3 or 30 days to soak).
* Not in the search: costs, reservoirs, measures on the channel itself, wells.
* Retained and soaked-away water enters groundwater within the daily percolation limit of the unit (`cperc`; `snow_p[12]` = 1):
  natural percolation comes first, soak-aways next, retention last; what does not fit runs off or waits in the store.
  Correction, 23 December 2026: the first runs of the levers bypassed this limit, and their results were too favourable. All runs
  (sample, optima, portfolios, six climate models, other retention assumptions) were made again and the search repeated. The old
  runs are kept in `data/results/levers/before_limit/`. Runs without measures are not affected.

**Back to 1961-1970** (`voda/model/feasible.py`). Same evaluation as the levers, with the limit on. Reference: dry days per reach
and groundwater per unit in 1961-1970 of the historical run, same active-network rule. New levers: thinning and
conversion scale the forest coefficient and interception; residue cover lowers the monthly crop coefficient by 0.5 x cover (60 %) x
bare share x strength, the bare share falling from 1 at a coefficient of 0.35 to 0 at 1.15; windbreaks scale crop demand; stopped
pumping (without units on rivers with over 1,000 km² upstream) is added to base flow in steady state after the run. Low,
central and high effects are in `EFFECT`. A catchment is brought back when 90 % of the extra dry days of its small streams are
undone; catchments with 5 or fewer extra days are left out. Catchments are scored one by one from basin-wide runs; the
effort ladder scales all levers of the maximum by 25, 50, 75 and 100 %. The core is the set brought back at 50 % both with low effects and, in
another run, without saved pumping. Causes: `voda/model/attribution.py` scales the monthly means of 1996-2025 to those of 1961-1970.

### A healthy basin (December 2026)

Goal: water, purity, room for rivers, soil and life at once, at the lowest cost. Code: `voda/model/health.py` (the search), `voda/health/*.py`
(data and the parts outside the water model). Results: `data/results/health/`. Inputs with sources: `data/health/*/README.md`.

**Correction, 25 December 2026.** Up to then dry days were counted on streams without any pumping, today and in the 1960s, while a plan that saved
pumping was credited with water "today" had never lost. Now the wells of each time are taken out of the base flow that feeds the small streams in every run
(`fast.net_base`): the wells of 1961-1970 in the reference, today's wells today. Dry days became 71.9 (1961-1970), 88.9 (1961-1990) and 120.3 (2011-2025).

* **One run is 2,918 experiments.** Small streams depend on their own catchment only (403 of 23,140 km receive water from another unit), so a run with
  one measure everywhere tests it in every catchment. Eleven measures at three to five sizes give the gain and cost of every step in every catchment.
* **Effects** have a low, central and high value (`EFFECT` in `health.py`), from published studies (`data/health/evidence`). Room for each measure comes from maps
  (`potential.py`): landslides, protected land, slopes, forest age, drained land, valley floors.
* **Prices**: Czech programmes, tenders and studies, in 2024 crowns, investment turned into yearly cost at 3 % over the life of the work (`data/health/costs`).
* **Choice.** (1) *Focus*: cheapest steps until 90 % of the days lost since 1961-1970 are won back; a catchment is taken if that costs at most 320,700 CZK
  a year per km of small stream, the yearly price of rebuilding one km of stream. (2) *Living streams*: elsewhere, of ten settings per catchment the one that adds most life for
  the money, on the mean of six rules of drying (next point), as long as one more km of fully living stream costs at most 3.4 million CZK a year. That price is ours; it keeps the sum at that of the
  first plan. (3) Spring barley for winter wheat wherever it helps. After each pick the mix is run and the catchment's factor (mix over sum of single effects) corrected, six rounds.
* **Rules of drying** (`voda/health/rules.py`). The flowing length of a catchment's small streams is (base flow / reference flow)^beta (Godsey and Kirchner 2014). Main rule: beta 0.35, reference = base flow
  exceeded on 25 % of the days of 1961-1990. Neither was fitted here, because no one has measured it. Six rules (beta 0.2, 0.35, 0.5; reference 25 or 50 % of days) are used to choose, six others in between
  (`HELD`) only to test. *Life* of a stream = km x share of the kinds of animals kept at its dry days: 100, 99, 97, 66, 50, 40 and 30 % at 0, 10, 20, 60, 120, 200 and 365 days (studies in
  `data/health/evidence`; above 150 days ASSUMED). It has no cliff, so streams near one limit do not decide. The first plan used the main rule and the 30-day line only; under the six test rules it won 109 km of living streams, the present one 181 for the same money.
* **Fields** (`targets.py soil`, `field_ladder.json`): a Czech field block over 9 t/ha gets soil care (loss times 0.30); if it stays over, one to three grassed
  banks 6 m wide across the slope (loss times k^-m for k strips, RUSLE slope-length exponent m, strips at least 50 m long, ASSUMED); if that is not enough, meadow
  (loss times 0.03). The banks are in the costs and the soil balance, not in the water model. `health.py` can turn arable land to meadow (`grass`): it does not wet streams.
* **What is added** (`whole.py`): soil care on every field losing over 9 t/ha a year (RUSLE on 25 m, field blocks), 30 % of drain outlets held back,
  2,300 km of straightened streams reshaped, trees on bare banks, 5,000 ha of flood plain, eleven weirs, 42 km of piped streams opened (`pipes.py`), phosphorus dosing in places under 20,000 people.
* **Reshaped streams and bank trees drink.** A reshaped stream has a wetter strip (`v_wet`), new trees reach the groundwater (`trees`: 0, 88 or 170 mm a year more
  than grass; German lysimeters: beech about 100, pine about 150; 16 Czech streams showed no more drying with trees). Both are run everywhere, today and in six
  future climates under the six rules of drying (`rules.py climates`), and then placed first where the streams lose least life (`whole.py siting`); banks that cost more than 0.01 km of life per km are left out.
* **Outside the water model**: phosphorus and nitrate (`nutrients.py`, relation from 253 monitored streams, error factor 2 and 1.6 for one stream; shares are expected values with
  that error), ponds that release a trickle on dry days (`ponds.py`), winter river water in gravel plains (`winterwater.py`), weirs and network length (`data/health/barriers`), checked against the water level in the laser terrain model (`weirsteps.py`: median level 60-260 m above less 40-240 m below, less the usual fall; sharp steps within 30 m searched along the whole route; all 49 places of the plan and of the old map looked at on aerial photos, which found a low weir the laser had missed).
* **Tests.** Four parameter sets (`robust.py`); low, central and high effects; six climate-model runs for 2041-2070; the phosphorus relation against the
  fall of 2002-2008 it never saw (`phosphorus_test.py`); dry days against 150 places seen without flow (`drysites.py`: driest quarter of the streams holds 47 % of the 140 that can be ranked, but only 10 of the 44 on small streams, which is chance; against the streams the state map draws as intermittent, 17,000 km: AUC 0.70, 0.56 by size alone; larger streams against others of their size: AUC 0.55); plans under twelve rules of drying (`rules.py check`);
  measured low-flow days at 75 gauges without large dams (`lowdays.py`).
* **Loggers** (`voda/health/loggers.py`, measured flows only; places and draw: `logger_sites.py`; work list by catchment: `catchments.py`). Each undammed gauge under 100 km² (56) gets the flow it falls below on 90 days a year; the yearly count plays a
  logger. The change of the difference between two gauges under 30 km apart, two years before against three after, is chance: 46 days (root mean square; 41 to 48 with 60 or 120 days). All
  gauges at once, half of each neighbourhood drawn by lot, give the same error per pair, so errors shrink with the root of the number of pairs. Verdict = half of the gain expected in the first three years (13 of 15 days).
* **Piped streams** (`voda/health/pipes.py dry`, `choose all`, `ground`, `choose`): underground stretches of the state map (ZABAGED) on orders 1-2, taken as whole runs. Each piece of about 20 m gets the dry days of the
  nearest model reach with the same stream number within 100 m, or of any reach within 15 m. Kept: runs over 50 m with no built cell in the 225 m square around any piece (test set on 48 aerial photos, tried on 32 more), at least 150 m of them under 30 dry days with the plan
  under four of six rules, and no channel in the laser terrain model (DMR5G at 2 m: lowest ground within 5 m of the line at least 0.3 m under the lower side 8-14 m away, at more than half of the places). Counted then under twelve rules and in six futures. Living kilometres elsewhere in this work count water, piped or not.
* **First four years** (`voda/health/firstyears.py`): the share of each measure that falls in the six groups of valleys times its investment; measuring at own guesses (ASSUMED: logger 15,000 CZK, visit 1,500, sample 1,000).
* **Smaller first step** (`voda/health/cheaper.py`): the cheapest mix of the returning catchments solved again for 35 to 90 % of the lost days, with and without small pools, everything else as in the plan.
* **Soaking of pools** (`voda/health/soaking.py`): the plan with 50 (assumed), 10, 5, 2.5 and 1 mm a day lost into the ground by a full pool; at 10 and 5 mm the returning catchments are solved again with the gain of pools run at that rate. Measured ponds lie at 1-10 mm, so the full return is an upper end.
* **Weakest link** (`voda/health/weakest.py`): the plan in the six groups with one effect at a time at its low or high value, and with pools that soak at a fifth or a twentieth of the assumed rate.
* **Speed** (`voda/health/speed.py`): today's run keeps its state at the start of 2011 to 2019; from each state the plan runs on to 2025 and its yearly gain is divided by the gain of a plan in place since 1996. Hedges reach full
  effect in ten years, mixed stands not at all (ASSUMED); thinning works at its mean over the cycle from the start.
* **Known limits.** On streams over 3 km² the model shows far too little drying (6 % of 102 places seen dry). Shares of land treated and effects of mixes in single
  catchments are uncertain; sums are firmer. Benefits other than soil are not valued in money.

## 9. Groundwater model (MODFLOW 6)

The groundwater side of the surface model is conceptual (two linear stores per unit).
MODFLOW 6 (6.8.2, installed by `tools/install_mf6.sh` from conda-forge) is coupled to it in
`voda/model/aquifer.py`:

* **Grid.** 500 m cells in EPSG:3035 over all units (377 x 556, 101,522 active), one layer,
  confined form (constant transmissivity), monthly stress periods 1961-2025 after a steady
  state with the mean recharge of 1961-1990.
* **Recharge.** The share of the surface model's recharge that goes to its slow store
  (`fslow`, 13-70 % by rock group), per unit and month, with the volume per unit kept.
* **Outflow.** Drains at the bed level of the streams inside each cell (58 % of cells), with
  conductance 12 T L²/A (a hillslope draining to a stream of length L in a cell of area A),
  and a drain at ground level in every cell.
* **Properties.** Transmissivity and storage coefficient by rock group, mixed with Quaternary
  gravel by its share in the unit. Starting values from textbook ranges; runs multiply
  transmissivity by 0.1-10 and storage by 1/3-3.
* **Coupling back.** The slow store's outflow is rebuilt from the recharge and replaced by
  the aquifer's outflow per unit (spread evenly within the month); the result is routed again
  with reservoirs and water use (`Basin.run(generated=...)`) and compared with the gauges
  like any other run. One-way: the aquifer does not change recharge or evaporation.
* **Checks.** Water balance (32.1 mm a year in, 32.7 out, the difference is storage released);
  simulated heads against 454 boreholes (monthly anomalies); `python -m voda.model.aquifer
  memory` compares boreholes and springs with the recharge directly.

One run takes 3-8 minutes. `voda/model/mf6_export.py` still writes input for a single
hydrogeological region at finer resolution.

## 10. Main limitations

1. **The model reproduces almost all of the observed drying of mean flow and about nine
   tenths of that of low flow, partly because errors cancel.** At 96 gauges with long
   records, mean flow fell by 28 % between 1961-1990 and 2011-2025; the model gives 27 %.
   Low flow (Q355) fell by 31 %; the model gives 29 % (27 % in the split-sample fit; 32 %
   before the heavy-rain path, 28 % before the wind correction, 24 % before the changes to
   demand, snow and clear-cuts, 4 % before valley-floor uptake was added). Against
   observations, simulated mean flow is between 7 % low and 4 % high in the five-year
   blocks before 1990, 1 % low in 2015-2019 and 3 % high in 2020-2024; minimum flows are
   5-16 % low before 1990 and 2 % high in 2020-2024. Measured against modelled mean flow,
   relative to 1961-1990, 1991-2010 is 3-10 % short, beginning with a step in 1991;
   2011-2020 is 3-5 % above the model and 2021-2025 10 % short.
   Checked: interpolated precipitation follows the stations
   (change at 48 long-record stations -1.6 %, model -2.2 %), though single stations range
   from -17 % to +14 %, so the basin change is uncertain by about 1.5 points; the longer
   vegetation season (about 1 point); crop mix, yields, satellite leaf area and land cover,
   together with the reservoir rules (1 point of mean flow, 4 of low flow); a non-linear
   groundwater store (no effect); evaporative demand from measured radiation, evaporation
   under snow and the clear-cuts, and the wind correction (now in the model; measured wind
   fell by 17 %, about half of it not for real, and the correction rests on a yearly factor,
   not on homogenised station records; it leaves -6 % where the published homogenised
   record has -8 to -9 %). Still open: radiation before 1984 rests on one station;
   the step of 1991 (rain gauges, rating curves); large summer floods still carry too
   little water in the model. `floodtest.py` shows the rain is not short (the model field
   holds as much as ERA5 and E-OBS in seven floods); before the heavy-rain path the model
   turned 4-26 % of it into flood water where the rivers show 14-37 %. The heavy-rain path
   (section 3: `soil_step` 5 mm, set; `rain_cap` 29 mm and `rain_share` 0.21, fitted) is
   now in the model and removes about half of the shortfall in September 2024 (4.2 times
   the normal September flow against 5.1 measured; 2.9 before) and less in the other
   floods; long wet spells without very heavy days hardly change. It costs 2-3 points of
   the low-flow decline (-29 % against -31 % measured, -32 % before) and makes typical
   September flow fit worse (fall 1961-1990 to 2011-2025: measured 29 %, model 11 %,
   before 18 %). In the future runs it acts less often because the rain is smoothed over
   sub-basins (section 7).
   Since 2021 the rivers run 10-30 % below the model from August to January;
   `autumntest.py` rules out the rain field, groundwater storage, vegetation factors and
   every model parameter tested, and finds no break against Austrian gauges. The cause is
   not known.
2. Reservoir rules are documented for Vranov only (and one line for Brno). Twenty more are
   fitted to measured outflow and storage, which describes how the dams were run in
   the years of record and may not hold in a drier climate or after a change of manual; seventeen
   keep a generic rule. Low flow of the Jihlava below Dalešice and of the Svratka at
   Židlochovice is 28-35 % too low (2011-2025). The
   simulated inflow to the big dams is peakier than the measured one.
3. Water use before 1980 is an assumed rise, 1980-1997 follows national sector totals, and
   use outside Czechia is missing. Private wells are estimates; the borehole records give the place of about 9 % of them.
4. The drainage map shows built systems; many are 40-60 years old and partly out of order,
   so the effect of closing drains is an upper estimate.
5. Headwater drying follows a general scaling rule, not local observations.
6. Groundwater is not spatially explicit: deep regional flow (Cretaceous, Neogene basins)
   and the effect of a well field on a specific spring cannot be resolved.
7. Future runs smooth day-to-day rainfall differences inside sub-basins and assume
   unchanged humidity, wind and cloudiness. The climate models do not reproduce the dry
   2011-2025 period (precipitation -4.6 % against 1981-2010; ensemble median +4 %, 3 % of
   runs as dry), so the ensemble median is on the optimistic side.
8. Vegetation history rests on literature crop coefficients, one national crop trend for
   all regions (regional sowing statistics could not be reached), and a satellite record
   that ends in 2020; later years use the mean of the last ten years. The bark-beetle
   clearings come in separately through the tree-cover loss record (section 3), with an
   assumed regrowth of 15 years and a fitted 45 % loss of evaporation on fresh open ground.
   Future runs keep that vegetation and the fading of the clearings. The model has
   5-7 % too little water west of Brno and about 17 % too much in the east (mean flow
   1981-2010).
9. Low flow of the Svitava (deep Cretaceous aquifer) is 57 % too low, of the Bečva 12 %
   (Q355 1991-2020).
   Before 1990 the upper Dyje is 20-25 % too dry; Austrian precipitation records of that
   time look low against neighbouring Czech stations (ratio 0.89-0.93 against 0.98).
10. Near-zero flows are too rare in the model: on rivers over 150 km² 0.1 % of days
    against 0.3 % observed before 1990 and 1.3 % against 2.4 % in 2015-2019; on streams
    under 150 km² 0.6 % against 1.4 % and 5.9 % against 7.3 % (before the heavy-rain path
    the model was close: 0.4 % and 2.4 %, 1.1 % and 8.3 %).
