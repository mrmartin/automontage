# Agricultural statistics: crop areas, yields, fertiliser (Morava + Dyje basin)

Files in this directory written by `python -m voda.download.crops` (run from the repo root):

| file | content |
|---|---|
| `crop_areas.csv` | crop and land-use areas (ha) |
| `crop_yields.csv` | crop yields (t/ha) |
| `farm_inputs.csv` | mineral fertiliser N (and P2O5, K2O, NPK) use, N budget terms, irrigation area |

(The other files here, `clc_*.tif`, `forest_*`, `hildaplus_*`, `units_nuts3.csv`, are not part of this.)

The script downloads raw files into `data/raw/crops/` (git-ignored, about 530 MB), then parses them.
Downloads are cached: files already there are skipped. Groups: `zenodo`, `mze`, `parse`
(e.g. `python -m voda.download.crops parse` re-parses without network access).
Downloaded files are only read as data (zip/csv/xlsx/pdf text) and never executed.

**Nothing is interpolated or gap-filled.** Every row is a number printed in a cited source.
Gaps stay as gaps.

## Columns

`crop_areas.csv`: `year, region_level, region_code, region_name, crop, crop_source_name, area_type, area_ha, source, quality`

`crop_yields.csv`: `year, region_level, region_code, region_name, crop, crop_source_name, yield_t_ha, source, quality`

`farm_inputs.csv`: `year, region_level, region_code, region_name, variable, value, unit, source, quality`

* `region_level`: `country` | `kraj` (the 14 Czech kraje in force since 2000) | `nuts2`
* `region_code`:
  * `CZ`: **Czech lands / Czech Republic, today's territory.** The ČSÚ series quoted by MZe for 1980–1992 are retrospective figures for the Czech lands only. FAOSTAT `CZ` starts in 1993.
  * `CS`: **whole Czechoslovakia, including Slovakia** (FAOSTAT 1961–1992). Do **not** splice `CS` onto `CZ` without scaling: Czech lands were about 60–65 % of CS arable land and were less maize-heavy. In 1989 CS had 189.9 kha grain maize and CZ 47.7 kha.
  * `AT`, `SK`: countries. NUTS2 codes: `CZ06` Jihovýchod (= kraj Vysočina + Jihomoravský), `CZ07` Střední Morava (= Olomoucký + Zlínský), `AT12` Niederösterreich, `SK02` Západné Slovensko (includes Trnavský and Trenčiansky kraj).
  * Kraj codes are NUTS3 (CZ-NUTS 2008): CZ010 Praha, CZ020 Středočeský, CZ031 Jihočeský, CZ032 Plzeňský, CZ041 Karlovarský, CZ042 Ústecký, CZ051 Liberecký, CZ052 Královéhradecký, CZ053 Pardubický, **CZ063 Vysočina, CZ064 Jihomoravský, CZ071 Olomoucký, CZ072 Zlínský**, CZ080 Moravskoslezský. The basin kraje are in bold. Pardubický, Moravskoslezský and Jihočeský are partly in the basin.
* `crop`: harmonised group (see list below). `crop_source_name`: the source's own label (Czech table title, FAOSTAT item, Eurostat crop name).
* `area_type`:
  * `sown`: ČSÚ "osevní plocha" (Soupis ploch osevů, the sown-area census at 31 May).
  * `harvested`: ČSÚ "sklizňová plocha" (from 2002, "produkční plocha"), or FAOSTAT/Eurostat "area harvested".
  * `land_use`: FAOSTAT land-use categories.
* `source`: document, page, URL. For MZe PDFs it is `MZe SVZ <file> (data ČSÚ), p.<pdf page>, <url>` or `MZe Zpráva o stavu zemědělství ČR za rok <Y> (Zelená zpráva), <url>, p.<pdf page>, table ...`. Page numbers are 1-based PDF page indices, not printed page numbers.
* `quality`:
  * `quoted`: the value as printed in the source. Only unit conversions are applied (tis. ha → ha, kg/ha → t/ha, 1000 ha → ha).
  * `derived`: computed by us or by a dataset's authors from quoted values. Two cases: kg N per ha agricultural land = FAOSTAT N use (t) / FAOSTAT agricultural land; EU_CROP yields = production/area, computed by its authors.
  * `transcribed`: not used. No scanned tables could be reached (see below).
  * FAOSTAT values flagged other than `A` (official) are kept as `quoted`, and the flag is appended to `source`, e.g. `[FAO flag E: estimated value]`.

