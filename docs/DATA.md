# Data

Raw downloads are not in git (about 22 GB under `data/raw/`, rebuilt by the downloaders).
What is in git: the model set-up (`data/model/`), the human-system tables (`data/human/`)
and results (`data/results/`).

    python -m voda.download.chmi  gis hydro natural char products gw climate yearbooks hourly
    python -m voda.download.dibavod ; python -m voda.download.ehyd ; python -m voda.download.foreign
    python -m voda.download.grids ; python -m voda.download.pm ; python -m voda.download.cmip6 all

## Used in the model

| what | source | content | licence / note |
|---|---|---|---|
| discharge | ČHMÚ open data (opendata.chmi.cz) | 225 gauges in the basin, daily flow and stage, full records | CC BY 4.0 |
| naturalised flow | ČHMÚ | monthly, 191 stations, 1979-2025 | CC BY 4.0 |
| flow characteristics | ČHMÚ | published Qa and M-day flows 1991-2020 | CC BY 4.0 |
| groundwater | ČHMÚ | 1,128 boreholes and springs in the domain, levels and yields | CC BY 4.0 |
| climate stations | ČHMÚ | 1,063 stations in and around the domain: precipitation, temperature, snow, humidity, wind, sunshine, radiation, pan evaporation | CC BY 4.0 |
| catchments, HGR | ČHMÚ GIS geopackages | 4th-order catchments with topology, dams, gauges, hydrogeological regions | CC BY 4.0 |
| streams, canals, reservoirs | VÚV DIBAVOD, HEIS | A02 streams 1:10 000, A04 drainage canals, A05 reservoirs, U_TOKJ | VÚV terms (free use with attribution) |
| Austrian gauges and stations | eHYD (ehyd.gv.at) | 11 discharge gauges, precipitation and temperature stations | **redistribution restricted**: the downloader is published, not the data |
| gridded climate | E-OBS v34.0e | rr, tg, tn, tx, hu, fg, qq, pp; used as pseudo-stations abroad | E-OBS terms (non-commercial research) |
| terrain | Copernicus DEM GLO-30 | resampled to 25 m, EPSG:3035 | free with attribution |
| land cover | ESA WorldCover 2021 (10 m) | six model classes | CC BY 4.0 |
| soil | ISRIC SoilGrids 250 m | texture, organic carbon, bulk density, coarse fragments -> water retention by pedotransfer | CC BY 4.0 |
| reservoirs, water use, minimum flows, transfers | Povodí Moravy: dam pages, water-balance reports 2014-2025, reservoir portal; MŽP Dunaj-Dyje study package | see `data/human/README.md` | public documents; pmo.cz robots.txt disallows AI crawlers - downloaded once, slowly, on the owner's instruction |
| climate projections | CMIP6 via Pangeo (Google Cloud) | daily pr, tas, tasmin, tasmax, 1950-2100, SSP2-4.5 and SSP5-8.5 | CMIP6 terms (CC BY 4.0 for most models) |
| cross-check sets | CAMELS-CZ, LamaH-CE, Caravan/GRDC, EStreams | catchment forcing and flow for comparison | CAMELS-CZ licence unclear (treated as non-commercial), EStreams CC BY-NC |

## Not obtained, and what stands in

| wanted | why not | stand-in |
|---|---|---|
| tile-drainage register polygons (MZe/ZVHS, eagri.cz, meliorace.vumop.cz) | hosts not reachable from this environment | farmland within 481 m of mapped drainage canals, scaled to the published 122,034 ha (`voda/prep/drainage_proxy.py`) |
| OpenStreetMap waterways abroad (Overpass, Geofabrik) | hosts not reachable / connection resets | DEM-derived streams with density matched to Czech neighbours |
| Slovak gauges and stations (SHMÚ) | host not reachable | E-OBS pseudo-stations; no Slovak discharge used |
| Austrian open-data portal (data.gv.at) | host not reachable | eHYD directly |
| reservoir operation records and dispatch graphs (Povodí Moravy) | not public | generic rule from quoted volumes and limits |
| per-user abstraction register (HEIS VÚV, all users) | not downloadable | named users above 500,000 m³/yr from the water-balance reports; remainder spread over built-up land |
| Generel LAPV volumes, Vlachovice design | mze.gov.cz and project sites not reachable | illustrative sizing (30 % of mean annual inflow) |
| NEX-GDDP-CMIP6 in full | about 4 TB of global files | raw CMIP6 with own bias adjustment; a sample of NEX years for cross-checking |

To replace a stand-in with the real data: put drainage polygons in
`data/interim/drainage_poz.gpkg` and rerun `python -m voda.prep.attrs units reaches`;
put OSM waterways in `data/raw/osm/` and rerun `python -m voda.prep.reaches`.
