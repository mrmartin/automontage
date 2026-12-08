"""Hand-transcribed national forest series (Czech Republic), quoted from MZe/NLI/ÚHÚL documents.

Every row is a number printed in the cited table. Page numbers are 1-based PDF pages.
Read by voda/prep/forest_tables.py, which writes the tidy CSVs in data/veg/forest/.
"""

ZZ24 = ("MZe, Zpráva o stavu lesa a lesního hospodářství ČR v roce 2024, "
        "https://mze.gov.cz/public/portal/mze/-a85392---35AYJG9Z/zprava-o-stavu-lesa-a-lesniho-hospodarstvi-cr-v-roce-2024"
        "?_linka=a692938 (local copy data/raw/veg/forest_stats/zz2024_5.pdf)")
ZZ20 = ("MZe, Zpráva o stavu lesa a lesního hospodářství ČR v roce 2020 (zkrácená verze, 46 s.), "
        "https://mze.gov.cz/public/portal/-q2605---5VMOWgC5/priloha (local copy data/raw/forest/mze/zprava_stav_lesa_2020_priloha.pdf)")
ZZ18 = ("MZe, Zpráva o stavu lesa a lesního hospodářství 2018, "
        "https://mze.gov.cz/public/portal/mze/-q266301---xFN0Mufn/zprava-o-stavu-lesa-2018?_linka=a235125 "
        "(local copy data/raw/veg/forest_stats/zz2018_5.pdf)")
ZZ15 = ("MZe, Zpráva o stavu lesa a lesního hospodářství 2015, "
        "https://mze.gov.cz/public/portal/mze/-q266289---Agl3EgnQ/zprava-o-stavu-lesa-2015?_linka=a546580 "
        "(local copy data/raw/veg/forest_stats/zz2015_5.pdf)")
NIL2 = ("ČLS + ÚHÚL, XVIII. Sněm lesníků - Národní inventarizace lesů, sborník (10.11.2015), "
        "https://mze.gov.cz/public/portal/mze/-q319775---1na2xrW-/prvni-dosazene-vystupy-nil-ii-v-cleneni "
        "(local copy data/raw/forest/mze/nil2_snem_lesniku_2015.pdf)")

CZ = "Česká republika"

# ---------------------------------------------------------------- growing stock and increment
_years = [1930, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020, 2024]
_stock = [307, 322, 348, 445, 536, 564, 630.5, 680.6, 701.1, 679.4]
GROWING_STOCK = [
    (CZ, y, "growing_stock_total", v, "mil. m3 u.b. (hroubí bez kůry)", f"{ZZ24}, p.63, Tabulka s grafem 4.5.1 (pramen NLI)",
     "quoted", "SLHP/LHP data (forest management plans), not the inventory; the report notes part of the rise since 1930 "
     "reflects better measurement methods introduced in the 1960s-70s")
    for y, v in zip(_years, _stock)
]
_inc_years = [1950, 1970, 1980, 1990, 2000, 2010, 2020, 2024]
for name, vals, unit in [
        ("increment_total_mean", [9.0, 13.5, 16.0, 16.3, 16.8, 17.7, 18.2, 18.2], "mil. m3 u.b./yr"),
        ("increment_total_current", [9.2, 14.8, 17.1, 17.0, 19.8, 21.2, 22.4, 21.9], "mil. m3 u.b./yr"),
        ("increment_total_mean_per_ha", [3.7, 5.3, 6.2, 6.3, 6.5, 6.8, 7.1, 7.1], "m3 u.b./ha stocked land/yr"),
        ("increment_total_current_per_ha", [3.8, 5.8, 6.7, 6.6, 7.7, 8.2, 8.7, 8.5], "m3 u.b./ha stocked land/yr")]:
    for y, v in zip(_inc_years, vals):
        GROWING_STOCK.append((CZ, y, name, v, unit, f"{ZZ24}, p.64, Tabulka s grafem 4.5.3 (pramen NLI)", "quoted",
                              "1950 extended to all forests (incl. < 10 ha, without yield regulation, afforested non-forest land)"))
