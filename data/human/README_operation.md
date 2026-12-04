# Reservoir operation: rules and records (Povodí Moravy, Morava + Dyje)

Built 2026-12 from public documents only. Files:

| file | content | built by |
|---|---|---|
| `reservoir_operation.csv` | operating rules and facts about how the reservoirs are run, long format (1158 rows) | `python -I voda/prep/resoperation.py rules` (curated values in `voda/prep/resoperation_curated.py`) |
| `reservoir_series.parquet` | records of actual operation: level, volume, filling, inflow and outflow (786,666 rows) | `python -I voda/prep/resoperation.py series` |
| `reservoir_series.csv` | the same without the ČHMÚ daily gauge rows (7,715 rows) | same |
| `data/raw/pm/rules/` (git-ignored) | downloaded pmo.cz pages, SAP pages and FOI lists | `python -m voda.download.resrules [pages|sap|foi]` |

`reservoir_rules.csv` (built earlier) is still valid. It holds abstraction, reliability and permit facts from the
2025 Dyje water-balance study, and these are not repeated here. Names follow `reservoirs.csv`.

## reservoir_operation.csv

Columns: `reservoir, item, zone, month, date_from, date_to, value, unit, value2, unit2, valid_from, valid_to,
source, quality, note`.

- `month` is 1–12, meaning the start of that month (dispatch-graph values are read at the 1st of the month).
- `date_from` and `date_to` give event dates or periods. `--11-01` means "every year from 1 Nov".
- `valid_from=proposed` marks a rule that has been designed but is not documented as approved.
- `quality` takes four values:
  - `quoted`: copied from a document.
  - `digitised`: read off a graph image; the uncertainty is in `note`.
  - `derived`: computed from published numbers.
  - `estimated`: not used.

### Vocabulary (`item`)

| item | meaning | value / value2 |
|---|---|---|
| `dead_level`, `active_top_level`, `flood_ctrl_top_level`, `flood_unctrl_top_level` | top of each storage zone | level m a.s.l. / volume of that zone (mil. m³) |
| `min_release` | minimum residual flow (MZP) below the dam | m³/s |
| `harmless_outflow` | neškodný odtok | m³/s |
| `augmented_release` | nadlepšený průtok QN | m³/s |
| `zone_upper_level` | dispatch graph: level of the upper boundary of zone `zone` at the start of `month` | m a.s.l. |
| `zone_release` | dispatch graph: release prescribed while the level is in zone `zone` during `month` | m³/s |
| `graph_label` | storage limits printed on a dispatch graph | m / mil. m³ |
| `simulation_start_level` | level used to start the balance computations | m |
| `winter_level`, `seasonal_level` | target level for a season (seasonal_level: proposed min / max) | m |
| `drawdown_start`, `drawdown_rate`, `refill_start`, `refill_target` | seasonal drawdown and refill rules | date, m/day, month, % of active storage |
| `regulation_stage_release`, `regulation_stage_abstraction` | release or abstraction actually set in a regulation stage (RS) | m³/s or l/s / value before the cut |
| `extraordinary_manipulation` | a manipulation outside the MŘ ("nad rámec MŘ"), one row per reservoir-year or event | optional level or volume |
| `rule_change` | a documented change, or proposed change, of the rules | new value / extra figure |
| `floodplain_release` | Nové Mlýny release for flooding the Soutok floodplain forest | peak m³/s / volume mil. m³ |
| `flood_event` | flood transformation | peak inflow / peak outflow (m³/s) |
| `flood_prerelease`, `flood_reserve` | pre-release before forecast rain; free space before a flood | m³/s or mil. m³ |
| `pollution_release`, `special_release`, `recreation_release` | releases for dilution, oxygen or canoeing | m³/s / value before |
| `drought_drawdown`, `first_filling`, `refill` | documented level states | m or % |
| `hydropower` | installed capacity of the PM small hydropower plant at the dam | kW |
| `observed_level_median`, `observed_filling_min` | median level and filling at the 1st of the month, and minimum filling, from VHB 2020–2024 | m / % of active storage |

