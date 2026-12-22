# data/veg/forest: forest data from the NLI "Datový sklad" (ga.nli.gov.cz/DsNli) and MZe forest reports

Why this folder exists: the Morava model under-predicts the 1961-1990 → 2011-2025 runoff decline. Observed change
is -28 % mean flow and -31 % Q355; modelled change is -20 % and -24 %. That leaves about 11 of ~155 mm/yr
unexplained, and the shortfall is nearly uniform over 96 gauges. Crops, LAI greening, land cover, reservoirs, water
use and wells were already tested and found too small. This folder collects what the national forest institute
(NLI, formerly ÚHÚL) publishes that could bear on forest evapotranspiration, and judges it.

* Code: `voda/prep/forest.py` handles download and tile parsing. `voda/prep/forest_curated.py` holds quoted national
  series. `voda/prep/forest_tables.py` writes the CSVs.
* Raw files are in `data/raw/forest/` (42 MB in total; treated as untrusted and parsed with `python -I`).
* The CSV conventions are those of `data/human/README.md`. Columns are
  `area, year, variable, value, unit, source, quality, note`. `source` gives a URL plus page/table, with 1-based PDF
  pages. `quality` is `quoted`, `derived` or `estimated`. Nothing is invented; a missing number is left out.
* Retrieved: 2026-12-08. User agent `voda-morava-research/0.1`. Requests were sequential with a 0.7-1 s pause.
  No robots.txt exists on any NLI host (404), and no terms or licence text is given in the service capabilities or
  in the app. NLI data are generally presented as open data, but that is an unverified recollection: check before
  redistributing.

---

## (a) Service map

`https://ga.nli.gov.cz/DsNli/<App>/` is a single Vue 2 / Vuetify single-page app (the "Datový sklad NLI"). The
path picks the application from a config embedded in the bundle; a saved copy is
`data/raw/forest/nli/api/appconfig.json`, with `compositions.json` and `mapbase.json`. The host root returns 403.

| App path | Title | Content |
|---|---|---|
| `/DsNli/Iles/` | Informace o lese | Stand-level forest map (ISLH/LHP data) by year, ownership, categorisation, PUPFL. |
| `/DsNli/Lho/` | Lesní hospodářské osnovy | LHO (guidelines for owners < 50 ha): valid units and their summary tables. |
| `/DsNli/Mmp/`, `/MmpN/` | Lesnické projekty | Project layers: paleo forest history `bhist_*`, Krkonoše/Šumava bark-beetle series, fishing. |
| `/DsNli/Oprl/`, `/Oprlst/` | Oblastní plány rozvoje lesů | OPRL regional plans: forest types, vegetation zones, functions, water protection, spruce climate threat. |
| `/DsNli/Dpz/` | Dálkový průzkum Země | Remote-sensing products: bark-beetle map, felling detection, tree cover 1950-2022, species, LAI, NIL3 rasters, forest health 1984-2017. |
| `/DsNli/Pohr/` | Potenciální ohrožení lesa | Threat layers (Iles `bovs`, `smvh`, `smzv`, `smzt`). |
| `/DsNli/Mysl/`, `/Ryby/` | Hunting grounds, fishing districts | Not relevant. |
| `3d`, `Archiv`, `Ssl`, `NahlizeniDoKn` | Disabled from path | `Ssl` (state administration) is login-only at `mze.gov.cz/ssl/app/uhul/DsUhul` (OAuth redirect). `NahlizeniDoKn` goes through eagri.cz to the same login. Not used. |

### Back-end services used by the app (all found in the JS bundles)

