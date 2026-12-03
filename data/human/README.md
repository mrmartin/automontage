# data/human: the human water system of Povodí Moravy (Morava + Dyje)

Reservoirs, abstractions and discharges, minimum flows (MZP), transfers, operating-rule facts and
planned measures for the PM area (the dílčí povodí "Morava a přítoky Váhu" plus "Dyje", about 21,000 km²).
Everything here is taken from public documents of Povodí Moravy, s.p. (PM), MŽP, VÚV/DIBAVOD and ČHMÚ.

* Download: `python -m voda.download.pm [vd sap vhb mzp dibavod pages iz]` saves to `data/raw/pm/` (idempotent).
* Parse: `python -I voda/prep/human.py [reservoirs dyje vhb curated]` writes these CSVs. The `-I` flag is
  used because the downloads are untrusted. Hand-curated rows are in `voda/prep/human_curated.py`.
* All files are UTF-8 and comma-separated, with a header. Decimal point is `.`. Units are in the column
  names (`_mil_m3` = 10⁶ m³, `_tis_m3` = 10³ m³, `_m3s` = m³/s, `_ls` = l/s, `_m` = m above sea level
  (Balt p.v.), `_pct` = %).
* `source` gives the URL plus page/table. Page numbers are 1-based PDF pages.
* `quality` takes one of three values:
  * `quoted`: copied from the document as printed.
  * `derived`: computed or matched by us from quoted inputs; `note` explains how.
  * `estimated`: our judgement.
* Nothing is invented. A cell is empty when the number was not found.
* sub_basin: CHP 4-10..4-13 = **Morava** ("Morava a přítoky Váhu"); CHP 4-14..4-17 = **Dyje** (this includes
  Kyjovka). This is the PM convention used in the VHB.
* pmo.cz robots.txt disallows AI crawlers. The repository owner authorised a one-off, polite download
  (user agent `voda-morava-research/0.1`, sequential requests, 1.5 s pause).

Main documents:

| key | document |
|---|---|
| Dyje study | PM, *Vodní bilance v povodí řeky Dyje* (VI/2025), MŽP package Dunaj–Dyje: https://mzp.gov.cz/system/files/2025-11/OOV-P6_DD_2025_Bilance_vody_anonym-20251121.pdf |
| Trendy | *Trendy a bilance* (Dunaj–Dyje, 2024): https://mzp.gov.cz/system/files/2025-11/OOV-DD_2024_Trendy_a_bilance-20251121.pdf (plus P1, P3, P4, P5a and Biologie from the same folder) |
| VHB YYYY | PM *Vodohospodářská bilance dílčího povodí … za rok YYYY*: a text report (`textová část/zpráva`) and a tables PDF (`tabulky`), from https://pmo.cz/vodohospodarska-bilance/ (2014–2025; tables used for 2020–2025) |
| VD pages | https://pmo.cz/vodni-dila/&lt;slug&gt;/ (47 dam pages) |
| SAP | live reservoir volumes https://sap.pmo.cz/portal/Nadrze/cz/pc/Objemy.aspx |
| DIBAVOD A05 | VÚV reservoir polygons and register https://www.dibavod.cz/data/download/dib_A05_Vodni_nadrze.zip (used only for dam coordinates and flooded areas) |

---

## reservoirs.csv (47 rows)
One row per PM "vodní dílo" page. This is every dam PM lists, including fishponds and Dlouhé Stráně (ČEZ).
Values are quoted from the VD page unless the column's `_quality` field says otherwise.

| column | meaning |
|---|---|
| name, slug, river, river_km, chp | name as printed on the page; slug of the URL; river and river km; hydrological order number |
| sub_basin | Morava or Dyje (from chp) |
| lon, lat, coord_quality, coord_note | dam location, WGS84. Taken from the DIBAVOD A05 register (S-JTSK dam point → EPSG:4326) or the polygon centroid. Always `derived`; coord_note gives the method |
| year_commissioned, catchment_area_km2, mean_inflow_qa_m3s, q355_m3s, q100_m3s | from the page "hydrologické údaje" |
| dead/active/flood_ctrl/flood_unctrl `_storage_mil_m3` and `_level_m` | volumes and top levels of the stálý / zásobní / ovladatelný retenční / neovladatelný retenční prostor |
| total_volume_mil_m3, crest_level_m, dam_height_m | |
| flooded_area_ha (+ _quality, _note) | quoted from the page text where given, otherwise the DIBAVOD polygon area (`derived`) |
| min_release_m3s | "Minimální odtok" (MZP below the dam) from the page |
| harmless_outflow_m3s | "Neškodný odtok" |
| augmented_outflow_qn_m3s | QN (nadlepšený průtok) from VHB 2024 Tab.11 |
| purposes | purposes as printed |
| drinking_water | yes/no/reserve (curated) |
| drinking_abstraction_ls (+ _quality) | typical drinking abstraction (curated; quoted or derived from the annual volume) |
| hydropower_mw, hydropower_text, operator, operator_hpp, pm_division, municipality, district | |
| in_sap_volume_table | whether the dam appears in the SAP live table |
| page_updated, source, quality, note | |

