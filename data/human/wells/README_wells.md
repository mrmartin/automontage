# data/human/wells: wells and unregistered groundwater use, Morava + Dyje (CZ part)

The model already contains the registered abstractions: users above 6,000 m³/yr or 500 m³/month,
from the Povodí Moravy water-balance reports (`../major_users.csv`, `../abstractions_*_by_year.csv`,
`../hgr_groundwater.csv`). This folder covers what lies below that threshold: domestic wells, garden and
pool water, small sub-threshold users, and how the number of wells has changed.

House conventions are the same as in `../README.md`:
* `quality` is `quoted`, `derived` or `estimated`.
* `source` gives the URL and the 1-based PDF page.
* Nothing is invented. Empty cells mean the number was not found.

**Rows marked "via search excerpt" in `note`.** The host of these documents is blocked from the
container. The number was copied from the search engine's excerpt of the page at that URL and has not
been checked against the full document. Treat these rows as quoted but unverified.

Code:
* `voda/prep/wells.py`: parses the downloads and writes the census, housing and groundwater-trend tables.
  Run it as `python -I voda/prep/wells.py [census housing gw curated]`.
* `voda/prep/wells_curated.py`: the hand-curated rows.
* Raw downloads are in `data/raw/wells/{cgs,mze,czso,heis}/`. They were fetched with curl
  (user agent `voda-morava-research/0.1`), sequentially, with pauses of 1.5–2 s.

## Files

| file | rows | content |
|---|---|---|
| `wells_by_year.csv` | 910 | well and borehole counts (see below) |
| `unregistered_use_estimates.csv` | 61 | one row per published number (see below) |
| `census_okres.csv` | 50 | census water source per okres (see below) |
| `housing_by_year.csv` | 336 | completed dwellings per year 1997–2024 (see below) |
| `gw_trend_boreholes.csv` | 1,276 | trend of each ČHMÚ borehole (see below) |
| `gw_trend_builtup.csv` | 12 | borehole trends summarised by built-up class (see below) |

Contents in detail:
* **`wells_by_year.csv`**
  * National Geofond counts: GDO objects, objects with hydrogeological purpose, the HYD register (stock
    and yearly additions).
  * Registrations of geological works (EGP) per year.
  * Old national estimates of domestic wells (1989, 1999).
  * Basin census counts: houses without mains in 2011; dwellings with a private source only, or with
    both mains and a private source, in 2021; new houses 2016–21.
  * Our estimate of wells in use in the basin.
* **`unregistered_use_estimates.csv`**
  * Legal thresholds.
  * Registered groundwater abstraction (PM, CZ).
  * Share of population on public mains: CZ from 1960 to 2025, and the five basin kraje for
    2013/17/19/20/24/25.
  * Use per head, guide figures, people supplied from wells, the private-well estimate, the
    drilling-boom indicators, pools.
  * Basin shares from the census.
* **`census_okres.csv`**: per okres of 8 kraje:
  * SLDB 2021 occupied dwellings by water source.
  * SLDB 2011 occupied houses with and without a mains connection.
  * SLDB 2021 houses by construction period.
  * Population on 1.1.2025.
  * The estimated share of the okres inside the model domain (`basin_frac`) and its sub-basin.
* **`housing_by_year.csv`**: completed dwellings per year 1997–2024, total / family houses / apartment
  houses, for CZ, the basin, Morava and Dyje. Built from the ČSÚ municipal dataset 200068 and the
  municipality-to-okres list.
* **`gw_trend_boreholes.csv`**: Theil–Sen trend of each ČHMÚ borehole (1981–2025, 2000–2025, 2010–2025)
  and the built-up share within 2 km.
* **`gw_trend_builtup.csv`**: summary of those trends by built-up class.

Added on 2026-12-08, after `mapy.geology.cz` was opened (see "Geofond boreholes by unit" below):
* **`wells_units.parquet`** (37,531 rows): uid × class × depth class × year (with decade) → count, for
  all 163,704 Geofond objects in the CZ part of the domain.
