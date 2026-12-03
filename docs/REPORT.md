# Water in the Morava and Dyje basin: past, present, future

Results of the model in this branch. How it works: [METHODS.md](METHODS.md). Data and what
could not be obtained: [DATA.md](DATA.md). All numbers below are in `data/results/tables/`.

SUMMARY_PLACEHOLDER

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

FUTURE_PLACEHOLDER
