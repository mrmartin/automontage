# Data

Raw downloads are not in git (about 22 GB under `data/raw/`, rebuilt by the downloaders).
What is in git: the model set-up (`data/model/`), the human-system tables (`data/human/`)
and results (`data/results/`).

    python -m voda.download.chmi  gis hydro natural char products gw climate yearbooks hourly
    python -m voda.download.dibavod ; python -m voda.download.ehyd ; python -m voda.download.foreign
    python -m voda.download.grids ; python -m voda.download.pm ; python -m voda.download.cmip6 all
    python -I voda/download/drainage.py all
    python -m voda.download.crops ; python -m voda.download.veg_grids ; python -m voda.download.resrules

## Used in the model

| what | source | content | licence / note |
|---|---|---|---|
| discharge | ČHMÚ open data (opendata.chmi.cz) | 225 gauges in the basin, daily flow and stage, full records | CC BY 4.0 |
| naturalised flow | ČHMÚ | monthly, 191 stations, 1979-2025 | CC BY 4.0 |
| flow characteristics | ČHMÚ | published Qa and M-day flows 1991-2020 | CC BY 4.0 |
| groundwater | ČHMÚ | 1,124 boreholes and springs in the domain, levels and yields (595 with records long enough for comparison) | CC BY 4.0 |
| climate stations | ČHMÚ | stations in and around the domain with data: 1,018 precipitation, 486 temperature, 510 snow, 337 humidity, 403 wind, 201 sunshine; also radiation and pan evaporation | CC BY 4.0 |
| measured global radiation | ČHMÚ open data, daily element RGLB_D | 11 stations with a pyranometer and a sunshine recorder, Hradec Králové from 1964, the others from 1984; measured radiation against the sunshine formula by year and half-year scales the radiation of the evaporative demand (`voda/prep/forcing.py`, `radiation_factor`; `data/model/radiation_factor.csv`) | CC BY 4.0 |
| pan evaporation | ČHMÚ open data, element VY | 7 stations with long records, May-September; change 1971-1990 to 2011-2025 checked against the demand at the same places and days (`voda/model/demandtest.py`, `demand_pan.csv`); a check, not a model input | CC BY 4.0 |
| snow depth | ČHMÚ open data, element SCE | 37 stations with long records and a model unit nearby at the same altitude; days with snow on the ground (1 cm or more) in 1961-1990 and 2011-2025 against the model's snow days (`voda/model/demandtest.py`, `snow_days.csv`) | CC BY 4.0 |
| reanalysis wind | ERA5 daily 10 m wind, via the Open-Meteo public mirror on AWS | 0.25°, 1950-2026 (`data/interim/climate/era5_daily_domain.nc`); compared with the 52 long-record wind stations to test the fall of measured wind (`voda/model/windtest.py`, `wind_*.csv`); a check, not a model input: the wind correction follows the professional ČHMÚ stations (`data/model/wind_factor.csv`) | Copernicus Climate Change Service terms (free use with attribution) |
| published wind trend | Brázdil and others 2017, Climate Research 72, 197-216, doi 10.3354/cr01464 | homogenised daily wind of 119 Czech stations, 1961-2015: -0.061 m/s per decade; a check on the wind correction, not a model input; the paper is not stored in the repository | publisher's copyright |
| catchments, HGR | ČHMÚ GIS geopackages | 4th-order catchments with topology, dams, gauges, hydrogeological regions | CC BY 4.0 |
| streams, canals, reservoirs | VÚV DIBAVOD, HEIS | A02 streams 1:10 000, A04 drainage canals, A05 reservoirs, U_TOKJ | VÚV terms (free use with attribution) |
| Austrian gauges and stations | eHYD (ehyd.gv.at) | 11 discharge gauges, precipitation and temperature stations | **redistribution restricted**: the downloader is published, not the data |
| gridded climate | E-OBS v34.0e | rr, tg, tn, tx, hu, fg, qq, pp; used as pseudo-stations abroad | E-OBS terms (non-commercial research) |
| terrain | Copernicus DEM GLO-30 | resampled to 25 m, EPSG:3035 | free with attribution |
| land cover | ESA WorldCover 2021 (10 m) | six model classes | CC BY 4.0 |
| soil | ISRIC SoilGrids 250 m | texture, organic carbon, bulk density, coarse fragments -> water retention by pedotransfer | CC BY 4.0 |
| reservoirs, water use, minimum flows, transfers | Povodí Moravy: dam pages, water-balance reports 2014-2025, reservoir portal; MŽP Dunaj-Dyje study package | see `data/human/README.md` | public documents; pmo.cz robots.txt disallows AI crawlers - downloaded once, slowly, on the owner's instruction |
| water use by sector 1980-2025, public supply statistics | Ministry of Agriculture, yearly report on water management ("Modrá zpráva") and yearbook of water supply and sewerage; Czech Statistical Office (ČSÚ), water supply and sewerage series 1989-2025 | `data/human/use_history/README_use_history.md` | public documents and open data; values before 1998 for the national series read off the report's charts (marked estimated) |
| population of every municipality 1961-2025 | ČSÚ: Historický lexikon obcí 1869-2011, yearly counts 2014-2025, demographic database of municipalities; GlobPOP and HYDE 3.3 (Zenodo, CC BY 4.0) for the Austrian and Slovak parts and the pattern inside municipalities | `data/human/population/README_population.md` | ČSÚ open data; municipality territories reconstructed from a point and the official area, because boundary polygons were not reachable |
| wells and unregistered use | Czech Geological Survey yearly reports (Geofond counts), ČSÚ census 2011 and 2021 (dwellings by water source), completed dwellings 1997-2024, published statements on the drilling boom | `data/human/wells/README_wells.md` | counts are quoted; the volumes are our estimates with a low, central and high case |
| recorded boreholes and wells | Czech Geological Survey map service (mapy.geology.cz, layer Vrty) | 163,704 objects in the units, of which 21,567 water wells with year, depth and type; base-flow map 1991-2020 per unit (`data/human/wells/`) | public map service; about 9 % of the wells in use |
| forest area, clear-cuts, stock, age, species | data store of the national forestry institute (ga.nli.gov.cz and its map-tile servers), forestry reports of the Ministry of Agriculture | forest 1950 and 2022, bark-beetle clear-cuts by season 2018-2024, felling detection 2003-2018, plans of small owners (111 plans), national stock, age and felling series (`data/veg/forest/`) | no licence stated; areas counted from rendered map tiles, about ±10 % |
| tree-cover loss by catchment and year | Hansen Global Forest Change v1.13 | share of each unit that lost tree cover, 2001-2025 (`data/veg/forest/gfc_loss_units.parquet`) | CC BY 4.0 |
| climate projections | CMIP6 via Pangeo (Google Cloud) | daily pr, tas, tasmin, tasmax, 1950-2100; 34 model runs for SSP2-4.5 and 36 for SSP5-8.5 downloaded, 33 + 35 used (KIOST-ESM excluded: its archived temperature is wrong). One run per model; for ACCESS-CM2 (SSP5-8.5) and CESM2-WACCM the historical and scenario parts come from different ensemble members | CMIP6 terms (CC BY 4.0 for most models) |
| tile drainage | MZe map of main drainage facilities (WMS `MELIORACE_WMS`, mze.gov.cz) | drained areas rasterised to 25 m; 121,757 ha in the Morava sub-basin (register: 122,034 ha) | public map service |
| planned reservoirs | Generel LAPV 2020 (MZe) | 33 protected sites in the basin with volume, flooded area, catchment (`data/human/lapv_sites.csv`) | public document |
| crop areas and yields | ČSÚ figures in the MZe crop outlook reports and the yearly report on agriculture; FAOSTAT (Zenodo mirrors) | Czech lands by crop 1982-2025 (cereals) and 1989-2025 (other crops); Czechoslovakia 1961-1992; Austria, Slovakia; regions only 2017-2024 (`data/veg/README.md`) | public documents; FAOSTAT CC BY 4.0 |
| leaf area from satellites | GIMMS LAI4g V1.2 (Zenodo), PKU GIMMS NDVI | half-monthly, 1/12 degree, 1982-2020 (`data/veg/README_gridded.md`) | CC BY 4.0 |
| land-use history | HILDA+ v2b (Zenodo) | yearly land use at 1 km, 1960-2020; CORINE 2000-2018 and Hansen forest loss 2001-2025 for checks | CC BY 4.0 |
| other leaf-area records | GLOBMAP V3, MUSES (MODIS), NOAA CDR | 1981-2023, 2000-2019, 1981-2026; for cross-checks, not used in the model. NOAA CDR has sensor breaks in 2001 and 2014 | see `data/veg/README_gridded.md` |
| reservoir operation | Povodí Moravy water-balance reports and press releases; MŽP Dunaj-Dyje study; ČHMÚ gauges at dams | Vranov dispatch graph; level and volume on the first of each month 2020-2025 for 26 reservoirs; daily inflow and outflow at dams; extraordinary operations by year (`data/human/README_operation.md`) | public documents |
| cross-check sets | CAMELS-CZ, LamaH-CE, Caravan/GRDC, EStreams | catchment forcing and flow for comparison | CAMELS-CZ licence unclear (treated as non-commercial), EStreams CC BY-NC |

