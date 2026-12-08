"""Hand-curated rows for data/human/wells/ (wells_by_year.csv, unregistered_use_estimates.csv).

Every row carries its source and quality (quoted / derived / estimated, see data/human/README.md).
`via search excerpt` in a note means the document's host is blocked from the container; the number was
transcribed from the search engine's excerpt of the page at that URL and has not been checked against
the full document.
Run through `python -I voda/prep/wells.py curated` (the census-derived rows are recomputed from
data/human/wells/census_okres.csv).
"""
from pathlib import Path

import pandas as pd

MZ = "https://mze.gov.cz/public/portal/mze/"
MZ2025 = MZ + "-a101188---BOls_L4h/zprava-o-stavu-vodniho-hospodarstvi-ceske-republiky-v-roce-2025"
MZ2024 = MZ + "-a80580---8She9DTW/zprava-o-stavu-vodniho-hospodarstvi-ceske-republiky-v-roce-2024"
MZ2020 = MZ + "-q264901---10QovZaT/zprava-o-stavu-vodniho-hospodarstvi"
MZ2019 = MZ + "-q265115---V09YE8cL/zprava-o-stavu-vodniho-hospodarstvi"
MZ2017 = MZ + "-q265025---7i-Hiw_x/zprava-o-stavu-vodniho-hospodarstvi"
MZ2013 = MZ + "-q264933---kUsWrXVH/zprava-o-stavu-vodniho-hospodarstvi"
VZ = "https://cgs.gov.cz/system/files/"
VZF = {2011: "2025-05/vz-2011-cj-web.pdf", 2012: "2025-05/vz-2012-cj-web.pdf", 2018: "2025-05/vz_2018_cz_web.pdf",
       2019: "2025-05/vz_2019_cz_web.pdf", 2020: "2025-05/vz_2020_cz_web.pdf", 2021: "2025-05/vz_2021_cz_web.pdf",
       2022: "2025-05/vz_2022_cz_web.pdf", 2023: "2025-05/vz_2023_cz_web.pdf", 2024: "2025-09/2024-VZ-CZ.pdf",
       2025: "2026-10/vz_2025_CZ.pdf"}


def vz(y, p, what):
    return f"{VZ}{VZF[y]} p.{p} ({what}, Výroční zpráva ČGS {y})"


SEARCH = "transcribed via search excerpt (host blocked from the container), not checked against the full text"