Crop groups used: winter_wheat, spring_wheat, durum_wheat, wheat_total, rye, winter_barley, spring_barley, barley_total, oats, triticale, grain_maize, silage_maize, buckwheat, cereal_mixtures, other_cereals, cereals_total, winter_rapeseed, spring_rapeseed, rapeseed_total, sunflower, poppy, mustard, linseed, soybean, other_oilseeds, oilseeds_total, sugar_beet, potatoes, pulses, peas, field_beans, lupins, vetches, lentils, beans, other_pulses, perennial_fodder (víceleté pícniny na orné půdě: clover, lucerne, grass-clover), annual_fodder (jednoleté pícniny, **including silage/green maize**), fodder_roots, vegetables, fruit, vineyards, vineyards_wine, hops, fibre_flax, fibre_hemp, tobacco, chicory, millet, sorghum, hempseed; land use: agricultural_land, arable_land, cropland, temporary_crops, temporary_grassland, fallow, permanent_crops, permanent_grassland, permanent_meadows, pastures.

### Precedence and duplicates
For Czech values from MZe documents, one row is kept per (region, crop, area_type, year), chosen in this order:
1. SVZ appendix series (latest edition wins, so ČSÚ revisions are used);
2. SVZ kraj tables;
3. Zelená zpráva tables (latest edition wins).

FAOSTAT and EU_CROP rows are kept *in addition*, as separate sources. For CZ from 1993 FAOSTAT and the MZe rows normally agree to the last digit, e.g. wheat 2020 798 583 ha, yield 6.14. The exception is grain maize harvested area, because FAOSTAT includes maize harvested for grain from areas sown for silage. **For Czechia use the rows whose `source` starts with `MZe`. Use FAOSTAT for CS 1961–1992, AT, SK and as a cross-check.**

## Sources

1. **FAOSTAT bulk downloads** via pinned Zenodo mirrors; the FAO hosts were refused by this session's network policy. CC-BY-4.0.
   * QCL (Crops and livestock products), upstream file of 2025-12-31, and RL (Land use), upstream file of 2026-07-17. From the record "GLADE input data mirror", https://zenodo.org/records/21694233. Its file `faostat_vintages.yaml` gives the upstream URL `https://bulks-faostat.fao.org/production/...` and the SHA-256; the script checks the SHA-256 and it matches.
   * RFN (Fertilizers by nutrient, 1961–2022) and ESB (Cropland nutrient budget, 1961–2021), FAOSTAT bulk download of 2024-10-16. From the record "FAOSTAT AgLU data Archive for gcamfaostat v1.0.1", https://zenodo.org/records/13941470. This is an unmodified bulk download; no upstream hash is published for it.
   * Coverage: CS 1961–1992, CZ/SK 1993–2024 (crops, land) or –2022 (fertiliser), AT 1961–2024. Area harvested and yield for all major crops. There are no winter/spring splits and no fodder crops (FAO dropped fodder).
2. **MZe "Situační a výhledová zpráva" (SVZ)**: Obiloviny (23 editions 2002–2026), Olejniny (16), Brambory (22), Cukr a cukrová řepa (25), Luskoviny (17), Půda (9), Krmiva (15). Index pages: https://mze.gov.cz/public/portal/mze/publikace/situacni-vyhledove-zpravy/... Each file's URL is in `data/raw/crops/mze/<section>/_index.tsv`. Data are ČSÚ (Soupis ploch osevů; Definitivní údaje o sklizni).
   * National appendix series ("Osevní a sklizňové plochy, produkce a hektarové výnosy ... v ČR"):
     * cereals by crop, with the winter/spring split for wheat and barley, from **1982** (cereals total and oilseeds total from **1980**);
     * rapeseed and poppy from 1989, sunflower from 1985, soybean from 1990, linseed, mustard and triticale from the 1990s;
     * all to 2025. Sown area (all years), harvested area (to 2021) and yield.
   * Kraj tables (`region_level=kraj`, 14 new kraje):
     * cereals total and cereals by crop, rapeseed, poppy, soybean and pulses: **2024 only**;
     * potatoes harvested area: 2000–2004;
     * peas sown area: 2003–2024, with gaps;
     * pulses and other pulses: some years 2006–2024.
     * 27 further kraj tables (sugar beet 2000–2006, potatoes sub-categories, linseed, pulses 2000–2002 and others) have merged or irregular columns in the PDF text layer. They were deliberately **not** used; the parser prints the list.
