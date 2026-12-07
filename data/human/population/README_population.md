# Population history 1961-2025 per model unit

Code: `voda/prep/population.py` (`municipalities`, `weights`, `build`). Raw downloads and their
URLs: `data/raw/population/` (see `MANIFEST.md` there). Built 2026-12-07.

## Files

| file | content |
|---|---|
| `population_units.parquet` | long table, 2,918 units x 65 years (1961-2025): `uid` (same ids as `data/model/units.parquet`), `year`, `pop` (annual mean, persons), `pop_cz`, `pop_at`, `pop_sk` (country parts of the unit), `cz_status` |
| `population_summary.csv` | per year: total; sub-basins `morava` (Morava + Morava_dolni units), `dyje`, `vah_tributaries` (units with subbasin "Váh": Vlára, Kysuca headwaters etc.); `czech_part`, `austrian_part`, `slovak_part`; settlement classes `city`, `town`, `suburb`, `rural`; `Brno_city`, `Brno_suburb`, `Olomouc_*`, `Zlín_*` |
| `population_unit_classes.csv` | per unit: 2021 population and density, settlement class, distance to and name of the nearest major city |
| `municipality_population.csv` | every Czech municipality (6,258, territory of 1 Jan 2016): census counts 1961-2011 (`c1961`...`c2011`), census 2021 (`c2021`), 1 Jan counts 2014-2025 (`j2014`...`j2025`, `j2021n` = 1 Jan 2021 re-based on the 2021 census), coordinates, official area, weighted-Voronoi area, `share_in_basin` |

All values are **derived** (allocated to units by the method below) unless they are the
municipality counts themselves, which are quoted ČSÚ figures.

## Which years are data

`cz_status` refers to the Czech part (91 % of the people):

* `data`: census years 1961, 1970, 1980, 1991, 2001, 2011 (every municipality counted; value
  carried from the census day to mid-year along the neighbouring points) and 2014-2025 (mean of
  ČSÚ municipality counts on 1 Jan of the year and of the next year; 2021 rests on the 1 Jan 2021
  re-based and 1 Jan 2022 counts; for 2025 the 1 Jan 2026 point is 1 Jan 2025 x the national
  change in 2025, 10,915,839 / 10,909,500, derived).
* `interp_district_yearly`: 1972-1979, 1981-1990, 1992-2000, 2002-2010, 2012-2013: municipality
  values linear between the census points, then multiplied per district so that the district
  follows the yearly ČSÚ municipality database (31 Dec 1971-2025). Census years stay exact.
* `interpolated`: 1962-1971: linear between the 1961 and 1970 censuses.

Austrian and Slovak parts (9 %): no real data year. They are **estimated** from gridded data:
GlobPOP (a modelled 1 km grid, 1990-2022) as a per-unit linear trend, HYDE 3.3 relative change
before 1991, held at 2022 for 2023-2025.

## Sources