| Host / endpoint | Type | How it works | Reachable |
|---|---|---|---|
| `https://gp.nli.gov.cz/DsNli.Lhpo.Service/LhpoService.svc` | WCF, JSON over GET | WSDL saved (`LhpoService.wsdl`). Operations: `SeznamDs`, `DsSeznamLhc?Jid=islh_lhc_data` (376 LHO, all of type "osnova", plans 2014-2025, with kraj/ORP/PLO/k.ú.), `LhcTab?Jid=islh_lhc_data-<U_JID>&Tab=<t>` (HTML summary tables: 0 basic, 1 categories, 2 categories × age degree, 3ab species × age degree, 3c species summary, 4, 5a, 5b, 6 cadastral units), `LhcGml`, `JprlVypis`, `Bbox*`, `Suggest*`, `DsCis` (code lists). | yes |
| `https://gp.nli.gov.cz/ws.Map/ServiceMap.svc` | WCF, JSON | `MapLegend?Jmeno=<legend>` returns the HTML legend and method text (saved in `api/legend/`). `BboxDpz?Typ=DETE|KURO` returns object IDs only. Other operations: `BboxHonitby`, `BboxLhpoVyst`, `BboxMmp`, `BboxOprl`, `BboxRyby`, `GmlMmp`, `OprlMbr`, `Suggest*`. | yes |
| `https://gp.nli.gov.cz/wfs_iles/service.svc/get` | WFS 2.0 | 176 feature types `iles_{majd,etaz,zakm,hsci,smpo,smsk,pupf,hotv,stpt,npch,etat,katu}_{year}`. Years: majd/etaz/zakm/hsci 2011-2025 (plus 2007-08); pupf 2006-2025; stpt/smpo/smsk 2013-2025; the rest 2014-2025. Also `smzt_2018`, `smzv_2018`, `smhs_2018`, `smvh_2019`, `bovs_2018`. Capabilities are saved. `DescribeFeatureType` and `GetFeature` timed out or returned "RPC failed", so this service was unusable from here. | caps only |
| `https://gp.nli.gov.cz/wfs_mmp/service.svc/get` | WFS 2.0 | `Podk_*`, `RYBY_*`, `bhist_mapa01-09` (forest history in 250-year steps back to 750 AD), `bhist_hexes_cr`, `KrvcSouse`, `demo_*`. | caps |
| `https://gp.nli.gov.cz/wfs_uhul/service.svc/get` | WFS 2.0 | `mysl_honi`, `KrvcSouse_1991-2022` (NP Šumava only), older `iles_*` up to 2022. | caps |
| `https://gp.nli.gov.cz/wms_dpz/wmservice.aspx` (also `gp1.nli.gov.cz`) | WMS 1.3 | `RajonizaceKu`, `DetekceTezeb` (yearly sublayers 2003-2019), `DrevinnyPokryv` (+ classes), `DrevinnyPokryv1950`, `OkrajeLesa_1950`, `RustoveFaze`, `KurovcovaMapa` (old sublayers 2020-21). CRS EPSG:5514/32633/3857/4326; maximum 1920×1200. Output is anti-aliased with labels, so it is not usable for counting pixels. | yes |
| `https://gp.nli.gov.cz/wms_uhul/wmservice.aspx`, `wms_mysl` | WMS | `Kategorizace_lesu_last` (forest categories, including 31a water-source protection and 32e soil/water protection); hunting. | yes |
| `https://gpc.nli.gov.cz/tiles/mercator/<layer>/{z}/{y}/{x}.png|webp` and `.../maptiles/mercator/oprl/...` | static XYZ tiles | The app writes `{-y}`, but these tiles are plain XYZ (`z/y/x`, y counted from the top; verified). PNG tiles have a clean palette; WebP tiles are lossy. | yes |
| `https://apollo.nli.gov.cz/wmts_dpz/service.svc/static/r/<hash>/transparent/GoogleMapsCompatibleExt:epsg:3857/{z}/{y}/{x}`, plus `wmts_zsl`, `wmts_cir`, `wmts_ndsm` | WMTS-like static tiles | Used for the species, LAI, NIL3, CIR, nDSM and health layers. One backend intermittently presents an **expired TLS certificate**. Requests were simply retried and verification was never bypassed. `wmts_zsl` capabilities could not be saved. | intermittent |
| `https://geoportal.nli.gov.cz` | — | Root returns 403. `/arcgis/rest/services`, `/ArcGIS/rest/services` and `/geoserver/web/` return 404. | no service found |
| External layers used by the app | — | CENIA geoserver (`gis.cenia.cz`), ČÚZK (`ags.cuzk.cz`), VÚGTK military mapping (`chartae-antiquae.cz`). | proxy 403 |

---

## (b) Dataset inventory (forest-hydrology view)

