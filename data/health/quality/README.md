# Water quality of the Morava and Dyje basin

Script: `voda/health/quality.py` (steps in its docstring). Built 2026-12-24. All tables: mg/l unless the column says otherwise.

## Sources
| source | what | terms |
|---|---|---|
| ČHMÚ open data, opendata.chmi.cz/hydrology: `surface_water_quality/data/water`, `groundwater_quality`, `historical/data/morning_temperature`, `measured_temperature` | 171 river stations (30,167 samples, **1963-2008 only**), 466 groundwater objects (1960 to Oct 2025), water temperature at 78 gauges by hand (1897-2016, most end by 2010) and 40 automatic gauges (from 2004, most from 2021) | CC BY 4.0 |
| Povodí Moravy, water-balance reports 2014-2025 (already in `data/raw/pm/vhb`, not downloaded again) | table 21: two-year means of every monitored stream (about 250 streams, 413 profiles); table 22: 12 closing profiles; table 9: largest plants | public documents |
| Zenodo 4915815 (grey water footprint of plants 2002-2018) | discharge of every reported source; no coordinates; numbers starting with 5 are the Povodí Moravy area | CC BY 4.0 |
| Ministry yearly report ("Modrá zpráva") 2010-2025, tables 5.1.1, 9.2.2 | discharged N and P by basin; people on sewers by region | public documents |
| Rosendorf et al. 2011, methodology for general physico-chemical elements, table 3 (heis.vuv.cz, OOV-Metodika_FYZ-CHEM-20130129.pdf; read) | limits of good state by river type (`type_limits.csv`) | public document |
| DIBAVOD B05 | type of the nearest water body | see `data/raw/dibavod/MANIFEST.md` |

## Limits used
- Decree 401/2015 Sb., annex 3, table 1a, yearly mean: total P 0.15, NO3-N 5.4, NH4-N 0.23, BOD5 3.8, COD 26. The text of the decree
  was not reachable. The values were entered from memory and then tested against the pass/fail columns of the reports for 900-1,130
  stream-windows: 99-100 % agree (`vhb_limits_check.csv`).
- Good state by type (medians), lowland / 200-500 m / 500-800 m: total P 0.07 / 0.05 / 0.045, NO3-N 3.8 / 3.2 / 2.3, NH4-N 0.15 / 0.10 / 0.08,
  BOD5 2.5 / 2.2 / 1.7; yearly maximum temperature 23 / 21.5 / 20 °C; minimum oxygen saturation 75 / 80 / 80 %.

## Tables
MEASURED (statistics of measured values)
- `stations.csv`: id, river, lon, lat, uid, rid, upstream area, record, matched gauge (`area_ratio` = station/gauge area)
- `sw_yearly.parquet`, `sw_seasonal.parquet`, `sw_basin_yearly.csv`: 1963-2008; values under the detection limit count as half of it
- `sw_trends.csv`, `sw_trend_summary.csv`: Theil-Sen per station and decade, 90 % interval, Kendall p
- `streams_2020_2025.parquet`: two-year means per stream, uid, km; `mean_max` = worst profile of the stream; `closing_profiles_2020_2025.csv`
- `limits_decree_2020_2025.csv`, `decree_compliance_2014_2025.csv`, `limits_and_flow.csv`
- `gw_objects.csv`, `gw_yearly.parquet`, `gw_nitrate_periods.csv`, `gw_pesticides.csv`
- `temperature_yearly.csv`, `temperature_trends.csv`, `temperature_summary.csv`, `temperature_now.csv`, `temperature_change.csv`
- `point_loads_yearly.csv`: reported discharges 2002-2025, t/yr

DERIVED BY US
- `cq_loads.csv`, `cq_summary.csv`: exponent b of C ~ Q^b (one slope, and below/above median flow), load, share in the highest 10 % of flow days
- `stream_regression.csv`: C = people x a / Q + concentration of water from arable, grass, other land; 253 streams, 2019-2025
- `sources_basin.csv`: P and N by source, low/central/high; `loads_closing_profiles.csv`: load at Lanžhot and Pohansko
- **`units_quality.csv`: all 2,918 uid**: emissions t/yr by source (`p_*`, `n_*`), predicted concentration at the outlet (`*_pred`), share from
  people, the same at the flow exceeded on 330 days (`_q330`), measured 2024-25 where a stream is monitored, groundwater nitrate
- `limits_type.csv`, `key_figures.csv`

To combine with the daily flow model: C(t) = a x people upstream / Q(t) + land part. The land part is `tp_pred` x (1 - `tp_sewage_share`).

## Key numbers
Full list with kind and note: `key_figures.csv`.
- **Phosphorus is the main problem and is not improving** (measured): 185 of 413 river profiles (45 %) over 0.15 mg/l in 2024-25; 51 % in 2013-14, 58 % in the dry
  2018-19, 39 % in the wetter 2020-21. 44 % of streams were over in every window since 2020-21. About 2,450 of 5,230 km of monitored streams (derived).
  Against the stricter limit of good state by type: about 88 % of streams (derived).
