# Water in the Morava and Dyje basin: past, present, future

Results of the model in this branch. How it works: [METHODS.md](METHODS.md). Data and what
could not be obtained: [DATA.md](DATA.md). All numbers below are in `data/results/tables/`.

## Summary

* **The model works for mean flows and, on larger rivers, for low flows.** Daily flow at 118
  calibration gauges: median KGE 0.68 (0.60-0.65 in years withheld from a test fit);
  0.72-0.85 on the main rivers. Published mean flows are matched within 30 % at 89 % of
  gauges.
* **It reproduces about two thirds of the drying that was measured.** Between 1961-1990 and
  2011-2025 mean flow fell by 28 % (model 19 %) and low flow by 31 % (model 20 %). Every
  change over time below is therefore probably understated by about a third.
* **The past.** Precipitation barely changed (-2 %); evaporative demand rose 10 % with
  +1.7 °C. Runoff is the small remainder of the two: it fell by 18 % in the model and by
  about 28 % at the gauges.
  Reservoirs double or triple low flow below the big dams; water use takes 2.5 % of the
  outflow. The Morava above the Dyje has little storage and shows the decline most.
* **Small streams.** Second-order streams dry for more than a month a year: 33 % of their
  length in 1961-1990, 49 % in 2015-2019. Stream length dry for more than half the year
  doubled to 8,000 km.
* **The future, 68 climate-model runs.** Mean flow hardly changes at the ensemble median
  (+2 % by 2041-2070 on the middle path, -6 % on the high-emission path), because the
  models expect a little more rain. Low flow falls in most runs: Q355 of the Morava at
  Strážnice -12 % (middle) and -24 % (high), range -46 % to +10 %.
* **The climate models did not see the last 15 years coming.** 2011-2025 had 5 % less
  precipitation than 1981-2010; only 3 % of model runs are that dry in those years. If
  precipitation stays where it is now, runoff in 2041-2070 is 15-18 % below 1981-2010, not
  +2 to -6 %. The ensemble median should be read as the optimistic half.
* **Measures.** Only added water or added storage changes low flow on the large rivers: a
  Danube transfer (+2 or +4 m³/s on the lower Dyje, as much as is brought in) or reservoirs
  on all 28 protected sites (+4 m³/s on the Morava, an upper bound). Six new reservoirs
  help their own streams several-fold and the outlet by 3 %. Landscape measures keep water
  in the soil for crops; they do not raise river low flows and they lower mean flow by up
  to 3 %. Saving 20 % of water use adds 1 %.

## 1. What was built

* **Area:** everything draining to the Morava-Dyje confluence plus the Czech Váh
  tributaries, 25,379 km², including the Austrian and Slovak headwaters.
* **Detail:** 2,918 catchments (median 6 km²) for the water balance; 55,611 stream reaches
  (32,534 km, every stream on the 1:10 000 map) for flow and drying statistics.
* **Processes:** snow, interception, soil, tile drains, two groundwater stores, routing,
  39 reservoirs, 139 named water users plus the spread remainder, transfers.
* **Period:** daily, 1961-2025 from station data; 1971-2100 from 68 climate-model runs.
* **Two versions of every historical run:** *natural* (no reservoirs, no water use) and
  *actual*. The difference is the human footprint.

## 2. Does the model match measurements?

![skill](fig/valid_kge.png)

| test | result |
|---|---|
| daily flow, 118 calibration gauges, 1981-2010 | median KGE 0.68 |
| same gauges, 1962-1980 and 2011-2025 | 0.65, 0.60 |
| independent test: fit on 1981-2010 only, then the unseen years 1962-1980 and 2011-2025 | 0.70 in the fitted years; 0.65 and 0.60 unseen |
| gauges never used in calibration (48-75, mostly below reservoirs) | 0.63, 0.60, 0.48 |
| main profiles (Morava at Olomouc, Kroměříž, Strážnice; Svratka at Židlochovice; Dyje at Ladná) | KGE 0.72-0.85 in every period |
| published mean flow 1991-2020, 134 gauges | median ratio 1.05; 89 % of gauges within 30 % |
| published low flow Q355 1991-2020 | median ratio 0.96; 44 % within 30 %, 71 % within a factor of 2 |
| Q355, catchments above 300 km² | median ratio 0.93; 66 % within 30 %, 85 % within a factor of 2 |
| ČHMÚ naturalised monthly flow, 165 stations | median KGE 0.78 |
| groundwater: simulated storage against borehole level (544) and spring yield (51) | median rank correlation 0.57 and 0.57 |
| snow water equivalent, 113 stations | r = 0.89 |
| evaporation share of precipitation, Dyje | 87 % (Povodí Moravy study: 86 %) |
| days with almost no flow (below 5 % of the mean), 77 gauges under 150 km², 2015-2019 | simulated 7.8 %, observed 7.3 % |

