# Water-use history, Povodí Moravy (Morava + Dyje), 1980–2025

The files in this folder are built by `voda/prep/use_history_sources.py`. Run it with
`python -I voda/prep/use_history_sources.py`. Its inputs are the raw downloads in `data/raw/use/`
(MZe "Zpráva o stavu vodního hospodářství" (Modrá zpráva) editions, and ČSÚ xlsx/pdf files). It also
reads three files already in `data/human/`.

Conventions follow `data/human/README.md`:
- UTF-8, comma-separated, `.` as the decimal point.
- `source` is a URL plus the 1-based PDF page and table.
- An empty cell means the value was not found.

`quality` takes three values:
- `quoted`: the number is printed in the cited table. Units may be converted; 1998 and 2000 tables
  are in tis. m³ and were divided by 1000.
- `derived`: arithmetic on quoted numbers. The note gives the formula.
- `estimated`: read off a chart.

No value was interpolated.

## Files

### abstractions_by_sector.csv (1,721 rows)
Columns: `area, year, sector, source_type, volume_mil_m3, source, quality, note`.

Values for `sector`: `public_supply` (for discharges `public_sewerage`), `agriculture`, `energy`,
`industry`, `other`, `total`. Values for `source_type`: `surface`, `groundwater`, `discharge`.

| area | years | quality | source |
|---|---|---|---|
| PM (whole s.p. Povodí Moravy area) | 1998, 2000, 2001, 2004, 2005, 2007–2025 (24 years) | quoted | Modrá zpráva tables of abstractions / discharges by Povodí and sector (Tab. 6.2.1–6.4.1 in 1998; 2.x.1 in 2000–2005; 4.x.1 from 2007) |
| CZ (sum of all Povodí) | same years | quoted | same tables, total row. CZ discharges for 2008 were not obtained |
| CZ | 1980–1997, 1999, 2002, 2003, 2006 (+ DIS 2008) | estimated | 2024 edition, Graf 4.1.1 / 4.2.1 / 4.3.1 (p.59/61/63). The vector polylines were read with pdfplumber and calibrated on the gridline labels |
| Morava, Dyje | 2010–2025 | quoted | copied from `data/human/abstractions_morava_by_year.csv` (Povodí Moravy VHB). Source and note are kept |

Chart accuracy: about ±3 mil. m³ for surface and discharge, about ±1.5 for groundwater. Check against
quoted values for 1990 (surface): public supply 743.1 vs 744.9; industry 829.3 vs 830.1; energy 1061.5 vs
1060.9; agriculture 96.2 vs 97.2. Chart values are used only for years with no quoted table value.

Caveats:
- The registration threshold changed. Until 2001 only users above 15,000 m³/yr (or 1,250 m³/month) were
  counted; from 2002 the threshold is 6,000 m³/yr (or 500 m³/month). The break is small for the large
  sectors.
- Sector codes are OKEČ until about 2011 and CZ-NACE afterwards. "Other" and "agriculture" move by a few
  mil. m³ at the switch.
- PM energy, surface water:
  - It is dominated by JE Dukovany (abstraction from VD Mohelno, about 50 mil. m³/yr).
  - Up to the 2024 edition it also contains the ČEZ Hodonín pass-through transfer to Teplý járek
    (about 60 mil. m³ in 2024, 22.6 in 2023). That water is abstracted and returned, not consumed.
  - The 2025 edition no longer includes the transfer: energy SW is 53.4 and energy DIS is 21.5.
  - PM energy SW rose from 98 (2005) to 127 (2007). This might be when the transfer began to be
    counted, but that is not verified.
- Discharges include rain and infiltration water carried by combined sewers. The PM total discharge is
  therefore larger than the total abstraction.

### public_supply.csv (2,512 rows)
Columns: `area, year, variable, value, source, quality, note`. Areas are `CZ` and the kraje that overlap
the basin: Jihomoravský, Zlínský, Olomoucký, Vysočina, Pardubický. For 1998 and 2000 the old kraje
"Jihomoravský (old kraj, to 2000)" and "Severomoravský (old kraj, to 2000)" are used.

Variables (units in the name):
- `pop_total`, `pop_supplied`, `share_supplied_pct`
- `water_produced_mil_m3` and `water_produced_groundwater_mil_m3`
- `water_for_realisation_mil_m3`, `water_invoiced_mil_m3`, `water_invoiced_households_mil_m3`
- `specific_use_total_l_cd`, `specific_use_households_l_cd`, `specific_use_produced_l_cd`
- `water_not_invoiced_mil_m3`, `losses_mil_m3`, `losses_pct`, `losses_l_cd`, `losses_l_km_d`
- `pop_sewered`, `share_sewered_pct`, `pop_sewered_with_wwtp`
- `sewage_discharged_mil_m3` (excl. rain), `sewage_discharged_incl_rain_mil_m3`
- `treated_incl_rain_mil_m3`, `treated_excl_rain_mil_m3`, `treated_rain_ballast_mil_m3`
- `share_treated_pct`, `ballast_share_pct`, `wastewater_to_rivers_mil_m3`
- `wwtp_count`, `wwtp_capacity_tis_m3_d`

