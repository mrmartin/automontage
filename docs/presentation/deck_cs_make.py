"""Makes the Czech slide builder from the English one by replacing every text, then fixes number formats."""
S = '/tmp/claude-0/-home-user-automontage/5431fa9b-52ee-524e-ab37-1ab75af14ff2/scratchpad/'
src = open(S + 'deck_build.py').read()

R = [
    # ---------------------------------------------------------------- layout of the longer Czech texts
    ('body += \'<div style="position:absolute;left:1220px;top:790px;width:572px;', 'body += \'<div style="position:absolute;left:1220px;top:830px;width:572px;'),
    ("str(v).replace('-', '−'), align='center' if fx > 0 else 'left', w=130)", "str(v).replace('-', '−'), align='center' if fx > 0 else 'left', w=130 if fx < 1 else 110, style=f'background:{PAPER};border-radius:4px' if fx == 1 else '')"),
    # ---------------------------------------------------------------- set-up
    ("scratchpad/deck/project/slides/'", "scratchpad/deck_cs/project/slides/'"),
    ("'/_blob/3a0e309fe8e5bdca48b1fcac03d6d0f4'", "'/_blob/e7d01c4fde733f2f1c6e6ff9a23c0273'"),
    ("'/_blob/3bf790f30789404c14a298f5c6fb245c'", "'/_blob/f24f548a32797766c00e8322123dd35a'"),
    ("'/_blob/9c640d182804e803b84439e16b9bde5b'", "'/_blob/dc6de311c5904975d3a5c0252229ed17'"),
    ("'/_blob/83b7cbc46abdecfc2928476dcedd7f05'", "'/_blob/d1e30a9e4a59b7e986db5aaa09661ff0'"),
    ('''def th(v, d=0):
    return f"{v:,.{d}f}"


def sg(v, d=0):
    r = round(float(v), d)
    if r == 0:
        return "0"
    s = f"{abs(r):,.{d}f}"
    return ("+" if r > 0 else "−") + s''',
     '''NB = "\\u00a0"


def th(v, d=0):
    return f"{v:,.{d}f}".replace(",", "~").replace(".", ",").replace("~", NB)


def cz(v, d=1):
    return th(v, d)


def sg(v, d=0):
    r = round(float(v), d)
    if r == 0:
        return "0"
    return ("+" if r > 0 else "−") + th(abs(r), d)'''),
    ('''s = f'<section id="{id_}" class="{c.strip()}" data-transition="{transition}">\\n{body}\\n\'''',
     '''s = f'<section id="{id_}" class="{c.strip()}" lang="cs" data-transition="{transition}">\\n{body}\\n\''''),
    # ---------------------------------------------------------------- 2 goals
    ("header('The two goals', 'Two gaps to close, measured against 1961–1990')", "header('Dva cíle', 'Dva deficity, měřené proti letům 1961–1990')"),
    ('<p class="tag">Goal 1 · water held in the basin</p>', '<p class="tag">Cíl 1 · voda zadržená v povodí</p>'),
    ('<p>held in soils, groundwater and reservoirs in 2011–2025, against 1961–1990: {th(100 * GAP_S / R61.store_mil_m3)} % less.</p>',
     '<p>méně vody v půdách, podzemní vodě a nádržích v letech 2011–2025 než v letech 1961–1990, tedy o {th(100 * GAP_S / R61.store_mil_m3)} %.</p>'),
    ('<p class="sm">Soils {sg(-d_soil)} · groundwater {sg(-d_gw)} · reservoirs built since {sg(d_res)} mil. m³</p>',
     '<p class="sm">Půdy {sg(-d_soil)} · podzemní voda {sg(-d_gw)} · nově postavené nádrže {sg(d_res)} mil. m³</p>'),
    ('<p class="tag">Goal 2 · small streams flowing as they did</p>', '<p class="tag">Cíl 2 · malé toky tečou jako dřív</p>'),
    ('color:{MUTED}">days</p>', 'color:{MUTED}">dní</p>'),
    ('<p>a year without groundwater-fed flow on 23,140 km of streams of order 1 and 2: {R61.days_without_groundwater_flow:.0f} days then, {TOD.days_without_groundwater_flow:.0f} now.</p>',
     '<p>ročně bez průtoku z podzemní vody na 23{NB}140 km toků 1. a 2. řádu: tehdy {R61.days_without_groundwater_flow:.0f} dní, dnes {TOD.days_without_groundwater_flow:.0f}.</p>'),
    ('<p class="sm">Length dry over 90 days a year: {th(R61.km_dry_over_90_days)} → {th(TOD.km_dry_over_90_days)} km</p>',
     '<p class="sm">Délka toků suchých přes 90 dní v roce: {th(R61.km_dry_over_90_days)} → {th(TOD.km_dry_over_90_days)} km</p>'),
    ('''    "1961–1990 is the earliest thirty years the records allow; daily records start in 1961. Water held is a stock: soils and wetlands, "
    "both groundwater stores, reservoirs. Less outflow is not the same thing, because outflow also falls when water evaporates. "
    "Goal 2 counts a small stream as flowing only when groundwater feeds it, so a pulse after a shower does not count as flow. "
    f"By the looser count (any water in the channel) the numbers are {R61.days_any_flow:.0f} and {TOD.days_any_flow:.0f} days."),
    source='Model, observed climate. Water held: mean of each period. Small streams: length-weighted mean of 55,611 mapped reaches.')''',
     '''    "1961–1990 je nejstarší třicetiletí, které záznamy dovolí; denní řady začínají v roce 1961. Zadržená voda je zásoba: půdy a mokřady, "
    "obě zásoby podzemní vody, nádrže. Menší odtok není totéž, protože odtok klesá i tehdy, když se voda vypaří. "
    "Cíl 2 počítá malý tok jako tekoucí jen tehdy, když ho napájí podzemní voda, takže vlna po přeháňce se jako průtok nepočítá. "
    f"Při volnějším počítání (jakákoli voda v korytě) vychází {R61.days_any_flow:.0f} a {TOD.days_any_flow:.0f} dní."),
    source=f'Model, pozorované klima. Zadržená voda: průměr období. Malé toky: průměr 55{NB}611 mapovaných úseků vážený délkou.')'''),
    # ---------------------------------------------------------------- 3 basin
    ("header('The basin', 'The Morava and Dyje basin, catchment by catchment')", "header('Povodí', 'Povodí Moravy a Dyje, dílčí povodí po dílčím povodí')"),
    ('alt="Map of the Morava and Dyje basin coloured by the five rock groups of the model, with the main rivers in blue"',
     'alt="Mapa povodí Moravy a Dyje zbarvená podle pěti skupin hornin modelu, hlavní řeky modře"'),
    ("""rocks = [('#C9B79C', 'Crystalline rock', '9,131 km²'), ('#D9782D', 'Flysch', '6,187 km²'),
         ('#E9DDB5', 'Neogene basins', '6,606 km²'), ('#8FA3AE', 'Culm', '2,168 km²'), ('#B9C7A2', 'Cretaceous and Permian', '1,287 km²')]
facts = [('25,379 km²', 'model domain, Czech, Austrian and Slovak parts'), ('2,918', 'catchment units, run day by day'),
         ('55,611', 'mapped streams, down to 1:10 000 headwaters'), ('39', 'reservoirs, each with its own rule'),
         ('1960–2025', 'observed climate; 68 climate-model runs to 2100')]""",
     """rocks = [('#C9B79C', 'Krystalinikum', ''), ('#D9782D', 'Flyš', ''),
         ('#E9DDB5', 'Neogenní pánve', ''), ('#8FA3AE', 'Kulm', ''), ('#B9C7A2', 'Křída a perm', '')]
facts = [(f'25{NB}379 km²', 'modelová oblast v ČR, Rakousku a na Slovensku'), (f'2{NB}918', 'dílčích povodí, počítaných den po dni'),
         (f'55{NB}611', 'mapovaných toků až po prameny'), ('39', 'nádrží, každá s vlastním pravidlem'),
         ('1960–2025', 'pozorované klima; 68 scénářů do roku 2100')]"""),
    ('''    "Five rock groups set how fast rain gets into the ground and how long groundwater feeds the streams. The flysch of the "
    "Carpathian east, in orange, lets little water through: most rain there runs off fast. That will matter for where retention pays."))''',
     '''    "Pět skupin hornin určuje, jak rychle se déšť dostane do země a jak dlouho podzemní voda napájí toky. Flyš karpatského "
    "východu, oranžově, propouští málo vody: většina deště tam rychle odteče. To bude rozhodovat o tom, kde se retence vyplatí."))'''),
    # ---------------------------------------------------------------- 4 climate
    ("header('Climate', 'Rain held, evaporative demand rose, runoff fell')", "header('Klima', 'Srážky beze změny, výpar nahoru, odtok dolů')"),
    ("'Five-year running mean of basin precipitation, evaporative demand and simulated runoff, 1961 to 2025, indexed to 1961–1990 = 100'",
     "'Pětiletý klouzavý průměr srážek, potenciálního výparu a modelovaného odtoku v povodí, 1961 až 2025, index 1961–1990 = 100'"),
    ("ends = (('Evaporative demand', 'pet_mm', ORANGE), ('Precipitation', 'p_mm', BLUE), ('Runoff', 'runoff_mm', INK))",
     "ends = (('Potenciální výpar', 'pet_mm', ORANGE), ('Srážky', 'p_mm', BLUE), ('Odtok', 'runoff_mm', INK))"),
    ('<p class="sm">precipitation</p>', '<p class="sm">srážky</p>'),
    ('<p class="sm">evaporative demand</p>', '<p class="sm">potenciální výpar</p>'),
    ('<p class="sm">runoff; gauges −28 %</p>', '<p class="sm">odtok;<br>stanice −28 %</p>'),
    ('''    f"Changes are 2011–2025 against 1961–1990. Precipitation barely moved. Evaporative demand rose by {ch['pet_mm']:.0f} % with 1.7 °C of warming, "
    "more sunshine reaching the ground and corrected wind. The model reproduces the measured fall of river flow: −27 % against −28 % at 96 gauges. "
    f"Water reaching groundwater fell by {abs(ch['recharge_mm']):.0f} %. The drying is climatic: water use takes about 2 % of the outflow."),
    source='Basin means, five-year running mean. Runoff simulated; measured mean flow at 96 gauges fell 28 %.')''',
     '''    f"Změny jsou 2011–2025 proti 1961–1990. Srážky se téměř nezměnily. Potenciální výpar vzrostl o {ch['pet_mm']:.0f} % s oteplením o 1,7 °C, "
    "větším slunečním zářením u země a opraveným větrem. Model zachycuje měřený pokles průtoků: −27 % proti −28 % na 96 stanicích. "
    f"Doplňování podzemní vody kleslo o {abs(ch['recharge_mm']):.0f} %. Vysychání je klimatické: užívání vody bere asi 2 % odtoku."),
    source='Průměry za povodí, pětiletý klouzavý průměr. Odtok modelovaný; měřený průměrný průtok na 96 stanicích klesl o 28 %.')'''),
    # ---------------------------------------------------------------- 5 stored
    ("series = (('soil', 'Soils and wetlands', ORANGE_L, 4), ('groundwater', 'Groundwater', BLUE, 4), ('reservoirs', 'Reservoirs', '#8FA3AE', 4), ('total', 'Total held', INK, 6))",
     "series = (('soil', 'Půdy a mokřady', ORANGE_L, 4), ('groundwater', 'Podzemní voda', BLUE, 4), ('reservoirs', 'Nádrže', '#8FA3AE', 4), ('total', 'Celkem', INK, 6))"),
    ("header('Goal 1 · water held', 'The basin holds less water than it did')", "header('Cíl 1 · zadržená voda', 'Povodí zadržuje méně vody než dřív')"),
    ("'Five-year running mean of water held in soils, groundwater and reservoirs, difference from 1961–1990 in million cubic metres, 1962 to 2023'",
     "'Pětiletý klouzavý průměr vody zadržené v půdách, podzemní vodě a nádržích, rozdíl proti 1961–1990 v milionech m³, 1962 až 2023'"),
    ('<p class="sm">mil. m³ held, 2011–2025 mean against 1961–1990</p>', '<p class="sm">mil. m³, průměr 2011–2025 proti 1961–1990</p>'),
    ('''    f"Each line is the difference from the 1961–1990 mean, smoothed over five years. Soils hold {th(d_soil)} mil. m³ less, groundwater {th(d_gw)} less. "
    f"Reservoirs built since 1961 hold {th(d_res)} more, which offsets only part of it. The drought years 2015–2019 took the basin about 1,200 mil. m³ below the old mean. "
    "1 mm of water over the basin is 25.4 mil. m³."),
    source='Model, historical run with reservoirs added in the year they were built. 1 mm over the basin = 25.4 mil. m³.')''',
     '''    f"Každá čára je rozdíl proti průměru 1961–1990, vyhlazený přes pět let. Půdy drží o {th(d_soil)} mil. m³ méně, podzemní voda o {th(d_gw)} méně. "
    f"Nádrže postavené po roce 1961 drží o {th(d_res)} více, což vyrovná jen část. Suché roky 2015–2019 stáhly povodí asi o 1 200 mil. m³ pod dřívější průměr. "
    "1 mm vody nad povodím je 25,4 mil. m³."),
    source='Model, historický běh s nádržemi od roku jejich výstavby. 1 mm nad povodím = 25,4 mil. m³.')'''),
    # ---------------------------------------------------------------- 6 streams
    ("header('Goal 2 · small streams', 'Small streams go longer without groundwater')", "header('Cíl 2 · malé toky', 'Malé toky jsou déle bez podzemní vody')"),
    ('alt="Map of every mapped stream in the basin; small streams coloured from blue (fewer days without groundwater-fed flow than in 1961–1990) to orange (more days)"',
     'alt="Mapa všech mapovaných toků v povodí; malé toky zbarvené od modré (méně dní bez průtoku z podzemní vody než v letech 1961–1990) po oranžovou (více dní)"'),
    ("('+90 days', 1.0)", "('+90 dní', 1.0)"),
    ("'Change in days a year without groundwater-fed flow, 2011–2025'", "'Změna počtu dní v roce bez průtoku z podzemní vody, 2011–2025'"),
    ("('2015–2019 drought', hs.loc['2015-2019'])", "('sucho 2015–2019', hs.loc['2015-2019'])"),
    ('width:582px">Days a year without groundwater-fed flow</p>', 'width:582px">Dní v roce bez průtoku z podzemní vody</p>'),
    ('width:582px">Streams of order 1 and 2, 23,140 km</p>', 'width:582px">Toky 1. a 2. řádu, 23{NB}140 km</p>'),
    ('width:582px">Order 1: {s61["o1:dry_base"]:.0f} → {s11["o1:dry_base"]:.0f} days. Order 2, the brooks people know as permanent: {s61["o2:dry_base"]:.0f} → {s11["o2:dry_base"]:.0f}.</p>',
     'width:582px">1. řád: {s61["o1:dry_base"]:.0f} → {s11["o1:dry_base"]:.0f} dní. 2. řád, potoky, které lidé znají jako stálé: {s61["o2:dry_base"]:.0f} → {s11["o2:dry_base"]:.0f}.</p>'),
    ('''    "Every one of the 55,611 mapped reaches is simulated. A reach counts as dry on a day when groundwater does not feed it: storm pulses are left out. "
    "The change is concentrated in the headwaters; larger streams barely change. No field survey of dry streams was available, so a single brook's "
    "count is indicative; at 77 small gauges the model's near-zero days follow the measured ones (5.9 % against 7.3 % in 2015–2019)."))''',
     '''    "Simuluje se každý z 55 611 mapovaných úseků. Úsek se v daný den počítá jako suchý, když ho nenapájí podzemní voda: vlny po deštích se nepočítají. "
    "Změna je soustředěna v pramenných oblastech; větší toky se téměř nemění. Terénní průzkum vyschlých toků nebyl k dispozici, takže údaj pro jednotlivý potok "
    "je orientační; na 77 malých stanicích model sleduje měřené dny s téměř nulovým průtokem (5,9 % proti 7,3 % v letech 2015–2019)."))'''),
    # ---------------------------------------------------------------- 7 data
    ("""rows = [('Weather', 'ČHMÚ stations: 1,018 rain, 486 temperature, 403 wind; measured radiation; E-OBS abroad', 'Daily forcing of every catchment, 1960–2025'),
        ('River flow', '225 ČHMÚ gauges, 11 Austrian eHYD gauges', 'Fitting and testing at 174 gauges'),
        ('Groundwater', '1,124 boreholes and springs (ČHMÚ)', 'Checking groundwater memory'),
        ('Streams and terrain', 'DIBAVOD 1:10 000 streams, ČHMÚ catchments, Copernicus DEM', '55,611 reaches in 2,918 units'),
        ('Soils and rock', 'ISRIC SoilGrids 250 m, hydrogeological regions', 'Water capacity, five rock groups'),
        ('Land, crops, forest', 'WorldCover, CORINE, HILDA+, ČSÚ crop areas, forestry institute', 'Land use and crops by year, clear-cuts'),
        ('Water use and works', 'Povodí Moravy, MZe drainage map, Generel LAPV, ČSÚ', '39 reservoir rules, abstractions, drains'),
        ('Future climate', 'CMIP6, 33 + 35 model runs (SSP2-4.5, SSP5-8.5)', 'Climate to 2100, scored 2041–2070')]""",
     """rows = [('Počasí', f'Stanice ČHMÚ: 1{NB}018 srážkoměrných, 486 teplotních, 403 větrných; měřené záření; E-OBS v zahraničí', 'Denní vstupy pro každé povodí, 1960–2025'),
        ('Průtoky', '225 stanic ČHMÚ, 11 rakouských stanic eHYD', 'Kalibrace a ověření na 174 stanicích'),
        ('Podzemní voda', f'1{NB}124 vrtů a pramenů (ČHMÚ)', 'Ověření paměti podzemní vody'),
        ('Toky a terén', 'Toky DIBAVOD 1 : 10 000, povodí ČHMÚ, Copernicus DEM', f'55{NB}611 úseků ve 2{NB}918 dílčích povodích'),
        ('Půdy a horniny', 'ISRIC SoilGrids 250 m, hydrogeologické rajony', 'Vodní kapacita, pět skupin hornin'),
        ('Krajina, plodiny, les', 'WorldCover, CORINE, HILDA+, osevní plochy ČSÚ, NLI', 'Využití území a plodiny po letech, holiny'),
        ('Užívání vody a stavby', 'Povodí Moravy, mapa meliorací MZe, Generel LAPV, ČSÚ', 'Pravidla 39 nádrží, odběry, drenáže'),
        ('Budoucí klima', 'CMIP6, 33 + 35 běhů modelů (SSP2-4.5, SSP5-8.5)', 'Klima do roku 2100, hodnoceno 2041–2070')]"""),
    ("header('Data', 'What went into the model')", "header('Data', 'Co vstoupilo do modelu')"),
    ('<tr><th style="width:300px">What</th><th style="width:820px">Source</th><th>Used for</th></tr>', '<tr><th style="width:330px">Co</th><th style="width:790px">Zdroj</th><th>K čemu</th></tr>'),
    ('''    "All public sources. About 22 GB of raw downloads, rebuilt by the project's downloaders. What could not be obtained: "
    "the operating manuals of the dams (not public except Vranov's graph), Slovak gauges, regional crop series before 2000. "
    "Rules for the dams were fitted to their measured outflow and storage instead."),
    source='Full list with licences: docs/DATA.md in the project repository.')''',
     '''    "Vše z veřejných zdrojů. Asi 22 GB surových dat, která znovu stáhnou skripty projektu. Co se získat nepodařilo: "
    "manipulační řády přehrad (veřejný je jen dispečerský graf Vranova), slovenské stanice, krajské řady osevních ploch před rokem 2000. "
    "Pravidla přehrad byla místo toho odvozena z jejich měřených odtoků a objemů."),
    source='Úplný seznam s licencemi: docs/DATA.md v repozitáři projektu.')'''),
    # ---------------------------------------------------------------- 8 model
    ("""steps = [('Weather', 'Rain, snow and evaporative demand, every day, every unit'),
         ('Land surface', 'Canopy, snow and soil on six land covers; heavy rain runs past full soil'),
         ('Fast store', 'Storm and drain flow; measures add retention and soak-away here'),
         ('Groundwater', 'Two stores on five rock groups; valley-floor trees draw on it'),
         ('Streams and rivers', '55,611 reaches, 39 reservoirs, water use')]""",
     """steps = [('Počasí', 'Déšť, sníh a potenciální výpar, každý den, každé povodí'),
         ('Povrch', 'Koruny, sníh a půda na šesti typech pokryvu; přívalový déšť plnou půdu obteče'),
         ('Rychlá zásoba', 'Povrchový a drenážní odtok; sem opatření přidávají retenci a vsakování'),
         ('Podzemní voda', 'Dvě zásoby na pěti skupinách hornin; čerpají z ní stromy v nivách'),
         ('Toky a řeky', f'55{NB}611 úseků, 39 nádrží, užívání vody')]"""),
    ("header('The model', 'One day, one catchment: where the rain goes')", "header('Model', 'Jeden den, jedno povodí: kam jde déšť')"),
    ("""facts = [('46', 'parameters; 44 fitted to 118 gauges by dynamically dimensioned search, 1981–2010'),
         ('0.70', 'median KGE at the fitted gauges; 0.64 in 2011–2025, which the fit never saw'),
         ('40 s', 'for the whole basin, 1960–2025, every unit and every reach')]""",
     """facts = [('46', 'parametrů; 44 kalibrováno na 118 stanicích metodou DDS, 1981–2010'),
         ('0,70', 'medián KGE na kalibračních stanicích; 0,64 v letech 2011–2025, které kalibrace neviděla'),
         ('40 s', 'na celé povodí, 1960–2025, všechna dílčí povodí a všechny úseky')]"""),
    ('''    "An HBV-type daily model written for this basin. Each of the 2,918 units has six land covers with their own soil store; "
    "the units drain to a fast store and two groundwater stores whose behaviour depends on the rock group. Flow is routed down "
    "the network through 39 reservoirs, each run by a rule fitted to its records, and past every registered abstraction. "
    "Flow in every mapped reach is downscaled from its unit, with the active channel network shrinking as groundwater falls. "
    "Retention and soak-away were added for this study; with them switched off the model reproduces earlier results exactly."))''',
     '''    "Denní model typu HBV napsaný pro toto povodí. Každé z 2 918 dílčích povodí má šest typů pokryvu s vlastní půdní zásobou; "
    "ty odtékají do rychlé zásoby a dvou zásob podzemní vody, jejichž chování závisí na skupině hornin. Průtok se vede sítí "
    "přes 39 nádrží, každou řízenou pravidlem odvozeným z jejích záznamů, a kolem všech evidovaných odběrů. "
    "Průtok v každém mapovaném úseku se odvozuje z jeho dílčího povodí a aktivní síť koryt se zkracuje, jak klesá podzemní voda. "
    "Retence a vsakování byly přidány pro tuto studii; když jsou vypnuté, model přesně opakuje dřívější výsledky."))'''),
    # ---------------------------------------------------------------- 9 validation
    ("header('Validation', 'The model reproduces the drying gauge by gauge')", "header('Ověření', 'Model zachycuje vysychání stanici po stanici')"),
    ("f'Change of mean flow from 1961–1990 to 2011–2025 at {len(c)} gauges, measured against simulated'",
     "f'Změna průměrného průtoku mezi 1961–1990 a 2011–2025 na {len(c)} stanicích, měřená proti modelované'"),
    ("'Measured change of mean flow'", "'Měřená změna průměrného průtoku'"),
    ("'Simulated change'", "'Modelovaná změna'"),
    ("f'Median: measured {med_o:.0f} %, model {med_m:.0f} %'", "f'Medián: měřeno {med_o:.0f} %, model {med_m:.0f} %'"),
    ("""tab = [('Gauges', '1981–2010', '1962–1980', '2011–2025'), ('Fitted (118)',""", """tab = [('Stanice', '1981–2010', '1962–1980', '2011–2025'), ('Kalibrační (118)',"""),
    ("""       ('Never used in fitting', f'{k("cal 1981-2010", False):.2f}', f'{k("val 1962-1980", False):.2f}', f'{k("val 2011-2025", False):.2f}')]""",
     """       ('Nepoužité při kalibraci', f'{k("cal 1981-2010", False):.2f}', f'{k("val 1962-1980", False):.2f}', f'{k("val 2011-2025", False):.2f}')]
tab = [tuple(x.replace('.', ',') if x[:1] == '0' else x for x in r) for r in tab]"""),
    ('<p class="tag">Daily flow, median Kling–Gupta efficiency</p>', '<p class="tag">Denní průtok, medián Kling–Gupta efektivity (KGE)</p>'),
    ('<p class="tag" style="margin-top:24px">Change 1961–1990 → 2011–2025</p>', '<p class="tag" style="margin-top:24px">Změna 1961–1990 → 2011–2025</p>'),
    ('<th>Measured</th><th>Model</th>', '<th>Měřeno</th><th>Model</th>'),
    ("<tr><td>Mean flow</td>", "<tr><td>Průměrný průtok</td>"),
    ("<tr><td>Low flow Q355</td>", "<tr><td>Malý průtok Q355</td>"),
    ('''    "Each dot is a gauge with records in both periods. Dots on the dashed line mean the model reproduces the measured change. "
    "The drying is reproduced at the median and over most of the spread; single five-year blocks are still off by about 10 %. "
    "The fit at gauges never used in fitting, in years the fit never saw, is 0.56. Known errors: large summer floods are still "
    "too small, and since 2021 rivers run 10–30 % below the model from August to January, for reasons not found."),
    source=f'{len(c)} gauges with records in both periods. Simulated with the historical reservoirs and water use.')''',
     '''    "Každý bod je stanice se záznamy v obou obdobích. Body na čárkované čáře znamenají, že model zachycuje měřenou změnu. "
    "Vysychání sedí v mediánu i ve většině rozptylu; jednotlivé pětileté bloky se stále liší asi o 10 %. "
    "Shoda na stanicích nepoužitých při kalibraci, v letech, které kalibrace neviděla, je 0,56. Známé chyby: velké letní povodně jsou stále "
    "příliš malé a od roku 2021 tečou řeky od srpna do ledna o 10–30 % pod modelem, z důvodů, které se nenašly."),
    source=f'{len(c)} stanic se záznamy v obou obdobích. Modelováno s historickými nádržemi a užíváním vody.')'''),
    # ---------------------------------------------------------------- 10 land cover
    ("""covs = [('forest_conifer', 'Conifer forest'), ('forest_broadleaved', 'Broadleaved or mixed forest'), ('clearcut', 'Fresh clear-cut'),
        ('grass', 'Meadow and pasture'), ('crop', 'Arable land, today’s crops'), ('crop_drained', 'Arable land with tile drains'),
        ('crop_spring_barley', 'Spring barley'), ('crop_winter_wheat', 'Winter wheat'), ('crop_perennial_fodder', 'Clover and alfalfa'),
        ('bare', 'Bare soil all year'), ('builtup', 'Built-up area'), ('sealed', 'Fully sealed surface'), ('water', 'Open water and wetland')]""",
     """covs = [('forest_conifer', 'Jehličnatý les'), ('forest_broadleaved', 'Listnatý nebo smíšený les'), ('clearcut', 'Čerstvá holina'),
        ('grass', 'Louka a pastvina'), ('crop', 'Orná půda, dnešní plodiny'), ('crop_drained', 'Orná půda s drenáží'),
        ('crop_spring_barley', 'Jarní ječmen'), ('crop_winter_wheat', 'Ozimá pšenice'), ('crop_perennial_fodder', 'Jetel a vojtěška'),
        ('bare', 'Holá půda celý rok'), ('builtup', 'Zastavěná plocha'), ('sealed', 'Zcela zpevněná plocha'), ('water', 'Vodní plocha a mokřad')]"""),
    ("header('Land cover', 'Where a year’s rain goes, by land cover')", "header('Krajinný pokryv', 'Kam jde roční srážka podle krajinného pokryvu')"),
    ("((ORANGE_L, 'Evaporates'), ('#9FB2BD', 'Runs off fast'), (BLUE, 'Reaches groundwater'))", "((ORANGE_L, 'Vypaří se'), ('#9FB2BD', 'Rychle odteče'), (BLUE, 'Doplní podzemní vodu'))"),
    ("'to ground', w=170", "'do podzemí', w=170"),
    ('''    "The model was run with the whole basin under one cover at a time, so every cover gets the same rain (661 mm a year, 1991–2020) "
    "and the same soils. Vegetation is a water user: the longer a cover stays green, the less reaches groundwater. Clear-cuts and bare "
    "soil send the most down; sealed surfaces and open water send none. The conifer and broadleaved rows rest on one assumption, that "
    "broadleaved stands evaporate 12 % less. Measurements point the same way: lysimeters under beech pass 15–25 % of rain, under young pine almost none."),
    source='Model, whole basin under one cover at a time, 1991–2020, 661 mm of rain a year. Crops: FAO-56 coefficients.')''',
     '''    "Model běžel s celým povodím vždy pod jedním pokryvem, takže každý pokryv dostane stejné srážky (661 mm ročně, 1991–2020) "
    "a stejné půdy. Vegetace vodu spotřebovává: čím déle pokryv zelená, tím méně vody dojde do podzemí. Holiny a holá půda "
    "pošlou dolů nejvíc; zpevněné plochy a vodní hladiny nic. Řádky jehličnatého a listnatého lesa stojí na jednom předpokladu, že "
    "listnaté porosty vypaří o 12 % méně. Měření ukazují stejným směrem: lyzimetry pod bukem propustí 15–25 % srážek, pod mladou borovicí téměř nic."),
    source='Model, celé povodí vždy pod jedním pokryvem, 1991–2020, 661 mm srážek ročně. Plodiny: koeficienty FAO-56.')'''),
    # ---------------------------------------------------------------- 11 levers
    ("""lv = [('Forest conversion', '0–100 % of conifer stands', 'Broadleaved or mixed stands evaporate 12 % less (assumed)'),
      ('Small retention, ×5', '0–6 mm on each rock group', 'Holds storm runoff and soaks it into the ground'),
      ('Sealed runoff', '0–100 % of 149 km²', 'Roofs, roads and yards drain into the ground, not the sewer'),
      ('Tile drains closed', '0–100 % of 1,806 km²', 'Drained fields behave as undrained'),
      ('Soil care', '0–20 %', 'More water held for plants on arable land'),
      ('Perennial fodder', '3–30 % (today 12 %)', 'Clover, alfalfa and grass on arable land'),
      ('Spring cereals', '5–40 % (today 12 %)', 'Spring barley, wheat and oats; stubble from July'),
      ('Arable to grass', '0–30 % of arable land', 'Moved to the meadow class'),
      ('Arable to forest', '0–20 % of arable land', 'Moved to the forest class'),
      ('Ponds and wetlands', '0–3 % of farmland', 'Open water; standing water counted at 1 m depth')]""",
     """lv = [('Přeměna lesa', '0–100 % jehličnatých porostů', 'Listnaté a smíšené porosty vypaří o 12 % méně (předpoklad)'),
      ('Malá retence, ×5', '0–6 mm na každé skupině hornin', 'Zadrží povrchový odtok a nechá ho vsáknout'),
      ('Zpevněné plochy', '0–100 % ze 149 km²', 'Střechy, silnice a dvory odvádějí vodu do země, ne do kanalizace'),
      ('Uzavřené drenáže', f'0–100 % z 1{NB}806 km²', 'Odvodněná pole se chovají jako neodvodněná'),
      ('Péče o půdu', '0–20 %', 'Víc vody dostupné rostlinám na orné půdě'),
      ('Víceleté pícniny', '3–30 % (dnes 12 %)', 'Jetel, vojtěška a tráva na orné půdě'),
      ('Jarní obiloviny', '5–40 % (dnes 12 %)', 'Jarní ječmen, pšenice a oves; strniště od července'),
      ('Orná půda na louky', '0–30 % orné půdy', 'Přesun do třídy luk'),
      ('Orná půda na les', '0–20 % orné půdy', 'Přesun do třídy lesa'),
      ('Rybníky a mokřady', '0–3 % zemědělské půdy', 'Vodní plocha; stojatá voda počítána do hloubky 1 m')]"""),
    ("header('The levers', 'Fourteen levers, each from today to a technical maximum')", "header('Páky', 'Čtrnáct pák, každá od dneška po technické maximum')"),
    ('<tr><th style="width:360px">Lever</th><th style="width:440px">Range</th><th>What changes in the model</th></tr>', '<tr><th style="width:360px">Páka</th><th style="width:460px">Rozsah</th><th>Co se v modelu mění</th></tr>'),
    ("Not among the levers: reservoirs (they add stored water but reach no small stream), costs, channel works. The plan at the end adds four more.",
     "Mezi pákami nejsou nádrže (přidají zadrženou vodu, ale žádný malý tok nezasáhnou), náklady ani úpravy koryt. Plán na konci přidává čtyři další."),
    ('''    "Retention is set separately for the five rock groups, which makes fourteen levers. It stands for dry basins, swales, "
    "restored wet valley floors and small check dams. Assumed: it meets half of the fast runoff of a catchment, soaks away "
    "a tenth of its content a day and is half a metre deep. The crop levers use FAO-56 crop coefficients with today's canopy. "
    "Two mechanisms were added to the model for this: the retention store and soak-away of sealed runoff. "
    "Held-back water enters the ground no faster than the rock takes it: from 0.5 mm a day in the flysch to 4.6 in crystalline rock."))''',
     '''    "Retence se nastavuje zvlášť pro pět skupin hornin, proto je pák čtrnáct. Zastupuje suché nádrže, zasakovací pásy, "
    "obnovené mokré nivy a malé přehrážky. Předpoklad: zachytí polovinu rychlého odtoku povodí, denně nechá vsáknout "
    "desetinu obsahu a je půl metru hluboká. Páky plodin používají koeficienty FAO-56 s dnešním porostem. "
    "Do modelu kvůli tomu přibyly dva mechanismy: retenční zásoba a vsakování odtoku ze zpevněných ploch. "
    "Zadržená voda se vsakuje jen tak rychle, jak ji hornina přijme: od 0,5 mm denně ve flyši po 4,6 v krystaliniku."))'''),
    # ---------------------------------------------------------------- 12 method
    ("""st_ = [('Sample', f'{NS} lever settings: today, each lever at both ends, and a Latin hypercube. Each a full model run.'),
       ('Learn', 'A linear model plus a Gaussian process for each output, trained on the runs.'),
       ('Search', 'SLSQP from 51 starts on the stand-in: four ambition levels, goal weights, retention budgets.'),
       ('Verify', f'Every optimum run again with the model and added to the training set. Two rounds and a last check, {NO} runs.')]""",
     """st_ = [('Vzorek', f'{NS} nastavení pák: dnešek, každá páka na obou koncích a latinská hyperkrychle. Každé je plný běh modelu.'),
       ('Učení', 'Lineární model a Gaussovský proces pro každý výstup, naučené na bězích modelu.'),
       ('Hledání', 'SLSQP z 51 startů na náhradním modelu: čtyři úrovně ambicí, váhy cílů, objemy retence.'),
       ('Ověření', f'Každé optimum znovu spočteno modelem a přidáno do trénovacích dat. Dvě kola a závěrečná kontrola, běhů: {NO}.')]"""),
    ("header('The method', 'Sample, learn a stand-in, search, verify')", "header('Metoda', 'Vzorek, náhradní model, hledání, ověření')"),
    ('<p class="num" style="font-size:72px">{fit.loc["dryb_small", "rmse"]:.1f} days</p><p class="sm">typical error of the stand-in on runs it had not seen (the gap is {GAP_D:.0f} days)</p>',
     '<p class="num" style="font-size:72px">{cz(fit.loc["dryb_small", "rmse"], 1)} dne</p><p class="sm">typická chyba náhradního modelu na bězích, které neviděl (deficit je {GAP_D:.0f} dní)</p>'),
    ('<p class="sm">the same for water held (the gap is {th(GAP_S)} mil. m³)</p>', '<p class="sm">totéž pro zadrženou vodu (deficit je {th(GAP_S)} mil. m³)</p>'),
    ('<p class="num" style="font-size:72px">{ERR:.1f} days</p><p class="sm">error at the final optima, checked with the model</p>',
     '<p class="num" style="font-size:72px">{cz(ERR, 1)} dne</p><p class="sm">chyba ve výsledných optimech, ověřeno modelem</p>'),
    ('''    "A model run of the lever period takes about 15 seconds, too slow to optimise directly over fourteen dimensions. "
    "The stand-in answers in microseconds. Goal 2 is scored as days without groundwater-fed flow, 2011–2025, observed climate, "
    "with measures in place from 1996. All numbers shown in the results are real model runs, not stand-in values."))''',
     '''    "Běh modelu pro období pák trvá asi 15 sekund, což je na přímou optimalizaci ve čtrnácti rozměrech příliš pomalé. "
    "Náhradní model odpoví za mikrosekundy. Cíl 2 se hodnotí jako dny bez průtoku z podzemní vody 2011–2025 při pozorovaném klimatu, "
    "s opatřeními od roku 1996. Všechna čísla ve výsledcích jsou skutečné běhy modelu, ne hodnoty náhradního modelu."))'''),
    # ---------------------------------------------------------------- 13 stand-in
    ("header('The stand-in', 'The stand-in predicts runs it has not seen')", "header('Náhradní model', 'Náhradní model předpovídá běhy, které neviděl')"),
    ("(('dryb_small', 85, 125, 10, 'Days without flow, small streams', 'days', 128),", "(('dryb_small', 85, 125, 10, 'Dny bez průtoku, malé toky', 'dne', 128),"),
    ("('store_total', 6100, 7700, 400, 'Water held, mil. m³', 'mil. m³', 990))", "('store_total', 6100, 7700, 400, 'Zadržená voda, mil. m³', 'mil. m³', 990))"),
    ("f'{name}: model run against the stand-in’s prediction for runs left out of its training'", "f'{name}: běh modelu proti předpovědi náhradního modelu pro běhy vynechané z učení'"),
    ("'Model run →', w=240", "'Běh modelu →', w=240"),
    ("""f'R² {fit.loc[t, "r2"]:.3f} · typical error {fit.loc[t, "rmse"]:.{1 if j == 0 else 0}f} {unit}'""",
     """f'R² {cz(fit.loc[t, "r2"], 3)} · typická chyba {cz(fit.loc[t, "rmse"], 1 if j == 0 else 0)} {unit}'"""),
    ('<p class="lab" style="white-space:normal">Sample</p>', '<p class="lab" style="white-space:normal">Vzorek</p>'),
    ('''    f"Five-fold cross-validation over all {NR} runs: each point is a run the stand-in was not trained on. The vertical axis is "
    "the stand-in's prediction. It follows the model closely over the whole range, including the extreme settings the optimiser "
    "pushed to. That is what makes the search trustworthy, and why every optimum was still re-run with the model."),
    source=f'Five-fold cross-validation, {NR} model runs. Vertical: stand-in prediction for runs it was not trained on.')''',
     '''    f"Pětinásobná křížová validace na všech {NR} bězích: každý bod je běh, na kterém se náhradní model neučil. Svislá osa je "
    "jeho předpověď. Model sleduje těsně v celém rozsahu, včetně krajních nastavení, kam ho optimalizátor dotlačil. "
    "Proto je hledání důvěryhodné, a přesto bylo každé optimum znovu spočteno modelem."),
    source=f'Pětinásobná křížová validace, {NR} běhů modelu. Svisle: předpověď náhradního modelu pro běhy, na kterých se neučil.')'''),
    # ---------------------------------------------------------------- 14 single
    ("""short = {'drains': 'All tile drains closed', 'forest_mix': 'All conifers to broadleaved or mixed', 'unseal': 'All sealed runoff into the ground',
         'soil_cap': 'Soil care, +20 % water held', 'to_grass': '30 % of arable land to grass', 'to_forest': '20 % of arable land to forest',
         'ponds': 'Ponds on 3 % of farmland'}
gname = {'ret_crystalline': 'crystalline', 'ret_flysch': 'flysch', 'ret_neogene': 'Neogene basins', 'ret_culm': 'Culm', 'ret_cretaceous_perm': 'Cretaceous, Permian'}""",
     """short = {'drains': 'Všechny drenáže uzavřené', 'forest_mix': 'Jehličnany na listnaté či smíšené', 'unseal': 'Odtok ze zpevněných ploch do země',
         'soil_cap': 'Péče o půdu, +20 % zadržené vody', 'to_grass': '30 % orné půdy na louky', 'to_forest': '20 % orné půdy na les',
         'ponds': 'Rybníky na 3 % zemědělské půdy'}
gname = {'ret_crystalline': 'krystalinikum', 'ret_flysch': 'flyš', 'ret_neogene': 'neogenní pánve', 'ret_culm': 'kulm', 'ret_cretaceous_perm': 'křída, perm'}"""),
    ("return f'Retention, {gname[r.lever]} ({6 * garea[r.lever] / 1000:.0f} mil. m³)'", "return f'Retence, {gname[r.lever]} ({6 * garea[r.lever] / 1000:.0f} mil. m³)'"),
    ("return f'Perennial fodder {100 * r.value:.0f} % (today 12 %)'", "return f'Víceleté pícniny {100 * r.value:.0f} % (dnes 12 %)'"),
    ("return f'Spring cereals {100 * r.value:.0f} % (today 12 %)'", "return f'Jarní obiloviny {100 * r.value:.0f} % (dnes 12 %)'"),
    ("header('Each lever alone', 'Each lever alone, at the end of its range')", "header('Každá páka zvlášť', 'Každá páka zvlášť, na konci svého rozsahu')"),
    ("((pA, 'Small streams: share of gap 2 closed'), (pB, 'Water held: share of gap 1 closed'))", "((pA, 'Malé toky: vyrovnáno z deficitu 2'), (pB, 'Voda: vyrovnáno z deficitu 1'))"),
    ('''    "Every lever set to the end of its range, all others at today. Blue bars help, orange bars hurt. Forest conversion is the "
    "largest single lever for both goals. Retention matters most in the flysch. Two levers split the goals: soil care and ponds add "
    "the most stored water but cost small streams days, because the water they hold evaporates instead of reaching groundwater. "
    "More perennial fodder hurts both: it transpires all summer."))''',
     '''    "Každá páka na konci svého rozsahu, ostatní na dnešní hodnotě. Modré pruhy pomáhají, oranžové škodí. Přeměna lesa je "
    "největší jednotlivá páka pro oba cíle. Retence nejvíc znamená ve flyši. Dvě páky cíle rozdělují: péče o půdu a rybníky přidají "
    "nejvíc zadržené vody, ale malým tokům uberou dny, protože voda, kterou drží, se vypaří a do podzemí nedojde. "
    "Víc víceletých pícnin škodí oběma: transpirují celé léto."))'''),
    # ---------------------------------------------------------------- 15 retention
    ("header('Retention', 'Where retention is built decides what it does')", "header('Retence', 'O účinku retence rozhoduje, kde stojí')"),
    ('alt="Map of the basin coloured by the five rock groups"', 'alt="Mapa povodí zbarvená podle pěti skupin hornin"'),
    ("f'<b>{sg(r.d_days_without_groundwater_flow, 1)} days</b><br>{vol:.0f} mil. m³</p>\\n')", "f'<b>{sg(r.d_days_without_groundwater_flow, 1)} dne</b><br>{vol:.0f} mil. m³</p>\\n')"),
    ("'Days taken back by 6 mm of retention on each rock group'", "'Dny získané zpět 6 mm retence na každé skupině hornin'"),
    ("'Best placement of a retention budget'", "'Nejlepší rozmístění daného objemu retence'"),
    ("'Share of the small-stream gap closed against the volume of retention, best placement'", "'Vyrovnaný podíl deficitu malých toků podle objemu retence, nejlepší rozmístění'"),
    ("'Volume, mil. m³', w=300", "'Objem, mil. m³', w=300"),
    ("Of 25 mil. m³, 15 go to the flysch and 10 to crystalline rock. The first 10 do most; after that each cubic metre does less.",
     "Z 25 mil. m³ jde 15 do flyše a 10 do krystalinika. Nejvíc udělá prvních 10; každý další krychlový metr už méně."),
    ('''    "Flysch lets little water into the ground, so most rain runs off fast there, and holding it back pays most: "
    f"{abs(efi.loc['ret_flysch'].d_days_without_groundwater_flow):.1f} days for 37 mil. m³, against {abs(efi.loc['ret_crystalline'].d_days_without_groundwater_flow):.1f} for 55 mil. m³ on crystalline rock. "
    "The curve on the right is the optimiser's best placement for each budget. The retention assumptions (share of runoff met, days to soak) "
    "are tested on a later slide."))''',
     '''    "Flyš propouští do země málo vody, většina deště tam rychle odteče, a proto se zadržení vyplatí nejvíc: "
    f"{cz(abs(efi.loc['ret_flysch'].d_days_without_groundwater_flow), 1)} dne za 37 mil. m³, proti {cz(abs(efi.loc['ret_crystalline'].d_days_without_groundwater_flow), 1)} za 55 mil. m³ na krystaliniku. "
    "Křivka vpravo je nejlepší rozmístění, které optimalizátor našel pro každý objem. Předpoklady o retenci (zachycený podíl odtoku, doba vsakování) "
    "se testují na jednom z dalších snímků."))'''),
    # ---------------------------------------------------------------- 16 statement
    ('<p class="eyebrow">The answer</p>', '<p class="eyebrow">Odpověď</p>'),
    ('of the stream gap and {full.goal1_pct:.0f} % of the stored-water gap close in the model, with nearly every helpful lever at its technical maximum.', 'deficitu malých toků a {full.goal1_pct:.0f} % deficitu zadržené vody model vyrovná, když je téměř každá užitečná páka na technickém maximu.'),
    ('<p>of the stream gap with half of everything</p>', '<p>deficitu malých toků s polovinou všeho</p>'),
    ('<p>without touching crops or land use</p>', '<p>bez změny plodin a využití území</p>'),
    ('<p>from the best 25 mil. m³ of retention alone</p>', '<p>jen z nejlepších 25 mil. m³ retence</p>'),
    ('''    "This is the headline. In the model both goals can be approached and not quite met, and the optimum is not subtle: every lever that helps goes "
    "to its limit, and no clever mix beats that. What the search adds is the order of the levers and where retention should go."))''',
     '''    "To je hlavní zjištění. V modelu se lze oběma cílům přiblížit, ne je úplně splnit, a optimum není nijak rafinované: každá páka, která pomáhá, jde "
    "na své maximum a žádná chytrá kombinace to nepřekoná. Hledání přidává pořadí pák a to, kam má jít retence."))'''),
    # ---------------------------------------------------------------- 17 front
    ("""names = {'everything for the streams': 'Everything, for streams', 'everything for stored water': 'Everything, for stored water',
         'half of everything, for the streams': 'Half of everything, for streams', 'half of everything, for both goals': 'Half of everything, for both',
         'no change of crops or land use, full': 'No crop or land-use change, full', 'no change of crops or land use, half': 'No crop or land-use change, half',
         '25 mil. m³ of retention where it works best': 'Best 25 mil. m³ of retention'}""",
     """names = {'everything for the streams': 'Vše, pro malé toky', 'everything for stored water': 'Vše, pro zadrženou vodu',
         'half of everything, for the streams': 'Polovina všeho, pro malé toky', 'half of everything, for both goals': 'Polovina všeho, pro oba cíle',
         'no change of crops or land use, full': 'Bez změny plodin a území, plně', 'no change of crops or land use, half': 'Bez změny plodin a území, napůl',
         '25 mil. m³ of retention where it works best': 'Nejlepších 25 mil. m³ retence'}"""),
    ("header('Both goals at once', 'Every model run, scored on both goals')", "header('Oba cíle najednou', 'Každý běh modelu, hodnocený na obou cílech')"),
    ("'Share of the stored-water gap and of the small-stream gap closed in each model run'", "'Vyrovnaný podíl deficitu zadržené vody a deficitu malých toků v každém běhu modelu'"),
    ("'Water held: share of gap 1 closed →', w=520", "'Zadržená voda: vyrovnáno z deficitu 1 →', w=600"),
    ("'Small streams: share of gap 2 closed', w=520", "'Malé toky: vyrovnáno z deficitu 2', w=520"),
    ("Both goals are met in the upper right corner. No run gets there.", "Oba cíle jsou splněny v pravém horním rohu. Žádný běh tam nedosáhl."),
    ("(('#9FB2BD', 'Designed sample'), (BLUE, 'Optimiser'))", "(('#9FB2BD', 'Navržený vzorek'), (BLUE, 'Optimalizátor'))"),
    ('''    "Each dot is one model run, placed by how much of each gap it closes. The grey ones are the designed sample; the blue ones are the "
    "settings the optimiser proposed, which line the outer edge. The numbered dots are the named portfolios. Stored water can be pushed "
    f"past its gap (portfolio 2) with soil care and ponds, but small streams then stop at {lc.goal2_pct[1]:.0f} %. Only portfolio 1 comes close to both."))''',
     '''    "Každý bod je jeden běh modelu, umístěný podle toho, kolik z každého deficitu vyrovná. Šedé jsou navržený vzorek; modré jsou "
    "nastavení navržená optimalizátorem, která lemují vnější okraj. Očíslované body jsou pojmenované varianty. Zadrženou vodu lze s péčí o půdu "
    f"a rybníky dostat i nad deficit (varianta 2), ale malé toky se pak zastaví na {lc.goal2_pct[1]:.0f} %. Oběma cílům se blíží jen varianta 1."))'''),
    # ---------------------------------------------------------------- 18 ambition
    ("header('Ambition', 'Every quarter of ambition buys a little less')", "header('Ambice', 'Každá další čtvrtina ambice přinese o něco méně')"),
    ("'Share of each gap closed against how far each lever may move towards its maximum'", "'Vyrovnaný podíl každého deficitu podle toho, jak daleko se páky smějí posunout k maximu'"),
    ("'How far every lever moves towards its technical maximum →', w=800", "'Jak daleko se každá páka posune k technickému maximu →', w=820"),
    ('color:{INK}">Small streams, gap 2</p>', 'color:{INK}">Malé toky, deficit 2</p>'),
    ('color:{INK}">Water held, gap 1</p>', 'color:{INK}">Zadržená voda, deficit 1</p>'),
    ("<p>The first quarter closes {g2[1]:.0f} % of the stream gap. Each further quarter adds {g2[2] - g2[1]:.0f}, {g2[3] - g2[2]:.0f} and {g2[4] - g2[3]:.0f} points.</p>",
     "<p>První čtvrtina vyrovná {g2[1]:.0f} % deficitu malých toků. Každá další přidá {g2[2] - g2[1]:.0f}, {g2[3] - g2[2]:.0f} a {g2[4] - g2[3]:.0f} procentních bodů.</p>"),
    ('<p class="sm">Best settings for small streams at each level, run with the model.</p>', '<p class="sm">Nejlepší nastavení pro malé toky na každé úrovni, spočtené modelem.</p>'),
    ('''    "The ambition level caps how far every lever may move from today towards the end of its range: a quarter, a half, three quarters, all. "
    "At each level the optimiser finds the best setting for small streams, and the model runs it. The first quarter buys the most; "
    "after that the curve is almost straight, so there is no point where the effort stops paying."))''',
     '''    "Úroveň ambice omezuje, jak daleko se smí každá páka posunout od dneška ke konci svého rozsahu: čtvrtina, polovina, tři čtvrtiny, celá. "
    "Na každé úrovni optimalizátor najde nejlepší nastavení pro malé toky a model ho spočte. První čtvrtina přinese nejvíc; "
    "potom je křivka skoro přímá, takže neexistuje bod, kde by se úsilí přestalo vyplácet."))'''),
    # ---------------------------------------------------------------- 19 portfolios
    ("header('Portfolios', 'The portfolios, as run by the model')", "header('Varianty', 'Varianty opatření, jak je spočetl model')"),
    ('<tr><th style="width:600px">Portfolio</th><th style="width:200px">Water held</th><th style="width:220px">Small streams</th><th style="width:200px">Days without flow</th><th>Low flow at the outlet</th></tr>',
     '<tr><th style="width:600px">Varianta</th><th style="width:230px">Zadržená voda</th><th style="width:200px">Malé toky</th><th style="width:230px">Dny bez průtoku</th><th>Malý průtok na výstupu</th></tr>'),
    ("<tr><td>Today’s system</td>", "<tr><td>Dnešní stav</td>"),
    ('''    "Shares are of each gap to 1961–1990, observed climate 2011–2025. 'Half of everything' lets every lever move half of the way to the end "
    f"of its range. The large rivers gain too: low flow at the outlet rises by {lc.q355_outlet_pct[0]:.0f} % with the full programme for streams, because less water "
    "evaporates. Portfolio 1 is highlighted: the closest to both goals. The first version of this deck showed higher numbers, for example 94 % of both gaps for "
    "portfolio 1: held-back water then entered the ground without regard to how fast the rock can take it. Corrected on 23 December 2026."),
    source='Model runs, observed climate 2011–2025. Shares of each gap to 1961–1990. Low flow: Q355 at the basin outlet.')''',
     '''    "Podíly jsou z každého deficitu proti 1961–1990, pozorované klima 2011–2025. ‚Polovina všeho‘ posune každou páku do poloviny cesty ke konci "
    f"rozsahu. Získají i velké řeky: malý průtok na výstupu povodí vzroste s plným programem pro malé toky o {lc.q355_outlet_pct[0]:.0f} %, protože se méně vody "
    "vypaří. Zvýrazněna je varianta 1, nejbližší oběma cílům. První verze prezentace ukazovala vyšší čísla, například 94 % obou deficitů u "
    "varianty 1: zadržená voda se tehdy vsakovala bez ohledu na to, jak rychle ji hornina přijme. Opraveno 23. prosince 2026."),
    source='Běhy modelu, pozorované klima 2011–2025. Podíly z každého deficitu proti 1961–1990. Malý průtok: Q355 na výstupu povodí.')'''),
    # ---------------------------------------------------------------- 20 ground
    ("""cards = [(th(f1.forest_converted_km2), 'km²', 'of conifer stands turned broadleaved or mixed: 63 % of the forest, over decades'),
         (th(f1.retention_mil_m3), 'mil. m³', f'of small retention: about {th(f1.retention_mil_m3 / 0.5)} km² of basins and wet valley floors at half a metre'),
         (th(f1.sealed_soaked_km2), 'km²', 'of roofs, roads and yards draining into the ground instead of the sewer'),
         (th(f1.drains_closed_km2), 'km²', 'of tile-drained fields with the drains closed'),
         (f'{100 * f1.spring:.0f} %', 'of arable land', f'in spring cereals ({th(f1.spring_cereals_km2)} km²), perennial fodder down to {100 * f1.fodder:.0f} %'),
         (th(f1.arable_to_forest_km2), 'km²', 'of arable land turned to forest (20 %)')]""",
     """cards = [(th(f1.forest_converted_km2), 'km²', 'jehličnatých porostů převedených na listnaté či smíšené: 63 % lesa, během desetiletí'),
         (th(f1.retention_mil_m3), 'mil. m³', f'malé retence: asi {th(f1.retention_mil_m3 / 0.5)} km² nádrží a mokrých niv při hloubce půl metru'),
         (th(f1.sealed_soaked_km2), 'km²', 'střech, silnic a dvorů odvodněných do země místo do kanalizace'),
         (th(f1.drains_closed_km2), 'km²', 'odvodněných polí s uzavřenými drenážemi'),
         (f'{100 * f1.spring:.0f} %', 'orné půdy', f's jarními obilovinami ({th(f1.spring_cereals_km2)} km²), víceleté pícniny sníženy na {100 * f1.fodder:.0f} %'),
         (th(f1.arable_to_forest_km2), 'km²', 'orné půdy převedené na les (20 %)')]"""),
    ("header('On the ground', 'What portfolio 1 means on the ground')", "header('V terénu', 'Co varianta 1 znamená v terénu')"),
    ('No costs are in the model: “best” means most effect, not best value.', 'Model nepočítá s náklady: „nejlepší“ znamená největší účinek, ne nejlepší poměr ceny a užitku.'),
    ('''    "This is what 'everything for the streams' means in practice. The size is the finding. Forest conversion is a matter of decades and "
    "already under way after the bark-beetle clear-cuts. The retention volume is small next to reservoirs but spread over hundreds of square "
    "kilometres of small features. The crop levers conflict with soil protection; the no-crop portfolios show what remains without them."))''',
     '''    "Tohle znamená ‚vše pro malé toky‘ v praxi. Rozsah je samo zjištění. Přeměna lesa je otázkou desetiletí a "
    "po kůrovcových těžbách už probíhá. Objem retence je proti nádržím malý, ale rozložený do stovek čtverečních "
    "kilometrů malých prvků. Páky plodin jdou proti ochraně půdy; varianty bez změny plodin ukazují, co zbude bez nich."))'''),
    # ---------------------------------------------------------------- 21 future
    ("""rows_ = [("today's system", 'Today’s system')]""", """rows_ = [("today's system", 'Dnešní stav')]"""),
    ("header('Future climate', 'Under six climate models the gains hold')", "header('Budoucí klima', 'Při šesti klimatických modelech přínosy trvají')"),
    ("'Days a year without groundwater-fed flow, 2041–2070', w=840", "'Dní v roce bez průtoku z podzemní vody, 2041–2070', w=840"),
    ("(TOD.days_without_groundwater_flow, 'today', ORANGE)", "(TOD.days_without_groundwater_flow, 'dnes', ORANGE)"),
    ('''    "The same portfolios run from 2031 under six climate-model runs chosen to span the ensemble, scored over 2041–2070. Dot: median of the six; "
    f"bar: lowest to highest. In brackets: the change against today's system in the same climate. The full programme takes back {abs(fu.d_days_max.iloc[1]):.0f} to {abs(fu.d_days_min.iloc[1]):.0f} days "
    "depending on the run. Which climate arrives matters more than the programme: the wettest run is far below 1961–1990 even without measures, the driest "
    "stays far above it even with all of them."),
    source='Six CMIP6 runs spanning the ensemble (SSP2-4.5 and SSP5-8.5); measures in place from 2031. In brackets: change against today’s system.')''',
     '''    "Tytéž varianty spočtené od roku 2031 pod šesti běhy klimatických modelů, vybranými tak, aby pokryly celý soubor, hodnoceno 2041–2070. Bod: medián šesti; "
    f"pruh: od nejnižšího po nejvyšší. V závorce: změna proti dnešnímu stavu ve stejném klimatu. Plný program vrátí podle běhu {abs(fu.d_days_max.iloc[1]):.0f} až {abs(fu.d_days_min.iloc[1]):.0f} dní. "
    "Na tom, jaké klima přijde, záleží víc než na programu: nejvlhčí běh je hluboko pod 1961–1990 i bez opatření, nejsušší "
    "zůstává vysoko nad ním i se všemi."),
    source='Šest běhů CMIP6 pokrývajících soubor (SSP2-4.5 a SSP5-8.5); opatření od roku 2031. V závorce: změna proti dnešnímu stavu.')'''),
    # ---------------------------------------------------------------- 22 robust
    ("header('Robustness', 'How much rests on the retention assumptions')", "header('Robustnost', 'Jak moc výsledek závisí na předpokladech o retenci')"),
    ("'Share of the small-stream gap closed', w=840", "'Vyrovnaný podíl deficitu malých toků', w=840"),
    ("'Range: a quarter to three quarters of storm runoff met, 3 to 30 days to soak away', w=840", "'Rozpětí: zachycena čtvrtina až tři čtvrtiny přívalového odtoku, vsakování 3 až 30 dní', w=840"),
    ('''    "The dot is the result with the assumed values: half of the fast runoff met, ten days to soak away. The bar spans the four other cases. "
    f"The full programme stays between {rg(0)[0]:.0f} and {rg(0)[1]:.0f} %. The best 25 mil. m³ of retention give {rg(6)[0]:.0f} to {rg(6)[1]:.0f} %. "
    "The forest lever rests on one number: broadleaved stands evaporate 12 % less than conifers. That is disputed. The plan on the next slides was run with 0, 8 and 15 %."),
    source='Model runs, observed climate 2011–2025. Dot: assumed values (half of the fast runoff met, ten days to soak away).')''',
     '''    "Bod je výsledek s předpokládanými hodnotami: zachycena polovina rychlého odtoku, vsakování deset dní. Pruh pokrývá čtyři další případy. "
    f"Plný program zůstává mezi {rg(0)[0]:.0f} a {rg(0)[1]:.0f} %. Nejlepších 25 mil. m³ retence dá {rg(6)[0]:.0f} až {rg(6)[1]:.0f} %. "
    "Páka lesa stojí na jednom čísle: listnaté porosty vypaří o 12 % méně než jehličnaté. O tom se vedou spory. Plán na dalších snímcích byl spočten s 0, 8 a 15 %."),
    source='Běhy modelu, pozorované klima 2011–2025. Bod: předpokládané hodnoty (zachycena polovina rychlého odtoku, vsakování deset dní).')'''),
    # ---------------------------------------------------------------- the plan: back to 1961-1970
    ("header('Back to the 1960s', 'Today’s land under the climate of the 1960s')", "header('Zpět k 60. letům', 'Dnešní krajina v klimatu 60. let')"),
    ("header('Back to the 1960s', 'Effort in 306 catchments does more than effort everywhere')", "header('Zpět k 60. letům', 'Opatření ve 306 povodích vrátí víc než opatření všude')"),
    ("header('Back to the 1960s', 'The plan: half effort in 306 catchments')", "header('Zpět k 60. letům', 'Plán: poloviční rozsah ve 306 povodích')"),
    ("header('Back to the 1960s', 'By mid-century half effort no longer holds the level')", "header('Zpět k 60. letům', 'V polovině století už poloviční rozsah nestačí')"),
    ("'Today', ORANGE)", "'Dnes', ORANGE)"), ("'Rain of the 1960s', '#8FA3AE')", "'Srážky 60. let', '#8FA3AE')"),
    ("'Evaporative demand of the 1960s', '#8FA3AE')", "'Potenciální výpar 60. let', '#8FA3AE')"), ("'Both', BLUE)", "'Obojí', BLUE)"),
    ("'The 1960s as they were, old land included', DEEP)", "'60. léta, jak byla, i s tehdejší krajinou', DEEP)"),
    ("'Days a year without groundwater-fed flow', w=620", "'Dny v roce bez průtoku z podzemní vody', w=620"),
    ("'Recharge', align='right', w=160", "'Doplňování', align='right', w=200"), ("'Groundwater', align='right', w=220", "'Podzemní voda', align='right', w=240"),
    ("'mm a year', align='right'", "'mm za rok', align='right'"),
    ("Undoing old damage to the land is not enough: the effect of a drier climate has to be offset.", "Napravit staré škody v krajině nestačí: je třeba vyrovnat účinek suššího klimatu."),
    ('''    "Today's land and water use were run through the climate of 1961–1970, one part at a time. With both rain and evaporative demand of the 1960s, "
    "today's landscape gives streams that are dry 72 days a year, the same as the 1960s themselves. So in the model almost all of the loss comes from the climate. "
    "The model does not contain soil compaction or straightened headwater channels, so their part may be missed. "
    "The target of this part is stricter than before: 1961–1970, the first ten years of the records, instead of 1961–1990."),
    source='Model. Rows 2 to 4: today’s land and water use with the weather of 1961–1970. The target here is 1961–1970, stricter than 1961–1990.')''',
     '''    "Dnešní krajina a užívání vody byly spuštěny v klimatu let 1961–1970, vždy s jednou jeho částí. Se srážkami i potenciálním výparem 60. let "
    "jsou malé toky v dnešní krajině suché 72 dní v roce, prakticky stejně jako v samotných 60. letech. V modelu tedy téměř celá ztráta pochází z klimatu. "
    "Model neobsahuje utužení půd ani napřímená koryta pramenných toků, takže jejich podíl může chybět. "
    "Cíl této části je přísnější než předtím: léta 1961–1970, prvních deset let záznamů, místo let 1961–1990."),
    source='Model. Řádky 2 až 4: dnešní krajina a užívání vody s počasím let 1961–1970. Cílem jsou zde léta 1961–1970, přísněji než 1961–1990.')'''),
    ("Map of the basin: catchments whose small streams can be brought back to 1961–1970, shaded by the effort needed. The darkest lie along the Slovak border in the east.",
     "Mapa povodí: dílčí povodí, kde lze malé toky vrátit na úroveň let 1961–1970, odstín podle potřebného rozsahu opatření. Nejtmavší leží na východě u slovenské hranice."),
    ("f'Half effort, core ({len(CORE)})'", "f'Poloviční rozsah, jádro ({len(CORE)})'"), ("f'Half effort, others ({", "f'Poloviční rozsah, další ({"),
    ("f'More than half ({", "f'Víc než polovina ({"), ("f'Out of reach ({", "f'Mimo dosah ({"),
    ("('Feasible programme, spread', '25,379 km²',", "('Proveditelný program, všude', '25\\u00a0379 km²',"), ("('Half effort, 306 catchments', '2,715 km²',", "('Poloviční rozsah, 306 povodí', '2\\u00a0715 km²',"),
    ("'Small streams back at their 1960s level, km'", "'Malé toky zpět na úrovni 60. let, km'"),
    ('<th style="width:300px">Share of full effort</th><th>Catchments</th><th>Streams, km</th>', '<th style="width:300px">Podíl plného rozsahu</th><th>Povodí</th><th>Toky, km</th>'),
    ("(('A quarter', 'maximum25_central'), ('Half', 'maximum50_central'), ('Three quarters', 'maximum75_central'), ('Full', 'maximum_central'))",
     "(('Čtvrtina', 'maximum25_central'), ('Polovina', 'maximum50_central'), ('Tři čtvrtiny', 'maximum75_central'), ('Plný rozsah', 'maximum_central'))"),
    ('''    "Brought back means that 90 % of the extra dry days since 1961–1970 are undone. 2,128 of 2,478 catchments with small streams have a gap of more than five days. "
    f"Spread over the whole basin, the feasible programme closes {fp.loc['feasible_central'].stream_gap_closed_pct:.0f} % of the gap ({fp.loc['feasible_low'].stream_gap_closed_pct:.0f} to {fp.loc['feasible_high'].stream_gap_closed_pct:.0f} % depending on how strong each effect is), "
    f"and even the technical maximum closes {fp.loc['maximum_central'].stream_gap_closed_pct:.0f} %. So the basin as a whole cannot be brought back by feasible means. Part of it can. "
    "The 306 are the easier part: they have lost 24 days since the 1960s, the basin as a whole 47. The centre, the Highlands and the south-west lost most and stay out of reach."),
    source='Model, climate 2011–2025. Full effort: every measure at its technical maximum. In brackets: catchments.')''',
     '''    "Vráceno znamená, že zmizí 90 % suchých dní, které od let 1961–1970 přibyly. Z 2478 dílčích povodí s malými toky má 2128 deficit přes pět dní. "
    f"Proveditelný program rozložený po celém povodí vyrovná {fp.loc['feasible_central'].stream_gap_closed_pct:.0f} % deficitu ({fp.loc['feasible_low'].stream_gap_closed_pct:.0f} až {fp.loc['feasible_high'].stream_gap_closed_pct:.0f} % podle toho, jak silně opatření působí) "
    f"a ani technické maximum nevyrovná víc než {fp.loc['maximum_central'].stream_gap_closed_pct:.0f} %. Celé povodí tedy proveditelnými prostředky vrátit nejde. Část ano. "
    "Těch 306 je ta snazší část: od 60. let ztratila 24 dní, povodí jako celek 47. Střed, Vysočina a jihozápad ztratily nejvíc a zůstávají mimo dosah."),
    source='Model, klima 2011–2025. Plný rozsah: každé opatření na technickém maximu. V závorce počet dílčích povodí.')'''),
    ("(('Dry days a year', wm(", "(('Suché dny v roce', wm("), ("('Groundwater, mil. m³', gw(", "('Podzemní voda, mil. m³', gw("),
    ('nowrap">1960s: {then:.0f}</p>', 'nowrap">60. léta: {then:.0f}</p>'),
    ("""work = [('8 mil. m³', 'of small retention: 16 km² of pools and wet valley floors, about 5.4 billion CZK'), ('440 km²', 'of conifer stands replanted as broadleaved or mixed'),
        ('700 km²', 'of forest kept open by repeated thinning'), ('A quarter', 'less groundwater pumped'),
        ('40 %', 'of sealed ground drained into the soil; half of the tile drains closed'), ('280 km²', 'of fields kept under crop residues')]""",
     """work = [('8 mil. m³', 'malé retence: 16 km² tůní a mokrých niv, asi 5,4 miliardy Kč'), ('440 km²', 'jehličnatých porostů obnovených jako listnaté nebo smíšené'),
        ('700 km²', 'lesa rozvolněného opakovanými probírkami'), ('O čtvrtinu', 'méně odebrané podzemní vody'),
        ('40 %', 'zpevněných ploch odvodněno do půdy; polovina drenáží uzavřena'), ('280 km²', 'polí s posklizňovými zbytky na povrchu')]"""),
    ("Start with the core: {len(CORE)} catchments</h3>", "Začít jádrem: {len(CORE)} povodí</h3>"),
    ("{th(CORE.area.sum())} km², {th(CORE.km.sum())} km of small streams, 77 of the {len(CORE)} in the flysch: '", "{th(CORE.area.sum())} km², {th(CORE.km.sum())} km malých toků, 77 ze {len(CORE)} ve flyši: '"),
    ("Rožnovská and Vsetínská Bečva, Senice, Bystřička, Vlára. Retention 2.9 mil. m³, about 1.9 billion CZK.", "Rožnovská a Vsetínská Bečva, Senice, Bystřička, Vlára. Retence 2,9 mil. m³, asi 1,9 miliardy Kč."),
    ('''    "Half effort means every measure goes half of the way to its technical maximum. What carries the result is retention and less pumping: alone and at full size they close 78 % and 74 % of the gap of these "
    "catchments, conifer conversion 24 %, thinning 23 %, sealed surfaces 16 %, residues 10 %. Without any saving in pumping, 217 catchments come back instead of 306. "
    "The core catchments come back at half effort even if every effect is at its weak end, and also if no pumping is saved. "
    "Only retention is priced, at the ministry's 2024 price of 330 CZK per square metre without VAT. 14 % of the area of the 306 lies in Austria and Slovakia, 22 % of the core. "
    "In the flysch, retention belongs on valley floors: its slopes slide when they are wetted, and the model does not know that. Check every catchment in the field before building."),
    source='Model, climate 2011–2025, means over the 306 catchments. Only retention is priced (330 CZK/m², without VAT).')''',
     '''    "Poloviční rozsah znamená, že každé opatření jde do poloviny svého technického maxima. Výsledek nesou retence a menší odběry: samy v plném rozsahu vyrovnají 78 % a 74 % deficitu těchto "
    "povodí, přeměna jehličnanů 24 %, probírky 23 %, zpevněné plochy 16 %, posklizňové zbytky 10 %. Bez úspory odběrů se vrátí 217 povodí místo 306. "
    "Povodí jádra se při polovičním rozsahu vrátí, i když každé opatření působí na slabém konci rozpětí, a také tehdy, když se odběry vůbec nesníží. "
    "Oceněna je jen retence, cenou ministerstva z roku 2024: 330 Kč za metr čtvereční bez DPH. 14 % plochy všech 306 povodí leží v Rakousku a na Slovensku, u jádra 22 %. "
    "Ve flyši patří retence do niv: svahy se po zavodnění sesouvají a model to neví. Každé povodí je třeba před stavbou prověřit v terénu."),
    source='Model, klima 2011–2025, průměry za 306 povodí. Oceněna je jen retence (330 Kč/m², bez DPH).')'''),
    ("'Days without groundwater-fed flow, 306 catchments, 2041–2070'", "'Dny bez průtoku z podzemní vody, 306 povodí, 2041–2070'"),
    ("'Streams at the 1960s level', align='right', w=400", "'Toky na úrovni 60. let', align='right', w=400"),
    ("'ref'), '1960s', BLUE, 'right')", "'ref'), '60. léta', BLUE, 'right')"), ("'today'), 'today', ORANGE, 'left')", "'today'), 'dnes', ORANGE, 'left')"),
    ("(('today', 'No measures', INK,", "(('today', 'Bez opatření', INK,"), ("'Half effort', DEEP", "'Poloviční rozsah', DEEP"), ("'Full effort', DEEP", "'Plný rozsah', DEEP"),
    ('''f'{s_["min"]:.0f} to {s_["max"]:.0f} %\'''', '''f'{s_["min"]:.0f} až {s_["max"]:.0f} %\''''),
    ("Half effort is enough for today’s climate. After that it takes more. Retention can be added and pumping cut at any time; converting all conifers has to wait until the stands are old enough, to about 2065.",
     "Poloviční rozsah stačí pro dnešní klima, potom je třeba víc. Retenci lze přidat a odběry snížit kdykoli; přeměna všech jehličnanů musí počkat, až porosty dorostou, zhruba do roku 2065."),
    ('''    "Six climate-model runs that span the ensemble, scored over 2041–2070. Dot: median; bar: lowest to highest. At right the share of the stream length of the 306 catchments that is back at its 1961–1970 level. "
    "The spread between climate models is larger than the effect of the programme, so the plan should be reviewed as the climate shows itself. 57 % of the conifer area in small-owner stands is 60 years or older."),
    source='Six CMIP6 runs spanning the ensemble (SSP2-4.5 and SSP5-8.5). Median and range.')''',
     '''    "Šest běhů klimatických modelů pokrývajících celý soubor, hodnoceno za roky 2041–2070. Bod: medián; pruh: nejnižší až nejvyšší. Vpravo podíl délky toků ve 306 povodích, který je zpět na úrovni let 1961–1970. "
    "Rozptyl mezi klimatickými modely je větší než účinek programu, takže plán je třeba průběžně upravovat podle toho, jaké klima přijde. V lesích drobných vlastníků je 57 % plochy jehličnanů starších 60 let."),
    source='Šest běhů CMIP6 pokrývajících soubor (SSP2-4.5 a SSP5-8.5). Medián a rozpětí.')'''),
    # ---------------------------------------------------------------- 23 first
    ("""firsts = [('1', 'Build small retention in the 108 core catchments', '2.9 mil. m³ on valley floors, about 1.9 billion CZK. Check each catchment in the field first.'),
          ('2', 'Pump less groundwater in the 306 catchments', 'Beside retention the strongest measure there. The plan needs a quarter less.'),
          ('3', 'Replant conifer stands as broadleaved or mixed when they are felled', f'The largest lever for the whole basin: at full size {efi.loc["forest_mix"].goal2_pct:.0f} % of the stream gap to 1961–1990 and +{efi.loc["forest_mix"].d_store_mil_m3:.0f} mil. m³ held. It takes decades.'),
          ('4', 'Drain sealed surfaces into the ground, close tile drains', f'149 km² of roofs, roads and yards close {efi.loc["unseal"].goal2_pct:.0f} % of that gap, 1,806 km² of drains {efi.loc["drains"].goal2_pct:.0f} %.')]""",
     """firsts = [('1', 'Vybudovat malou retenci ve 108 povodích jádra', '2,9 mil. m³ v nivách, asi 1,9 miliardy Kč. Každé povodí nejdřív prověřit v terénu.'),
          ('2', 'Snížit odběry podzemní vody ve 306 povodích', 'Vedle retence tam nejsilnější opatření. Plán počítá se snížením o čtvrtinu.'),
          ('3', 'Jehličnaté porosty po těžbě obnovovat jako listnaté nebo smíšené', f'Největší páka pro celé povodí: v plném rozsahu {efi.loc["forest_mix"].goal2_pct:.0f} % deficitu malých toků proti 1961–1990 a +{efi.loc["forest_mix"].d_store_mil_m3:.0f} mil. m³ vody. Trvá desetiletí.'),
          ('4', 'Odvodnit zpevněné plochy do země, uzavřít drenáže', f'149 km² střech, silnic a dvorů vyrovná {efi.loc["unseal"].goal2_pct:.0f} % tohoto deficitu, 1{NB}806 km² drenáží {efi.loc["drains"].goal2_pct:.0f} %.')]"""),
    ("header('What to do first', 'What to do first')", "header('Co udělat nejdřív', 'Co udělat nejdřív')"),
    ("""f'<p class="tag o" style="width:260px">Weigh with care</p>'""", """f'<p class="tag o" style="width:260px">Zvážit opatrně</p>'"""),
    ("Soil care and ponds add stored water but cost small streams days. More spring cereals and less clover help water and hurt soil protection.",
     "Péče o půdu a rybníky přidají zadrženou vodu, ale malým tokům uberou dny. Víc jarních obilovin a méně jetele pomáhá vodě, ale škodí ochraně půdy."),
    ('''    f"None of these changes crops or land use. Conifers, retention, sealed surfaces and drains at full size in the whole basin close {lc.goal2_pct[4]:.0f} % of the stream gap to 1961–1990 and {lc.goal1_pct[4]:.0f} % of the stored-water gap; "
    f"at half size {lc.goal2_pct[5]:.0f} % and {lc.goal1_pct[5]:.0f} %. Crop levers add a little more in the model, but the model does not see erosion, crusting or better infiltration "
    "under permanent cover, so they need a separate judgement."))''',
     '''    f"Žádný z těchto kroků nemění plodiny ani využití území. Jehličnany, retence, zpevněné plochy a drenáže v plném rozsahu v celém povodí vyrovnají {lc.goal2_pct[4]:.0f} % deficitu malých toků proti 1961–1990 a {lc.goal1_pct[4]:.0f} % deficitu zadržené vody; "
    f"v polovičním rozsahu {lc.goal2_pct[5]:.0f} % a {lc.goal1_pct[5]:.0f} %. Páky plodin v modelu přidají o něco víc, ale model nevidí erozi, slévání půdy ani lepší vsakování "
    "pod trvalým porostem, takže vyžadují samostatné posouzení."))'''),
    # ---------------------------------------------------------------- 24 limits
    ("header('Next', 'What the model cannot say yet, and what comes next')", "header('Dál', 'Co model zatím neřekne a co přijde dál')"),
    ('''<p class="tag o">Limits</p>
<p>Only retention is priced: the optimum is most effect, not best value.</p>
<p>The effect of broadleaved forest is disputed: tested from 0 to 15 % less evaporation.</p>
<p>No storage in channels or valley floors; no restored streams or beaver wetlands.</p>
<p>Dry days of a single brook are indicative: no field survey of dry streams.</p>''',
     '''<p class="tag o">Meze</p>
<p>Oceněna je jen retence: optimum je největší účinek, ne nejlepší poměr ceny a užitku.</p>
<p>Účinek listnatého lesa je sporný: testován výpar menší o 0 až 15 %.</p>
<p>Chybí zásoba v korytech a nivách; žádné revitalizované toky ani bobří mokřady.</p>
<p>Suché dny jednotlivého potoka jsou orientační: chybí terénní průzkum vyschlých toků.</p>'''),
    ('''<p class="tag">Next steps</p>
<p>Check the 108 core catchments in the field: landslides, wells, room on valley floors.</p>
<p>Price the other measures, then search for the best value.</p>
<p>Add channel and valley-floor storage to the model.</p>
<p>Check the drying count against a field survey of small streams.</p>''',
     '''<p class="tag">Další kroky</p>
<p>Prověřit 108 povodí jádra v terénu: sesuvy, studny, místo v nivách.</p>
<p>Ocenit ostatní opatření a hledat nejlepší poměr ceny a užitku.</p>
<p>Doplnit do modelu zásobu v korytech a nivách.</p>
<p>Ověřit počet suchých dní terénním průzkumem malých toků.</p>'''),
    ('''    "The model and every table behind these slides are in the project repository: voda/model/levers.py and leveropt.py for the levers and the "
    "optimiser, feasible.py for the plan, docs/REPORT.md section 6 and docs/METHODS.md section 8 for the full numbers and assumptions."))''',
     '''    "Model i všechny tabulky za těmito snímky jsou v repozitáři projektu: voda/model/levers.py a leveropt.py pro páky a "
    "optimalizátor, feasible.py pro plán, docs/REPORT.md oddíl 6 a docs/METHODS.md oddíl 8 pro úplná čísla a předpoklady."))'''),
]
miss = []
for a, b in R:
    n = src.count(a)
    if n == 0:
        miss.append(a[:90])
    src = src.replace(a, b)
open(S + 'deck_build_cs.py', 'w').write(src)
print('missing:', len(miss))
for m in miss:
    print('  ', repr(m))