(KGE: 1 is perfect, above 0.5 is usually called good for daily flow. Q355: the flow
exceeded 355 days a year, the legal low-flow reference.)

![published statistics](fig/valid_published.png)
![hydrographs](fig/valid_hydrographs.png)
![map of skill](fig/valid_map.png)

Reading: mean flows and their year-to-year course are reliable from about 100 km² up. Low
flows are reliable on the larger rivers and uncertain on small catchments (individual
streams can be off by a factor of two either way). Two rivers have low flows that are
clearly too low in the model: the Svitava (Q355 at Bílovice 0.55 against 1.23 m³/s; its
deep chalk aquifer is not represented) and the Bečva (1.2 against 1.8 m³/s at Dluhonice).

### The main weakness: the model reproduces about two thirds of the observed drying

![change test](fig/valid_change.png)

At 96 gauges with long records, between 1961-1990 and 2011-2025 (median change):

| | observed | model | first version of the model |
|---|---|---|---|
| mean flow | -28 % | -19 % | -21 % |
| low flow Q355 | -31 % | -20 % | -4 % |

The first version had dry years that were not dry enough: yearly minimum flows were
60-80 % too high in 1992, 2003, 2018 and 2022. The cause was a missing process. Trees and
meadows on valley floors draw on shallow groundwater when the soil is dry, and that water
would otherwise feed the stream. With this process switched on (it takes up to 70 % of
base flow on 3 % of the land, more on river gravels) and with the yearly minima added to the
calibration target, the low-flow decline went from -4 % to -20 %, and simulated minimum
flows in 2015-2024 are within 1-8 % of the observed ones (before: 26-33 % too high).

What is still wrong:

* **Drift.** Compared with observations, simulated mean flow is 1-11 % too low before 1990
  and 7-9 % too high since 2015. Minimum flows are 12-32 % too low before 1990 and right
  since 2015.
* **Independent test.** A fit that never saw the years after 2010 gives a Q355 decline of
  -14 % and minimum flows 10-24 % too high in 2015-2024. So part of the improvement comes
  from having seen the drought.
* **What was checked.** Precipitation input: the model field follows the stations (change at
  48 long-record stations: stations -1.6 %, model -2.2 %), but the stations disagree among
  themselves (-17 % to +14 %), so the basin change is known to about ±1.5 points, which is
  ±3-4 points of runoff. The longer vegetation season is built in and explains about 1
  point. A different shape of groundwater recession made no difference.
* **What is probably missing.** Crops and forests that use more water than in the
  1960s-80s (higher yields, more winter crops and maize, forest recovery), and evaporative
  demand rising faster than computed (measured pan evaporation +11.6 %, model +8.1 %). The
  observed decline is nearly the same everywhere (-28 ± 8 %), which points to a basin-wide
  cause of this kind and not to local errors.

**Consequence for everything below:** changes over time, past and future, are probably
understated by about a third. Differences between measures at the same time are much less
affected.

## 3. The past: 1961-2025

![water balance](fig/hist_balance.png)

Basin averages, simulated (mm per year; temperature in °C):

| period | precipitation | potential evaporation | actual evaporation | runoff | groundwater recharge | temperature |
|---|---|---|---|---|---|---|
| 1961-1990 | 648 | 648 | 519 | 154 | 117 | 7.7 |
| 1991-2020 | 661 | 694 | 531 | 149 | 111 | 8.7 |
| 2011-2025 | 637 | 710 | 529 | 127 | 98 | 9.4 |
| 2015-2019 | 582 | 727 | 502 | 102 | 79 | 9.6 |

* Precipitation barely changed (-2 %); evaporative demand rose by 10 % with +1.7 °C. Of
  every 100 mm of rain, 80 evaporated in 1961-1990 and 83 in 2011-2025 (86 in 2015-2019).
  Runoff is the small remainder, so it fell by 18 % and recharge by 16 %. Measured flows
  say the real fall was about 28 %.
* Driest years by runoff: 2018 (76 mm), 1973 (80), 1990 and 2022 (81). The 2015-2019
  sequence stands out by length, not by a single record year.
* The decline is climatic, not caused by water use: natural and actual runs fall alike
  (outlet mean flow -19 % and -20 %).

Flow at the main profiles (m³/s; simulated actual, observed in brackets):