# --------------------------------------------------------------------------- wells_by_year
# columns: year, class, new_in_year, cumulative, area, source, quality, note
WELLS = [
    # Geofond / GDO database (national; objects entered in the year of processing, not the year of drilling)
    (2011, "Geofond GDO: all documented objects", None, 676439, "CZ", vz(2011, 20, "Geofond databases"), "quoted",
     "k 31.12.2011; 1,987 objects added in 2011. Year = database entry, not drilling year"),
    (2012, "Geofond GDO: all documented objects", None, 680030, "CZ", vz(2012, 41, "Registr GDO"), "quoted", "stav k 25.10.2012"),
    (2019, "Geofond GDO: all documented objects", None, 703920, "CZ", vz(2019, 51, "Vrtná prozkoumanost"), "quoted", "'téměř 703 920', k 31.12.2019"),
    (2020, "Geofond GDO: all documented objects", None, 707696, "CZ", vz(2020, 28, "Vrtná prozkoumanost"), "quoted", "k 31.12.2020"),
    (2021, "Geofond GDO: all documented objects", None, 712220, "CZ", vz(2021, 36, "Vrtná prozkoumanost"), "quoted", "k 31.12.2021"),
    (2022, "Geofond GDO: all documented objects", None, 715644, "CZ", vz(2022, 32, "Vrtná prozkoumanost"), "quoted", "k 31.12.2022"),
    (2023, "Geofond GDO: all documented objects", None, 721220, "CZ", vz(2023, 48, "Vrtná prozkoumanost"), "quoted", "k 31.12.2023"),
    (2024, "Geofond GDO: all documented objects", 7892, 729112, "CZ", vz(2024, 51, "Vrtná prozkoumanost"), "quoted",
     "k 31.12.2024; 'roční přírůstek 7 892'"),
    (2025, "Geofond GDO: all documented objects", 9400, 738492, "CZ", vz(2025, 51, "Vrtná prozkoumanost"), "quoted",
     "k 31.12.2025; 'roční přírůstek 9 400'"),
    (2012, "Geofond GDO: objects with hydrogeological purpose", None, 102876, "CZ", vz(2012, 41, "graph Zastoupení GDO podle účelu"), "derived",
     "graph values 426974/102876/116196/10731/22359/894 sum to the 680,030 total; label order in the extracted text is ambiguous, "
     "102,876 assigned to 'hydrogeologické' by consistency with the 2020 split (ložiskové 117,124, inženýrskogeologické 439,163)"),
    (2019, "Geofond GDO: objects with hydrogeological purpose", None, 115570, "CZ", vz(2019, 51, "Vrtná prozkoumanost"), "quoted", "'více než 115 570 hydrogeologických'"),
    (2020, "Geofond GDO: objects with hydrogeological purpose", None, 116761, "CZ", vz(2020, 28, "Vrtná prozkoumanost"), "quoted", ""),
    (2021, "Geofond GDO: objects with hydrogeological purpose", None, 117987, "CZ", vz(2021, 36, "Vrtná prozkoumanost"), "quoted", ""),
    (2022, "Geofond GDO: objects with hydrogeological purpose", None, 119003, "CZ", vz(2022, 32, "Vrtná prozkoumanost"), "quoted", ""),
    (2011, "Geofond HYD: objects with hydrogeological data", 2877, 87926, "CZ", vz(2011, 20, "Geofond databases"), "quoted",
     "HYD register (tested intervals, pumping tests, water analyses); k 31.12.2011"),
    (2019, "Geofond HYD: objects with hydrogeological data", 2381, None, "CZ", vz(2019, 51, "Vrtná prozkoumanost"), "quoted", "'Do databáze HYD bylo v roce 2019 uloženo 2 381 objektů'"),
    (2020, "Geofond HYD: objects with hydrogeological data", 1302, None, "CZ", vz(2020, 28, "Vrtná prozkoumanost"), "quoted", ""),
    (2021, "Geofond HYD: objects with hydrogeological data", 1623, None, "CZ", vz(2021, 36, "Vrtná prozkoumanost"), "quoted", ""),
    (2022, "Geofond HYD: objects with hydrogeological data", 1956, None, "CZ", vz(2022, 32, "Vrtná prozkoumanost"), "quoted", ""),
    (2023, "Geofond HYD: objects with hydrogeological data", 1725, 113534, "CZ", vz(2023, 48, "Vrtná prozkoumanost"), "quoted",
     "cumulative lower than the 2022 'hydrogeological purpose' count: a different measure (HYD register vs GDO purpose), not a decline"),
    (2024, "Geofond HYD: objects with hydrogeological data", 2359, None, "CZ", vz(2024, 51, "Vrtná prozkoumanost"), "quoted", ""),
    (2025, "Geofond HYD: objects with hydrogeological data", 2833, 119389, "CZ", vz(2025, 51, "Vrtná prozkoumanost"), "quoted",
     "'Počet objektů s hg údaji bez rozdílu obsahu byl 119 389, v roce 2025 byly hg údaje přidány ke 2 833 objektům'"),
    # Evidence geologických prací (registrations of planned geological works; hydrogeology and engineering geology dominate)
    (2018, "EGP registrations of geological works (all types)", 7718, None, "CZ", vz(2018, 51, "Evidence geologických prací"), "quoted",
     "'Jejich počet ... od roku 2010 stále roste'. All types; hydrogeology (incl. well surveys) and engineering geology are the largest groups (VZ 2025)"),
    (2019, "EGP registrations of geological works (all types)", 6122, None, "CZ", vz(2019, 48, "Evidence geologických prací"), "quoted", "244 organisations"),
    (2020, "EGP registrations of geological works (all types)", 6151, None, "CZ", vz(2020, 26, "Evidence geologických prací"), "quoted", "267 organisations"),
    (2021, "EGP registrations of geological works (all types)", 5376, None, "CZ", vz(2021, 34, "Evidence geologických prací"), "quoted", "253 organisations"),
    (2022, "EGP registrations of geological works (all types)", 5574, None, "CZ", vz(2022, 30, "Evidence geologických prací"), "quoted", "250 organisations"),
    (2023, "EGP registrations of geological works (all types)", 5158, None, "CZ", vz(2023, 46, "Evidence geologických prací"), "quoted", "264 organisations"),
    (2024, "EGP registrations of geological works (all types)", 5125, None, "CZ", vz(2024, 47, "Evidence geologických prací"), "quoted", ""),
    (2025, "EGP registrations of geological works (all types)", 4997, None, "CZ", vz(2025, 46, "Evidence geologických prací"), "quoted", "273 organisations"),
    # national well counts (old estimates)
    (1989, "domestic wells (all, estimate)", None, 750000, "CZ", "https://szu.gov.cz/wp-content/uploads/2023/02/studna.pdf", "quoted",
     "SZÚ leaflet: 'v roce 1989 v ČR přes 750 tisíc domovních studní a skoro 20 tisíc veřejných studní' (last published estimate); " + SEARCH),
    (1999, "wells of all types (estimate)", None, 800000, "CZ", "https://www.vtei.cz/en/2016/06/specifics-of-local-water-resources-in-supplying-the-population-with-drinking-water/", "quoted",
     "SZÚ 1999 estimate cited in VTEI 2016: c. 800 thousand public, non-public and private wells supplying c. 1.44 million consumers; " + SEARCH),
]