_mi_years = [1880, 1890, 1900, 1910, 1920, 1930, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020, 2024]
for name, vals, unit in [
        ("mean_harvest_age_increment", [6.9, 6.4, 7.2, 7.3, 7.0, 7.4, 7.5, 6.6, 8.2, 9.5, 9.5, 11.4, 12.2, 12.8, 12.7], "mil. m3 u.b./yr"),
        ("mean_harvest_age_increment_per_ha", [3.0, 2.8, 3.1, 3.0, 3.0, 3.1, 3.0, 2.6, 3.1, 3.6, 3.6, 4.4, 4.7, 5.0, 4.9],
         "m3 u.b./ha stocked land/yr")]:
    for y, v in zip(_mi_years, vals):
        GROWING_STOCK.append((CZ, y, name, v, unit, f"{ZZ24}, p.63, Tabulka s grafem 4.5.2 (pramen NLI)", "quoted",
                              "průměrný mýtní přírůst"))
GROWING_STOCK += [
    (CZ, 2024, "growing_stock_per_ha_forest_land", 259.52, "m3 u.b./ha (stocked land incl. clear-cuts)",
     f"{ZZ24}, p.63, text section 4.5", "quoted", "SLHP"),
    (CZ, 2020, "growing_stock_per_ha_forest_land", 269, "m3 u.b./ha forest land", f"{ZZ20}, p.30, text section 2.5", "quoted", "SLHP"),
]
# NIL1 (2001-2004) vs NIL2 (2011-2014): stock change by species, national forest inventory (Les category)
_nil_sp = ["spruce", "fir", "pine", "larch", "beech", "oaks", "other_conifers", "other_broadleaved", "all"]
_nil_tot = {  # NIL1, NIL2, increment, felling, mortality, change   [mil. m3 u.b.]
    "spruce": (500.75, 502.65, 142.67, 134.66, 6.12, 1.89), "fir": (11.09, 12.78, 3.53, 1.66, 0.18, 1.69),
    "pine": (114.78, 117.82, 27.98, 23.13, 1.81, 3.04), "larch": (38.28, 41.57, 9.91, 6.29, 0.33, 3.29),
    "beech": (61.81, 71.69, 18.95, 8.46, 0.60, 9.88), "oaks": (51.60, 60.28, 15.36, 6.09, 0.58, 8.69),
    "other_conifers": (4.79, 6.04, 2.27, 0.87, 0.14, 1.25), "other_broadleaved": (84.95, 96.32, 28.27, 13.87, 3.02, 11.38),
    "all": (868.04, 909.15, 248.93, 195.03, 12.79, 41.11)}
_nil_ha = {
    "spruce": (185.99, 186.69, 52.99, 50.01, 2.27, 0.70), "fir": (4.12, None, 1.31, 0.62, 0.07, 0.63),
    "pine": (42.63, 43.76, 10.39, 8.59, 0.67, 1.13), "larch": (14.22, 15.44, 3.68, 2.34, 0.12, 1.22),
    "beech": (22.96, 26.63, 7.40, 3.14, 0.22, 3.67), "oaks": (19.16, 22.39, 5.70, 2.26, 0.21, 3.23),
    "other_conifers": (1.78, None, 0.84, 0.32, 0.05, 0.46), "other_broadleaved": (31.55, 35.77, 10.50, 5.15, 1.12, 4.22),
    "all": (322.40, 337.67, 92.45, 72.44, 4.75, 15.27)}