Coverage and priority. Each (area, year, variable) has one row; the first source in this list wins:
1. ČSÚ "Česko od roku 1989 v číslech", Tab. 02.07: CZ 1989–2023.
2. Modrá zpráva national tables, newest edition first: CZ 1989, 1994–2025 (2016–2017 via the 2020 and
   2023 editions).
3. ČSÚ "Vodovody, kanalizace a vodní toky", kraj tables: 2016–2024.
4. Modrá zpráva kraj tables, parsed from `pdftotext -layout`: 1998, 2000, 2001, 2004, 2005, 2007–2025.
   Specific use is quoted from 2007; for 2001–2005 it is derived.
5. Derived values:
   - CZ 1990–1993 `pop_supplied` and specific use. Population is the mean of year-end populations (ČSÚ
     Tab. 01.01) times the supplied share; invoiced volume is divided by that population and by 365.
   - `ballast_share_pct`.
   - Regional specific use where it is not printed.

Breaks in the series:
- ČSÚ changed its survey in 2024 and says the 2024 data are not comparable with earlier years.
  `share_sewered_pct` jumps (JMK 91.2 % → 98.1 %) because 2024 counts persons connected rather than
  persons living in connected houses. The 2025 MZe regional table uses the same new basis (CZ 90.8 %).
- Losses in l/person/day and l/km/day up to 2003 cover the main operators only.
- The 2015 ČSÚ kraj file is .xls and was not parsed (no xlrd). The 2015 Modrá zpráva covers that year.
- Kraje changed in 2000. 1998 and 2000 rows use the old, larger Jihomoravský and Severomoravský kraje.
  They are not comparable with the later kraje.

### irrigation.csv (67 rows)
Same layout.
- CZ 1998, from the 1998 Modrá zpráva:
  - irrigation facilities on 132 thousand ha (p.17);
  - 130,668 ha of facilities designated for privatisation (p.22);
  - of these, 121 thousand ha are private (p.13).
- ČSÚ farm structure survey 2013, by kraj (irrigated area as a 3-year average, irrigable area, irrigated
  area in 2013). CZ: 20,392 / 34,066 / 17,842 ha. Jihomoravský: 7,493 / 10,961 / 6,329 ha.
- Dyje sub-basin, 2002–2024: surface and groundwater abstractions for irrigation, from the existing Dyje
  study file (`abstractions_dyje_by_year.csv`). Surface water is 2.6–11.0 mil. m³/yr; groundwater is
  below 0.3.
- PM-level and national irrigation volumes are in `abstractions_by_sector.csv`, sector agriculture.

### consumptive_share.csv (1,140 rows)
Same layout. `variable` = `<sector>|<measure>`, where measure is one of `abstraction_mil_m3` (SW + GW),
`discharge_mil_m3`, `net_mil_m3`, `net_share_pct`. It covers PM and CZ by sector for every year with
quoted tables, plus JE Dukovany 2023–2025 (from `major_users.csv`).
- `net` = abstraction minus discharge. It is a consumptive share only for energy, industry and
  agriculture.
- For public supply and total, sewers carry rain and infiltration water, so `net` is negative or
  meaningless (see the note column).
- Dukovany evaporates about 30–32 mil. m³/yr, which is about 60–64 % of its abstraction.
- PM energy net is about 29–35 mil. m³/yr in every year from 1998 to 2025, i.e. almost all of it is
  Dukovany.

## Trends (from the quoted numbers unless stated)

PM, registered abstractions (SW + GW, mil. m³):

| year | public supply | energy | industry | agriculture | total | total excl. energy |
|---|---|---|---|---|---|---|
| 1998 | 188.8 | 116.8 | 37.4 | 3.1 | 348.3 | 231.6 |
| 2000 | 181.7 | 94.1 | 35.2 | 6.6 | 319.3 | 225.2 |
| 2010 | 147.6 | 133.8 | 19.5 | 15.3 | 320.5 | 186.7 |
| 2020 | 141.4 | 116.1 | 17.2 | 17.1 | 295.2 | 179.1 |
| 2024 | 142.3 | 114.1 | 16.6 | 23.7 | 300.2 | 186.2 |
| 2025 | 144.8 | 53.4 (Hodonín transfer excluded) | 16.8 | 17.1 | 235.8 | 182.4 |

- PM groundwater for public supply fell from 149.7 (1998) to 102–109 (2019–2025).
- Agriculture (mostly irrigation from surface water) is the only sector that grew: 3 → 15–24.

CZ, all sectors (SW + GW), as a multiple of 2002:

