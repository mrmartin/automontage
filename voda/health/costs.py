"""What the measures cost, and who pays (strand `costs`).

    python -m voda.health.costs        # writes data/health/costs/*.csv in a few seconds; needs no download

All prices were read by hand from the documents named in SRC (raw copies in data/raw/costs/, not in git) or from
search extracts; this file holds them, turns them into comparable numbers and writes the tables.

How a yearly cost is computed (real discount rate r = 3 %, life n years):

    annual = index * ( investment * r / (1 - (1 + r)**-n) + yearly )

  * investment and yearly are in CZK of the price year, WITHOUT VAT (add 21 % where the payer cannot reclaim it);
    `index` brings them to 2024 prices. Prices of 2024-2026 are left as they are (index 1).
  * yearly < 0 is an income or a saving. low = cheap for society, high = dear; they are not a confidence interval.
  * lost farm income is counted as a cost, subsidies are not counted as income (they only move the cost).
Numbers marked ASSUMED are ours and have no source. `inputs` in the table says how each number was put together.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/health/costs"
R = 0.03
EUR = 24.237     # CZK, official rate for the 2026 farm payments (AEKO manual 2026)
GBP, USD = 29.0, 22.0   # ASSUMED round rates of 2024-2026
VAT = 1.21
I2020 = 1.40     # construction 2020 -> 2024: coefficient of the ministry's price guide for water works, table 13
I2009 = 22932 / 11700   # 1.96: treatment plant for 100 PE in the ministry's guides of 2009 and 2024
I2011 = 1.5      # ASSUMED, German and English building prices about 2011 -> 2024

MZE = "https://mze.gov.cz/public/portal/mze/"
MZP = "https://mzp.gov.cz/system/files/"
SRC = {  # key: (source, link, how read)
    "noo": ("MZP, Costs of usual measures (NOO), version valid from 1 Nov 2023, annex 7 of call 5/2024",
            MZP + "2025-04/O610-NPO_POPFK_vyzva_c_5_2024_priloha_c_7_NOO-20240614.pdf", "document"),
    "aeko": ("MZe, AEKO manual 2026 (rates in EUR/ha)", MZE + "-a91908---3Xt_CJqJ/metodika-aeko-2026", "document"),
    "agro": ("MZe, Agroforestry manual 2026", MZE + "-a91928---kRzRGYfn/metodika-agrolesnictvi-2026", "document"),
    "les": ("MZe, Report on forests and forestry 2024, tables 3.11, 6.1.1, 6.1.2",
            MZE + "-a85392---35AYJG9Z/zprava-o-stavu-lesa-a-lesniho-hospodarstvi-cr-v-roce-2024", "document"),
    "afor": ("MZe, Overview of support for forestry and hunting, 1 Jul 2026",
             MZE + "-a97406---PL70WBy8/prehled-podpor-lesniho-hospodarstvi-a-myslivosti-k-1.-7.-2026", "document"),
    "zem": ("MZe/UZEI, Report on agriculture 2024 (crop costs, rents, land prices)",
            MZE + "-a80228---Wr7HZbnZ/zelena-zprava-2024", "document"),
    "hmz": ("MZe, SPU, VUMOP 2020, Plan of measures against drought: land consolidation and drainage systems",
            "https://mze.gov.cz/public/portal/-q2273---Z6T3GPXq/priloha", "document"),
    "vak": ("MZe, Price guide for water mains and sewers, price level 2024 (MZE-64871/2025)",
            MZE + "-q357559---rxddyUJT/metodicky-pokyn-401-2010-15000", "document"),
    "p410": ("MZe, Rules of programme 129 410", MZE + "-q308865---lk10fWYg/pravidla-129-410", "document"),
    "voda": ("MZe/MZP, Report on water management 2025", MZE + "-a101188---BOls_L4h/zprava-o-stavu-vodniho-"
             "hospodarstvi-ceske-republiky-v-roce-2025", "document"),
    "x2": ("MZe, Catalogue of measures, sheet X2 Upgrading treatment plants, Dec 2005",
           MZE + "-q364983---CQj2PvFK/x2-intenzifikace-nebo-modernizace-cov", "document"),
    "oov": ("MZP, Flood risk plan Danube 2026 (draft), annexes", MZP + "2026-08/OOV-Prilohy_Dunaj-20260831.pdf", "document"),
    "ryby": ("MZP, Concept of river passability, update 2026", MZP + "2026-09/OAZK-Koncepce_zpruchodneni_ricni_site_CR_"
             "akt26-20260907.pdf", "document"),
    "knoke": ("Knoke 2016, article in BLW 5/2016 (TU Munich)",
              "https://www.hef.tum.de/fileadmin/w00byd/hef/Artikel/BLW_5_05Feb2016_Artikel_Knoke.pdf", "search extract"),
    "ccf": ("Knoke et al. 2022, continuous cover against clear felling, Environ. Resource Econ.",
            "https://link.springer.com/article/10.1007/s10640-022-00719-5", "abstract (search extract)"),
    "till": ("topagrar, Pfluegen, Mulch- oder Direktsaat", "https://www.topagrar.com/acker/aus-dem-heft/"
             "pfluegen-mulch-oder-direktsaat-was-passt-9672531.html", "search extract"),
    "wind": ("Lesy CR, slides on renewing windbreaks (uses.cz, 2022/23)",
             "https://www.uses.cz/wp-content/uploads/2023/09/22_11_obnova_LCR-1.pdf", "search extract"),
    "bund": ("Environment Agency 2015, Slowing the flow, Pickering",
             "https://environmentagency.blog.gov.uk/2015/11/11/slowing-the-flow-working-with-nature-to-reduce-flood-risk-"
             "in-north-yorkshire", "search extract"),
    "leaky": ("Defra grants RP32/RP33; Villamizar et al. 2024, River Res. Appl. (27 barriers, 17,700 m3)",
              "https://eprints.whiterose.ac.uk/207255/", "search extract"),
    "ltpbr": ("Audubon Rockies, fact sheet on low-tech process-based restoration",
              "https://rockies.audubon.org/sites/default/files/ltpbr_fact_sheet.pdf", "search extract"),
    "ct": ("CT24, Svratka near Heralec back in its old channel",
           "https://ct24.ceskatelevize.cz/clanek/regiony/svratka-u-heralce-se-vratila-do-puvodniho-koryta-je-temer-o-kilometr-"
           "delsi-8853", "search extract"),
    "labe": ("Sub-basin plan 2009, sheets of measures LA100193, LA100196 (Prague)",
             "https://envis.praha.eu/plan_pov_hslabe_122009/C/4_LISTY_OPATRENI/C4_13/1_PROGRAM_OPATRENI/LA100193.pdf",
             "search extract"),
    "lenzen": ("NWRM case study: dyke relocation on the Elbe near Lenzen",
               "https://www.nwrm.eu/sites/default/files/case_studies_ressources/cs-de-01-elbe-final_version.pdf", "search extract"),
    "nku": ("Supreme Audit Office, audit 25/08 on rainwater subsidies, 2026", "https://nku.cz/assets/kon-zavery/k25008.pdf",
            "search extract"),
    "bobr": ("Ministry of Finance, answers on damage by protected animals, 2025 and 2026",
             "https://mf.gov.cz/assets/attachments/2026-03-24_Info-106-99-MF-13910-2026-74.pdf", "search extract"),
    "warnow": ("Cramer et al. 2018, phosphorus from 70 small treatment plants in the Warnow catchment, Ambio 47 (Suppl. 1), S146-S158",
               "https://link.springer.com/article/10.1007/s13280-017-0977-8", "abstract (search extract)"),
    "ofwat": ("Wessex Water 2024, PR24 leakage cost claim WSX-C07",
              "https://corporate.wessexwater.co.uk/media/tucl45kc/wsx-c07-enhancement-costs-leakage-and-smart-metering.pdf",
              "search extract"),
    "reuse": ("Pistocchi et al. 2018, JRC109870, potential of water reuse for irrigation in the EU",
              "https://publications.jrc.ec.europa.eu/repository/handle/JRC109870", "search extract"),
    "dam": ("Dam removal cost studies, USA (thesis with American Rivers data)", "https://core.ac.uk/download/157776584.pdf",
            "search extract"),
    "own": ("no source: ASSUMED by us", "", "assumption"),
}

# ---------------------------------------------------------------- crop economics (UZEI survey, 2020-2024, full cost)
YEARS = [2020, 2021, 2022, 2023, 2024]
CROPS = {   # cost CZK/ha, yield t/ha, price CZK/t
    "winter wheat": ([24568, 25256, 30292, 33431, 32513], [6.67, 6.85, 6.54, 6.83, 6.03], [3916, 4624, 6735, 5293, 4772]),
    "spring barley": ([20773, 20965, 24571, 27485, 27149], [5.43, 5.39, 5.54, 5.19, 5.42], [4404, 4668, 6728, 6549, 5933]),
    "grain maize": ([31255, 32144, 37254, 37356, 37063], [9.91, 9.93, 8.78, 8.02, 8.14], [3633, 4638, 6414, 5676, 4564]),
    "rapeseed": ([36274, 36466, 47355, 50291, 48889], [3.61, 3.10, 3.51, 3.57, 2.76], [9882, 11512, 16041, 11695, 11217]),
}


def crop_margins() -> pd.DataFrame:
    rows = []
    for c, (cost, y, p) in CROPS.items():
        rows += [dict(crop=c, year=t, cost_czk_ha=a, yield_t_ha=b, price_czk_t=q, margin_czk_ha=round(b * q - a))
                 for t, a, b, q in zip(YEARS, cost, y, p)]
    return pd.DataFrame(rows)


CM = crop_margins().pivot(index="year", columns="crop", values="margin_czk_ha")
WHEAT = 6.03 * 4772     # CZK/ha, sales of winter wheat 2024


def swap(old, new="spring barley"):
    """Yearly cost of growing `new` instead of `old`: the mean margin given up, +-1 standard error of the 5 years."""
    d = CM[old] - CM[new]
    se = d.std() / np.sqrt(len(d))
    return d.mean() - se, d.mean(), d.mean() + se


def annuity(n, r=R):
    return r / (1.0 - (1.0 + r) ** -n)


ROWS = []


def add(key, model, en, cz, unit, inv, yr, life, py, src, conf, who, block, inputs, index=1.0, vat=None):
    s = SRC[src]
    vat = vat or ("none in it" if src in ("noo", "p410", "voda") else "not applicable" if src in ("aeko", "agro", "afor", "zem", "bobr", "own") else "not stated, taken as none")
    ann = [index * (i * annuity(life) + y) for i, y in zip(inv, yr)]
    ROWS.append(dict(
        key=key, model_measure=model, label_en=en, label_cz=cz, unit=unit,
        invest_low=inv[0], invest_central=inv[1], invest_high=inv[2], yearly_low=yr[0], yearly_central=yr[1],
        yearly_high=yr[2], lifetime_y=life, price_year=py, index_to_2024=round(index, 2), vat_in_source=vat,
        annual_low=ann[0], annual_central=ann[1], annual_high=ann[2], confidence=conf, who_pays_now=who,
        main_obstacle=block, inputs=inputs, source=s[0], link=s[1], read_how=s[2]))


Z = (0, 0, 0)
LAND_ARABLE = 36.0      # CZK/m2, average 2024 (Farmy.cz, quoted in the report on agriculture 2024)
GRASS = np.array([312 - 95, 312, 390]) * EUR    # AEKO: grassing arable land, with the deduction / normal / species-rich by water


def forest():
    con, bro = 3500 * 21, 8000 * 24         # planting: seedlings per ha ASSUMED (usual standards) x NOO price incl. planting
    fence = 400 * (200 + 70)                # 1 ha square plot, wire fence 180-225 CZK/m, and its removal 70 CZK/m
    half, full = 0.5 * (bro - con), bro - con
    gov = "MZe contributions (NV 24/2026): 15 CZK per broadleaf or fir against 9, 50,000 CZK/ha for a secured stand against 20,000"
    game = "Browsing by deer; free only when a stand is cut (about 100-year cycle); owners expect more income from spruce"
    add("conifer_to_mixed", "conv", "Conifer stand replanted as mixed forest (half broadleaves or fir) when it is cut",
        "Přeměna jehličnatého porostu na smíšený při obnově", "ha of conifers converted",
        (half, half + 0.5 * fence, full), (0, 27 * EUR, 27 * EUR), 100, 2024, "noo", "medium", gov, game,
        f"EXTRA cost over replanting spruce. Half of (8000 x 24 - 3500 x 21 CZK); central also half of the plot fenced; high: "
        "all broadleaved. Lost timber income 27 EUR/ha a year (Knoke 2016). Check: a CZU thesis has 131 thousand CZK/ha for "
        "spruce and 288 for beech (2021, search extract); the Czech mean of all regeneration was 126 thousand in 2024")
    add("conifer_to_broadleaf", "conv", "Conifer stand replanted as pure broadleaved forest, fenced",
        "Přeměna jehličnatého porostu na listnatý, v oplocence", "ha of conifers converted",
        (full, full + fence, 1.2 * (full + fence)), (0, 123 * EUR, 123 * EUR), 100, 2024, "noo", "medium", gov, game,
        "8000 broadleaves against 3500 spruces; whole plot fenced; high +20 % ASSUMED. Lost income 123 EUR/ha a year for pure "
        "beech (Knoke 2016), which partly counts the planting twice")
    # thinning: the extra cost of entering more often
    cut = 391 + 301 + 87                    # felling, skidding, haulage, CZK/m3, 2024
    net = 1565 / VAT - cut                  # what a cubic metre leaves the owner
    grow = 6.64 * net                       # yearly growth in value, 6.64 m3/ha felled a year on average
    add("repeated_thinning", "thin", "Forest kept open by thinning every 8 years or so",
        "Opakované probírky, trvale prosvětlený les", "ha of forest kept open", (0, 0.3 * cut * 40, 18852),
        (0, 0.05 * grow, 0.10 * grow), 8, 2024, "les", "low", "Owner; MZe pays 10,000 CZK/ha for tending stands under 40 years",
        "Dense old stands become unstable when opened; needs skilled marking; no payment for older stands",
        "Extra cost of small cuts: 40 m3/ha per entry (ASSUMED) x 779 CZK/m3 x 30 % (selective felling, NOO); growth 5 % lower "
        "(ASSUMED). High: a thinning without sale of wood, 18,852 CZK/ha (mean 2024). Low: no extra cost, as Knoke et al. 2022 "
        "find continuous cover at least as profitable as clear felling")
    add("forest_road_drainage", "roads", "Water bars and rills that lead water off forest roads and skid trails into the stand",
        "Svodnice a rozptýlení vody z lesních cest a přibližovacích linek do porostu", "ha of forest",
        (375, 1875, 4500), (40, 190, 450), 10, 2024, "own", "very low",
        "Zlin region paid 7.5 mil. CZK for this in 2024; MZe intervention 40.73 (max 8 mil. CZK per project)",
        "Fast hauling roads are built to shed water; needs yearly cleaning",
        "ASSUMED: 30 m of road and skid trail per ha, one bar every 40 m, 500 / 2500 / 6000 CZK each, 10 % upkeep a year. "
        "Hauling roads alone are 17.7 m/ha in Czechia (47,582 km). No price list found")
    add("arable_to_forest", "", "Arable land planted with forest", "Zalesnění orné půdy", "ha",
        ((2923 + 643 * 5) * EUR, (3879 + 643 * 5) * EUR, 1.3 * (3879 + 643 * 5) * EUR), (190 * EUR, 459 * EUR, 459 * EUR), 100,
        2026, "afor", "medium", "CAP plan: 3879 EUR/ha to plant, 643 a year for 5 years, 459 a year for 10 years",
        "Land becomes forest for good; almost nobody applies (1.9 ha in 2025)",
        "CAP rates as cost; lost income 459 EUR/ha a year taken for the whole life, no timber income counted")


def farmland():
    dzes = "Farmers fear lower yields and new machines; three quarters of the land (72 %) is leased, owners see no gain"
    mulch = np.array([-42 * EUR, 50 * EUR, 0.10 * WHEAT])
    cover = np.array([154 - 56, 154, 206]) * EUR
    add("residue_cover", "care", "Mulch sowing: residues left on the field", "Bezorebné setí do mulče, posklizňové zbytky", "ha of arable land a year",
        Z, tuple(mulch), 1, 2024, "till", "medium", "Whole-farm eco-scheme (1578 CZK/ha in 2025) and GAEC 5 on eroding slopes; no separate payment",
        dzes, "Low: 42 EUR/ha cheaper than the plough. Central: 50 EUR/ha, the Austrian OePUL 2023 payment (search extract). "
        "High: yield 10 % lower (ASSUMED), 28,776 CZK/ha of wheat sold")
    add("no_till", "care", "No-till or strip-till", "Přímé setí, strip-till", "ha of arable land a year", Z,
        (-100 * EUR, 80 * EUR, 0.20 * WHEAT), 1, 2024, "till", "low", "As residue cover", dzes + "; weeds without glyphosate",
        "Low: 100 EUR/ha cheaper than the plough. Central: OePUL payment 80 EUR/ha. High: yield 20 % lower (UK farm survey, extract)")
    add("cover_crops", "care", "Cover crops between main crops", "Meziplodiny", "ha of cover crop a year", Z, tuple(cover), 1, 2026,
        "aeko", "medium", "AEKO 154 EUR/ha; in 2025 10,195 ha in the whole country against 50,000 planned",
        "Late harvests, dry August; the rate is cut where cover is already compulsory",
        "AEKO rate 2026; low: with the 56 EUR deduction for compulsory cover; high: + 1/3 ASSUMED")
    s = mulch + cover * np.array([0.2, 1 / 3, 1.0])
    add("soil_care_package", "care", "Soil care: mulch sowing every year and cover crops every third year",
        "Balíček péče o půdu: mulč každý rok, meziplodina každý třetí rok", "ha of arable land a year", Z, tuple(s), 1, 2026, "aeko",
        "medium", "Eco-scheme, AEKO", dzes, "Sum of the two rows above; cover crops on 20 % / 33 % / 100 % of the land (ASSUMED)")
    mk = "Malting-barley market is limited; maize feeds biogas plants and cattle; rapeseed is under biofuel rules"
    for k, old, cz in (("spring_barley_for_wheat", "winter wheat", "ozimé pšenice"),
                       ("spring_barley_for_rapeseed", "rapeseed", "řepky"), ("spring_barley_for_maize", "grain maize", "kukuřice na zrno")):
        add(k, "", f"Spring barley instead of {old}", f"Jarní ječmen místo {cz}", "ha a year", Z, swap(old), 1, 2024, "zem",
            "medium", "Nobody; crop rotation rule GAEC 7", mk,
            "Difference of the mean margins 2020-2024 before support (full cost, UZEI survey), +- 1 standard error; a negative "
            "number means that the farmer gains")
    add("clover_for_silage_maize", "", "Clover or alfalfa instead of silage maize", "Jeteloviny místo silážní kukuřice", "ha a year", Z,
        (-100 * EUR, 0, 100 * EUR), 1, 2024, "own", "very low", "Support for protein crops", mk,
        "ASSUMED +-100 EUR/ha around zero; a Bavarian comparison puts alfalfa and clover-grass ahead of silage maize per ha "
        "(topagrar, extract without numbers). No Czech margins found")
    adm = "Tenant needs the owner's consent; land grassed for 5 years may count as permanent grassland (GAEC 1, 9)"
    add("arable_to_grass", "", "Arable land turned to grass", "Zatravnění orné půdy", "ha", Z, tuple(GRASS), 1, 2026, "aeko", "good",
        "AEKO 312 EUR/ha a year; 1362 ha of 3957 planned under the water-related titles", adm,
        "AEKO rate = lost income + sowing. Check: mean wheat margin 2020-24 of 4,100 CZK/ha + sowing 23,320 CZK/ha (NOO) over 20 years = 5,700")
    add("grassed_flow_path", "stream", "Grass on the lines where water runs together in fields", "Zatravnění drah soustředěného odtoku", "ha of grass", Z,
        (312 * EUR, 482 * EUR, 550 * EUR), 1, 2026, "aeko", "good", "AEKO title DSO, 482 EUR/ha a year", adm + "; strips cut the field in two",
        "AEKO 2026; high: the Austrian OePUL payment of 550 EUR (search extract)")
    add("buffer_strip_water", "stream", "Grass strip along water on arable land", "Zatravněný pás podél vody na orné půdě", "ha of strip", Z,
        (337 * EUR, 390 * EUR, 800 * EUR), 1, 2026, "aeko", "good", "Strips of GAEC 4 and of the eco-scheme (at least 6 m, 6,200 ha in 2025); AEKO beyond that",
        adm, "AEKO 2026 along water; high: Bavarian KULAP 800 EUR/ha (search extract). 6 m on both banks is 1.2 ha per km")
    add("infiltration_swale", "", "Grassed swale or balk along the contour, built", "Zasakovací průleh, protierozní mez", "m2",
        (150, 200, 260), (0.5, 1.9, 4.3), 50, 2024, "noo", "good", "Land consolidation (SPU), OPZP, NPZP: up to 100 %",
        "Public land strip or owner's consent; in practice only through land consolidation",
        "NOO ZE31a 200 CZK/m2, +-25-30 % ASSUMED; upkeep: mowing 13,610-35,000 CZK/ha plus lost farm income 7,562 CZK/ha")
    belt = np.array([300e3, 500e3, 800e3])
    side = "Owner of the strip loses the land, the neighbours gain; roots, shade, drains; needs 10-30 years to work"
    add("windbreak_belt", "hedge", "Windbreak or wooded balk, per ha of trees", "Větrolam, výsadba", "ha of trees", tuple(belt),
        (GRASS[0], GRASS[1] + 5000, GRASS[2] + 15000), 60, 2022, "wind", "medium", "OPZP, NPZP, SPU up to 90-100 %; agroforestry 4353 EUR/ha + 754 a year",
        side, "Lesy CR: about 0.5 mil. CZK/ha to renew. Check from NOO: 4000 trees x 24 + 1364 m of fence x 200 + 3 years of care x 66,000 "
        "= 567 thousand. Low and high ASSUMED. Yearly: farm income lost + upkeep 0 / 5,000 / 15,000 CZK (ASSUMED)")
    add("windbreak_sheltered", "hedge", "Windbreaks, per ha of field in their shelter", "Větrolamy na ha chráněné orné půdy", "ha of sheltered arable land",
        tuple(belt / np.array([25, 20, 10])), (GRASS[0] / 25 - 0.05 * WHEAT, (GRASS[1] + 5000) / 20, (GRASS[2] + 15000) / 10), 60, 2022,
        "wind", "low", "As above", side, "Belt 15 m wide and 15 m high shelters 20 times its height on the lee side (ASSUMED): 1 ha of trees for 20 ha "
        "(low 25, high 10). Only the low value counts a gain in yield, 5 % (reviews: 5-25 %, search extracts)")
    add("agroforestry", "hedge", "Tree rows in fields", "Agrolesnický systém", "ha of agroforestry", (0.7 * 4353 * EUR, 4353 * EUR, 1.3 * 4353 * EUR),
        (380 * EUR, 754 * EUR, 754 * EUR), 40, 2026, "agro", "medium", "CAP plan: 4353 EUR/ha + 754 a year for 5 years; 2015 ha founded in 2025 (search extract)",
        "Same as windbreaks; care payment ends after 5 years", "CAP rates taken as cost; low 30 % less, high 30 % more to plant (ASSUMED)")


def retention():
    permit = "Owner's consent, change of land use for wetlands above 300 m2, water permit; not in the inner protection zone of wells"
    who = "OPZP 1.3, NPZP, NPO: 80-100 %; Lesy CR own programme"
    d = 0.5
    pool = np.array([330 / d, (410 + LAND_ARABLE) / d * 1.1, (480 + 36 + 15) / d * 1.1])
    add("pool_m2", "", "Pool or wetland dug by machine, per m2 of water", "Tůň, mokřad (strojně)", "m2", (330, 410, 480), (3, 4, 5), 30, 2024,
        "noo", "good", who, permit, "NOO VE18a spoil left on site 330; VE18b taken up to 2 km 410; VE18c further 480; plus 15,000 CZK once per site; upkeep "
        "1 % a year and 30 years ASSUMED. Without land and design")
    add("pool_m3", "pools", "Pools and wet hollows, per m3 held, with land and design", "Tůně a mokřady na m3 zadržené vody", "m3 of storage", tuple(pool),
        tuple(0.01 * pool), 30, 2024, "noo", "medium", who, permit,
        "0.5 m mean depth as in the model. Low: 330 CZK/m2 only (the price used in the report so far). Central: 410 + land at 36 CZK/m2 + 10 % design "
        "(ASSUMED). High: 480 + land + 15,000 CZK per 1000 m2 + 10 %")
    add("bund_m3", "pools", "Low timber or earth bund across a valley floor, per m3 held for a flood", "Nízká hrázka v nivě na m3 zadržené vody", "m3 of storage",
        (5000 * GBP / 3600, 5000 * GBP / 1300, 14 * EUR), (1, 3, 10), 20, 2010, "bund", "low", "Nobody yet in Czechia; OPZP and Lesy CR could",
        "Counts as a water work (permit, safety); empties within a day or so, so it holds floods rather than feeding streams unless it stands on "
        "permeable ground", "Pickering: about 5,000 GBP each, 1,300 and 3,600 m3. High: retention ponds on the Lamone, Italy, 14 EUR/m3 (JRC, extract). "
        "Upkeep 3 % ASSUMED", index=I2011)
    add("leaky_dam", "pools", "Leaky wood dam in a small stream", "Dřevěná přehrážka v toku (propustná)", "piece", (80 * GBP, 10000, 764 * GBP), (0, 500, 1000), 10, 2024,
        "leaky", "medium", "NOO item VE02b pays 10,000 CZK for small dams on drained wetlands", "Stream manager must agree; wood can drift to culverts",
        "Low: about 80 GBP on English farms. Central: NOO VE02b 10,000 CZK. High: English grant RP33, 764 GBP. One barrier held about 650 m3 of flood "
        "water in one English valley. Life 10 years ASSUMED")
    add("ditch_block", "drains", "Dam in a drainage ditch or on a wet meadow", "Přehrážka na odvodňovací rýze", "piece", (5000, 10000, 38500), (0, 200, 500), 20, 2024,
        "noo", "good", who, "Ditch owner (state: SPU) and all neighbours must agree", "NOO VE02b simple 10,000, VE02c double or sheet-pile 38,500; low ASSUMED")
    depth = 1.2
    pond = lambda P: [P * 775, 1.55e6 + (P - 2000) * 475, 2.5e6 + (P - 4000) * 415, 4.99e6 + (P - 1e4) * 356, 8.55e6 + (P - 2e4) * 300,
                      17.55e6 + (P - 5e4) * 200][int(np.searchsorted([2000, 4000, 1e4, 2e4, 5e4], P))]
    a = np.array([pond(5e4) / 5, pond(1e4), pond(2e3) / 0.2])
    add("pond_new_ha", "", "Pond built or fully rebuilt, per ha of water", "Rybník, výstavba nebo celková obnova", "ha of water", tuple(a), tuple(0.01 * a), 80, 2024,
        "noo", "good", "MZe 129 380 (70 %, 1 project in 2025), 129 490 (127 projects, 163 mil. CZK), OPZP",
        "Water balance: a pond loses more water than a field; land; safety of the dam", "NOO VE10: 5 ha / 1 ha / 0.2 ha ponds. Upkeep 1 % ASSUMED")
    add("pond_new_m3", "", "Pond, per m3 of volume", "Rybník na m3 objemu", "m3 of storage", tuple(a / 1e4 / depth), tuple(0.01 * a / 1e4 / depth), 80, 2024, "noo",
        "medium", "As above", "As above", "Mean depth 1.2 m ASSUMED")
    add("pond_desilt", "", "Mud taken out of a pond, per m3 of volume won back", "Odbahnění", "m3 of storage", (300, 430, 600), Z, 30, 2024, "noo", "good",
        "OPZP, 129 490 (municipalities)", "Mud with metals becomes waste; farmland to spread it on", "NOO VE05a 430; +-30 % and 30 years ASSUMED")
    add("beaver", "stream", "Beavers left to work, whole country", "Bobr, náhrady škod", "country a year", Z, (3.34e6, 6.13e6, 6.47e6), 1, 2025, "bobr", "good",
        "State (Ministry of Finance, act 115/2000)", "Conflicts with dikes, drains and crops, most of all around Breclav and Znojmo",
        "Compensation paid 2022 / 2025 / 2024. In the Brdy hills beavers made a wetland for which a 30 mil. CZK project had waited for permits")


def drains():
    all_ = "Drains belong to the landowner since 1991, main ditches to the state; ALL owners must agree; plans are missing"
    add("drain_removal", "drains", "Tile drains taken out of work over a whole field", "Eliminace odvodnění", "ha of drained land", (70e3, 110e3, 150e3),
        (0, GRASS[1] / I2020, GRASS[2] / I2020), 100, 2020, "hmz", "medium", "OPZP, NPZP; almost never done", all_ + "; wet land leaves arable use",
        "VUMOP: 110-160 CZK per m of drain, 70-150 thousand CZK/ha. Yearly: farm income lost at the grassing rate; low 0 where the drains have failed. "
        "NOO VE15a pays 1650 CZK/m2 but only for the strip dug up", index=I2020)
    add("drain_control", "drains", "Controlled drainage: outlets with a weir", "Regulační drenáž", "ha of drained land", (7e3, 10e3, 15e3), (0, 200, 500), 30, 2020, "hmz",
        "medium", "Nobody in particular", all_ + "; only on slopes under 5 %, somebody must work the weirs",
        "VUMOP: about 10,000 CZK/ha, holds 1000-1500 m3/ha; range and upkeep ASSUMED", index=I2020)
    add("drain_block_points", "drains", "Drains stopped at the collector only", "Zaslepení svodných drénů v bodech", "ha of drained land", (5000, 10000, 38500),
        (0, GRASS[1] / 2, GRASS[1]), 50, 2024, "noo", "low", "As drain removal", all_, "One simple dam (NOO VE02b) per ha, ASSUMED; half the area loses its use as arable land "
        "(ASSUMED). No measured price found")


def towns():
    sys_ = "OPZP 1.3.4 and NZU rainwater grants; new buildings must do it anyway (building act)"
    law = "Households and roads are exempt from the rainwater charge, so nobody saves by disconnecting; buried pipes, little space in centres"
    add("unseal", "unseal", "Sealed surface led into the ground", "Odpojení zpevněné plochy do vsaku", "m2 of sealed surface", (50, 400, 970), (1, 4, 10), 30, 2024, "own",
        "low", sys_, law, "Low: grass swale 0.17 m2 per m2 of roof (Dortmund guide, extract) x 200 CZK/m2 (NOO) + inlets. Central: 30 l/m2 stored in a gravel trench at "
        "115-160 GBP/m3 of 2009 (Bath strategy, extract) + as much again for the retrofit, ASSUMED. High: taking up asphalt, 40 EUR/m2 (Dortmund pays half, max 20). "
        "A payer of the rainwater charge (54 CZK/m3 of about 0.5 m a year) would save some 27 CZK/m2 a year")
    add("rain_tank", "", "Rainwater tanks and green roofs in the public programme, per m3", "Akumulace dešťové vody v dotačních projektech", "m3 of storage",
        (10e3, 30e3, 45e3), (100, 300, 900), 40, 2024, "nku", "low", sys_, "Dear; more often built for the grant than for the water",
        "776 mil. CZK of support for 190 projects with 25,580 m3 committed (green roofs included): 30,000 CZK/m3; range and upkeep ASSUMED")


def rivers():
    own = "Land along the stream has hundreds of owners; stream managers must keep the old capacity; permits take years"
    who = "NPZP call Oct 2025: 3 bn CZK, 60-100 %; OPZP 1.3; river authorities"
    add("stream_small", "stream", "Small stream given back a winding, shallow bed (orders 1-3)", "Revitalizace malého toku", "km of stream", (6e6, 9e6, 13.25e6),
        (0, 3 * GRASS[1], 10 * GRASS[1]), 80, 2024, "noo", "medium", who, own, "NOO VE07e 1200 CZK/m2 x 5 / 7.5 m of width; high: Svratka at Heralec, 33.8 mil. CZK for "
        "about 2.55 km of new bed. Jimramov: 4.7 mil. CZK for 426 m = 11 mil./km. Yearly: 0 / 3 / 10 ha of farmland per km given to the stream")
    add("stream_lowtech", "stream", "Low-tech renewal by hand: wood, posts, brush dams, banks left to erode", "Samovolná renaturace s podporou dřevem", "km of stream",
        (50e3 / 1.609 * USD, 75e3 / 1.609 * USD, 1.65e6), (0, 3 * GRASS[1], 10 * GRASS[1]), 20, 2024, "ltpbr", "low", "NOO VE07i pays 1650 CZK/m2 of spots treated",
        own + "; seen as neglect by managers", "50-100 thousand USD per mile against 600-1000 thousand for machine work (USA). High: NOO VE07i on 1 m2 per metre of stream")
    add("stream_medium", "stream", "Larger stream or river widened and freed (orders 4-6)", "Revitalizace většího toku", "km of stream", (16.5e6, 25e6, 41e6),
        (0, 5 * GRASS[1], 15 * GRASS[1]), 80, 2024, "noo", "medium", who, own, "NOO VE07f 1650 CZK/m2 x 10 / 15 / 25 m")
    add("river_town", "", "Large river widened near a town with flood protection", "Přírodě blízká úprava řeky ve městě", "km of river", (44e6, 80e6, 124e6), Z, 80, 2024,
        "oov", "low", "MZe 129 360, state budget", "Buried networks, buildings, bridges", "Morava in Olomouc, km 230.7-231.9: 150 mil. CZK. Low and central ASSUMED")
    add("stream_open", "stream", "Piped stream brought to daylight", "Otevření zatrubněného toku", "km of stream", (2000 * I2009 * 1e3, 8e6, 10000 * I2009 * 1e3),
        (0, 1.5 * GRASS[1], 5 * GRASS[1]), 80, 2024, "labe", "low", who, own + "; the pipe carries drain water of several owners",
        "2009: 2000-5000 CZK/m for small, 4000-10,000 for medium streams in towns, x 1.96 to 2024; central near the price of a new small bed")
    trees = np.array([0, 2500 * (24 + 0.3 * 170) + 3 * 13000, 500e3])
    add("riparian_trees", "stream", "Trees along a stream", "Břehový porost, lesní pás podél toku", "ha of strip", tuple(trees), (0, 390 * EUR, 390 * EUR + 5000), 60, 2024, "noo",
        "medium", "OPZP, NPZP; river authority on its own land", "Farm payments are lost on wooded land unless it is a listed landscape feature; managers want access to the bank",
        "Low: leave the bank alone. Central: 2500 trees/ha, a third with a tube, 3 weedings (NOO prices). High: price of windbreaks. 6 m on both banks is 1.2 ha/km")
    add("dike_setback", "", "Dike moved back, floodplain flooded again", "Odsazení hráze, připojení nivy", "ha of floodplain", (1.5e6 / 420 * EUR, 13e6 / 420 * EUR, 1.8 * 13e6 / 420 * EUR),
        (0, GRASS[1] / I2011, 459 * EUR / I2011), 80, 2011, "lenzen", "low", "None used so far; flood programme 129 360, OPZP", own + "; farmers and towns fear floods",
        "Lenzen on the Elbe: 13 mil. EUR for 420 ha, of which 1.5 to open the old dike (= low, where no new dike is needed); high +80 % ASSUMED; without buying land",
        index=I2011)
    add("fish_pass", "", "Fish pass, per m of height", "Rybí přechod na m výšky", "m of height", (0.75e6, 5.2e6, 10e6), (5e3, 30e3, 60e3), 50, 2024, "noo", "medium",
        "OPZP 1.3.1; 13 fish passes built in the country in 2020-25", "Unclear owners of weirs, rights to use water, power plants",
        "NOO: bypass 32,200 CZK/m2 x 4 m x 40 m per m of height = 5.2 mil.; slot pass 319,165 CZK per m of axis, 15-20 m = 4.8-6.4 mil.; low: brush pass in a sluice 38,320 CZK/m. "
        "Plus 0.23-0.82 mil. CZK of monitoring. Whole passes at smaller weirs: up to 30 mil. (MZP 2026)")
    add("weir_removal", "", "Useless weir or step taken out, per m of height", "Odstranění příčné překážky na m výšky", "m of height", (0.1e6, 1.6e6, 2.2e6), Z, 100, 2024, "dam", "low",
        "OPZP 1.3.1, river authorities", "Owner and water right; ground water and foundations upstream",
        "US data: 73-100 thousand USD per m of height, small ones 40 thousand; low: a step under half a metre, 60 m2 of bed at 1650 CZK/m2 (NOO VE07i)")
    add("wet_meadow_care", "", "Wet meadow mown with light machines", "Péče o podmáčené louky", "ha a year", Z, (500 * EUR, 691 * EUR, 30390), 1, 2026, "aeko", "good", "AEKO 691 EUR/ha",
        "Few people and machines for it", "AEKO 2026; high: NOO extensive grazing; low ASSUMED")


def water():
    cap = "Dear per head in small villages; the cost of running a plant stays with the village"
    who = "MZe 129 410 (60-70 %, max 50 mil. CZK), OPZP 1.4"
    add("village_sewer_wwtp", "", "Sewer and treatment plant for a village", "Kanalizace a ČOV pro malou obec", "person connected", (90e3, 165e3, 300e3), (800, 1200, 1850), 50, 2023, "p410",
        "good", who, cap, "Central: cap of eligible cost in 129 410, 165,000 CZK. High: up to 300,000 CZK (estav.cz, extract). Low and running cost 800/1200 ASSUMED; 1850 = sewerage price 54 CZK/m3 x 34 m3")
    add("wwtp_only", "", "Treatment plant alone, 100-1000 people", "ČOV 100-1000 EO bez kanalizace", "PE", (21305 / VAT, 22266 / VAT, 35000 / VAT), (400, 700, 1200), 30, 2024, "vak", "good", who, cap,
        "MZe price guide: 22,932 CZK/PE at 100 PE, 21,305 at 1000; reed bed 35,000; running cost ASSUMED", vat="21 %, taken out")
    add("wwtp_domestic", "", "Domestic treatment plant", "Domovní ČOV", "PE", (90e3 / VAT / 3, 135e3 / VAT / 3, 150e3 / 3), (1000, 2000, 3500), 20, 2024, "vak", "medium", "OPZP: max 80 % of 150,000 CZK",
        "Works only when looked after; phosphorus stays in", "MZe price guide 135,000 CZK for 2-4 PE; running cost ASSUMED", vat="21 %, taken out")
    p = np.array([0, 0, 2900 * 2.2])
    add("p_removal_pe", "", "Phosphorus precipitation at a plant of 2-10 thousand PE", "Srážení fosforu na ČOV", "PE", tuple(p), (80, 6.5 * EUR, 6.5 * EUR), 20, 2024, "warnow", "medium",
        "Operator, that is the sewerage price; OPZP", "Permits of small plants usually set no phosphorus limit (check with strand quality)",
        "Central: up to 6.5 EUR more per person a year (Cramer et al. 2018). Low: half of it, ASSUMED. High: plus the building cost of nutrient removal in sheet X2 of the "
        "ministry's catalogue (2005: 11,600 against 8,700 CZK/PE), x 2.2 to 2024 (ASSUMED); it includes nitrogen")
    kg = 0.3
    add("p_removal_kg", "", "The same, per kg of phosphorus kept out of the stream", "Srážení fosforu na kg P", "kg P a year", tuple(p / kg), (80 / kg, 6.5 * EUR / kg, 6.5 * EUR / kg), 20, 2024, "warnow", "low",
        "As above", "As above", "0.3 kg P per PE a year more removed (ASSUMED: load 0.6 kg, removal from 35 to 85 %)")
    ml = np.array([1.11e6, 3.62e6, 6.0e6]) / 365e3 * GBP
    add("leak_control", "pump", "Finding and repairing leaks, lower pressure", "Snížení ztrát ve vodovodech", "m3 saved a year", tuple(ml), (-7, -2, 0), 20, 2024, "ofwat", "low",
        "Water companies (tariffs); 129 403 pays 70 % of smart meters", "Losses are already low (13 %); small villages have no staff for it",
        "England: 1.11 mil. GBP per Ml/d allowed by the regulator, 3.62 median of the companies, 6.0 mean. Saved: abstraction charge 2 CZK/m3, 7 from April 2027 if the act passes")
    add("mains_renewal", "pump", "Water mains renewed only to stop leaks", "Obnova vodovodních řadů", "m3 saved a year", (3110e3 / 3000, 4300e3 / 988, 5850e3 / 988), (-7, -2, 0), 80, 2024, "vak", "medium",
        "Water companies", "Too dear for the water alone; worth it when the pipe is worn out anyway",
        "DN100 plastic 4704-7076 CZK/m with VAT, small-village factor 0.8-1.0; leaks 2707 l per km and day (2025) = 988 m3/km a year; low: a network leaking three times as much",
        vat="21 %, taken out")
    add("water_reuse", "pump", "Treated wastewater used for irrigation", "Recyklace vyčištěné vody", "m3 a year", Z, (0.08 * EUR, 0.5 * EUR, 1.0 * EUR), 1, 2018, "reuse", "low", "Nobody in particular",
        "EU rules on quality and risk plans; the stream loses the outflow in summer", "JRC: treatment 0.08, usual total up to 0.5 EUR/m3 with transport; high ASSUMED")
    add("replace_groundwater", "pump", "Wells replaced by water from a reservoir or regional main", "Náhrada podzemního zdroje", "m3 a year", Z, (8.64 - 2, 25, 59.95), 1, 2025, "voda", "low",
        "129 400 (3.1 bn CZK since 2020, 120 projects)", "Reservoirs are short of water in the same years; groundwater needs no costly treatment and is cheap (charge 2-3 CZK/m3)",
        "Low: raw river water 8.64 CZK/m3 less the abstraction charge. High: retail price of water. Central ASSUMED")
    add("irrigation_drip", "", "Old sprinklers replaced by drip, per ha", "Kapková závlaha místo postřiku", "ha irrigated", (60e3, 93e3, 130e3), (0, 2000, 5000), 15, 2025, "voda", "medium",
        "MZe 129 310: 27 mil. CZK in 2025, max 93,000 CZK/ha for drip", "Saved water is mostly used to irrigate more land; surface water for irrigation is free on the Morava",
        "Cap of 129 310; 51 mil. CZK for 398 ha = 128 thousand with pumps. At 400 m3/ha saved (ASSUMED) about 24 CZK/m3")


def land():
    o = "Owners rarely sell; 72 % of farmland is leased"
    add("land_arable", "", "Buying arable land", "Výkup orné půdy", "m2", (29, LAND_ARABLE, 45), Z, 1000, 2024, "zem", "medium", "Municipalities, SPU, river authorities", o,
        "Average 2024: Farmy.cz 36.0, cadastre 35.2, PGRLF 38.0. Low: Blansko (extract). High ASSUMED for the Hana and South Moravia")
    add("land_grass", "", "Buying meadow", "Výkup trvalého travního porostu", "m2", (18, LAND_ARABLE / 1.38, 33), Z, 1000, 2024, "zem", "low", "As above", o,
        "Arable land is about 38 % dearer than grassland (e15, extract); range ASSUMED")
    add("land_forest", "", "Buying forest land with its stand", "Výkup lesa", "m2", (4.7, 15, 30), Z, 1000, 2025, "own", "very low", "As above", o,
        "No market average found. Low: one expert opinion of 2025 (two plots at Primda, extract). Central and high ASSUMED")
    add("land_rent", "", "Renting farmland", "Pachtovné", "ha a year", Z, (2368, 4176, 5305), 1, 2024, "zem", "good", "Farmers", o,
        "Average 4,176 CZK/ha; mountain area, natural persons 2,368; beet area, companies 5,305")


# ---------------------------------------------------------------- who pays: programmes
PROG = [  # programme, budget a year (mil. CZK), year, what it pays, uptake, regional figure, source
    ("NPZP call Oct 2025 (MZP/SFZP): near-natural flood measures and streams", "3000 (whole call)", "2025-", "Stream restoration, floodplains; 60-100 %", "running", "", "sucho"),
    ("OPZP 2021-27, 1.3 climate and nature", "375 paid in 2025 (5400 for the period)", 2025, "Pools, wetlands, streams, trees, fish passes; 80-100 %", "about 7 % of the allocation in 2025", "", "sucho"),
    ("OPZP 1.3.4 rainwater in towns", "700 (86th call), 2480 earlier call 19 for 143 projects", "2025-26", "Swales, tanks, green roofs, permeable surfaces", "audit 25/08: 190 projects, 776 mil. CZK, 25,580 m3", "", "nku"),
    ("NPZP call Nov 2024, landscape features", "400 + 100 on farmland (whole call)", "2024-25", "Pools, trees, balks", "", "South Moravia and Vysocina included", "sucho"),
    ("NPO-POPFK and NPZP (recovery plan)", "137 and 270", 2025, "Nature and landscape", "ended 2025/26; PPK and POPFK opened no call in 2025", "", "sucho"),
    ("All MZP landscape-water spending", "782", 2025, "Sum of the above", "", "", "sucho"),
    ("CAP eco-scheme, basic and premium", "5594", 2025, "1578 CZK/ha (premium 17,521): soil cover, 6 m strips by water, non-productive land", "86,000 ha non-productive land, 6,200 ha strips by water", "", "voda"),
    ("AEKO grassing of arable land", "62.5", 2025, "312-1136 EUR/ha a year", "3,899 ha new; water-related titles 1,362 of 3,957 ha planned", "", "sc5"),
    ("AEKO cover crops", "18.2", 2025, "152-154 EUR/ha", "10,195 of 50,000 ha planned; target cut to 20,000", "", "sc5"),
    ("CAP afforestation of farmland", "13.8", 2025, "3879 EUR/ha + care + lost income", "1.9 ha, 8 of 80 applicants planned", "", "sc5"),
    ("CAP agroforestry", "54 (planting)", 2025, "4353 EUR/ha + 754 a year", "610 ha 2023, 1140 ha 2024, 2015 ha 2025 (search extract)", "", "agro"),
    ("Forest contributions MZe (NV 24/2026, before 30/2014)", "1733", 2025, "Regeneration, securing, tending; more for broadleaves and fir", "825 mil. CZK for broadleaves and fir on 9,744 ha in 2024", "", "les"),
    ("Zlin region: slowing runoff on forest roads", "7.5", 2024, "Water off forest roads into the stand", "", "Zlin region only", "les"),
    ("Land consolidation (SPU)", "1786 (2024: 1497)", 2025, "Roads 631, water 158, ecology 98, erosion 58 mil. CZK in 2024", "4,792 of 13,076 cadastral areas done",
     "anti-erosion measures built since 1991: South Moravia 91 ha, Olomouc 98 ha, Zlin 68 ha", "zem"),
    ("MZe 129 380 ponds", "0.6", 2025, "70 %, max 3 mil. CZK/ha", "1 project", "", "voda"),
    ("MZe 129 490 small reservoirs and streams", "163", 2025, "Repairs and building", "127 projects; call for 300 mil. in 2026 (search extract)", "Povodi Moravy 25.3 mil. CZK, 12 projects", "voda"),
    ("MZe 129 360 and 129 500 flood prevention", "415 and 425", 2025, "Dry basins, dikes, channels", "", "Povodi Moravy 132.7 mil. CZK (129 500)", "voda"),
    ("MZe 129 410 water supply and sewers", "1037", 2025, "60-70 %, max 50 mil. CZK, 165,000 CZK per person", "24,200 people on sewers and 103 plants since 2021", "", "voda"),
    ("MZe 129 400 drought and water supply", "463", 2025, "Mains, sources", "120 projects, 3.1 bn CZK since 2020", "", "voda"),
    ("OPZP 1.4 water and wastewater", "3012 drinking water, 1335 wastewater", 2025, "Mains, sewers, plants", "", "", "voda"),
    ("MZe 129 310 irrigation", "27", 2025, "Drip, pivots, pumps", "150 ha drip, 248 ha pivots", "Hustopece scheme planned at 2 bn CZK", "voda"),
    ("NZU rainwater tanks for houses", "479 (since the start)", 2025, "Tanks, about 44,400 CZK per house", "10,783 payments", "", "sucho"),
    ("Beaver compensation (Ministry of Finance)", "6.1", 2025, "Damage to crops and trees", "6.5 in 2024, 3.3 in 2022", "Breclav and Znojmo have most damage", "bobr"),
]
SRC["sucho"] = ("MZe/MZP, Report on the drought concept 2025", MZE + "-a92380---TcYBnJkD/koncepce-ochrany-pred-nasledky-sucha-pro-uzemi-"
                "ceske-republiky-za-rok-2025", "document")
SRC["sc5"] = ("MZe, annex to the annual report on the CAP plan, FY2025", MZE + "-a98728---I0BLieYG/priloha-k-vyrocni-zprave-sc5", "document")


def plan_cost(t: pd.DataFrame) -> pd.DataFrame:
    """The half-effort plan of docs/REPORT.md section 6 (306 catchments) with every lever priced, not only retention."""
    a = pd.read_parquet(ROOT / "data/model/unit_attrs.parquet").set_index("uid")
    area = pd.read_parquet(ROOT / "data/model/units.parquet").set_index("uid").area_km2
    f = pd.read_csv(ROOT / "data/results/tables/feasible_catchments.csv")
    ix = f[f.least_effort_pct <= 50].uid.values
    ha = lambda c: float((a.loc[ix, c] * area.loc[ix]).sum() * 100)
    sealed = 0.35       # impervious share of the built-up class in the model (voda/model/params.py)
    q = {"conifer_to_mixed": 44000, "repeated_thinning": 70000, "residue_cover": 28000, "windbreak_sheltered": 0.4 * (ha("f_crop") + ha("f_crop_drained")),
         "pool_m3": 8e6, "unseal": 0.40 * sealed * ha("f_builtup") * 1e4, "drain_removal": 0.5 * ha("f_crop_drained")}
    t = t.set_index("key")
    rows = []
    for k, n in q.items():
        r = t.loc[k]
        g = r.index_to_2024
        rows.append(dict(key=k, amount=round(n), unit=r.unit, invest_bn_low=n * g * r.invest_low / 1e9, invest_bn_central=n * g * r.invest_central / 1e9,
                         invest_bn_high=n * g * r.invest_high / 1e9, annual_mil_low=n * r.annual_low / 1e6, annual_mil_central=n * r.annual_central / 1e6,
                         annual_mil_high=n * r.annual_high / 1e6))
    d = pd.DataFrame(rows)
    s = d.select_dtypes("number").drop(columns="amount").sum()
    return pd.concat([d, pd.DataFrame([dict(key="sum (without groundwater pumping)", **s)])], ignore_index=True).round(2)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (forest, farmland, retention, drains, towns, rivers, water, land):
        f()
    t = pd.DataFrame(ROWS)
    num = [c for c in t if c.startswith(("invest_", "yearly_", "annual_"))]
    t[num] = t[num].map(lambda v: float(f"{v:.4g}"))
    assert (t.annual_low <= t.annual_central).all() and (t.annual_central <= t.annual_high).all() and t.key.is_unique
    t.to_csv(OUT / "unit_costs.csv", index=False)
    p = pd.DataFrame([dict(programme=a, budget_mil_czk_a_year=b, year=y, pays_for=w, uptake=u, region=g, source=SRC[s][0], link=SRC[s][1], read_how=SRC[s][2])
                      for a, b, y, w, u, g, s in PROG])
    p.to_csv(OUT / "programmes.csv", index=False)
    m = crop_margins()
    m.to_csv(OUT / "crop_margins.csv", index=False)
    c = plan_cost(t)
    c.to_csv(OUT / "plan_cost.csv", index=False)
    print(t[["key", "unit", "invest_central", "annual_low", "annual_central", "annual_high", "confidence"]].to_string())
    print(m.groupby("crop").margin_czk_ha.agg(["mean", "min", "max"]).round(0))
    print(c.to_string())


if __name__ == "__main__":
    main()