The relevance column scores usefulness for the runoff gap: H = high, M = medium, L = low, – = none. The
"Obtained" column says what was downloaded.

| Dataset (app → layer) | What / variables | Spatial unit | Time | Format / access | Relevance | Obtained |
|---|---|---|---|---|---|---|
| Dpz → Kůrovcová mapa (PlanetScope, state 08/2024) | Conifer clear-cuts (holiny) per season (Sep of previous year to Sep): 2018/19, 19/20, 20/21, 21/22, 22/23, 23/24 (to 08/2024); dry conifers 08/2024; fire 09/2022 | ~3 m raster, rendered | 2019-2024 | WebP tiles `gpc.../dpze/kuro/2024_08/` (z12 used); legend `DpzeKurovcovaMapa` | **H** (calamity ET loss, works against the gap) | yes, z12, whole basin |
| Dpz → Detekce těžeb | Clear-cuts and thinned stands (řediny) from aerial nDSM differences; Sentinel-2 from 2016 | raster | 2003-2019 (survey cycles 2003-05, 06-08, 09-11, 12-13, 2014; yearly 2015-2019) | PNG tiles `DPZE/DETE/2019`; WMS | **H** (pre-calamity baseline clear-cut rate) | yes, z12 |
| Dpz → Dřevinný pokryv 1950 / 2016 / 2019 / 2022 | NIL2 classes: Les, other land with trees, linear stands, small patches 0.25-0.5 ha, solitary trees. 1950 is from historical aerial photos and has one class | raster | 1950, 2016, 2019, 2022 | PNG tiles `DPZE/DRPO/<yr>`; WMS | **M** (forest area change) | 1950 and 2022, z11 |
| Dpz → Lesní dřeviny 2017 / 2019 / 2022 | Sentinel-2 species: spruce, pine, beech, oaks, other broadleaved, felling, mixed, plantation, dwarf pine. Stated accuracy SM 95 %, BK 74 %, DB 73 %, BO 71 % | 10 m raster, rendered | 2017, 2019, 2022 | Lossy WebP tiles on apollo | M (species shift) | 2017 and 2022 at z11, **not tabulated** (see (c)) |
| Dpz → Index listové plochy (LAI) and its difference maps | Forest LAI classes 0-1, 1-2, 2-3, 3-4, >4 (Sentinel-2 wetness + neural network); difference maps 2016/17 → 2020/21 | raster | 2015-2021, yearly | apollo tiles; legend `DpzeIndexListovePlochy` | **H** for the model's forest LAI factor, but only since 2015 | no (apollo outages; classes too coarse for a trend) |
| Dpz → Růstové fáze 2015 / 2022 | Growth phases from nDSM | raster | 2015, 2022 | tiles; legend `DpzeRustoveFaze2022` | M | no |
| Dpz → NIL3-based rasters (2019) | Biomass, age, DBH, basal area (0-60 m²/ha), volume (0-800 m³/ha), height (0-35 m) | raster | ~2019 | apollo tiles; legends `DpzeNli3*` | M (a single date, no trend) | no |
| Dpz → nDSM height, CIR orthophoto, Krajinný pokryv 2015, jehl./list. 2017, převážně jehličnaté 2019, C/N 2023 | Canopy height, imagery, cover, conifer/broadleaf, soil C/N | raster | single dates | apollo tiles | L-M | no |
| Dpz → Zdravotní stav lesů (wmts_zsl; Landsat, STOKLASA + ÚHÚL) | (A) damage/mortality 1984-2017; (B) conifer defoliation 1984-2012; (C)-(F) development, threat, trend, dynamics; FII 2013-2017 (mean, dispersion, trend, dynamics); prognosis 2018 | 30 m raster, rendered classes | **1984-2017** | apollo `wmts_zsl` | **H** in principle: the only forest-condition series reaching back towards the reference period | no (`wmts_zsl` unreachable or cert errors; class maps, not time series) |
| Dpz → Meliorované plochy | Liming and fertilisation 1993-2020 (**not drainage**) | polygons | 1993-2020 | tiles | L | no |
| Dpz → VÚLHM drought compensation | Areas paid for drought calamity | polygons | 2017-2025 | tiles | L | no |
| Iles WFS (`iles_*_<year>`) | Stand-level: ownership (majd), stand layers with species/age/stock (etaz), categories (zakm), management sets (hsci), PUPFL (pupf), forest types (stpt), protected areas, cadastral units | stand polygons | 2006/2011-2025 | WFS 2.0 (bulk geodata) | **H** (stand age/stock/species by year, 2011-2025 only) | no: WFS failed, and bulk stand geodata were out of scope |
| Iles → Kategorizace lesů (`wms_uhul`) | Forest categories incl. 31a (water-source protection zone I), 32e (soil/water protection) | stand | current | WMS | L | no |
| Lho → LhpoService `LhcTab` | Per-LHO summary tables: species areas, stock (m³ u.b.), site index, age degrees, clear-cut area ("(99) Holina") | LHO unit (forest of small owners, often a whole ORP) | plans valid 2014-2025 (one snapshot per unit, at plan start) | JSON-wrapped HTML | M (small-owner forests only; snapshot) | **yes**: tabs 0, 3ab, 3c for 168 LHO in 6 kraje |
| Oprl → `PMAP`, `LVST` (vegetation zones), `CHSO`, `LTYP` (typology), `ZLES`, `OLES`, `OPRI`, `OVOD` (water protection), `OPUD`, `RZDR`, `SFUN` (functions), `MYSL`, `POSP` (spruce threat from climate change), `PSOU`; old typology 2017-2024 | Static site and plan layers | polygons | plan periods | tiles `maptiles/mercator/oprl/` | L (static, no trend) | no |
| Mmp → `bhist_mapa01-09`, `bhist_hexes_cr` | Forest history in 250-year steps to 750 AD | hexes | historical | WFS | – | no |
| Mmp/wfs_uhul → `KrvcSouse` | Bark-beetle polygons, NP Šumava 1991-2022 | polygons | 1991-2022 | WFS | – (outside the basin) | no |
| Mysl, Ryby, Pohr | Hunting, fishing, threat | — | — | WFS/WMS | – | no |