* **`wells_points.parquet`** (24,953 rows, 0.9 MB): one row per water-related object (classes
  `water_well`, `gw_observation`, `heat_pump`, `spring_surface`). Columns: id, lon, lat, year,
  depth_m, z_m, type, purpose, class, depth class, uid, subbasin.
* **`geofond_by_year.csv`**: yearly new and cumulative counts for basin / Morava / Dyje. These rows
  are also merged into `wells_by_year.csv` (classes "Geofond ...", `derived`).
* **`baseflow_cgs_units.parquet`**: ČGS base-flow map (mean 1991–2020 and drought), area-weighted per
  unit.
* All objects in the envelope (331,771, including those outside the units) are in
  `data/interim/geofond_points_all.parquet`.

Not produced:
* **`permits_by_year.csv`**: no published yearly counts of permits were found. MZe, the Modrá zpráva
  2013–2025 and the ČGS reports give none.

## Sources and what they cover

**1. Geofond / ČGS borehole database (GDO, HYD)**
* The map service `mapy.geology.cz` was opened on 2026-12-08. The per-borehole download is described
  in the section "Geofond boreholes by unit". `app.geology.cz` and `inspire.geology.cz` stay blocked.
* What we have is the ČGS yearly reports (cgs.gov.cz, reachable), 1991–2025. They give national
  database totals only:
  * GDO total: 676,439 objects (2011) → 738,492 (2025).
  * Objects with hydrogeological purpose: 102,876 (2012, derived) → 119,003 (2022).
  * HYD register: 87,926 (2011) → 119,389 (2025).
* These counts grow by only **1,300–2,800 HYD objects a year nationally (2019–2025)**. The year is the
  year the record was entered, not the year of drilling. ČGS states a backlog of about 4 years: it
  receives 5–6 thousand reports a year and cannot process them all.
* GDO criteria include permanently cased boreholes deeper than 2 m, "studny ... bez rozdílu jejich
  dalšího využití" (vrtná prozkoumanost page, FAQ "Proč není moje vrtaná studna v databázi").
* In practice the database holds the wells for which a geological report reached the archive. Many
  private wells never produce one:
  * dug wells;
  * wells drilled without a hydrogeologist;
  * wells drilled illegally.
* **Geofond therefore cannot be used to count domestic wells.** At best it is a lower bound with an
  unknown and changing coverage.
* The "drillers must report boreholes > 30 m" rule given in the brief was **not verified**. What the
  sources show is that geological works must be registered in advance in EGP and their results handed
  to Geofond (Act 62/1988, Decree 282/2001). Whether a household well counts as a "geological work"
  depends on whether a hydrogeological survey was done.
* **EGP registrations.** ČGS shows a graph for 2010–2017 and gives no numbers. The printed counts are:

  | year | registrations |
  |---|---|
  | 2018 | 7,718 |
  | 2019 | 6,122 |
  | 2020 | 6,151 |
  | 2021 | 5,376 |
  | 2022 | 5,574 |
  | 2023 | 5,158 |
  | 2024 | 5,125 |
  | 2025 | 4,997 |

  ČGS says the number "od roku 2010 stále roste" until 2018. Hydrogeology and engineering geology are
  the largest groups. This national series of all geological works peaks in 2018, the third dry year.
  **Inference:** that fits a drought-driven surge in hydrogeological surveys for new wells, but the
  series is not specific to wells.

**2. The yearly Zpráva o stavu vodního hospodářství (Modrá zpráva)**
* Taken from mze.gov.cz for 2013, 2017, 2019, 2020, 2024 and 2025. `www.mze.gov.cz` is blocked;
  `mze.gov.cz` works.
* What it gives:
  * Population supplied from mains, CZ and by kraj.
  * Household use per head.
  * Groundwater abstraction by reporting users per Povodí. PM 2025: **124.654 mil. m³ from 1,330
    points**.