3. **MZe "Zpráva o stavu zemědělství ČR" (Zelená zpráva)** 1997–2025, https://mze.gov.cz/public/portal/mze/publikace/publikace-zemedelstvi/zpravy-o-stavu-zemedelstvi
   * Table "Osevní a sklizňové plochy, výroba a hektarové výnosy hlavních produktů rostlinné výroby": A3.1/14 (1998–2000 reports), 5.1/15 (2004–2005), 5.1/01 (2006–2007), 8.1/01 (2008–2009). It gives the 1989 value plus the last 5–6 years: 1989, 1995–2009. This is the only source here for **perennial fodder on arable land, annual fodder, fodder roots, sugar beet, potatoes, vegetables, vineyards, hops, meadows/pastures** in Czechia (1989, 1994/95–2009).
   * Table "Aplikace průmyslových hnojiv (kg č. ž./ha z. p.)": appendix A7.1/02 (1998), A10/01 (1999, 2000), A9/01 (2003), 2.2/01 (2004–2007), 4.1/01 (2008–2017). Source line: MZe / Ročenka MŽP. Gives N, P2O5, K2O and total in kg of pure nutrient per ha of agricultural land for **1989 and 1994–2017**. The indicator table in reports 2018–2021 adds N, P2O5 and K2O for 2018–2021. Reports 2022–2025 give only the NPK total.
4. **EU-27 harmonized regional crop dataset**: Martínez-Valderrama et al., https://zenodo.org/records/15657862, file `EU_CROP_dataset.xlsx` (sheet DATASET). It compiles Eurostat apro_cpshr/apro_cpnh1 and national statistics offices (CZSO, STATAT).
   * Coverage: CZ, AT and SK NUTS2, 2017–2021.
   * Crops: barley, oats, durum wheat, green (silage) maize, potatoes, sugar beet, rapeseed, sunflower, wine grapes. No common wheat or grain maize.
   * Rows the authors flag as estimates (`estmt_*`) are dropped.

## Coverage summary (what exists before 2000)

* **Czechia, national, by crop**: 1980/1982–2025 for cereals with the winter/spring split; 1989–2025 for rapeseed; 1989 and 1994/95–2009 for fodder, sugar beet and potatoes (2010–2025 for sugar beet and potatoes only via FAOSTAT). **1960–1979 for the Czech lands: not available.** Only the whole-Czechoslovakia FAOSTAT series exists here.
* **Regional before 2000: none.** No old-kraj (8 kraje) or okres data could be obtained; see "not obtained". The earliest kraj values are potatoes for 2000.
* **Austria**: national FAOSTAT 1961–2024; Niederösterreich only 2017–2021 (EU_CROP, 9 crops); no Waldviertel/Weinviertel districts.
* **Slovakia**: national FAOSTAT 1993–2024; SK02 2017–2021.
* **N fertiliser**: CS 1961–1992 and CZ 1993–2022 (FAOSTAT, t N and kg N/ha cropland; kg/ha agricultural land derived); CZ 1989 and 1994–2021 kg N/ha agricultural land (MZe). The two agree within a few kg in most years: CS 1989 99.3 vs CZ 1989 99.2; 2020 81.0 vs 81.0. MZe 2010 is 76.7 vs FAOSTAT 67.7.
* **Irrigation**: FAOSTAT "land area equipped for irrigation" (CS 1961–1992, CZ 1993–2024) and "actually irrigated" (CZ 2003–2024). Zelená zpráva 2000 (p.39) also gives about 150 kha with irrigation systems, under 29 % of it used. That text figure and the 2018 table T7.4/09 ("Výměra závlah a spotřeba vody") are not in the CSV.
* Livestock units: not collected.

Headline values for Czechia, in kha. CZ columns are the sown area from MZe/ČSÚ rows. CS = whole Czechoslovakia, FAOSTAT harvested area. "(FAO)" = FAOSTAT harvested area for CZ.

| | 1961 (CS) | 1980 (CS) | 1989 CZ | 2000 CZ | 2020 CZ |
|---|---|---|---|---|---|
| rapeseed | 54.3 | 90.6 | 102.5 | 323.8 | 368.2 |
| grain maize | 186.3 | 159.0 | 47.7 | 39.3 | 78.6 |
| winter wheat | – | – | 813.4 | 888.2 | 774.6 |
| spring barley | – | – | 359.0 | 354.3 | 217.3 |
| perennial fodder on arable land | – | – | 502.8 | (2001: 375.5) | (2009: 180.5) |
| sugar beet | 248.4 | 215.0 | 127.1 | 61.3 (FAO) | 59.7 (FAO) |
| potatoes | 512.7 | 195.2 | 115.4 | 69.2 | 23.9 (FAO) |
| cereals total | 2480 | 2560 (CZ 1751) | 1670 | 1648 | 1336 |