National statistics used to fill the long series come from outside the app, from MZe reports (PDFs on mze.gov.cz,
reachable): the *Zpráva o stavu lesa a lesního hospodářství* for 2015, 2018, 2020 and 2024, and the NIL2 results
(2015).

---

## (c) What was downloaded and the CSVs

### Reproduce

```
python3 -I voda/prep/forest.py tiles kuro dete drpo1950 drpo2022 ledr2017 ledr2022   # ~2,300 tiles, cached, ~40 min
python3 -I voda/prep/forest.py parse      # -> data/raw/forest/nli/tiles/_parsed_areas.csv
python3 -I voda/prep/forest.py lho        # LHO list + LhcTab 0/3ab/3c for kraje CZ063 064 071 072 080 053 (504 files)
python3 -I voda/prep/forest.py lhoparse   # -> data/raw/forest/nli/lhpo/_lho_3c_parsed.csv
python3 -I voda/prep/forest_tables.py     # -> data/veg/forest/*.csv
```

Downloads are cached, so a rerun only fetches missing tiles; this is how the apollo outages were filled. The final
state has 0 missing tiles for every layer.

### How the tile method works

Each zone is rasterised onto every XYZ tile and the pixels are classified by nearest legend colour. Thresholds:
alpha ≥ 128; colour distance < 12 for PNG tiles and < 60 for WebP tiles. Ground area per pixel is
(Mercator pixel size × cos lat)².

* Kůrovcová mapa tiles hold the legend colour drawn solid; the legend shows it at 50 % opacity.
* The 1950 tree-cover layer has a single class, orange RGB 239,121,10. This was verified from the tile palette.
* Zones are built from DIBAVOD A09 (RAD_II 410-413 = Morava, 414-417 = Dyje) **clipped to Czechia**. The DIBAVOD
  polygons also include the Austrian and Slovak parts (24,098 km² unclipped versus 20,689 km² in CZ), and NLI covers
  CZ only. Kraj zones come from NUTS 2021 1:3M, so borders are coarse.