| year | total | excl. energy |
|---|---|---|
| 1980 | 1.88 | 1.84 |
| 1985 | 1.92 | 1.96 |
| 1990 | 1.90 | 2.00 |
| 1995 | 1.41 | 1.44 |
| 2000 | 1.01 | 1.11 |
| 2010 | 1.09 | 0.87 |
| 2020 | 0.77 | 0.77 |
| 2024 | 0.70 | 0.75 |

- The 1980–1997 values come from the chart (`estimated`).
- The national peak was 1985–1990. Public supply abstraction was about 1,270 mil. m³ in 1989–1990 and
  about 600 in 2020–2025.
- No PM by-sector table before 1998 was found. Pre-1998 PM values can only be scaled from CZ. That would
  be an inference, not data.

Specific use, CZ (l/person/day):
- Households: 171 (1989), 107 (2000), 89.5 (2010), 91.1 (2020), 89.7 (2025).
- All invoiced: 298 (1989), 169 (2000), 138 (2010), 129.5 (2025).
- Produced per supplied person: 401 (1989), 237 (2000), 180 (2010), 155 (2025).
- Jihomoravský kraj: invoiced 145.9 (2007) → 129–137 (2010–2025); households 97.2 (2007) → 89–94.
  Zlínský kraj is lower (households 75–84).

Connection shares, CZ:
- Supplied population: 82.4 % (1989), 87.1 % (2000), 93.1 % (2010), 95.6 % (2025).
- Sewered population: 72.4 % (1989), 74.8 % (2000), 81.9 % (2010), 86.7 % (2023), then 90–91 % on the
  new 2024/2025 basis.
- Jihomoravský kraj sewered: 75.1 % (2001), 88.3 % (2010), 91.2 % (2023).
- Share of sewage treated: 71.5 % (1989) → 97.7 % (2023).
- Rain and infiltration ("balastní") water as a share of all treated sewage, CZ: 30 % (1989), 32.5 %
  (2000), about 49 % (2020–2023). Jihomoravský: 34–40 % (2016–2023); ČSÚ's 2023 text also gives 37.5 %.

Bottom line for the owner's hypothesis:
- Per-capita use, total public-supply volumes and all industrial and energy abstractions peaked around
  1985–1990. They have since fallen by roughly half.
- Population and connection shares rose, but not enough to offset the fall.
- Groundwater abstraction for public supply in PM is about 30 % lower than in 1998.
- The upward items are irrigation (small in absolute terms) and the growing share of rain and
  infiltration water routed through sewers to WWTPs.

## Gaps
- PM by-sector abstraction before 1998, and for 1999, 2002, 2003 and 2006. The Modrá zpráva editions for
  1997, 1999, 2002, 2003 and 2006 were not found on mze.gov.cz.
- Anything before 1980 at national level (the 1965 point of the model has no evidence here). Supply and
  sewerage before 1989.
- Okres (district) level: no ČSÚ okres series for VaK were found on the reachable hosts. Okres tables
  in the ČSÚ regional yearbooks were not searched systematically.
- No ČSÚ time series of abstractions by sector was found. ČSÚ publishes VaK only; abstractions come from
  the Povodí registers via MZe.
- Irrigation volume series exist only for Dyje (2002–2024) and as the PM/CZ "agriculture" sector. There
  is no PM irrigated area series.
- Kraj series 2001–2006 are partial (no 2002, 2003, 2006 editions). Some kraj rows were not parsed in
  some editions because of the layout, e.g. Zlínský sewerage 2004–2005.
- The 2024 ČSÚ ballast column was not used: the new table layout is unclear.

## Unverified (memory or search snippets, deliberately NOT in the CSVs)
- About 155 thousand ha of irrigation built by 1990, and about 65 thousand ha operated in 2016 (web
  search snippet; primary source not retrieved).
- VÚV HEIS teaching material (`data/raw/use/heis/dokument-01-typologie.pdf`): "about 1,000 irrigation
  schemes, more than 180,000 ha". This is an estimate without a year.

## Hosts
Blocked by the proxy, with what each would have given:
- `www.mze.gov.cz`: the same documents. `mze.gov.cz` without www works and was used.
- `www.czso.cz`: old ČSÚ document URLs.
- `data.csu.gov.cz` and `apl.czso.cz`: the ČSÚ open-data API and the old VDB application, which hold
  long kraj/okres series.
- `geodata.csu.gov.cz`.
- `extranet.kr-vysocina.cz`: a Vysočina copy of the 2005 report.
- `avd.pmo.cz` and `www.pmo.cz`: VHB 2009 and older Povodí Moravy balance reports.
- From the original list: Wikipedia, Eurostat, World Bank, Our World in Data, `sovak.cz` (SOVAK
  yearbooks), `statistik.at`, `statistics.sk`, `vuv.cz`.

Reachable (opened during the task): `csu.gov.cz`, `czso.cz` (redirects to csu.gov.cz), `vdb.czso.cz`,
`mze.gov.cz`, `heis.vuv.cz`.

A file that no longer exists: `pmo.cz/download/1.4-dopady-dyj.pdf` returns 404.