| profile | mean 1961-1990 | mean 2011-2025 | Q355 1961-1990 | Q355 2011-2025 |
|---|---|---|---|---|
| Morava, Olomouc | 27.5 (28.4) | 21.0 (21.2) | 5.8 (6.5) | 4.3 (4.3) |
| Morava, Kroměříž | 52.6 (52.9) | 40.7 (39.7) | 9.1 (11.0) | 6.9 (8.1) |
| Morava, Strážnice | 62.5 (61.2) | 49.2 (44.7) | 9.9 (12.8) | 7.7 (7.8) |
| Bečva, Dluhonice | 18.2 (16.9) | 14.8 (14.2) | 1.4 (2.2) | 1.2 (1.8) |
| Svratka, Židlochovice | 16.3 (15.4) | 12.8 (12.3) | 4.2 (4.6) | 3.3 (4.1) |
| Jihlava, Ivančice | 9.5 (11.1) | 7.4 (7.5) | 2.0 (2.4) | 2.9 (2.2) |
| Dyje, Znojmo | 8.2 (10.2) | 6.9 (7.4) | 3.2 (3.5) | 3.2 (2.8) |
| Dyje, Ladná | 37.4 | 30.1 (28.5) | 8.7 | 8.2 (8.4) |
| Morava + Dyje, outlet | 105.7 | 84.7 | 21.1 | 17.0 |

(The upper Dyje is too dry in the model before 1990. The Austrian precipitation records
of that time look too low against Czech stations nearby.)

![low flows](fig/hist_lowflow.png)
![map of change](fig/hist_change_map.png)

**The human footprint** (actual minus natural, 1991-2020):

* Reservoirs double or triple low flow below the big dams: Q355 of the Dyje at Znojmo
  1.0 -> 3.2 m³/s, Svratka at Židlochovice 2.0 -> 3.7, Jihlava at Ivančice 1.3 -> 2.6, Dyje
  at Ladná 4.9 -> 8.2. At the outlet 14.1 -> 17.8 m³/s.
* Water use takes 2.5 m³/s of mean flow at the outlet (2.5 %). Locally it matters more: the
  Svitava at Bílovice loses 15 % of its mean flow to Brno's wells at Březová.
* The Morava above the Dyje has little storage; its low flow is close to natural and that
  is where the decline shows most.

## 4. Small streams

![drying by stream order](fig/reach_drying.png)
![map](fig/reach_drying_map.png)

Share of stream length without flow for more than 30 days a year:

| stream order | length | 1961-1990 | 1991-2020 | 2011-2025 | 2015-2019 |
|---|---|---|---|---|---|
| 1 (headwater lines on the map) | 15,045 km | 81 % | 84 % | 86 % | 90 % |
| 2 | 8,095 km | 33 % | 38 % | 41 % | 49 % |
| 3 | 4,525 km | 3 % | 4 % | 5 % | 7 % |

* Most first-order lines on the 1:10 000 map are seasonal even in a wet period; that is
  normal for this map scale.
* The change is in duration and reach: stream length dry for more than half the year
  doubled, from 4,000 km (1961-1990) to 8,000 km (2015-2019). Second-order streams, which
  people know as permanent brooks, are where the drought years bite: 4,000 km dry for over
  a month, against 2,700 km before.
* Per-reach results for all 55,611 reaches: `data/results/reach_stats_hist.parquet`
  (mean, summer and low flow, dry days per period).

How far to trust this. No observations of headwater drying were available, so the
dry-day count at a particular brook is indicative only. The nearest check is the gauges on
small streams (77 gauges under 150 km²): days with almost no flow (below 5 % of the mean)
rose from 1.4 % to 7.3 % of days between 1961-1990 and 2015-2019; the model gives 2.4 %
and 7.8 %. So the recent level is right and the earlier period is too dry in the model:
the real increase in drying is larger than the table shows.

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
| evaporative demand | +6 % | +8 % | +10 % |
| runoff | +4 % (-8 to +17) | +2 % (-14 to +14) | 0 % (-13 to +15) |
| **high emissions** temperature | +1.8 °C | +3.1 °C | +5.4 °C |
| precipitation | +3 % | +1 % | 0 % |
| evaporative demand | +6 % | +10 % | +19 % |
| runoff | +1 % (-15 to +20) | -6 % (-21 to +9) | -11 % (-42 to +1) |

Groundwater recharge changes like runoff.

![profiles](fig/future_profiles.png)
![map of low-flow change](fig/future_q355_map.png)

Flow at main profiles in 2041-2070 (median, 10-90 % range in brackets):

