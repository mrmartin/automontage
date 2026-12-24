# Evidence: what nature-based measures really do, and what drying does to life

Collected 24 December 2026 for the water model of the Morava and Dyje basin. Remade by `python -I voda/health/evidence.py`.

| file | what it holds |
|---|---|
| `effects.csv` | 97 published numbers, one per row, typed in by hand: low / central / high, unit, conditions, place, study, year, link |
| `derived.csv` | our own calculations, with the method and assumptions of each |
| `catchment_potential.csv` | 2,918 catchments: gravel and sand aquifer area, whether recharge basins can work there, bank storage of restored streams |
| `model_parameters.md` | how to put each measure into a daily model: values, range, main trap |
| `stream_life.md` | drying and life: the target in days |

`effects.csv`: *read_how* says what we saw: `paper` or `report` (read), `report part`, `abstract`, `extract` (only the text the
search engine showed). Most journal sites cannot be reached from here, so 47 rows rest on abstracts and 27 on extracts: **check those before quoting them in print.**
*strength*: 5 long record or several field studies that fit here; 4 meta-analysis, or good field study with a control; 3 one field study, or far from our
conditions; 2 model or weak transfer; 1 opinion. Blank year = the text we saw had no date. Blank low or high = the source gives none.

`catchment_potential.csv`: `quat_km2` area of Quaternary groundwater bodies (km²), `gravel_sand_share` their share, `recharge_geology` none (< 10 %) / part / good
(> 50 %), `small_stream_km` streams of orders 1-2 outside ponds, `bank_store_*_mm` one-time storage if ALL of them were raised, spread over the catchment.
`in_plan` / `core`: the 306 and 108 catchments of the report. Blank geology = mostly abroad (Austria, Slovakia), no map.

## Measured (by others, near us)
- Povodí Moravy could not sample **138 monitored streams because they were dry**, 2013-2023; 10 of the 16 officially intermittent water bodies lie in the basin (EKOSVÝST 2026, read).
- Káraný puts **700-900 l/s through 7 ha of basins**, about 1 m a day, since the 1960s (operator, extract).
- Šumava: 62 km of ditches closed on 610 ha put back 200,000 m³, that is 33 mm on the area, for about 565 EUR/ha at one site (Bufková, read).
- Soutok: spring flooding lifts groundwater by centimetres to 1 m at most, with the table 3 m down (ČHMÚ poster, read).

## From literature (elsewhere)
- Closing a ditch lifts groundwater by **22 cm (16-28) beside it, half of that 9 m away** (146 studies, mostly peat; Bring et al. 2022, abstract).
- Beaver dams cut small floods by 30-47 %; no effect on large ones; no change of N and P concentration.
- Controlled drainage: outflow -30 %, nitrate load -50 % (19-82).
- Small reservoirs lower the yearly flow of a catchment by **13 % (0.2-36)** (Habets et al. 2018, abstract).
- Beech instead of spruce: **-34 mm** recharge a season at Liz (2000-2021), **+32 to +36 mm** at Deštné (2005-2006). The sign is open.
- Restored riparian wetlands take out 52-337 kg N per ha and year, Danube floodplains 77-198.

## Derived by us (assumptions in `derived.csv`)
- One km of restored small stream stores 570 m³ (120-4,200) beside it, **once**. All small streams of the 108 core catchments: 0.6 mm (0.1-4.6).
- Groundwater in 50 m of valley gravel on flysch drains in about a day, in loam in 25 days (5-100), in a lowland aquifer 1 km from the river in 300 days.
- Aquifers of gravel and sand: 1,874 km² in the Czech part, 264 in the 306 catchments, **11 in the 108 core ones.**
- Intermittent rivers hold 34 % fewer invertebrate taxa (27-41); about a third is gone at 30-90 dry days a year, half above 90 (few samples).
- Shade: highest summer temperature -2.6 °C (-1.6 to -3.5) in 11 paired Finnish streams.

## Not obtained
- The nationwide map of where artificial recharge suits (project SS01010208, VÚV and ČGS): not found online. Our screening uses the groundwater bodies only;
  depth to groundwater, loam cover and transmissivity are missing, and they decide.
- Flood-peak and volume results for dike relocation on the Morava (Danube Floodplain project; keep.eu not reachable). Volume of the Soutok polder.
- Cost per m³ of recharge abroad (Ross 2022; mdpi.com not reachable). Czech pilots: 45,000-225,000 CZK per m³/day, but tiny.
- Any measured change of low flow after stream restoration, check dams, drain closing or forest-road work in Central Europe. **We found none.** This is the largest gap.
- Hydrology of Czech beaver dams: only student theses on shape and sediment.
- Numbers for the Velička in DRYvER. Density of roads and skid trails in the Beskydy (ÚHÚL holds it).

## Sources stored in `data/raw/evidence/` (not in git)
Zenodo, open licences: 4944787 Soria et al. 2017 and 5507248 Crabot et al. 2021 and 4383174 Turunen et al. 2021 (data, CC0); 7333568 Standen 2020, 4650184
Łaszewski 2018, 24779509 Müller 2026, 17360857 Simon 2025, 11233622 Piniewski 2024, 17863961 Farkas 2025, 19061193 Zak 2026 (CC BY 4.0).
heis.vuv.cz: EKOSVÝST 2026, VTEI 2015, report on small reservoirs 2023. mzp.gov.cz: beaver programme 2013, NP Šumava slides, drain handbook 2011.
mze.gov.cz: position report of VODA-SUCHO for 2019. info.chmi.cz: Soutok poster 2021. No licence stated for these; cite, do not republish.