# --------------------------------------------------------------------------- unregistered_use_estimates
# columns: what, value, unit, period, area, source, quality, note
U = [
    # legal frame
    ("reporting / fee threshold for abstractions (Water Act 254/2001, §10 reporting, §88 fee)", 6000, "m3/yr (or 500 m3/month)", "2002-", "CZ", MZ2025 + " p.62 (Tab. 4.2.1 title)", "quoted",
     "registered statistics cover only 'odběratelé nad 6 000 m3/rok nebo 500 m3/měsíc'; everything below is outside the VHB/ISVS series"),
    ("groundwater abstraction by reporting users, Povodí Moravy area", 124.654, "mil. m3/yr", "2025", "PM area (Morava+Dyje CZ)", MZ2025 + " p.62 (Tab. 4.2.1)", "quoted",
     "1,330 abstraction points; public supply 108.577, agriculture 6.518, industry 7.237, other 2.253, energy 0.069"),
    ("groundwater abstraction by reporting users, CZ", 364.946, "mil. m3/yr", "2025", "CZ", MZ2025 + " p.62 (Tab. 4.2.1)", "quoted", "4,930 abstraction points"),
    ("household wells: permit needed for wells built after 1955; wells from before 1.1.1955 deemed permitted", None, "", "2002-", "CZ",
     "https://www.tzb-info.cz/102491-studny-zakon-povoleni-dotazy-a-odpovedi-mze", "quoted",
     "MZe Q&A; Břeclav office states the same ('studnám vybudovaným po roce 1955', https://breclav.eu/urad-sluzby-povoleni-k-odberu-podzemni-vody); " + SEARCH),
    ("since 1.8.2025 small wells (<=6,000 m3/yr or <=500 m3/month) need no occupancy approval (kolaudace)", None, "", "2025-", "CZ",
     "https://www.ochrance.cz/letaky/studny/studny.pdf", "quoted", "Ombudsman leaflet; " + SEARCH),
    ("since 1.1.2019 exploratory hydrogeological boreholes for future abstraction need water-authority consent", None, "", "2019-", "CZ",
     "https://www.envigroup.cz/nova-studna-po-1-1-2019-pozor-na-zmeny.html", "quoted", SEARCH),
    # population not on public supply
    ("population supplied from public water mains, CZ", 57.9, "% of population", "1960", "CZ", "https://www.dvs.cz/clanek.asp?id=6886739", "quoted",
     "table: 1950 46.4, 1960 57.9, 1970 64.6, 1980 74.3, 1990 82.8, 2000 87.1, 2010 93.1, 2020 94.6 %; " + SEARCH),
    ("population supplied from public water mains, CZ", 64.6, "% of population", "1970", "CZ", "https://www.dvs.cz/clanek.asp?id=6886739", "quoted", SEARCH),
    ("population supplied from public water mains, CZ", 74.3, "% of population", "1980", "CZ", "https://www.dvs.cz/clanek.asp?id=6886739", "quoted", SEARCH),
    ("population supplied from public water mains, CZ", 82.4, "% of population", "1989", "CZ", MZ2017 + " p.70 (Tab. 7.1.1)", "quoted", "8,537.0 thousand of 10,364 thousand"),
    ("population supplied from public water mains, CZ", 87.1, "% of population", "2000", "CZ", "https://www.dvs.cz/clanek.asp?id=6886739", "quoted", SEARCH),
    ("population supplied from public water mains, CZ", 93.1, "% of population", "2010", "CZ", MZ2013 + " p.50 (Tab. 7.1.1)", "quoted", "9,787.5 thousand"),
    ("population supplied from public water mains, CZ", 94.2, "% of population", "2015", "CZ", MZ2017 + " p.70 (Tab. 7.1.1)", "quoted", "9,929.7 thousand"),
    ("population supplied from public water mains, CZ", 95.6, "% of population", "2025", "CZ", MZ2025 + " p.98 (Tab. 9.1.1)", "quoted",
     "10,411 thousand; from 2024 the source is the MZe VÚME/VÚPE register instead of ČSÚ: not comparable with <=2023"),
]
KRAJ_SUPPLY = {  # kraj: {year: (% supplied from mains, source)}
    "Jihomoravský": {2013: 95.4, 2017: 95.3, 2019: 95.1, 2020: 95.6, 2024: 94.9, 2025: 94.8},
    "Zlínský": {2013: 93.8, 2017: None, 2019: 96.0, 2020: 96.1, 2024: 96.1, 2025: 96.3},
    "Olomoucký": {2013: 90.8, 2017: 93.3, 2019: 93.4, 2020: 93.8, 2024: 95.9, 2025: 96.2},
    "Vysočina": {2013: 95.4, 2017: 96.1, 2019: 94.8, 2020: 96.4, 2024: 93.8, 2025: 94.9},
    "Pardubický": {2013: 97.6, 2017: 97.7, 2019: 97.0, 2020: 96.6, 2024: 97.2, 2025: 97.9},
}
KRAJ_SRC = {2013: MZ2013 + " p.51 (Tab. 7.1.2)", 2017: MZ2017 + " p.72 (Tab. 7.1.2)", 2019: MZ2019 + " p.79 (kraj table, ch. 7)",
            2020: MZ2020 + " p.89 (kraj table, ch. 7)", 2024: MZ2024 + " p.96 (Tab. 9.1.2)", 2025: MZ2025 + " p.100 (Tab. 9.1.2)"}