| source | what | URL | licence |
|---|---|---|---|
| ČSÚ, Historický lexikon obcí ČR 1869-2011 (2015), part III, whole-country xlsx | population of every municipality at every census 1869-2011, territory of 1 Jan 2016 | https://csu.gov.cz/produkty/historicky-lexikon-obci-1869-az-2015 , file https://csu.gov.cz/docs/107508/97414e04-ff75-c50c-5aa9-6c64223300bc/13008415.xlsx | ČSÚ terms of use (free use, cite the source) |
| ČSÚ, Počet obyvatel v obcích k 1. 1. 2014 ... 2025 | municipality population on 1 Jan (register based, incl. foreigners with long-term residence and, from 2022, temporary protection) | product pages listed in `data/raw/population/csu_obce_yearly/SOURCES.txt` (e.g. https://csu.gov.cz/produkty/pocet-obyvatel-v-obcich-rlm0s92pwn) | ČSÚ terms |
| ČSÚ, Databáze demografických údajů za obce ČR (1971-2025) | municipality population 1 Jan / 31 Dec every year, territory of the time; 28 district files (all districts of the Jihomoravský, Olomoucký, Zlínský kraj and Vysočina, plus Svitavy, Ústí n. O., Jindřichův Hradec, Bruntál, Frýdek-Místek, Nový Jičín, Opava) | https://csu.gov.cz/databaze-demografickych-udaju-za-obce-cr | ČSÚ terms |
| ČSÚ, Výsledky sčítání 2021 – otevřená data, `sldb2021_pohlavi.csv` | usually resident population per municipality, 26 Mar 2021 (check only) | https://csu.gov.cz/produkty/vysledky-scitani-2021-otevrena-data | ČSÚ terms |
| 33bcdd/souradnice-mest (GitHub) | point coordinates of all 6,259 Czech municipalities (state 1 Jan 2018), joined by municipality code | https://raw.githubusercontent.com/33bcdd/souradnice-mest/master/souradnice.csv | no licence file; README: "Bez záruky, volně k použití" (no warranty, free to use) |
| GlobPOP v2 (Liu, Cao, Li, Jie 2024) | gridded population counts, 30 arcsec, years 1990/91, 2000/01, 2010/11, 2020/21/22 used | https://doi.org/10.5281/zenodo.11179644 | CC BY 4.0 |
| HYDE 3.3 (Klein Goldewijk et al.), unmodified mirror for pastclim | gridded population, 5 arcmin, yearly 1950-2023 | https://doi.org/10.5281/zenodo.23208896 (original https://doi.org/10.24416/UU01-94FNH0) | CC BY (file attribute: CC BY 3.0; deposit: CC BY 4.0) |
| ČSÚ census totals of Czechia and ČSÚ year-end counts | checks and 2025 carry-forward | https://csu.gov.cz/docs/107508/333e40e9-c805-69ea-80dd-96945cfa1d1a/130055260102.pdf , https://csu.gov.cz/produkty/cesko-melo-v-roce-2025-rekordni-pocet-obyvatel-ale-minimum-narozenych | ČSÚ terms |
| MZe/MŽP, Národní plán povodí Dunaje 2021-2027, kap. I (Jan 2022) | reference: 2,776,497 inhabitants in the Czech part of the Danube basin | https://mze.gov.cz/public/portal/mze/-q364053---DO6xlWDD/kapitola-i-charakteristiky-casti | public document |

Global grids were cropped to lon 12-19 E, lat 48-51.1 N right after download and the global
files deleted (raw folder is 44 MB).

## Method

1. **Czech municipalities by year.** Census counts 1961-2011 (lexikon, all on the 2016
   territory, so mergers and splits do not distort the series) and 1 Jan counts 2014-2025 are
   put on a time axis; 1 Jan 2014-2020 rest on the 2011 census and get the 2021 re-basing
   (1 Jan 2021 old vs re-based, per municipality) spread back linearly from 2011 to 2021.
   Annual mean = value at mid-year, linear between points. Between censuses, each district is
   then scaled to the yearly shape of the ČSÚ municipality database (district sums of the
   1 Jan/31 Dec counts, normalised to 1 at the census years and 2014).
   The census 2021 municipality counts (usual residence) are **not** a point of the series: at
   municipality level they differ from the register-based series around them (Olomouc 106,063 at
   the census, 99,885 on 1 Jan 2021, 99,496 on 1 Jan 2022: students). National totals do not
   suffer from this (10,524,167 census vs 10,494,836 re-based 1 Jan 2021).
2. **Where each municipality is.** No municipality polygons were reachable (RÚIAN on cuzk.cz and
   ČSÚ's geodata.csu.gov.cz are blocked). Each municipality's territory is approximated by a
   multiplicatively weighted Voronoi region of its point on a 3 arcsec (~60-90 m) grid inside
   Czechia, the weights adjusted (20 iterations) until each region has the municipality's
   official area. In the basin box the regions match official areas with a log correlation of
   0.976, median ratio 1.00, interquartile range 0.97-1.03 (Brno 212 km2 vs 230 km2 official,
   Olomouc 76 vs 103, Zlín 102 vs 103, Jihlava 110 vs 88).
3. **Inside a municipality** the people are spread like GlobPOP (the mean of the 1991, 2001,
   2011 and 2021 GlobPOP patterns, fixed in time), so they sit where the houses are, and summed
   to units by area overlap (uniform within a 1 km GlobPOP cell). The pattern is fixed because
   GlobPOP's year-to-year changes are dominated by changes of its inputs (its 2021-2022 grids are
   much more concentrated than 2011; its basin total jumps by 2-3 % between neighbouring years).
   All change over time therefore comes from the municipality counts.
4. **Austria, Slovakia.** GlobPOP counts summed to the foreign part of each unit (country from
   the NUTS-3 1:3M polygons in `data/raw/admin`), a least-squares line through the nine GlobPOP
   years per unit (single years scatter by 5-10 %); before 1991 the 1991 value times the unit's
   HYDE 3.3 change (1961, 1970, 1980 vs 1991); after 2022 held.
5. **Settlement classes** (2021, for the redistribution view): `city` = density >= 1000 /km2 and
   within 12 km of the centre of a major city (Brno, Olomouc, Zlín, Jihlava, Prostějov, Přerov,
   >= 40,000 inhabitants); `town` = density >= 1000 /km2 elsewhere; `suburb` = the rest within
   25 km of a major-city centre; `rural` = everything else. 53 city units (211 km2), 57 town units
   (125 km2), 995 suburb units (7,847 km2), 1,813 rural units (17,196 km2). `Brno_suburb` etc.
   = suburb units whose nearest major centre is that city (the Zlín ring also takes in
   Otrokovice, Kroměříž surroundings and Uherské Hradiště).

## Results (persons, annual means; all derived)

| year | total | Morava | Dyje | Váh trib. | CZ part | AT part (est.) | SK part (est.) | city | town | suburb | rural |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1961 | 2,792,600 | 1,299,453 | 1,400,841 | 92,306 | 2,549,951 | 96,417 | 146,232 | 419,281 | 123,258 | 986,406 | 1,263,655 |
| 1970 | 2,855,258 | 1,341,462 | 1,418,069 | 95,726 | 2,601,964 | 97,249 | 156,044 | 450,351 | 140,545 | 995,076 | 1,269,286 |
| 1980 | 3,006,716 | 1,430,309 | 1,476,368 | 100,040 | 2,744,114 | 95,263 | 167,339 | 494,579 | 170,318 | 1,039,685 | 1,302,134 |
| 1991 | 3,024,486 | 1,444,273 | 1,479,403 | 100,810 | 2,758,944 | 92,530 | 173,012 | 516,179 | 186,358 | 1,032,840 | 1,289,109 |
| 2001 | 3,009,249 | 1,438,626 | 1,470,321 | 100,302 | 2,743,873 | 91,407 | 173,969 | 501,968 | 184,999 | 1,032,423 | 1,289,858 |
| 2011 | 3,005,616 | 1,412,213 | 1,496,064 | 97,339 | 2,740,407 | 90,283 | 174,926 | 504,454 | 177,199 | 1,053,798 | 1,270,165 |
| 2021 | 3,011,501 | 1,401,332 | 1,514,541 | 95,627 | 2,746,458 | 89,160 | 175,882 | 495,704 | 171,192 | 1,074,186 | 1,270,417 |
| 2025 | 3,081,229 | 1,417,026 | 1,568,815 | 95,388 | 2,816,203 | 89,048 | 175,978 | 520,369 | 172,564 | 1,102,762 | 1,285,534 |

Brno: city units 285,692 (1961) -> 341,142 (1991) -> 331,315 (2001) -> 335,182 (2021); its
suburban ring 268,246 -> 275,787 -> 278,119 -> 323,741 (+16 % 2001-2021, +45,600 people).
Districts, population inside the basin (derived): Brno-venkov 183,327 (1961), 179,185 (1991),
182,513 (2001), 224,579 (2021): +23 % since 2001; Brno-město 324,868 / 387,892 / 376,499 /
378,855; Olomouc district +15 % 1961-2021; Zlín +19 % 1961-1991 then -4 %; Hodonín, Přerov,
Šumperk, Třebíč, Kroměříž, Uherské Hradiště, Vsetín all -4 to -9 % 1991-2021.

Reading: the basin grew by 8 % from 1961 to 1991, almost all of it in the towns (city units
+23 %, smaller towns' dense cores +51 %, socialist housing estates), the countryside stayed flat.
From 1991 to 2021 the total stayed at about 3.0 million; city cores lost 4 %, smaller towns 8 %,
rural areas 1.4 %, while the suburban belts gained 4 % overall and the Brno belt 17 %. 2022-2025
add about 70,000 people (+2.3 %); nationally this jump is the registration of refugees from
Ukraine with temporary protection (inference: the same cause here; Brno's city units alone gain
21,000 from 2021 to 2025).

## Checks

* The lexikon municipality counts sum exactly to the ČSÚ census totals of Czechia
  (9,571,531 / 9,807,697 / 10,291,927 / 10,302,215 / 10,230,060 / 10,436,560) and the census
  2021 file to 10,524,167; the 2021 census sums by region equal the published values
  (Jihomoravský 1,197,651, Olomoucký 619,788, Zlínský 564,331).
* Brno's lexikon series (324,173 / 344,218 / 371,463 / 388,296 / 376,172 / 385,913, census 2021
  398,510) equals ČSÚ's table for Brno's city districts (https://csu.gov.cz/docs/107540/cd65496a-95f1-7d33-af32-6a236e98874f/1g_mestske_casti.pdf).
  Olomouc 80,246 / 89,386 / 99,328 / 102,786 / 102,607 / 101,003; Zlín 61,203 / 68,436 / 77,460 /
  81,146 / 78,833 / 75,318 (lexikon).
* Czech part of the basin 2021: 2,746,458 (annual mean, register basis). The Danube basin plan
  gives 2,776,497 for the Czech part of the Danube basin (21,681 km2, which includes 524 km2 of
  "other Danube tributaries" in western Bohemia and is not dated in the text); the model's Czech
  part is ~21,160 km2. Consistent within ~1 %.
* Yearly shape: before the district adjustment, linear interpolation between censuses stayed
  within 1 % of the ČSÚ yearly database for the three Moravian regions together, and within 1-5 %
  per district (largest Jeseník, Bruntál, Brno-město).
* Independent cross-check of an earlier, purely gridded variant (GlobPOP 1991 x HYDE change,
  scaled to the national census): Czech part 1961 = 2.551 million vs 2.550 million from the
  municipalities.
* Unit pattern 2011 vs raw GlobPOP 2011 summed over the same units: log correlation 0.991.

## Limitations

* Municipality territories are reconstructed (weighted Voronoi), not real boundaries. Errors
  move people by up to a few km, i.e. sometimes into the neighbouring unit; municipality totals
  and the 93 municipalities cut by the basin divide are affected most (their in-basin share comes
  from the reconstructed territory and the GlobPOP pattern).
* Within each municipality the distribution is fixed in time: new housing on the edge of a town
  inside its own territory (e.g. Brno-Bystrc, built after 1970) is not moved; growth of a
  municipality is spread over its whole present-day pattern. Moves between municipalities (the
  bulk of suburbanisation) are captured.
* Definitions change: 1961-2001 censuses and all 1 Jan counts are permanent / registered
  residence; 2011 census usual residence; from 2022 the counts include people with temporary
  protection. Municipality boundaries are those of 2016 (lexikon); the yearly tables of
  2014-2015 lack 5 municipalities created in 2016 (their values are interpolated).
* 72 tiny units (0.16 km2 together) get no grid pixel and have population 0; a few units in the
  military areas (Březina, Libavá) and on mountain ridges are 0 or near 0.
* Austrian and Slovak parts are modelled grids, not counts: GlobPOP is nationally calibrated but
  its sub-national pattern is model output, and HYDE's 1961-1980 change is coarse (5 arcmin) and
  partly interpolated. Their levels were not checked against Statistik Austria or the Slovak
  statistical office (both blocked). Treat AT/SK as `estimated` (+-10-15 %).
* Country split uses generalised NUTS-3 polygons (1:3M); border slivers can sit in the wrong
  country.

## Blocked hosts and what they would add

Blocked from the shell (proxy 403 or TLS reset): www.czso.cz, data.csu.gov.cz, apl.czso.cz
(DataStat / iSMS), geodata.csu.gov.cz (ČSÚ RSO: municipality, ZSJ and cadastral polygons and
centres - real boundaries instead of the Voronoi approximation), cuzk.cz (RÚIAN polygons),
download.geofabrik.de (TLS reset; OSM boundaries and places), download.geonames.org,
statistik.at (Austrian municipality census 1961-2021 and yearly counts - would turn the Austrian
part into data), statistics.sk (Slovak municipalities), ec.europa.eu (GEOSTAT 1 km grids 2006,
2011, 2018, 2021), jeodpp.jrc.ec.europa.eu (GHS-POP 1975-2030 100 m), www.pmo.cz, citypopulation.de,
wikipedia/wikidata (also not reachable with WebFetch in this session). csu.gov.cz, czso.cz and
vdb.czso.cz were opened by the owner during the work and are the main Czech source.