## reservoir_state_snapshot.csv (29 rows)
Live SAP table at download time (`snapshot_utc`). Volumes (mil. m³) and fill percentages of the active,
controllable flood and uncontrollable flood zones. `*_capacity_mil_m3` = filled + free, which is `derived`.
Every run of `python -m voda.download.pm sap` adds a new raw snapshot.

## reservoir_rules.csv (37 rows, curated)
Operating-rule facts with numbers:
* guaranteed abstractions
* permit changes
* regulation-stage limits
* the November 2026 extraordinary drought releases at Vír and Vranov (PM press releases)
* the Vranov dispatch-graph reliability scenarios (Dyje study Tab.26)
* 2050 reliabilities (Tab.22)
* MZP below dams
* the Nové Mlýny regulation stage

Columns:
* `reservoir`, `rule_type`
* `rule`: free text, says what value and value2 are
* `value`, `unit`, `value2`, `unit2`
* `valid_from`, `valid_to`, `source`, `quality`, `note`

The rule curves (dispatch graphs) themselves are **not** published in machine-readable form. Vranov old
and new graphs are images in the Dyje study (p.65–66).

## abstractions_dyje_by_year.csv (23 rows, 2002–2024)
From Dyje study Tab.9, Tab.10, Tab.13, Tab.14, and Graf 6 (chart labels). Values in mil. m³/yr.
* groundwater / surface totals
* `total_*`, `sw_*`, `gw_*` by sector: public_supply (vodovody), agriculture, industry_energy, other, total
* `sw_irrigation`, `gw_irrigation` (Graf 6)

Sanity check: 2024 gives 148.48 total = 89.52 surface + 58.96 ground; by sector 72.32 / 20.98 / 54.25 / 0.93.

**The study does not give discharges.** It also **excludes** the Lesy ČR diversion EHO canal → floodplain
forests (60.57 mil. m³ in 2024), which VHB counts in POV. Check: VHB Dyje POV 2024 = 150.1 = 89.52 + 60.57.

## abstractions_morava_by_year.csv (200 rows)
VHB text reports 2014–2025 for both sub-basins (despite the name, it covers **Morava and Dyje**).
* `category = all`: one row per sub_basin × year, 2010–2025. Gives counts and volumes of POD
  (groundwater abstraction), POV (surface abstraction) and VYP (discharges), mil. m³. Each value is taken
  from the newest edition that reports the year (`edition`). `note` lists revisions between editions.
* `category = public_water_supply, public_sewerage, agriculture, energy, industry, other, total`: the
  CZ-NACE split for the edition year only (2014–2025), POD/POV/VYP in mil. m³. A printed "-" is stored as 0.
* Breaks in the NACE series:
  * VHB 2025 moved Morava's Teplý járek transfer (about 60 mil. m³) from *energy* to *other*.
  * Dyje *agriculture* POV includes the Lesy ČR floodplain-forest diversion.

## major_users.csv (313 rows)
VHB 2024 and 2025 tables, both sub-basins:
* Tab.1 / Tab.2: largest groundwater abstractions, public supply / other
* Tab.3 / Tab.4: largest surface abstractions, public supply / other
* Tab.7: largest discharges

Columns:
* `prev_year_tis_m3`, `year_tis_m3` (10³ m³/yr), and monthly `m01..m12_tis_m3` for the edition year
* For POD: `hgr`, `chp`
* For POV: `source_type`, the "zdroj odběru" code as printed (N, T, J, Š). The legend is
  not printed. A likely but unconfirmed reading is N = reservoir, T = river, J = weir pool, Š = gravel pit, `treatment_plant`, `river`, `river_km`
* For VYP: `river`, `river_km`, `origin` ("původ" code as printed: VK, O, VK+O, D, …). No legend was
  found; VK is probably public sewerage and O other (industrial) water, but neither is confirmed.

## major_users_dyje_series.csv (31 rows)
Dyje study Tab.11 (surface) and Tab.12 (ground): the largest abstractors 2014–2024 (mil. m³/yr), plus
"výhled 2029" and the permitted volume.

## mzp_profiles.csv (45 rows)
Control (bilanční) profiles of both sub-basins, from the latest VHB tables (2025) Tab.14, joined with the
Dyje study.