for sp in _nil_sp:
    for i, (lab, yr) in enumerate([("NIL1", 2003), ("NIL2", 2013)]):
        GROWING_STOCK.append((CZ, yr, f"growing_stock_{sp}_{lab}", _nil_tot[sp][i], "mil. m3 u.b.",
                              f"{NIL2}, p.59, Tab. 13", "quoted",
                              "common area of category Les in NIL1 and NIL2 (change-estimation domain); year = mid-cycle "
                              "(NIL1 2001-2004, NIL2 2011-2014)"))
        if _nil_ha[sp][i] is not None:
            GROWING_STOCK.append((CZ, yr, f"growing_stock_per_ha_{sp}_{lab}", _nil_ha[sp][i], "m3 u.b./ha",
                                  f"{NIL2}, p.60, Tab. 14", "quoted", "per ha of stocked land of the change domain"))
    for j, nm in [(2, "increment"), (3, "felling"), (4, "mortality"), (5, "stock_change")]:
        GROWING_STOCK.append((CZ, 2013, f"nil1_nil2_{nm}_{sp}", _nil_tot[sp][j], "mil. m3 u.b. over NIL1->NIL2",
                              f"{NIL2}, p.59, Tab. 13", "quoted", "between NIL1 (2001-04) and NIL2 (2011-14)"))
        GROWING_STOCK.append((CZ, 2013, f"nil1_nil2_{nm}_per_ha_{sp}", _nil_ha[sp][j], "m3 u.b./ha over NIL1->NIL2",
                              f"{NIL2}, p.60, Tab. 14", "quoted", "between NIL1 (2001-04) and NIL2 (2011-14)"))
# NIL2 standing stock in the full Les area (Tab. 1, 2)
for sp, tot, ha in [("spruce", 509.11, 178.54), ("fir", 12.95, 4.54), ("pine", 119.40, 41.87), ("larch", 42.23, 14.81),
                    ("beech", 72.63, 25.47), ("oaks", 63.39, 22.23), ("other_conifers", 6.16, 2.16),
                    ("other_broadleaved", 109.91, 38.54), ("all", 935.78, 328.16)]:
    GROWING_STOCK.append((CZ, 2013, f"growing_stock_{sp}_NIL2_fullarea", tot, "mil. m3 u.b.", f"{NIL2}, p.48, Tab. 1", "quoted",
                          "whole category Les NIL2 (2 904.4 kha); NIL ~33 % above SLHP stock because of forest definition "
                          "and method"))
    GROWING_STOCK.append((CZ, 2013, f"growing_stock_per_ha_{sp}_NIL2_fullarea", ha, "m3 u.b./ha", f"{NIL2}, p.49, Tab. 2",
                          "quoted", "whole category Les NIL2"))

# ---------------------------------------------------------------- age structure, mean age, rotation, stocking
AGE = []
_ay = [1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020, 2024]
for cls, vals in [("unknown_age", [None, None, None, None, None, None, 145, 39062, 33891]),
                  ("clearcut_0", [64281, 23335, 18627, 19796, 40562, 30961, 28122, 38465, 66668]),
                  ("1-40", [948040, 941218, 940665, 834913, 791948, 832562, 825594, 845360, 887740]),
                  ("41-80", [945123, 951215, 999090, 1022009, 975060, 866546, 835966, 735449, 688334]),
                  ("81-120", [475760, 474077, 527635, 593707, 662853, 710457, 721348, 725660, 688867]),
                  ("121+", [None, 72914, 81291, 101641, 112357, 142308, 183763, 230617, 252407])]:
    for y, v in zip(_ay, vals):
        if v is None:
            continue
        AGE.append((CZ, y, f"age_class_area[{cls}]", v, "ha stocked land", f"{ZZ24}, p.62, Tabulka 4.4.3 (pramen NLI)", "quoted",
                    "1950 incl. non-forest land for afforestation and forests without yield regulation; in 1950 stands >120 yr "
                    "are inside 81-120; clear-cut on non-forest land 1950 = 21 084 ha" if y == 1950 else ""))
_my = [1950, 1970, 1980, 1990, 2000, 2010, 2020, 2024]
for sp, vals in [("spruce", [51, 54, 58, 60, 61, 63, 63, 62]), ("fir", [63, 65, 68, 72, 76, 68, 62, 61]),
                 ("pine", [60, 61, 64, 65, 69, 72, 76, 77]), ("larch", [49, 45, 49, 52, 55, 60, 67, 68]),
                 ("oak", [52, 54, 59, 62, 68, 70, 72, 72]), ("beech", [66, 67, 69, 71, 73, 68, 62, 60]),
                 ("birch", [None, 32, 41, 41, 44, 47, 48, 46]), ("conifers", [54, 56, 59, 61, 63, 65, 66, 66]),
                 ("broadleaves", [51, 48, 53, 57, 62, 63, 63, 62]), ("all", [53, 54, 58, 60, 63, 64, 65, 65])]:
    for y, v in zip(_my, vals):
        if v is not None:
            AGE.append((CZ, y, f"mean_age_{sp}", v, "years (area-weighted)", f"{ZZ24}, p.61, Tabulka 4.4.2 (pramen NLI)",
                        "quoted", "1950 inventory had a different structure"))
