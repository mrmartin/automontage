# Water in the Morava and Dyje basin: past, present, future

Results of the model in this branch. How it works: [METHODS.md](METHODS.md). Data and what
could not be obtained: [DATA.md](DATA.md). All numbers below are in `data/results/tables/`.
They come from the model run of 9 December 2026 with the heavy-rain path (section "Large
floods"), except where a section says otherwise.

## Summary

* **The model works for mean flows and, on larger rivers, for low flows.** Daily flow at 118
  calibration gauges: median KGE 0.70 (0.64-0.67 in years withheld from a test fit);
  0.78-0.86 on the main rivers. Published mean flows are matched within 30 % at 88 % of
  gauges.
* **It reproduces almost all of the measured drying of mean flow and about nine tenths of
  the drying of low flow.** Between 1961-1990 and 2011-2025 mean flow fell by 28 % (model
  27 %) and low flow by 31 % (model 29 %). A test fit that saw only 1981-2010 gives 27 % and
  27 %. The match of the 15-year mean hides two errors that partly cancel: the model is
  3-5 % too dry in 2011-2020 and 10 % too wet in 2021-2025. It also still gives too little
  water in large summer floods. Two checks on these errors: in floods the rain is right and
  the model soaked up too much of it. A heavy-rain path is now in the model; it raises the
  flood volume of September 2024 from 47 % to 74 % of the measured one. The shortfall of the
  rivers since 2021 is not explained by rain, groundwater, vegetation or any model setting.
* **Three things closed most of the gap** (it was 70 %): solar radiation taken from
  measurements instead of a sunshine formula (it rose 5 % more than the formula gave),
  evaporation switched off under snow (23-35 fewer snow days a year), and the bark-beetle
  clear-cuts, which work the other way. What is left appears as a step in 1991 and looks
  like a change in measurement rather than in climate; it is not yet found.
* **About half of the measured fall in wind is not real; the correction is now in the
  model.** Station wind fell by 17 %. The fall sits in the 41 volunteer climate stations
  (-31 %); the 11 professional stations show -8 %, the published homogenised Czech record
  8-9 %, and the ERA5 reanalysis -2 %. Since the rerun of
  9 December 2026 the wind follows the professional stations: evaporative demand rose 14 %
  and not 12 %, and the model gave -26 % mean flow and -32 % low flow (measured -28 % and
  -31 %; before the correction -25 % and -28 %; with the heavy-rain path added later the
  same day -27 % and -29 %). The cost was a slightly lower day-to-day
  fit, most at the gauges not used for fitting in 2011-2025 (median KGE 0.52 against 0.55;
  0.56 after the heavy-rain path was added). The future changes almost not at all.
* **Deep groundwater is not the missing part either.** A groundwater model of the whole
  basin (MODFLOW 6, nine runs over a hundredfold range of aquifer response; run on the model
  before the wind correction) leaves the decline of mean flow at 24-26 % and makes the
  decline of low flow smaller, not larger. Boreholes and springs mostly follow the last 4
  months of recharge and were back to normal in 2021-2025, when the rivers were still about
  a tenth short. Where it helps is the low flow of the Svitava.
* **Crops and vegetation are not the missing part.** The model now follows the crop mix
  and yields of every year, satellite leaf area and land cover. Rapeseed (1 % of arable
  land in 1961, 13 % now) and winter wheat moved cropland water use from August to April,
  but the yearly total hardly changed: rapeseed -0.1 mm of runoff a year, all vegetation
  changes together -2 mm, against about 12 mm that the model then missed.
* **Water use is not the missing part either.** Population, use per person, every sector's
  abstractions and private wells now follow their history. The basin has 3.0 million people,
  as in 1980; a household uses 90 litres per person per day against 171 in 1989; registered
  abstraction halved after 1990. Water not returned to the rivers rose from 57 to 71 mil. m³
  a year between 1961-1990 and 2011-2025, which is 0.5 mm of the 12 mm that the model then
  missed. Private wells take a few per cent of summer low flow in small streams.
* **Forest: the bark-beetle clear-cuts are measurable, and they add water.** Where a large
  share of a catchment was cut in 2018-2023, measured summer flow rose 16 % against the
  earlier model; where little was cut it fell 7 %. For the whole basin that is about +4 %
  of mean flow in 2019-2025. It is in the model now and fades by 2036 as the stands regrow.
* **Reservoirs now follow their own rules**: Vranov its published dispatch graph, 21
  others rules fitted to measured outflow and storage. Flow below dams improved at 14 of
  23 gauges and got worse at 1; low flow of the Jihlava below Dalešice is over a third too
  low.
* **The past.** Precipitation barely changed (-2 %); evaporative demand rose 14 % with
  +1.7 °C. Runoff is the small remainder of the two: it fell by 26 % in the model and by
  about 28 % at the gauges.
  Reservoirs raise low flow below the big dams more than threefold; water use takes 2.3 %
  of the outflow. The Morava above the Dyje has little storage and shows the decline most.
* **Small streams.** Second-order streams dry for more than a month a year: 23 % of their
  length in 1961-1990, 43 % in 2015-2019. Stream length dry for more than half the year
  more than doubled, from 3,500 to 7,700 km.
* **The future, 68 climate-model runs.** Mean flow falls at the ensemble median, though
  the models expect a little more rain: runoff -6 % by 2041-2070 on the middle path and
  -15 % on the high-emission path. Low flow falls in most runs: Q355 of the Morava at
  Strážnice -24 % (middle) and -37 % (high), range -52 % to -2 %.
* **The climate models did not see the last 15 years coming.** 2011-2025 had 5 % less
  precipitation than 1981-2010; only 3 % of model runs are that dry in those years. If
  precipitation stays where it is now, runoff in 2041-2070 is 23-27 % below 1981-2010, not
  6-15 %. The ensemble median should be read as the optimistic half.
* **A healthy basin (section 6, "A healthy basin", 25 December 2026).** The ten lowest days of a year have become 37 at gauges without large dams (measured). Of 48 dry days a year that small
  streams gained since 1961-1970, 47 come from the weather. The basin as a whole cannot return to the 1960s, but up to 2,173 km of its small streams can if small pools soak as fast as assumed (about 350 km if they soak like common ponds), about 440 km more can be kept alive, half of the lost soil can stay on the
  fields and the area over the phosphorus limit can fall from 51 to 41 %, for 2.4-4.4 billion CZK a year. This replaces the earlier claim of 306 catchments. The
  numbers of dry days in the next point count streams without pumping (corrected: 120 today, 72 in 1961-1970, 89 in 1961-1990).
* **Measures, scored on two goals: more water held in the basin, and small streams no
  drier than in 1961-1990.** The basin holds 627 mil. m³ less than in 1961-1990 (9 %) and
  small streams are dry 100 days a year instead of 77. No single measure at its tested size
  brings the streams back: the best takes back 8 % of the extra dry days. An optimiser over
  fourteen levers (section 6) finds no setting that reaches both goals. With nearly everything
  at its technical maximum, broadleaved forest in place of conifers, small retention in the
  flysch, sealed runoff soaked into the ground, closed drains and a different crop mix close
  89 % of the stream gap and 80 % of the stored-water gap; half of that programme closes 54 %
  and 44 % (corrected on 23 December 2026). Reservoirs on all 28 protected sites would
  hold 391 mil. m³ (62 % of the loss) and reach no small stream. Soil care holds 263 mil. m³
  in the soil for crops and leaves small streams slightly drier. Mixed forest on the beetle
  clearings and closed drains help both goals by a few per cent. On the large rivers only
  added water or storage lifts low flow: a Danube transfer (+2 or +4 m³/s on the lower
  Dyje) or the 28 sites (+4 m³/s on the Morava, an upper bound).

## 1. What was built

* **Area:** everything draining to the Morava-Dyje confluence plus the Czech Váh
  tributaries, 25,379 km², including the Austrian and Slovak headwaters.
* **Detail:** 2,918 catchments (median 6 km²) for the water balance; 55,611 stream reaches
  (32,534 km, every stream on the 1:10 000 map) for flow and drying statistics.
* **Processes:** snow, interception, soil, crops and vegetation as they changed year by
  year, tile drains, two groundwater stores, routing,
  39 reservoirs, 139 named water users plus the spread remainder, transfers.
* **Period:** daily, 1961-2025 from station data; 1971-2100 from 68 climate-model runs.
* **Two versions of every historical run:** *natural* (no reservoirs, no water use) and
  *actual*. The difference is the human footprint.

## 2. Does the model match measurements?

![skill](fig/valid_kge.png)

| test | result |
|---|---|
| daily flow, 118 calibration gauges, 1981-2010 | median KGE 0.70 |
| same gauges, 1962-1980 and 2011-2025 | 0.68, 0.64 |
| independent test: fit on 1981-2010 only, then the unseen years 1962-1980 and 2011-2025 | 0.71 in the fitted years; 0.67 and 0.64 unseen |
| gauges never used in calibration (48-75, mostly below reservoirs) | 0.67, 0.62, 0.56 |
| main profiles (Morava at Olomouc, Kroměříž, Strážnice; Svratka at Židlochovice; Dyje at Ladná) | KGE 0.78-0.86 in every period |
| published mean flow 1991-2020, 134 gauges | median ratio 1.05; 88 % of gauges within 30 % |
| published low flow Q355 1991-2020 | median ratio 1.03; 54 % within 30 %, 79 % within a factor of 2 |
| Q355, 41 catchments above 300 km² | median ratio 0.95; 73 % within 30 %, 88 % within a factor of 2 |
| ČHMÚ naturalised monthly flow, 165 stations | median KGE 0.79 |
| groundwater: simulated storage against borehole level (544) and spring yield (51) | median rank correlation 0.49 and 0.59 |
| snow water equivalent, 113 stations | r = 0.89 |
| evaporation share of precipitation, Dyje | 87 % (Povodí Moravy study: 86 %) |
| days with almost no flow (below 5 % of the mean), 77 gauges under 150 km², 2015-2019 | simulated 5.9 %, observed 7.3 % |

(KGE: 1 is perfect, above 0.5 is usually called good for daily flow. Q355: the flow
exceeded 355 days a year, the legal low-flow reference.)

These are the scores of the model with the corrected wind (section "Is the fall in wind
real?") and the heavy-rain path (section "Large floods"). The wind correction alone had
lowered the day-to-day fit a little, most at the independent gauges in 2011-2025 (0.55 to
0.52). The heavy-rain path raised it again: at the calibration gauges 0.70, 0.68 and 0.64
against 0.69, 0.68 and 0.61 before it, and at the gauges never used in calibration 0.67,
0.62 and 0.56 against 0.64, 0.63 and 0.52. Two checks got worse with it: Q355 within a
factor of 2 at the large catchments (88 % against 98 %: two gauges on the Třebůvka and two
on the Svitava are below half the published value, the Rokytná at Moravský Krumlov above
twice), and the correlation with borehole levels (0.49 against 0.53).

![published statistics](fig/valid_published.png)
![hydrographs](fig/valid_hydrographs.png)
![map of skill](fig/valid_map.png)

Reading: mean flows and their year-to-year course are reliable from about 100 km² up. Low
flows are reliable on the larger rivers and uncertain on small catchments (individual
streams can be off by a factor of two either way). One river has low flow that is
clearly too low in the model: the Svitava (Q355 at Bílovice 0.53 against 1.23 m³/s; its
deep chalk aquifer is not represented). The Bečva is about 12 % short (1.6 against
1.8 m³/s at Dluhonice).

### Change over time: the model reproduces almost all of the observed drying of mean flow and about nine tenths of low flow

![change test](fig/valid_change.png)

At 96 gauges with long records, between 1961-1990 and 2011-2025 (median change):

| | observed | model | before the heavy-rain path | before the wind correction | before demand, snow and clear-cuts | before vegetation history and reservoir rules | first version of the model |
|---|---|---|---|---|---|---|---|
| mean flow | -28 % | -27 % | -26 % | -25 % | -20 % | -19 % | -21 % |
| low flow Q355 | -31 % | -29 % | -32 % | -28 % | -24 % | -20 % | -4 % |

The first version had dry years that were not dry enough: yearly minimum flows were
60-80 % too high in 1992, 2003, 2018 and 2022. The cause was a missing process. Trees and
meadows on valley floors draw on shallow groundwater when the soil is dry, and that water
would otherwise feed the stream. With this process switched on (it takes up to 70 % of
base flow on 3 % of the land, more on river gravels) and with the yearly minima added to the
calibration target, the low-flow decline went from -4 % to -20 %, and simulated minimum
flows in 2015-2024 came within 1-8 % of the observed ones (before: 26-33 % too high). The
vegetation history and the reservoir rules described below moved it further to -24 %,
the changes to evaporative demand, snow and clear-cuts to -28 %, and the corrected wind to
-32 %. The heavy-rain path took it back to -29 %.

What is still wrong:

* **Drift.** Compared with observations, simulated mean flow is between 7 % too low and
  4 % too high in the five-year blocks before 1990, 1 % too low in 2015-2019 and 3 % too
  high in 2020-2024. Minimum flows are 5-16 % too low before 1990, 3 % too low in 2015-2019
  and 2 % too high in 2020-2024 (`validation_drift_blocks.csv`).
* **Independent test.** A fit that never saw the years after 2010 gives a Q355 decline of
  -27 % (mean flow -27 %), close to the final fit (-29 % and -27 %). So the decline does not
  come from having seen the drought. (Before the demand, snow and clear-cut changes this
  test gave -16 %.)
* **What was checked.** Precipitation input: the model field follows the stations (change at
  48 long-record stations: stations -1.6 %, model -2.2 %), but the stations disagree among
  themselves (-17 % to +14 %), so the basin change is known to about ±1.5 points, which is
  ±3-4 points of runoff. A different shape of groundwater recession made no difference.
  Crops, forests and land cover were the main suspect; they are now in the model and
  explain little (next section).
  Water use was the second suspect; it explains about a twentieth (section after next).
* **What is still open.** Evaporative demand is now computed with measured radiation and
  corrected wind (see below); with them the trend of mean flow is matched and that of low
  flow is 2-3 points short. Open are the step of 1991, the size of large summer floods (the
  model soaked up too much heavy rain; the heavy-rain path, now in the model, removes about
  half of the shortfall in September 2024 and less in long wet spells) and a shortfall of
  the rivers against the
  model since 2021 whose cause was not found (see "What is still missing" and the two
  sections on floods and autumn below). The
  observed decline is nearly the same everywhere (-28 ± 8 %), which points to a basin-wide
  cause of this kind and not to local errors. There is also a regional pattern in the mean
  flow itself: the model has 5-7 % too little water west of Brno and about 17 % too much in
  the east (1981-2010).

### Do crops and vegetation explain the missing drying?

![vegetation history](fig/veg_history.png)

The first version used the same vegetation in every year. The model now follows what
grew, without fitting anything to flow:

* **Crops.** Sown areas and yields of 19 crop groups from the statistics of 1961-2025.
  Winter wheat went from 11 % to 30 % of arable land, rapeseed from 1 % to 13 % (15 % in
  2020), perennial fodder from about 20 % to 12 %, potatoes from 9 % to 1 %. Each crop has a
  yearly course of water use (FAO coefficients); higher yields mean a denser canopy.
* **Forest and grassland.** Leaf area from satellites, 1982-2020, relative to what the
  model's own temperature-driven season already gives.
* **Land cover.** Cropland fell from 60 % of the area (1961) to 44 % (2020); grassland rose
  from 8 % to 18 %, forest from 29 % to 32 %, built-up land from 3.5 % to 5.3 % (HILDA+
  reconstruction). The fall of cropland after 2000 is probably overstated: CORINE maps
  show arable land going from 42 % to 41 % in 2000-2018.

What it did to cropland: water use moved from late summer to spring. Against the 1981-2010
mean, April was at 0.87 in the 1960s and 1.07 in the 2010s; August at 1.08 and 0.89. Winter
crops and rapeseed are green and transpiring in April and are harvested in July; the
potatoes, fodder and spring crops they replaced were at full canopy in August. Over the
year the cropland coefficient rose by 6 %. The satellites confirm the spring rise (April
+10 % between the 1980s and the 2010s) but not the August fall, so the second half is less
certain. Three satellite records agree that the whole area got greener by about 4 % per
decade since 1982, two to five times more in April-June than in July-September.

Effect on basin runoff in 2011-2025 (about 120 mm a year):

| what changed since the 1960s-80s | runoff |
|---|---|
| crop mix and yields | +0.2 mm |
| of which the rise of rapeseed | -0.1 mm |
| greener forest and grassland | -2.2 mm |
| land cover | 0 (it lowers runoff of 1961-1990 by 1.4 mm) |
| **all together** | **-2.0 mm** |
| still missing against the gauges, model before demand, snow and clear-cuts | about -12 mm |
| still missing now | none (the model is under 1 mm below the gauges) |

* **Rapeseed changes the season, not the yearly total.** It takes about 2 mm more water
  in March-May and 3 mm less in June-August (basin average). After its harvest in July the
  field is stubble that evaporates little, which gives back what the crop took in spring.
  Rapeseed alone is +2 % of cropland water use over the year.
* **Why so little in total.** In this basin evaporation is limited by water, not by plants:
  83 of every 100 mm of rain already evaporate. A crop that takes more in April leaves a
  drier soil that gives less in July. Only what would otherwise have drained to groundwater
  in a wet spring is lost to the rivers.
* **The decline at the gauges**, with vegetation and the new reservoir rules together,
  moved from -19 % to -20 % for mean flow and from -20 % to -24 % for low flow, against
  -28 % and -31 % observed. Vegetation is not the missing part. (The later changes to
  demand, snow and clear-cuts brought it to -25 % and -28 %, the corrected wind to -26 %
  and -32 %, the heavy-rain path to -27 % and -29 %.)
* **Limits.** Crop coefficients are from the literature, not measured here. Crop areas by
  region were only available for recent years, so every region follows the national trend.
  Field measurements of soil moisture under rapeseed and wheat in dry springs would be the
  direct test.

### Do more people, more consumption and more wells explain it?

The idea: more people, each using more water, and ever more wells act like a drain that
takes water out of the landscape faster. Before this test the model had one assumed
multiplier for all water use. It now follows the record.

![water use history](fig/use_history.png)

What the sources say:

* **People.** 2.79 million lived in the basin in 1961, 3.01 million in 1980 and 3.01 million
  in 2021 (3.08 million in 2025, after the arrival of refugees from Ukraine). The growth
  ended around 1980. Since 1991 city centres lost 4 % and the suburban belts gained 4 %; the
  belt around Brno gained 17 % in 2001-2021. Source: census counts of every municipality.
* **Use per person** fell by half. Households used 171 litres per person per day in 1989,
  107 in 2000 and 90 in 2025 (Czech average; the Moravian regions are the same within a few
  litres). The share of people on public mains rose from 58 % (1960) to 82 % (1989) and 96 %.
* **Registered abstraction** in the Povodí Moravy area, mil. m³ a year:

  | | 1980 | 1989 | 1998 | 2010 | 2025 |
  |---|---|---|---|---|---|
  | public supply | 218 | 262 | 189 | 148 | 145 |
  | industry | 76 | 70 | 40 | 24 | 20 |
  | agriculture | 23 | 48 | 3 | 15 | 17 |

  1998-2025 are reported figures. 1980-1997 follow the national course of each sector, joined
  to the 1998 value. Before 1980 no figures were found; a linear rise from half the 1980
  level is assumed. Industry returned nearly all of its water at the plant. The Dukovany
  plant has evaporated about 30 mil. m³ a year since 1987.
* **Wells below the reporting threshold** (under 6,000 m³ a year). About 200,000 were in
  use in 1990 and about 240,000 in 2025; the drilling boom after 2015 added 20-40
  thousand. In 1961 they supplied four in ten people; that water went back through septic
  tanks. What is lost is garden, pool and small-farm water: estimated at 2.4 mil. m³ a year
  in 1990 and 4.8 in 2025 (range 2-12). These are estimates from census counts and an
  assumed 10-20 m³ per well per year; no Czech study measures them.

In the model: each sector follows its volumes, the part of public supply not tied to a
named user moves with the people of each catchment, and the private wells are spread over
villages and suburbs and pump in May-September.

Water not returned to the rivers, whole basin: 57 mil. m³ a year in 1961-1990, 68 in
1991-2010, 71 in 2011-2025. The peak was 1990 (124), when irrigation on the lower Dyje and
Dukovany ran together. The increase between the two periods of comparison is 13 mil. m³,
or 0.5 mm, against about 12 mm that the model missed before the demand, snow and clear-cut
changes.

Change 1961-1990 to 2011-2025, median of 96 gauges (the model now, with the corrected wind
and the heavy-rain path; in brackets the model before the demand, snow and clear-cut
changes, with which this test was first made):

| water use in the model | mean flow | low flow Q355 | Q355, 41 gauges under 150 km² |
|---|---|---|---|
| measured | -28 % | -31 % | -32 % |
| no reservoirs, no use | -26 % (-20 %) | -40 % (-28 %) | -39 % (-28 %) |
| today's use in every year | -27 % (-21 %) | -29 % (-22 %) | -33 % (-26 %) |
| one assumed multiplier (before) | -26 % (-20 %) | -28 % (-24 %) | -28 % (-24 %) |
| reported volumes by sector, people moving | -27 % (-20 %) | -28 % (-22 %) | -28 % (-22 %) |
| + private wells, central estimate (the model now) | -27 % (-20 %) | -29 % (-24 %) | -26 % (-25 %) |
| + private wells, largest growth the estimates allow | -27 % (-20 %) | -30 % (-27 %) | -26 % (-27 %) |

* **Mean flow does not react.** All histories give -26 % to -27 % (earlier model -20 % to
  -21 %).
* **Low flow reacts a little, through the wells.** In the model now private wells deepen
  the decline of Q355 by 0.6 points at the median; with the largest growth the estimates
  allow, by 1.9 points. On small streams the median moves the other way by about 2 points,
  which is within the noise of 41 gauges. With the earlier model it was 1.5-2 points at the
  median, 3 on small streams and 5 in the extreme case. This is an upper bound in timing: the
  model takes the water from the stream in the month it is pumped, while a real well draws
  on storage and spreads the effect over the year.
* **Registered use works the other way at low flow.** Sewage outfalls carried more water in
  the 1980s and held up low flows below towns; with less water supplied, that support
  shrank. Irrigation took about three times today's volume from the lower Dyje around 1990.
* **The decline does not follow people.** Across the 96 gauges the measured decline is
  unrelated to population density upstream (rank correlation -0.06), population change
  (+0.12), built-up share (-0.13) and groundwater pumped (-0.05). The part the model misses
  is no larger in densely settled catchments: 1 point of mean flow in the sparsest third
  of catchments, and in the densest the model even falls 2 points more than measured
  (earlier model: 9 and 6 points missing). One weak sign in favour:
  where net use rose more,
  measured low flow fell slightly more (-0.20, at the edge of significance).
* **Monitoring boreholes** near built-up areas do not fall faster than remote ones (median
  -0.08 against -0.14 m per decade in 2010-2025). The network avoids pumping sites, so
  local drawdown is not excluded.

So the mechanism exists and is now in the model, but it was twenty times too small for the
decline of mean flow that the earlier model missed. It matters for low flow in small
streams near villages and suburbs, by a few per cent at most.

**Where the wells are.** The borehole records of the Czech Geological Survey hold 21,567
water wells in the Czech part of the basin, each with place, year and depth. That is about
9 % of the wells in use (old dug wells and wells drilled without a report are missing), so
the records show where and when, not how many.

* The drilling boom is real: about 270 new recorded wells a year in 2005-2014, 550-800 a
  year in 2016-2021. New wells are deeper (median 30 m against 10 m before 2000).
* It is suburban. Within 8 km of Brno there are 176 new wells per 100 km² since 2015,
  beyond 35 km there are 13-16. A quarter of the new wells lie on the 6 % of the area
  within 20 km of Brno.
These tests were first made with the earlier model; the numbers below are from the
model now (`use_history_*.csv`; the earlier ones in `use_history_*_before.csv`).

* Putting the new garden and pool use where the new wells were recorded changes nothing
  at the gauges (Q355 -28.6 % against -28.5 %; earlier model -23.3 % against -23.5 %): the
  volume is too small.
* The part the model misses is **not** larger where wells are dense. Across the 96 gauges
  it is slightly smaller there (rank correlation +0.23 with all recorded wells upstream,
  +0.28 with wells since 2011; positive means a smaller gap).
* The boom as a test, 131 gauges: change of measured relative to modelled flow from
  1991-2014 to 2015-2025, by quarter of gauges ordered by new wells upstream (earlier
  model in brackets).

  | new wells per 100 km² since 2015 (median) | 3 | 10 | 15 | 28 |
  |---|---|---|---|---|
  | mean flow, measured against model | -7 % (-14 %) | +9 % (+2 %) | +5 % (-2 %) | +3 % (-4 %) |
  | Q355, measured against model | -17 % (-21 %) | +11 % (+8 %) | +5 % (-3 %) | -14 % (-20 %) |

  Mean flow fell most where the fewest wells were drilled (small catchments, two thirds
  forest). Low flow fell about equally in the least and the most drilled quarter. No
  pattern that follows the wells.
* One suburban stream does show it: the Vrbovec at Brno-Bystrc (15 km², 219 new wells per
  100 km², the highest of all gauges) lost 28 % of its flow against the model after
  2015 and its Q355 went to zero. One gauge is an anecdote, not a test; most of the
  suburban streams around Brno have no gauge.

Not tested: well yields and water levels (in the paid database of the survey, not
reachable); sewers that drain groundwater (rain and groundwater made up 30 % of treated
sewage in 1989 and about 49 % in 2020-2023), which moves water from small streams to the
outfall without removing it from the basin; irrigation before 1998 by region (the national
course is used).

### Does the forest explain it?

Sources: the data store of the national forestry institute (ga.nli.gov.cz: forest maps
of 1950 and 2022, the bark-beetle map 2018-2024, felling detection from 2003, plans of
small owners), national forestry statistics, and the satellite record of tree-cover loss
by year (Hansen, 1 km). Details in `data/veg/forest/README_forest.md`.

What changed in the forest:

* **Area** rose from 37 % of the Czech part of the basin (1950) to 40 % (2022).
* **Stock and age.** Timber per hectare rose from about 185 to 263 m³ (Czech average,
  1961-1990 to 2011-2025; partly a change of inventory method), mean age from 54-60 to
  64-65 years. An older, denser forest uses more water; by how much is not known.
* **Bark-beetle clear-cuts.** 117 thousand hectares were cut between autumn 2018 and
  autumn 2024: 14 % of the forest, 5.6 % of the basin. The Dyje side lost twice as much as
  the Morava side; the Vysočina part of the basin lost 12 % of its land area. Before 2015
  about 5 thousand hectares a year were cut.

**The clear-cuts show in the gauges.** This test was made with the model before the
clear-cuts were put in (tables `forest_*_before.csv`). 139 gauges, change of measured against modelled
flow from 2003-2017 to 2019-2025, by quarter of gauges ordered by the share of the
catchment cut in 2018-2023:

| share of catchment cut (median) | 2 % | 4.5 % | 9 % | 17 % |
|---|---|---|---|---|
| mean flow, measured against model | -9 % | -3 % | -6 % | +3 % |
| summer flow (June-September) | -7 % | +1 % | +3 % | +16 % |
| low flow Q355 | -29 % | -9 % | -15 % | -4 % |

* Rank correlation with the cut share: +0.40 (mean), +0.53 (summer), +0.36 (Q355). It
  holds after removing elevation, wetness and forest share (+0.31, +0.47, +0.34), and in
  the upper and the lower half of the catchments by elevation.
* The same comparison in two earlier pairs of periods, when nothing was cut, gives
  +0.10 and -0.05 for mean flow. So it is the cutting, not the place.
* Size: +0.7 % of mean flow and +1.4 % of summer flow per 1 % of catchment cut. That is
  110-150 mm a year less evaporation on cut land, inside the range of clear-cut
  experiments (100-250 mm).
* For the basin: about +4 % of mean flow in 2019-2025, about 2 mm on the 2011-2025 mean.
  It fades as the young stands close, over 10-20 years. The model did not have this
  when the test was made; it is in the model now (next section).

This works **against** the gap: without the clear-cuts the measured decline would be
larger, and the model before these changes would have missed about 16 mm instead of 12
(`gap_test.csv`).

With the clear-cuts in the model the pattern was gone: rank correlation +0.11 for mean and
+0.07 for summer flow, neither significant (model before the heavy-rain path). In the model
now it is +0.13 for mean flow (not significant) and +0.19 for summer flow (p = 0.02), so a
weak summer pattern is back (`forest_cut_test.csv`).

**Forest share does not explain the gap.** Change of mean flow against 1961-1990,
measured minus model, median of 96 gauges (model before the demand, snow and clear-cut
changes, `forest_gap_periods_before.csv`; in the model now the gap is about 3 points in
these periods, `forest_gap_periods.csv`):

| period | 1991-2002 | 2003-2017 | 2019-2025 |
|---|---|---|---|
| gap, points | -6 | -9 | -12 |
| gap, mm a year | -12 | -16 | -19 |
| least forested third of catchments, mm | -6 | -13 | -15 |
| most forested third, mm | -27 | -32 | -41 |
| rank correlation of the gap in points with forest share | -0.17 | +0.02 | +0.01 |

Two things to take from this table:

* **The gap opened early.** Two thirds of it were there by 1991-2002. Anything that began
  after 2000 (the drilling boom, the bark beetle, recent suburbs) cannot be its cause.
* **In per cent it is the same everywhere; in millimetres it grows with wetness.** Wet,
  forested mountain catchments lose 2-3 times more millimetres than dry ones. An older,
  denser forest would give that shape, and so would evaporative demand that rose more
  than the model computes, because only wet catchments have the water to follow the
  demand. Forest and wetness lie in the same places, so the gauges cannot separate them.

Not obtained: forest maps by stand and year (service timed out), the forest-health maps
of 1984-2017 from satellite (server certificate expired), forest drainage (not in the
data store), and regional results of the national forest inventory (images only).

### Evaporative demand, snow and clear-cuts put into the model

Three changes followed from the checks above and from an audit of the evaporative
demand. Each was first tested alone with the parameters fitted before
(`python -m voda.model.gaptest`), then all were refitted together; the checks
behind them are in `python -m voda.model.demandtest`.

**1. Radiation, from measurements.** The demand was already a full Penman-Monteith
calculation with station humidity, wind and sunshine. Its weak point was radiation, which
came from sunshine hours through a fixed formula. Eleven stations measure radiation
directly. Measured radiation as a share of the formula's value, April-September:

| 1961-1990 | 1991-2002 | 2003-2017 | 2011-2025 | 2019-2025 |
|---|---|---|---|---|
| 97.1 % | 97.0 % | 100.5 % | 101.7 % | 102.4 % |

* The sun delivers 4.7 % more energy than the formula says, relative to 1961-1990. Two
  causes are on offer: cleaner air, and the replacement of burn-trace sunshine recorders
  by electronic ones around 2000 (at Hradec Králové days counted as fully sunny rose from
  1-3 % to 10-19 % of days). The pyranometer is the direct measurement either way.
* Before 1984 only Hradec Králové measured radiation, so 1961-1983 rests on one station.
* With the factor, the demand of the basin rose from 633 mm (1961-1990) to 710 mm
  (2011-2025), +12 %; before it was 648 to 710 mm, +10 %. With the corrected wind (below)
  it is now 633 to 724 mm, +14 %.
* Humidity, wind and sunshine are now interpolated as departures from each station's
  normal, like temperature. This matters little: humidity in the model field falls by 5.2 %,
  at the long-record stations by 6.1 % (`demand_inputs.csv`).
* **Wind was the open point** and has since been tested and corrected (section "Is the
  fall in wind real?" below): about half of the 17 % fall of measured wind is not real, and
  with it corrected demand rose by 14 %, not 12 %.
* Measured pan evaporation cannot settle it: at the 7 stations with long records it rose
  12.5 % (May-September, 1971-1990 to 2011-2025), between the old calculation (11.0 %) and
  the new one (15.3 %) at the same places and days. Single stations range from 3 % to 27 %.

**2. Snow cover.** The model evaporated at the same rate with and without snow on the
ground. Snow reflects most of the radiation and seals the soil. Now the demand under snow
is a quarter of the snow-free demand (assumed, not fitted). Snow-cover days a year:

| altitude of station | 1961-1990 measured | model | 2011-2025 measured | model |
|---|---|---|---|---|
| under 250 m (10 stations) | 44 | 40 | 21 | 17 |
| 250-400 m (9) | 62 | 63 | 33 | 33 |
| 400-550 m (7) | 79 | 85 | 46 | 50 |
| over 550 m (11) | 100 | 106 | 65 | 70 |

Fewer snow days mean more winter evaporation, most where snow was common. That is the
mountain, forested catchments where the missing drying was largest in millimetres.

**3. Clear-cuts and regrowth.** Tree-cover loss by catchment and year lowers the forest's
evaporation; the open ground closes over 15 years (assumed). On fresh open ground 45 % of
the forest's evaporation is missing: this number is fitted so that gauges with much and
with little cutting deviate alike. It is at the upper end of clear-cut experiments. The
forest of the basin evaporated 4 % less in 2021-2023; the effect is gone by 2036.

What each does, change 1961-1990 to 2011-2025, median of 96 gauges:

| change tested (earlier parameters) | mean flow | low flow Q355 | missing, mm a year | clear-cut pattern left |
|---|---|---|---|---|
| measured | -28 % | -31 % | | |
| model before | -20 % | -24 % | -12 mm | +0.5 |
| + clear-cuts | -19 % | -20 % | -16 mm | +0.1 |
| + station-safe interpolation of humidity, wind, sunshine | -22 % | -24 % | -11 mm | +0.5 |
| + radiation from measurements | -23 % | -29 % | -8 mm | +0.5 |
| + snow cover (without the radiation) | -23 % | -25 % | -8 mm | +0.5 |
| radiation + snow | -25 % | -30 % | -3 mm | +0.5 |
| **all three** | -24 % | -28 % | -6 mm | +0.1 |
| all three, wind held at 1961-1990 | -26 % | -31 % | -2 mm | +0.1 |

The last column is the rank correlation of the summer-flow deviation with the share of
the catchment cut (+0.5 means the cutting is visible and unexplained, 0 means explained).

**After the refit** (the model of 8 December 2026, before the wind correction; the later
models are described in the next section and in "Large floods" below)

| | measured | model before | model of 8 December | test fit on 1981-2010 only |
|---|---|---|---|---|
| mean flow, 1961-1990 to 2011-2025 | -28 % | -20 % | -25 % | -24 % |
| low flow Q355 | -31 % | -24 % | -28 % | -27 % |
| fit to daily flow (median KGE), calibration years | | 0.68 | 0.69 | 0.69 |
| same, 2011-2025 | | 0.61 | 0.62 | 0.62 |
| same, 1962-1980 | | 0.66 | 0.68 | 0.68 |

* That model reproduced about 90 % of the measured drying, against 70 % before.
* The test fit never saw 1961-1980 or 2011-2025 and was not told about the drift. It
  gives nearly the same decline. Before these changes it gave a low-flow decline of 16 %.
  So the gain comes from the inputs, not from fitting to the trend.
* The fit to daily flow improved slightly in all three periods.

**What is still missing** (the model now, with the corrected wind and the heavy-rain
path). Measured against modelled mean flow in five-year blocks, relative to 1961-1990
(median of 94 gauges; `gap_blocks.csv`). "Before" is the model before the three changes
above (`gap_blocks_before.csv`), "8 December" the model after them and before the wind
correction, "wind" the model with the corrected wind and before the heavy-rain path
(`gap_blocks_before_flood.csv`):

| years | before | 8 December | wind | now | now, winter | now, summer |
|---|---|---|---|---|---|---|
| 1986-1990 | +1 % | +0 % | 0 % | 0 % | +0 % | -0 % |
| 1991-1995 | -10 % | -6 % | -5 % | -6 % | -8 % | -6 % |
| 1996-2000 | -4 % | -4 % | -4 % | -3 % | -7 % | -1 % |
| 2001-2005 | -12 % | -10 % | -10 % | -10 % | -6 % | -3 % |
| 2006-2010 | -10 % | -5 % | -4 % | -5 % | -1 % | -5 % |
| 2011-2015 | -5 % | +1 % | +3 % | +3 % | -1 % | +7 % |
| 2016-2020 | -10 % | +3 % | +6 % | +5 % | -2 % | +5 % |
| 2021-2025 | -16 % | -12 % | -10 % | -10 % | -12 % | -9 % |

* 2011-2020 is now 3-5 % wetter at the gauges than in the model: the model is a little too
  dry there. 2021-2025 is still 10 % too wet in the model. The two errors partly cancel in
  the 2011-2025 mean, which is one reason why the decline from 1961-1990 now matches.
  Before the three changes every block after 1990 was 4-16 % short. The heavy-rain path
  moves no block by more than a point.
* 1991-2010 is still 3-10 % short. The shortfall appears abruptly in 1991, in all
  seasons, and none of the changes, the wind correction and the heavy-rain path included,
  touches it much. A
  process that grows with warming would not start with a step; a change in how something
  is measured would. Candidates not yet tested: rain gauges and their wind loss, rating
  curves of the flow gauges, the single radiation station before 1984.
* 2021-2025 is 10 % short, mostly from August to January. Rain, groundwater, vegetation
  and the model's parameters were checked and do not explain it (see "Rivers below the
  model in autumn since 2021" below).

**Month by month.** Change of mean flow from 1961-1990 to 2011-2025, median of the
long-record gauges (`gap_months.csv`); "without floods" leaves out 2013, 2020 and 2024;
"typical" is the median daily flow of the month:

| | June | July | August | September | October |
|---|---|---|---|---|---|
| mean flow, measured | -41 % | -46 % | -42 % | +28 % | +4 % |
| mean flow, model | -48 % | -45 % | -39 % | +12 % | +14 % |
| without floods, measured | -62 % | -56 % | -47 % | -15 % | -29 % |
| without floods, model | -65 % | -56 % | -42 % | -19 % | -20 % |
| typical flow, measured | -46 % | -49 % | -43 % | -29 % | -20 % |
| typical flow, model | -51 % | -48 % | -33 % | -11 % | -7 % |

* Summer (June-September) mean flow falls 35 % in the model against 31 % measured (39 %
  before the heavy-rain path). Part of that difference is one month: in September 2024 the
  rivers carried 5.1 times their normal September flow, the model gives 4.2 times (2.9
  before the heavy-rain path).
* Without the flood years 2013, 2020 and 2024, model and measurement agree in summer
  within 5 points. The model handles dry summers well and gives too little water in large
  summer floods. The rain is not the cause: the model has as much rain as two other
  rainfall products, but turns less of it into flood water. The heavy-rain path narrowed
  this and did not close it (see "Large floods" below).
* Typical daily flow in September and October fell 29 % and 20 % at the gauges, against
  11 % and 7 % in the model. In September this got worse with the heavy-rain path: before
  it the model gave 18 %. The difference comes from the years since 2021, when rivers ran
  10-30 % below the model from August to January, after wet summers as much as after dry
  ones (see "Rivers below the model in autumn since 2021" below).

### Is the fall in wind real?

Less wind means less evaporation. In the model, wind came from station records, and these
fall by 17 % between 1961-1990 and 2011-2025. This held the rise of evaporative demand at
12 %. The fall was checked in three ways (`voda/model/windtest.py`).

**1. Against the reanalysis.** ERA5 builds near-surface wind from air pressure, soundings
and satellites; it does not use the anemometers on land. At the places and days of the 52
long-record stations it gives -2 %.

**2. By kind of station** (`wind_groups.csv`; median station, 1961-1990 to 2011-2025):

| group | stations | change | middle half | change that single steps cannot make | ERA5 at the same places |
|---|---|---|---|---|---|
| all | 52 | -17 % | -36 to -4 % | -20 % | -2 % |
| professional (synoptic) | 11 | -8 % | -9 to 0 % | +1 % | -2 % |
| volunteer climate stations | 41 | -31 % | -41 to -5 % | -22 % | -2 % |
| calmest quarter of sites | 13 | -3 % | -34 to +13 % | | -3 % |
| middle half | 26 | -32 % | -37 to -16 % | | -2 % |
| windiest quarter | 13 | -9 % | -14 to -6 % | | -1 % |

* In m/s the split is the same: the median professional station lost 0.3 m/s (of 3.9), the
  median volunteer station 0.7 m/s (of 2.4). The professional stations are the windier,
  more exposed sites.
* Daily means in the station database are the mean of three readings a day, stored in
  whole m/s. Recording anemometers were replaced by automatic sensors from the mid-1990s
  (Brázdil and others 2017).
* 45 of the 52 stations moved at least once (median 630 m). At 46, one sudden step
  describes the record better than a straight line.
* The joint series of the professional stations is 6 % lower in 2011-2025 than in
  1961-1990. A real decline of that size is plausible: trees and buildings grew, around
  stations and in the landscape, and ERA5 cannot see that.
* **The published homogenised record agrees with the professional stations.** Brázdil and
  others (2017, Climate Research 72, 197-216; read on 9 December after the host was opened)
  homogenised the daily wind of 119 Czech stations for 1961-2015. After removing the
  breaks, the country mean (2.7 m/s) falls by 0.061 m/s per decade, significant in all
  seasons (winter 0.069, summer 0.044). Along that line the fall between our two periods is
  0.23-0.26 m/s, or 8-9 %. Our professional stations give 0.3 m/s and 8 %; the raw record
  of all 52 stations gives 0.5-0.6 m/s and 17 %. So about half of the raw fall is real.
* Two cautions from the same paper. The correction in the model leaves a fall of 6 %, a
  little less than the published 8-9 %; that is worth about half a point of evaporative
  demand (it may rise by 13.5-14 %, not 14 %). And in parallel measurements the old
  recording anemometers read lower than the automatic sensors, so automation by itself
  would have raised measured wind, not lowered it. Why the volunteer stations fell so
  much more is therefore not explained; site changes are the likely part (45 of 52 moved).
  The second paper (2019, Int. J. Climatol.) could still not be read.

**3. In the model.** Wind was scaled, year by year from 1991, so that the model field
follows the professional stations (`data/model/wind_factor.csv`; +11 % in 2010, +12 to
+16 % after). Demand then rises from 633 to 724 mm (+14 %) instead of 710 mm (+12 %).
Change 1961-1990 to 2011-2025, median of 96 gauges (`wind_test.csv`; the KGE here is over
the gauges of this test and differs a little from the table in section 2):

| | mean flow | summer flow | low flow Q355 | KGE 1981-2010 | KGE 2011-2025 | gap 1991-1995 | gap 2021-2025 |
|---|---|---|---|---|---|---|---|
| measured | -27.7 % | -30.7 % | -31.4 % | | | | |
| model before (8 December) | -24.7 % | -37.6 % | -27.8 % | 0.68 | 0.61 | -6 % | -12 % |
| corrected wind, same parameters | -26.5 % | -38.8 % | -31.5 % | 0.68 | 0.61 | -6 % | -10 % |
| corrected wind, test fit on 1981-2010 only | -25.1 % | -37.6 % | -29.5 % | 0.67 | 0.60 | -6 % | -11 % |
| corrected wind, fitted again (the model before the heavy-rain path) | -26.4 % | -39.1 % | -31.8 % | 0.67 | 0.59 | -5 % | -10 % |

(The model now, with the heavy-rain path added, is compared in "Large floods" below.)

* The decline of mean and low flow then matched the measurements. The test fit, which
  never saw 2011-2025, moves from -24 % and -27 % to -25 % and -29 %.
* The rivers do not prove the correction. Summer flow falls more in the model than
  measured (38-39 % against 31 %) with either wind, so the model puts too much of the
  decline into summer and too little into the rest of the year; most of that is the flood
  of September 2024 (see "What is still missing" above). The fit to daily flow in 2011-2025
  is slightly lower after fitting again (0.59 against 0.61; at the gauges not used for
  fitting 0.52 against 0.55; the heavy-rain path later raised this, section 2). And
  measured flow in 2011-2020 becomes 3-6 %
  higher than modelled, while in 2021-2025 it stays 10 % lower.
* The step of 1991 is untouched.

**Conclusion.** Three records (the professional stations, the published homogenised
series and the reanalysis) say the raw fall is about twice too large or more, so the
corrected wind is the better input. The correction is slightly on the strong side (it
leaves -6 %, the published record -8 to -9 %). It was adopted on 9 December 2026, with a new fit and a full
rerun of history, future and measures. Later the same day the heavy-rain path was added,
the parameters were fitted again and everything was rerun once more. All numbers in this
report use both, except where a section says otherwise (the stepwise test and the refit of
8 December above, the groundwater test below, the reservoir check, the autumn checks).

What the wind correction changed (model before the heavy-rain path):

* **The past:** about 2 points more drying of mean flow and 4 of low flow, as expected
  (-26 % and -32 % against -25 % and -28 %). Basin demand 1961-1990 to 2011-2025 is
  633 -> 724 mm, actual evaporation 513 -> 538 mm, runoff 160 -> 118 mm (-26 %).
* **The future: almost nothing.** Median runoff in 2041-2070 changes from -5.9 % to -6.0 %
  on the middle path and from -14.3 % to -14.5 % on the high-emission path. In the future
  runs the demand is scaled to the observed level of 1981-2010 and then changes only with
  the climate models' temperature; wind is a fixed seasonal cycle (1991-2020) with or
  without the correction. So the correction moves the starting level a little and leaves
  the trend alone.

### Does deep groundwater explain the rest?

The surface model keeps groundwater in two stores per catchment; the slower one empties with a
time constant of about 320 days everywhere. Real aquifers could remember longer: after a run
of dry years they would keep base flow low for years, and the model would forget. MODFLOW 6
is now installed (`tools/install_mf6.sh`) and was used to test this (`voda/model/aquifer.py`).
The test was run on the model of 8 December, before the wind correction; "model" in this
section means that model. With the corrected wind the gap of 2021-2025 is 10 % instead of
12 %; the conclusion does not depend on it.

**What boreholes and springs say** (`aq_memory.csv`, `aq_memory_blocks.csv`). 454 boreholes
and 60 springs with long records were compared with the model's recharge passed through one
store with a time constant between a month and 13 years.

* The typical record follows the recharge of the last 4 months (half lie between 2 and 12).
  18 % remember two years or more: springs more often than boreholes, and the Cretaceous
  around the Svitava (median 6 months, upper quarter 4 years).
* Measured levels and the model's storage move together in five-year blocks (in standard
  deviations of 1971-1990): 2016-2020 -0.94 against -0.95, 2021-2025 -0.06 against -0.03.
  Groundwater was back to normal in 2021-2025. The rivers stayed 12 % below the model, so
  that water is not missing in the ground.
* After 1991 measured levels sit slightly above the model (+0.17 in 1991-2000), not below.
  The step of 1991 in the rivers has no counterpart in the groundwater.

**The aquifer model.** One layer on a 500 m grid over the whole basin (101,522 cells), monthly
from 1961 to 2025. It receives the share of recharge that the surface model sends to its slow
store (32 mm a year). Water leaves to the streams of the 1:10 000 network inside each cell, at
their bed level, and at the ground surface. Transmissivity and storage are set by rock group
from textbook ranges (crystalline 5 m²/day and 1 %, flysch 2 and 0.8 %, Neogene 30 and 5 %,
Cretaceous 150 and 3 %, Quaternary gravel 500 and 12 %). The outflow replaces the slow store
and the result is routed again with reservoirs and water use. Nine runs span a hundredfold
range of how fast the aquifers respond (`aq_test.csv`).

| | Measured | Model (8 December) | Nine aquifer runs |
|---|---|---|---|
| Mean flow, 1961-1990 to 2011-2025 | -28 % | -25 % | -24 to -26 % |
| Low flow Q355 | -31 % | -28 % | -21 to -27 % |
| Gap 1991-1995 | | -6 % | -6 to -8 % |
| Gap 2016-2020 | | +3 % | -4 to +2 % |
| Gap 2021-2025 | | -12 % | -11 % |
| Median KGE 1981-2010 | | 0.68 | 0.66 to 0.69 |

* **Deep groundwater does not explain the rest.** No run changes the decline of mean flow.
  Every run makes the decline of low flow smaller, because an aquifer that remembers wet
  decades holds up low flow in dry ones. That moves the model away from the measurements.
* The gap of 2021-2025 shrinks by one point, the gap of 1991-1995 grows by up to two. The
  drought years 2016-2020 fit better in most runs.
* Simulated heads follow the boreholes about as well as the simple store does (rank
  correlation 0.41-0.56 against 0.53) with half the measured swing or less. The boreholes
  prefer the runs with small storage, that is the fast ones. They do not pin the rock
  properties, so the result rests on the range, not on one fitted run.
* **Where it does help: the Svitava.** Low flow at Bílovice was 0.45 m³/s against 1.19
  measured; the aquifer runs give 0.64-0.88 (`aq_test_gauges.csv`). The Bečva and the Svratka
  improve too. The Morava at Strážnice and the Dyje at Ladná get too much low flow (8.8-12.7
  against 7.8 measured at Strážnice), so the aquifer is not adopted in the model as it stands.

Limits: one layer, no confined deep aquifers under the Neogene clays, no pumping in the
aquifer model (it stays in the river model), most boreholes stand in floodplains and follow
the river. The conclusion is about the basin as a whole. For a single structure, such as the
Cretaceous of the Svitava with Brno's wells at Březová, a local model with real rock data
would be the next step, and the tools are now in place.

### Large floods: the rain is there, the runoff is not

The month-by-month table above shows the model short of water in large summer floods. Two
causes were possible: the rain field misses the heaviest rain, or the model turns too little
of it into flow. `floodtest.py` checks both for seven floods at 91-149 gauges each. Rain is
the catchment mean from the first to the last rain day; "flood water" is the flow above the
level of the five days before, summed until 15 days after the rain, in mm over the catchment.
Medians of the gauges. "Before" is the model before the heavy-rain path
(`flood_events_before.csv`, `flood_gauges_before.csv`), "now" the model with it
(`flood_events.csv`, `flood_gauges.csv`):

| flood | rain in the model, mm | ERA5 | E-OBS | share of rain that became flood water, measured | model before | model now | flood volume, model / measured, before | now | highest daily flow, model / measured, before | now |
|---|---|---|---|---|---|---|---|---|---|---|
| July 1997 | 265 | 209 | 241 | 37 % | 26 % | 28 % | 0.72 | 0.74 | 0.47 | 0.48 |
| August 2002 | 112 | 84 | 103 | 16 % | 6 % | 8 % | 0.36 | 0.51 | 0.26 | 0.45 |
| May-June 2010 | 174 | 151 | 159 | 22 % | 19 % | 19 % | 0.86 | 0.87 | 0.57 | 0.61 |
| June 2013 | 143 | 128 | 145 | 14 % | 4 % | 5 % | 0.28 | 0.39 | 0.38 | 0.52 |
| June 2020 | 172 | 157 | 157 | 16 % | 9 % | 10 % | 0.53 | 0.55 | 0.32 | 0.36 |
| October 2020 | 93 | 91 | 90 | 32 % | 23 % | 24 % | 0.84 | 0.83 | 0.48 | 0.50 |
| September 2024 | 173 | 171 | 171 | 21 % | 10 % | 17 % | 0.47 | 0.74 | 0.24 | 0.52 |

* **The rain is not short.** In every flood the model's rain field holds as much rain as
  the two other products or more (ERA5 is a weather-model reanalysis and independent of the
  rain gauges; E-OBS is a coarser grid from fewer gauges). The measured shares are also
  plausible: 14-37 % of the rain left as flood water, and at only 3 of 906 gauge-floods did
  more than 90 % of it. The guess in the earlier version of this report, that extreme rain
  in the mountains is under-sampled, is wrong.
* **The model soaked up too much of it.** Before the heavy-rain path it turned 4-26 % of
  the rain into flood water where the rivers show 14-37 %. The shortfall was largest when
  heavy rain fell on soil that was not yet wet (August 2002, June 2013, September 2024:
  28-47 % of the measured volume) and small when the soil was already wet or the rain very
  large (1997, 2010, October 2020: 72-86 %).
* **Why.** The model's soil passes on water according to how full it is. It is deep (about
  2.5 times the plant-available water of the top metre) and the fit, which looks mostly at
  ordinary and low flow, made it pass on very little until it is nearly full. Real
  catchments also shed heavy rain when the soil below is not full: rain faster than the
  soil can take in, wet valley floors, tracks and drains. The model had no such path.

**The heavy-rain path, now in the model.** Two terms were added to the soil. On days with
more than 5 mm of water the soil is filled in steps of 5 mm instead of once a day (a
numerical correction; set, not fitted). And 21 % of the day's rain and melt above 29 mm
goes straight to the fast store of the unit (both numbers fitted). All parameters were
fitted again with the path in place (first on 1981-2010 only, then the final fit), and
history, validation, the 68 future runs and the measures were rerun (model run of
9 December 2026 with the heavy-rain path). The comparison below (`flood_test.csv`) was made
before the adoption; its last column is the final fit that is now in use. The KGE here is
over the gauges of this test and differs a little from the table in section 2.

| | measured | before the heavy-rain path | test fit on 1981-2010 only | the model now |
|---|---|---|---|---|
| flood volume September 2024, model / measured | | 0.47 | 0.74 | 0.74 |
| August 2002 | | 0.36 | 0.49 | 0.51 |
| June 2013 | | 0.28 | 0.42 | 0.39 |
| June 2020 | | 0.53 | 0.55 | 0.55 |
| July 1997, May-June 2010, October 2020 | | 0.72-0.86 | 0.72-0.86 | 0.74-0.87 |
| fit 2011-2025, gauges used in the fit (median KGE) | | 0.608 | 0.638 | 0.639 |
| fit 2011-2025, gauges not used | | 0.516 | 0.577 | 0.589 |
| fit 1981-2010, used / not used | | 0.688 / 0.619 | 0.707 / 0.630 | 0.696 / 0.634 |
| change of mean flow 1961-1990 to 2011-2025 | -27.7 % | -26.4 % | -27.5 % | -27.1 % |
| change of summer flow | -30.7 % | -39.1 % | -34.7 % | -35.2 % |
| change of low flow (Q355) | -31.4 % | -31.8 % | -26.9 % | -28.6 % |

What improved:

* Short, heavy floods. September 2024 goes from 47 % to 74 % of the measured volume and
  its peak from 24 % to 52 %; that is half of its shortfall. August 2002 goes from 36 % to
  51 %, June 2013 from 28 % to 39 %. In the month table, September 2024 now carries 4.2
  times the normal September flow (measured 5.1, before 2.9).
* The fit to daily flow, most where it was weakest: 2011-2025 at gauges that the fit never
  saw, 0.52 to 0.59 in this test (0.52 to 0.56 over the gauges of section 2), also when the
  parameters are fitted on 1981-2010 only. A control refit without the new path, with the
  same number of extra iterations, stays at 0.51. So the gain comes from the path and not
  from more fitting.
* Summer flow change moves half-way to the measurement (-35 % against -39 % before and
  -31 % measured).

What got a little worse:

* Low flow. The decline of Q355 from 1961-1990 to 2011-2025 is now 2-3 points short
  (-29 % against -31 % measured) where it was matched (-32 %).
* Typical flow in September. It fell 29 % at the gauges, 18 % in the model before and 11 %
  in the model now (`gap_months.csv`).

What did not improve:

* Long wet spells without very heavy days (June 2020, most of June 2013). For those the
  soil itself would have to pass on more water at middle wetness.
* The five-year blocks (2021-2025 stays 10 % short), so the flood error and the autumn
  error below are separate things.

One caution for the future runs. There the rain is mapped at the level of zones of about
1000 km², so day-to-day rain within a zone is smoothed and the heavy-rain path acts less
often than in the history. Future results are changes relative to the same climate model's
own past, so this is consistent within a run.

### Rivers below the model in autumn since 2021: not a slow recovery

Typical flow in September and October fell more at the gauges than in the model (table
above). The first reading was that rivers recover more slowly after dry summers than the
model lets them. `autumntest.py` looked for where the difference sits. It is something
else.

Measured against modelled flow, relative to 2011-2020, median of 142 Czech gauges
(`autumn_years.csv`, model now; the model before the heavy-rain path in
`autumn_years_before_flood.csv`):

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|
| August-December, low flow (exceeded 90 % of days) | -2 % | -16 % | -11 % | -15 % | -23 % | -18 % | -19 % |
| August-December, typical flow | -5 % | 0 % | -12 % | -14 % | -13 % | -24 % | -18 % |
| August-December, high flow (exceeded 10 % of days) | -3 % | 0 % | -22 % | -9 % | -20 % | -29 % | -20 % |
| February-June, typical flow | +12 % | -1 % | -6 % | 0 % | -12 % | -5 % | +1 % |

* **It starts in 2020-2021 and stays.** From 2006 to 2019 the same figure moves around
  zero, mostly within ±12 %. Since 2021 rivers run 10-30 % below the model from August to
  January, and 0-12 % below in spring.
* **It is the same at low, typical and high flow.** A slow recovery would show at low flow
  after dry summers. This shows at all levels, after wet summers (2021, 2023, 2024) as much
  as after dry ones.
* **It does not follow the weather of the season.** Over 1961-2020 the model's error in
  August-December is unrelated to how wet the season was (correlation -0.17; a season 30 %
  wetter than normal shifts it by 2 points). The wet autumns of 2002, 2010, 2014 and 2020
  show no such shortfall (`autumn_wetness.csv`).
* **It is everywhere, a little more in the flysch of the east.** Flysch -20 %, culm -17 %,
  the other rock groups -12 to -16 %; the four size classes of catchments -13 to -18 %
  (`autumn_groups.csv`; before the heavy-rain path flysch -26 % and the smallest quarter of
  catchments -23 %). Relative errors are largest where autumn flow is a few millimetres:
  the Velička at Strážnice gave 5-9 mm from August to December in 2021, 2022 and 2025, the
  model 18-44 mm.

The checks below were made with the model before the heavy-rain path.

What was checked, and what it showed:

| candidate | check | result |
|---|---|---|
| the model's rain is too high in these years | rain field against ERA5 and E-OBS, August-December 2021-2025 against 2011-2020, by region (`autumn_rain.csv`) | no: model +14 %, E-OBS +15 %, ERA5 +24 %; the same in every rock group |
| groundwater was left empty by the drought of 2015-2020 | 392 boreholes and springs against the model's groundwater store (`autumn_groundwater.csv`) | no: measured minus model within ±0.35 standard deviations in 2021-2025, no trend; in 2022 and 2023 the boreholes stand slightly higher than the model |
| Czech flow records changed | Austrian and Czech gauges on the same river, five pairs on the Dyje, to 2023 (`autumn_neighbours.csv`) | no break common to the pairs; one pair (Raabs / Podhradí) shifts by 20-30 % in 2022-2023, the others by 0-11 % in either direction |
| vegetation after 2020 | the model's leaf-area and clear-cut factors | they change evaporation by 1-3 %; the gap is unrelated to the share of forest cut |
| a parameter of the model is off | ten parameters changed one at a time by 30-100 % (`autumn_parameters.csv`) | none moves 2021-2025 against 2011-2020 by more than 4 points, though they move both periods by up to 50 % |
| water held back in floods returns later | the heavy-rain path above | no: the blocks do not move |

**Conclusion.** The difference is real in the records, it is not a property of how the
model's stores refill, and no setting of the present model produces it. In water it is
small: 10 % of flow in 2021-2025 is about 12 mm a year, 2 % of the rain. A rain field
cannot be checked to 2 % with the products at hand, and an evaporation error of that size
would not show in boreholes. What remains untested: evaporation measured from satellites
for 2021-2025, the rating curves of the Czech gauges after the floods of 2020 and 2024,
and water taken from small streams in dry years (the model holds use at its last reported
level). The model was not changed for it.

### Reservoir rules from documents and measurements

![reservoir rules](fig/reservoir_rules.png)

The first version operated every reservoir by one generic rule (fill up, release the
published minimum, cut it when storage is low). Now:

* **Vranov** follows its published dispatch graph. Measured storage of 2020-2025 follows
  the top line of the graph. The releases tabulated for each stage are upper limits in
  practice: the real outflow was 70-90 % of them, so the level between the 3.4 m³/s floor
  and the table was fitted to the outflow record.
* **Brno** has its documented winter drawdown (to 46 % of storage from November to
  February); the rest of its rule is fitted.
* **20 more reservoirs** have rules fitted to their measured outflow and storage: a target
  filling for each month, storage zones with their own release, and a cut in withdrawals
  when storage is low. At 14 of the 22 the inflow comes from a gauge upstream. No zone
  releases less than the lowest 1 % of the measured releases: below Nové Mlýny that is
  8.0 m³/s, the published minimum. Without this floor the fit was free where the record
  never went (a full reservoir in winter), and a drier future climate found those gaps.
* **The other 17** keep the generic rule. Only Vranov's graph is public. The operating
  manuals of the other dams can be requested from Povodí Moravy under the freedom of
  information act (106/1999 Sb.); the titles are listed in `data/human/README_operation.md`.

| check | generic rule | new rules |
|---|---|---|
| reservoir alone, measured inflow: daily outflow, median KGE of √Q (22 dams) | 0.71 | 0.76 (0.76 in years not used for fitting) |
| reservoir alone: mean error of filling, share of capacity (19 dams) | 0.14 | 0.05 |
| full model, 23 gauges below dams: median KGE of √Q | 0.67 | 0.68 (better at 14 gauges, worse at 1) |
| full model: Q355 off by more than 30 % | 14 gauges | 8 gauges |
| full model: mean error of filling | 0.13 | 0.07 |

(The checks in this table were made with the model of 7 December; the flows below are from
the model now.)

What changed downstream: low flow of the Dyje at Znojmo is now right (Q355 2.9 m³/s against
2.8 observed in 2011-2025; before 3.2), and so is the Dyje at Ladná (8.4 against 8.4). Two
rivers got worse:

* **Jihlava below Dalešice:** Q355 at Ivančice 1.4 against 2.2 m³/s (before 2.9, which was
  30 % too high). The model has about 7-9 % too little water on the Jihlava (1981-2010
  and 2011-2025) and the fitted rule passes the shortage on.
* **Svratka at Židlochovice:** 3.0 against 4.1 m³/s (before 3.3). Most of the gap is the
  Svitava, which joins above the gauge and is 0.75 m³/s short.

A fitted rule describes how a dam was run in the years of record. It is less sure than a
written rule once the climate leaves that range.

**Consequence for everything below:** the decline from 1961-1990 to 2011-2025 is
reproduced (mean flow almost fully, low flow to within 2-3 points), but partly because two
errors cancel: the model is 3-5 % too dry in 2011-2020 and 10 % too wet in 2021-2025. With
the heavy-rain path, now in the model, large summer floods carry more water than before but
still too little (September 2024: 74 % of the measured volume). What is left besides is a
step in 1991 (1991-2010 is 3-10 % short, most in spring, least in summer;
`gap_blocks.csv`). Differences between
measures at the same time are much less affected.

## 3. The past: 1961-2025

![water balance](fig/hist_balance.png)

Basin averages, simulated (mm per year; temperature in °C):

| period | precipitation | potential evaporation | actual evaporation | runoff | groundwater recharge | temperature |
|---|---|---|---|---|---|---|
| 1961-1990 | 648 | 633 | 517 | 160 | 109 | 7.7 |
| 1991-2020 | 661 | 692 | 535 | 146 | 99 | 8.7 |
| 2011-2025 | 637 | 724 | 540 | 118 | 84 | 9.4 |
| 2015-2019 | 582 | 743 | 515 | 93 | 67 | 9.6 |

* Precipitation barely changed (-2 %); evaporative demand rose by 14 % with +1.7 °C. Of
  every 100 mm of rain, 80 evaporated in 1961-1990 and 85 in 2011-2025 (88 in 2015-2019).
  Runoff is the small remainder, so it fell by 26 % and recharge by 23 %. Measured flows
  say the real fall was about 28 %.
* Driest years by runoff: 2018 (71 mm), then 2022 (80) and 2025 (83). The 2015-2019
  sequence stands out by length, not by a single record year.
* The decline is climatic, not caused by water use: natural and actual runs fall alike
  (outlet mean flow -27 % and -28 %). The history of water use is examined in section 2.

Flow at the main profiles (m³/s; simulated actual, observed in brackets):

| profile | mean 1961-1990 | mean 2011-2025 | Q355 1961-1990 | Q355 2011-2025 |
|---|---|---|---|---|
| Morava, Olomouc | 28.6 (28.4) | 20.3 (21.2) | 6.0 (6.5) | 4.2 (4.3) |
| Morava, Kroměříž | 54.6 (52.9) | 38.8 (39.7) | 9.8 (11.0) | 6.9 (8.1) |
| Morava, Strážnice | 64.5 (61.2) | 46.2 (44.7) | 11.0 (12.8) | 7.9 (7.8) |
| Bečva, Dluhonice | 19.0 (16.9) | 14.2 (14.2) | 2.1 (2.2) | 1.4 (1.8) |
| Svratka, Židlochovice | 17.0 (15.4) | 11.9 (12.3) | 4.0 (4.6) | 3.0 (4.1) |
| Jihlava, Ivančice | 10.4 (11.1) | 6.8 (7.5) | 1.9 (2.4) | 1.4 (2.2) |
| Dyje, Znojmo | 8.6 (10.2) | 6.4 (7.4) | 2.9 (3.5) | 2.9 (2.8) |
| Dyje, Ladná | 38.8 | 27.3 (28.5) | 9.5 | 8.4 (8.4) |
| Morava + Dyje, outlet | 108.9 | 78.0 | 22.6 | 18.2 |

(The upper Dyje is too dry in the model before 1990. The Austrian precipitation records
of that time look too low against Czech stations nearby.)

![low flows](fig/hist_lowflow.png)
![map of change](fig/hist_change_map.png)

**The human footprint** (actual minus natural, 1991-2020):

* Reservoirs raise low flow below the big dams, more than threefold: Q355 of the Dyje at
  Znojmo 0.9 -> 2.9 m³/s, Svratka at Židlochovice 1.8 -> 3.3, Dyje at Ladná 4.5 -> 8.6. At
  the outlet 14.4 -> 19.4 m³/s. On the Jihlava at Ivančice the model gives 1.05 -> 1.5, which
  is too little (observed 2.4; see the reservoir rules above).
* Water use takes 2.3 m³/s of mean flow at the outlet (2.3 %). Locally it matters more: the
  Svitava at Bílovice loses 16 % of its mean flow to Brno's wells at Březová.
* The Morava above the Dyje has little storage; its low flow is close to natural and that
  is where the decline shows most.

## 4. Small streams

![drying by stream order](fig/reach_drying.png)
![map](fig/reach_drying_map.png)

Share of stream length without flow for more than 30 days a year:

| stream order | length | 1961-1990 | 1991-2020 | 2011-2025 | 2015-2019 |
|---|---|---|---|---|---|
| 1 (headwater lines on the map) | 15,045 km | 72 % | 79 % | 81 % | 86 % |
| 2 | 8,095 km | 23 % | 31 % | 35 % | 43 % |
| 3 | 4,525 km | 1 % | 2 % | 3 % | 5 % |

* Most first-order lines on the 1:10 000 map are seasonal even in a wet period; that is
  normal for this map scale.
* The change is in duration and reach: stream length dry for more than half the year
  more than doubled, from 3,500 km (1961-1990) to 7,700 km (2015-2019). Second-order streams,
  which people know as permanent brooks, are where the drought years bite: 3,500 km dry for
  over a month, against 1,900 km before.
* Per-reach results for all 55,611 reaches: `data/results/reach_stats_hist.parquet`
  (mean, summer and low flow, dry days per period).

How far to trust this. No observations of headwater drying were available, so the
dry-day count at a particular brook is indicative only. The nearest check is the gauges on
small streams (77 gauges under 150 km²): days with almost no flow (below 5 % of the mean)
rose from 1.4 % to 7.3 % of days between 1961-1990 and 2015-2019; the model gives 0.6 %
and 5.9 %. So the model has fewer such days than the gauges in both periods, and its
increase is a little smaller (5.3 against 5.9 points): the table may understate drying a
little rather than overstate it. (Before the heavy-rain path the model gave 1.1 % and
8.3 %.)

## 5. The future baseline: 1971-2100, 68 climate-model runs

![basin change](fig/future_basin.png)
![runoff through the century](fig/future_runoff_series.png)

Today's reservoirs and water use, climate from 33 runs of the middle path (SSP2-4.5) and
35 of the high-emission path (SSP5-8.5). Change from each model's own 1981-2010; median and
10-90 % range of the models:

| | 2021-2050 | 2041-2070 | 2071-2100 |
|---|---|---|---|
| **middle path** temperature | +1.6 °C | +2.1 °C | +2.7 °C |
| precipitation | +4 % | +3 % | +3 % |
| evaporative demand | +8 % | +10 % | +12 % |
| runoff | -2 % (-13 to +9) | -6 % (-21 to +7) | -9 % (-22 to +6) |
| **high emissions** temperature | +1.8 °C | +3.1 °C | +5.4 °C |
| precipitation | +3 % | +1 % | 0 % |
| evaporative demand | +9 % | +13 % | +22 % |
| runoff | -5 % (-21 to +13) | -15 % (-29 to 0) | -22 % (-50 to -7) |

Groundwater recharge changes like runoff. The reference years 1981-2010 have the vegetation
of their time and the future keeps today's greener one, so 1-2 points of the change are
vegetation that has already changed. The same holds for radiation: the future keeps
today's measured level, which is higher than in 1981-2010, so part of the rise in demand
has already happened. The extra water from the bark-beetle clear-cuts fades out by 2036.
The wind correction changed the median runoff change by at most half a point: the future runs scale the
demand to the observed level of 1981-2010 and keep wind at its seasonal cycle of
1991-2020, so the correction moves the starting level a little and not the trend. The
heavy-rain path changed the median runoff change by less than a point in every period
(2041-2070: -6.4 % against -6.0 % on the middle path, -14.6 % against -14.5 % on the high
path). In the future runs the rain is mapped to zones of about 1000 km², so the path acts
there less often than in the history (section "Large floods").

![profiles](fig/future_profiles.png)
![map of low-flow change](fig/future_q355_map.png)

Flow at main profiles in 2041-2070 (median, 10-90 % range in brackets):

| profile | mean flow, middle | mean flow, high | summer flow, middle | summer flow, high | Q355, middle | Q355, high |
|---|---|---|---|---|---|---|
| Morava, Olomouc | -7 % | -13 % | -17 % | -26 % | -22 % (-41 to -1) | -34 % (-52 to -8) |
| Morava, Strážnice | -6 % | -14 % | -21 % | -26 % | -24 % (-42 to -2) | -37 % (-52 to -9) |
| Bečva, Dluhonice | -5 % | -13 % | -21 % | -28 % | -33 % (-49 to -8) | -46 % (-58 to -20) |
| Svratka, Židlochovice | -9 % | -17 % | -18 % | -28 % | -11 % (-18 to -1) | -14 % (-26 to -3) |
| Dyje, Ladná | -9 % | -19 % | -18 % | -26 % | -6 % (-19 to 0) | -7 % (-24 to 0) |
| Morava + Dyje, outlet | -7 % | -15 % | -18 % | -25 % | -16 % (-28 to -3) | -24 % (-36 to -9) |

* **Mean flow falls at the median, and summer and low flows fall in most runs.**
  Winters get wetter, summers evaporate more. On the high-emission path 89 % of runs have
  less runoff in 2041-2070 and 60 % have over 10 % less (middle path: 82 % and 39 %).
* **The spread between climate models is larger than the difference between the paths**
  until about 2060. Precipitation decides: across the runs, 1 % less precipitation means
  2 % less runoff, and 1 °C of warming means about 3.7 % less.
* **Below the big dams low flow holds** as long as the reservoirs can keep their minimum
  release (Dyje at Znojmo and Ladná: -2 to -7 % at the median in 2041-2070). In the driest
  tenth of the high-emission runs Vranov runs empty already by mid-century (Q355 at Znojmo
  -66 %). By 2071-2100 on the high-emission path Q355 at Znojmo falls by more than half in
  14 of the 35 runs (-99 % in the driest tenth, -5 % at the median), and at Ladná by 76 %
  in the driest tenth. Before the heavy-rain path this happened in 20 of the 35 runs and
  the median at Znojmo was -65 %; the median sits close to the edge where Vranov empties,
  so it moves a lot with small changes.
* **Unregulated rivers lose most**: the Bečva -33 % to -46 % of Q355 by mid-century; by
  2071-2100 on the high-emission path the Morava at Strážnice -48 % (-65 to -33).

### Why the median is probably too optimistic

1. **The recent drought is outside what the climate models produce.** In 2011-2025 the
   basin had 4.6 % less precipitation than in 1981-2010. The models' median for the same
   years is +4 %, and only 3 % of runs are as dry. Warming and evaporative demand match
   the models (+1.2 °C against +1.0). Either the last 15 years were a rare dry spell and
   rain returns, or the models miss a regional shift. The runs cannot tell which.
2. **If precipitation stays at the 2011-2025 level**, shifting each run's precipitation
   change to -4.6 % with the sensitivity above gives runoff in 2041-2070 of about -23 %
   (middle path) and -27 % (high) against 1981-2010 (median of the runs). That is
   about today's situation made permanent (the past run gives -26 % for 2011-2025).
3. **The water model itself** reproduces the past decline of mean flow and most of that of
   low flow, but still gives too little water in large summer floods (39-74 % of the
   measured volume when heavy rain fell on dry soil, with the heavy-rain path), and since
   2021 the rivers run about 10 % below it for a reason not found (section 2). In the future
   runs the rain is smoothed over zones of about 1000 km², so the heavy-rain path acts less
   often there. If heavy rain days become more frequent, a model that soaks up too much of
   them overstates what reaches soil and groundwater.
4. Humidity, wind and sunshine are held at today's values; most models project sunnier,
   drier summers here, which would add evaporative demand.

For planning: use the lower half of the range, not the median.

## 6. Measures

The first version of this section scored each measure by the flow leaving the basin. That
is not the aim. The aims are:

1. **more water held in the basin**, and
2. **small streams no drier than they used to be.**

Every measure is now scored on both. River flow at the main profiles follows as the third
view.

**How the two goals are measured.** *Water held* is the water stored in soils and wetlands,
in groundwater, in reservoirs and in recharge aquifers, as a mean over the period, in
mil. m³ (1 mm over the basin is 25.4 mil. m³). It is a stock. Less outflow is not the
same thing: outflow also falls when water evaporates. *Small streams* are the streams of
order 1 and 2 on the 1:10 000 map, 23,140 km; the score is their dry days a year (flow
below 0.05 l/s), weighted by length. The reference for both is 1961-1990, the earliest
thirty years the model covers. Records start in 1961, so "before 1961" itself cannot be
computed; and the landscape before drainage and straightened streams is not reconstructed.
Method: [METHODS.md](METHODS.md), section 8.

### Where the basin stands

| | 1961-1990 | 1991-2020 | 2011-2025 | 2015-2019 | 2041-2070, six climate models |
|---|---|---|---|---|---|
| water held in the basin, mil. m³ | 7,052 | 6,759 | 6,426 | 5,863 | 6,276 (5,036 to 7,634) |
|   in soils and wetlands | 5,220 | 4,936 | 4,730 | 4,383 | 4,498 (3,812 to 5,026) |
|   in groundwater | 1,556 | 1,372 | 1,251 | 1,054 | 1,340 (854 to 2,135) |
|   in reservoirs | 277 | 452 | 444 | 426 | 438 (370 to 473) |
| lowest point of the year, mil. m³ | 4,946 | 4,483 | 4,140 | 3,560 | 3,813 (2,799 to 5,178) |
| rain reaching groundwater, mm a year | 109 | 99 | 84 | 67 | 97 (62 to 152) |
| evaporation, mm a year | 517 | 535 | 540 | 515 | 555 (532 to 655) |
| small streams (orders 1 and 2): dry days a year | 77 | 89 | 100 | 125 | 106 (55 to 156) |
|   order 1 | 104 | 119 | 133 | 162 | 139 (75 to 194) |
|   order 2 | 25 | 34 | 40 | 56 | 45 (17 to 85) |
| small streams dry more than 90 days a year, km | 8,652 | 9,831 | 10,864 | 13,089 | 11,925 (6,457 to 16,331) |

Today's reservoirs and water use throughout, except that reservoirs appear in the year
they were built. The last column is the median and range of six climate-model runs
(their own 1991-2020 gives 83 dry days and 6,951 mil. m³; the observed climate gives 89
and 6,759).

* In 2011-2025 the basin held 627 mil. m³ less than in 1961-1990 (9 %):
  490 less in soils, 305 less in groundwater, 168 more in reservoirs built since.
* Small streams were dry 100 days a year instead of 77. Small streams run on groundwater, and
  the rain reaching it fell from 109 to 84 mm a year, because evaporation rose by
  23 mm and rain fell by 11 mm.
* For 2041-2070, with today's system, the six climate models give 6,276 mil. m³ and 106
  dry days in the median, about where the basin stands now. The range is wide: 55 days in
  the one run with a third more rain, 156 in the driest. Five of the six stay above the 77
  days of 1961-1990. The models expect more rain than the last fifteen years brought
  (section 5), so the median is on the hopeful side.

### What each measure does for the two goals

Change against today's system. Observed climate 2011-2025; the columns "2041-2070" give the
lowest and highest result of six climate-model runs. For dry days, minus is better.

| measure | water held, mil. m³ | of it: soil / groundwater / reservoirs / ponds | share of the loss put back | 2041-2070 | small streams, dry days a year | share of the extra dry days taken back | 2041-2070 |
|---|---|---|---|---|---|---|---|
| reservoirs on all 28 protected sites (612 mil. m³) | +391 | 0 / 0 / +391 / 0 | +62 % | +221 to +468 | 0 | 0 % | 0 to 0 |
| six new reservoirs (71 mil. m³) | +51 | 0 / 0 / +51 / 0 | +8 % | +35 to +57 | 0 | 0 % | 0 to 0 |
| Nové Mlýny +35 cm | +8 | 0 / 0 / +8 / 0 | +1 % | +6 to +8 | 0 | 0 % | 0 to 0 |
| water-saving operating rules | +18 | 0 / 0 / +18 / 0 | +3 % | +11 to +23 | 0 | 0 % | 0 to 0 |
| winter high flows into alluvial aquifers | +4 | 0 / 0 / +4 / 0 | +1 % | +3 to +12 | 0 | 0 % | 0 to 0 |
| Danube -> Dyje transfer, 4 m³/s | -1 | 0 / 0 / -1 / 0 | 0 % | -1 to 0 | 0 | 0 % | 0 to 0 |
| water use -20 % | +3 | 0 / 0 / +3 / 0 | 0 % | +1 to +6 | 0 | 0 % | 0 to 0 |
| soil care (+15 % water held for plants) | +225 | +263 / -36 / -2 / 0 | +36 % | +173 to +252 | +2.4 | -10 % | +0.9 to +2.8 |
| ponds and wetlands on 1 % of farmland | +122 | -16 / -5 / 0 / +143 | +19 % | +119 to +126 | +0.3 | -1 % | +0.2 to +0.3 |
| mixed forest on the beetle clearings | +43 | +24 / +17 / +3 / 0 | +7 % | +41 to +45 | -1.8 | +8 % | -1.8 to -1.3 |
| drains closed on half of the drained cropland | +13 | +6 / +7 / 0 / 0 | +2 % | +7 to +26 | -0.3 | +1 % | -0.4 to -0.2 |
| 10 % of cropland to grass and forest | -41 | -40 / 0 / 0 / 0 | -6 % | -44 to -39 | +0.1 | 0 % | +0.1 to +0.2 |
| half of the rapeseed replaced by clover and alfalfa | -52 | -28 / -22 / -2 / 0 | -8 % | -39 to -26 | +1.7 | -7 % | +0.8 to +1.1 |
| crop mix of 1989 with today's yields | -76 | -44 / -30 / -2 / 0 | -12 % | -59 to -34 | +2.4 | -10 % | +0.8 to +1.7 |
| everything combined except the 28 sites, the crop and forest changes | +380 | +184 / -32 / +85 / +143 | +61 % | +309 to +427 | +2.3 | -10 % | +0.8 to +2.8 |
| *stress:* irrigation +40 mil. m³ a year | -1 | 0 / 0 / -1 / 0 | 0 % | -3 to 0 | 0 | 0 % | 0 to 0 |
| *stress:* Dukovany +60 % | -4 | 0 / 0 / -4 / 0 | -1 % | -11 to -2 | 0 | 0 % | 0 to 0 |

Ponds are counted at an assumed mean depth of 1 m (143 km² of new ponds and wetlands);
the model itself holds only their detention.

What the runs say:

* **No tested measure brings the small streams back.** The best single one takes back
  8 % of the 23 extra dry days.
* **Reservoirs hold the most water and reach no small stream.** All 28 protected sites
  would hold 391 mil. m³ (62 % of the loss), the six planned ones 51. They
  stand on streams of order 3 and above. Below them low flow rises several-fold (next
  subsection); above them nothing changes.
* **Soil care holds water where crops use it.** Soils hold 263 mil. m³ more. That water
  evaporates through the crop (+3.1 mm a year), groundwater gets 2.1 mm less, and small
  streams are dry 2.4 days longer. For the field that is the aim. For the brook it is a
  loss.
* **Mixed forest and closed drains serve both goals.** Mixed stands on the beetle
  clearings: +43 mil. m³ and 1.8 fewer dry days. Drains closed on half the drained
  cropland: +13 mil. m³ and 0.3 days. Both send more water to groundwater (+1.3 and
  +0.4 mm a year).
* **Ponds hold water and evaporate it.** Counted at 1 m depth they hold 143 mil. m³. Open
  water evaporates more than a field, so soils and groundwater around them lose
  21 mil. m³ and small streams get 0.3 days drier.
* **Crop changes and more grass and forest lower both.** Clover, alfalfa, grass and trees
  stay green all summer and draw the soil down: 41 to 76 mil. m³ less, and up to
  2.4 more dry days.
* **Transfers and savings do neither.** Danube water and lower demand pass down the large
  rivers. They are tools for the Dyje and the Morava, not for retention.
* **Everything combined** holds 380 mil. m³ more (61 % of the loss) and leaves small streams
  2.3 days drier, because soil care outweighs the rest.
* **Under the six future climates** every effect keeps its sign. Reservoirs fill less in
  the dry runs (the 28 sites hold 221 to 468 mil. m³). The crop changes and soil care
  cost small streams about half as many days as under 2011-2025.

**What it would take.** To bring the small streams back under today's climate, about
25 mm more of the year's rain would have to reach groundwater. The tested measures move
that by -2.1 to +1.3 mm. The list was drawn up for river flow. It holds nothing aimed at
headwater streams themselves.

**Limits that matter for these two goals.**

* Soil care is modelled as 15 % more water held for plants and nothing else. In the field
  it also lets storm rain soak in instead of running off. With that, the result for
  streams could turn positive. The sign of this one result rests on the assumption.
* Restored channels, small check dams, beaver wetlands and infiltration strips are not in
  the model. The reach model has no storage in the channel or the valley floor.
* Dry days of a single brook are indicative (section 4). Differences between runs are
  firmer than the levels.
* A reach inside a catchment unit does not feel wells or intakes in that unit, only those
  upstream of the unit.

Tables: `goals_reference.csv`, `goals_measures.csv`, `goals_measures_runs.csv`. Code:
`voda/model/goals.py`.

### What it would take: levers, a learned stand-in and an optimiser

> **Corrected on 23 December 2026.** In the first runs of this subsection the water held back by retention and
> soak-aways entered the ground without regard to how fast the rock can take it (the daily percolation limit of
> the model). That was a mistake in the set-up, and the results were too favourable: the full programme for
> streams showed 94 % of both gaps. All runs were made again with the limit and the search was repeated; the
> numbers below are the new ones. The old runs are in `data/results/levers/before_limit/`.

The list above has fixed sizes and was drawn up for river flow. Here every measure becomes a
lever that can be set anywhere between today and a technical maximum, two mechanisms the
list lacked are added, and an optimiser searches for the settings that serve the two goals
best.

**A fairer count for goal 2.** The dry-day count used above takes any water in the channel
as flow, also the pulse after a shower and the runoff of a sealed yard. Soaking that runoff
into the ground then looked like drying. From here on a small stream counts as flowing only
when groundwater feeds it (`dry_base` in `voda/model/reachflow.py`). By this count small
streams were without flow 86 days a year in 1961-1990 and 118 in 2011-2025: the gap is
31 days. (By the earlier count: 77 and 100.) Gap 1 is the 627 mil. m³ of
stored water.

**The levers** (`voda/model/levers.py`; ranges and assumptions in METHODS, section 8):
closing drains; turning conifer stands into broadleaved or mixed ones; small retention that
takes storm runoff and lets it soak into the ground, set separately for the five rock
groups; soaking the runoff of sealed surfaces into the ground; soil care; the share of
perennial fodder and of spring cereals on arable land; arable land to grass or to forest;
ponds and wetlands. Fourteen levers in all. Reservoirs are left out: they add to stored
water as shown above and reach no small stream.

**The method.** A designed sample of 122 lever settings was run with the model, and a
learned stand-in was fitted to the runs (a linear model plus a Gaussian process, one per
output). On runs it had not seen it gives the days without flow to within
0.5 days and stored water to within 8 mil. m³ (R² 0.993 and 0.999). The optimiser
searched on the stand-in; each optimum it found was then run with the model and added to
the training set, in two rounds and a last check (39 more runs). At its final optima the stand-in was off by
0.2 days on average. Where another run inside the same bounds scored better than the stand-in's optimum,
that run is reported. All numbers below are model runs, not stand-in values.

**Each lever alone, at the end of its range** (observed climate 2011-2025):

| lever at the end of its range | water held, mil. m³ | share of gap 1 | days without groundwater-fed flow | share of gap 2 | low flow at the outlet, m³/s |
|---|---|---|---|---|---|
| all conifer stands to broadleaved or mixed (6,276 km²) | +180 | +29 % | -8.8 | +28 % | +1.8 |
| retention in the flysch, 6 mm (37 mil. m³) | +45 | +7 % | -5.7 | +18 % | +0.7 |
| all runoff of sealed surfaces soaked into the ground (149 km² sealed) | +41 | +7 % | -4.8 | +15 % | 0 |
| spring cereals 40 % of arable land (today 12 %) | +93 | +15 % | -4.1 | +13 % | +0.3 |
| perennial fodder 3 % of arable land (today 12 %) | +59 | +9 % | -2.5 | +8 % | +0.2 |
| retention in crystalline rock, 6 mm (55 mil. m³) | +30 | +5 % | -1.7 | +6 % | +0.2 |
| retention in the Neogene basins, 6 mm (40 mil. m³) | +20 | +3 % | -1.4 | +4 % | 0 |
| all drains closed (1,806 km²) | +26 | +4 % | -0.9 | +3 % | +0.1 |
| 20 % of arable land to forest (2,015 km²) | +4 | +1 % | -0.7 | +2 % | 0 |
| retention in Cretaceous and Permian rock, 6 mm (8 mil. m³) | +11 | +2 % | -0.4 | +1 % | +0.1 |
| retention in the Culm, 6 mm (13 mil. m³) | +3 | +1 % | -0.3 | +1 % | 0 |
| spring cereals 5 % of arable land (today 12 %) | -22 | -4 % | +1.0 | -3 % | -0.1 |
| ponds and wetlands on 3 % of farmland (430 km²) | +366 | +58 % | +1.1 | -3 % | -0.1 |
| 30 % of arable land to grass (3,023 km²) | -250 | -40 % | +1.4 | -4 % | -0.1 |
| soil care: 20 % more water held for plants on arable land | +302 | +48 % | +3.7 | -12 % | -0.2 |
| perennial fodder 30 % of arable land (today 12 %) | -112 | -18 % | +4.7 | -15 % | -0.3 |

**Portfolios found by the optimiser.** "Half of everything" lets every lever go half of the
way to the end of its range.

| portfolio | water held: share of gap 1 | small streams: share of gap 2 | days without groundwater-fed flow | low flow at the outlet | mean flow at the outlet |
|---|---|---|---|---|---|
| everything for the streams | 80 % | 89 % | 90 | +19 % | +10 % |
| everything for stored water | 184 % | 73 % | 95 | +15 % | +5 % |
| half of everything, for the streams | 44 % | 54 % | 101 | +10 % | +4 % |
| half of everything, for both goals | 95 % | 46 % | 103 | +8 % | +2 % |
| no change of crops or land use, full | 53 % | 66 % | 97 | +14 % | +5 % |
| no change of crops or land use, half | 31 % | 43 % | 104 | +8 % | +2 % |
| 25 mil. m³ of retention where it works best | 7 % | 16 % | 113 | +2 % | 0 % |

What the search says:

* **No setting reaches both goals, and none brings the streams all the way back.** With all levers that help
  streams at the end of their range, 89 % of the small-stream gap and 80 % of the stored-water gap close. Half
  of everything gives 54 % and 44 %; a quarter gives 34 % and 25 %.
* **The optimum is not subtle.** Every lever that helps goes to its limit; no clever mix
  beats that. What the search adds is the order: forest conversion first (28 % of
  gap 2 alone), then retention in the flysch (18 %), soaking away the runoff of sealed
  surfaces (15 %), more spring cereals (13 %) and less perennial fodder (8 %).
* **Where retention is built decides what it does.** In the flysch of the east the rock
  lets little water through, most rain runs off fast, and holding it back helps most:
  6 mm there (37 mil. m³) takes back 5.7 days. The same depth on crystalline rock
  (55 mil. m³) takes back 1.7. Asked to place 25 mil. m³, the optimiser puts
  15 in the flysch and 10 on crystalline rock and closes 16 % of gap 2;
  100 mil. m³ closes 30 %.
* **The rock limit costs the flysch most.** Its rock takes about 0.5 mm a day, so held-back water waits, partly
  evaporates and leaves less room for the next storm. Before the correction the same 37 mil. m³ seemed to take back 6.8 days
  and to add 112 mil. m³ of stored water; now it adds 45.
* **Without touching crops or land use** (drains, forest, retention, sealed surfaces only)
  the full programme closes 66 % of gap 2 and 53 % of gap 1; half of it 43 % and
  31 %.
* **Two levers serve one goal and hurt the other.** Soil care and ponds add the most stored
  water (+302 and +366 mil. m³) and cost small streams 3.7 and 1.1 days. The
  portfolio for stored water reaches 184 % of gap 1 and 73 % of gap 2; the one for
  streams 80 % and 89 %.
* **The large rivers gain too.** Low flow at the outlet rises by 19 % with the full
  programme for streams and mean flow by 10 %, because less water evaporates.
* **Turning arable land to grass does not help** either goal in the model, and turning it to
  forest helps streams only slightly.

**Under the six climate models, 2041-2070** (median and range; the measures start in 2031):

| portfolio | days without groundwater-fed flow, 2041-2070 | change against today's system in the same climate | water held, mil. m³ |
|---|---|---|---|
| today's system | 124 (65 to 182) | | 6,276 (5,036 to 7,634) |
| everything for the streams | 99 (44 to 155) | -25 (-27 to -21) days | +474 (+393 to +631) |
| everything for stored water | 103 (46 to 161) | -21 (-22 to -19) days | +1,130 (+1,021 to +1,319) |
| half of everything, for the streams | 109 (52 to 166) | -15 (-17 to -13) days | +258 (+211 to +349) |
| half of everything, for both goals | 111 (53 to 168) | -13 (-14 to -12) days | +582 (+519 to +688) |
| no change of crops or land use, full | 105 (48 to 161) | -19 (-21 to -16) days | +333 (+279 to +443) |
| no change of crops or land use, half | 111 (54 to 168) | -12 (-13 to -10) days | +192 (+158 to +260) |
| 25 mil. m³ of retention where it works best | 119 (61 to 177) | -4 (-5 to -4) days | +39 (+30 to +53) |

The gains hold in every run. Against 1961-1990 (86 days) the outcome still depends
mostly on which climate arrives.

**If the retention features work differently than assumed.** Share of gap 2 closed when
they meet a quarter or three quarters of the fast runoff instead of half, or soak away in
30 or 3 days instead of 10:

| portfolio | as assumed (half met, 10 days) | a quarter met | three quarters met | 30 days to soak | 3 days to soak |
|---|---|---|---|---|---|
| everything for the streams | 89 % | 84 % | 93 % | 87 % | 89 % |
| everything for stored water | 73 % | 67 % | 76 % | 70 % | 72 % |
| half of everything, for the streams | 54 % | 48 % | 59 % | 51 % | 55 % |
| half of everything, for both goals | 46 % | 40 % | 50 % | 43 % | 46 % |
| no change of crops or land use, full | 66 % | 61 % | 70 % | 64 % | 66 % |
| no change of crops or land use, half | 43 % | 37 % | 47 % | 40 % | 43 % |
| 25 mil. m³ of retention where it works best | 16 % | 11 % | 19 % | 13 % | 17 % |

**Read this with care.**

* The size of the programme is the finding. The full version means 6,276 km² of conifer
  forest converted (a matter of decades), 152 mil. m³ of small retention (about 305 km² of
  basins and wet valley floors at half a metre), 149 km² of sealed ground disconnected from
  the sewers, all 1,806 km² of drained fields with closed drains, and spring cereals on
  40 % of the arable land. No costs are in the model, so "best" means most effect, not best
  value.
* The forest lever rests on one assumption: a broadleaved or mixed stand evaporates 12 %
  less than conifers. The retention lever rests on three (above). Both are the largest
  levers.
* The crop result runs against soil protection. Perennial fodder uses water all summer and
  spring cereals leave stubble from July, so the model favours the second. It does not see
  erosion, crusting or the better infiltration under permanent cover.
* Soil care is still only "more water held for plants" (see the limits above).
* The count of flowing streams comes from a simple rule for how the network shrinks as
  groundwater falls. It was not checked against field surveys of dry streams.

Tables: `levers_effects.csv`, `levers_portfolios.csv`, `levers_runs.csv` (all 161 runs),
`levers_surrogate_fit.csv`, `levers_reference.csv`. Code: `voda/model/levers.py`,
`voda/model/leveropt.py`.

### A healthy basin: what is wrong, what helps, what it costs

*Written 25 December 2026. It replaces the earlier section "Back to the 1960s: what is feasible". Its numbers were wrong in three ways: dry days ignored all pumping while
the plans were credited with saved pumping; pools were given the runoff of land that does not drain to them; and 5.4 billion CZK for 306 catchments paid for the digging only.
Earlier sections still give the count without pumping (117.5 days today, 70.5 in 1961-1970, 100 and 77 in the older tables); the corrected counts are 120.3 and 71.9.
How it was done: [METHODS.md](METHODS.md), section 8, "A healthy basin".*

A healthy basin needs water, purity, room for its rivers, soil that stays and the life that belongs there. The official assessment finds 33 of 279 water
bodies in good ecological state. 218 of the 279 need at least three different repairs at once, so no single measure can do it.

**Measured, without any model: the ten lowest days of a year have become 37.** At 75 gauges without large dams above them, the flow undercut on ten days a year in 1961-1990
was undercut on 37 days a year in 2011-2025 (middle half 27-50); it at least doubled at 69 of them. 12 gauges ran dry at least once in the old
30 years, 16 in the new 15. (`voda/health/lowdays.py`)

**The model finds dry regions, not single dry streams.** 150 places in the basin where a stream was seen to stop flowing in 2000-2023 were read off a published map
(EKOSVÝST 2026): of the 140 in catchments that can be ranked 47 % lie in the driest quarter of small-stream length in the model, 13 % in the wettest (AUC 0.66). That score comes from places on larger streams in dry regions: of the 44 places on small streams (order 1-2) only 10 lie in the driest quarter, no better than chance (AUC 0.48, 0.40-0.54; the sample is small and the points are off by about half a kilometre). A second test is much larger. The state map marks 13 % of 17,000 km of small streams (22,961 pieces, order 1-2) as intermittent; the model never saw that mark. It has more dry days on the intermittent one in 70 of 100 pairs (AUC 0.70, 0.68-0.71, whole catchments redrawn), against 56 by stream size alone, and 66 to 79 among streams of the same size. Of the streams with under 60 dry days in the model the map draws 5 % as intermittent, with 60-120 days 9 %, 120-200 days 15 %, over 200 days 25 %. Inside one catchment it knows no more than stream size (0.72 both). The map is a judgement of map makers, not a measurement (`drysites.py statemap`). So the model is a fair guide to catchments and a weak one to a single stream; nobody has measured where small streams dry here, so the loggers below come first. On streams with 3-300 km² of catchment, however, the model lets only
6 % of the places seen dry fall dry, and among streams of the same size it does hardly better than chance (AUC 0.55, 0.42-0.68). The real loss there is larger than stated here. We looked for what those
102 larger dry places share with each other and not with other streams of their size: not ponds above them (10 against 12 % have one within 1 km), not gravel beds, wells only weakly. They lie lower (383 against 449 m), among more fields
(46 against 38 % arable) and have fewer trees on the banks (31 against 39 %). With height, soil and fields held equal, 24 points more trees go with odds of being seen dry of 0.74 (0.59-0.92). A link, not a proof, but the second sign
that bank trees do not dry streams out. (`voda/health/drysites.py`, `data/health/drying`)

**The level of drying is uncertain, the change is firmer.** Two outside marks point in opposite directions. The state map 1:10,000 draws 13 % of the small streams as intermittent, while in the model 69 % are without groundwater flow for over 30 days a year
(39-82 % under twelve rules of drying). But the European project DRYvER, whose model of the Velička was trained on field observations, has about two thirds of that river network dry in the worst event (Mimeau et al. 2025, read as a search extract); ours has 54 % on its worst day
(31-61 %). So the map probably undercounts and our level is of the right order. (`rules_map.csv`, `data/health/drying/velicka.csv`)

**Why the streams dry.** Today's land and wells under the weather of the 1960s give 73.3 dry days, the 1960s themselves 71.9: 47 of the 48 extra days are weather, the evaporative demand more than
the rain (today with the rain of the 1960s 102, with their evaporation 88). Pumping costs 5.6 days a year, 3.8 in the 1960s, though the pumped volume is alike (use before 1980 is assumed). The share of the land looks smaller than it is: the model does not hold soil compaction or headwater channels straightened since, and the run of the 1960s already has the 161,000 ha of drains laid later.

**What one more day of flow costs** (first third of each measure, usual price, CZK a year per km of small stream and dry day won): spring barley 0, water let out of ponds 1,600, repeated thinning 12,000,
small pools in valley floors 15,000, hedges 16,000, forest roads 21,000, then soil care, sealed ground, drains and saved groundwater at 30,000-40,000 and mixed forest at 56,000. Reshaping
streams costs dry days, because the wet strip drinks. (`prices.csv`)

**The plan.**

| step | amount | mil. CZK a year |
|---|---|---|
| repeated thinning, forest roads and ditches that no longer drain, conifers to mixed | 102,400 ha thinned, 107,200 ha of forest with roads treated, 2,840 ha converted | 210 |
| hedges; spring barley for winter wheat | 24,000 ha sheltered; 66,000 ha | 37 |
| small pools in valley floors; rain from sealed ground into the soil | 3.85 mil. m³; 0.5 km² | 242 |
| winter river water into gravel plains; trickle from 263 ponds; less pumping | 48.8 mil. m³ a year; 0.7 l/s each; 1.9 mil. m³ a year | 320 |
| phosphorus dosing at works in places under 20,000 people | 1.51 mil. people | 315 |
| soil care on every field over 9 t/ha a year; grassed banks across the slope; 30 % of drains held back | 343,900 ha; 620 km; 34,300 ha | 916 |
| streams reshaped, pipes opened, eleven weirs passable, flood plain opened | 2,300 km; 42 km; +297 km joined to the Danube (218-431 km in all); 5,000 ha | 529 |
| trees on bare banks | 2,610 km, both sides | 92 |
| **sum of usual prices** | | **2,660** |

The simple sums of low and high prices are 710 and 6,730; with independent errors the sum lies between 2,410 and 4,460 (5-95 %), so the sum of usual prices is near the lower end.
Investment 23.1 billion (23-35); the yearly cost already contains it. Quantities cover the whole basin, abroad too.

Where: 197 catchments (*focus*, 2,173 km of small streams, 336 mil. a year) get what brings them back to 1961-1970; 1,539 others (236 mil.) get what keeps most life in their streams for the money. Soil care goes to the worst fields wherever they are.
The focus catchments are those that lost least (16 days on average, the basin 48) and hold 9 % of the small streams.

**The choice of the 1,539 catchments was tested on rules it had not seen.** How fast a small stream shortens as groundwater falls has not been measured here; the model takes a rule from studies elsewhere. An independent check in this work
showed that the first plan, tuned to one such rule and to the line of 30 dry days, lost most of its lead under other rules. The choice now counts the share of kinds of animals a stream keeps (no sharp line) on the mean of six rules. On six further rules, for the same 236 mil. a year:

| choice | living km won, mean (range) | catchments |
|---|---|---|
| six rules, share of kinds kept (**used**) | 181 (152-222) | 1,539 |
| cheapest dry days | 171 (138-196) | 1,974 |
| one rule, share of kinds kept | 149 (117-203) | 984 |
| one rule, 30-day line (first plan) | 109 (85-172) | 467 |

564 mil. a year would win 297 km, 3.1 billion 667 km. (`voda/health/rules.py`, `living_choice.csv`, `living_curve.csv`)

**What it brings** (climate of 2011-2025; range: all effects weak to all strong).

| | 1960s | today | with the plan | weak to strong |
|---|---|---|---|---|
| dry days a year, all small streams | 71.9 | 120.3 | 115.7 | 119.7 - 112.1 |
| dry days, focus catchments | 66.3 | 82.4 | 67.4 | 76.0 - 60.4 |
| living small streams (dry 30 days or less), km; with pond releases | 10,989 | 7,398 | 7,838 | 7,508 - 8,219 |
| area over the legal phosphorus limit, 0.15 mg/l (expected share) | | 50.9 % | 41.0 % | 46.8 - 36.0 % |
| area over the stricter phosphorus limit for good state, 0.045-0.07 mg/l by stream type | | 88.5 % | 83.8 % | 87.3 - 80.6 % |
| area over the nitrate limit | | 27.0 % | 21.7 % | 23.9 - 20.2 % |
| soil lost from arable land | | 100 % | 49 % | 70 - 36 % |
| usual yearly flood peak at the mouth, m³/s | | 412 | 409 | no change |

* **The basin as a whole does not return to the 1960s.** All measures at their technical end would leave about 94 dry days. The plan brings part of the streams back and keeps
  440 km more alive.
* **Living kilometres depend on the rule of drying.** The table uses the main rule. Under twelve rules the whole plan wins 248-418 km of living streams (ponds not counted), and at least 90 % of the loss is undone on 1,300-2,170 km of the focus streams.
  That living streams were lost since the 1960s holds under every rule: 3,000-5,100 km. So the kilometres are good for comparing plans and too soft for a legal target. (`rules_check.csv`, `rules_check_held.csv`)
* **Four versions of the model agree on the gain, not on the full return.** The focus catchments win 13-15 days in all four. At least 90 % of the loss is undone on 2,173 km in the main version,
  1,754, 594 and 749 km in the others.
* **Future climates.** In six climate-model runs for 2041-2070 dry days are 66-185 without the plan; it wins 3.2-4.7 days and 62-342 km of living streams.
  Where the climate takes much, the plan slows the loss and does not stop it. The full return holds only in a climate like today's: in five of the six runs 0-548 km of the focus streams are back at the mark of the 1960s, in the sixth 2,172, but there most of it (1,558 km) comes back without the plan, as does up to 300 km in the others.
* **Reshaped streams and trees must be placed with care.** Both drink. Mean over today's climate, six futures and six rules of drying: spread evenly, reshaping 2,300 km would cost 241 km of living streams, placed where streams still flow well 95 km (at worst 170); the first 1,000 km cost only 13 km, so the work should begin there. Trees on every bare bank would cost 107 km; on
  2,610 of 5,860 km they cost 6 km (at worst 22). Whether trees really drink more than reeds and grass is open: in 16 Czech streams shaded ones dried 40 days a year, bare ones 82 (not significant), and had 18 % more kinds of animals.
* **Soil care may pay for itself, but not to the one who pays.** It keeps 4.3 mil. t of soil a year on the fields. With the ministry's value of topsoil (201 CZK/t) that is 875 mil. CZK a year (510-1,102) against a cost of 882 (25-2,760); with the repairs down the slope (655 CZK/t) 3,720.
* **On long steep fields soil care alone breaks the erosion limit.** With care that stops 70 % of the loss, 29,400 ha of Czech fields (4 % of the arable land, 16 % of the loss) still lose more than 9 t/ha. 620 km of grassed banks across the slope bring
  all but 200 ha under it for 36 mil. CZK a year. If care stops only 38 %, that takes 3,700 km of banks and 28,000 ha of meadow. Meadow helps the soil, not the streams: 10 % of all arable land turned to grass adds half a dry day in the model. Banks were tested on soil loss only, not in the water model.
* **Less phosphorus in sewage has worked here before.** Between 2002-2004 and 2007-2008 sewage works cut their phosphorus from 400 to 226 t a year and the concentration fell at 54 of 58 river sites, by a median 32 %; the model, never fitted to this, gives 18 %. Even with every works at 0.3 mg/l and every home connected,
  about a third of the area would stay over the limit; the rest comes from fields and from low flow. That fall came from large works, so for small ones it is a sign and not a proof. Today works under 2,000 people have no phosphorus limit, those up to 10,000 a mean of 3 mg/l
  (decree 401/2015, read in the [VÚV overview of April 2026](https://heis.vuv.cz/data/webmap/datovesady/projekty/supho/docaktuality/20260414_konference/Sec_2026_Reporting.pdf)).
* **Soot.** 131 of 279 water bodies fail on compounds from burning (PAH), 77 on no other poison. The share rises from 36 % where few homes burn coal and wood to 72 % where most do (own test with the census of 2021; a link, not a proof). Home heating is not in the costs.
* **The official draft plan 2027-2033** puts 77 % of its 59 billion CZK (whole Czech Danube basin) into sewage, 20 % into one reservoir and 3 % into rivers and fish passes, sets a lower goal for 231 of the 279 bodies and names measures on farmland without money. It is open for comments until 28 February 2027: to pdp2027@pmo.cz for the plans of the Morava and Dyje sub-basins, to pp@mze.gov.cz for the national plan for the Danube basin, with the exact name of the plan and the name and address of the sender
  ([notice of the ministry](https://mze.gov.cz/public/portal/mze/-a100434---ZAbDCtxj/oznameni-o-zverejneni-planu-povodi-a-planu-pro-zvladani-povodnovych-rizik)).

**Where to begin.** Six groups of neighbouring valleys hold 53 % of the focus streams: Olšava-Velička, Vsetínská Bečva-Senice, Rožnovská Bečva-Bystřice, Svratka-Nedvědička, Rožnovská Bečva-Zašovský potok, Březná-Sázavský potok (`start_valleys.csv`).
**The first four years** (`voda/health/firstyears.py`, `first_years.csv`). Measuring in 2027-2028 and first works in 2029-2030 need about 2.2 billion CZK, mostly to build once: 1,983 mil. for the six groups of valleys (1,325 of it small pools), 57 for the six lowest weirs and the two ramps (102 to about 213 km joined to the Danube), 65 for dosing at the first 180 places, 40 for the first 5 km of opened pipes and 16 for measuring. The prices of measuring are our own guesses (a level logger 15,000 CZK by retail lists, a visit 1,500, a phosphorus sample 1,000). For comparison, the European programme for climate and nature (OPŽP 1.3) holds 5.4 billion for the whole country and its period, and the national one (NPŽP) opened a call of 3 billion in October 2025.

**A smaller first step** (`voda/health/cheaper.py`, `cheaper.csv`; six groups, each target solved and run in the model).

| share of the lost days won back | days a year won | living streams gained, km | mil. CZK a year | to build, mil. CZK | without pools: share reached, mil. CZK a year |
|---|---|---|---|---|---|
| 90 % | 15.0 | 67 | 171 | 1,940 | 76 %, 290 |
| 80 % | 13.3 | 62 | 136 | 1,560 | 71 %, 256 |
| 70 % | 11.6 | 54 | 110 | 1,300 | 66 %, 211 |
| 60 % | 10.0 | 46 | 88 | 1,050 | 59 %, 161 |
| 50 % | 8.3 | 35 | 68 | 810 | 50 %, 112 |
| 35 % | 5.8 | 19 | 42 | 480 | 35 %, 56 |

The last fifth is the dear part. A start aimed at 70 % saves a third of the money to build and keeps about four fifths of the gain; the rest can follow once the loggers confirm the effect. The test gets weaker with it: 240 loggers would give a wrong verdict in about 12 cases of 100 instead of 7. Pools cannot be left out.

**The full return depends on how fast small pools soak** (`voda/health/weakest.py`, `soaking.py`). Each measure in turn was let work only as well as the weakest studies say. Share of the lost days won back in the six groups (usual 90 %): thinning 80 %, forest roads 83 %, hedges, soil care, mixed forest, streams and drains 88 % or more, pools 71 %; without pools and with nothing in their place 45 %.
The model lets a pool, 0.5 m deep, lose a tenth of its water a day into the ground (ASSUMED): 50 mm a day when full. A late search for measurements shows that this is above the range of ordinary ponds: 1-10 mm a day on clay loam in California, 5.1 mm on average for 55 small ponds in Alabama and 1.0 mm in North Dakota and Minnesota (second-hand), 0.7-48 mm in an Indian percolation tank. Grassed swales soak 10-30 mm an hour (one Malaysian study).

| water lost into the ground by a full pool | days won, focus | share of the loss | km back to 90 % | km back to 75 % | living km (rule of the plan) | water measures, mil. CZK a year |
|---|---|---|---|---|---|---|
| 50 mm a day, plan as it is | 14.5 | 90 % | 2,173 | 2,173 | 7,751 | 572 |
| 10 mm a day, plan as it is | 12.0 | 74 % | 411 | 950 | 7,730 | 572 |
| 5 mm a day, plan as it is | 10.7 | 66 % | 346 | 674 | 7,702 | 572 |
| 2.5 mm a day, plan as it is | 9.7 | 60 % | 327 | 585 | 7,668 | 572 |
| 1.0 mm a day, plan as it is | 8.8 | 55 % | 325 | 516 | 7,652 | 572 |
| 10 mm a day, measures chosen anew | 14.2 | 88 % | 1,861 | 2,121 | 7,752 | 707 |
| 5 mm a day, measures chosen anew | 13.8 | 86 % | 1,697 | 1,985 | 7,735 | 769 |
| 50 mm a day, measures chosen for 5 mm | 16.5 | 103 % | 2,150 | 2,173 | 7,771 | 769 |

So 2,173 km is the upper end. It needs shallow hollows on permeable ground above the water table that fall dry after rain, not ponds with a muddy bed; the pools of this plan lie in valley floors, so the ground water there must be checked place by place. With ordinary ponds the plan as it is returns about 350 km, and one chosen anew 1,700 km for 200 mil. CZK a year more. The gain in living streams and the basin average hardly change (3.9 or 3.1 days). All other tables of this section use 50 mm. The version chosen for slow pools is the safe one (`plan_slow_pools.csv`, by catchment): 1,700 km return with slow pools and 2,150 km with fast ones. It digs nearly the same pools (119 instead of 131 mil. CZK a year) and adds more thinning, mixed forest, soil care, hedges and soak-away.
The first thing to measure is therefore the level in about thirty existing pools in dry weather. It costs under one million and decides about 200 mil. CZK a year.

**How the plan can be proved wrong** (`voda/health/loggers.py`, measured flows only). At 56 undammed gauges under 100 km² the difference in dry days between two neighbouring streams changes by 46 days (root mean square, 197 pairs under 30 km apart) from two years to the next three, although nobody did anything there. The plan wins 15 days in the six groups, 85 % of that in the first three years: 13 days. With ten loggers in one valley a verdict would be wrong in 38 of 100 cases, with 60 loggers judged together in 22, with 240 in 7. So: 240 loggers in pairs, two years before the work and three after, one verdict for all six groups together. `logger_sites.csv` proposes the 240 brooks with coordinates: 120 like pairs, usually 3.0 km apart, with a draw for which brook of a pair waits until 2033. The groups hold few suitable brooks (one of them only four, another gives 98 of the places), and every place has to be walked first. No place lies on a brook that the state map shows in a pipe (tested by position and by stream number), none lies off that map, and each is 50 m above the mouth.
Rule for stopping: where treated streams have not won half of the expected days on their neighbours by 2033, the plan is wrong and has to change. If effects are as weak as the lowest studies (40 % of the gain), this rule stops the plan in 62 of 100 cases. An earlier version of this report set a mark for each valley group with about ten loggers each; that would have been little better than a coin toss.
A logger day counts as dry when no water passes and it has not rained for three days. The gauges stand on larger streams (4 to 100 km²) than the loggers will; chance may be larger there.

**The streams answer fast** (`voda/health/speed.py`). The plan was switched on in nine different years (2011-2019), from the soil and groundwater of that year. In the six groups the first year brings 75 % of the full gain, the third 92 %, with hedges that take ten years to grow and mixed stands counted as not yet working (both ASSUMED). In the whole basin it is 55 % in the first year and 89 % in the third. The boreholes agree: the typical record follows the rain that reached the ground in the last four months (section 2).

**Work list.** `data/results/health/plan_by_catchment.csv` gives for each of the 2,918 catchments the measures and amounts, the cost, the dry days and living streams today and with the plan, and what to watch for (landslides, protected land, drinking water). Single catchments are indicative. Weirs, winter water and pond outlets are single works and not in its costs. `plan_places.geojson` holds every single site as a point for QGIS or a web map: 11 weirs, 2 ramps to test, 263 ponds, 88 pipes, 240 logger places. All are desk proposals.

**Weirs.** Eleven weirs, taken from the mouth upwards: the lowest on the Kyjovka, nine on the Morava from river km 74 (Lanžhot) up to Kroměříž-Strž, and one on its relief channel at Vnorovy. They raise the river length joined with the Danube in the Czech part from 102 to 399 km. The list was checked on 25 December 2026 against the state laser terrain model, which shows the water level (`voda/health/weirsteps.py`), and aerial photos of all 49 places. Of 280 weirs of the current map on rivers over 50 km², 93 % show a step of more than 0.5 m; places without a mapped weir show more than 0.3 m in 25 % of cases, mostly on small steep rivers. The findings: (1) Nine of the eleven weirs hold the water up, by 1.2 to 4.9 m, 23.5 m together. On the photos none of the nine has a visible side channel for fish; a narrow pass inside a weir would not show. The lowest Kyjovka weir holds nothing back, so today's 102 km may be up to 135. (2) **The current map lacks the lowest weir on the Morava** (river km 74.1, 48.648 N, 16.970 E). The laser saw hardly a step there on the day of the flight, the photo shows a fall over the whole width, and a talk of the nature agency in 2021 lists Lanžhot, km 74.11, as a priority barrier. So the laser can miss a low weir at high water. (3) Two mapped or measured steps are boulder ramps meant to let fish pass: Lanžhot (river km 79.5, 2.0 m, repaired in 2022; the map calls it a weir) and Kopčany (river km 92.8, 0.9 m, the rest of an inflatable weir that was taken down). An earlier version of this section counted both as barriers. Whether fish do pass should be measured first, because everything above depends on it: if the first stops them, the eleven weirs join only 140 km, if the second does, 154. Their 2.9 m stay in the costs for that case. (4) Of the 36 other weirs that only the older 1:50,000 map shows on these rivers, 32 could be measured: eight have a step, one of them the Kopčany ramp, three are gated outlets seen on the photos (Kyjovka 48.840 N, 17.091 E; Dlouhá řeka 48.992 N, 17.380 E; Syrovinka 48.935 N, 17.302 E). The three stay closed in the count. With all of the others closed 218 km are joined, with all open 431. The largest gains (km 98 with 50 km, Kroměříž-Strž with 81 km) come last, because a weir counts only when all below it are passable. The facts on the two ramps and the 2021 list come from search extracts, not from the documents. Not known: fish passes that no document names, weirs in Slovakia and Austria, small sills under trees. An error in the distance to the mouth (one reach too short at every confluence) was found and fixed on the way.

**Piped streams** (`voda/health/pipes.py`). 1,060 km of the small streams run underground on the state map 1:10,000 (Czech part). The model sees the water and not the pipe, so about 220 of the 7,398 km counted as living today are piped (22 of them short road culverts), and 240 of the 7,722 km with the plan. This correction applies to every figure of living kilometres in this report; the kilometres of the 1960s cannot be corrected, because no map of the pipes of that time is at hand. 159 km of pipes could not be assigned to a model stream and are left out. Of the 324 km the plan's water measures keep alive 20 km run in pipes; 3 of them are opened, so 17 km of the gain stay underground.
Opening pipes is a cheap way to living streams where the water is there already. From all runs over 50 m (968 km) we took those that nowhere come within about 110 m of a built cell (294 km), are at least 150 m long, and stay under 30 dry days with the plan under at least four of the six drying rules in use: 96 runs, 46 km. The state laser terrain model was then read along them and along 133 open brooks. 74 % of the open brooks and 8 of the 96 pipes have a channel over 0.3 m deep at more than half of the places; those eight (4 km) were dropped. On 80 random places looked at on aerial photos the test for houses let one of 40 built-up places through.
88 pipes with 42 km are left (20 km under fields, 16 under grass, 5 in woods). 37 km of them have water to live today, 40 with the plan and the main rule; 20-42 under the six rules that also chose them, 28-42 under six others, 13-42 in the six futures. At 8 mil. CZK per km they cost 12 mil. CZK a year (5-29), 340 mil. to build: 0.3 mil. a year per living km (0.1-0.7 by price; 0.9 in the driest future), against 1.3 for the water measures. The price is rough: Prague figures of 2009 brought to 2024. Older rural figures are lower (Czech handbook 2012: 1.5-3 mil. per km without taking the pipe out; Denmark about 1.5; search extracts).
What to expect: two streams in long culverts had 92 % fewer animals and half the kinds, so a pipe is not empty but close to it; two streams opened in Auckland gained 44 kinds and lost 11 without becoming like natural ones, and gained most where living water lay upstream (both read as search extracts, both urban; no rural before-and-after study was found). Pipes are often main drains: field drains must be led into the new bed, their nitrate still arrives, and the water is warmer until trees shade it. That opening leaves the dry days unchanged is ASSUMED. Povodí Moravy began in 2025 to replace failing pipes of the Řečický and Sádecký brooks near Řečice with open beds (press article, search extract). List with coordinates: `pipes_runs.csv`.
Sources: [culverts](https://agris.fao.org/search/en/records/65de1d9a0f3e94b9e5cab0cf), [Auckland](https://www.sciencedirect.com/science/article/abs/pii/S0925857415302998), [Czech handbook](https://mzp.gov.cz/system/files/2024-12/OAZK-OOV_Metodika_eliminace_odvodneni_prilohy-20121101.pdf), [Denmark](https://dce2.au.dk/pub/sr86.pdf), [Řečice](https://zpravy.kurzy.cz/864578-revitalizace-recickeho-a-sadeckeho-potoka-vrati-vodu-do-krajiny-a-posili-odolnost-uzemi/).

**Read with care.** Effects were mostly measured in other countries. "Dry" is a day without water from the ground, not a dry bed. If all effects are weak, the focus catchments win 6 days instead of 15 and the basin average hardly moves (120.3 to 119.7). Single catchments are indicative. Sources are in `data/health/*/README.md`; 48 of 68 rows of the example list and
27 rows of the evidence list were read as search extracts, not in full.

### Flow in the large rivers

Each measure was also run under the observed climate 1991-2020 and under six climate-model runs
chosen to span the ensemble from driest to wettest. The six are chosen again at each rerun;
this time one changed (NorESM2-LM on the middle path in place of BCC-CSM2-MR on the high
path, with about 26 % and 28 % less summer flow at the outlet in 2041-2070;
`data/results/measure_models.csv`), so the
future ranges below are close to, but not exactly, like for like with earlier versions. Sizes and rules are in
[METHODS.md](METHODS.md), section 8; several are assumptions, because design values or
operating rules are not public.

![low flow](fig/measures_q355.png)

Change of Q355 in m³/s, observed climate (baseline: Strážnice 8.7, Ladná 8.9, outlet 19.5):

| measure | Morava, Strážnice | Dyje, Ladná | outlet | mean flow at outlet |
|---|---|---|---|---|
| Danube -> Dyje transfer, 2 m³/s | 0 | +2.0 | +2.0 | +2.0 |
| Danube -> Dyje transfer, 4 m³/s | 0 | +4.0 | +4.0 | +4.0 |
| reservoirs on all 28 protected sites (612 mil. m³) | +4.2 | +2.1 | +5.0 | -0.03 |
| six new reservoirs (71 mil. m³) | 0 | +0.02 | +0.05 | 0 |
| Nové Mlýny +35 cm | 0 | +0.2 | +0.54 | 0 |
| water-saving operating rules | 0 | 0 | +0.1 | 0 |
| winter high flows into alluvial aquifers | +0.2 | 0 | +0.3 | -0.1 |
| water use -20 % | 0 | +0.02 | +0.1 | +0.4 |
| drains closed on half of the drained cropland | +0.05 | 0 | +0.02 | -0.5 |
| 10 % of cropland to grass and forest | 0 | 0 | 0 | -0.1 |
| ponds and wetlands on 1 % of farmland | 0 | 0 | 0 | -0.2 |
| soil care (+15 % water held for plants) | -0.08 | -0.4 | -0.08 | -2.9 |
| half of the rapeseed replaced by clover and alfalfa | -0.1 | -0.2 | -0.2 | -1.4 |
| crop mix of 1989 with today's yields | -0.2 | -0.3 | -0.2 | -1.7 |
| mixed forest on the beetle clearings (assumed 12 % less evaporation there) | +0.13 | 0 | +0.3 | +1.4 |
| everything combined except the 28 sites, the crop and forest changes (with the 4 m³/s transfer) | +0.2 | +4.3 | +5.0 | +1.0 |
| *stress:* irrigation +40 mil. m³ a year | 0 | -0.6 | -1.1 | -1.1 |
| *stress:* Dukovany +60 % | 0 | -0.35 | -0.15 | -0.6 |

Q355 at Ladná is set by the releases of Nové Mlýny and moves by a few tenths of a m³/s
between reruns; several measures changed there by 0.2-0.4 m³/s with the heavy-rain path
(for example Nové Mlýny +35 cm: +0.56 before, +0.2 now; six new reservoirs: +0.3 before,
+0.02 now). Read the small numbers in that column as uncertain.

![summer flow](fig/measures_summer.png)
![mean flow](fig/measures_mean.png)

What the runs say:

* **Transfers deliver what they bring.** The Danube water passes through Vranov and Nové
  Mlýny to the lower Dyje; nothing reaches the Morava above the confluence. In the six
  future climate runs 3.4-4.0 of the 4 m³/s show in Q355 at the outlet.
* **Storage works where it is and in proportion to its size.** The six new reservoirs lift
  low flow on their own streams several-fold (Vlára below Vlachovice 0.02 -> 0.30 m³/s,
  Svratka below Borovnice 0.20 -> 0.48) and the outlet by less than 1 %. All 28 protected
  sites together would raise the Morava's low flow by almost half; that is the ceiling of
  the storage option and no one proposes building all of them. Under future climates the
  gain holds (outlet +2.0 to +7.3 m³/s across the six runs).
* **More storage needs a matching rule.** Nové Mlýny +35 cm adds 0.2 m³/s at Ladná under
  the observed climate (0.5 at the outlet) and between 0 and 0.7 under the six future
  climates. The gain depends on the operating rule, and that rule is an assumption.
* **Water-saving rules change little** (low flow at the outlet +0.1 m³/s, summer flow
  -0.4). The big dams now follow rules fitted to their records, which already keep
  storage high; the measure only removes the autumn drawdown and starts saving earlier.
  Its benefit would be fewer reservoir failures in multi-year droughts, which Q355 does
  not show.
* **Landscape measures help the field, not the river.** Better soil keeps 3.5 mm more water
  a year for crops; that water evaporates, so runoff falls by 3.6 mm (-3 % at the outlet)
  and recharge by 2.4 mm. Closing drains raises recharge (+0.65 mm) and summer flow slightly.
  Converting cropland and adding ponds changes river flow by less than 1 %. These
  measures have other benefits the model does not count: yield stability, erosion, floods,
  water quality, local springs.
* **Less rapeseed does not give more water.** Sowing clover and alfalfa on half of the
  rapeseed area raises evaporation by 1.8 mm a year and lowers runoff by the same amount
  (mean flow at the outlet -1.4 %, low flow -0.2 m³/s). The crop mix of 1989 costs 2.2 mm.
  Perennial fodder is green and transpiring all summer; rapeseed and winter wheat are
  stubble from July. The case for a more varied rotation is soil, erosion and
  biodiversity, not river flow. (Literature crop coefficients; see section 2.)
* **Mixed forest on the beetle clearings adds water.** If the areas cleared since 2018
  (14 % of the forest) grow back as mixed and broadleaved stands instead of spruce, and
  such stands evaporate 12 % less over the year (assumed), evaporation falls by 1.9 mm a
  year and runoff rises by 1.9 mm (mean flow at the outlet +1.4 %, low flow +0.3 m³/s,
  recharge +1.4 mm). It is the only land measure here that raises mean flow. The size
  rests on the assumed 12 %.

![where landscape measures act](fig/measures_landscape_map.png)

* **Demand is small against the climate signal.** Saving 20 % everywhere adds 0.1 m³/s of
  low flow at the outlet; the model's Q355 there fell by about 4.4 m³/s between 1961-1990
  and 2011-2025. Dukovany's expansion takes 0.6 m³/s of mean flow; Dalešice covers it from
  storage, so low flow of the Jihlava at Ivančice falls by only 0.04 m³/s. In the worst of
  the six future runs the outlet loses 0.4 m³/s of low flow.
* **Irrigation growth is the main demand-side risk**: 40 mil. m³ a year more costs
  2.5 m³/s of summer flow on the lower Dyje and 1.1 m³/s of low flow at the outlet.

![under future climates](fig/measures_future.png)

The ranking is the same under the six future climates (table
`measures_future_q355.csv`). Differences between measures are more reliable than the
baseline itself, because the model's bias affects both sides of each comparison.

## 7. What to trust

| reliable | use with care | indicative only |
|---|---|---|
| mean flow and its year-to-year course above 100 km² | low flow on small catchments (factor of 2) | dry days of a particular brook; drying of streams over 3 km² (far too little in the model) |
| low flow on the large rivers since 1990 | size of change over decades (matched for 1961-1990 to 2011-2025, partly by errors that cancel; a step in 1991 not explained) | local groundwater levels |
| | flow in large summer floods (40-75 % of the measured volume when heavy rain falls on dry soil, with the heavy-rain path now in the model; less in the future runs, where rain is smoothed over zones of about 1000 km²) and from August to January since 2021 (10-30 % too high) | |
| ranking of measures; sums over many catchments | flow day by day below large dams (rules fitted to records; only Vranov's is documented) | effect of closing drains (many old drains no longer work) |
| direction of future change in summer and low flow | future mean flow (depends on precipitation, where models disagree and missed the last 15 years) | effect of a well field on one spring |

Estimated or missing, with the stand-in used (details in [DATA.md](DATA.md)): reservoir
operating manuals (rules fitted to measured outflow and storage, generic rule for 17
reservoirs), crop areas by region before 2000 (national trend), water use before 1980 (assumed rise), 1980-1997 (national course of each sector) and abroad (none), private wells (estimated from census counts),
streams abroad from OpenStreetMap (derived from terrain), Slovak gauges (none), per-user
abstraction register (named users above 0.5 mil. m³ a year, rest spread). The groundwater
model in MODFLOW 6 runs for the whole basin with rock properties from textbook ranges
(`voda.model.aquifer`); measured transmissivities and storage were not available.

## 8. What would improve it most

1. **A second radiation record before 1984.** Radiation for 1961-1983 rests on Hradec
   Králové alone. Records from Austria, Slovakia or Poland for the same years would
   test it.
2. **The operating manuals** of Dalešice, Vír, Nové Mlýny, Brno and the water-supply
   reservoirs, by a request to Povodí Moravy under act 106/1999 Sb. They would replace
   fitted rules by written ones and make the storage measures concrete. Also: crop areas
   by district from the Czech Statistical Office for the regional crop history.
3. **A second calibration round with regions**: the model is 5-7 % short of water west of
   Brno and about 17 % over in the east, which one parameter set for the whole basin cannot
   fix. This is also behind the low flow that is too low below Dalešice.
4. **Observations of drying streams.** A first test against 150 places seen without flow (EKOSVÝST map) is in section 6: the model finds dry regions
   (AUC 0.66), not single dry small streams, and misses drying on streams over 3 km². Water-level loggers in small streams (240 in pairs would also judge the plan, see section 6), or the original
   point data instead of a map picture, would allow a fit of the small-stream rule.
5. **Regional climate projections** (EURO-CORDEX, or the Czech reference scenarios
   PERUN) beside the global models, to see whether they reproduce the recent dry years.
6. **Running the groundwater model** for the Cretaceous and Neogene basins, where the
   simple storage fails (Svitava).
7. **Station histories, the step of 1991, floods and autumn.** The wind is now corrected
   with a yearly factor from the professional stations. Homogenised station histories
   (instrument changes, relocations) from ČHMÚ would replace the factor by a proper
   record. The remaining shortfall of 1991-2010 should be checked against rain-gauge and
   flow-gauge histories. The model gave too little water in large summer floods; the rain
   is not short, the model soaked up too much of it. A heavy-rain path is now in the model:
   September 2024 carries 4.2 times the normal September flow against 5.1 measured (2.9
   before), and the fit of 2011-2025 is better. It costs 2-3 points of the low-flow decline
   and makes typical September flow fit worse; long wet spells are still short of water.
   A soil that passes on more water at middle wetness would be the next step for those.
   Since 2021 rivers run 10-30 % below the model from August to
   January; rain, boreholes, vegetation and parameters do not explain it. Satellite
   evaporation for 2021-2025, the gauges' rating curves after 2020 and water use on small
   streams in dry years are the checks left.
8. **The full abstraction register**, well yields from the borehole database of the Czech
   Geological Survey, and Austrian and Slovak water use.