* Resolution: z12 is ~25 m pixels (~38 m at the equator, scaled by cos 49°); z11 is ~50 m. Small or narrow cuts are
  under- or over-counted at the edges. Treat the numbers as ±10 % or so (estimated).

The **Sentinel-2 species tiles (`ledr2017`, `ledr2022`) were downloaded but are not tabulated**. They are lossy
WebP, and at z11 the class colours blend. This creates spurious classes: tens of kha of "dwarf pine" in lowland
Dyje, near-white "other", and a spruce area that rises from 2017 to 2022 despite the calamity. Using them would need
z13 or higher (16 times more tiles) or the source rasters.

### CSV files

| File | Rows | Content |
|---|---|---|
| `growing_stock.csv` | 207 | National growing stock 1930-2024 (ZZ24 Tab. 4.5.1), increments 1950-2024 (Tab. 4.5.3), mean increment at harvest age, NIL1 vs NIL2 stock by species, and derived stock per ha of stocked land 1950-2024. |
| `age_classes.csv` | 263 | National age-class areas 1950-2024 (including class 0 = clear-cut), mean age by species, rotation period 1920-2024, stocking by age degree. |
| `felling.csv` | 103 | National felling and salvage felling by cause, 2000-2024 (MZe reports). |
| `clearcut_regeneration.csv` | 422 | National regeneration, tending and planting shares, 2000-2024. **Basin, sub-basin and kraj clear-cut areas** from the bark-beetle map (2019-2024, ha and % of 2022 forest) and from felling detection (2003-2019). |
| `forest_area.csv` | 176 | National forest land 2000-2024, kraj land table 2024, NIL forest area. **Basin, sub-basin and kraj tree cover 1950 and 2022** (DRPO). |
| `species_area.csv` | 73 | LHO aggregates (core kraje): species area and stock shares, stock per ha, clear-cut share, also split by plan-start period. |

---

## (d) Ranked assessment: can anything here explain the missing ~11 mm/yr?

Basin numbers below are verified from the CSVs; mechanisms and magnitudes are **inferred**. Literature figures
marked "recollection" were not re-checked in this task and are not in any CSV.

Basin facts (Czech part, 20,671 km²):
* Forest ("Les", DRPO 2022): **829 kha = 40.1 %** of the basin (Morava 44.1 %, Dyje 36.7 %).
* Forest in 1950 (DRPO 1950): 761 kha = 36.8 %.
* Bark-beetle-map clear-cuts, summed over 6 seasons 2018/19-2023/24: **116.8 kha = 14.1 % of the 2022 forest = 5.65 %
  of the basin**.
  * By season: 28.6, 25.8, 17.2, 5.8, 22.2 and 17.1 kha.
  * By sub-basin: Dyje 78.7 kha, Morava 38.1 kha. Vysočina-in-basin alone: 46.1 kha.
* Pre-calamity clear-cut detection (felling detection): 2003-2014 summed 60.7 kha (≈5 kha/yr, a lower bound); 2015 4.0;
  2016 4.7; 2017 10.0; 2018 14.4 kha.
* LHO (small-owner forests, core kraje, 111 units, 139 kha): 257 m³/ha; spruce 43.9 % of area / 54.3 % of stock;
  clear-cut 4.8 % of area.
  * By plan start, as different units in each period: 2014-18 holina 1.7 %, spruce 55.7 %, 301 m³/ha; 2019-21
    5.0 %, 45.7 %, 254 m³/ha; 2022-25 7.7 %, 29.6 %, 216 m³/ha.

National trends that set the 1961-90 vs 2011-25 contrast (all in the CSVs):
* Derived stock per ha of stocked land: 1960 141, 1970 173, 1980 208, 1990 218, 2000 244, 2010 262, 2020 268,
  2024 260 m³/ha. Period means are roughly 185 versus 263, about +40 %. Part of the early rise is a change of
  inventory method.
* Mean age of all species: 1970 54, 1990 60, 2010 64, 2020-24 65 years.
* Clear-cut (age class 0) area nationally: 1970 18.6, 1980 19.8, 1990 40.6, 2010 28.1, 2020 38.5, 2024 66.7 kha.
* Current increment: 3.8 m³/ha·yr in 1950 to 8.5 m³/ha·yr in 2024 (total 9.2 to 21.9 mil. m³/yr).