## Used for the health plan (December 2026)

Tables are in `data/health/<folder>/`, each with a README that lists links, units and gaps. Raw files are not in git.

| what | source | content | licence / note |
|---|---|---|---|
| official state of 279 water bodies, goals, money | Ministry of Agriculture: Danube plan 2021-2027, draft 2027-2033; HEIS VÚV outlines; draft plans of the Morava and Dyje sub-basins on pop.pmo.cz (`status`) | classes, reasons, exceptions, programme | public documents; pop.pmo.cz asks AI crawlers to stay out: eight single files were taken, nothing more will be |
| water quality | ČHMÚ open data 1963-2008; Povodí Moravy open data 2002-2025; Zenodo 4915815, discharges of sewage works 2002-2018 (`quality`) | phosphorus, nitrogen, oxygen, soot compounds, temperature | CC BY 4.0; Povodí Moravy open data |
| weirs, dams, fish passes | ZABAGED, DIBAVOD (`barriers`) | 6,333 points; under half of all barriers | free with source named |
| shape of streams, flood plain, bank trees | ČÚZK DMR5G lidar terrain, ZABAGED, ESA WorldCover (`channels`) | straightness, cut-off flood plain, 749 of 798 lidar windows | free with source named; about 830 MB were read from the ČÚZK service |
| landslides, protected land, springs, forest owners | Czech Geological Survey, ZABAGED, NLI (`constraints`) | where a measure must not go | open map services, licence partly not stated |
| field blocks, drainage, erosion | LPIS and drainage register of the Ministry of Agriculture; SoilGrids; Zenodo 3660940, 20825203 (`soils`) | 98,426 blocks, soil loss on 25 m | open data; C factors of crops typed from memory of the Czech handbook |
| unit prices | Czech subsidy catalogues, tenders, studies (`costs`) | low, usual, high in 2024 crowns | quoted with source |
| effects of measures | studies and data sets, open ones stored under `data/raw/evidence` (`evidence`) | ranges used in `voda/model/health.py` | 27 rows read as search extracts only |
| finished restorations | reports, articles, press (`examples`) | 68 rows, 48 read as search extracts only | quoted with source |
| home heating | ČSÚ census 2021, per municipality (`air`) | homes on coal, wood, gas | open data of the ČSÚ |
| soot deposition | VÚV report SS01010231 on heis.vuv.cz; ČHMÚ emission share of homes (`air`) | background to the test of soot compounds | public report, cite |
| places seen without flow 2000-2023 | map in the EKOSVÝST report, VÚV and Masaryk University 2026 (`drying`) | 152 places in the basin read off the picture, error about 500 m | our reading of a published figure; cite the report |
| effect of bank trees on drying streams | "Dry and Exposed", Freshwater Biology 2026, doi 10.1111/fwb.70212 | 16 Czech streams | CC BY |
| value of lost soil | Ministry of Agriculture, report on soil 2018, p. 30 | 201 + 655 CZK per tonne | public document |