### Dispatch-graph conventions (Vranov)

Old graph, regulation stages RS0–RS5, in force according to the 2025 study:
- The line labelled RSk is the upper boundary of zone RSk; zone RSk lies between that line and the next lower line.
- RS0 is the "volná manipulace" zone, which reaches up to 348.45 m.
- From November to February all lines coincide, so there are no stages in winter.
- Values were transcribed from the table printed in the figure, so quality is `quoted`.

New graph, R1–R5, proposed by the Interreg CZ-AT project CliOP:
- It has four lines; line k is the upper boundary of zone R(k+1), and zone R1 lies above line 1.
- Levels were digitised at ±0.2 m. Some months were interpolated linearly between read-off points; `note` says which.
- Releases were read from a low-resolution table. Digits 6/8 and 3/8 are ambiguous, giving ±0.2 m³/s.
- Shape: the lines rise from January to April, stay flat from April to August, fall until November, and stay flat in December.
- The new graph drops release in R1 from about 9 m³/s to about 6.5 m³/s in summer, and in R5 from 3.4 m³/s to 2.5–3.1 m³/s.

## reservoir_series (records of actual operation)

| source (`source` column) | variables | reservoirs | period / step | quality |
|---|---|---|---|---|
| PM water-balance reports (VHB), Tabulka 5/6, editions 2020–2025 | `level_m`, `volume_mil_m3` on the 1st of each month; `filling_pct` derived | 26 | 2020-01 to 2025-12, monthly | quoted / derived |
| SAP portal sap.pmo.cz, one fetch on 2026-12-04 | hourly level and outflow; current volume and inflow | 29 | last 7 days only | quoted |
| PM press releases (tables "Název VD") | level, filling %, inflow, outflow snapshots | about 25 | 2010–2026, irregular | quoted |
| ČHMÚ daily discharge at gauges directly below dams (`outflow_m3s`) or on the main tributary above them (`inflow_m3s`) | QD | 25 outflow and 11 inflow gauges (list in `CHMI_GAUGES` in `resoperation.py`) | from 1918 to 2025, daily | quoted (proxy: gauge, not dam release) |

Caveats:
- **The VHB 2025 edition uses a new level–volume curve**, at least for Vranov and Brno:
  - Vranov at 345.9 m is 86.1 mil. m³ in 2025 against 94.6 in 2022–24.
  - Brno at 225.0 m is 7.53 against 8.02.
  - Filling derived for 2025 is therefore biased; use the level instead. `observed_*` rows exclude 2025.
- Gauges below Vranov (433000, ended 1990), Vír I (443000, 1940–59, i.e. before the dam) and Nové Mlýny (479500, 1988–2006) cover only parts of the operating period. Vranov-Hamry (434000) is current.
- The SAP portal has no history endpoint. The "bilanční data (měsíc)" view is a PNG chart of the last month only. A longer SAP record would need repeated fetching, e.g. weekly.

## Completeness of the priority reservoirs

Key:
- **static** = zone levels and volumes, MZP, harmless outflow and QN from `reservoirs.csv`.
- **obs** = monthly VHB medians.