for k, d in KRAJ_SUPPLY.items():
    for y, v in d.items():
        if v is not None:
            U.append((f"population supplied from public water mains, {k} kraj", v, "% of population", str(y), k, KRAJ_SRC[y], "quoted",
                      "kraj table of the yearly Zpráva o stavu vodního hospodářství; 2024-25 from MZe register (break in series)"))
U += [
    # census
    ("occupied dwellings with water only from a private source (own well etc.), CZ", 313492, "dwellings", "2011", "CZ",
     "https://scitani.gov.cz/technicke-charakteristiky-bytu", "quoted", "3,443,300 dwellings only from the public network; " + SEARCH),
    # use per head
    ("water billed to households per connected person, CZ", 171.0, "l/person/day", "1989", "CZ", MZ2017 + " p.70 (Tab. 7.1.1)", "quoted", "public supply; upper bound for self-supplied households"),
    ("water billed to households per connected person, CZ", 88.7, "l/person/day", "2017", "CZ", MZ2017 + " p.70 (Tab. 7.1.1)", "quoted", ""),
    ("water billed to households per connected person, CZ", 89.7, "l/person/day", "2025", "CZ", MZ2025 + " p.98", "quoted", "= 32.7 m3/person/yr"),
    ("guide figure (směrné číslo) annual water need: person with cold running water outside the dwelling", 15, "m3/person/yr", "2011-", "CZ",
     "https://www.tzb-info.cz/tabulky-a-vypocty/94-smerna-cisla-rocni-potreby-vody", "quoted",
     "Vyhláška 120/2011 Sb. (annex 12 of 428/2001 Sb.); garden and other uses are added separately; " + SEARCH),
    ("people supplied with drinking water from small water supplies, public and domestic wells, CZ", 1000000, "persons", "c. 2015", "CZ",
     "https://www.vtei.cz/en/2016/06/specifics-of-local-water-resources-in-supplying-the-population-with-drinking-water/", "quoted", "'cca 1 mil. obyvatel'; " + SEARCH),
    ("consumers supplied from c. 800,000 wells, CZ", 1440000, "persons", "1999", "CZ",
     "https://www.vtei.cz/en/2016/06/specifics-of-local-water-resources-in-supplying-the-population-with-drinking-water/", "quoted", "SZÚ estimate; " + SEARCH),
    # private wells, boom
    ("private wells in CZ (expert/water-authority estimate, no register)", None, "wells", "c. 2025", "CZ", "https://www.lepsivoda.cz/o-vode-zdravi-a-filtrech/studna-a-povinnosti-vlastnika-o-cem-se-ted-mluvi-a-co-se-opravdu-meni/", "quoted",
     "'800 000 až 1 000 000 soukromých studní', 'až 30 % bez platného povolení'; commercial web page, no primary source; " + SEARCH),
    ("growth of applications for well permits over the previous five years (MZe)", 25, "%", "c. 2019-2020", "CZ",
     "https://ct24.ceskatelevize.cz/domaci/2868455-studnu-chce-kvuli-suchu-stale-vice-lidi-potrebuji-ale-i-vice-povoleni-a-urady", "quoted",
     "'Počet žádostí o povolení studny vzrostl podle ministerstva zemědělství v posledních pěti letech o čtvrtinu'; drillers report illegal drilling while waiting; " + SEARCH),
    ("some water authorities report up to double the number of new-well applications", 2, "x", "2015", "CZ",
     "https://www.irozhlas.cz/zpravy-domov/desitky-mist-v-cesku-trapi-nedostatek-vody-studny-vyschly-nebo-voda-v-nich-je-spatna_201511260857_kbrezovska", "quoted", SEARCH),
    ("new boreholes drilled per day in CZ (at least)", 10, "boreholes/day", "c. 2025", "CZ",
     "https://www.cvtvhs.cz/images/Podzemni%20voda%20ve%20vodopravnim%20rizeni%20XX_2025.pdf", "quoted",
     "ČVTVHS seminar paper, 'alespoň desítka nových vrtů denně', estimate; may include heat-pump boreholes; " + SEARCH),
    ("wells not in Geofond: ČGS receives 5-6 thousand reports a year and cannot process all; backlog about 4 years", None, "", "2024-2026", "CZ",
     "https://cgs.gov.cz/statni-geologicka-sluzba/vrtna-prozkoumanost (FAQ 'Proč není moje vrtaná studna v databázi')", "quoted",
     "GDO holds c. 720k objects incl. c. 120k with hydrogeological records; criteria include permanently cased boreholes >2 m ('studny ... bez rozdílu jejich dalšího využití')"),
    # pools
    ("private swimming pools in CZ (media estimate)", None, "pools", "c. 2020-2024", "CZ", "https://www.ceskestavby.cz/clanky/v-bazenech-jsme-nejlepsi-na-svete-je-to-vubec-duvod-k-oslave-32088.html", "quoted",
     "400-500 thousand; '>2,050 family pools per 100,000 inhabitants' (EUSA survey, undated); a 6x3x~2 m pool takes c. 25 m3 per fill; operators say most pools are filled from mains; " + SEARCH),
    ("small unmetered abstractions (domestic wells) were significant in the dry years 2015-2019", None, "", "2015-2019", "CZ", "https://www.dvs.cz/clanek.asp?id=6837400", "quoted",
     "'nejsou (zatím) měřeny menší odebrané objemy ... vesměs domovní studny'; qualitative, no number; " + SEARCH),
]