for y, v in zip([1920, 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020, 2024],
                [93.4, 92.5, 95.4, 101.1, 101.2, 102.6, 108.1, 112.4, 115.8, 114.7, 115.3, 115.0]):
    AGE.append((CZ, y, "mean_rotation_period", v, "years", f"{ZZ24}, p.64, Tabulka 4.5.4 (pramen NLI)", "quoted", "průměrné obmýtí"))
_stock_by_deg = {  # stocking (zakmenění) % by age degree (1 = 1-10 yr, ... last = that degree and older)
    1950: [100, 85, 92, 92, 90, 89, 87, 86, 85, 85],
    1970: [86, 87, 91, 92, 91, 89, 87, 87, 85, 85, 85, 85, 84, 83, 81],
    1980: [91, 92, 90, 91, 90, 89, 87, 85, 82, 81, 81, 80, 79, 69, 80],
    1990: [92, 95, 94, 91, 91, 89, 88, 87, 87, 87, 87, 87, 86, 84, 82, 83, 77],
    2000: [90, 93, 94, 92, 89, 89, 88, 87, 86, 86, 86, 85, 83, 82, 80, 79, 75],
    2010: [96, 96, 96, 94, 92, 90, 90, 89, 88, 88, 87, 87, 86, 85, 85, 84, 83],
    2020: [98, 99, 97, 95, 92, 91, 89, 89, 89, 89, 89, 89, 88, 88, 87, 86, 88],
    2024: [96, 98, 96, 94, 92, 90, 88, 88, 88, 88, 87, 87, 87, 87, 86, 85, 87]}
for y, vals in _stock_by_deg.items():
    for i, v in enumerate(vals, 1):
        AGE.append((CZ, y, f"stocking_density_age_degree[{i}]", v, "% (zakmenění)", f"{ZZ24}, p.62, Tabulka s grafem 4.4.4 (pramen NLI)",
                    "quoted", "age degree i covers ages 10(i-1)+1..10i; the last degree of each year includes older stands; "
                    "1960 missing in source"))

# ---------------------------------------------------------------- felling
FELLING = []
for y, con, brd, tot in [(2000, 12.85, 1.59, 14.44), (2010, 15.07, 1.67, 16.74), (2015, 14.38, 1.78, 16.16),
                         (2020, 34.49, 1.26, 35.75), (2023, 16.60, 1.89, 18.49), (2024, 15.67, 2.13, 17.80)]:
    for nm, v in [("felling_coniferous", con), ("felling_broadleaved", brd), ("felling_total", tot)]:
        FELLING.append((CZ, y, nm, v, "mil. m3 u.b.", f"{ZZ24}, p.29, Tabulka 3.4.1 (pramen ČSÚ)", "quoted", ""))
for y, con, brd, tot in [(2018, 24.21, 1.48, 25.69), (2019, 31.31, 1.27, 32.58)]:
    for nm, v in [("felling_coniferous", con), ("felling_broadleaved", brd), ("felling_total", tot)]:
        FELLING.append((CZ, y, nm, v, "mil. m3 u.b.", f"{ZZ20}, p.7, Tabulka 1.4.1 (pramen ČSÚ)", "quoted", ""))
_salv = {}
for y, vals in {2005: (2.54, 0.02, 0.88, 0.39, 3.83), 2006: (5.59, 0.02, 0.96, 0.82, 7.39)}.items():
    _salv[y] = (vals, f"{ZZ15}, p.23, Tabulka 'Nahodilé těžby podle druhů' (pramen VÚLHM)")