| reservoir | dispatch graph | seasonal levels | releases / RS | events, changes | quality |
|---|---|---|---|---|---|
| Vranov | full old graph (6 lines × 12 months, 6 release rows) and new proposed graph | from graph; obs | graph release tables; 2017/18, 2026 cuts; Jan 2026 pollution release | floods 2002/06/23, first filling | quoted + digitised |
| Nové Mlýny střední + dolní | none | storage top 170.00 (170.35 designed); proposed 169.85–170.35 seasonal band | static; Soutok floodplain releases 2017–2023 | 2018 drawdown, floods, 2026 fish-kill operation | quoted |
| Dalešice + Mohelno | none (ČEZ pumped storage) | obs only | static; Mohelno MZP 1.2 and canoe releases | 2024 extraordinary | quoted |
| Vír I | none (only RS facts) | obs | RS3 release 0.65 m³/s (2026), 1.1 m³/s (2018) | 2017–19 extraordinary, 2020 rule change | quoted |
| Vír II | none | none | static | none | quoted |
| Brno | none needed: fixed seasonal rule | winter 225.0 from 1 Nov, 0.30 m/day, refill in March | static | 2009/10, 2017, 2023, 2026 deviations | quoted |
| Znojmo | none | obs | static | none | quoted |
| Slušovice, Fryšták, Bystřička | none | obs (Fryšták shows a winter drawdown) | static; pollution and flood pre-releases | floods 2010/11/14 | quoted |
| Plumlov, Opatovice, Koryčany, Boskovice, Letovice | none | obs | static | extraordinary manipulations (reconstructions) by year | quoted |
| Mostiště, Hubenov, Nová Říše, Landštejn | none | obs | static; Nová Říše RS4 cut 55 → 25 l/s | 2018 drought / 2025 reconstruction | quoted |
| Luhačovice, Karolinka, Výrovice | none | obs | static | Karolinka verification operation to 2014 | quoted |
| Ludkovice, Horní Bečva, Moravská Třebová, Jevišovice, Těšetice, Oleksovický rybník | none | none (not in VHB tables) | static only | none | quoted |
| Křetínka | not in `reservoirs.csv` (only its PM small hydropower plant of 225 kW is known) | | | | |

## Sources

- **Vodní bilance v povodí řeky Dyje (MŽP/PM, 2025)**, https://mzp.gov.cz/system/files/2025-11/OOV-P6_DD_2025_Bilance_vody_anonym-20251121.pdf:
  - p.45–47: assessment per reservoir.
  - p.63–66: Vranov regulation stages, Graf 15 (old) and Graf 16 (new).
  - p.67: Nové Mlýny.
- **PM VHB text parts 2014–2025**: the paragraph "Mimořádné manipulace nad rámec manipulačního řádu" for each year. **VHB tables 2020–2025** (`data/raw/pm/vhb/`).
- **About 65 pmo.cz pages**: press releases 2010–2026 about the Brno winter drawdown, drought working groups, Nové Mlýny storage restoration and floodplain flooding, floods, pollution releases, the hydropower list, and the FOI page. Exact URL and date are in `source`; the list is in `voda/download/resrules.py`.
- **SAP portal** (sap.pmo.cz) and **ČHMÚ open data** (daily discharge).
- **PM FOI answer lists 2019–2026** (`data/raw/pm/rules/foi/*.docx`). These show that PM releases operating documents on request, for example a reservoir MŘ in 2025, the jez Bělov MŘ in 2017, and Nové Mlýny manipulation data in 2022 and 2025; the 2022 Nové Mlýny request was partly refused.

## Not found, and where I looked

- **Dispatch graphs for any reservoir except Vranov.** Not in the Dyje study, the VHB, pmo.cz or the SAP portal. The Morava-basin study equivalent was not found on mzp.gov.cz.
- **Nové Mlýny: date of the administrative lowering to 170.00.** Not in the press releases or the study.
- **Dalešice–Mohelno operating rules (ČEZ).** cez.cz is refused by the network policy.
- **Vír I: the MŘ (2020) regulation-stage levels and full release table.** Only individual stage releases appear in press releases.
- **Exact summer/winter levels of the small flood reservoirs** (Fryšták, Bystřička, Luhačovice). Only observed medians are available.
- **Long actual-release series per dam.** Only gauge proxies are available. The SAP portal keeps 7 days; PM publishes no archive.
- **Hosts refused by the proxy (403), not retried:**
  - Theses: theses.cz, dspace.vut.cz / dspace.vutbr.cz, invenio.nusl.cz, is.muni.cz, dspace.cvut.cz.
  - PM subdomains: ftp.pmo.cz, pop.pmo.cz, avd.pmo.cz.
  - Other: portal.cenia.cz (EIA documents), edpp.cz, portalobce.cz, vtei.cz, vodnihospodarstvi.cz, cez.cz, voda.brno.cz, regional authority sites, povis.cz, web.archive.org, wikipedia.
  - Leads that were seen only in search results and could not be fetched:
    - a bachelor thesis on Vír I dispatch graphs (theses.cz, 2017);
    - a thesis on a zonal dispatch graph for Vranov (2020);
    - VUT theses on reservoir operation;
    - ČHMÚ reports on the 2002 and 2006 floods (old URLs now return 404);
    - the EIA for the Nové Mlýny storage restoration (CENIA).