Ranking:

1. **Calamity clear-cuts and dieback of spruce, 2018-2025. Direction: more runoff, so they work AGAINST the gap.**
   * Mechanism: a cleared spruce stand loses canopy interception (recollection: roughly 25-35 % of gross
     precipitation for spruce) and most transpiration for a few years, until ground vegetation and young trees
     recover.
   * Order of magnitude, with these assumptions:
     * The ET reduction on a fresh clear-cut, relative to mature spruce, is 100-250 mm/yr, decaying over about 5
       years.
     * The excess cutting over the pre-calamity rate is about 14-15 kha/yr (19.5 kha/yr in 2019-24 versus ~5 kha/yr
       before).
     * That gives a steady-state excess of young open area of ~50-70 kha, i.e. 2.5-3.5 % of the basin.
     * Result: **+2.5 to +9 mm/yr of basin runoff in 2020-2025**, or **+1 to +4 mm/yr on the 2011-2025 mean**
       (effective in about 7 of 15 years).
     * Local effect is larger: Vysočina-in-basin had 12 % of its land area cut.
   * Recollection, not checked: Bosch & Hewlett-type syntheses give roughly +40 mm/yr per 10 % of a catchment's
     conifer cover removed in the first years, which is consistent with the range above.
   * Implication: if the model's forest leaf-area factor does not drop on these areas, the true "missing ET
     increase" elsewhere is **~12-15 mm**, not 11.
   * In the 6-class model, either:
     * move the clear-cut area from forest to a "clear-cut/young forest" state, using
       `clearcut_regeneration.csv` (`bark_beetle_map_*_pct_of_forest2022` by season and kraj) with a 3-6 year
       linear recovery; or
     * lower the forest LAI factor by (cumulative recovering clear-cut fraction) × (1 - LAI_cut / LAI_forest).
   * The 1961-90 baseline also had ordinary clear-felling of ~0.6-0.8 %/yr of forest (national age class 0 of
     19-40 kha). Only the excess should enter.

2. **Older, denser forest (stock +40 %, mean age +5 to 10 years). Direction: less runoff, so it works FOR the gap.
   Magnitude unquantifiable from this service.**
   * Mechanism: more needle and leaf biomass and deeper rooting may raise interception and dry-period
     transpiration.
   * However, stand ET of closed canopies largely saturates above LAI ~4. Older stands transpire about as much as,
     or less than, middle-aged ones (recollection).
   * The stock rise per ha is partly a method change.
   * Current increment per ha (national, `growing_stock.csv`): 1970 5.8, 1980 6.7, 1990 6.6, 2000 7.7, 2010 8.2,
     2020 8.7 m³/ha·yr, i.e. about +30 % from the 1961-90 to the 2011-25 period. Faster growth suggests more
     carbon uptake and therefore more transpiration, unless water-use efficiency rose in step (CO2, N deposition;
     recollection: forest WUE is commonly reported to have risen by 20-30 % since the 1960s). So the increment
     rise is not by itself evidence of higher ET.
   * Plausible range: 0-20 mm/yr extra forest ET, i.e. **0-8 mm/yr** of basin runoff at a 40 % forest share. The
     upper end is speculative.
   * The model's LAI greening test (-2.2 mm) probably already captures the satellite-visible part.
   * In the model: an optional multiplier on forest interception capacity that scales with national stock per ha
     (`growing_stock.csv`, `growing_stock_per_ha_stocked_derived`). Treat it as a sensitivity test, not a
     calibrated term.

3. **Forest area increase. Direction: less runoff, so it works for the gap. Small.**
   * DRPO 1950 → 2022: +68 kha = +3.3 % of the basin. The methods differ: 1950 is a single class from old photos.
   * The national forest land cadastre grew 2000 → 2024 by +45.8 kha (+1.7 %).
   * Between the two 30-year periods the basin likely gained ~1-2 % in forest share (inferred).
   * With 100-200 mm/yr more ET for forest than for arable or grassland, that gives **-1 to -4 mm/yr**.
   * The caller's land-cover test should already include this. DRPO offers an independent check on the forest
     class area per zone (`forest_area.csv`, `tree_cover_forest`).