## Known breaks and caveats

* **1993 split**: `CS` (1961–1992) vs `CZ` (1993–); see above. The MZe CZ series 1980–1992 are for the Czech lands only.
* **2002 ČSÚ method change**:
  * harvested area is replaced by "produkční plocha", derived from the 31 May sown-area census;
  * potatoes are given "po dopočtu domácností" (household plots added);
  * crop statistics move to EU-compatible surveys.
  * Perennial fodder falls from 375.5 kha (2001) to 258.7 kha (2002). Part of that drop is methodological: compare with LPIS/arable-land changes before treating it as real.
* SVZ harvested-area columns end in 2021 (later editions print only the sown area).
* Zelená zpráva:
  * 1994 rows footnoted "materiály MZe a VÚZE" (rounded estimates) are skipped.
  * The 2000 and 2001 reports' crop tables are not used: in 2000 the text layer puts labels after their rows; in 2001 the text is mojibake.
  * Source misprints: the 2009 report gives wheat sown 2009 = 3.0 tis. ha, and cereals 2009 sown = the 2008 value. These are overridden by SVZ values. A second "1989" row for fodder roots in the 1998 report (a misprint for 1998) is dropped.
  * There is no 2000 value for perennial fodder, annual fodder or vegetables, because of the 2000/2001 report problem above. The tables for the 2002 report are only in the legacy XLS `data/raw/crops/mze/zelena-zprava/tabulky-k-casti-a.xls`. It was downloaded but not parsed: there is no xls reader in this environment, and installing `xlrd` was not permitted.
* Grain maize: the harvested area can exceed the sown area (maize sown for silage harvested for grain). FAOSTAT "area harvested" follows the harvested area.
* "Silage maize" for CZ is not separately available nationally before EU_CROP (2017–2021, NUTS2). Nationally it is inside `annual_fodder`.
* Kraj tables in SVZ are one-year snapshots per edition. Only tables whose columns could be identified unambiguously were used.
* EU_CROP values are rounded to 10 ha (stored as 1000 ha with 2 decimals).

## Looked for but not obtained

| what | where | reason |
|---|---|---|
| ČSÚ time series (national since 1920, kraje), Soupis ploch osevů, Definitivní údaje o sklizni, regional yearbooks, okres series, Agrocenzus 2000/2010/2020, Historická ročenka | csu.gov.cz, www.czso.cz, vdb.czso.cz, data.csu.gov.cz, apl.czso.cz | **host refused by the session's egress proxy (HTTP 403 on CONNECT)** |
| ČSÚ open data CSV | data.gov.cz | refused (403) |
| FAOSTAT direct, Fertilizers archive | bulks-faostat.fao.org, fenixservices.fao.org | refused; used Zenodo mirrors instead |
| Eurostat apro_cpshr / apro_cpsh1 (NUTS2 from 2000) | ec.europa.eu, data.europa.eu | refused; only the EU_CROP subset (2017–2021) obtained |
| Statistik Austria (STATcube, data.statistik.gv.at), Grüner Bericht Bundesland and district series | www.statistik.at, data.statistik.gv.at, gruenerbericht.at | refused |
| Slovak statistics (Trnavský/Trenčiansky kraj) | www.statistics.sk, datacube.statistics.sk | refused |
| scanned Czechoslovak statistical yearbooks (old kraje/okresy 1960–1990), for transcription | digitalniknihovna.cz, kramerius.mzk.cz, ndk.cz, kramerius5.nkp.cz, archive.org, babel.hathitrust.org, books.google.com | refused; nothing transcribed |
| LPIS/eAGRI okres statistics, ÚZEI/VÚRV, SZIF, ÚKZÚZ | lpis.eagri.cz, www.eagri.cz, uzei.cz, vurv.cz, szif.cz, ukzuz.cz | refused (only mze.gov.cz / eagri.cz without www are allowed) |
| environment yearbook (fertiliser series) | cenia.cz | refused |
| a third-party GitHub copy of a ČSÚ table (ZEM03A.csv) | github.com | repository not enabled for this session; also not an authoritative source |
| CropMED (zenodo 21672597) kraj/Bundesland areas | downloaded | not used: the file has no year field (CZ values match 2024) |

Unlocking `csu.gov.cz`/`vdb.czso.cz` (ČSÚ), `ec.europa.eu` (Eurostat) and `www.statistik.at` would fill most gaps: Czech lands 1960–1979 by crop, kraj series since 2000 for all crops, okres data, and Austrian Bundesland series.