for y, vals in {2007: (12.65, 0.04, 1.56, 0.64, 14.89), 2008: (7.60, 0.03, 2.32, 0.80, 10.75),
                2009: (3.25, 0.03, 2.62, 0.73, 6.63), 2010: (4.08, 0.02, 1.79, 0.57, 6.46), 2011: (2.17, 0.02, 1.05, 0.58, 3.82),
                2012: (1.70, 0.02, 0.79, 0.73, 3.24), 2013: (2.28, 0.02, 1.05, 0.90, 4.25), 2014: (2.46, 0.02, 1.13, 0.92, 4.53),
                2015: (4.39, 0.02, 2.31, 1.43, 8.15), 2016: (2.64, 0.03, 4.42, 2.31, 9.40), 2017: (4.35, 0.02, 5.85, 1.52, 11.74),
                2018: (8.38, 0.02, 13.06, 1.55, 23.01)}.items():
    _salv[y] = (vals, f"{ZZ18}, p.28, Tabulka 'Nahodilé těžby podle druhů (mil. m3)' (pramen ČSÚ)")
_salv[2019] = ((5.88, 0.02, 22.78, 2.26, 30.94), f"{ZZ20}, p.8, Tabulka 1.5.1 (pramen ČSÚ)")
for y, (vals, src) in sorted(_salv.items()):
    for nm, v in zip(["salvage_felling_abiotic", "salvage_felling_pollution", "salvage_felling_insect",
                      "salvage_felling_other", "salvage_felling_total"], vals):
        FELLING.append((CZ, y, nm, v, "mil. m3", src, "quoted", "nahodilá těžba (živelní, exhalační, hmyzová, ostatní); "
                        "latest report edition used where years overlap"))
FELLING += [
    (CZ, 2020, "salvage_felling_total", 33.91, "mil. m3", f"{ZZ20}, p.3 and p.7, text", "quoted", "95 % of total felling"),
    (CZ, 2020, "salvage_felling_insect", 26.24, "mil. m3", f"{ZZ20}, p.8, text", "quoted", "cca"),
    (CZ, 2024, "salvage_felling_total", 8, "mil. m3", f"{ZZ24}, p.29, text section 3.4", "quoted", "cca; 45 % of felling"),
    (CZ, 2023, "salvage_felling_total", 11, "mil. m3", f"{ZZ24}, p.29, text section 3.5", "quoted", "cca"),
]

# ---------------------------------------------------------------- regeneration and tending
REGEN = []
for y, art, rep, nat, tot in [(2000, 21867, 4371, 3422, 25289), (2010, 21859, 3087, 5127, 26986), (2015, 18797, 5246, 4749, 23546),
                              (2020, 33671, 3621, 6615, 40286), (2022, 39970, 6082, 10088, 50058),
                              (2023, 35222, 6812, 9566, 44788), (2024, 29494, 7258, 12447, 41942)]:
    for nm, v in [("regeneration_artificial", art), ("regeneration_artificial_repeated", rep),
                  ("regeneration_natural", nat), ("regeneration_total", tot)]:
        REGEN.append((CZ, y, nm, v, "ha/yr", f"{ZZ24}, p.27, Tabulka 3.2.1 (pramen ČSÚ)", "quoted", ""))
for y, a, b, c in [(2000, 47.7, 115.5, 163.2), (2010, 43.6, 85.7, 129.3), (2015, 37.8, 62.4, 100.2), (2020, 27.7, 16.2, 43.9),
                   (2023, 47.3, 54.7, 102.0), (2024, 49.6, 73.2, 122.8)]:
    for nm, v in [("cleaning_area", a), ("thinning_area", b), ("tending_total_area", c)]:
        REGEN.append((CZ, y, nm, v, "kha/yr", f"{ZZ24}, p.29, Tabulka 3.3.1 (pramen ČSÚ)", "quoted", "prořezávky, probírky"))