| column | meaning |
|---|---|
| dbc | ČHMÚ databank station number |
| chp, river, river_km | |
| lon, lat (coord_quality `derived`) | ČHMÚ gauge coordinates from `data/raw/chmi/hydrology/recent/metadata/meta1-*.json` (DBC + "00"). Empty for computed profiles (* in the name) |
| q330/q355/q364/mzp `_9120_m3s` | M-day flows and MZP for the 1991–2020 series |
| … `_3180_m3s` | the same for 1931–1980, the series the legally used MZP is based on |
| study_profile, mzp_study_m3s | Dyje study Tab.18 name and MZP. It equals the 1931–1980 MZP, **not** the 1991–2020 one |
| pt_real_pct | reliability (Pt) of real use, 1991–2020, Tab.18 |
| pt_permitted_pct | Pt at maximum permitted use, Tab.21 |
| permit_use_pov/pod/vyp_pct | share of permits actually used, Tab.20 |

## vhb_profiles.csv (2880 rows) and vhb_profile_headers.csv (240 rows)
VHB Tab.18/x, editions 2020–2025: one page per control profile and year. The parent task asked for a long
format (edition × profile × month × variable). That came to about 5 MB, so the table is stored **wide**:
one row per edition × profile × month (1–12), with one column per variable. All columns are m³/s
except `balance_state`.

| column | meaning |
|---|---|
| QMO | measured (influenced) monthly mean |
| QMN | naturalised flow |
| users_POD / users_POV / users_VYP / users_VYPP / users_total | users' influence (negative = abstraction) |
| ZPNC | reservoir operation influence |
| ZPR | total flow change |
| QMP / QMM / QMX | long-term mean / minimum / maximum monthly flow of the reference series |
| balance_state | BS1–BS5: 1 = QMO ≥ Q330d … 4 = QMO < Q364d, 5 = QMO < MZP |

`vhb_profile_headers.csv` holds the page headers: Qa, Q330, Q355, Q364 and MZP of the reference series
used in that edition, plus DBC, CHP and river km.

## hgr_groundwater.csv (42 rows)
VHB 2025 Tab.24, per hydrogeological region (HGR) in each sub-basin:
* groundwater abstraction (10³ m³/yr and mean l/s)
* monthly natural resources `pz_mXX_ls`
* annual `natural_resource_pz_ls`

"-" means PM does not assess PZ for that region, so the cell is empty.

## transfers_interventions.csv (16 rows)
* Curated rows (11):
  * proposed Danube → Dyje transfer (18 m³/s for Austria; 2–4 m³/s to CZ; 60–80 km; 200 → 350 m a.s.l.)
  * Danube MZP constraint
  * Švihov → Vysočina and JMK ↔ Vysočina supply transfers (2024 study scenarios)
  * Krhovice–Hevlín → Božice
  * Lesy ČR floodplain diversion
  * Pohansko weir
  * Březová groundwater
  * Dukovany abstraction with about half returned
* VHB Tab.12 transfers (5 rows: Malá Bečva, Teplý járek, the two Hubenov feeders, Svitavský náhon): the
  latest edition, with changes against earlier editions in `note`.

`value` / `unit` hold the row-specific quantity.

## planned_reservoirs.csv (11 rows, curated)
* Nové Mlýny storage restoration (+0.35 m, +5.165 mil. m³ lower / +8.742 mil. m³ lower + middle)
* Vlachovice (Vlára, planned operation 2034)
* Skalička (dry polder, flood protection only)
* the five Generel-LAPV sites named in the Dyje study (Borovnice, Brodce, Kuřimské Jestřabí, Plaveč, Vysočany)
* the Hustopečsko irrigation tanks

Volumes here are mostly **empty**; the Generel LAPV volumes are in `lapv_sites.csv` (33 sites, from the
MZe document), which is what the model uses. Spálov (Odra basin) is excluded.

## pm_measures.csv (11 rows, curated)
Measures and policy facts from the Dyje study and the 2026 press releases: Nové Mlýny restoration, Pohansko,
the 231 type-A drought measures and 800 small water bodies in PDP Dyje, the 33 interconnection measures
(Tab.25), Vír permit cut, Hustopečsko irrigation, and PM's recommended order of measures.

## pm_climate_outlook.csv (34 rows, curated)
* Observed 2001–2020 trends (Trendy p.1): +0.7 °C per decade, ET0 +23.7 mm, runoff −24.8 mm;
  1981–2020 split 86 % ET / 14 % runoff.
* CMIP5/CMIP6 temperature and precipitation changes (Trendy Tab.1/2).
* Vranov scenario flows (study Tab.26).
* Water-supply balance scenarios (study p.60–62).
* 2050 reservoir reliabilities (Tab.22).

Study Tab.24 (profile quantile changes for 2050/2085) is an image and was not extracted.

## balance_reference_numbers.csv (17 rows)
Reference numbers for checking a model:
* Dyje area (11,162.7 km²)
* 308.9 mil. m³ active storage in 26 reservoirs
* 2024 / mean abstractions
* Ladná Q90 natural vs influenced (6.5 vs 12.5 m³/s)
* the Pt criteria
* HGR groundwater sums (derived)
* Danube MZP