## Not public: documents to request under zákon 106/1999 Sb. from Povodí Moravy, s.p.

PM's FOI lists show that it has provided manipulační řády on request. Exact titles as PM uses them:

1. "Manipulační řád vodního díla Vranov" (current version), including the dispečerský graf and the tables of regulační stupně. Also the new MŘ, or the proposal of new regulační stupně, from the CliOP project, with its approval status.
2. "Manipulační řád vodního díla Vír I", the version valid since 2020, including the dispečerský graf.
3. "Manipulační řád vodního díla Nové Mlýny", the current version and the proposed change ("obnova zásobního prostoru na kótu 170,35 m n. m."). Also the decision lowering the storage level to 170,00 m n. m.
4. "Manipulační řád vodního díla Brno", including the winter-drawdown rule.
5. "Manipulační řád soustavy vodních děl Dalešice – Mohelno". This one may be held by ČEZ, a.s.; the request can go to the KÚ Kraje Vysočina.
6. Manipulační řády, with dispečerský graf and regulační stupně, for Znojmo, Hubenov, Nová Říše, Mostiště, Letovice, Boskovice, Landštejn, Výrovice, Jevišovice, Opatovice, Plumlov, Koryčany, Slušovice, Fryšták, Bystřička, Luhačovice, Karolinka, Horní Bečva and Ludkovice.
7. "Dispečink Povodí Moravy – informace o zvláštních manipulacích na nádržích": the annex referenced in every VHB.
8. Daily release (odtok z nádrže) and level series per dam from the dispatch archive, for 2000–2026.

## How this differs from the generic rule in `voda/model/human.py`

The generic rule is `TARGET = [.85,.85,.92,1,1,1,.97,.93,.88,.85,.85,.85]` of active storage with `HEDGE = 0.2` and a constant
qmin.

- **Brno.** A deterministic winter drawdown: median filling is about 47–49 % in December and January, against about 95 % from April to November. Releases are sized to fall 0.3 m/day from 1 November, and refill starts in March. TARGET 0.85 in winter is far too high.
- **Fryšták.** About 55 % from November to March and about 99 % in summer, which is a seasonal flood-space drawdown.
- **Vranov.**
  - Median 74–79 % from November to February and about 97 % from April to June. This is close to TARGET in shape but lower in winter.
  - Releases are not hedged proportionally. They follow a month × regulation-stage table: summer releases are about 9 m³/s in RS0 and 3.4 m³/s in RS5.
  - The new graph has lower releases, 2.5–6.5 m³/s.
- **Nové Mlýny.**
  - Kept at the storage top (VHB filling above 100 %: the level is about 170.1 against the 170.00 top) all year.
  - In March, water is stored above the top and released at about 100 m³/s for the floodplain.
  - It augments the Dyje to about 8–10 m³/s.
- **Small water-supply reservoirs** (Výrovice, Nová Říše, Nemilka, Hubenov, Landštejn, Mostiště) sit near 100 % all year. There is no seasonal target.
- **Mohelno** is a pumped-storage lower reservoir: its monthly filling is meaningless for the rule. Dalešice varies between 72 and 92 %.
- **Regulation stages.** They cut the release in discrete steps, for example Vír I to 0.65 m³/s in RS3 and Nová Říše abstraction from 55 to 25 l/s in RS4. A single 0.2 hedge does not represent them.
- **Extraordinary manipulations** keep several reservoirs well below the rule for years at a time: Opatovice 2014–19, Letovice 2020–24, Boskovice and Koryčany 2017–20, Plumlov 2020–22.
