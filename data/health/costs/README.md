# Costs: what the measures cost, who pays, what blocks them

Made by `python -m voda.health.costs` (strand `costs`, 24 Dec 2026). Raw copies: `data/raw/costs/` (106 MB, not in git).

## Tables
* `unit_costs.csv`: 58 rows, one per measure. Investment and yearly cost (low / central / high, CZK **without VAT**, of the
  price year), lifetime, price year, index to 2024, and `annual_*` = cost per unit and year in 2024 prices at 3 % real:
  `index * (investment * r / (1-(1+r)^-n) + yearly)`. Negative = income. `model_measure` names the lever of
  `voda/model/health.py` a row can price; `inputs` shows how each number was put together; `read_how` = document,
  abstract, search extract or assumption. Low and high are a range of judgement, not a confidence interval.
* `programmes.csv`: 23 programmes, budget (mil. CZK), what they pay, uptake, regional figure where found.
* `crop_margins.csv`: cost, yield, price and margin of four crops 2020-2024 (CZK/ha, before support).
* `plan_cost.csv`: the half-effort plan for the 306 catchments (`docs/REPORT.md`, section 6) with every lever priced
  except pumping. The 14 % of it outside Czechia is priced as if it were Czech.

## Key numbers
| measure | cost, central (low to high) | certainty |
|---|---|---|
| pool or wetland dug by machine | 330 CZK/m² (**verified**, item VE18a, spoil left on site); 410 / 480 when it is carted off | good |
| the same per m³ with land and design | 980 CZK/m³ (660 to 1,170), 60 CZK a year | medium |
| low bund across a valley floor | 110-170 CZK/m³, 16 CZK a year (English example) | low |
| pond, 1 ha | 5.0 mil. CZK, about 420 CZK/m³ | good |
| conifers to mixed forest, extra cost | 113,000 CZK/ha (59,000 to 118,000) + 650 CZK/ha a year of lost income | medium |
| soil care package | 2,500 CZK/ha a year (-540 to 7,900) | medium |
| arable land to grass / grassed flow path | 7,600 / 11,700 CZK/ha a year | good |
| windbreaks | 500,000 CZK per ha of trees = 25,000 per ha sheltered | medium / low |
| drains removed / controlled drainage | 110,000 / 10,000 CZK/ha (2020; x 1.4 to 2024) | medium |
| small stream restored / low-tech with wood | 9 mil. / 1 mil. CZK/km | medium / low |
| sealed surface led into the ground | 400 CZK/m² (50 to 970) | **low** |
| fish pass / weir taken out, per m of height | 5.2 / 1.6 mil. CZK | medium / low |
| village sewer and plant | 165,000 CZK per person (to 300,000); phosphorus alone 160 CZK a year | good / medium |
| leaks repaired | 17 CZK per m³ saved; new mains 140 | low / medium |

**The whole half-effort plan: about 23 bn CZK (10 to 39), 1.4 bn a year (0.45 to 2.5).** Pools 7.9, sealed surfaces 7.9
(weakest price), conifers 5.0, drains 1.2, thinning 0.7, windbreaks 0.6 bn. The 5.4 bn in the report is the digging alone.

## Measured, derived, from literature
* MEASURED or official (read in the documents): ministry price list NOO 2024; farm payment rates 2026; crop costs of the ÚZEI
  farm survey; forest costs 2020-24; water guide prices 2024; drainage prices of VÚMOP 2020; programme spending 2024-25.
* DERIVED BY US: everything per m³, per ha sheltered, per km, per m of height; the extra cost of broadleaves; crop swaps; the plan.
* FROM LITERATURE, mostly search extracts: Knoke 2016 and Knoke et al. 2022 (forest), topagrar (tillage), Pickering bunds,
  Lenzen dike, low-tech restoration, Cramer et al. 2018 (phosphorus, abstract), English leak repair, JRC water reuse. Links in the table.
* Exchange rates: 24.237 CZK/EUR (official for 2026 payments); 29 CZK/GBP and 22 CZK/USD are ASSUMED.

## Cheapest per unit of effect
No study ranks all measures; this list joins the literature with our unit costs.
1. **Holding water behind existing structures**: controlled drainage about 1 CZK a year per m³ (VÚMOP 2020: 10,000 CZK/ha,
   1,000-1,500 m³/ha, slopes under 5 %), low bunds 16, ponds 18, desilting 22, dug pools 60, town tanks 1,600.
2. **Beavers and low-tech wood in streams**: about a tenth of the price per km of machine work (Audubon Rockies, extract); beaver
   damage costs the whole state 6 mil. CZK a year.
3. **Phosphorus at small treatment plants**: about 500 CZK (22 EUR) per kg with our 0.3 kg per person; targeted buffer strips in
   Sweden 163 EUR/kg (PMC4329156, extract). Reviews for the Baltic also name plants and wetlands as cheapest.
4. **Mulch sowing and less rapeseed or wheat, more spring barley**: near zero or a gain. Barley left 2,200 CZK/ha more than winter
   wheat in 2020-24 and 10,000 more than rapeseed (full costs; the malting market sets the limit).
5. **Grass only where water runs together**: about 240,000 ha in Czechia, mostly such paths; grass there goes with 64 % fewer
   recorded erosion events (Horák et al. 2025, Soil & Water Res. 20(4), doi 10.17221/33/2025-SWR, abstract).

## Main obstacles
* **Land.** 72 % of farmland is leased (2023). The state reports that owners' refusal is the main brake: of 500 river measures
  204 had not begun by 2024. Land consolidation is the tool, but it built only 257 ha of erosion measures in the South Moravian,
  Olomouc and Zlín regions in all its years.
* **Drains.** Tile drains belong to the landowner since 1991, main ditches to the state; all owners must agree.
* **Farm rules.** Compulsory and paid measures overlap, which cuts the payment: cover crops reached 10,195 of 50,000 ha, afforestation
  1.9 ha. From 2026 the 10 ha limit for one crop on strongly eroding land is gone; 30 ha remains (GAEC 7). New drains are
  banned only on carbon-rich soils (GAEC 2).
* **Forest.** Deer; the change comes only with felling, about 1 % of the area a year; contributions favour broadleaves.
* **Water law.** Bunds and ponds are water works with a permit; a wetland above 300 m² needs a change of land use; pools in the
  inner protection zones of wells depend on the decree of each zone (not checked).
* **Towns.** Households and roads pay no rainwater charge, so disconnecting saves them nothing.
* **Groundwater is cheap**: 2-3 CZK/m³; the lower house voted 7 CZK from April 2027 (press, Nov 2026; not checked in the law).

## Not obtained
* NOO of 2025 and 2026 (only the cover page is public on mzp.gov.cz); AOPK, SFŽP, OPŽP, SZIF, ÚZEI, VÚMOP, Farmy.cz: hosts
  not reachable. Czech prices for: sealed surfaces, forest road drainage, concrete torrent check dams, dike setback, weir removal, water reuse,
  silage maize against clover, forest land. These rows are foreign or ASSUMED and marked low or very low.
* Uptake per region (national figures mostly); Austrian and Bavarian rates only from extracts.
* mzp.gov.cz crawl delay of 10 s kept; two files refused with 403 were not retried; pmo.cz was not opened (one figure, Jimramov,
  comes from a search extract of its bulletin). Licence: public documents of Czech authorities, quoted with source.
