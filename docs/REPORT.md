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
| daily flow, 118 calibration gauges, 1981-2010 | median KGE 0.70 |
| same gauges in years not used for the first fit (1962-1980, 2011-2025) | 0.67, 0.62 |
| gauges never used in calibration (48-75, mostly below reservoirs) | 0.65, 0.62, 0.50 |
| main profiles (Morava at Olomouc, Kroměříž, Strážnice; Svratka at Židlochovice; Dyje at Ladná) | KGE 0.72-0.85 in every period |
| published mean flow 1991-2020, 134 gauges | median ratio 1.05; 90 % of gauges within 30 % |
| published low flow Q355 1991-2020 | median ratio 1.22; 46 % within 30 %, 72 % within a factor of 2 |
| Q355, catchments above 300 km² | median ratio 1.09; 63 % within 30 % |
| ČHMÚ naturalised monthly flow, 191 stations | median KGE 0.77 |
| groundwater: simulated storage against borehole level (544) and spring yield (51) | median rank correlation 0.56 and 0.55 |
| snow water equivalent, 113 stations | r = 0.89 |
| evaporation share of precipitation, Dyje | 87 % (Povodí Moravy study: 86 %) |

(KGE: 1 is perfect, above 0.5 is usually called good for daily flow. Q355: the flow
exceeded 355 days a year, the legal low-flow reference.)

![published statistics](fig/valid_published.png)
![hydrographs](fig/valid_hydrographs.png)
![map of skill](fig/valid_map.png)

Reading: mean flows and their year-to-year course are reliable from about 100 km² up. Low
flows are reliable on the larger rivers and uncertain on small catchments (individual
streams can be off by a factor of two either way).

### The main weakness: the model understates the observed drying

![change test](fig/valid_change.png)

At 96 gauges with long records, between 1961-1990 and 2011-2025:

| | observed | simulated |
|---|---|---|
| mean flow | -28 % | -21 % |
| low flow Q355 | -31 % | -4 % |

In 2015-2024 the simulated yearly minimum flow is 26-33 % above the observed one. What was
checked:

* **Precipitation input.** The model field follows the stations (same change at 48
  long-record stations: stations -1.6 %, model -2.2 %). But the stations themselves disagree:
  single long-record stations in the basin show changes from -17 % to +14 %, so the basin
  change (about -2 %) is known to perhaps ±1.5 points, which is ±3-4 points of runoff. The observed
  decline in flow is nearly the same everywhere (-28 ± 8 %) and unrelated to the local
  precipitation change in the data; the simulated decline follows it.
* **Longer vegetation season** (built in, temperature-driven): explains about 1 point.
* **Parameters:** refitting on the whole record with a penalty on drift gained about 2 points.
* **Evaporation from shallow groundwater on valley floors:** no gain.

What remains is outside the model: crops and forests that use more water than in the
1960s-80s (higher yields, more winter crops and maize, forest recovery), evaporative demand
rising faster than computed (measured pan evaporation +11.6 %, model +8.1 %), and changes
in how low flows are measured. The first fit, which never saw years after 2010, behaves the
same, so this is not a calibration artefact.

**Consequence for everything below:** changes over time, past and future, are probably
understated, low flows most of all. Differences between measures at the same time are much
less affected.

## 3. The past: 1961-2025

![water balance](fig/hist_balance.png)

Basin averages, simulated (mm per year; temperature in °C):

| period | precipitation | potential evaporation | actual evaporation | runoff | groundwater recharge | temperature |
|---|---|---|---|---|---|---|
| 1961-1990 | 648 | 648 | 524 | 156 | 95 | 7.7 |
| 1991-2020 | 661 | 694 | 536 | 149 | 89 | 8.7 |
| 2011-2025 | 637 | 710 | 535 | 125 | 78 | 9.4 |
| 2015-2019 | 582 | 727 | 508 | 100 | 62 | 9.6 |

* Precipitation barely changed; evaporative demand rose by 10 % with +1.7 °C. Of every
  100 mm of rain, 81 evaporated in 1961-1990 and 84 in 2011-2025. Runoff is the small
  remainder, so it fell by 20 % and recharge by 18 %.
* Driest years by runoff: 2018 (76 mm), 1990 (80), 2022 and 1973 (82). The 2015-2019
  sequence stands out by length, not by a single record year.
* The decline is climatic, not caused by water use: natural and actual runs fall alike
  (outlet mean flow -21 % and -22 %).

Flow at the main profiles (m³/s; simulated actual, observed in brackets):

| profile | mean 1961-1990 | mean 2011-2025 | Q355 1961-1990 | Q355 2011-2025 |
|---|---|---|---|---|
| Morava, Olomouc | 28.1 (28.4) | 21.0 (21.2) | 5.7 (6.5) | 4.8 (4.3) |
| Morava, Kroměříž | 53.6 (52.9) | 40.6 (39.7) | 9.2 (11.0) | 7.7 (8.1) |
| Morava, Strážnice | 63.4 (61.2) | 48.8 (44.7) | 10.4 (12.8) | 9.0 (7.8) |
| Bečva, Dluhonice | 18.4 (16.9) | 14.7 (14.2) | 1.9 (2.2) | 1.7 (1.8) |
| Svratka, Židlochovice | 16.2 (15.4) | 12.5 (12.3) | 4.3 (4.6) | 3.6 (4.1) |
| Jihlava, Ivančice | 9.6 (11.1) | 7.3 (7.5) | 2.3 (2.4) | 2.8 (2.2) |
| Dyje, Znojmo | 8.2 (10.2) | 6.8 (7.4) | 3.2 (3.5) | 3.2 (2.8) |
| Dyje, Ladná | 37.6 | 29.6 (28.5) | 9.4 | 8.3 (8.4) |
| Morava + Dyje, outlet | 106.7 | 83.6 | 22.3 | 19.9 |

![low flows](fig/hist_lowflow.png)
![map of change](fig/hist_change_map.png)

**The human footprint** (actual minus natural, 1991-2020):

* Reservoirs roughly double low flow below the big dams: Q355 of the Dyje at Znojmo 1.5 ->
  3.2 m³/s, Svratka at Židlochovice 2.8 -> 4.1, Jihlava at Ivančice 1.8 -> 2.7, Dyje at
  Ladná 6.9 -> 8.4. At the outlet 17.9 -> 20.5 m³/s.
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
| 1 (headwater lines on the map) | 15,045 km | 70 % | 73 % | 73 % | 79 % |
| 2 | 8,095 km | 22 % | 23 % | 24 % | 30 % |
| 3 | 4,525 km | 1 % | 2 % | 2 % | 3 % |

* Most first-order lines on the 1:10 000 map are seasonal even in a wet period; that is
  normal for this map scale.
* The change is in duration: stream length dry for more than half the year doubled, from
  3,300 km (1961-1990) to 7,100 km (2015-2019). Second-order streams, which people know as
  permanent brooks, are where the drought years bite: 2,400 km dry for over a month.
* Per-reach results for all 55,611 reaches: `data/results/reach_stats_hist.parquet`
  (mean, summer and low flow, dry days per period).

Caution: no observations of headwater drying were available to fit this. The pattern
(which streams, how much more than before) is a model result from terrain, geology, land
cover and groundwater state; the dry-day count at a particular brook is indicative only.
And given section 2, the real increase is probably larger.

FUTURE_PLACEHOLDER