4. **Species shift away from spruce. Direction: more runoff, so it works against the gap. Small.**
   * Spruce's share of artificial regeneration fell nationally from 43.3 % (2000) to 30.7 % (2020)
     (`clearcut_regeneration.csv`). A national spruce area share of about 54 % in 2000 falling to about 49 % in 2020
     is an unverified recollection from the MZe reports and is not tabulated. Small-owner LHO plans show spruce
     dropping sharply in the newest plans (55.7 % → 29.6 %, spatially confounded).
   * Broadleaves intercept less in winter. The effect is likely < 1-2 mm/yr basin-wide (inferred), concentrated
     after 2018.

5. **Drought stress and dry conifers. Direction: lower forest ET in drought years, so it works against the gap.**
   * Dry conifers mapped in 08/2024: 1.06 kha basin-wide.
   * The health/defoliation series 1984-2017 (Landsat) would show whether forests were more stressed in the
     1980s (acid deposition era). Lower ET then would mean a higher reference-period runoff, which works *for*
     the gap. That is the one item here that could add a few mm in the right direction. It could not be obtained;
     see (e).

Bottom line (inferred): nothing in NLI's data explains ~11 mm/yr of extra ET. The quantifiable forest effects net
out to roughly zero or slightly against the gap. Calamity clear-cuts give +1 to +4 mm on the period mean;
forest-area gain gives -1 to -4 mm; stand ageing gives 0 to -8 mm, unconstrained. The most promising forest-side
lead is the reference-period forest condition (1980s air-pollution defoliation and lower stock reducing ET in
1961-90), which NLI holds only as rendered health maps from 1984. A basin-wide, uniform residual fits a climatic
evaporative-demand cause (radiation, VPD, wind, longer season) better than a forest cause. Forest share varies
from 30 % to 60 % among kraje, so a forest-driven residual should scale with forest share across the 96 gauges.
Testing that correlation is a cheap discriminator: regress residual mm on the gauge catchment's DRPO forest share.

---

## (e) Gaps and blocked hosts

Not obtained:
* Iles WFS stand-level data 2011-2025, for age, stock and species by year and ORP: GetFeature timed out or failed.
  It is also bulk stand geodata, beyond the size limit.
* Forest health / defoliation maps 1984-2017 (`wmts_zsl`): apollo certificate errors; capabilities not saved.
* LAI 2015-2021, growth phases, NIL3 rasters, 2016/2019 tree cover, OPRL layers, Kategorizace: listed but not
  downloaded (single dates, coarse classes, or no trend value).
* Kraj-level NIL2 numbers exist only as cartogram images in the NIL2 report; a few prose values are noted in
  `voda/prep/forest_curated.py` comments and not tabulated.
* NIL3 results PDFs (stock, felling; hosted on nli.gov.cz): host blocked.
* National clear-cut balance graph 2014-2024 in ZZ24: the labels could not be assigned to series reliably, so
  it was not tabulated.
* Forest **drainage** (lesní meliorace / odvodnění) is not in this service. "Meliorované plochy" means liming.

Blocked by the proxy (CONNECT 403), with what each would give:

| Host | Would give |
|---|---|
| `nli.gov.cz` (and `www.nli.gov.cz`) | NIL3 result PDFs, open-data downloads, terms of use |
| `uhul.cz`, `www.uhul.cz`, `nlp.uhul.cz` | Older ÚHÚL pages and NIL publications |
| `www.vulhm.cz` | Forest-health monitoring (ICP Forests defoliation series since 1986) |
| `www.lesycr.cz` | State forest calamity statistics |
| `kurovcovamapa.cz`, `www.kurovcovamapa.cz` | Bark-beetle map portal |
| `gis.cenia.cz` | CENIA layers embedded in the app |
| `ags.cuzk.cz`, `tiles.arcgis.com` | Base maps |
| `www.chartae-antiquae.cz` | Historical military maps |
| `data.gov.cz` | National open-data catalogue entries for NLI datasets |

Intermittent: `apollo.nli.gov.cz` (expired certificate on one backend; not bypassed). Login-only:
`mze.gov.cz/ssl/app/uhul/DsUhul` (Ssl app) and the eagri.cz path; not attempted.