def census_rows(out: Path):
    c = pd.read_csv(out / "census_okres.csv")
    w = c.basin_frac
    src = "data/human/wells/census_okres.csv (ČSÚ SLDB tables on vdb.czso.cz, see source column there)"
    note_w = "sum over okresy x estimated okres share in the domain (BASIN_FRAC, voda/prep/wells.py)"
    s = lambda col: int(round((c[col] * w).sum()))
    wells = [
        (2011, "houses not connected to public water mains (own well or other source)", None, s("houses11_no_mains"), "basin (CZ part)", src, "derived",
         f"occupied houses minus houses with 'přípoj na vodovod', SLDB 26.3.2011, of {s('houses11_total')} occupied houses; " + note_w),
        (2021, "dwellings supplied only from a private source (own well)", None, s("dw21_private_only"), "basin (CZ part)", src, "derived",
         f"SLDB 26.3.2021, of {s('dw21_total')} occupied dwellings; " + note_w),
        (2021, "dwellings supplied from public mains AND a private source", None, s("dw21_public_and_private"), "basin (CZ part)", src, "derived",
         "typically a house on the mains that keeps a well for garden/toilet; " + note_w),
        (2021, "occupied houses built or rebuilt 2016-2021 (new-house proxy)", None, s("houses21_built_2016_later"), "basin (CZ part)", src, "derived",
         f"SLDB 2021 Tab.19, period '2016 a později', of {s('houses21_total')} occupied houses; " + note_w),
    ]
    for sb in ["Morava", "Dyje"]:
        m = c.sub_basin == sb
        wells.append((2021, "dwellings supplied only from a private source (own well)", None, int(round((c.dw21_private_only * w)[m].sum())), sb, src, "derived",
                      "okres assigned wholly to one sub-basin (estimated); " + note_w))
        wells.append((2021, "dwellings supplied from public mains AND a private source", None, int(round((c.dw21_public_and_private * w)[m].sum())), sb, src, "derived",
                      "okres assigned wholly to one sub-basin (estimated); " + note_w))
    est = "see README_wells.md 'Estimate' for the reasoning; low/high in note"
    wells += [
        (1961, "domestic wells in use (all purposes), estimate", None, 200000, "basin (CZ part)", "README_wells.md", "estimated", "low 150k, high 250k; " + est),
        (1990, "domestic wells in use (all purposes), estimate", None, 200000, "basin (CZ part)", "README_wells.md", "estimated", "low 170k, high 230k; " + est),
        (2010, "domestic wells in use (all purposes), estimate", None, 210000, "basin (CZ part)", "README_wells.md", "estimated", "low 170k, high 250k; " + est),
        (2025, "domestic wells in use (all purposes), estimate", None, 240000, "basin (CZ part)", "README_wells.md", "estimated", "low 190k, high 300k; " + est),
    ]
    pop = s("pop2025")
    uu = [("population of the domain's CZ part (okres populations x share)", pop, "persons", "2025-01-01", "basin (CZ part)",
           "https://csu.gov.cz/docs/107508/31d73e49-141b-ecbc-3bcc-4089cac638c3/13007225_data.zip (1300722503.xlsx)", "derived", note_w),
          ("share of occupied dwellings supplied only from a private source", round(100 * s("dw21_private_only") / s("dw21_total"), 2), "%", "2021", "basin (CZ part)", src, "derived", note_w),
          ("share of occupied dwellings with mains and private source", round(100 * s("dw21_public_and_private") / s("dw21_total"), 2), "%", "2021", "basin (CZ part)", src, "derived", note_w),
          ("share of occupied houses not connected to public water mains", round(100 * s("houses11_no_mains") / s("houses11_total"), 2), "%", "2011", "basin (CZ part)", src, "derived", note_w)]
    return wells, uu


def write_all(out: Path):
    wc, uc = census_rows(out)
    cols = ["year", "class", "new_in_year", "cumulative", "area", "source", "quality", "note"]
    w = pd.DataFrame(WELLS + wc, columns=cols)
    g = out / "geofond_by_year.csv"
    if g.exists():  # Geofond yearly counts for basin / Morava / Dyje (voda/prep/wells.py geofond_summary)
        w = pd.concat([w, pd.read_csv(g)[cols]], ignore_index=True)
    w = w.sort_values(["class", "area", "year"])
    w["new_in_year"] = w.new_in_year.astype("Int64"); w["cumulative"] = w.cumulative.astype("Int64")
    w.to_csv(out / "wells_by_year.csv", index=False)
    u = pd.DataFrame(U + uc, columns=["what", "value", "unit", "period", "area", "source", "quality", "note"])
    u.to_csv(out / "unregistered_use_estimates.csv", index=False)
    print("wells_by_year", w.shape, "unregistered_use_estimates", u.shape)