for y, spr, con, brd in [(2000, 43.3, 63.6, 36.4), (2010, 42.0, 59.3, 40.7), (2015, 43.1, 61.5, 38.5), (2020, 30.7, 48.7, 51.3)]:
    for nm, v in [("planting_share_spruce", spr), ("planting_share_conifers", con), ("planting_share_broadleaves", brd)]:
        REGEN.append((CZ, y, nm, v, "% of artificial regeneration area", f"{ZZ24}, p.28, Tabulka 3.2.2 (pramen ČSÚ)", "quoted", ""))

# ---------------------------------------------------------------- forest area
AREA = []
for y, v in [(2000, 2637290), (2005, 2647416), (2010, 2657376), (2015, 2668392), (2020, 2677329), (2023, 2681764), (2024, 2683138)]:
    AREA.append((CZ, y, "forest_land_cadastre", v, "ha", f"{ZZ24}, p.57, Tabulka 4.1.1 (pramen ČÚZK)", "quoted", "výměra lesních pozemků"))
_kraj24 = {  # total, non-forest, PUPFL, stocked, unstocked, cover PUPFL %, cover stocked %
    "Vysočina": (679577, 471047, 208530, 203605, 4925, 30.7, 30.0),
    "Jihomoravský": (718774, 515571, 203204, 196938, 6265, 28.3, 27.4),
    "Olomoucký": (527158, 339482, 187676, 182154, 5521, 35.6, 34.6),
    "Zlínský": (396290, 236676, 159614, 156067, 3547, 40.3, 39.4),
    "Pardubický": (451926, 316484, 135442, 131692, 3750, 30.0, 29.1),
    "Moravskoslezský": (543068, 347589, 195479, 188464, 7015, 36.0, 34.7),
    CZ: (7887142, 5189186, 2697956, 2617907, 80049, 34.2, 33.2)}
for k, vals in _kraj24.items():
    for nm, v, u in zip(["area_total", "nonforest_land", "forest_land_PUPFL", "stocked_forest_land", "unstocked_forest_land",
                         "forest_cover_PUPFL", "forest_cover_stocked"], vals, ["ha"] * 5 + ["%"] * 2):
        AREA.append((k, 2024, nm, v, u, f"{ZZ24}, p.57, Tabulka 4.1.2 (pramen NLI)", "quoted",
                     "kraj = whole kraj, not only the basin part; earlier years 2015-2023 in data/veg/forest_stats.csv"))
AREA += [
    (CZ, 2003, "forest_area_NIL1_orthophoto", 2751.6, "kha", f"{NIL2}, p.37, Tab. 1", "quoted", "NIL1 (2001-04) by orthophoto reading"),
    (CZ, 2003, "forest_area_NIL1_statistical", 2809, "kha", f"{NIL2}, p.37, Tab. 1", "quoted", "NIL1 statistical estimate"),
    (CZ, 2013, "forest_area_NIL2", 2904.4, "kha", f"{NIL2}, p.37, Tab. 2", "quoted",
     "NIL2 (2011-14), definition of NIL2; 238.4 kha more than the 2014 MZe report (2 666 kha, SLHP)"),
    (CZ, 2013, "forest_cover_NIL2", 36.8, "%", f"{NIL2}, p.37, text 2.2", "quoted", "NIL1: 36.6 %"),
    (CZ, 2013, "forest_area_NIL2_outside_PUPFL", 273.8, "kha", f"{NIL2}, p.38, Tab. 3", "quoted",
     "forest (NIL definition) not registered as forest land in the cadastre: 9.4 % of forest area"),
    (CZ, 2013, "forest_area_change_NIL1_NIL2_real", 25800, "ha", f"{NIL2}, p.38, Tab. 4", "quoted",
     "real change without the definition effect; gain 33 600 ha (70 % natural succession, 30 % human), loss 7 800 ha"),
    (CZ, 2013, "forest_area_gain_NIL1_NIL2_natural", 23400, "ha", f"{NIL2}, p.38, Tab. 5", "quoted", "přírodní procesy"),
    (CZ, 2013, "forest_area_gain_NIL1_NIL2_human", 10200, "ha", f"{NIL2}, p.38, Tab. 5", "quoted", "činnost člověka"),
]