## Not obtained, and what stands in

| wanted | why not | stand-in |
|---|---|---|
| point data of the EKOSVÝST map of drying places; loggers of small streams | only the picture is published | points read off the picture |
| critical load and home heating by water body from the authorities | not published by body | census 2021 against failing bodies (own test) |
| yields and side costs of soil care on Czech farms | no public series | range from foreign trials and Czech subsidy catalogues |
| OpenStreetMap waterways abroad (Overpass, Geofabrik) | connections reset by the network proxy even after allow-listing | DEM-derived streams with density matched to Czech neighbours |
| Slovak gauges and stations (SHMÚ) | host not reachable | E-OBS pseudo-stations; no Slovak discharge used |
| Austrian open-data portal (data.gv.at) | host not reachable | eHYD directly |
| operating manuals and dispatch graphs of the reservoirs (Povodí Moravy) | not public, except the graph of Vranov; obtainable on request under the freedom-of-information act (106/1999 Sb.), titles listed in `data/human/README_operation.md` | rules fitted to measured outflow and storage (METHODS, section 4) |
| crop areas by district or region before 2000; Austrian and Slovak regional series | not yet collected from ČSÚ (reachable since December 2026); Eurostat, Statistik Austria and the Slovak office refused by the network proxy | national series with the regional crop pattern of 2017-2024 held constant |
| theses on the dispatch graphs of Vír and Vranov, ČEZ pages on Dalešice | hosts refused by the network proxy | fitted rules |
| well yields and water levels (Czech Geological Survey, paid database on app.geology.cz) | host refused by the network proxy | well locations, year and depth from the public map service |
| forest by stand and year, forest-health maps 1984-2017 (national forestry institute) | stand-level service timed out; tile server with an expired certificate | national series; satellite tree-cover loss |
| water-law permits for wells by year | not published; obtainable from the water authorities under act 106/1999 Sb. | indirect indicators (registrations of geological works, new family houses) |
| abstractions by sector in the Povodí Moravy area before 1998; any figures before 1980 | report editions not found; none published | national course of each sector 1980-1997; assumed rise 1961-1979 |
| per-user abstraction register (HEIS VÚV, all users) | not downloadable | named users above 500,000 m³/yr from the water-balance reports; remainder spread over built-up land |
| storage zones and operating rules of planned reservoirs | not published | total volume quoted from the Generel LAPV; 5 % dead, 80 % active, 15 % flood space assumed |
| aquifer properties (GLHYMPS, IHME1500) | hosts not reachable | hydrogeological regions of ČHMÚ as groups |
| NEX-GDDP-CMIP6 in full | about 4 TB of global files | raw CMIP6 with own bias adjustment; a sample of NEX years for cross-checking |

To replace a stand-in with the real data: put OSM waterways in `data/raw/osm/` and rerun `python -m voda.prep.reaches`.