* It has **no table of water-law decisions or well permits**. HEIS VÚV lists the layers "Odběry
  podzemních vod" and "OPVZ", but they are not downloadable (see `../../raw/heis/MANIFEST.md`), and in
  any case they hold registered users only.

**3. ČSÚ census and housing statistics**
* Hosts: `csu.gov.cz` and `vdb.czso.cz` were opened during this task. `scitani.gov.cz`,
  `www.czso.cz` and `data.csu.gov.cz` are blocked.
* What was obtained:
  * SLDB 2021 Tab. 27: occupied dwellings by water source ("pouze z veřejné sítě", "pouze ze
    soukromého zdroje", "z veřejné sítě i soukromého zdroje"), per okres.
  * SLDB 2011 Tab. 19: occupied houses with "přípoj na vodovod", per okres.
  * SLDB 2021 Tab. 19: houses by construction period.
  * Municipal completed dwellings 1997–2024.
  * Municipal population on 1.1.2025.
* Not obtained:
  * Census tables for 1961–2001 by water source and okres. They are not in the VDB, and older ČSÚ PDFs
    are on the blocked `www.czso.cz`.
  * The 2011 dwelling-level water-source split. Only the national 313,492 dwellings "only private
    source" came via a search excerpt.
* Basin results (CZ part, okres counts × `basin_frac`; `derived`):

  | measure | value |
  |---|---|
  | population, 1.1.2025 | 2.865 million |
  | occupied dwellings, 2021 | 1,136,876 |
  | dwellings with **water only from a private source**, 2021 | **59,178 (5.2 %)** |
  | dwellings with **mains + private source**, 2021 | **46,302 (4.1 %)** |
  | occupied houses not connected to water mains, 2011 | **40,320 of 552,401 (7.3 %)** |
  | occupied houses built or rebuilt 2016–21, 2021 census | 30,315 (5.2 % of houses) |

* **Completed family-house dwellings in the basin per year**:

  | period | per year |
  |---|---|
  | 1997–2004 | 2,970 |
  | 2005–2014 | 4,220 (peak 5,150 in 2010) |
  | 2015–2017 | 3,800 |
  | 2018–2024 | 5,070 (peak 5,406 in 2022) |

  The basin share is c. 26 % of CZ. House building rose after 2017. It returned to the 2008–2010
  level, not far above it.

## Answers in numbers

### Number of wells (basin, CZ part)

**Verified facts**
* The 2021 census counts about **105,000 occupied dwellings plumbed to a private source**: 59 k use it
  alone and 46 k use it together with the mains. Almost all are own wells. Each such dwelling implies
  a well in use for household supply.
* Wells used only for the garden, and not plumbed into the dwelling, are not captured.

**Verified national estimates** (old, via search excerpts)
* Over 750,000 domestic wells and almost 20,000 public wells in CZ in 1989 (SZÚ).
* About 800,000 wells of all types serving 1.44 million consumers in 1999 (SZÚ, cited in VTEI 2016).
* "800,000–1,000,000 private wells, up to 30 % without a valid permit" (commercial web page, about
  2025, no primary source).

**Estimated well stock in use** (`estimated`; in `wells_by_year.csv`)

| year | low | central | high |
|---|---|---|---|
| 1961 | 150 k | 200 k | 250 k |
| 1990 | 170 k | 200 k | 230 k |
| 2010 | 170 k | 210 k | 250 k |
| 2025 | 190 k | 240 k | 300 k |

Basis:
* The 1989 national figure is scaled by the basin's share of population (26 %), which gives about
  195 k.
* Wells were abandoned as mains spread: 42 % of people were not on mains in 1960 and 4–5 % in 2025.
* New wells come from house building (see "New wells per year" below). Some wells are also added at
  existing houses after droughts.

**New wells per year**
* No direct count exists.
* Indirect indications:
  * "Applications for well permits +25 % in five years" (MZe via ČT24, about 2019–20).
  * "Some offices report up to twice as many applications" (iRozhlas, 2015).
  * "At least ten new boreholes a day" in CZ (ČVTVHS 2025, estimate). That is ≥ 3,650 a year
    nationally, or roughly ≥ 950 a year in the basin by population share. It may include heat-pump
    boreholes.
* **Estimate of new wells in the basin:**
  * Before 2015: about **1,000–2,500 a year**.
  * 2015–2025: about **2,000–4,000 a year**.
  * This assumes 30–60 % of new family houses drill a well (about 1,500–3,000 a year in 2018–24), plus
    retrofits at existing houses during the droughts.
* Net growth of the stock over 2015–2025 is therefore roughly **+20 k to +40 k wells (+10–15 %)**.
  Abandonment of old dug wells is not counted here.

### Estimate of unregistered groundwater abstraction (basin CZ part, mil. m³/yr; all `estimated`)

**(a) Household supply of people not on public mains.** Most of this returns locally, through septic
tanks and soakaways or through sewers to WWTPs.

| | 1961 | 1990 | 2010 | 2025 |
|---|---|---|---|---|
| basin population (assumed 26.3 % of CZ) | 2.52 M | 2.72 M | 2.77 M | 2.865 M (derived) |
| not on mains, central (low–high) | 42 % (37–47) | 17 % (14–20) | 6.5 % (5–8) | 4.8 % (3.5–6) |
| use per head, m³/yr, central (low–high) | 15 (10–25) | 30 (20–40) | 33 (25–40) | 33 (25–40) |
| **(a) volume, central (low–high)** | **16 (9–30)** | **14 (8–22)** | **6 (3.5–9)** | **4.6 (2.5–7)** |

Assumptions:
* The national share not on mains is applied to the basin.
  * The share connected is quoted: 57.9 % (1960), 82.8 % (1990), 93.1 % (2010), 95.6 % (2025).
  * The five basin kraje were 90.8–97.6 % in 2013 and 94.8–97.9 % in 2025, close to the national
    figure.
  * The 2021 census in the basin, 5.2 % of dwellings on a private source only, matches the 2025
    central.
* Use per head:
  * In 1961 many such households had no piped water. The guide figure for "running cold water outside
    the dwelling" is 15 m³/person/yr.
  * From 2010 on, self-supplied households are assumed to use about as much as mains households:
    89.7 l/d = 32.7 m³/yr in 2025.
* Consumptive share of (a) is about 10–30 %.

**(b) Consumptive outdoor use from wells: garden irrigation, pools, small livestock and orchards.**
About 75–85 % of it falls in May–September.

| | 1961 | 1990 | 2010 | 2025 |
|---|---|---|---|---|
| wells in use (see above) | 200 k (150–250) | 200 k (170–230) | 210 k (170–250) | 240 k (190–300) |
| outdoor use per well, m³/yr | 10 (5–20) | 12 (5–25) | 15 (8–30) | 20 (10–40) |
| **(b) volume, central (low–high)** | **2.0 (0.8–5)** | **2.4 (0.9–6)** | **3.2 (1.4–7.5)** | **4.8 (1.9–12)** |

Assumptions:
* Per-well use is a judgement:
  * 1961: hand watering of vegetable gardens and livestock.
  * 2025: hoses and sprinklers on lawns, pool fills of about 25 m³ (media figure), dry summers.
* Pools: 400–500 k nationally (media). Operators say most are filled from the mains. Water from the
  mains is already inside the registered abstraction and is not counted here.

**(c) Sub-threshold commercial and agricultural wells**, each below 6,000 m³/yr. Examples: vineyard
spraying, small irrigation, car washes, small firms. The number is unknown. This is a sensitivity
range only:

| 1961 | 1990 | 2010 | 2025 |
|---|---|---|---|
| 0.3 (0.1–1) | 0.5 (0.2–2) | 1 (0.3–4) | 2 (0.5–8) |

**Totals**

| | 1961 | 1990 | 2010 | 2025 |
|---|---|---|---|---|
| gross a+b+c, central (low–high) | 18 (10–36) | 17 (9–29) | 10 (5–20) | 11 (5–27) |
| consumptive 0.2·a + b + c, central | 5.5 | 5.7 | 5.4 | 7.7 |

For comparison:
* Registered groundwater abstraction in the PM area was 124.7 mil. m³ in 2025.
* Unregistered gross use in 2025 is about **9 % (4–21 %)** of that.

**What this means for the hypothesis** (inference)
* **Gross** unregistered abstraction has most likely **fallen** since 1961–1990. The many people who
  depended on wells were connected to the mains. Their supply is now inside the registered
  public-supply abstraction, which itself fell after 1990.
* The **consumptive outdoor** part grew from about 2–2.5 to about 5 mil. m³/yr (central). In the high
  case it reaches about 12 mil. m³/yr.
* Spread over May–September, the 2025 consumptive total is:
  * about **0.4–0.5 m³/s** central;
  * about **1.4 m³/s** high.
* Monthly flows in dry summers (PM VHB, `../vhb_profiles.csv`, QMO, Jul–Sep 2022 and 2025):
  * Morava at Strážnice: 9–21 m³/s.
  * Dyje at Ladná: 10–15 m³/s.
  * Summed, about 21–35 m³/s.
* The unregistered consumptive draw is therefore **about 1–2 % (high case up to about 5–7 %) of dry
  summer flow at the outlets**.
* It is concentrated in suburban and rural headwaters, where it can be a larger fraction of base flow
  in small streams, for example Brno-venkov, the edges of Olomouc and Zlín, and Znojmo.
* The increase since 1990 is about 2 mil. m³/yr (about 0.15 m³/s in summer). At basin scale, the
  growth of wells is **unlikely to explain much of a flow deficit the model does not reproduce**,
  unless per-well use is far above our high case. It could matter for small catchments.

### Geofond boreholes by unit (mapy.geology.cz, downloaded 2026-12-08)

**Method**
* Service: `Prozkoumanost/Vrtna_prozkoumanost/MapServer/1` ("Vrty"; ArcGIS 10.91, maxRecordCount
  3000, queryable).
* Fields used: objectid, klic (GDO id), druh_obj (type), hloubka (depth), z, ucel_obj (purpose),
  rok_obj (year), e_hydro, ee_hydro. The layer has no water-level or yield attribute. Those sit in the
  HYD register behind the paid GDO application on `app.geology.cz`.
* The domain envelope in S-JTSK holds 331,771 objects, per a server-side count.
* Download:
  * First by `resultOffset` (48 pages of 3,000), ordered by objectid.
  * After a connection reset at deep offsets, by keyset paging (`objectid > last`, 94 pages of
    2,000).
  * Sequential, 1 s pause, gzipped raw JSON in `data/raw/wells/cgs_map/vrty/`.
  * Code: `python -I voda/prep/wells.py geofond_download geofond_parse geofond_summary`.
* Points were joined to `data/model/units.gpkg`. 163,704 objects fall in the units; Geofond covers
  CZ only.

**Classes** (`_geofond_class` in `voda/prep/wells.py`)

| class | rule |
|---|---|
| `water_well` | purpose "hydrogeologický" or "hydrogeologický bez provedených zkoušek", or type "studna" |
| `gw_observation` | purpose "pozorovací" |
| `heat_pump` | purpose "pro tepelné čerpadlo" |
| `monitoring_remediation` | |
| `geotechnical` | |
| `spring_surface` | springs, streams, drains |
| `other` | mineral exploration and the rest |

Depth classes are <30 m, 30–100 m, >100 m and unknown.

**Verified counts** (CZ part of the domain)

All objects by class:

| class | objects |
|---|---|
| geotechnical | 100,647 |
| other | 29,964 |
| **water wells** | **21,567** |
| monitoring/remediation | 8,140 |
| groundwater observation | 2,892 |
| springs/surface | 418 |
| heat pump | 76 |

Water wells, by sub-basin:

| sub-basin | water wells |
|---|---|
| Dyje | 12,206 |
| Morava | 9,153 |
| Váh units | 169 |
| lower Morava | 39 |

Water wells, by type:

| type | water wells |
|---|---|
| vertical boreholes | 18,383 |
| "studna" (well) | 3,009 |
| dug pits | 130 |

Water wells by depth: <30 m 16,746 (78 %), 30–100 m 4,191, >100 m 630.

Year (`rok_obj`): only 1 water well has no year.
* About 230 have years from 1800 to 1899; most of these (218) fall in the 1890s, so the earliest
  years are probably placeholders.
* The latest year is 2022, with 3 objects. The database is about 4 years behind (ČGS), so 2022–2025
  are effectively missing.

Water wells by decade:

| 1950s | 1960s | 1970s | 1980s | 1990s | 2000s | 2010s | 2020–22 |
|---|---|---|---|---|---|---|---|
| 1,511 | 2,683 | 4,043 | 3,844 | 1,450 | 1,928 | 4,246 | 1,276 |

Cumulative: 2,330 (1960), 13,011 (1990), 16,317 (2010), 21,563 (2021).

**New water wells per year in the basin (verified from this source)**

| period | per year |
|---|---|
| 2005–2014 | 120–360 (mean 270) |
| 2015 | 382 |
| 2016 | 547 |
| 2017 | 562 |
| **2018** | **793** |
| 2019 | 562 |
| 2020 | 698 |
| 2021 | 575 |

The 2015–2020 boom is clearly visible: about 2.2 × the 2010–14 rate.
* The median depth of post-2015 water wells is 30 m, against 10.5 m before 2000. Drilled private
  wells replace shallow survey and dug wells.
* All Geofond objects in the domain rose from about 1,000 a year (2010–2015) to 2,900 (2018–2019).
* Peak timing matches the national EGP registrations, which peak in 2018. The Geofond year is the
  object year (drilling or report), not the database entry year.

**Where the wells are densest** (water wells per 100 km², CZ units)

By built-up share of the unit:

| built-up share | all years | since 2015 |
|---|---|---|
| <3 % | 66 | 12 |
| 3–6 % | 110 | 20 |
| 6–12 % | 194 | 33 |
| 12–30 % | 274 | 71 |
| >30 % | 428 | 128 |

Spearman correlation of density with built-up share: 0.46 for all years, 0.34 since 2015.

By distance from Brno:

| distance | all years | since 2015 |
|---|---|---|
| 0–8 km | 424 | 176 |
| 8–20 km | 196 | 66 |
| 20–35 km | 106 | 21 |
| beyond 35 km | 87–97 | 13–16 |

The suburban belt is also visible around other towns:

| town | ring | since 2015 |
|---|---|---|
| Olomouc | 0–8 km | 55 |
| Olomouc | 8–20 km | 20 |
| Jihlava | 0–8 km | 58 |
| Jihlava | 8–20 km | 12 |
| Zlín | 0–8 km | 22 |
| Zlín | 8–20 km | 11 |

The 12 units with the most post-2015 water wells are all around Brno (Leskava, Svratka, Ponávka,
Kuřimka, Vrbovec, Bobrava, Svitava) plus Jihlava.

Older wells (1950s–80s) concentrate in the lowland floodplains: 226 per 100 km² below 200 m a.s.l.
against 73 at 450–700 m. Examples are the Dyje at Břeclav and the Morava near Kroměříž and Otrokovice.
These are mostly survey boreholes for water works.

**Completeness** (inference)
* **Stock.** 21.6 k Geofond water wells against the census-based estimate of about 240 k wells in use
  (≥ 105 k dwellings plumbed to a private source in 2021). That is **about 9 %**.
* **Kinds of wells.** Geofond holds the wells for which a hydrogeological report reached the archive:
  * public-supply wells and survey boreholes;
  * pumping-tested wells;
  * since about 2001, a growing share of private drilled wells with a hydrogeologist's assessment.
* **Systematically missing:**
  * old dug wells of houses (most of the pre-1990 stock);
  * wells drilled without a hydrogeological report or illegally;
  * wells whose reports are still in the backlog (all of 2022–2025 and part of 2019–2021);
  * wells located only by address. The GDO criteria require exact coordinates.
* **Rate.** About 600 Geofond water wells a year in 2016–21, against our estimate of 2,000–4,000 new
  wells a year. The capture rate is about 15–30 %.
* **National comparison.** EGP registrations (national, all geological works) peaked in 2018
  (7,718). Basin water wells in Geofond peaked the same year (793). The ratio of about 1 : 10 is
  consistent with the basin's 26 % population share and only part of EGP being wells.
* **Year.** Geofond gives no coordinates-year pairs before about 1950 worth using. The year field is
  `rok_obj`, the year of the object or record. Drilling year and report year may differ by 0–2 years.
* **Conclusion.** Geofond is a good **index of the timing and spatial pattern** of drilling. It is
  not a count of wells in use.

**What this changes in the estimates** (inference)
* The basin-wide **volumes are unchanged**:
  * the boom (≈ ×2 after 2015) matches the assumed 2,000–4,000 new wells a year;
  * the stock estimate (190–300 k) is not constrained further by a 9 %-complete database.
* The **spatial pattern** of the post-2015 growth is strongly suburban. Units within about 20 km of
  Brno hold 1,035 of the about 4,120 water wells with year ≥ 2015, which is 25 %, on 6 % of the CZ area.
* **Proposal for the model** (not applied; `unregistered_scenarios.csv` is unchanged):
  * Distribute the growth of component (b) after 2015 over units in proportion to Geofond water
    wells with year ≥ 2015, or a smoothed version of it.
  * Distribute the stock (a, b) in proportion to the census private-source dwellings per okres.
  * The current uniform or area-based spreading should be avoided.
  * Locally, in the Brno suburban units, the (b) draw is then about 3–9 times the basin-average
    intensity per km².

### Hydrogeology layers on mapy.geology.cz (what they offer)

**`HydroGeologie/zakladni_odtok`**: two polygon layers, banded in 0.5 l/s/km² steps.
* Layer 0 is the mean base flow for the 1991–2020 normal ("dynamické přírodní zdroje podzemní vody").
  ČGS generated it on a 1 km² grid from mean precipitation, the precipitation–runoff relation and
  HGR-specific base-flow indices (BFI). Stated accuracy is ±40 %.
* Layer 1 is the base flow in drought.
* Downloaded for the domain: 261 and 171 polygons, about 9 MB, in `data/raw/wells/cgs_map/zakladni_odtok/`.
  Aggregated per unit into `baseflow_cgs_units.parquet`, covering 2,760 CZ units.
* CZ unit means: mean base flow 1.78 l/s/km², drought base flow 0.86 l/s/km².
* Use: an independent, **static** spatial check of the model's mean and drought base flow per unit.
  It is derived from precipitation and BFI, not measured, so it cannot show change over time.

**`HydroGeologie/HG_podklady`**
* Reference geometry only:
  * HLGP catchments (VÚV);
  * map-sheet grids 1:10k–1:200k;
  * hydrogeological regions: base, Quaternary and Cenomanian layers.
* No time series. The HGR polygons duplicate DIBAVOD A13–A15, already in the repo.

**`HydroGeologie/povrchove_vody`**
* Points of surface-water chemistry sampling, 1984–2018, with one discharge value per sample
  ("prutok").
* These are snapshot discharges at sampling campaigns, not flow series. They are of little use for
  base flow. Not downloaded.

**`Prozkoumanost/Hydrogeologicka_pozkoumanost`**
* Polygons of regional hydrogeological surveys, with author, year, and whether resources were
  calculated (category A–C2).
* It adds no wells. Useful only to locate studies with computed groundwater resources. Not
  downloaded.

### Groundwater-level evidence (optional check, `gw_trend_builtup.csv`)

Method:
* ČHMÚ boreholes in the domain with ≥ 80 % complete annual means.
* For each, the Theil–Sen trend of annual mean level.
* Compared with the built-up share within 2 km, taken from the units' WorldCover `f_builtup`.
* A second version subtracts the median trend of all boreholes in the same sub-basin, to remove the
  regional climate signal.

Results:

| period | n | <3 % built-up | 3–8 % | >8 % |
|---|---|---|---|---|
| 1981–2025 | 388 | −0.034 m/decade | −0.015 | −0.017 |
| 2000–2025 | 402 | −0.082 | −0.062 | −0.039 |
| 2010–2025 | 486 | −0.140 | −0.149 | −0.079 |

* Spearman's ρ between built-up share and trend is +0.01, +0.08 and +0.09 (p = 0.80, 0.13, 0.05).
  Relative to the sub-basin median it is +0.01, +0.03 and +0.07 (all p > 0.1).
* **There is no sign that boreholes near built-up areas fall faster.** If anything they fall slightly
  less.

Caveats:
* ČHMÚ sites are chosen to avoid local abstraction effects.
* Many are in river-controlled floodplain aquifers.
* Built-up share is a weak proxy for the density of domestic wells.

So this does not rule out local effects. It does show that the state network does not record a
settlement-related decline beyond the regional one.

## Gaps
* **Well coordinates and year of drilling.** Obtained from Geofond on 2026-12-08, but Geofond holds
  only about 9 % of the wells in use (see above). There is no well register at the water authorities
  that is open to the public. Water level and yield per well sit in the paid GDO/HYD application on
  the blocked `app.geology.cz`.
* **Permits per year.** No public statistic was found. Water authorities (ORP) issue the permits. A
  request under Act 106/1999 to the ORPs in the basin, or to MZe, would be the way to get them.
* **Census by water source before 2011.** SLDB 1961–2001 tables are not in the VDB, and the PDFs on
  `www.czso.cz` are blocked. Only national shares on mains were obtained.
* **Okres shares in the domain.** `basin_frac` is estimated, because okres polygons were not
  available (cuzk blocked). It was checked against kraj areas from the NUTS3 overlay. A municipal
  point layer would allow an exact assignment, and with it a unit-level `wells_units.parquet` built
  from census water source by municipality.
* **No Czech study was found that quantifies abstraction by domestic wells, garden irrigation or the
  effect of many small wells on base flow.** The VTEI, VÚV, ČGS-Rebilance and university pages
  surfaced by search are qualitative or are behind blocked hosts. The DVS article (date not seen) notes that
  small unmetered abstractions "mohou být významné" in 2015–2019, without a number.
* **Unverified recollections** are kept here and not in the CSVs:
  * Meters on abstractions are mandatory from about 1,000 m³/yr or 100 m³/month after an amendment of
    the Water Act (a search snippet cited Act 544/2021?). Not verified.
  * Annual means at the outlets: Morava at Strážnice about 60 m³/s, Dyje at Ladná about 40 m³/s. The
    VHB shows about 66 and 38–43 m³/s in wet years and 28–31 and 17–18 m³/s in dry years.

## Hosts

**Reachable with curl:** cgs.gov.cz, mze.gov.cz, csu.gov.cz, czso.cz, vdb.czso.cz, heis.vuv.cz,
mapy.geology.cz (opened on 2026-12-08).

**Blocked (CONNECT 403 or DNS refused, curl and WebFetch alike):**
* www.mze.gov.cz
* app.geology.cz, inspire.geology.cz, eshop.geology.cz, www.geology.cz
* geoportal.gov.cz, isvs.chmi.cz, www.heis.vuv.cz
* scitani.gov.cz, www.czso.cz, data.csu.gov.cz
* www.vtei.cz, www.tzb-info.cz, www.epravo.cz, www.zakonyprolidi.cz, www.dvs.cz
* ct24.ceskatelevize.cz, www.irozhlas.cz
* theses.cz, dspace.cuni.cz, is.muni.cz
* szu.gov.cz, www.ochrance.cz, www.mzp.gov.cz

Numbers from these hosts were taken from search-engine excerpts only, marked "via search excerpt".