| profile | mean flow, middle | mean flow, high | summer flow, middle | summer flow, high | Q355, middle | Q355, high |
|---|---|---|---|---|---|---|
| Morava, Olomouc | +2 % | -4 % | -8 % | -18 % | -12 % (-34 to +13) | -22 % (-43 to +9) |
| Morava, Strážnice | +2 % | -6 % | -12 % | -19 % | -12 % (-35 to +10) | -24 % (-46 to +5) |
| Bečva, Dluhonice | +2 % | -6 % | -15 % | -24 % | -22 % (-41 to +5) | -38 % (-50 to -10) |
| Svratka, Židlochovice | +1 % | -7 % | -10 % | -18 % | -10 % (-25 to +13) | -19 % (-33 to -1) |
| Dyje, Ladná | 0 % | -8 % | -10 % | -19 % | 0 % (-4 to 0) | -1 % (-8 to 0) |
| Morava + Dyje, outlet | +2 % | -6 % | -10 % | -18 % | -9 % (-25 to +7) | -20 % (-32 to +1) |

* **Mean flow changes little at the median; summer and low flows fall in most runs.**
  Winters get wetter, summers evaporate more. On the high-emission path 71 % of runs have
  less runoff in 2041-2070 and 43 % have over 10 % less.
* **The spread between climate models is larger than the difference between the paths**
  until about 2060. Precipitation decides: across the runs, 1 % less precipitation means
  2 % less runoff, and 1 °C of warming means 3 % less.
* **Below the big dams low flow holds** as long as the reservoirs can keep their minimum
  release (Dyje at Znojmo and Ladná: no change at the median). In the driest tenth of the
  high-emission runs they run empty by the end of the century and Q355 drops by about 70 %.
* **Unregulated rivers lose most**: the Bečva -22 % to -38 % of Q355 by mid-century; by
  2071-2100 on the high-emission path the Morava at Strážnice -40 % (-60 to -18).

### Why the median is probably too optimistic

1. **The recent drought is outside what the climate models produce.** In 2011-2025 the
   basin had 4.6 % less precipitation than in 1981-2010. The models' median for the same
   years is +4 %, and only 3 % of runs are as dry. Warming and evaporative demand match
   the models (+1.2 °C against +1.0). Either the last 15 years were a rare dry spell and
   rain returns, or the models miss a regional shift. The runs cannot tell which.
2. **If precipitation stays at the 2011-2025 level**, the sensitivities above give runoff in
   2041-2070 of about -15 % (middle path) and -18 % (high) against 1981-2010. That is
   today's situation made permanent and slightly worse.
3. **The water model itself understates decline** by about a third (section 2).
4. Humidity, wind and sunshine are held at today's values; most models project sunnier,
   drier summers here, which would add evaporative demand.

For planning: use the lower half of the range, not the median.

## 6. Measures

Each measure was run under the observed climate 1991-2020 and under six climate-model runs
chosen to span the ensemble from driest to wettest. Sizes and rules are in
[METHODS.md](METHODS.md), section 8; several are assumptions, because design values or
operating rules are not public.

![low flow](fig/measures_q355.png)

Change of Q355 in m³/s, observed climate (baseline: Strážnice 8.2, Ladná 8.2, outlet 17.9):

| measure | Morava, Strážnice | Dyje, Ladná | outlet | mean flow at outlet |
|---|---|---|---|---|
| Danube -> Dyje transfer, 2 m³/s | 0 | +2.0 | +2.0 | +2.0 |
| Danube -> Dyje transfer, 4 m³/s | 0 | +4.0 | +3.8 | +4.0 |
| reservoirs on all 28 protected sites (612 mil. m³) | +4.3 | +0.6 | +5.7 | -0.1 |
| six new reservoirs (71 mil. m³) | 0 | 0 | +0.5 | 0 |
| Nové Mlýny +35 cm | 0 | +0.65 | +0.05 | 0 |
| water-saving operating rules | -0.06 | -0.01 | -0.2 | 0 |
| winter high flows into alluvial aquifers | +0.2 | 0 | +0.4 | -0.1 |
| water use -20 % | 0 | 0 | +0.25 | +0.4 |
| drains closed on half of the drained cropland | +0.05 | 0 | +0.05 | -0.5 |
| 10 % of cropland to grass and forest | +0.03 | 0 | +0.08 | -0.1 |
| ponds and wetlands on 1 % of farmland | -0.02 | 0 | -0.04 | -0.2 |
| soil care (+15 % water held for plants) | -0.06 | -0.01 | -0.15 | -2.9 |
| everything combined except the 28 sites (with the 4 m³/s transfer) | +0.05 | +4.7 | +4.3 | +1.0 |
| *stress:* irrigation +40 mil. m³ a year | 0 | -0.02 | -0.5 | -1.3 |
| *stress:* Dukovany +60 % | 0 | -0.01 | -0.2 | -0.6 |