- Nitrate-N 14 %, ammonium-N 20 %, BOD5 8 %, COD 17 % of profiles over the decree limit in 2024-25 (measured).
- Reported phosphorus discharge fell from 413 t (2002) to 185-191 t (2017-2019) and is 215 t in 2025 (measured, reported by the operators).
- Median station: total P 0.40 mg/l in 1990, 0.15 in 2008; NH4-N 0.79 to 0.14; BOD5 5.0 to 2.5; NO3-N only 3.6 to 3.4 (measured).
- C-Q 1999-2008, 60 stations with a gauge: total P falls with flow at 67 % and rises at 2 %, median exponent -0.17 (-0.42 below median flow): people
  dominate. Nitrate rises with flow at 82 % (+0.22): soil. The highest 10 % of flow days carry 37 % of P, 46 % of nitrate, 67 % of sediment and 37 % of the water.
- Dry years are worse for P (Spearman -0.67) and ammonium (-0.80) against the two-year flow, wet years for nitrate (+0.65); 12 overlapping windows.
- Phosphorus into streams about 620 t/yr: reported discharges 37 %, erosion 30 %, arable 18 %, grass 7 %, people without a sewer 7 %, forest 2 %. In the
  concentration at mean flow people make about half. Nitrogen about 10,500 t/yr: arable 52 %, discharges 20 %, grass 16 %, forest 9 %, no sewer 3 %.
  Export at Lanžhot and Pohansko in 2024-25: about 420 t P and 8,500 t NO3-N.
- With no phosphorus from people at all, units predicted over 0.15 mg/l fall from 52 % to 1 %, but over the type limit only from 86 % to 66 %
  (error of one prediction: factor 2; the land part may include some hidden village sewage).
- Water temperature, July-August mornings: +2.4 °C (1.8-3.9) from 1961-1990 to 2021-2025 at 9 gauges not below dams; air at 67 stations +2.35 °C.
  Trend 1981-2010 +0.40 °C per decade (29 gauges). In 2021-2025 the yearly maximum was over the type limit at 20 of 27 gauges.
- Oxygen: at 26 % of 86 stations the yearly minimum saturation was under the type limit in 2004-2008; nothing later is public.
- Groundwater 2021-2025, 168 objects: nitrate over 50 mg/l at 14 %, over 25 mg/l at 27 %; no trend (rising at 23 %, falling at 21 % of 169 objects). A single
  pesticide or its breakdown product over 0.1 µg/l at 52 %, most often from chloridazon (sugar beet; 39 %).

## Source apportionment: method and how sure it is
1. Reported discharges: the 2025 total (215 t P, 2,276 t inorganic N) without the Dukovany blow-down (5 t P, 354 t N, mostly river water
   concentrated by evaporation). Eight large plants sit in their own uid; the rest is spread by people on sewers, with weaker effluent in larger
   towns. The basin total is good to about 10 %; **the split to a single uid is an estimate**. Austrian and Slovak parts get the Czech rate per person.
2. People without a sewer: 2-14 % of people by region. ASSUMED: 1.37 / 1.6 / 2.0 g P and 9 / 11 / 12 g N per person and day, of which 15 / 35 / 60 % reaches
   a stream. (1.37 follows from 14.57 t P/day for Czech households in 2019, seen only in a search extract.)
3. Arable, grass, forest: concentrations from the stream regression times the modelled runoff.
4. Erosion in high flow: ASSUMED sediment yield 76 / 141 / 206 kg/ha/yr (76 = median of our stations; 206 = 566 Gg/yr over 27,472 km² above 58
   reservoirs, Krása et al. 2019, PubMed 30739021, search extract of the abstract only), 0.54-1.04 g P per kg (slope of particulate P on sediment in the samples),
   67 % of it in the highest 10 % of flow days. **This is the least certain term (70-364 t P).**
- Independent check: the regression gives 0.29 g P per person and day (0.20-0.37) without using the register; the register gives about 0.25.
- For nitrogen the regression cannot see people (0-0.5 g); there the point part rests on the register alone.

- Corrected on 24 December 2026, 23:45 UTC: the regression first left the tile-drained fields (18 % of the arable land) in "other land"; they are arable now.

## Weak points
- Monthly samples miss floods: loads of P and sediment in high flow are underestimated. C-Q relations come from 1999-2008, before many plants were upgraded.
- Oxygen, chlorophyll and pesticides in rivers: no open data after 2008, so "too low in oxygen" cannot be stated for the last 5 years.
- `_q330` columns assume that sewage does not decay and flow is right at low flow. The measured slope at low flow is weaker than this
  (median -0.42, pure dilution would be -1), so they are an upper bound.
- Temperature: manual morning readings and automatic data never overlap. The change uses the automatic daily minimum, which is not above the 7 a.m. value: a lower estimate.
- km over a limit = length of the named stream x share of its profiles over; 25 of 250 streams have no matched length. Small unmonitored streams are not included.
- Type limits are for medians; medians for 2019-2025 are estimated from means with the 2004-2008 ratio (P 0.91, NO3-N 0.94, NH4-N 0.77, BOD5 0.91).

## Not obtained
- Host refused by the network proxy: zakonyprolidi.cz, e-sbirka.cz, tzb-info.cz, faolex.fao.org (decree text); pvl.cz; icpdr.org (nutrient emission report 2021, the
  best outside check of the apportionment); old.vuv.cz and storm.fsv.cvut.cz (reservoir phosphorus methods); api.crossref.org.
- HEIS VÚV discharge register: the provider states it is not for download. ČHMÚ folders for sediment and suspended matter are empty.
- Vulnerable zones for nitrates: not obtained as a layer. DIBAVOD G06 plants have no capacity, so they were not used.