---

## (e) Stand-level tree species of small-owner forests (added 2026-12-21)

**Source.** The forest institute's plan service `https://gp.nli.gov.cz/DsNli.Lhpo.Service/LhpoService.svc`,
operation `BboxJprl` over the whole LHO dataset (`Jid=islh_lhc_data`, approved state, `Vypis=true`). For every
stand record in a map box it returns the page of the forest management book as HTML. One request per 5 km box;
reference points per stand from `BboxJprlDefBod`. Code: `voda/prep/forest_stands.py`
(`grid`, `count`, `fetch`, `points`, `tables`). The NLI stand WFS (`wfs_iles`) still fails server-side
("Map Server Manager queue full", "RPC failed"), so this is the working route to stand data.

**Coverage.** LHO only: forest management guidelines for owners of less than 50 ha (private and small municipal
forests), plans valid 2014-2025 to 2024-2033, one snapshot per plan. Forests of large owners (Lesy ČR, Vojenské
lesy, towns, church, large private estates) have their own plans (LHP) and are **not** in this dataset. The state
forests publish theirs only by compartment through `geoportal.lesycr.cz`, which could not be reached from here
(connections dropped on the way out); `www.kurovcovamapa.cz` serves only plain HTTP and was not reachable either.

**What each record holds** (one row per canopy layer, `etáž`): stand ID (LHC-oddělení-dílec-porost-skupina-etáž),
cadastral unit and parcel numbers, forest type (lesní typ), category, layer area, age, stocking, rotation, and per
tree species: share (%), mean diameter, mean height, stem volume, absolute and relative site class, growing stock
(m³ per ha and total). Non-forest patches (bezlesí) are kept with their kind.

**Files.**

| File | Content |
|---|---|
| `stands_lho.parquet` | one row per stand layer, with point coordinates (S-JTSK, positive axes) and model unit `uid` |
| `stands_lho_species.parquet` | one row per species in a layer: share, diameter, height, stock, and the area it covers |
| `stands_lho_units.csv` | per model unit: small-owner forest area, conifer, spruce, pine, beech and oak share, mean age, stock |
| `stands_lho_species_basin.csv` | basin totals by species: area, stock, number of stands |

Raw answers are kept gzipped per 5 km box in `data/raw/forest/nli/stands/html/` (154 MB, not in git), parsed
boxes in `data/raw/forest/nli/stands/parsed/`. Downloaded 2026-12-21/22: 261 boxes of 10 km, about 2 hours of
sequential requests with a 1 s pause.

**Result (basin, Czech part).** 462,241 layer rows from 257 forest units (LHC); 88 % fall inside a model unit (the
rest lie in the edge boxes outside the basin). Inside: 372,097 forest layers on 122,326 ha plus 34,871
non-forest patches, in 2,118 model units, 816,536 species rows, 73 species codes. Small-owner forest is about 16 %
of the forest of the Czech part of the basin.

| species (code) | area, ha | share | growing stock, m³ |
|---|---|---|---|
| Norway spruce (SM) | 48,257 | 41.2 % | 14.8 million |
| Scots pine (BO) | 17,715 | 15.1 % | 5.0 million |
| European beech (BK) | 8,998 | 7.7 % | 2.1 million |
| Sessile oak (DBZ) | 6,542 | 5.6 % | 1.5 million |
| hornbeam (HB) | 4,878 | 4.2 % | 0.7 million |
| birch (BR) | 4,276 | 3.7 % | 0.4 million |
| larch (MD) | 3,940 | 3.4 % | 1.4 million |
| black locust (AK) | 3,757 | 3.2 % | 0.5 million |
| pedunculate oak (DB) | 3,702 | 3.2 % | 0.7 million |
| silver fir (JD) | 3,118 | 2.7 % | 1.2 million |

Checks: species shares add to exactly 100 % in every layer; growing stock of spruce rises with age from 14 m³/ha
(0-20 years) to about 500 m³/ha (80+ years); mean stock 246 m³/ha (national mean about 280). A first download had a
parser fault that shifted the two growing-stock columns; it was found by this check, fixed, and everything was
downloaded again.