![summer flow](fig/measures_summer.png)
![mean flow](fig/measures_mean.png)

What the runs say:

* **Transfers deliver what they bring.** The Danube water passes through Vranov and Nové
  Mlýny to the lower Dyje; nothing reaches the Morava above the confluence. In five of the
  six future climate runs 3.6-4.6 of the 4 m³/s show in Q355 at the outlet; in the wettest
  run 1.9, because the reservoirs there already release more than their minimum.
* **Storage works where it is and in proportion to its size.** The six new reservoirs lift
  low flow on their own streams several-fold (Vlára below Vlachovice 0.01 -> 0.32 m³/s,
  Svratka below Borovnice 0.22 -> 0.48) and the outlet by 3 %. All 28 protected sites
  together would raise the Morava's low flow by half; that is the ceiling of the storage
  option and no one proposes building all of them. Under future climates the gain holds
  (outlet +2.6 to +7.4 m³/s across the six runs).
* **More storage needs a matching rule.** Nové Mlýny +35 cm adds 0.65 m³/s at Ladná in
  four of six climate runs. In the driest run the reservoirs cannot keep up the higher
  release and Q355 ends lower (2.4 -> 1.0 m³/s). In the wettest run the refill rule
  assumed here holds water back (11.0 -> 8.9). The gain depends on the operating rule,
  and that rule is an assumption.
* **Water-saving rules trade summer flow for security**: holding water back lowers summer
  flow at the outlet by 1.8 m³/s. Their benefit is fewer reservoir failures in multi-year
  droughts, which Q355 does not show.
* **Landscape measures help the field, not the river.** Better soil keeps 3.5 mm more water
  a year for crops; that water evaporates, so runoff falls by 3.7 mm (-3 % at the outlet)
  and recharge by 2.7 mm. Closing drains raises recharge (+0.8 mm) and summer flow slightly.
  Converting cropland and adding ponds changes river flow by less than 1 %. These
  measures have other benefits the model does not count: yield stability, erosion, floods,
  water quality, local springs.

![where landscape measures act](fig/measures_landscape_map.png)

* **Demand is small against the climate signal.** Saving 20 % everywhere adds 0.25 m³/s of
  low flow at the outlet; the climate took about 4 m³/s since 1961-1990. Locally it matters
  (Jihlava at Ivančice: Dukovany's expansion costs 0.7 m³/s, a quarter of Q355).
* **Irrigation growth is the main demand-side risk**: 40 mil. m³ a year more costs
  3 m³/s of summer flow on the lower Dyje.

![under future climates](fig/measures_future.png)

The ranking is the same under the six future climates (table
`measures_future_q355.csv`). Differences between measures are more reliable than the
baseline itself, because the model's bias affects both sides of each comparison.

## 7. What to trust

| reliable | use with care | indicative only |
|---|---|---|
| mean flow and its year-to-year course above 100 km² | low flow on small catchments (factor of 2) | dry days of a particular brook |
| low flow on the large rivers since 1990 | size of change over decades (understated by about a third) | local groundwater levels |
| ranking of measures | flow day by day below large dams (generic operating rules) | effect of closing drains (many old drains no longer work) |
| direction of future change in summer and low flow | future mean flow (depends on precipitation, where models disagree and missed the last 15 years) | effect of a well field on one spring |

Estimated or missing, with the stand-in used (details in [DATA.md](DATA.md)): reservoir
operating rules (generic rule), water use before 2002 and abroad (assumed history),
streams abroad from OpenStreetMap (derived from terrain), Slovak gauges (none), per-user
abstraction register (named users above 0.5 mil. m³ a year, rest spread). The groundwater
model input for MODFLOW 6 is written (`data/results/mf6/` after running
`voda.model.mf6_export`), but the solver could not be installed here, so it has not been run.

## 8. What would improve it most

1. **Vegetation and crop change in the history** (yields, crop mix, forest age and
   dieback from satellite records since 1982): the likely source of the missing third.
2. **Real reservoir rules and release records** from Povodí Moravy: fixes flow below dams
   and makes the storage measures concrete.
3. **Observations of drying streams** (ČHMÚ and Intersucho drought monitoring, the
   BIODROUGHT stream surveys, satellite) to fit the small-stream rule.
4. **Regional climate projections** (EURO-CORDEX, or the Czech reference scenarios
   PERUN) beside the global models, to see whether they reproduce the recent dry years.
5. **Running the groundwater model** for the Cretaceous and Neogene basins, where the
   simple storage fails (Svitava).
6. **The full abstraction register** and Austrian and Slovak water use.
