"""The deck "How to make the Morava basin healthy" in two languages from one source.

    PYTHONPATH=. python docs/presentation/health_deck.py en|cs OUTDIR        # OUTDIR/project/{deck.json,deck.css,slides/*.html}

Numbers are read from data/results/health and data/health. Pictures: docs/presentation/health_maps.py, uploaded to each deck;
their addresses are in health_maps.json {lang: {name: address}}.
"""
import json
import os
import shutil
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import decklib as L                                             # noqa: E402
from decklib import (BLUE, BLUE_L, BODY, DEEP, GREY, INK, MUTED, ORANGE, ORANGE_L, PAPER, RULE, Axis, box, czk, header, img, lab, legend, n, path, pct, section,  # noqa: E402
                     svg, t, table, text)

LANG, OUTDIR = sys.argv[1], sys.argv[2].rstrip("/")
HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
R, H, T = "data/results/health/", "data/health/", "data/results/tables/"
os.makedirs(OUTDIR + "/project/slides", exist_ok=True)
for f in os.listdir(OUTDIR + "/project/slides"):
    os.remove(OUTDIR + "/project/slides/" + f)
L.set_lang(LANG, OUTDIR + "/project/slides/")
MAP = json.load(open(HERE + "health_maps.json"))[LANG]
NB = " "
MW, MH = 1980, 1359                                              # size of the maps


def js(name):
    return json.load(open(R + name + ".json"))


def picture(name, alt, x, y, w):
    return img(MAP[name], alt, x, y, w, w * MH / MW)


# ------------------------------------------------------------------ data
signs = js("health_signs")
nutr = pd.read_csv(R + "health_nutrients.csv").set_index(["case", "effect"])
cost = pd.read_csv(R + "health_costs.csv").set_index("what")
land = pd.read_csv(R + "landscapes.csv").set_index("landscape")
bodies = pd.read_csv(R + "bodies.csv")
needs = pd.read_csv(R + "bodies_needs.csv", index_col=0)
prices = pd.read_csv(R + "prices.csv")
ponds = pd.read_csv(R + "ponds_cases.csv").set_index("case")
ptest, ptab = js("phosphorus_test"), pd.read_csv(R + "phosphorus_test.csv")
robust = pd.read_csv(R + "robust.csv").set_index(["set", "plan"])
PAID = np.load(R + "plan_plan.npz")["cost"].sum(0)                         # CZK a year of the water plan in each catchment
valleys = pd.read_csv(R + "start_valleys.csv")
P = {k: js("plan_" + k) for k in ("plan", "health", "most_back", "everything")}
Z = dict(np.load(R + "plan_health.npz"))
F, LIV = np.load(R + "plan_focus.npy"), np.load(R + "plan_living.npy")
_r = pd.read_parquet(R + "ref_reaches.parquet")
_r = _r[_r.small]
DAY60, DAY90 = (float((_r[f"dry_1961_{y}"] * _r.km).sum() / _r.km.sum()) for y in (1970, 1990))
NOW = float(np.nansum(Z["today"] * Z["km"]) / Z["km"].sum())
one = np.load(R + "singles_most.npz")
ALIVE60, ALIVE = float(_r.km[_r.dry_1961_1970 <= 30].sum()), float(one["today|0.000|km30"].sum())
ALIVEP = float(Z["km30"].sum())
curve = pd.read_csv(R + "living_curve.csv")
choice = pd.read_csv(R + "living_choice.csv")
rules = pd.concat([pd.read_csv(R + f"rules_check{k}.csv").assign(tag=k) for k in ("", "_held")])       # today and the plans under twelve rules of drying
RUL = rules[rules.plan == "health"]
RLO, RHI = float(RUL.won.min()), float(RUL.won.max())
RFO = float(RUL.focus_back_km.min())
RMAP = pd.read_csv(R + "rules_map.csv").iloc[1]                          # the main rule against the streams drawn as intermittent on the state map
w_ = Z["km"][F] / Z["km"][F].sum()
FOC = {k: float((Z[k][F] * w_).sum()) for k in ("today", "dry", "ref60")}
zp = np.load(R + "plan_plan.npz")
FOCP = float((Z["dry"][F] * w_).sum())
FKM, FN, FA = float(Z["km"][F].sum()), int(F.sum()), float(Z["area"][F].sum())
NC, NF, NK = len(F), 55611, 23140
PIPES = js("pipes")
KM_DANUBE, KM_WEIRS, KM_RANGE = 102, 297, (140, 431)      # data/health/barriers/weir_recount.csv

S1, S2, S3 = t("What healthy means", "Co znamená zdraví"), t("The check-up", "Vyšetření"), t("The search", "Hledání")
S4, S5, S6 = t("The plan", "Plán"), t("What it brings", "Co přinese"), t("How to begin", "Jak začít")
MODEL = t("Model, climate of 2011–2025", "Model, klima let 2011–2025")
EXEC = []


# ------------------------------------------------------------------ 1 what healthy means
def cover():
    s = picture("cover", t(f"Map of all streams of the Morava and Dyje basin; bright lines are small streams in the {int(F.sum() + LIV.sum())} catchments where the plan wins water",
                           f"Mapa všech toků povodí Moravy a Dyje; světlé čáry jsou malé toky v {int(F.sum() + LIV.sum())} povodích, kde plán získává vodu"), 700, 190, 1130)
    s += '<div style="position:absolute;left:128px;top:128px;width:900px;display:flex;flex-direction:column">\n'
    s += f'<p class="eyebrow">{t("Morava and Dyje basin · model study", "Povodí Moravy a Dyje · modelová studie")}</p>\n'
    s += f'<h1 class="rise" style="--i:1">{t("How to make the Morava basin healthy", "Jak uzdravit povodí Moravy")}</h1>\n'
    s += f'<p class="rise" style="--i:2;margin-top:36px;max-width:560px">{t("What is wrong, what helps, what it costs and where to start.", "Co mu chybí, co pomůže, co to stojí a kde začít.")}</p>\n</div>\n'
    s += '<div style="position:absolute;left:128px;top:820px;width:620px;display:flex;flex-direction:column;gap:8px">\n'
    s += f'<p class="sm">{t(f"Bright lines: small streams where the plan slows the drying", f"Světlé čáry: malé toky, kde plán zpomaluje vysychání")}</p>\n'
    s += f'<p class="sm">{t("December 2026", "Prosinec 2026")}</p>\n</div>'
    section("cover", s, "dark", t("The map shows every mapped stream of the basin. The bright lines are the small streams of the catchments where the plan works for water: some return to the state of the 1960s, in others more of them stay alive. The talk goes from the check-up to the plan and ends with one decision that has a date.",
                                  "Mapa ukazuje každý mapovaný tok povodí. Světlé čáry jsou malé toky povodí, kde se plán zaměřuje na vodu: část se vrátí do stavu 60. let, jinde jich víc zůstane živých. Výklad jde od vyšetření k plánu a končí jedním rozhodnutím, které má termín."))


def healthy():
    s = header(S1, t("A healthy basin shows five signs", "Zdravé povodí má pět znaků"),
               t("All five are weak today. No single repair mends more than two or three of them.", "Dnes je všech pět slabých. Žádné jednotlivé opatření nezlepší víc než dva nebo tři."))
    rows = [(n(NOW), t("dry days a year", "suchých dní v roce"), t("Water", "Voda"), t("Groundwater feeds the small streams. In the 1960s it was missing on 72 days a year.", "Malé toky napájí podzemní voda. V 60. letech chyběla 72 dní v roce.")),
            (pct(45), t("of river sites", "říčních profilů"), t("Purity", "Čistota"), t("Phosphorus stays below 0.15 mg/l. This share of sites is above it.", "Fosfor zůstává pod 0,15 mg/l. Tento podíl profilů je nad limitem.")),
            (n(3.8, 1) + NB + "km", t("between barriers", "mezi překážkami"), t("Room", "Prostor"), t("Rivers can bend, flood and let fish through. Weirs and dams cut them this often.", "Řeka může meandrovat, rozlít se a pustit ryby dál. Takto často ji dělí jez nebo hráz.")),
            (n(8.9, 1) + NB + "t", t("per hectare a year", "z hektaru za rok"), t("Soil", "Půda"), t("Soil stays on the field. This much washes off arable land.", "Půda zůstává na poli. Tolik se jí smyje z orné půdy.")),
            (pct(12), t("of water bodies", "vodních útvarů"), t("Life", "Život"), t("Fish, insects and plants are as they should be. Only this share is in good ecological state.", "Ryby, hmyz a rostliny jsou takové, jaké mají být. Dobrý ekologický stav má jen tento podíl."))]
    for i, (big, unit, name, d) in enumerate(rows):
        x = 128 + i * 338
        s += f'<div class="card rise" style="--i:{i + 1};position:absolute;left:{x}px;top:400px;width:248px;height:420px">\n<h3>{name}</h3>\n'
        s += f'<p style="font-family:Fraunces,Georgia,serif;font-size:64px;font-weight:600;line-height:1.1;color:{ORANGE if i != 9 else BLUE}">{big}</p>\n<p class="sm" style="color:{INK}">{unit}</p>\n<p class="sm">{d}</p>\n</div>\n'
    section("healthy", s, notes=t("Healthy here means more than enough water. The first number comes from the model: days a year on which groundwater does not feed the small streams, streams of the first and second order, 23,140 km. The second is measured: 185 of 413 monitored river sites in 2024 and 2025. The third counts mapped barriers only, under half of all. The fourth is a calculation with the soil loss equation, range 4 to 14 tonnes. The fifth is the official assessment, 33 of 279 water bodies.",
                                  "Zdraví tu znamená víc než dost vody. První číslo je z modelu: dny v roce, kdy malé toky (1. a 2. řád podle Strahlera, 23 140 km) nenapájí podzemní voda. Druhé je měřené: 185 ze 413 sledovaných profilů v letech 2024 a 2025. Třetí počítá jen zmapované překážky, méně než polovinu všech. Čtvrté je výpočet podle rovnice ztráty půdy, rozpětí 4 až 14 tun. Páté je úřední hodnocení, 33 z 279 vodních útvarů."),
            source=t("Water: model. Purity: measured, Povodí Moravy 2024–25. Room: mapped barriers. Soil: calculated. Life: official assessment, 2024.",
                     "Voda: model. Čistota: měření Povodí Moravy 2024–25. Prostor: mapované překážky. Půda: výpočet. Život: úřední hodnocení 2024."))


def answer():
    tp, soil = nutr.tp_expected, 8.858
    s = header(S1, t("Four signs improve, but the drying is only slowed", "Čtyři znaky se zlepší, vysychání se jen zpomalí"))
    rows = [(t("Water", "Voda"), t("Let rain soak in on fields and in woods; let ponds and winter water feed streams in summer.", "Nechat déšť vsáknout na polích a v lesích; v létě dotovat toky z rybníků a ze zimní vody."),
             f"{n(ALIVE)} → {n(ALIVEP + ponds.alive_km['central'])}{NB}km", t("small streams that stay alive", "malých toků zůstává živých")),
            (t("Purity", "Čistota"), t("Take phosphorus out of the sewage of places under 20,000 people and keep soil out of the water.", "Srážet fosfor ve splaškách obcí do 20 000 obyvatel a nepouštět půdu do vody."),
             f"{n(tp[('today', 'central')])} → {pct(tp[('plan', 'central')])}", t("of the area is over the phosphorus limit", "plochy je nad limitem fosforu")),
            (t("Room", "Prostor"), t(f"Make eleven weirs passable, reshape {n(2300)} km of streams, open {n(PIPES['chosen_km'])} km of piped ones.", f"Zprůchodnit jedenáct jezů, přírodě přiblížit {n(2300)} km toků, otevřít {n(PIPES['chosen_km'])} km zatrubněných."),
             f"{KM_DANUBE} → {KM_DANUBE + KM_WEIRS}{NB}km", t("of river joined to the Danube", "řek spojených s Dunajem")),
            (t("Soil", "Půda"), t("Soil care on every field that loses more than 9 tonnes a hectare, grassed banks on the steepest.", "Péče na každém poli, které ztrácí přes 9 tun z hektaru, na nejprudších travnaté meze."),
             f"{n(soil, 1)} → {n(soil * signs['soil_left_central'], 1)}{NB}t", t("lost from a hectare a year", "ročně ubude z hektaru")),
            (t("Life", "Život"), t("Plant trees on bare banks. The rest follows from the four signs above, years later.", "Osázet holé břehy stromy. Zbytek přijde s prvními čtyřmi znaky, o roky později."),
             pct(12), t("of water bodies in good state today; no forecast", "útvarů je dnes v dobrém stavu; bez předpovědi"))]
    for i, (name, do, big, unit) in enumerate(rows):
        y = 276 + i * 108
        s += box(128, y - 8, 1664, 2, RULE, 0, "0") if i else ""
        s += text(128, y + 14, 200, name, "", f"font-size:34px;font-weight:600;color:{INK}", i=i + 1) + text(330, y + 8, 800, do, "", "font-size:28px", i=i + 1)
        s += text(1190, y, 604, big, "num b", f"font-size:46px;color:{BLUE if i < 4 else MUTED}", i=i + 1) + text(1190, y + 54, 604, unit, "", "font-size:26px", i=i + 1)
    s += text(128, 838, 1664, t(f"Cost: {n(YLO / 1000, 1)} to {n(YHI / 1000, 1)} billion crowns a year. The drying is not undone: {n(NOW)} dry days become {n(P['health']['dry'])}, against 72 in the 1960s.", f"Cena: {n(YLO / 1000, 1)} až {n(YHI / 1000, 1)} miliardy korun ročně. Vysychání plán nezvrátí: ze {n(NOW)} suchých dní zbude {n(P['health']['dry'])}, v 60. letech bylo 72."), "", f"font-size:28px;font-weight:600;color:{INK}", i=6)
    section("answer", s, notes=t(f"This is the whole talk on one slide; the rest gives the reasons, the doubts and the places. The numbers are for the climate of 2011 to 2025 and for the usual effect of each measure. With weak effects {n(EFFL['alive'] + ponds.alive_km['low'])} km of streams stay alive, with strong ones {n(EFFH['alive'] + ponds.alive_km['high'])}. On up to {n(FKM)} km, mostly in the hills of the east, at least nine tenths of the loss since the 1960s can be undone, but only if the small pools soak fast; with pools as slow as common ponds the same plan returns about {n(SK5, -1)} km. The yearly cost lies between {n(YLO / 1000, 1)} and {n(YHI / 1000, 1)} billion crowns; the sum of usual prices is near the lower end. Living streams, phosphorus and soil come from models, the joined rivers from maps, laser survey and photos, the state of water bodies from the official assessment.",
                                 f"Tohle je celý výklad na jednom snímku; zbytek ukazuje důvody, pochybnosti a místa. Čísla platí pro klima let 2011 až 2025 a pro obvyklý účinek každého opatření. Při slabých účincích zůstane živých {n(EFFL['alive'] + ponds.alive_km['low'])} km toků, při silných {n(EFFH['alive'] + ponds.alive_km['high'])}. Až na {n(FKM)} km, hlavně v kopcích na východě, lze napravit aspoň devět desetin ztráty od 60. let, ale jen když tůně rychle vsakují; s tůněmi pomalými jako běžné rybníčky vrátí stejný plán asi {n(SK5, -1)} km. Roční náklady leží mezi {n(YLO / 1000, 1)} a {n(YHI / 1000, 1)} miliardy korun; součet obvyklých cen je blízko dolního okraje. Živé toky, fosfor a půda jsou z modelů, spojené řeky z map, laserového měření a snímků, stav vodních útvarů z úředního hodnocení."),
            source=t(f"Model, climate of 2011–2025; about {n(PIPES['small_alive_today_km'], -1)} km of the living streams run in pipes; official assessment 2024; prices 2024", f"Model, klima let 2011–2025; asi {n(PIPES['small_alive_today_km'], -1)} km živých toků vede potrubím; úřední hodnocení 2024; ceny 2024"))


def status():
    s = header(S1, t("One water body in eight is in good ecological state", "Dobrý ekologický stav má jeden vodní útvar z osmi"))
    s += picture("status", t("Map of the official ecological state 2024", "Mapa úředního ekologického stavu 2024"), 128, 262, 930)
    s += legend(128, 270, [(BLUE, t("good (33)", "dobrý (33)")), ("#F3D7B4", t("moderate (150)", "střední (150)")), ("#E2934A", t("poor (78)", "poškozený (78)")), ("#A6430F", t("bad (18)", "zničený (18)"))], True, 330, 8)
    x = 1130
    for i, (big, d) in enumerate([("14", t("of 279 bodies are good in both ecology and chemistry", "z 279 útvarů je v dobrém ekologickém i chemickém stavu")),
                                  ("218", t("fail because of phosphorus, the most frequent reason", "nevyhovuje kvůli fosforu, nejčastější příčina")),
                                  (pct(83), t("of bodies get a lower goal in the draft plan for 2027–2033", "útvarů dostává v návrhu plánu 2027–2033 méně přísný cíl"))]):
        y = 300 + i * 190
        s += text(x, y, 300, big, "num" + (" o" if i == 2 else ""), "font-size:96px", i=i + 1) + text(x + 290, y + 12, 370, d, "", "font-size:28px", i=i + 1)
    section("status", s, notes=t("The official assessment for the draft of the fourth river basin plan. Grey areas lie abroad. The good ones are mostly headwaters of the Morava, the Desná and the Vsetínská Bečva. The draft does not expect any body to change class by 2027, and for 231 of 279 bodies it gives up the goal of a good state for at least one element, most often phosphorus, as technically not feasible. It is open for comments until 28 February 2027.",
                                 "Úřední hodnocení pro návrh čtvrtého plánu povodí. Šedé plochy leží v zahraničí. Dobré jsou hlavně pramenné oblasti Moravy, Desné a Vsetínské Bečvy. Návrh nečeká, že by do roku 2027 některý útvar změnil třídu, a u 231 z 279 útvarů ustupuje od dobrého stavu aspoň v jednom ukazateli, nejčastěji u fosforu, a odůvodňuje to technickou neproveditelností. Připomínky lze podat do 28. února 2027."),
            source=t("Draft river basin plans 2027–2033 for the Morava and the Dyje, monitoring to 2024", "Návrhy plánů dílčích povodí Moravy a Dyje 2027–2033, monitoring do roku 2024"))


def repairs():
    k3 = int((bodies.problems >= 3).sum())
    s = header(S1, t(f"{k3} of 279 water bodies need at least three repairs", f"{k3} z 279 vodních útvarů potřebuje aspoň trojí nápravu"))
    names = dict(nutrients=t("Too much phosphorus, nitrogen, or too little oxygen", "Moc fosforu nebo dusíku, málo kyslíku"), shape=t("Barriers, straightened or altered channel", "Překážky, napřímené nebo upravené koryto"),
                 poisons=t("Metals, soot compounds, industrial chemicals", "Kovy, látky ze sazí, průmyslové chemikálie"), water=t("Small streams dry 30 or more days longer", "Malé toky suché o 30 a více dní déle"), heat=t("Water too warm", "Příliš teplá voda"))
    s += text(128, 300, 900, t("Water bodies that need each repair, of 279", "Kolik útvarů z 279 nápravu potřebuje"), "tag", f"color:{INK}")
    for i, (k, v) in enumerate(needs.bodies.sort_values(ascending=False).items()):
        y = 360 + i * 104
        s += lab(128, y, names[k], w=900, color=INK)
        s += box(128, y + 22, 820 * v / 279, 34, BLUE if k in ("water", "nutrients", "shape", "heat") else GREY, i, "0 4px 4px 0")
        s += lab(128 + 820 * v / 279 + 14, y + 39, str(int(v)), color=INK, style="font-weight:600;")
    c = bodies.problems.value_counts().reindex(range(6)).fillna(0)
    X0, Y0, h = 1160, 830, 380
    s += text(X0, 300, 640, t("Number of repairs a water body needs", "Kolik náprav útvar potřebuje"), "tag", f"color:{INK}")
    for i, v in c.items():
        x = X0 + i * 104
        hh = h * v / c.max()
        s += box(x, Y0 - hh, 84, hh, ORANGE if i >= 3 else ORANGE_L, i, "4px 4px 0 0") + lab(x + 42, Y0 - hh - 22, str(int(v)), align="center", color=INK, style="font-weight:600;") + lab(x + 42, Y0 + 26, str(i), align="center")
    s += svg(X0 - 10, Y0, 640, 4, f'<line x1="0" y1="1" x2="624" y2="1" stroke="{MUTED}" stroke-width="2"/>', t("axis", "osa"))
    section("repairs", s, notes=t("This is why single programmes disappoint. Four of the five repairs come from the official assessment. The fifth, water, is from the model: small streams of the body are without groundwater flow at least 30 days a year longer than in the 1960s. The grey bar, poisons, is mostly soot compounds that arrive through the air, and metals. The plan in this talk does not solve them.",
                                  "Proto programy zaměřené na jednu věc nestačí. Čtyři z pěti náprav vycházejí z úředního hodnocení. Pátá, voda, je z modelu: malé toky útvaru jsou bez podzemní vody aspoň o 30 dní v roce déle než v 60. letech. Šedý pruh, nebezpečné látky, jsou hlavně látky ze sazí, které přináší vzduch, a kovy. Ty plán v této prezentaci neřeší."),
            source=t("Official assessment 2024; water: model against 1961–1970", "Úřední hodnocení 2024; voda: model proti letům 1961–1970"))


# ------------------------------------------------------------------ 2 the check-up
def lost():
    s = header(S2, t(f"Modelled small streams dry {n(NOW - DAY60)} days longer than in the 1960s", f"V modelu jsou malé toky suché o {n(NOW - DAY60)} dní déle než v 60. letech"))
    s += picture("lost", t("Map of extra dry days by catchment", "Mapa přibylých suchých dní podle povodí"), 128, 262, 930)
    s += text(128, 262, 330, t("More dry days a year than in 1961–1970", "O kolik suchých dní v roce víc než v letech 1961–1970"), "tag", f"color:{INK};font-size:24px")
    s += legend(128, t(336, 368), [("#DCE6EA", t("under 5", "do 5")), ("#F6DEC1", "5–25"), ("#EDB27A", "25–50"), ("#D9782F", "50–75"), ("#9C3F0E", t("over 75", "nad 75"))], True, 200, 6)
    x, y0 = 1130, 330
    s += text(x, y0 - 40, 660, t("Days a year without water from the ground", "Dny v roce bez základního odtoku (vody z podzemí)"), "tag", f"color:{INK}")
    for i, (k, v, c) in enumerate([("1961–1970", DAY60, BLUE), ("1961–1990", DAY90, BLUE_L), ("2011–2025", NOW, ORANGE)]):
        y = y0 + 40 + i * 92
        s += lab(x, y, k, color=INK) + box(x, y + 20, 520 * v / 120, 34, c, i, "0 4px 4px 0") + lab(x + 520 * v / 120 + 14, y + 37, n(v), color=INK, style="font-weight:600;")
    s += text(x, 690, 640, t("138 monitored streams could not be sampled between 2013 and 2023, because they were dry.", "Na 138 sledovaných tocích nešlo v letech 2013 až 2023 odebrat vzorek, protože byly vyschlé."), i=4)
    section("lost", s, notes=t("Small streams are those of the first and second order, 23,140 km of 32,500. A day counts as dry when groundwater does not feed the stream; short pulses after rain do not count. The middle, the south and the west have lost most. The 138 streams are a measured fact from the river authority's monitoring. The wells of each time are taken out of the streams too.",
                               "Malé toky jsou toky 1. a 2. řádu podle Strahlera, 23 140 km z 32 500. Den je suchý, když tok nenapájí podzemní voda; krátké vlny po dešti se nepočítají. Nejvíc ztratil střed, jih a západ. Údaj o 138 tocích je měřený fakt z monitoringu správce povodí. Od průtoku jsou odečteny i tehdejší odběry ze studní."),
            source=t("Model. Dry sites: EKOSVÝST 2026", "Model. Vyschlé profily: EKOSVÝST 2026"))


def alive():
    s = header(S2, t(f"In the model at least {n(3000)} km of living streams are gone", f"V modelu ubylo aspoň {n(3000)} km živých toků"),
               t("A stream keeps most of its life when it dries for no more than about a month a year.", "Tok si uchová většinu života, když vysychá nejvýš asi měsíc v roce."))
    X, y0 = 128, 780
    s += text(X, 360, 760, t("Kinds of small water animals left in a stream", "Druhy drobných vodních živočichů, které v toku zbyly"), "tag", f"color:{INK}")
    for i, (k, v, c) in enumerate([(t("never dry", "nevysychá"), 100, BLUE), (t("30–90 days", "30–90 dní"), 66, ORANGE_L), (t("over 90 days", "nad 90 dní"), 50, ORANGE)]):
        h = 320 * v / 100
        s += box(X + i * 230, y0 - h, 170, h, c, i, "4px 4px 0 0") + lab(X + i * 230 + 85, y0 - h - 24, pct(v), align="center", color=INK, style="font-weight:600;") + lab(X + i * 230 + 85, y0 + 28, k, align="center")
    s += svg(X - 10, y0, 660, 4, f'<line x1="0" y1="1" x2="650" y2="1" stroke="{MUTED}" stroke-width="2"/>', t("axis", "osa"))
    x = 1010
    s += text(x, 360, 780, t("Living small streams, dry at most 30 days a year", "Živé malé toky, suché nejvýš 30 dní v roce"), "tag", f"color:{INK}")
    for i, (k, v, c) in enumerate([("1961–1970", ALIVE60, BLUE), ("2011–2025", ALIVE, ORANGE)]):
        y = 420 + i * 110
        s += lab(x, y + 14, k, color=INK) + box(x, y + 36, 600 * v / 12000, 40, c, i, "0 4px 4px 0") + lab(x + 600 * v / 12000 + 14, y + 56, n(v) + NB + "km", color=INK, style="font-weight:600;")
    s += text(x, 690, 760, t(f"So the plan has two aims: bring streams back to the 1960s where that can be done, and elsewhere keep as many as possible alive.", "Plán má proto dva cíle: kde to jde, vrátit toky do stavu 60. let, a jinde udržet živých co nejvíc toků."), i=4)
    section("alive", s, notes=t("The bars on the left are our reading of published studies of streams that dry: about a third of the kinds is missing at 30 to 90 dry days a year, about half above 90. They come from other parts of Europe and the numbers scatter widely. The limit of 30 days is a choice; with 50 days the picture is the same. On the right is the model: length of small streams, order one and two, without groundwater flow on at most 30 days a year. How a stream shortens as groundwater falls is taken from studies elsewhere, not measured here. Under six such rules the loss since the 1960s is 3,000 to 5,100 km, so every rule shows a loss and its length stays open. No one has measured it. The studies also count days without water, the model days without water from the ground.",
                                "Sloupce vlevo jsou naše shrnutí studií vysychajících toků: při 30 až 90 suchých dnech v roce chybí asi třetina druhů, nad 90 asi polovina. Studie jsou z jiných částí Evropy a výsledky se dost liší. Mez 30 dní je volba; s 50 dny vychází obraz stejně. Vpravo je model: délka malých toků 1. a 2. řádu, které jsou bez podzemní vody nejvýš 30 dní v roce. Jak se tok zkracuje, když podzemní voda klesá, víme ze studií odjinud, tady to nikdo nezměřil. Při šesti takových pravidlech je ztráta od 60. let 3 000 až 5 100 km: ztrátu ukazuje každé pravidlo, její délka zůstává otevřená. Nikdo ji nezměřil. Studie navíc počítají dny bez vody, model dny bez podzemní vody."),
            source=t("Animals: Soria et al. 2017, Crabot et al. 2021, own sums. Streams: model", "Živočichové: Soria a kol. 2017, Crabot a kol. 2021, vlastní výpočet. Toky: model"))


def measured():
    k, d = js("low_days"), pd.read_csv(R + "low_days.csv")
    v = d[(d.base == "1961-1990") & ~(d.dams > 0.1)].days_now.sort_values().values
    s = header(S2, t(f"The ten lowest days of a year have become {n(k['median'])}", f"Nízké průtoky trvají {n(k['median'])} dní v roce místo deseti"),
               t("Measured in rivers and streams without large dams, no model needed.", "Změřeno na řekách a potocích bez velkých přehrad, bez modelu."))
    X, Y, W, top, step, r_ = 128, 350, 1060, 110.0, 5.0, 13
    fx = lambda q: W * q / top  # noqa: E731
    H_ = 420
    dots, seen = "", {}
    for q in v:
        b = int(min(q, top - 1) // step)
        seen[b] = seen.get(b, 0) + 1
        dots += f'<circle cx="{fx((b + .5) * step):.0f}" cy="{H_ - 6 - r_ - (seen[b] - 1) * (2 * r_ + 5):.0f}" r="{r_}" fill="{ORANGE if q > 20 else ORANGE_L}"/>'
    dots += f'<line x1="0" y1="{H_}" x2="{W}" y2="{H_}" stroke="{MUTED}" stroke-width="2"/><line x1="{fx(10.25):.0f}" y1="0" x2="{fx(10.25):.0f}" y2="{H_}" stroke="{BLUE}" stroke-width="4"/>'
    s += text(X, 318, 1060, t("Each dot is a gauge: days a year below its old low-water mark, 2011–2025", "Tečka = vodoměrná stanice: dny v roce pod jejím dřívějším nízkým průtokem, 2011–2025"), "tag", f"color:{INK}")
    s += svg(X, Y + 20, W + 4, H_ + 4, dots, t(f"Dot plot of {len(v)} gauges by days a year below the old low flow", f"Tečkový graf {len(v)} vodoměrných stanic podle počtu dnů pod dřívějším nízkým průtokem"))
    s += lab(X + fx(10.25) + 12, Y + 36, t("1961–1990: 10 days", "1961–1990: 10 dní"), color=BLUE, style="font-weight:600;")
    for q in (0, 20, 40, 60, 80, 100):
        s += lab(X + fx(q), Y + H_ + 48, n(q), align="center")
    x = 1280
    s += text(x, 340, 510, f"{n(k['doubled'])} {t('of', 'ze')} {n(k['gauges'])}", "num o", "font-size:80px", i=3)
    s += text(x, 440, 510, t("gauges have at least twice as many low days as in 1961–1990.", "stanic má proti letům 1961–1990 aspoň dvakrát víc dnů s nízkým průtokem."), i=3)
    s += text(x, 600, 510, "12 → 16", "num o", "font-size:80px", i=4)
    s += text(x, 700, 510, t("gauges ran dry at least once, now in half as many years.", "stanic, kde tok aspoň jednou vyschl, teď za poloviční dobu."), i=4)
    section("measured", s, notes=t("For every gauge we took the flow that was undercut on ten days a year in 1961 to 1990 and counted how often the river ran below it in 2011 to 2025. The median is 37 days, half of the gauges lie between 27 and 50. Only one gauge has fewer low days than before. These are 75 gauges with at least 20 whole years before and 10 now, and with little storage above them. Below large dams the picture is milder, 20 days, because dams add water in dry times. At 12 gauges the flow fell to a litre per second or less at least once in the old period, at 16 in the new one, though the new one is half as long; such days became three times as frequent.",
                                  "U každé vodoměrné stanice jsme vzali průtok, pod který řeka v letech 1961 až 1990 klesala deset dní v roce, a spočítali, jak často pod něj klesala v letech 2011 až 2025. Medián je 37 dní, polovina stanic leží mezi 27 a 50. Jen jedna stanice má dnů s nízkým průtokem méně než dřív. Jde o 75 stanic s nejméně 20 celými roky dřív a 10 nyní a s malým objemem nádrží nad sebou. Pod velkými přehradami je obraz mírnější, 20 dní, protože přehrady za sucha nadlepšují průtoky. Na litr za sekundu nebo méně klesl průtok aspoň jednou v dřívějším období na 12 stanicích, v novém na 16, i když je nové období poloviční; takových dnů je třikrát víc."),
            source=t("ČHMÚ open data, daily flow; own count", "Otevřená data ČHMÚ, denní průtoky; vlastní výpočet"))


def checked():
    k = json.load(open(H + "drying/test.json"))
    sm = json.load(open(H + "drying/statemap_test.json"))
    q = [int(k[f"quarter{i}"]) for i in (1, 2, 3, 4)]
    tot = sum(q)
    s = header(S2, t("The model finds dry regions better than single streams", "Model pozná suché oblasti líp než jednotlivé toky"))
    y0 = 700

    def bars(X, step, wd, v, f, head, ends, level, level_txt, left):
        z = text(X, 270, 790, head, "tag", f"color:{INK}")
        for i, a in enumerate(v):
            z += box(X + i * step, y0 - f * a, wd, f * a, ORANGE if i == len(v) - 1 else ORANGE_L, i + left, "4px 4px 0 0")
            z += lab(X + i * step + wd / 2, y0 - 28, pct(a), align="center", color="#fff" if i == len(v) - 1 else INK, style="font-weight:600;") + lab(X + i * step + wd / 2, y0 + 28, ends[i], align="center", w=step + 30)
        W = step * (len(v) - 1) + wd
        return z + svg(X - 10, y0 - level * f - 2, W + 20, 4, f'<line x1="0" y1="2" x2="{W + 20}" y2="2" stroke="{INK}" stroke-width="3" stroke-dasharray="10 8"/>', level_txt) + lab(X, y0 - level * f - 24, level_txt, color=INK)
    s += bars(128, 200, 160, [100 * v / tot for v in q], 6.8, t(f"{tot} places where a stream was seen dry in 2000–2023, by how dry the model has the small streams around", f"{tot} míst, kde tok v letech 2000–2023 vyschl, podle toho, jak suché jsou malé toky okolo v modelu"),
              [t("wettest quarter", "nejvlhčí čtvrtina"), "", "", t("driest quarter", "nejsušší čtvrtina")], 25, t("by chance 25 %", "náhodou 25 %"), 0)
    s += bars(1010, 158, 130, [100 * sm[f"intermittent_share_{c}_days"] for c in ("0_30", "30_60", "60_120", "120_200", "200_366")], 13, t(f"Share of small streams that the state map draws as intermittent, by dry days a year in the model, {n(round(sm['km'], -3))} km", f"Podíl malých toků, které státní mapa kreslí jako občasné, podle suchých dní v roce v modelu, {n(round(sm['km'], -3))} km"),
              [t("0–30 days", "0–30 dní"), "30–60", "60–120", "120–200", t("over 200", "nad 200")], 100 * sm["intermittent_share"], t("all together 13 %", "celkem 13 %"), 3)
    for X, w, big, d in ((128, 150, "6" + NB + "%", t("of the dry places on streams with catchments over 3 km² are dry in the model too. There the real loss is larger than we say.", "suchých míst na tocích s povodím nad 3 km² vysychá i v modelu. Tam je skutečná ztráta větší, než uvádíme.")),
                         (1010, 120, "48", t("times in 100 the model picks the right one of two small streams, one of them seen dry. A coin gives 50.", "krát ze 100 pozná model, který ze dvou malých toků opravdu vyschl. Hod mincí dá 50."))):
        s += text(X, 806, w, big, "num o", "font-size:60px", i=9) + text(X + w, 812, 782 - w, d, "", "font-size:27px", i=9)
    section("checked", s, notes=t("A project of the Water Research Institute and Masaryk University drew a map of 546 Czech places where a stream stopped flowing at least once between 2000 and 2023. We read the points off that picture, with an error of about half a kilometre, and found 150 in the basin, 140 of them in catchments we can rank. If the model knew nothing, each quarter of the small streams would hold 25 per cent. Put as one number, the model picks the drier of two catchments correctly in 66 of 100 pairs. The 20 water bodies known to dry again and again have 143 dry days in the model, the others 124. For small streams there are two tests, and they disagree. The state map marks 13 per cent of 17,000 kilometres of small streams as intermittent. The model never saw that mark, and puts 70 of 100 pairs in the right order, where the size of the stream alone gives 56. The chart shows the same thing: of the streams with under 60 dry days in the model the map draws 5 per cent as intermittent, of those with over 200 days 25. Inside one catchment, though, the model knows no more than the size of the stream. On the 44 places seen dry on small streams it does no better than chance: 48 of 100 pairs, but that is a small sample with points off by half a kilometre. So the model is a fair guide to catchments and a weak one to a single stream; that is one more reason for the loggers at the end of this talk. The places are not a random sample: people look where they expect dry beds. On larger streams the model fails: 102 of the places lie on streams with 3 to 300 square kilometres of catchment and the model lets only 6 of them dry. Compared with streams of the same size it does hardly better than chance there, 55 right in 100 pairs. What those places share: they lie lower, among more fields, and have fewer trees on the banks. With height, soil and fields held equal, more trees still go with fewer dry places. That is a link, not a proof.",
                                 "Projekt Výzkumného ústavu vodohospodářského a Masarykovy univerzity nakreslil mapu 546 českých míst, kde tok mezi lety 2000 a 2023 aspoň jednou přestal téct. Body jsme odečetli z obrázku s chybou asi půl kilometru a 150 z nich leží v povodí, 140 v dílčích povodích, která umíme seřadit. Kdyby model nevěděl nic, připadlo by na každou čtvrtinu malých toků 25 procent. Jedním číslem: ze dvou povodí pozná to sušší správně v 66 případech ze 100. Dvacet útvarů, o nichž se ví, že vysychají opakovaně, má v modelu 143 suchých dní, ostatní 124. Pro malé toky máme dvě zkoušky a ty se neshodují. Státní mapa značí jako občasných 13 procent ze 17 000 km malých toků. Model tu značku nikdy neviděl a správně seřadí 70 dvojic ze 100, samotná velikost toku jen 56. Totéž ukazuje graf: z toků, které mají v modelu méně než 60 suchých dní, kreslí mapa jako občasných 5 procent, z toků s více než 200 dny 25. Uvnitř jednoho povodí ale model neví víc než velikost toku. Na 44 místech, kde malý tok opravdu vyschl, není lepší než náhoda: 48 dvojic ze 100. Je to však malý vzorek a body mají chybu půl kilometru. Pro povodí je tedy model slušné vodítko, pro jednotlivý tok slabé; i proto jsou na konci navržena čidla. Místa nejsou náhodný vzorek: lidé hledají tam, kde sucho čekají. Na větších tocích model selhává: 102 míst leží na tocích s povodím 3 až 300 km² a model nechá vyschnout jen 6 z nich. Mezi stejně velkými toky tam rozlišuje sotva líp než náhoda, 55 dvojic ze 100. Co mají ta místa společného: leží níž, mezi více poli a mají na březích méně stromů. I při stejné výšce, půdě a podílu polí platí, že kde je víc stromů, tam je suchých míst méně. Je to souvislost, ne důkaz."),
            source=t("Places: map in the EKOSVÝST report (VÚV, Masaryk University, 2026); state map: ZABAGED; model", "Místa: mapa ve zprávě EKOSVÝST (VÚV, Masarykova univerzita, 2026); státní mapa: ZABAGED; model"))


def cause():
    c_ = pd.read_csv(R + "cause.csv").set_index("case").dry
    a = [c_["today"], c_["rain of the 1960s"], c_["evaporation of the 1960s"], c_["rain and evaporation of the 1960s"], c_["1961-1970 as it was"]]
    s = header(S2, t("The model says the climate took most of the water", "Vodu podle modelu vzalo hlavně klima"),
               t("Today's fields, forests, towns and water use, run with the weather of the 1960s, give almost the same streams as the 1960s.", "Dnešní pole, lesy, města i odběry s počasím 60. let dávají skoro stejné toky jako 60. léta."))
    rows = [(t("Today", "Dnes"), a[0], ORANGE), (t("Today's land with the rain of the 1960s", "Dnešní krajina se srážkami 60. let"), a[1], GREY), (t("Today's land with the evaporation of the 1960s", "Dnešní krajina s výparem 60. let"), a[2], GREY),
            (t("Today's land with both", "Dnešní krajina s obojím"), a[3], BLUE_L), (t("The 1960s as they were", "Skutečný stav 60. let"), a[4], BLUE)]
    s += text(128, 400, 900, t("Dry days a year in small streams", "Suché dny v roce na malých tocích"), "tag", f"color:{INK}")
    for i, (k, v, c) in enumerate(rows):
        y = 470 + i * 80
        s += lab(128, y + 17, k, w=600, color=INK) + box(700, y, 540 * v / 120, 36, c, i, "0 4px 4px 0") + lab(700 + 540 * v / 120 + 14, y + 18, n(v), color=INK, style="font-weight:600;")
    s += text(1390, 440, 402, t(f"{n(a[0] - a[3])} of {n(a[0] - a[4])}", f"{n(a[0] - a[3])} ze {n(a[0] - a[4])}"), "num", "font-size:80px", i=5) + text(1390, 536, 402, t("of the lost days come from less rain and more evaporation", "přibylých dnů způsobilo méně deště a víc výparu"), "", "font-size:28px", i=5)
    s += text(1390, 680, 402, n(a[0] - c_["today, no wells"]) + NB + t("days", "dní"), "num o", "font-size:80px", i=6) + text(1390, 776, 402, t(f"a year come from pumping, {n(c_['rain and evaporation of the 1960s, wells of the 1960s'] - c_['rain and evaporation of the 1960s, no wells'])} in the 1960s", f"v roce způsobuje čerpání, v 60. letech {n(c_['rain and evaporation of the 1960s, wells of the 1960s'] - c_['rain and evaporation of the 1960s, no wells'])}"), "", "font-size:28px", i=6)
    section("cause", s, notes=t("This matters for the plan. If old damage to the land were the cause, repairing the land would bring everything back. The model says otherwise: a drier and warmer climate explains nearly the whole loss of water. The land is still the only thing we can change, so it has to make up for the climate, and that sets a limit to what is possible. For purity, river shape and soil it is the other way round: there people are the cause. Three things are left out and make the share of the land look smaller than it is: soil packed by heavy machines, headwater channels that were straightened after the 1960s, and about 161,000 hectares of drains laid later, which the run for the 1960s already has.",
                                "Pro plán je to důležité. Kdyby byly příčinou staré škody v krajině, jejich náprava by vrátila všechno. Model říká něco jiného: skoro celou ztrátu vody vysvětluje sušší a teplejší klima. Změnit ale můžeme jen krajinu, takže musí vyrovnat působení klimatu, a to klade možnostem meze. U čistoty, tvaru řek a půdy je to naopak: tam je příčinou člověk. Tři věci chybějí a podíl krajiny kvůli nim vypadá menší, než je: půda utužená těžkými stroji, pramenné toky napřímené po 60. letech a asi 161 000 hektarů později položených drenáží, které má i běh pro 60. léta."),
            source=t("Model: land and water use of 2011–2025, weather of 1961–1970", "Model: krajina a užívání vody 2011–2025, počasí 1961–1970"))


def purity():
    q = pd.read_csv(H + "quality/sources_basin.csv").set_index("source")
    sw = pd.read_csv(R + "sewage_share.csv")
    half = float(sw[(sw.flow == "355 days") & (sw.share == 0.5)].area_pct.iloc[0])
    s = header(S2, t("People and fields bring phosphorus, fields the nitrogen", "Fosfor přichází od lidí a z polí, dusík z polí"))
    groups = [(t("sewage works", "čistírny"), [0], ORANGE), (t("homes without sewer", "domy bez kanalizace"), [1], ORANGE_L), (t("mud in floods", "splaveniny při povodních"), [5], "#7A5A3A"),
              (t("arable land", "orná půda"), [2], BLUE), (t("grass and forest", "louky a lesy"), [3, 4], BLUE_L)]
    for j, (el, col, tot) in enumerate([(t("Phosphorus", "Fosfor"), "p_share", 620), (t("Nitrogen", "Dusík"), "n_share", 10500)]):
        y = 350 + j * 170
        s += lab(128, y, f"{el}, {n(tot)} t {t('a year', 'za rok')}", w=700, color=INK, style="font-weight:600;")
        x = 128
        for i, (k, idx, c) in enumerate(groups):
            v = float(q[col].iloc[idx].sum())
            w = 1664 * v
            if w < 4:
                continue
            s += box(x, y + 28, w - 3, 64, c, i)
            if v >= 0.05:
                s += lab(x + w / 2, y + 60, pct(100 * v), align="center", color="#FFFFFF" if c in (ORANGE, BLUE, "#7A5A3A") else INK, style="font-weight:600;")
            x += w
    s += legend(128, 680, [(c, k) for k, _, c in groups], False, 1664, 44)
    for i, (big, d) in enumerate([(pct(45), t("of 413 river sites are over the phosphorus limit. In the dry years 2018–2019 it was 58 %.", "ze 413 říčních profilů je nad limitem fosforu. V suchých letech 2018–2019 to bylo 58" + NB + "%.")),
                                  (pct(half), t("of the basin has streams that are at least half treated sewage in the driest ten days", "povodí má toky, v nichž v deseti nejsušších dnech tvoří aspoň polovinu průtoku vyčištěná odpadní voda"))]):
        x = 128 + i * 850
        s += text(x, 770, 230, big, "num o", "font-size:88px", i=i + 3) + text(x + 230, 776, 560, d, "", "font-size:28px", i=i + 3)
    section("purity", s, notes=t("In the water of an ordinary day people are behind about half of the phosphorus; the mud counts in floods. Phosphorus let out by sewage works halved between 2002 and 2008 and has not moved since. Dry years are worse, because the same load meets less water. The shares are our estimate; the uncertain part is the mud, 70 to 364 tonnes a year. Sewage share: 110 litres a day per person against the modelled flow exceeded on 355 days a year.",
                                 "Za běžných průtoků mají lidé na svědomí asi polovinu fosforu ve vodě; splaveniny mají význam hlavně za povodní. Fosfor vypouštěný z čistíren klesl v letech 2002 až 2008 na polovinu a od té doby stojí. Suché roky jsou horší, protože stejné množství fosforu se ředí v menším množství vody. Podíly jsou náš odhad; nejistá je hlavně část splavenin, 70 až 364 tun ročně. Podíl splašků: 110 litrů na osobu a den proti modelovanému průtoku Q355."),
            source=t("Reported discharges 2025, 253 monitored streams 2019–2025, own calculation. Limit: 0.15 mg/l, yearly mean", "Hlášené vypouštění 2025, 253 sledovaných toků 2019–2025, vlastní výpočet. Limit: 0,15 mg/l, roční průměr"))


def shape():
    s = header(S2, t("Rivers have lost their bends, banks and flood plains", "Řeky přišly o meandry, břehové porosty i nivy"))
    rows = [(t("Streams straightened, lowland plains", "Napřímené toky v rovinách"), 69, BLUE), (t("Streams straightened, whole basin", "Napřímené toky v celém povodí"), 39, BLUE), (t("Flood plain cut off by dikes", "Niva odříznutá hrázemi"), 30, BLUE),
            (t("Streams without a tree on either bank", "Toky bez stromu na obou březích"), 100 * 5839 / 26345, BLUE), (t("Marsh left, share of the area", "Zbylé mokřady, podíl plochy"), 0.1, ORANGE)]
    for i, (k, v, c) in enumerate(rows):
        y = 320 + i * 92
        s += lab(128, y + 18, k, w=560, color=INK) + box(700, y, 1000 * v / 100, 38, c, i, "0 4px 4px 0") + lab(700 + 10 * v + 14, y + 19, pct(v, 1 if v < 1 else 0), color=INK, style="font-weight:600;")
    for i, (big, d) in enumerate([(n(5164), t(f"barriers on the map, {n(3771)} of them pond dams; under half of all there are", f"překážek na mapě, z toho {n(3771)} hrází rybníků; méně než polovina skutečného počtu")),
                                  (n(KM_DANUBE) + NB + "km", t("of river are still joined to the Danube for fish", "řek má ještě pro ryby volné spojení s Dunajem"))]):
        x = 128 + i * 850
        s += text(x, 800, 330, big, "num", "font-size:80px", i=i + 4) + text(x + 330, 806, 460, d, "", "font-size:28px", i=i + 4)
    section("shape", s, notes=t("All from maps: 10,265 km of streams are straightened, 297 of 976 square kilometres of flood plain lie behind dikes, and 5,839 km of stream have no tree on either bank. The last number is an undercount. 535 of 1,492 ponds of the 1840s are gone. Rivers over 50 square kilometres of catchment meet a barrier every 3.8 km on average.",
                                "Vše z map: napřímeno je 10 265 km toků, za hrázemi leží 297 z 976 km² niv a 5 839 km toků nemá strom na žádném břehu. Poslední číslo je spíš podhodnocené. Z 1 492 rybníků z let kolem 1840 jich 535 zmizelo. Řeky s povodím nad 50 km² narazí v průměru každých 3,8 km na překážku."),
            source=t("Own analysis of the State map ZABAGED, lidar terrain, land cover of ESA; Czech part", "Vlastní analýza ZABAGED, výškopisu z lidaru a mapy krajinného pokryvu ESA; česká část"))


def soilheat():
    fc = pd.read_csv(H + "soils/field_curve.csv")
    cx, cy = fc.land_pct.values, fc.loss_pct.values
    s = header(S2, t("A third of the fields loses most of the soil", "Většina smyté půdy pochází z třetiny polí"))
    ax = Axis(0, 100, 0, 100, 70, 830, 500, 20)
    g = "".join(f'<line x1="70" x2="830" y1="{ax.Y(v):.0f}" y2="{ax.Y(v):.0f}" stroke="{RULE}" stroke-width="1"/>' for v in (0, 25, 50, 75, 100))
    g += f'<line x1="{ax.X(0)}" y1="{ax.Y(0)}" x2="{ax.X(100)}" y2="{ax.Y(100)}" stroke="{GREY}" stroke-width="2" stroke-dasharray="6 6"/>'
    k = np.linspace(0, len(cx) - 1, 220).astype(int)
    g += f'<path d="{path(cx[k], cy[k], ax)}" fill="none" stroke="{ORANGE}" stroke-width="5"/>'
    xh, yh = 36, 72
    g += f'<circle cx="{ax.X(xh):.0f}" cy="{ax.Y(yh):.0f}" r="10" fill="{ORANGE}" stroke="{PAPER}" stroke-width="3"/>'
    X, Y = 150, 330
    s += text(128, 288, 900, t("Share of the soil lost, against share of arable land, worst land first", "Podíl ztracené půdy proti podílu orné půdy, od nejhorší"), "tag", f"color:{INK}")
    s += svg(X, Y, 850, 520, g, t("Curve of soil loss against arable land", "Křivka ztráty půdy proti orné půdě"))
    for v in (0, 50, 100):
        s += lab(X + 60, Y + ax.Y(v), pct(v), align="right") + lab(X + ax.X(v), Y + 530, pct(v), align="center")
    s += box(X + ax.X(50), Y + ax.Y(24) - 10, 20, 20, ORANGE, 2, "10px")
    s += lab(X + ax.X(50) + 34, Y + ax.Y(24), t("Fields over the legal 9 t/ha:", "Pole nad přípustnou ztrátou 9 t/ha:"), w=400, color=INK, style="font-weight:600;")
    s += lab(X + ax.X(50) + 34, Y + ax.Y(24) + 34, t("36 % of the land, 72 % of the loss", f"36{NB}% půdy, 72{NB}% ztráty"), w=400, color=INK)
    x = 1130
    s += text(x, 300, 660, t("Heat adds to it", "K tomu teplo"), "tag o")
    s += text(x, 340, 660, "+2.4" + NB + "°C" if LANG == "en" else "+2,4" + NB + "°C", "num o", "font-size:96px", i=2)
    s += text(x, 460, 640, t("Rivers on July and August mornings, against 1961–1990. The hottest day is over the limit for life at 20 of 27 gauges.", "Řeky v červenci a srpnu ráno proti letům 1961–1990. Nejteplejší den překračuje teplotní limit pro daný typ toku na 20 z 27 stanic."), i=3)
    s += text(x, 680, 640, t("−2.6" + NB + "°C", "−2,6" + NB + "°C"), "num b", "font-size:96px", i=4)
    s += text(x, 800, 640, t("What trees on the banks took off the hottest day in 11 pairs of Finnish streams.", "O tolik snížily stromy na březích nejvyšší teplotu v 11 dvojicích finských potoků."), i=5)
    section("soilheat", s, notes=t("Left: calculated with the soil loss equation on a 25 metre grid for 98,426 field blocks. The Czech decree on erosion allows 9 tonnes per hectare a year on deep soils; 282,000 hectares of Czech fields lose more. This is good news: soil care can be aimed. Right: warming is measured at nine gauges that do not lie below dams. The effect of shade is measured in Finland, so take it as a sign of size, not as a promise. The two numbers are not the same quantity: one is a morning mean, the other a yearly maximum.",
                                   "Vlevo: výpočet podle rovnice ztráty půdy v síti 25 metrů pro 98 426 půdních bloků. Protierozní vyhláška připouští na hlubokých půdách 9 tun z hektaru za rok; víc ztrácí 282 000 hektarů českých polí. Je to dobrá zpráva: péči o půdu lze zacílit. Vpravo: oteplení je naměřené na devíti stanicích, které neleží pod přehradami. Účinek stínu je změřený ve Finsku, berte ho jako měřítko, ne jako slib. Obě čísla nejsou stejná veličina: jedno je ranní průměr, druhé roční maximum."),
            source=t("Soil: own calculation (RUSLE, 25 m). Warming: ČHMÚ gauges. Shade: Turunen et al. 2021", "Půda: vlastní výpočet (RUSLE, 25 m). Oteplení: stanice ČHMÚ. Stín: Turunen a kol. 2021"))


def poisons():
    b = pd.read_csv(R + "air_bodies.csv")
    q = b.groupby("quarter").soot.mean() * 100
    lo, hi = b.groupby("quarter").solid.median().iloc[[0, 3]]
    h = pd.read_csv(H + "air/homes_units.csv").sum()
    s = header(S2, t("Soot spoils almost half of the water bodies", "Saze kazí skoro polovinu vodních útvarů"))
    s += text(128, 270, 800, t("Water bodies failing on poisons, of 279", "Vodní útvary, které nevyhovují kvůli nebezpečným látkám, z 279"), "tag", f"color:{INK}")
    for i, (k, v, c) in enumerate([(t("Soot compounds from burning and traffic", "Látky ze sazí: topení a doprava"), 131, ORANGE), (t("Chemicals from homes and industry", "Látky z domácností a průmyslu"), 72, BLUE),
                                   (t("Iron and manganese, partly natural", "Železo a mangan, zčásti přírodní"), 59, GREY), (t("Old pesticides, mercury and others", "Staré pesticidy, rtuť a další"), 59, GREY)]):
        y = 326 + i * 92
        s += lab(128, y, k, w=700, color=INK) + box(128, y + 20, 600 * v / 131, 34, c, i, "0 4px 4px 0") + lab(128 + 600 * v / 131 + 14, y + 37, n(v), color=INK, style="font-weight:600;")
    x0, y0 = 1010, 640
    s += text(x0, 270, 780, t("Share failing on soot compounds, by homes heated with coal and wood", "Podíl nevyhovujících kvůli sazím podle počtu domácností topících uhlím a dřevem"), "tag", f"color:{INK}")
    for i, v in enumerate(q):
        s += box(x0 + i * 190, y0 - 3.6 * v, 150, 3.6 * v, ORANGE if i == 3 else ORANGE_L, i, "4px 4px 0 0") + lab(x0 + i * 190 + 75, y0 - 3.6 * v - 24, pct(v), align="center", color=INK, style="font-weight:600;")
    s += lab(x0, y0 + 26, t(f"fewest homes, {n(lo)} per km²", f"nejméně, {n(lo)} na km²"), w=330) + lab(x0 + 720, y0 + 26, t(f"most, {n(hi)} per km²", f"nejvíc, {n(hi)} na km²"), align="right", w=330)
    s += text(128, 728, 760, t(f"{n(h.coal, 0)} homes in the Czech part burn coal, {n(h.wood, 0)} burn wood.", f"V české části topí {n(h.coal, 0)} domácností uhlím a {n(h.wood, 0)} dřevem."), i=5)
    s += text(1010, 728, 780, t("Clean heating should clean the streams as well as the air, if soot really is the cause. That is why the plan for water needs a line about heating.", "Čistší topení by mělo pomoct vzduchu i tokům, pokud jsou saze opravdu příčinou. Proto plán pro vodu potřebuje i větu o topení."), i=5)
    section("poisons", s, notes=t("A body can fail for several reasons; 210 of 279 fail on at least one poison and 77 of them only on soot compounds, the polycyclic aromatic hydrocarbons. The right chart is our own test with the census of 2021: 266 water bodies in four equal groups. The link holds in both sub-basins and stays when population and soil loss are taken into account, but it is a link, not a proof. At 41 older measuring sites of 2006 to 2008 we did not find it. There, fluoranthene had fallen by three fifths in six years at the same 21 sites, and was still over the limit at 38 of 41. Homes give 97 per cent of the benzo(a)pyrene let into Czech air. Chemicals such as EDTA or PFOS need an extra cleaning step at large sewage works, which the new European directive asks for.",
                                  "Útvar může nevyhovět z více důvodů; 210 z 279 nevyhovuje kvůli aspoň jedné nebezpečné látce a 77 z nich jen kvůli látkám ze sazí, polycyklickým aromatickým uhlovodíkům. Pravý graf je náš vlastní test se sčítáním 2021: 266 útvarů ve čtyřech stejných skupinách. Souvislost platí v obou dílčích povodích i po započtení počtu obyvatel a ztráty půdy, je to ale souvislost, ne důkaz. Na 41 starších profilech z let 2006 až 2008 jsme ji nenašli. Na stejných 21 profilech tam fluoranthen klesl za šest let o tři pětiny a na 38 ze 41 profilů byl stále nad limitem. Z domácností pochází 97 procent českých emisí benzo(a)pyrenu. Látky jako EDTA nebo PFOS potřebují čtvrtý stupeň čištění na velkých čistírnách, který žádá nová evropská směrnice."),
            source=t("Draft plans 2027–2033, census 2021 (ČSÚ), ČHMÚ; own test", "Návrhy plánů 2027–2033, sčítání 2021 (ČSÚ), ČHMÚ; vlastní test"))


# ------------------------------------------------------------------ 3 the search
NAME = dict(conv=t("Conifers turned into mixed forest", "Jehličnany přeměněné na smíšený les"), thin=t("Forest thinned again and again", "Opakované probírky lesa"), care=t("Soil care on fields", "Šetrné hospodaření na poli"),
            hedge=t("Hedges and windbreaks", "Větrolamy a remízky"), barley=t("Spring barley for winter wheat", "Jarní ječmen místo ozimé pšenice"), pools=t("Small pools in valley floors", "Malé tůně v nivách"),
            unseal=t("Rain from roofs and roads into the ground", "Déšť ze střech a silnic do země"), drains=t("Drain outlets held back", "Regulované drenáže"), pump=t("Groundwater saved", "Ušetřená podzemní voda"), roads=t("Forest roads that no longer drain", "Lesní cesty, které neodvodňují"),
            ponds=t("Water let out of ponds", "Voda upouštěná z rybníků"))


def method():
    s = header(S3, t(f"One run of the model is {n(NC)} experiments at once", f"Jeden běh modelu je {n(NC)} pokusů najednou"))
    steps = [(t("Try each measure alone", "Zkusit každé opatření zvlášť"), t("Eleven measures, three to five sizes, in every catchment. What does one dry day less cost here?", "Jedenáct opatření ve třech až pěti velikostech v každém povodí. Kolik tu stojí o jeden suchý den méně?")),
             (t("Mix for each catchment", "Namíchat pro každé povodí"), t("The cheapest steps first, no further than maps, landslides, wells and owners allow.", "Nejdřív nejlevnější kroky, jen kam dovolí mapy, sesuvy, studny a vlastníci.")),
             (t("Run the mix and correct", "Spustit směs a opravit"), t("Measures get in each other's way. The model sees it, the mix is changed, six times over.", "Opatření se navzájem oslabují. Model to pozná a směs se upraví, šestkrát za sebou.")),
             (t("Test it against doubt", "Prověřit nejistoty"), t("Four versions of the model, twelve rules of drying, six future climates, weak and strong effects.", "Čtyři verze modelu, dvanáct pravidel vysychání, šest klimatických scénářů, slabé i silné účinky."))]
    for i, (h, d) in enumerate(steps):
        s += f'<div class="card rise" style="--i:{i + 1};position:absolute;left:{128 + i * 424}px;top:300px;width:324px;height:330px">\n<p class="num b" style="font-size:64px">{i + 1}</p>\n<h3>{h}</h3>\n<p style="font-size:26px">{d}</p>\n</div>\n'
    s += text(128, 740, 780, t("The small streams of a catchment depend almost only on that catchment, so all of them can be tested in the same run.", "Malé toky povodí závisejí téměř jen na tomto povodí, takže lze v jednom běhu zkoušet všechna."), i=5)
    s += text(1010, 740, 780, t("The model runs day by day from 1961 on 55,611 stream sections. It was fitted at 118 gauges and checked at 93 others.", "Model počítá den po dni od roku 1961 na 55 611 úsecích toků. Kalibrován byl na 118 stanicích a ověřen na 93 dalších."), i=6)
    section("method", s, notes=t("Only 403 of 23,140 km of small streams get water from a neighbouring catchment, so catchments can be treated as separate experiments. That replaces the search with a learned stand-in from the first version of this study: every catchment now gets its own mix. An independent check of the code in December 2026 found that wells had not been taken out of the small streams; all numbers here are corrected for that.",
                                 "Jen 403 z 23 140 km malých toků dostává vodu ze sousedního povodí, takže povodí lze brát jako samostatné pokusy. To nahrazuje hledání s naučeným náhradním modelem z první verze studie: každé povodí má teď vlastní směs. Nezávislá kontrola kódu v prosinci 2026 zjistila, že odběry ze studní nebyly odečtené od průtoku malých toků; všechna čísla zde jsou opravená."),
            source=t("Model of 2,918 catchments, one-day step", "Model 2 918 povodí, krok jeden den"))


def price_slide():
    f = prices.groupby("measure", sort=False).first()
    r = [(NAME[k], f.price_low[k], f.price_central[k], f.price_high[k]) for k in ("barley", "thin", "pools", "hedge", "roads", "care", "unseal", "drains", "pump", "conv")]
    c_ = ponds.czk_per_km_day
    r.append((NAME["ponds"], c_["high"], c_["central"], c_["low"]))
    r.sort(key=lambda q: q[2])
    s = header(S3, t("A dry day less on one km usually costs up to 56,000 crowns", f"Den sucha méně na 1 km stojí obvykle až {n(56000)} Kč"))
    s += text(128, 262, 1500, t("CZK a year for one dry day less on one km of small stream, first third of each measure; dot = usual price, bar = low to high price", "Kč ročně za den sucha méně na 1 km malého toku, první třetina opatření; bod = obvyklá cena, pruh = nízká až vysoká"), "sm", f"color:{INK}")
    X0, X1, top = 760, 1730, 100_000
    X = lambda v: X0 + (X1 - X0) * min(max(v, 0), top) / top  # noqa: E731
    g = "".join(f'<line x1="{X(v) - X0 + 10:.0f}" y1="0" x2="{X(v) - X0 + 10:.0f}" y2="590" stroke="{RULE}" stroke-width="1"/>' for v in range(0, 100_001, 25_000))
    for i, (k, lo, mid, hi) in enumerate(r):
        y = 26 + i * 53
        col = BLUE if mid < 20_000 else ORANGE
        g += f'<rect x="{X(lo) - X0 + 10:.0f}" y="{y - 7}" width="{max(X(hi) - X(lo), 2):.0f}" height="14" rx="7" fill="{BLUE_L if mid < 20_000 else ORANGE_L}"/><circle cx="{X(mid) - X0 + 10:.0f}" cy="{y}" r="12" fill="{col}" stroke="{PAPER}" stroke-width="3"/>'
        s += lab(128, 320 + y, k, w=600, color=INK)
    s += svg(X0 - 10, 320, X1 - X0 + 40, 600, g, t("Price range of eleven measures", "Rozpětí ceny jedenácti opatření"))
    for v in range(0, 100_001, 25_000):
        s += lab(X(v), 930, n(v), align="center")
    section("prices", s, notes=t("Each price is the yearly cost of the first third of a measure over the whole basin, divided by the dry days it takes away. For pools it is the first three per cent of the room, which work best; it assumes that they soak fast, and with common ponds the price is about 1.6 times higher. In a single good catchment the price can be a third of this. Barley costs nothing: it earns the farmer slightly more than wheat, but the market for malting barley is limited. Ponds are not groundwater, they only feed the stream below the dam. Low and high are the range of unit prices, not of effects.",
                                 "Každá cena je roční náklad první třetiny opatření v celém povodí dělený suchými dny, které ubere. U tůní jsou to první tři procenta možného prostoru, která působí nejlépe; počítá se s rychlým vsakem, s běžnými rybníčky je cena asi 1,6krát vyšší. V jednom dobrém povodí může být cena třetinová. Ječmen nestojí nic: zemědělci vynese o něco víc než pšenice, trh se sladovnickým ječmenem je ale omezený. Rybníky nejsou podzemní voda, jen dotují tok pod hrází. Nízká a vysoká hodnota je rozpětí jednotkových cen, ne účinku."),
            source=t("Model runs of single measures; unit prices 2024 from Czech programmes and studies", "Běhy modelu s jednotlivými opatřeními; jednotkové ceny 2024 z českých programů a studií"))


def myths():
    w = Z["km"] / Z["km"].sum()
    d = lambda k, lv="1.000": float(np.nansum((one["today|0.000|dry"] - one[f"{k}|{lv}|dry"]) * w))  # noqa: E731
    f = prices[prices.share == 1.0].set_index("measure").cost_mil_central / 1000
    s = header(S3, t("Four good ideas do not cure the drying", "Čtyři dobré nápady vysychání nevyléčí"), t("They are worth doing for other reasons, in other places.", "Mají smysl z jiných důvodů a na jiných místech."))
    rows = [(t("Idea", "Nápad"), t("What it does to small streams", "Co udělá s malými toky"), t("What it is good for", "K čemu je dobrý")),
            (t("Bends for every straightened stream", "Vrátit meandry všem napřímeným tokům"), t(f"{n(-d('stream'), 0)} more dry days a year: the wet strip on the banks drinks the last drops", f"o {n(-d('stream'), 0)} suchých dní v roce víc: vlhký pás na březích vypije poslední kapky"), t("Fish, floods, clean water, where the stream still flows", "Ryby, povodně a čistota tam, kde tok ještě teče")),
            (t("Mixed forest for every spruce stand", "Smíšený les místo všech smrčin"), t(f"{n(d('conv'), 0)} dry days less for {n(f['conv'], 1)} billion CZK a year; studies do not agree on the sign", f"o {n(d('conv'), 0)} dny méně za {n(f['conv'], 1)} mld. Kč ročně; studie se neshodnou ani na znaménku"), t("Forest that survives heat and bark beetle", "Les, který přežije horko a kůrovce")),
            (t("Soak up all rain from roofs and roads", "Vsáknout všechen déšť ze střech a silnic"), t(f"{n(d('unseal'), 0)} dry days less for {n(f['unseal'], 1)} billion CZK a year", f"o {n(d('unseal'), 0)} dny méně za {n(f['unseal'], 1)} mld. Kč ročně"), t("Cooler towns, less sewage in rivers after storms", "Chladnější města, méně splašků v řekách po bouřkách")),
            (t("More ponds on small streams", "Další rybníky na malých tocích"), t("Czech streams dry more often where standing water covers over 0.1 % of the catchment", f"České toky vysychají častěji tam, kde stojatá voda zabírá přes 0,1{NB}% povodí"), t("Existing ponds that let water out in summer", "Stávající rybníky, které v létě pouštějí vodu"))]
    s += table(rows, [470, 660, 500], 128, 370, 1664, 26)
    section("myths", s, notes=t("Dry days are for doing the measure everywhere it fits. The first line surprised us. In the model a restored stream has a wider wet strip, whose plants use water in summer. Measurements on the Teplice stream near Kuželov agree in sign: after restoration in 2020 the flow did not rise and the pools lose 1.6 litres a second. The plan therefore restores streams where that costs the fewest living streams. The last line is a finding of the T. G. Masaryk institute from 332 sites; it shows a link, not a cause.",
                                "Suché dny platí pro opatření provedené všude, kam se vejde. První řádek nás překvapil. V modelu má obnovený tok širší vlhký pás, jehož rostliny v létě spotřebují vodu. Měření na Teplici u Kuželova ukazuje stejným směrem: po revitalizaci v roce 2020 průtok nestoupl a tůně ztrácejí 1,6 litru za sekundu. Plán proto obnovuje toky tam, kde tím ubude nejméně živých toků. Poslední řádek je zjištění VÚV TGM ze 332 míst; ukazuje souvislost, ne příčinu."),
            source=t("Model, each measure alone at full size. Ponds: Zahrádková et al., VTEI 2015", "Model, každé opatření samostatně v plném rozsahu. Rybníky: Zahrádková a kol., VTEI 2015"))


def frontier():
    s = header(S3, t("Choosing measures and places cuts the cost to a third", "Výběr opatření a míst srazí náklady na třetinu"))
    a = [js(f"plan_most_price{k}") for k in (1, 3000, 6000, 12000, 20000, 35000, 60000)] + [js("plan_most_back")]
    b = [js(f"plan_most_even{k}") for k in (10, 25, 50, 100)]
    ax = Axis(0, 22, 90, 122, 90, 1100, 560, 10)
    g = "".join(f'<line x1="90" x2="1100" y1="{ax.Y(v):.0f}" y2="{ax.Y(v):.0f}" stroke="{RULE}" stroke-width="1"/>' for v in (90, 100, 110, 120))
    ca, cb = [0] + [q["cost_bn"] for q in a], [0] + [q["cost_bn"] for q in b]
    da, db = [NOW] + [q["dry"] for q in a], [NOW] + [q["dry"] for q in b]
    g += f'<path d="{path(cb, db, ax)}" fill="none" stroke="{GREY}" stroke-width="4"/><path d="{path(ca, da, ax)}" fill="none" stroke="{BLUE}" stroke-width="5"/>'
    g += "".join(f'<circle cx="{ax.X(u):.0f}" cy="{ax.Y(v):.0f}" r="8" fill="{c}" stroke="{PAPER}" stroke-width="2"/>' for q, w, c in ((cb, db, GREY), (ca, da, BLUE)) for u, v in zip(q, w))
    pl = P["plan"]
    g += f'<circle cx="{ax.X(pl["cost_bn"]):.0f}" cy="{ax.Y(pl["dry"]):.0f}" r="13" fill="{ORANGE}" stroke="{PAPER}" stroke-width="3"/>'
    g += f'<line x1="{ax.X(pl["cost_bn"]) + 12:.0f}" y1="{ax.Y(pl["dry"]) + 10:.0f}" x2="{ax.X(3.5):.0f}" y2="{ax.Y(108.6):.0f}" stroke="{ORANGE}" stroke-width="2"/>'
    X, Y = 128, 330
    s += text(X, 280, 1100, t("Dry days a year in small streams, against yearly cost", "Suché dny v roce na malých tocích proti ročním nákladům"), "tag", f"color:{INK}")
    s += svg(X, Y, 1120, 580, g, t("Two cost curves", "Dvě křivky nákladů"))
    for v in (90, 100, 110, 120):
        s += lab(X + 78, Y + ax.Y(v), str(v), align="right")
    for v in (0, 5, 10, 15, 20):
        s += lab(X + ax.X(v), Y + 588, n(v) + (NB + t("billion CZK", "mld. Kč") if v == 20 else ""), align="center")
    s += lab(X + ax.X(cb[3]) + 14, Y + ax.Y(db[3]) - 24, t("the same share of everything everywhere", "všude stejný díl všeho"), w=520, color=INK)
    s += lab(X + ax.X(ca[6]) - 8, Y + ax.Y(da[6]) + 40, t("chosen by place", "vybrané podle místa"), align="right", w=300, color=DEEP, style="font-weight:600;")
    s += lab(X + ax.X(3.2), Y + ax.Y(107.4), t("the plan, water part", "plán, část pro vodu"), w=320, color=ORANGE, style="font-weight:600;")
    x = 1320
    e, q = b[2], a[4]
    s += text(x, 330, 470, n(e["cost_bn"], 1) + " → " + n(q["cost_bn"], 1), "num b", "font-size:76px", i=2)
    s += text(x, 425, 470, t(f"billion CZK a year for {n(q['dry'])} dry days instead of {n(NOW)}", f"mld. Kč ročně za {n(q['dry'])} suchých dní místo {n(NOW)}"), i=2)
    s += text(x, 600, 470, n(P["everything"]["dry"]), "num o", "font-size:76px", i=3)
    s += text(x, 695, 470, t(f"dry days stay even with everything that is possible. The 1960s had {n(DAY60)}.", f"suchých dní zůstane, i když se udělá všechno možné. V 60. letech jich bylo {n(DAY60)}."), i=3)
    section("frontier", s, notes=t("The grey line gives every catchment the same share of every measure, the usual way of spreading a programme. The blue line picks for each catchment what works there. The lower the line, the better. The orange dot holds only the 0.57 billion spent on water in the streams, not the whole plan. Dropping the dear measures does most of it: the five cheapest ones, spread evenly, bring 107 dry days for 4.0 billion. Choosing the places as well brings the same for 2.7. Neither line reaches the 1960s: measures on the land can undo about half of the loss at most. That is why the plan does not try to bring back everything, and why it needs other sources of water too. The plan lies a little above the blue line, because it pays for full return in some valleys and for living streams elsewhere, not for the cheapest dry days.",
                                   "Šedá čára dává každému povodí stejný díl každého opatření, jak se programy obvykle rozdělují. Modrá vybírá pro každé povodí to, co tam působí. Čím níž, tím lépe. Oranžový bod je jen 0,57 miliardy na vodu v tocích, ne celý plán. Nejvíc udělá vynechání drahých opatření: pět nejlevnějších, rozdělených rovnoměrně, dá 107 suchých dní za 4,0 miliardy. Když se vyberou i místa, stojí totéž 2,7 miliardy. Ani jedna čára nedosáhne na 60. léta: opatření v krajině mohou napravit nanejvýš asi polovinu ztráty. Proto plán nechce vrátit všechno a potřebuje i jiné zdroje vody. Leží kousek nad modrou čarou, protože platí za úplný návrat v některých údolích a jinde za živé toky, ne za nejlevnější úbytek suchých dní."),
            source=MODEL)


def aim():
    q = choice[choice.rules == "held"].groupby("choice").agg(km=("km30", "mean"), lo=("km30", "min"), hi=("km30", "max"), mil=("cost_mil", "first"))
    nm = [("one rule, 30-day line", t("aimed at 30 dry days, one rule", "cíl 30 suchých dní, jedno pravidlo"), GREY), ("one rule, share of kinds kept", t("aimed at animals kept, one rule", "cíl zachovat druhy, jedno pravidlo"), GREY),
          ("cheapest dry days", t("cheapest dry days, six rules", "nejlevnější úbytek dnů, šest pravidel"), BLUE_L), ("six rules, share of kinds kept", t("aimed at animals kept, six rules", "cíl zachovat druhy, šest pravidel"), BLUE)]
    s = header(S3, t("A plan has to win under every rule of drying, not one", "Plán musí obstát při každém pravidle vysychání"))
    X, W, top = 128, 760, 230
    s += text(X, 270, 1000, t("Living streams gained for the same 236 million a year, km, tested on six drying rules not used in the choice", "Získané živé toky za stejných 236 milionů ročně, km, při šesti pravidlech vysychání, která se při výběru nepoužila"), "tag", f"color:{INK}")
    for i, (k, d, c) in enumerate(nm):
        v, y = q.loc[k], 372 + i * 117
        s += lab(X, y, d, w=900, color=INK, style="font-weight:600;" if i == 3 else "") + box(X, y + 22, W * v.km / top, 42, c, i, "0 4px 4px 0")
        s += svg(X, y + 22, W + 10, 42, f'<line x1="{W * v.lo / top:.0f}" y1="21" x2="{W * v.hi / top:.0f}" y2="21" stroke="{INK}" stroke-width="3"/>', t("range over six rules", "rozpětí šesti pravidel"))
        s += lab(X + W * v.hi / top + 18, y + 43, n(v.km), color=INK, style="font-weight:600;")
    s += lab(X, 846, t("bar: mean; line: from the worst rule to the best", "pruh: průměr; čára: od nejhoršího pravidla po nejlepší"), w=800)
    x = 1130
    s += text(x, 290, 660, t("What nobody has measured", "Co nikdo nezměřil"), "tag")
    s += text(x, 334, 660, t("How fast a small stream here gets shorter as groundwater falls. Studies elsewhere give a range, so we made twelve rules out of it.", "Jak rychle se tu malý tok zkracuje, když klesá podzemní voda. Studie odjinud dávají rozpětí, a tak jsme z něj sestavili dvanáct pravidel."), "", "font-size:29px", i=2)
    s += text(x, 540, 660, t("What changed", "Co se změnilo"), "tag")
    m, o = q.loc["six rules, share of kinds kept"], q.loc["one rule, 30-day line"]
    s += text(x, 584, 660, t(f"Our first choice was tuned to one rule and won {n(o.km)} km under the others. The new one won {n(m.km)} km for the same {n(m.mil)} million CZK a year.", f"První výběr byl vyladěný na jedno pravidlo a při ostatních získal {n(o.km)} km. Nový získal {n(m.km)} km za stejných {n(m.mil)} mil. Kč ročně."), "", "font-size:29px", i=3)
    s += text(x, 770, 660, t("Simply buying the cheapest dry days does almost as well.", "Skoro stejně dobře vyjde ubírat suché dny, kde je to nejlevnější."), "", "font-size:29px", i=4)
    u, z = curve[curve.value == 5e6].iloc[0], curve[curve.value == 1.5e7].iloc[0]
    section("aim", s, notes=t(f"This is about the catchments that cannot return to the 1960s. Every one of them got ten settings, all run through the model. Our first version asked which streams cross the line of 30 dry days under one rule. An independent check showed that this fits the plan to the rule. Now the choice counts the share of kinds of animals a stream keeps, without a sharp line, on the mean of six rules, and is tested on six others that lie in between; that is a check, not an independent proof. The plan stops where one more km of fully living stream would cost over 3.4 million crowns a year; that limit is ours and was set so that the sum stays as it was. {n(u.cost_mil)} million would win {n(u.km30_held)} km, {n(z.cost_mil / 1000, 1)} billion {n(z.km30_held)} km. How much a living stream is worth is a question for people, not for a model.",
                              f"Jde o povodí, která se do stavu 60. let vrátit nemohou. Každé dostalo deset nastavení a všechna prošla modelem. První verze se ptala, které toky překročí hranici 30 suchých dní při jednom pravidle. Nezávislá kontrola ukázala, že se tím plán přizpůsobil pravidlu. Teď výběr počítá, jaký podíl druhů si tok uchová, bez ostré hranice, v průměru šesti pravidel, a zkouší se na šesti jiných, která leží mezi nimi; je to kontrola, ne nezávislý důkaz. Plán končí tam, kde by další km plně živého toku stál přes 3,4 milionu korun ročně; tu mez jsme zvolili my, aby celková částka zůstala stejná. Za {n(u.cost_mil)} milionů by se získalo {n(u.km30_held)} km, za {n(z.cost_mil / 1000, 1)} miliardy {n(z.km30_held)} km. Kolik má živý tok stát, je otázka pro lidi, ne pro model."),
            source=t("Model; range of the rules: Godsey and Kirchner 2014", "Model; rozpětí pravidel: Godsey a Kirchner 2014"))


# ------------------------------------------------------------------ 4 the plan
costs = cost.groupby("part").sum(numeric_only=True)
C = cost.mil_a_central
YEAR, YLO, YHI = float(C.sum()), signs["year_mil_05"], signs["year_mil_95"]
INV, ILO, IHI = float(cost.invest_mil_central.sum()), signs["invest_mil_05"], signs["invest_mil_95"]
LIVQ = choice[(choice.choice == "six rules, share of kinds kept") & (choice.rules == "held")].km30
LKM = float(LIVQ.mean())
pc = P["plan"]
CF = float(np.load(R + "plan_plan.npz")["cost"][:, F].sum() / 1e6)
CL = float(np.load(R + "plan_plan.npz")["cost"][:, LIV].sum() / 1e6)
QTY = cost.amount


def focusmap():
    s = header(S4, t(f"Up to {n(FKM, 0)} km can return, if the pools soak fast", f"Vrátit se může až {n(FKM, 0)} km, když tůně dobře vsakují"))
    s += picture("plan", t("Map of the plan by catchment", "Mapa plánu podle povodí"), 128, 250, 930)
    s += legend(760, 770, [("#1D4F78", t(f"back to the 1960s ({int(F.sum())})", f"stav 60. let ({int(F.sum())})")), ("#6FAEDC", t(f"less drying ({n(int(LIV.sum()))})", f"menší vysychání ({n(int(LIV.sum()))})")),
                           ("#D9A066", t("soil care on half the fields", "péče na polovině polí")),
                           ("repeating-linear-gradient(135deg,#6FAEDC 0 6px,#D9A066 6px 10px)", t("both", "obojí"))], True, 380, 6)
    x = 1130
    for i, (big, d) in enumerate([(n(FKM) + NB + "km", t(f"win back nine tenths of their loss, for {n(CF)} million CZK a year, if full pools soak 50 mm a day. Common ponds soak 1 to 10: then about {n(SK5, -1)} km, or {n(SKN, -2)} km for {n(SKC, -1)} million more.",
                                                         f"dostane zpět devět desetin ztráty za {n(CF)} mil. Kč ročně, pokud plné tůně vsáknou 50 mm denně. Běžné rybníčky vsáknou 1 až 10: pak asi {n(SK5, -1)} km, nebo {n(SKN, -2)} km za dalších {n(SKC, -1)} mil. Kč.")),
                                  (n(LKM) + NB + "km", t(f"more streams stay alive from the water steps alone, nearly all in {n(int((LIV & (PAID >= 1)).sum()))} catchments; {n(LIVQ.min())} to {n(LIVQ.max())}, depending on the rule of drying. {n(CL)} million CZK a year.", f"dalších toků zůstane živých jen díky opatřením pro vodu, skoro všechny v {n(int((LIV & (PAID >= 1)).sum()))} povodích; {n(LIVQ.min())} až {n(LIVQ.max())} podle pravidla vysychání. {n(CL)} mil. Kč ročně.")),
                                  (n(NOW) + " → " + n(P["health"]["dry"]), t("dry days on average over all small streams. Most of the basin stays drier than in the 1960s.", "suchých dní v průměru všech malých toků. Většina povodí zůstane sušší než v 60. letech."))]):
        y = (250, 492, 700)[i]
        s += text(x, y, 660, big, "num" + (" b" if i < 2 else ""), "font-size:68px", i=i + 1) + text(x, y + 82, 662, d, "", "font-size:27px", i=i + 1)
    section("focus", s, notes=t(f"The dark catchments are those where at least 90 per cent of the lost dry days can be undone for no more than it costs to rebuild a stream with machines, 320,700 crowns per km and year. Most lie in the flysch hills in the east and on the ridges of the highland. They hold 9 per cent of all small streams, and they are the ones that lost least: 16 days on average, against 48 in the whole basin. The {n(LKM)} km are the mean of six rules of drying for the water steps only; the whole plan with ponds gains more, see the answer slide. In numbers: {n(FOC["today"])} dry days today, {n(FOCP)} with the plan, {n(FOC["ref60"])} in the 1960s. This rests on one assumption we checked late: a full pool, half a metre deep, loses a tenth of its water a day into the ground. Small ponds measured in the United States lose 1 to 10 mm a day. Grassed hollows that fall dry after rain soak far faster while their soil stays open. So the plan needs shallow hollows on permeable ground above the water table, not permanent ponds. With pools that lose 5 mm a day the same plan returns about {n(SK5, -1)} km; chosen anew, with more of the other measures, {n(SKN, -2)} km for {n(SKC, -1)} million a year more. Under other versions of the model 594 to 2,173 km come back, and in the drier futures almost none: see the slides on doubt. The light blue catchments cannot return, but their streams dry for fewer days and some stay alive. In the orange ones at least half of the arable land loses more soil than the decree allows. Grey areas get the cheap steps only where they help.",
                                f"Tmavá povodí jsou ta, kde lze napravit aspoň 90 procent přibylých suchých dní nejvýš za cenu technické revitalizace toku, 320 700 Kč na km a rok. Většina leží ve flyši na východě a na hřbetech vrchoviny. Je v nich 9 procent malých toků a ztratily nejméně: v průměru 16 dní, celé povodí 48. {n(LKM)} km je průměr šesti pravidel vysychání a jen pro opatření pro vodu; celý plán s rybníky získá víc, viz snímek s odpovědí. V číslech: dnes {n(FOC["today"])} suchých dní, s plánem {n(FOCP)}, v 60. letech {n(FOC["ref60"])}. Stojí to na jednom předpokladu, který jsme ověřovali až nakonec: plná tůň hluboká půl metru ztratí do země desetinu vody za den. Malé rybníky měřené ve Spojených státech ztrácejí 1 až 10 mm denně. Travnaté prohlubně, které po dešti vyschnou, vsakují mnohem rychleji, dokud jejich půda zůstane otevřená. Plán tedy potřebuje mělké prohlubně na propustné půdě nad hladinou podzemní vody, ne trvalé rybníčky. S tůněmi, které ztrácejí 5 mm denně, vrátí stejný plán asi {n(SK5, -1)} km; po novém výběru, s větším podílem ostatních opatření, {n(SKN, -2)} km za dalších {n(SKC, -1)} milionů ročně. Při jiných verzích modelu se vrátí 594 až 2 173 km a v sušších scénářích skoro nic: viz snímky o nejistotách. Světle modrá se vrátit nemohou, ale jejich toky budou suché méně dní a část zůstane živá. V oranžových ztrácí aspoň polovina orné půdy víc, než připouští vyhláška. Šedé plochy dostanou jen levné kroky tam, kde pomohou."),
            source=MODEL)


def moves():
    q = QTY
    ha = lambda *k: n(round(sum(q[x] for x in k) / 100) * 100) + NB + "ha"  # noqa: E731
    m = lambda *k: n(sum(C[x] for x in k))  # noqa: E731
    r = [(t("Move", "Krok"), t("What is done", "Co se udělá"), t("How much", "Kolik"), t("Mil. CZK a year", "Mil. Kč ročně")),
         (t("1. Forests that let rain through", "1. Lesy, které propustí déšť"), t("repeated thinning, forest roads that do not drain", "opakované probírky, cesty a příkopy, které neodvodňují"), ha("thin"), m("thin", "roads", "conv")),
         (t("2. Fields that drink less", "2. Pole, která méně pijí"), t("hedges, spring barley for part of the winter wheat", "větrolamy, jarní ječmen místo části ozimé pšenice"), ha("hedge", "barley"), m("hedge", "barley")),
         (t("3. Rain held where it falls", "3. Déšť zadržený tam, kde spadne"), t("small pools that soak away after rain; roof and road water into the ground", "malé tůně, které po dešti vsáknou; voda ze střech a silnic do vsaku"), n(q["pools"] / 1e6, 1) + NB + t("mil. m³", "mil. m³"), m("pools", "unseal")),
         (t("4. Water shared in summer", "4. Voda na léto"), t("water from ponds, winter water in gravel, fewer wells", "voda z rybníků, zimní voda do štěrků, méně čerpání"), n(1.2, 1) + NB + "m³/s", m("winter river water into gravel plains", "water let out of ponds", "pump")),
         (t("5. Phosphorus out of sewage", "5. Splašky bez fosforu"), t("dosing salts at places under 20,000 people", "srážení fosforu v obcích do 20 000 obyvatel"), n(q["phosphorus dosing at small plants"] / 1e6, 2) + NB + t("mil. people", "mil. lidí"), m("phosphorus dosing at small plants")),
         (t("6. Soil kept on the field", "6. Půda, která zůstane na poli"), t("care over 9 t/ha, grassed banks, drains held back", "péče nad 9 t/ha, travnaté meze, regulované drenáže"), ha("care"), m("care", "grassed banks across the slope", "steepest fields to meadow", "drains")),
         (t("7. Rivers with room", "7. Řeky s prostorem"), t("wood, beavers, new beds, opened pipes, weirs, flood plain", "dřevo, bobři, nová koryta, odtrubnění, jezy, niva"), n(2300) + NB + "km", m("streams helped with wood and beavers", "streams rebuilt", "piped streams opened", "weirs passable", "flood plain opened")),
         (t("8. Trees along bare banks", "8. Stromy na holých březích"), t("ten metres on both sides", "deset metrů po obou stranách"), n(cost.amount["trees along bare banks"] / 2, -1) + NB + "km", m("trees along bare banks"))]
    s = header(S4, t("The plan has eight moves", "Plán má osm kroků"))
    s += table(r, [465, 725, 220, 254], 128, 270, 1664, 26, align="llrr")
    s += text(128, 820, 1664, t(f"Together {n(YEAR / 1000, 1)} billion CZK a year", f"Dohromady {n(YEAR / 1000, 1)} mld. Kč ročně"), "", f"font-weight:600;color:{INK}")
    section("moves", s, notes=t("Moves one to four are for water, five and six for purity and soil, seven and eight for room, shade and life. Amounts are by 2050. In the catchments that return to the 1960s, moves one to three go up to what is technically possible; elsewhere no further than we think owners, forest age and markets allow by 2050. Thinned hectares and hedge hectares are areas affected, not areas lost. Barley costs nothing. The 1.2 cubic metres a second are what the winter water gives back from July to September. The next slides show where each move goes.",
                                "Kroky jedna až čtyři jsou pro vodu, pět a šest pro čistotu a půdu, sedm a osm pro prostor, stín a život. Množství jsou do roku 2050. V povodích, která se vrátí do stavu 60. let, jdou kroky jedna až tři až na technickou mez; jinde jen tak daleko, jak podle nás do roku 2050 dovolí vlastníci, věk lesa a trh. Hektary probírek a větrolamů jsou ovlivněné plochy, ne zabrané. Ječmen nestojí nic. 1,2 m³/s je to, co zimní voda vrátí od července do září. Další snímky ukazují, kam který krok patří."),
            source=t("Own plan; unit prices 2024. Whole basin, foreign part included", "Vlastní plán; jednotkové ceny 2024. Celé povodí včetně zahraniční části"))


LN = {"river plain": t("River plains", "Nivy velkých řek"), "lowland fields": t("Lowland fields", "Nížinná pole"), "flysch hills": t("Flysch hills", "Flyšové pahorkatiny"), "highland": t("Highland", "Vrchovina"), "wooded mountains": t("Wooded mountains", "Lesnaté hory")}
LC = {"river plain": "#7FB6DB", "lowland fields": "#EBC27F", "flysch hills": "#B65A2A", "highland": "#C9CFB4", "wooded mountains": "#5F7F5A"}


def landscapes():
    s = header(S4, t("Five landscapes need five different cures", "Pět krajin potřebuje pět různých léčeb"))
    s += picture("landscape", t("Map of the five landscapes", "Mapa pěti krajin"), 128, 262, 930)
    tx = {"river plain": t("{d} more dry days than in the 1960s; wells, dikes and straight rivers to undo", "o {d} suchých dní víc než v 60. letech; vadí studny, hráze a napřímené řeky"),
          "lowland fields": t("most phosphorus, {p} of the area over the limit; banks without trees", "nejvíc fosforu, nad limitem {p} plochy; břehy bez stromů"),
          "flysch hills": t("steep fields lose {l} t of soil per ha; best place to win streams back", "svažitá pole ztrácejí {l} t půdy z ha; tady se toky vracejí nejsnáz"),
          "highland": t("{d} more dry days; thin soil on hard rock stores little", "o {d} suchých dní víc; mělká půda na tvrdé skále zadrží málo"),
          "wooded mountains": t("still the healthiest part: keep it so", "stále nejzdravější část: udržet")}
    for i, k in enumerate(LN):
        q, y = land.loc[k], 290 + i * 120
        s += box(1110, y + 4, 30, 92, LC[k], i + 1, "6px")
        s += text(1164, y - 4, 630, LN[k] + f' <span style="font-weight:400;color:{MUTED}">{n(q.km2)}{NB}km²</span>', "", f"font-size:30px;font-weight:600;color:{INK}", i=i + 1)
        s += text(1164, y + 38, 630, tx[k].format(d=n(round(q.dry_today) - round(q.dry_1960s)), p=pct(100 * q.tp_over), l=n(q.loss_t_ha)), "sm", i=i + 1)
    section("landscapes", s, notes=t("Every catchment belongs to one of five groups by its rock, relief and land cover. The table on the next slide gives the recipe for each. The highland is the largest part and the hardest: thin soils on granite and gneiss hold little groundwater, so measures win few days there. The flysch hills in the east lose most soil and give the best return for water.",
                                     "Každé povodí patří podle horniny, reliéfu a krajinného pokryvu do jedné z pěti skupin. Tabulka na dalším snímku dává recept pro každou. Vrchovina je největší a nejtěžší: mělké půdy na žule a rule drží málo podzemní vody, takže opatření tam získají málo dní. Flyšové pahorkatiny na východě ztrácejí nejvíc půdy a pro vodu dávají nejlepší výnos."),
            source=t("Own grouping by rock, relief and land cover. Soil and straightening: Czech part", "Vlastní rozdělení podle hornin, reliéfu a pokryvu. Půda a napřímení: česká část"))


def recipes():
    q = land
    c = lambda k, *m: sum(float(q.loc[k, f"c_{a}"]) for a in m)  # noqa: E731
    first = {"river plain": t("Fewer wells, winter water into gravel, dikes opened, weirs passable", "Méně čerpání, zimní voda do štěrků, otevřené hráze, průchodné jezy"),
             "lowland fields": t("Soil care, phosphorus dosing, trees and hedges", "Péče o půdu, srážení fosforu, stromy a větrolamy"),
             "flysch hills": t("Soil care on steep fields, thinning, forest roads, pools off the slides", "Péče o půdu na svazích, probírky, lesní cesty, tůně mimo sesuvy"),
             "highland": t("Soil care, village sewage, ponds that feed streams, thinning", "Péče o půdu, splašky z vesnic, rybníky dotující toky, probírky"),
             "wooded mountains": t("Protect living streams, forest roads, few new takes", "Chránit živé toky, lesní cesty, co nejméně nových odběrů")}
    rows = [(t("Landscape", "Krajina"), t("What comes first", "Čím začít"), t("Dry days: 1960s, today, plan", "Suché dny: 60. léta, dnes, plán"), t("Back to 1960s, km", "Návrat do stavu 60. let, km"), t("Mil. CZK a year", "Mil. Kč ročně"))]
    for k in LN:
        r = q.loc[k]
        rows.append((LN[k], first[k], f"{n(r.dry_1960s)}, {n(r.dry_today)}, {n(r.dry_plan)}", n(r.focus_km), n(r.cost_mil)))
    s = header(S4, t("Each landscape gets its own recipe", "Každá krajina má svůj recept"))
    s += table(rows, [290, 660, 290, 180, 180], 128, 290, 1664, 26, align="llrrr")
    section("recipes", s, notes=t("Costs hold everything that can be placed on the map: water, soil, dosing, streams, flood plain and trees. Weirs, winter water and ponds come on top. The average hides large differences: in the highland the mean falls only from 136 to 133 dry days, but single headwaters there do return. Forest roads matter in the flysch, where water runs off fast through a thin cover; in the highland they win little.",
                                  "Náklady obsahují vše, co lze umístit na mapu: vodu, půdu, srážení, toky, nivy a stromy. Jezy, zimní voda a rybníky se přičtou. Průměr skrývá velké rozdíly: ve vrchovině klesne průměr jen ze 136 na 133 suchých dní, ale jednotlivé pramenné oblasti se tam vrátí. Lesní cesty jsou důležité ve flyši, kde voda rychle odtéká tenkým pokryvem; ve vrchovině získají málo."),
            source=MODEL)


def pondslide():
    a, lo, hi = ponds.loc["central"], ponds.loc["low"], ponds.loc["high"]
    s = header(S4, t(f"Existing ponds can keep {n(a.alive_km)} km of streams alive", f"Stávající rybníky mohou udržet živých {n(a.alive_km)} km toků"),
               t("No new ponds: a small outlet, and a trickle let out on dry days.", "Žádné nové rybníky: malá výpust a tenký pramínek v suchých dnech."))
    g = f'<path d="M0 150 L150 150 Q230 330 420 330 L600 330 L600 150 Z" fill="none"/><path d="M60 170 L560 170 L560 330 L420 330 Q230 330 150 230 Q110 180 60 170 Z" fill="{BLUE_L}"/>'
    g += f'<path d="M60 170 L560 170 L560 196 L118 196 Q92 178 60 170 Z" fill="{BLUE}"/>'
    g += f'<path d="M0 140 Q60 160 90 184 Q190 330 420 338 L640 338 L1000 420 L1000 470 L0 470 Z" fill="#CBBE9F"/>'
    g += '<path d="M548 338 L590 130 L640 130 L720 356 Z" fill="#8A7650"/>'
    g += f'<path d="M540 318 L700 342" stroke="{INK}" stroke-width="12" fill="none"/><path d="M700 344 Q800 368 1000 414" stroke="{BLUE}" stroke-width="12" fill="none"/>'
    g += "".join(f'<path d="M{x} {y} L{x} {y - 74}" stroke="#7A5A3A" stroke-width="8"/><circle cx="{x}" cy="{y - 96}" r="42" fill="#5F7F5A"/>' for x, y in ((800, 372), (890, 392), (970, 410)))
    s += svg(128, 350, 1000, 470, g, t("Section through a pond, its dam and the stream below", "Řez rybníkem, hrází a tokem pod ní"))
    s += lab(270, 535, t("at most 30 cm lower", "nejvýš o 30 cm níž"), color="#FFFFFF", style="font-weight:600;")
    s += lab(700, 460, t("dam", "hráz"), color=INK) + lab(830, 790, t(f"about {n(a.alive_ls, 1)} litres a second", f"asi {n(a.alive_ls, 1)} litru za sekundu"), color=INK, style="font-weight:600;", w=320)
    x = 1200
    for i, (big, d) in enumerate([(n(a.alive_dams), t(f"ponds of {n(2084)} on small streams are large enough and have a stream worth it below", f"z {n(2084)} rybníků na malých tocích je dost velkých a má pod hrází tok, který za to stojí")),
                                  (n(a.alive_cost_mil) + NB + t("mil. CZK", "mil. Kč"), t("a year with pay for the fish farmers: by far the cheapest water that costs anything", "ročně i s náhradou rybníkářům: zdaleka nejlevnější voda, za kterou se platí")),
                                  (f"{n(lo.alive_km)}–{n(hi.alive_km)}" + NB + "km", t("is the range, depending on how much the bed soaks up", "je rozpětí podle toho, kolik vsákne koryto"))]):
        y = 350 + i * 165
        s += text(x, y, 590, big, "num b", "font-size:64px", i=i + 1) + text(x, y + 72, 590, d, "", "font-size:26px", i=i + 1)
    section("ponds", s, notes=t(f"New idea of this study. For every pond dam we followed the stream down to the next dam and asked the model how many days it stays dry after the other measures. The trickle has to fill the bed, feed the bank trees and last until 30 dry days remain. Losses are assumed, 0.5 to 4 litres a second per km. In a creek in California a trickle of 14 litres a second for a month from a pond raised the survival of young salmon by a fifth. The numbers hold for a mean year; in years half as dry again {n(a.still_dams_drier)} of these ponds still have enough, for {n(a.still_km_drier)} km. It does not bring groundwater back, and today's permits ask only that a pond passes on what flows in. Test on ten ponds first.",
                                f"Nový nápad této studie. Od každé hráze jsme sledovali tok k další hrázi a ptali se modelu, kolik dní zůstane suchý po ostatních opatřeních. Pramínek musí naplnit koryto, zásobit vodou stromy na břehu a vydržet, dokud nezbude jen 30 suchých dní. Ztráty jsou předpoklad, 0,5 až 4 litry za sekundu na km. V jednom kalifornském potoce se přežití mladých lososů zvýšilo o pětinu, když do něj z nádrže měsíc přitékalo 14 litrů za sekundu. Čísla platí pro průměrný rok; v letech o polovinu sušších má dost vody {n(a.still_dams_drier)} z nich, pro {n(a.still_km_drier)} km. Podzemní vodu to nevrátí a dnešní povolení chtějí jen, aby rybník pustil dál, co přitéká. Nejdřív vyzkoušet na deseti rybnících."),
            source=t("Mapped ponds, model, own estimate of losses. California: Rossi et al. 2023", "Mapované rybníky, model, vlastní odhad ztrát. Kalifornie: Rossi a kol. 2023"))


def pipeslide():
    q, k = PIPES, PIPES["alive_km"]
    every = q["alive_used"] + q["alive_between"]
    per, water = q["mil_a"][1] / k, CL / LKM
    s = header(S4, t(f"{n(q['chosen_km'])} km of piped streams are worth opening", f"{n(q['chosen_km'])} km zatrubněných toků stojí za otevření"))
    s += img(MAP["pipes"], t("Aerial photo: a brook leaves a wood, runs 1.1 km in a pipe between fields and comes out again", "Letecký snímek: potok vytéká z lesa, 1,1 km teče potrubím mezi poli a zase se objeví"), 128, 262, 930, 565)
    s += legend(128, 842, [("#6FC3F7", t("Našiměřický potok, open", "Našiměřický potok, otevřený")), ("#FF8A1F", t("the same brook in a pipe, 1.1 km", "týž potok v potrubí, 1,1 km"))], False, 930, 40)
    x = 1130
    for i, (big, d) in enumerate([(n(q["small_km"], -1) + NB + "km", t("of small streams run in pipes, many since the drainage of the last century", "malých toků teče v potrubí, mnohé od meliorací minulého století")),
                                  (f"{q['chosen_runs']}" + NB + t("pipes", "úseků"), t(f"outside villages. {n(q['alive_today'])} km have water to live today, {n(k)} with the plan ({n(min(every))}–{n(max(every))} by drying rule)", f"mimo obce. Dost vody k životu má dnes {n(q['alive_today'])} km, s plánem {n(k)} (podle pravidla vysychání {n(min(every))}–{n(max(every))})")),
                                  (f"{n(per, 1)} " + t("against", "proti") + f" {n(water, 1)}", t(f"mil. CZK a year for a km of living stream: opened pipe ({n(q['mil_a'][0] / k, 1)} to {n(q['mil_a'][2] / k, 1)} by price) against the water steps", f"mil. Kč ročně za km živého toku: odtrubnění ({n(q['mil_a'][0] / k, 1)} až {n(q['mil_a'][2] / k, 1)} podle ceny) proti krokům pro vodu"))]):
        y = 262 + i * 186
        s += text(x, y, 662, big, "num b", "font-size:64px", i=i + 1) + text(x, y + 76, 662, d, "", "font-size:27px", i=i + 1)
    s += text(x, 822, 662, t(f"A correction: about {n(q['small_alive_today_km'], -1)} of the {n(ALIVE)} km we count as living today run in pipes.", f"Oprava: asi {n(q['small_alive_today_km'], -1)} z {n(ALIVE)} km, které dnes počítáme jako živé, teče v potrubí."), "b", i=5)
    section("pipes", s, notes=t(f"The model sees the water, not the pipe, so these streams were counted as living although a pipe holds little life: a study of two streams in long culverts found 92 per cent fewer animals and half the kinds. We took every underground stretch over 50 metres on the state map, left out every one that comes within about 110 metres of houses anywhere along its course, and of the rest kept those of at least 150 metres that stay under 30 dry days with the plan under at least four of six drying rules: {q['chosen_runs']} pipes, {n(q['chosen_km'])} km. Then we looked at the ground. The state laser survey shows a channel along most of the course on 74 per cent of open brooks, but on 8 per cent of the pipes; those were dropped. In the six future climates {n(min(q['alive_futures']))} to {n(max(q['alive_futures']))} km of them still live; in the driest one a living kilometre costs about {n(q['mil_a'][1] / min(q['alive_futures']), 1)} million crowns a year, not much less than with the water steps. Opening costs {n(q['mil_a'][1])} million crowns a year, {n(q['invest_mil'][1], -1)} million to build, at 8 million a km, a figure derived from Prague prices of 2009 and therefore rough. Older Czech and Danish rural figures are lower, 1.5 to 3 million. Life came back only partly in the two streams in Auckland that were followed, and best where living water lay upstream. The pipe is often a main drain: the field drains must be led into the new bed, their nitrate still arrives, and the water is warmer until trees shade it. Povodí Moravy began to open two such brooks near Řečice in 2025. The list of all {q['chosen_runs']} places is in the repository, pipes_runs.csv.",
                                f"Model vidí vodu, ne potrubí, proto se tyto toky počítaly jako živé, i když v potrubí skoro nic nežije: studie dvou toků v dlouhých propustcích našla o 92 procent méně živočichů a polovinu druhů. Vzali jsme každý podzemní úsek státní mapy delší než 50 metrů, vyřadili každý, který kdekoli po délce přijde k zástavbě blíž než asi 110 metrů, a ze zbytku nechali ty aspoň 150 metrů dlouhé, které jsou s plánem aspoň při čtyřech ze šesti pravidel suché méně než 30 dní: {q['chosen_runs']} úseků, {n(q['chosen_km'])} km. Pak jsme se podívali na terén. Státní laserové měření ukazuje koryto na většině délky u 74 procent otevřených potoků, ale jen u 8 procent zatrubněných; ty jsme vyřadili. V šesti klimatických scénářích z nich zůstane živých {n(min(q['alive_futures']))} až {n(max(q['alive_futures']))} km; v nejsušším stojí živý kilometr asi {n(q['mil_a'][1] / min(q['alive_futures']), 1)} milionu korun ročně, o moc míň než u kroků pro vodu to není. Otevření stojí {n(q['mil_a'][1])} milionů korun ročně, {n(q['invest_mil'][1], -1)} milionů na stavbu, při 8 milionech za km; ta cena je odvozená z pražských cen roku 2009, tedy hrubá. Starší české a dánské údaje z volné krajiny jsou nižší, 1,5 až 3 miliony. Ve dvou sledovaných tocích v Aucklandu se život vrátil jen zčásti, nejlépe tam, kde byla živá voda výš po toku. Potrubí bývá hlavním odvodňovacím zařízením: drenáže se musí zaústit do nového koryta, jejich dusičnany přitékají dál a voda je teplejší, než ji zastíní stromy. Povodí Moravy začalo v roce 2025 otevírat dva takové potoky u Řečice. Seznam všech {q['chosen_runs']} míst je v repozitáři, pipes_runs.csv."),
            source=t("Photo, stream map and laser terrain: ČÚZK, CC BY 4.0. Model; prices 2024", "Snímek, mapa toků a výškopis: ČÚZK, CC BY 4.0. Model; ceny 2024"))


def winter():
    w = pd.read_csv(H + "winterwater/totals.csv")
    w = w[w.run == "obs"].set_index("case")
    c = C["winter river water into gravel plains"]
    s = header(S4, t("Winter rivers can fill the gravel under the plains", "Zimní průtoky mohou plnit štěrky pod rovinami"), t("A savings account for water: paid in from November to April, paid back over the year.", "Vodní spoření: vklad od listopadu do dubna, výběr po celý rok."))
    g = f'<rect x="0" y="120" width="1100" height="300" fill="#D8CBA8"/><path d="M0 250 Q300 215 560 190 Q800 225 1100 262 L1100 420 L0 420 Z" fill="{BLUE_L}"/><rect x="0" y="380" width="1100" height="40" fill="#8A7E6A"/>'
    g += f'<path d="M70 110 L240 110 L215 190 L95 190 Z" fill="{BLUE}"/><path d="M470 108 L690 108 L672 140 L488 140 Z" fill="{BLUE}"/>'
    g += f'<path d="M230 92 L478 92" stroke="{INK}" stroke-width="6" fill="none"/><path d="M478 80 L500 92 L478 104 Z" fill="{INK}"/>'
    g += "".join(f'<path d="M{x} 146 L{x} 184" stroke="{DEEP}" stroke-width="5"/><path d="M{x - 9} 180 L{x} 198 L{x + 9} 180 Z" fill="{DEEP}"/>' for x in (520, 580, 640))
    g += f'<path d="M860 330 Q520 360 262 210" stroke="{DEEP}" stroke-width="6" fill="none" stroke-dasharray="14 10"/><path d="M246 222 L240 196 L268 204 Z" fill="{DEEP}"/>'
    s += svg(128, 380, 1100, 420, g, t("River, soaking basin and gravel aquifer", "Řeka, vsakovací nádrž a štěrková zvodeň"))
    s += lab(148, 470, t("river", "řeka"), w=120, color=INK) + lab(400, 446, t("winter", "zima"), color=INK, w=160) + lab(720, 470, t("soaking basin", "vsakovací nádrž"), color=INK, w=300) + lab(760, 690, t("groundwater in gravel", "podzemní voda ve štěrku"), color=INK, w=360) + lab(230, 712, t("back to the river", "zpět do řeky"), color=INK, w=380)
    x = 1290
    a, lo, hi = w.loc["central"], w.loc["low"], w.loc["high"]
    for i, (big, d) in enumerate([(n(a.held_mean_mil_m3) + NB + t("mil. m³", "mil. m³"), t(f"held on average ({n(lo.held_mean_mil_m3)}–{n(hi.held_mean_mil_m3)}), through {n(a.basin_ha)} ha of basins", f"zadrženo v průměru ({n(lo.held_mean_mil_m3)}–{n(hi.held_mean_mil_m3)}) pomocí {n(a.basin_ha)} ha vsakovacích nádrží")),
                                  (n(a.summer_return_m3s, 1) + NB + "m³/s", t("flows back from July to September; the driest days get 1 on top of 18", "se vrací od července do září; nejsušší dny dostanou 1 k dnešním 18")),
                                  (n(c) + NB + t("mil. CZK", "mil. Kč"), t("a year at the average price of eleven such works abroad; Czech pilots cost far more", "ročně při průměrné ceně jedenácti staveb v zahraničí; české pilotní projekty jsou mnohem dražší"))]):
        y = 350 + i * 165
        s += text(x, y, 510, big, "num b", "font-size:60px", i=i + 1) + text(x, y + 68, 510, d, "", "font-size:26px", i=i + 1)
    section("winter", s, notes=t("In winter the big rivers carry water nobody needs. The plan takes 49 million cubic metres a winter, at each intake at most a quarter of what flows above the median and for the two rivers together about 5 per cent of it, and lets it soak into the gravel along the Morava, Bečva, Svratka, Dyje and Jevišovka. In six future climates it holds 31 to 36 million, so it hardly depends on the scenario. Káraný near Prague has done it since the 1960s. The price is the weakest number here: 24 US cents per cubic metre is the mean of eleven infiltration schemes abroad. Four fifths of the water comes back outside July to September, so a cubic metre in summer costs about 28 crowns, not 5.5. A single pilot should come first.",
                                 "V zimě teče velkými řekami voda, kterou nikdo nepotřebuje. Plán bere 49 milionů m³ za zimu, u každého odběru nejvýš čtvrtinu toho, co teče nad mediánem, a z obou řek dohromady asi 5 procent, a nechá ji vsáknout do štěrků podél Moravy, Bečvy, Svratky, Dyje a Jevišovky. V šesti klimatických scénářích udrží 31 až 36 milionů, na scénáři tedy skoro nezávisí. V Káraném u Prahy funguje umělá infiltrace od 60. let. Cena je tu nejslabší číslo: 24 amerických centů za m³ je průměr jedenácti vsakovacích staveb v zahraničí. Čtyři pětiny vody se vrátí mimo červenec až září, letní krychlový metr tedy stojí asi 28 korun, ne 5,5. Začít se má jedním pilotním místem."),
            source=t("Own calculation from daily flows and the gravel map. Price: Ross 2022 (search extract)", "Vlastní výpočet z denních průtoků a mapy štěrků. Cena: Ross 2022 (jen úryvek z vyhledávače)"))


def rivers():
    s = header(S4, t("Beyond eleven weirs lie 300 km of river for fish", "Za jedenácti jezy čeká na ryby 300 km řek"))
    s += picture("rivers", t("Map of rivers joined to the Danube today and with eleven weirs passable", "Mapa řek spojených s Dunajem dnes a po zprůchodnění jedenácti jezů"), 128, 262, 930)
    s += legend(128, 262, [("#1D4F78", t(f"joined to the Danube<br>today, {KM_DANUBE} km", f"dnes spojené<br>s Dunajem, {KM_DANUBE} km")), (ORANGE, t(f"with eleven weirs<br>passable, +{KM_WEIRS} km", f"po zprůchodnění<br>11 jezů, +{KM_WEIRS} km"))], True, 340, 14)
    x = 1130
    s += text(x, 284, 660, t("The same care for small streams", "Stejná péče o malé toky"), "tag")
    s += text(x, 326, 660, t(f"{n(2300)} km of straight streams get wood, stones, beavers and, for 330 km, a new bed.", f"{n(2300)} km napřímených toků dostane dřevo, kameny, bobry a na 330 km nové koryto."), i=2)
    s += text(x, 484, 660, n(23.5, 1) + NB + "m", "num b", "font-size:64px", i=3)
    s += text(x, 570, 660, t("is what the river falls at nine of the eleven weirs, read off the state laser survey", "měří dohromady spád na devíti z jedenácti jezů, podle státního laserového měření"), i=3)
    s += text(x, 682, 660, "2", "num b", "font-size:64px", i=4)
    s += text(x + 70, 690, 590, t("boulder ramps on the Morava are meant to let fish pass. Check that they do: all above depends on them.", "balvanité skluzy na Moravě už mají být pro ryby průchodné. Je třeba to ověřit, závisí na nich vše nad nimi."), i=4)
    s += text(x, 842, 660, t("Go from the mouth upwards: a weir counts only when all below it are open.", "Postupovat od ústí: jez se počítá, až když jsou průchodné všechny pod ním."), "b", i=5)
    section("rivers", s, notes=t("The count holds rivers with more than 50 square kilometres of catchment in the Czech part. Dots are barriers without a known fish pass, rings the eleven weirs of the plan, filled rings the two ramps. We checked the map against the state laser survey, which shows the water level on the day of the flight, and against aerial photos. Nine of the eleven weirs hold the water up, by 1.2 metres at Tvrdonice to 4.9 at Kroměříž-Strž. On the photos none of the nine shows a side channel for fish; a narrow pass inside a weir would not show. The lowest weir on the Kyjovka holds nothing back, so today's 102 km may be up to 135. The lowest weir on the Morava, at river kilometre 74 near Lanžhot, is missing on the current map. The laser saw hardly a step there, the photo shows a fall over the whole width, and the nature agency listed it as a priority in 2021. The ramp near Kopčany is what is left of a weir that was taken down; the one near Lanžhot was repaired in 2022 so that fish can pass. We know this only from search extracts of press notes and of that list. If the ramp near Lanžhot stops fish after all, only 140 km are joined in the end, if the one near Kopčany does, 154. Seven more weirs of an older map still show a step; we count three of them, gated outlets, as closed. If all stop fish, 218 km are joined in the end, if none does, 431. Weirs in Slovakia and Austria are not on our maps; the rivers there are drawn as open but not counted.",
                                 "Počítají se řeky s povodím nad 50 km² v české části. Tečky jsou překážky bez známého rybího přechodu, kroužky jedenáct jezů z plánu, vyplněné kroužky dva balvanité skluzy. Mapu jsme ověřili státním laserovým měřením, které ukazuje hladinu v den letu, a leteckými snímky. Devět z jedenácti jezů vodu vzdouvá, od 1,2 metru v Tvrdonicích po 4,9 metru na jezu Kroměříž-Strž. U žádného z devíti není na snímcích vidět obtokové koryto pro ryby; úzký přechod uvnitř jezu by vidět nebyl. Nejnižší jez na Kyjovce nezadržuje nic, dnešních 102 km tedy může být až 135. Nejnižší jez na Moravě, na říčním kilometru 74 u Lanžhota, na dnešní mapě chybí. Laser tam téměř žádný stupeň neviděl, na snímku ale voda padá přes celou šířku řeky a agentura ochrany přírody ho v roce 2021 uvedla mezi prioritami. Skluz u Kopčan zbyl po odstraněném jezu, skluz u Lanžhota byl v roce 2022 opraven tak, aby jím ryby propluly. Víme to jen z úryvků tiskových zpráv a téhož seznamu ve vyhledávači. Pokud ryby přece jen zastaví skluz u Lanžhota, bude nakonec spojeno jen 140 km, pokud skluz u Kopčan, 154 km. Stupeň má ještě sedm jezů ze starší mapy; tři z nich, hrazené výpusti, počítáme jako uzavřené. Pokud ryby zastaví všechny, bude nakonec spojeno 218 km, pokud žádný, 431 km. Jezy na Slovensku a v Rakousku na našich mapách nejsou; tamní řeky jsou zakreslené jako volné, ale nepočítají se."),
            source=t("Barriers: ZABAGED, DIBAVOD; ČÚZK terrain model and aerial photos; ramps: search extracts, Povodí Moravy 2022, AOPK 2021", "Překážky: ZABAGED, DIBAVOD; model terénu a snímky ČÚZK; skluzy: úryvky z vyhledávače, Povodí Moravy 2022, AOPK 2021"))


def banks():
    k = js("siting")
    rows = [(t("streams reshaped evenly everywhere, 2,300 km", "revitalizace toků rovnoměrně všude, 2 300 km"), k["streams_even"], ORANGE), (t("placed with care, 2,300 km", "na vybraných místech, 2 300 km"), k["streams_sited"], BLUE),
            (t(f"trees on every bare bank, {n(k['trees_room_km'], -1)} km", f"stromy na každém holém břehu, {n(k['trees_room_km'], -1)} km"), k["trees_everywhere"], ORANGE), (t(f"placed with care, {n(k['trees_km'], -1)} km", f"na vybraných místech, {n(k['trees_km'], -1)} km"), k["trees_sited"], BLUE)]
    s = header(S4, t("Wet banks and trees drink, so the place decides", "Mokré břehy a stromy pijí, proto rozhoduje místo"))
    X, W, top = 128, 620, max(r[1]["high"] for r in rows)
    s += text(X, 270, 900, t("Living small streams lost by the work itself, km", "Úbytek živých malých toků vlivem samotných zásahů, km"), "tag", f"color:{INK}")
    for i, (name, v, c) in enumerate(rows):
        y = 330 + i * 105 + (40 if i > 1 else 0)
        s += lab(X, y, name, w=700, color=INK) + box(X, y + 22, max(4, W * v["mean"] / top), 36, c, i, "0 4px 4px 0")
        s += svg(X, y + 22, W + 10, 36, f'<line x1="{W * max(v["low"], 0) / top:.0f}" y1="18" x2="{W * v["high"] / top:.0f}" y2="18" stroke="{INK}" stroke-width="3"/>', t("range over climates and rules", "rozpětí klimatických scénářů a pravidel"))
        s += lab(X + W * v["high"] / top + 18, y + 40, n(v["mean"]), color=INK, style="font-weight:600;")
    s += lab(X, 820, t("bar: mean; line: range over seven climates and six rules of drying", "pruh: průměr; čára: rozpětí sedmi klimatických scénářů a šesti pravidel vysychání"), w=850)
    x = 1080
    s += text(x, 290, 710, t(f"{n(k['trees_km'], -1)} of {n(k['trees_room_km'], -1)}" + NB + "km", f"{n(k['trees_km'], -1)} z {n(k['trees_room_km'], -1)}" + NB + "km"), "num b", "font-size:64px", i=3)
    s += text(x, 378, 710, t(f"of bare banks get trees and 2,300 km of streams their shape. In the right places that costs about {n(k['streams_sited']['mean'] + k['trees_sited']['mean'])} km of living streams, spread evenly {n(k['streams_even']['mean'] + k['trees_everywhere']['mean'] * k['trees_km'] / k['trees_room_km'], -1)}.", f"holých břehů dostane stromy a 2 300 km toků přírodě bližší tvar. Na správných místech tím ubude asi {n(k['streams_sited']['mean'] + k['trees_sited']['mean'])} km živých toků, při rovnoměrném rozložení {n(k['streams_even']['mean'] + k['trees_everywhere']['mean'] * k['trees_km'] / k['trees_room_km'], -1)} km."), "", "font-size:30px", i=3)
    s += text(x, 560, 710, t("What trees gave 16 Czech drying streams", "Co stromy daly 16 českým vysychavým tokům"), "tag", i=4)
    s += text(x, 604, 710, t("18 % more kinds of animals, phosphorus 0.12 instead of 0.43 mg/l, air over the bed 5 °C cooler on the hottest days. They dried for 40 days a year, bare ones for 82: perhaps chance, but no sign that trees add to drying.", "O 18 % víc druhů živočichů, fosfor 0,12 místo 0,43 mg/l, v nejteplejších dnech o 5 °C chladnější vzduch nad korytem. Suché byly 40 dní v roce, toky bez stromů 82: možná náhoda, ale nic neukazuje, že stromy vysychání zhoršují."), "", "font-size:28px", i=4)
    section("banks", s, notes=t(f"In the model a restored stream has a wide wet strip and new trees reach the groundwater, so both take water from the stream in summer. We assume that trees use about 90 millimetres a year more than grass; German measuring boxes gave 100 for beech and 150 for pine. The first 1,000 km of streams cost only {n(k['streams_steps']['1000'])} km of living streams, so the work begins there. The Czech field study did not find more drying with trees; its difference between 40 and 82 days is not significant with nine and seven streams. Our own look at 102 larger streams seen dry points the same way: they have fewer trees on their banks than others of their size. So our caution may be too great. The plan leaves out banks where a living stream could be lost and the valleys that return to the 1960s, where trees could take back two of the days won. Those banks can follow once loggers show what trees do there.",
                               f"V modelu má obnovený tok široký vlhký pás a nové stromy dosáhnou na podzemní vodu, takže obojí v létě bere toku vodu. Předpokládáme, že stromy spotřebují asi o 90 milimetrů ročně víc než tráva; německé lyzimetry naměřily u buku 100 a u borovice 150. Prvních 1 000 km toků stojí jen {n(k['streams_steps']['1000'])} km živých toků, proto se začne tam. Česká terénní studie větší vysychání se stromy nenašla; rozdíl mezi 40 a 82 dny není při devíti a sedmi tocích průkazný. Stejným směrem ukazuje i náš pohled na 102 větších toků, které někdo viděl suché: na březích mají méně stromů než jiné toky té velikosti. Naše opatrnost tak může být přehnaná. Plán vynechává břehy, kde by se mohl ztratit živý tok, a údolí, která se vracejí do stavu 60. let, protože tam by stromy mohly vzít dva získané dny zpět. Tyto břehy mohou přijít na řadu, až čidla ukážou, co tam stromy dělají."),
            source=t("Model; field study: Freshwater Biology 2026, doi 10.1111/fwb.70212", "Model; terénní studie: Freshwater Biology 2026, doi 10.1111/fwb.70212"))


def villages():
    d = ptab
    ax = Axis(0, 1, 0.025, 0.9, 60, 560, 500, 10)
    ly = lambda v: ax.Y0 - (np.log(v) - np.log(0.025)) / (np.log(0.9) - np.log(0.025)) * (ax.Y0 - ax.Y1)  # noqa: E731
    g = f'<line x1="60" x2="560" y1="{ly(.15):.0f}" y2="{ly(.15):.0f}" stroke="{ORANGE}" stroke-width="2" stroke-dasharray="8 6"/>'
    for a, b in zip(d.obs_a, d.obs_b):
        g += f'<path d="M60 {ly(a):.0f} L560 {ly(b):.0f}" stroke="{BLUE if b < a else ORANGE}" stroke-width="2" opacity="0.4"/>'
    ma, mb = d.obs_a.median(), d.obs_b.median()
    g += f'<path d="M60 {ly(ma):.0f} L560 {ly(mb):.0f}" stroke="{DEEP}" stroke-width="7"/>'
    nt = nutr
    s = header(S4, t("Less phosphorus in sewage has worked here before", "Méně fosforu ve splaškách tu už jednou pomohlo"))
    s += text(128, 270, 760, t("Phosphorus at 58 river sites, mg/l", "Fosfor na 58 říčních profilech, mg/l"), "tag", f"color:{INK}")
    s += svg(190, 310, 620, 520, g, t("Phosphorus before and after 2004", "Fosfor před rokem 2004 a po něm"))
    for v in (0.05, 0.15, 0.5):
        s += lab(236, 310 + ly(v), (t("limit ", "limit ") if v == 0.15 else "") + n(v, 2), align="right", color=ORANGE if v == 0.15 else MUTED)
    s += lab(250, 850, "2002–2004", align="center") + lab(750, 850, "2007–2008", align="center") + lab(770, 310 + ly(mb), t(f"median {n(mb, 2)}", f"medián {n(mb, 2)}"), color=DEEP, style="font-weight:600;")
    x = 1040
    s += text(x, 290, 750, t("What happened once", "Co se už jednou stalo"), "tag")
    s += text(x, 330, 750, t(f"Sewage works cut their phosphorus from {n(ptest['discharge_a'])} to {n(ptest['discharge_b'])} tonnes a year. It fell in the rivers at 54 of 58 sites, by a third. The model, never fitted to this, gives {pct(100 * (1 - ptest['median_ratio_model']))}: it is cautious.",
                             f"Čistírny snížily fosfor ze {n(ptest['discharge_a'])} na {n(ptest['discharge_b'])} tun ročně. V řekách klesl na 54 z 58 profilů, asi o třetinu. Model, který na to nebyl kalibrován, dává {pct(100 * (1 - ptest['median_ratio_model']))}: je opatrný."), "", "font-size:28px", i=2)
    s += text(x, 560, 750, t("What is left to do", "Co zbývá"), "tag")
    s += text(x, 600, 750, t(f"Dosing salts at places under 20,000 people: {n(signs['people_dosing'] / 1e6, 2)} million people, {n(C['phosphorus dosing at small plants'])} million CZK a year. Area over the legal limit: {pct(nt.loc[('today', 'central'), 'tp_expected'])}{NB}→{NB}{pct(nt.loc[('dosing', 'central'), 'tp_expected'])}, over the stricter limit for good state only {pct(nt.loc[('today', 'central'), 'tp_type'])}{NB}→{NB}{pct(nt.loc[('dosing', 'central'), 'tp_type'])}.",
                             f"Srážení v obcích do 20 000 obyvatel: {n(signs['people_dosing'] / 1e6, 2)} mil. obyvatel, {n(C['phosphorus dosing at small plants'])} mil. Kč ročně. Plocha nad limitem nařízení: {pct(nt.loc[('today', 'central'), 'tp_expected'])}{NB}→{NB}{pct(nt.loc[('dosing', 'central'), 'tp_expected'])}, nad přísnějším limitem dobrého stavu jen {pct(nt.loc[('today', 'central'), 'tp_type'])}{NB}→{NB}{pct(nt.loc[('dosing', 'central'), 'tp_type'])}."), "", "font-size:28px", i=3)
    s += text(x, 790, 750, t("Measure outflows first. Our list of the best 180 places is only twice as good as chance.", "Nejdřív změřit odtoky z čistíren. Náš seznam 180 nejlepších míst je jen dvakrát lepší než náhoda."), "", "font-size:28px", i=4)
    section("villages", s, notes=t("The left chart is measurement, each thin line one river site, the thick one the median. Discharge fell by 44 per cent when large works got phosphorus removal; two dry years at the end make the fall in the rivers look smaller. The model ranks the sites well by level, but it does not say well which site will improve most, so money should follow samples from the outflow, not our list. That fall came from large works, so for small ones it is a good sign and not a proof. Two limits are in use. The Czech decree allows a yearly mean of 0.15 milligrams in a river. The limit for good ecological state is stricter, 0.045 to 0.07 by the type of stream, and against it the plan changes little: fields and grassland give too much phosphorus even without people. Today works under 2,000 people have no phosphorus limit at all, those up to 10,000 people a mean of 3 milligrams per litre. The new European directive asks for phosphorus removal at works over 150,000 population equivalents and, in sensitive areas, over 10,000, so it will not reach most villages.",
                                   "Levý graf je měření, každá tenká čára jeden profil, silná je medián. Vypouštění kleslo o 44 procent, když velké čistírny dostaly odstraňování fosforu; dva suché roky na konci pokles v řekách zmenšují. Model dobře řadí profily podle úrovně, ale špatně říká, který se zlepší nejvíc, proto se peníze mají řídit vzorky z odtoků, ne naším seznamem. Ten pokles přinesly velké čistírny, pro malé je to tedy dobré znamení, ne důkaz. Limity jsou dva. Nařízení vlády připouští v řece roční průměr 0,15 miligramu. Limit dobrého ekologického stavu je přísnější, podle typu toku 0,045 až 0,07, a proti němu plán změní málo: příliš fosforu dávají i pole a louky. Čistírny do 2 000 EO dnes nemají pro fosfor žádný limit, čistírny do 10 000 EO průměr 3 miligramy na litr. Nová evropská směrnice o čištění městských odpadních vod chce odstraňování fosforu na čistírnách nad 150 000 ekvivalentních obyvatel (EO) a v citlivých oblastech nad 10 000 EO, většiny vesnic se tedy nedotkne."),
            source=t("Povodí Moravy open data; model. Share of area over 0.15 mg/l and over 0.045–0.07 mg/l by stream type", "Otevřená data Povodí Moravy; model. Podíl plochy nad 0,15 mg/l a nad 0,045–0,07 mg/l podle typu toku"))


def fields():
    a, k = json.load(open(H + "soils/field_ladder.json")), pd.read_csv(H + "soils/field_ladder.csv")
    s = header(S4, t("Soil care fixes nine bad fields in ten, grassed banks the rest", "Devět z deseti špatných polí spraví péče, zbytek meze"))
    k = k[k.bin <= 45]
    ax = Axis(0, 45, 0, 60, 70, 960, 480, 20)
    g = "".join(f'<line x1="70" x2="960" y1="{ax.Y(v):.0f}" y2="{ax.Y(v):.0f}" stroke="{RULE}" stroke-width="1"/>' for v in (0, 20, 40, 60))
    for c, col in (("today", ORANGE), ("care", GREY), ("all", BLUE)):
        g += f'<path d="{path(k.bin.values + 0.125, k[c].values, ax)}" fill="none" stroke="{col}" stroke-width="5"/>'
    g += f'<line x1="70" x2="960" y1="{ax.Y(9):.0f}" y2="{ax.Y(9):.0f}" stroke="{INK}" stroke-width="2" stroke-dasharray="7 6"/>'
    X, Y = 150, 330
    s += text(128, 280, 1000, t("Soil lost, tonnes per hectare a year, against share of arable land, worst first", "Ztráta půdy v t/ha za rok proti podílu orné půdy, od nejhorší"), "tag", f"color:{INK}")
    s += svg(X, Y, 980, 510, g, t("Soil loss of fields today, with care and with banks", "Ztráta půdy na polích dnes, s péčí a s mezemi"))
    for v in (0, 20, 40, 60):
        s += lab(X + 58, Y + ax.Y(v), str(v), align="right")
    for v in (0, 15, 30, 45):
        s += lab(X + ax.X(v), Y + 512, pct(v), align="center")
    s += lab(X + ax.X(9), Y + ax.Y(30), t("today", "dnes"), color=ORANGE, style="font-weight:600;")
    s += lab(X + ax.X(3.2), Y + ax.Y(17.5), t("with soil care", "s péčí o půdu"), color=INK, w=300)
    s += lab(X + ax.X(4.5), Y + ax.Y(2.7), t("with banks as well", "i s mezemi"), color=BLUE, style="font-weight:600;", w=300)
    s += lab(X + ax.X(44.6), Y + ax.Y(11.6), t("legal limit, 9", "limit vyhlášky, 9"), color=INK, align="right", w=260)
    x = 1250
    for i, (big, d) in enumerate([(n(a["care_ha"] + a["banks_ha"] + a["meadow_ha"], -3) + NB + "ha", t("of Czech fields get soil care: seed into residue, plus cover crops", "českých polí dostane péči: setí do mulče a meziplodiny")),
                                  (n(a["banks_km"], 0) + NB + "km", t(f"of grassed banks across the slope, on {n(a['banks_ha'], -3)} ha of long steep fields", f"travnatých mezí napříč svahem, na {n(a['banks_ha'], -3)} ha dlouhých prudkých polí")),
                                  (n(a["meadow_ha"], 0) + NB + "ha", t("to meadow, where even three banks are too few", "zatravnit, kde nestačí ani tři meze"))]):
        s += text(x, 285 + i * 205, 560, big, "num b", "font-size:72px", i=i + 2) + text(x, 370 + i * 205, 540, d, "", "font-size:28px", i=i + 2)
    section("fields", s, notes=t(f"Each of 98,426 field blocks was put on a ladder: nothing if it is under 9 tonnes, soil care if it is over, then one, two or three grassed banks across the slope, then meadow. Care alone leaves {n(a['over_after_care_ha'], -3)} hectares over the limit. They are 4 per cent of the arable land and lose 16 per cent of the soil. A bank ends the run of the water, so half a slope loses about a third less. The banks cost 36 million crowns a year. All this holds if care stops 70 per cent of the loss, as on Austrian plots. If it stops only 38 per cent, 3,700 km of banks and 28,000 hectares of meadow are needed. Banks alone, without care, would be cheaper on many long slopes but keep less soil. Meadow is a cure for soil, not for streams: in the model it adds a little to the dry days.",
                                 f"Každý z 98 426 půdních bloků prošel stejným postupem: nic, je-li pod 9 tunami; péče o půdu, je-li nad nimi; pak jedna, dvě nebo tři travnaté meze napříč svahem; nakonec zatravnění. Samotná péče nechá nad limitem {n(a['over_after_care_ha'], -3)} hektarů. Jsou to 4 procenta orné půdy a 16 procent ztráty. Mez přeruší odtok vody, takže poloviční svah ztrácí asi o třetinu méně. Meze stojí 36 milionů korun ročně. Platí to, pokud péče zastaví 70 procent ztráty jako na rakouských plochách. Zastaví-li jen 38 procent, je potřeba 3 700 km mezí a 28 000 hektarů luk. Samotné meze bez péče by byly na mnoha dlouhých svazích levnější, ale udržely by méně půdy. Louka léčí půdu, ne potoky: v modelu suchých dní mírně přidá."),
            source=t("Own calculation (RUSLE, 25 m); effect of care: Klik and Rosner 2020", "Vlastní výpočet (RUSLE, 25 m); účinek péče: Klik a Rosner 2020"))


# ------------------------------------------------------------------ 5 what it brings
def report():
    nt = nutr.tp_expected
    v = lambda c, e="central": nt.loc[(c, e)]  # noqa: E731
    pa = ponds.alive_km
    soil = 8.858
    rows = [(t("Sign", "Znak"), t("Measure", "Měřítko"), t("Today", "Dnes"), t("With the plan", "S plánem"), t("Weak to strong effect", "Slabý až silný účinek")),
            (t("Water", "Voda"), t("living small streams, km (1960s: " + n(ALIVE60) + ")", "živé malé toky, km (60. léta: " + n(ALIVE60) + ")"), n(ALIVE), n(ALIVEP + pa["central"]), f"{n(EFFL['alive'] + pa['low'])} – {n(EFFH['alive'] + pa['high'])}"),
            ("", t("dry days in the core area (1960s: " + n(FOC["ref60"]) + ")", "suché dny v jádrovém území (60. léta: " + n(FOC["ref60"]) + ")"), n(FOC["today"]), n(FOC["dry"]), f"{n(EFFL['focus'])} – {n(EFFH['focus'])}"),
            (t("Purity", "Čistota"), t("area over the legal phosphorus limit, 0.15 mg/l", "plocha nad limitem fosforu 0,15 mg/l"), pct(v("today")), pct(v("plan")), f"{pct(v('plan', 'low'))} – {pct(v('plan', 'high'))}"),
            ("", t("area over the nitrate limit", "plocha nad limitem dusičnanů"), pct(nutr.no3_expected[("today", "central")]), pct(nutr.no3_expected[("plan", "central")]), f"{pct(nutr.no3_expected[('plan', 'low')])} – {pct(nutr.no3_expected[('plan', 'high')])}"),
            (t("Soil", "Půda"), t("loss from arable land, t/ha a year", "ztráta z orné půdy, t/ha za rok"), n(soil, 1), n(soil * signs["soil_left_central"], 1), f"{n(soil * signs['soil_left_low'], 1)} – {n(soil * signs['soil_left_high'], 1)}"),
            (t("Room", "Prostor"), t("river joined to the Danube, km", "řeky spojené s Dunajem, km"), n(KM_DANUBE), n(KM_DANUBE + KM_WEIRS), f"{n(KM_RANGE[0])}{NB}–{NB}{n(KM_RANGE[1])}"),
            (t("Floods", "Povodně"), t("usual yearly peak at the mouth, m³/s", "obvyklé roční maximum u ústí, m³/s"), n(js("full_today")["peak"]), n(js("full_health")["peak"]), t("no change", "beze změny")),
            (t("Life", "Život"), t("water bodies in good state", "vodní útvary v dobrém stavu"), pct(12), t("not predicted", "nepředpovídáme"), t("follows with years of delay", "projeví se až po letech"))]
    s = header(S5, t("Four of the five signs improve, floods stay the same", "Čtyři z pěti znaků se zlepší, povodně zůstanou"))
    s += table(rows, [160, 660, 200, 270, 330], 128, 270, 1664, 28, align="llrrr")
    section("report", s, notes=t(f"Weak to strong effect means that every measure works at the lower or the upper end of what studies report, with the same amounts and the same money. The river length is lowest if the ramp near Lanžhot stops fish and highest if every old weir lets them pass. Against the stricter limit for good state the phosphorus share falls only from 88 to 84 per cent. For phosphorus the numbers are the expected share of the area when the error of each single prediction, a factor of two, is taken into account. The ponds are added to the living streams. Without the streams that run in pipes the count is about {n(ALIVE - PIPES['small_alive_today_km'], -1)} km today and {n(ALIVEP + pa['central'] - PIPES['small_alive_plan_km'] + PIPES['alive_km'], -1)} with the plan, opened pipes included. Living streams are counted with the main rule of drying; under twelve rules the whole plan wins {n(RLO)} to {n(RHI)} km of them, ponds not counted. If all effects are weak, the average over all streams stays at today's 120 days and only the chosen streams gain. Floods are a warning: soaked ground does not hold back a great flood, so opened flood plains must be placed where they protect towns. We do not predict the ecological state: it depends on poisons, on what can migrate back and on time. Studies see fish react within a few years, insects later.",
                                 f"Slabý až silný účinek znamená, že každé opatření působí na dolním nebo horním okraji toho, co uvádějí studie, při stejných množstvích a penězích. Délka řek je nejnižší, pokud ryby zastaví skluz u Lanžhota, a nejvyšší, pokud projdou všemi starými jezy. Proti přísnějšímu limitu dobrého stavu klesne podíl plochy s nadbytkem fosforu jen z 88 na 84 procent. U fosforu jde o očekávaný podíl plochy se započtenou chybou jednotlivých předpovědí, tedy až dvojnásobnou odchylkou. K živým tokům jsou přičteny rybníky. Bez toků vedených potrubím je jich dnes asi {n(ALIVE - PIPES['small_alive_today_km'], -1)} km a s plánem {n(ALIVEP + pa['central'] - PIPES['small_alive_plan_km'] + PIPES['alive_km'], -1)} km i s těmi odtrubněnými. Živé toky jsou počítané s hlavním pravidlem vysychání; při dvanácti pravidlech jich celý plán získá {n(RLO)} až {n(RHI)} km bez rybníků. Při slabých účincích zůstane průměr všech toků na dnešních 120 dnech a získají jen vybrané toky. Povodně jsou varování: nasáklá půda velkou povodeň nezadrží, otevřené nivy proto musí ležet tam, kde chrání města. Ekologický stav nepředpovídáme: závisí na nebezpečných látkách, na tom, co se může vrátit, a na čase. Ryby podle studií reagují během několika let, hmyz později."),
            source=t(f"Model, climate of 2011–2025; about {n(PIPES['small_alive_today_km'], -1)} km of the living streams run in pipes; nutrients: relation fitted to 253 streams", f"Model, klima let 2011–2025; asi {n(PIPES['small_alive_today_km'], -1)} km živých toků vede potrubím; živiny: vztah odvozený z 253 toků"))


def versions():
    r = pd.read_csv(R + "robust.csv")
    r = r[r.plan == "health"].set_index("set")
    nm = dict(main=t("main version", "hlavní verze"), split=t("fitted to other years", "kalibrovaná na jiné roky"), norain=t("no path for heavy rain", "bez rychlého odtoku přívalů"), older=t("older fit", "starší kalibrace"))
    lo, hi = (r.focus_today - r.focus_plan).min(), (r.focus_today - r.focus_plan).max()
    s = header(S5, t(f"The gain of {n(lo)} to {n(hi)} days holds in four versions of the model", f"Zisk {n(lo)} až {n(hi)} dní platí ve čtyřech verzích modelu"))
    x0, x1 = 60, 110
    X = lambda v: 560 + (v - x0) / (x1 - x0) * 1000  # noqa: E731
    s += text(128, 270, 1400, t("Dry days a year in the core area", "Suché dny v roce v jádrovém území"), "tag", f"color:{INK}")
    g = "".join(f'<line x1="{X(v) - 540:.0f}" x2="{X(v) - 540:.0f}" y1="0" y2="400" stroke="{RULE}" stroke-width="1"/>' for v in range(x0, x1 + 1, 10))
    for i, k in enumerate(nm):
        q, y = r.loc[k], 50 + i * 100
        a, b, c = (X(q[z]) - 540 for z in ("focus_1960s", "focus_plan", "focus_today"))
        g += f'<line x1="{b:.0f}" x2="{c:.0f}" y1="{y}" y2="{y}" stroke="{BLUE_L}" stroke-width="10"/><line x1="{a:.0f}" x2="{a:.0f}" y1="{y - 26}" y2="{y + 26}" stroke="{INK}" stroke-width="5"/>'
        g += f'<circle cx="{c:.0f}" cy="{y}" r="14" fill="{ORANGE}" stroke="{PAPER}" stroke-width="3"/><circle cx="{b:.0f}" cy="{y}" r="14" fill="{BLUE}" stroke="{PAPER}" stroke-width="3"/>'
        s += lab(128, 340 + y, nm[k], w=400, color=INK)
    s += svg(540, 340, 1100, 410, g, t("Today, plan and 1960s in four model versions", "Dnešek, plán a 60. léta ve čtyřech verzích modelu"))
    for v in range(x0, x1 + 1, 10):
        s += lab(X(v), 770, str(v), align="center")
    s += legend(600, 290, [(ORANGE, t("today", "dnes")), (BLUE, t("with the plan", "s plánem")), (INK, t("1960s", "60. léta"))], False, 900, 40)
    s += text(128, 815, 1660, t(f"Full return is less certain: {n(r.km_back.min(), 0)} to {n(r.km_back.max(), 0)} km get back nine tenths of the loss, about {n(SK5, -1)} km if pools soak as slowly as common ponds. Living streams won: {n((r.alive_plan - r.alive_today).min())} to {n((r.alive_plan - r.alive_today).max())} km.",
                                f"Úplný návrat je méně jistý: devět desetin ztráty se napraví na {n(r.km_back.min(), 0)} až {n(r.km_back.max(), 0)} km, asi na {n(SK5, -1)} km, když tůně vsakují pomalu jako běžné rybníčky. Získané živé toky: {n((r.alive_plan - r.alive_today).min())} až {n((r.alive_plan - r.alive_today).max())} km."), i=5)
    section("robust", s, notes=t(f"The plan was tuned with one set of parameters. Three other sets, fitted to other years or without one of the runoff paths, were then given the same plan. They disagree about how dry today is in a single catchment, by four to five days, but agree on what the plan wins. A plan tuned to one model always looks a little better in that model, which is why we quote the range. With weak effects of the measures the full return shrinks further. Under other rules of drying, tested apart, at least {n(RFO, -1)} km come back.",
                                 f"Plán byl vyladěn s jednou sadou parametrů. Tři jiné sady, kalibrované na jiné roky nebo bez jedné z cest odtoku, pak dostaly stejný plán. Liší se o čtyři až pět dní v tom, jak suché je dnes jednotlivé povodí, ale shodnou se na tom, co plán získá. Plán vyladěný na jeden model v něm vždy vypadá o něco lépe, proto uvádíme rozpětí. Při slabém účinku opatření se úplný návrat dál zmenší. Při jiných pravidlech vysychání, zkoušených zvlášť, se vrátí aspoň {n(RFO, -1)} km."),
            source=MODEL)


def future():
    rows = []
    re = pd.read_parquet("data/model/reaches.parquet").set_index("rid")
    sm = re.strahler <= 2
    km = re.length_m[sm] / 1000
    for i in range(6):
        if not os.path.exists(R + f"full_fut{i}_health_reaches.parquet"):
            print("MISSING future run", i)
            continue
        d = {k: pd.read_parquet(R + f"full_fut{i}_{k}_reaches.parquet").dry_base.reindex(re.index)[sm] for k in ("today", "health")}
        rows.append((i, *(float((v * km).sum() / km.sum()) for v in d.values()), *(float(km[v <= 30].sum()) for v in d.values())))
        m = ((d["health"] * km).groupby(re.uid[sm]).sum() / km.groupby(re.uid[sm]).sum()).reindex(range(NC)).values
        rows[-1] += (float(Z["km"][F & (m <= Z["today"] - 0.9 * 0.98 * (Z["today"] - Z["ref60"]))].sum()),)
        m = ((d["today"] * km).groupby(re.uid[sm]).sum() / km.groupby(re.uid[sm]).sum()).reindex(range(NC)).values
        rows[-1] += (float(Z["km"][F & (m <= Z["today"] - 0.9 * 0.98 * (Z["today"] - Z["ref60"]))].sum()),)
    f = pd.DataFrame(rows, columns=["i", "now", "plan", "alive_now", "alive_plan", "back", "back_without"]).sort_values("now")
    f.to_csv(R + "health_futures.csv", index=False)
    mm = pd.read_csv("data/results/measure_models.csv")
    lo, hi = n((f.now - f.plan).min()), n((f.now - f.plan).max())
    s = header(S5, t(f"In every future the plan wins {lo} to {hi} days, no more", f"V každém klimatu plán získá {lo} až {hi} dní, víc ne"))
    s += text(128, 300, 1000, t("Dry days a year in all small streams, 2041–2070", "Suché dny v roce na všech malých tocích, 2041–2070"), "tag", f"color:{INK}")
    x0, x1 = 50, 190
    X = lambda v: (v - x0) / (x1 - x0) * 900 + 20  # noqa: E731
    g = "".join(f'<line x1="{X(v):.0f}" x2="{X(v):.0f}" y1="0" y2="450" stroke="{RULE}" stroke-width="1"/>' for v in range(60, 191, 20))
    g += f'<line x1="{X(NOW):.0f}" x2="{X(NOW):.0f}" y1="0" y2="450" stroke="{INK}" stroke-width="3" stroke-dasharray="8 6"/>'
    for k, q in enumerate(f.itertuples()):
        y = 40 + k * 74
        g += f'<line x1="{X(q.plan):.0f}" x2="{X(q.now):.0f}" y1="{y}" y2="{y}" stroke="{BLUE_L}" stroke-width="10"/><circle cx="{X(q.now):.0f}" cy="{y}" r="14" fill="{ORANGE}" stroke="{PAPER}" stroke-width="3"/><circle cx="{X(q.plan):.0f}" cy="{y}" r="14" fill="{BLUE}" stroke="{PAPER}" stroke-width="3"/>'
        s += lab(128, 370 + y, t(f"climate model {k + 1}", f"klimatický model {k + 1}"), w=260, color=INK)
    s += svg(400, 370, 950, 455, g, t("Dry days in six climates with and without the plan", "Suché dny v šesti klimatických scénářích s plánem a bez něj"))
    for v in range(60, 191, 20):
        s += lab(400 + X(v), 845, str(v), align="center")
    s += legend(400, 335, [(ORANGE, t("without the plan", "bez plánu")), (BLUE, t("with the plan", "s plánem")), (INK, t("today", "dnes"))], False, 900, 40)
    x = 1420
    s += text(x, 290, 380, n((f.alive_plan - f.alive_now).min()) + "–" + n((f.alive_plan - f.alive_now).max()) + NB + "km", "num b", "font-size:46px", i=2)
    s += text(x, 352, 372, t("of streams more stay alive than without the plan", "toků zůstane živých navíc proti stavu bez plánu"), "", "font-size:27px", i=2)
    s += text(x, 660, 380, f"{int((f.back > 0.5 * FKM).sum())}{NB}{t('of', 'ze')}{NB}6", "num o", "font-size:46px", i=4)
    s += text(x, 722, 372, t(f"climates returns the {n(FKM, 0)} km to the 1960s, mostly even without the plan. In the other five {n(f.back.sort_values().iloc[0], 0)} to {n(f.back.sort_values().iloc[-2], 0)} km return.", f"scénářů vrátí {n(FKM, 0)} km do stavu 60. let, většinou i bez plánu. V ostatních pěti se vrátí {n(f.back.sort_values().iloc[0], 0)} až {n(f.back.sort_values().iloc[-2], 0)} km."), "", "font-size:27px", i=4)
    s += text(x, 465, 380, n(f.alive_plan.min()) + "–" + n(f.alive_plan.max()), "num o", "font-size:46px", i=3)
    s += text(x, 527, 372, t(f"km alive in all, {n(ALIVE)} today. Mostly the plan only slows the loss.", f"živých km celkem, dnes {n(ALIVE)}. Plán ztrátu většinou jen zpomalí."), "", "font-size:27px", i=3)
    section("future", s, notes=t("All six runs count on small pools that soak fast. Six climate runs were chosen to span the range of 68, from much drier to far wetter. Orange is today's land and water use in that climate, blue the same climate with the whole plan. The gain is steady because most of what the plan does is to let more rain into the ground. In the wettest future most of the core returns by itself; in the others the plan adds up to 250 km to the few that return anyway. In the driest future the streams end far below today even with the plan. That is the honest limit: the plan buys time and refuges, the rest is decided by emissions.",
                                 "Všech šest běhů počítá s tůněmi, které rychle vsakují. Šest klimatických běhů bylo vybráno tak, aby pokryly rozpětí všech 68, od mnohem suššího po mnohem vlhčí. Oranžová je dnešní krajina a užívání vody v daném klimatu, modrá totéž s celým plánem. Zisk je stálý, protože plán hlavně pouští víc deště do země. V nejvlhčím scénáři se většina jádrového území vrátí sama; v ostatních přidá plán až 250 km k těm málo, které se vrátí tak jako tak. V nejsušším scénáři na tom budou toky i s plánem mnohem hůř než dnes. Je třeba to říct otevřeně: plán získá čas a útočiště, o zbytku rozhodnou emise."),
            source=t("Model with six CMIP6 runs; land and water use of today", "Model se šesti běhy CMIP6; dnešní krajina a užívání vody"))


def money():
    s = header(S5, t(f"The plan costs {n(YLO / 1000, 1)} to {n(YHI / 1000, 1)} billion crowns a year", f"Plán stojí {n(YLO / 1000, 1)} až {n(YHI / 1000, 1)} mld. korun ročně"))
    part = [("water", t("water in streams and ground", "voda v tocích a v zemi"), BLUE), ("soil", t("soil care", "péče o půdu"), "#8A7650"), ("shape", t("room for rivers", "prostor pro řeky"), DEEP), ("sewage", t("phosphorus dosing", "srážení fosforu"), ORANGE), ("shade", t("trees on banks", "stromy na březích"), "#5F7F5A"), ("nitrate", t("drain outlets", "drenáže"), GREY)]
    s += text(128, 270, 900, t("Million CZK a year", "Mil. Kč ročně"), "tag", f"color:{INK}")
    top = costs.mil_a_central.max()
    for i, (k, nm, c) in enumerate(sorted(part, key=lambda q: -costs.mil_a_central[q[0]])):
        v, y = costs.mil_a_central[k], 320 + i * 82
        s += lab(128, y + 18, nm, w=420, color=INK) + box(540, y, 440 * v / top, 38, c, i, "0 4px 4px 0") + lab(540 + 440 * v / top + 14, y + 19, n(v), color=INK, style="font-weight:600;")
    x = 1180
    for i, (big, d) in enumerate([(n(YEAR / 1000, 1), t("billion CZK is the sum of the usual prices. Expect more: they mostly miss upwards.", "mld. Kč je součet obvyklých cen. Čekejte víc, ceny bývají podhodnocené.")),
                                  (n(INV / 1000), t(f"billion CZK has to be invested once ({n(ILO / 1000)}–{n(IHI / 1000)}); the yearly sum holds it already", f"mld. Kč je třeba jednorázově investovat ({n(ILO / 1000)}–{n(IHI / 1000)}); v roční částce už jsou")),
                                  (n(round(YLO / 3.08, -2)) + "–" + n(round(YHI / 3.08, -2)), t("CZK a year for each person living in the basin", "Kč ročně na každého obyvatele povodí"))]):
        y = 300 + i * 185
        s += text(x, y, 610, big, "num" + (" b" if i == 2 else ""), "font-size:72px", i=i + 2) + text(x, y + 84, 610, d, "", "font-size:28px", i=i + 2)
    section("cost", s, notes=t(f"Soil care costs most because it needs money every year and touches a third of the arable land; over the long run it pays back in soil. The yearly sum spreads investments over their life at three per cent interest. The range comes from 20,000 draws in which the prices vary on their own between low and high; if all of them were low or all high at once, the sum would run from 0.7 to {n(cost.mil_a_high.sum() / 1000, 1)} billion. Room for rivers is mostly the flood plain: 5,000 hectares opened again cost {n(C["flood plain opened"])} million a year, of the {n(costs.mil_a_central["shape"])}, and {n(cost.invest_mil_central["flood plain opened"] / 1000, 1)} billion to build. 3.08 million people live in the basin, foreign parts included. Bringing streams back and keeping them alive takes {n(CF + CL)} million of the sum. For comparison: the draft plans of the whole Czech Danube basin hold 59 billion CZK for six years, that is almost ten billion a year.",
                               f"Nejdražší je péče o půdu, protože stojí peníze každý rok a týká se třetiny orné půdy; dlouhodobě se vrací v zachované půdě. Roční částka rozkládá investice na dobu životnosti při úroku tři procenta. Rozpětí vychází z 20 000 náhodných výběrů, v nichž se ceny pohybují nezávisle mezi nízkou a vysokou; kdyby byly všechny naráz nízké, nebo všechny vysoké, vyšlo by 0,7 až {n(cost.mil_a_high.sum() / 1000, 1)} miliardy. Prostor pro řeky je hlavně niva: znovu otevřít 5 000 hektarů stojí {n(C["flood plain opened"])} milionů ročně z {n(costs.mil_a_central["shape"])} a {n(cost.invest_mil_central["flood plain opened"] / 1000, 1)} miliardy na výstavbu. V povodí žije 3,08 milionu lidí včetně zahraničních částí. Na návrat a udržení živých toků připadá ze součtu {n(CF + CL)} milionů. Pro srovnání: návrhy plánů celého českého povodí Dunaje počítají na šest let s 59 miliardami Kč, tedy skoro deseti miliardami ročně."),
            source=t("Unit prices 2024 from Czech programmes, studies and tenders; own amounts. Without heating and extra cleaning at large works", "Jednotkové ceny 2024 z českých programů, studií a zakázek; vlastní množství. Bez topení a čtvrtého stupně velkých čistíren"))


def payback():
    q = pd.read_csv(R + "payback.csv").set_index("effect")
    a = q.loc["central"]
    s = header(S5, t("Soil care, the dearest part, may pay for itself", "Péče o půdu, nejdražší část, se může zaplatit sama"))
    s += text(128, 270, 900, t("Million CZK a year", "Mil. Kč ročně"), "tag", f"color:{INK}")
    top = 3800
    for i, (k, parts) in enumerate([(t("Cost of soil care on every field over 9 t/ha", "Náklady na péči na každém poli nad 9 t/ha"), [(a.cost_mil, "#8A7650")]),
                                    (t("Value of the topsoil that stays", "Hodnota ornice, která zůstane"), [(a.topsoil_mil, BLUE)]),
                                    (t("With repairs that are no longer needed", "I s opravami, které nebudou potřeba"), [(a.topsoil_mil, BLUE), (a.repairs_mil, BLUE_L)])]):
        y, x = 340 + i * 130, 128
        s += lab(128, y, k, w=900, color=INK)
        for v, c in parts:
            w = 960 * v / top
            s += box(x, y + 24, w - 3, 44, c, i, "0 4px 4px 0")
            x += w
        s += lab(x + 14, y + 46, n(round(sum(v for v, _ in parts), -1)), color=INK, style="font-weight:600;")
    x = 1230
    s += text(x, 300, 560, n(a.kept_mil_t, 1) + NB + t("mil. t", "mil. t"), "num b", "font-size:80px", i=3) + text(x, 396, 560, t("of soil a year stay on the fields, about half of what leaves them today", "půdy ročně zůstane na polích, asi polovina dnešní ztráty"), i=3)
    s += text(x, 560, 560, "201" + NB + t("CZK", "Kč"), "num", "font-size:80px", i=4) + text(x, 656, 560, t("is what the Ministry of Agriculture counts for a lost tonne of topsoil, and 655 more for repairs", "počítá Ministerstvo zemědělství za tunu ztracené ornice a dalších 655 za opravy"), i=4)
    s += text(128, 770, 1000, t("The farmer carries the cost, the village below gets the benefit. That gap is what a subsidy or a rule has to close.", "Náklady nese zemědělec, užitek má vesnice pod polem. Tento rozdíl má vyrovnat dotace nebo pravidlo."), i=5)
    section("payback", s, notes=t(f"The ministry's report of 2018 gives 20.9 million tonnes of soil lost a year in the country and 17.9 billion crowns of damage, 4.2 of it as topsoil. We used the same value per tonne. With weak effects of soil care {n(q.kept_mil_t['low'], 1)} million tonnes stay, with strong ones {n(q.kept_mil_t['high'], 1)}; then the topsoil alone is worth {n(q.topsoil_mil['low'])} to {n(q.topsoil_mil['high'])} million a year. The cost can be anything from nothing to 2.8 billion, depending on yields. Prices of the damage were not raised to today's level.",
                                  f"Zpráva ministerstva z roku 2018 uvádí ztrátu 20,9 milionu tun půdy ročně v celé zemi a škodu 17,9 miliardy korun, z toho 4,2 v ornici. Použili jsme stejnou hodnotu na tunu. Při slabém účinku péče zůstane {n(q.kept_mil_t['low'], 1)} milionu tun, při silném {n(q.kept_mil_t['high'], 1)}; samotná ornice má pak cenu {n(q.topsoil_mil['low'])} až {n(q.topsoil_mil['high'])} milionů ročně. Náklady mohou být od nuly do 2,8 miliardy podle výnosů. Ceny škod nejsou převedeny na dnešní úroveň."),
            source=t("Ministry of Agriculture, report on soil 2018; own calculation of soil loss", "Ministerstvo zemědělství, zpráva Půda 2018; vlastní výpočet ztráty půdy"))


def draftplan():
    s = header(S5, t("The official draft pays for sewage, hardly for rivers", "Úřední návrh platí hlavně čistírny, řeky skoro ne"))
    a = [(t("sewage and point sources", "splašky a bodové zdroje"), 77, ORANGE), (t("one reservoir", "jedna nádrž"), 20, "#7A5A3A"), (t("rivers and fish passage", "řeky a rybí přechody"), 3, DEEP)]
    tot = {k: float(costs.mil_a_central[k]) for k in costs.index}
    b = [(t("phosphorus dosing", "srážení fosforu"), tot["sewage"], ORANGE), (t("water", "voda"), tot["water"], BLUE), (t("soil and drains", "půda a drenáže"), tot["soil"] + tot["nitrate"], "#8A7650"), (t("rivers and trees", "řeky a stromy"), tot["shape"] + tot["shade"], DEEP)]
    for j, (nm, rows) in enumerate([(t("Draft plan of the whole Czech Danube basin 2027–2033, 59 billion CZK", "Návrh plánu celého českého povodí Dunaje 2027–2033, 59 mld. Kč"), a), (t("Plan of this study, by yearly cost", "Plán této studie podle ročních nákladů"), b)]):
        y, x, S_ = 330 + j * 215, 128, sum(r[1] for r in rows)
        s += lab(128, y - 28, nm, w=1500, color=INK, style="font-weight:600;")
        for i, (k, v, c) in enumerate(rows):
            w = 1664 * v / S_
            s += box(x, y, w - 3, 74, c, i)
            if w > 14.5 * (len(k) + 6):
                s += lab(x + 16, y + 38, f"{pct(100 * v / S_)} {k}", color="#FFFFFF", w=w - 24, style="font-weight:600;")
            else:
                left = x < 900
                s += (lab(x + 16, y + 38, pct(100 * v / S_), color="#FFFFFF", style="font-weight:600;") if w > 90 else "") + lab(x if left else x + w - 4, y + 96, (k if w > 90 else f"{pct(100 * v / S_)} {k}"), align="left" if left else "right", color=INK, w=460)
            x += w
    for i, (h, d) in enumerate([(t("Goals given up", "Opuštěné cíle"), t("For 231 of 279 water bodies the draft sets a lower goal.", "Pro 231 z 279 útvarů stanoví návrh méně přísný cíl.")),
                                (t("No sum for fields", "Pole bez částky"), t("Measures on farmland are named, but carry no money.", "Opatření na zemědělské půdě jsou uvedena, ale bez peněz.")),
                                (t("Half the money for rivers", "Poloviční peníze na řeky"), t("1.6 billion CZK instead of 3.4 in the plan in force.", "1,6 mld. Kč místo 3,4 v platném plánu."))]):
        s += text(128 + i * 570, 745, 500, h, "tag o", i=i + 4) + text(128 + i * 570, 785, 500, d, "", "font-size:28px", i=i + 4)
    section("draftplan", s, notes=t("Both bars show shares, not sums: the draft covers a larger area and six years of investment, ours is a yearly cost with upkeep. Sewage works matter, and this study agrees: phosphorus from people is the largest source. But most of that money goes into pipes and new works rather than into the cheap dosing at small ones. The Vlachovice reservoir helps the supply of drinking water, not small streams. Money for rivers and fish passage halves against the plan in force, in which one of sixteen fish passes was finished by 2024.",
                                    "Oba pruhy ukazují podíly, ne částky: návrh platí pro větší území a šest let investic, náš plán je roční náklad i s údržbou. Čistírny jsou důležité a tato studie souhlasí: fosfor od lidí je největší zdroj. Většina peněz ale jde do kanalizací a nových čistíren, ne do levného srážení na malých. Nádrž Vlachovice pomůže zásobování pitnou vodou, ne malým tokům. Peníze na řeky a rybí přechody klesají na polovinu proti platnému plánu, z něhož byl do roku 2024 dokončen jeden rybí přechod ze šestnácti."),
            source=t("Draft plan of the Czech Danube basin 2027–2033 (November 2026), own sums", "Návrh Národního plánu povodí Dunaje 2027–2033 (listopad 2026), vlastní součty"))


# ------------------------------------------------------------------ 6 how to begin
SIX = valleys[(valleys.abroad < 0.3) & (valleys.catchments >= 3)].sort_values("km", ascending=False).head(6)
SITES = pd.read_csv(R + "logger_sites.csv")
CH = pd.read_csv(R + "cheaper.csv").query("area == 'six groups'").set_index(["case", "target"])        # less than a full return, cost and gain
SK = pd.read_csv(R + "soaking.csv").set_index(["case", "mm_a_day"])        # the plan with pools that soak slower
SK5, SKN, SKC = float(SK.km90["fixed", 5]), float(SK.km90["chosen anew", 5]), float(SK.cost["chosen anew", 5] - SK.cost["fixed", 5])
WK = pd.read_csv(R + "weakest.csv", dtype={"case": str}).set_index(["measure", "case"]).share_won               # one effect at a time at its weak or strong end
LOG, LOGT = js("loggers"), pd.read_csv(R + "loggers.csv")                # what a verdict from loggers needs


def start():
    v = SIX
    share = v.km.sum() / valleys.km.sum()
    s = header(S6, t(f"Begin in six groups of valleys: {pct(100 * share)} of the streams that return", f"Začít v šesti skupinách údolí: {pct(100 * share)} toků, které se vrátí"))
    rows = [(t("Streams", "Toky"), t("Small streams, km", "Malé toky, km"), t("Dry days: today → plan (1960s)", "Suché dny: dnes → plán (60. léta)"), t("Mil. CZK a year", "Mil. Kč ročně"), t("Main steps", "Hlavní kroky"))]
    nm = dict(thin=t("thinning", "probírky"), pools=t("pools", "tůně"), hedge=t("hedges", "větrolamy"), roads=t("forest roads", "lesní cesty"), pump=t("less pumping", "méně čerpání"), care=t("soil care", "péče o půdu"), conv=t("mixed forest", "smíšený les"), unseal=t("soak-away", "vsak"), stream=t("streams", "toky"), drains=t("drains", "drenáže"))
    for q in v.itertuples():
        top = sorted(nm, key=lambda a: -getattr(q, f"c_{a}"))[:3]
        rows.append((", ".join(x for x in str(q.streams).split(", ") if "rameno" not in x and "kanál" not in x), n(q.km), f"{n(q.today)} → {n(q.plan)} ({n(q.ref)})", n(q.cost_mil), ", ".join(nm[a] for a in top)))
    s += table(rows, [560, 200, 330, 170, 380], 128, 290, 1664, 26, align="lrrrl")
    section("start", s, notes=t("The dry days with the plan count on small pools that soak 50 mm a day when full. With 5 mm, as in common ponds, these valleys win 10 days instead of 15. Neighbouring catchments that can return were joined into groups. In a group one land consolidation, one forest owner and one stream manager can cover many streams, and the change can be seen in a gauge. The Velička, part of the first group, was a study stream of the European project DRYvER; its researchers would be good partners for the measuring. In the Březná group the state owns more than half of the forest, so there one owner can decide much.",
                                "Suché dny s plánem počítají s tůněmi, které při naplnění vsáknou 50 mm denně. Při 5 mm, jako u běžných rybníčků, získají tato údolí 10 dní místo 15. Sousední povodí, která se mohou vrátit, jsou spojená do skupin. V jedné skupině stačí na mnoho toků jedny pozemkové úpravy, jeden vlastník lesa a jeden správce toku a změna je vidět na vodoměrné stanici. Velička z první skupiny byla studijním tokem evropského projektu DRYvER; jeho výzkumníci by byli dobří partneři pro měření. Ve skupině Březné patří víc než polovina lesa státu, tam může hodně rozhodnout jeden vlastník."),
            source=MODEL)


def examples():
    s = header(S6, t("The basin has first signs of what works", "Povodí má první známky toho, co funguje"))
    e = [(t("Brno-Modřice sewage works", "ČOV Brno-Modřice"), "3.5 → 0.5", t("mg/l of ammonium in the river below, after the rebuild of 2001–2003", "mg/l amonných iontů v řece pod čistírnou po přestavbě 2001–2003")),
         (t("Backwater near Štěpánov", "Rameno u Štěpánova"), "52–98 → 577", t("fish per hectare, five years after it was joined to the Morava again", "ryb na hektar, pět let po opětovném připojení k Moravě")),
         (t("Side arm Alter Zipf, Austria", "Rameno Alter Zipf, Rakousko"), "974 → 2335", t("fish per hectare, 2012 to 2019; at the mouth nothing changed", "ryb na hektar, 2012 až 2019; u ústí beze změny")),
         (t("Svratka in Brno", "Svratka v Brně"), "10 → 150", t("young fish at 30 points after the banks got gravel and bays: one count in 2009, one in 2025", "mladých ryb na 30 místech po úpravě břehů: jedno sčítání 2009, jedno 2025")),
         (t("Brno reservoir", "Brněnská přehrada"), t("40 → 4 mil.", "40 → 4 mil."), t("blue-green algae cells per ml in the mud, after dosing the inflow", "buněk sinic na ml v sedimentu po srážení fosforu na přítoku")),
         (t("Teplice stream, Kuželov", "Teplice u Kuželova"), "13.4 → 13.9 l/s", t("mean flow in 2018 and in 2021, after new bends: shape is not water", "průměrný průtok 2018 a 2021, po revitalizaci: tvar vodu nepřidá"))]
    for i, (h, big, d) in enumerate(e):
        x, y = 128 + (i % 3) * 566, 268 + (i // 3) * 320
        big = big if LANG == "en" else big.replace("3.5", "3,5").replace("0.5", "0,5").replace("2335", "2" + NB + "335").replace("13.4", "13,4").replace("13.9", "13,9")
        big = big.replace("2335", "2,335")
        s += f'<div class="card rise" style="--i:{i + 1};position:absolute;left:{x}px;top:{y}px;width:468px;height:236px">\n<h3 style="font-size:28px">{h}</h3>\n<p style="font-family:Fraunces,Georgia,serif;font-size:52px;font-weight:600;line-height:1.1;color:{ORANGE if i == 5 else BLUE}">{big}</p>\n<p class="sm">{d}</p>\n</div>\n'
    section("examples", s, notes=t("The first case is computed by us from open data and has no doubt attached; the others are values reported by the people who measured them, several of them read only as extracts of their reports, so check the papers before quoting. Only about ten places in the basin have numbers from before and after. That is the real lesson: most restorations were never measured. The last card is a warning, from one dry year and without a control stream; in the wet year 2020 the flow was 19.3.",
                                   "První případ jsme spočítali z otevřených dat a není o něm pochyb; ostatní jsou hodnoty uváděné těmi, kdo je měřili, několik z nich jsme četli jen jako výtahy zpráv, před citováním je proto třeba ověřit prameny. Jen asi deset míst v povodí má čísla před opatřením i po něm. To je skutečné ponaučení: většinu revitalizací nikdo nezměřil. Poslední karta je varování, z jednoho suchého roku a bez srovnávacího toku; ve vlhkém roce 2020 byl průtok 19,3."),
            source=t("ČHMÚ open data; Czech J. Anim. Sci. 2005; LIFE+ March reports; VTEI 2022; press", "Otevřená data ČHMÚ; Czech J. Anim. Sci. 2005; zprávy LIFE+ March; VTEI 2022; tisk"))


def failures():
    s = header(S6, t("Three expensive mistakes should not be repeated", "Tři drahé chyby se nemají opakovat"))
    e = [(t("Digging out mud while phosphorus flows in", "Těžit bahno, zatímco fosfor přitéká"), t("Plumlov 140, Luhačovice 125 and Olšovec 30 million CZK: algae were back within two to eleven years.", "Plumlov 140, Luhačovice 125 a Olšovec 30 mil. Kč: sinice se vrátily do dvou až jedenácti let."), t("First the inflow, then the mud.", "Nejdřív přítok, pak bahno.")),
         (t("Side arms without a real flow", "Ramena bez skutečného proudu"), t("Arms opened only at the ends or over a sill near Břeclav and in Slovakia filled with mud.", "Ramena otevřená jen na koncích nebo přes práh u Břeclavi a na Slovensku se zanesla."), t("Lead the river through, not past.", "Vést řeku skrz, ne kolem.")),
         (t("Restoring without measuring", "Revitalizovat bez monitoringu"), t("Of 45 restored places we found, about ten have numbers from before and after.", "Ze 45 obnovených míst, která jsme našli, má měření před zásahem i po něm asi deset."), t("Two years of measuring before the first digger.", "Dva roky měření před prvním bagrem."))]
    for i, (h, d, r) in enumerate(e):
        x = 128 + i * 566
        s += f'<div class="card rise" style="--i:{i + 1};position:absolute;left:{x}px;top:290px;width:468px;height:430px">\n<h3>{h}</h3>\n<p style="font-size:28px">{d}</p>\n<p class="tag" style="font-size:28px;margin-top:auto">{r}</p>\n</div>\n'
    section("failures", s, "", t("Costs are from the press and from project papers. At Plumlov dosing at four inflows has run since 2013 and 2026 was better than the years before, but sewage from villages above still brings too much phosphorus. Olšovec got about 500 kg a year from four villages. A third caution concerns the plan itself: thinning too hard on slopes that slide, or raising groundwater under houses, can do harm; such places were left out using the landslide register.",
                                  "Náklady jsou z tisku a projektových dokumentů. U Plumlova se od roku 2013 sráží fosfor na čtyřech přítocích a rok 2026 byl lepší než předchozí, splašky z obcí nad nádrží ale stále nesou příliš fosforu. Olšovec dostával asi 500 kg ročně ze čtyř vesnic. Pozor i na samotný plán: příliš silné probírky na sesuvných svazích nebo zvednutí podzemní vody pod domy mohou škodit; taková místa jsou podle registru sesuvů vynechaná."),
            source=t("Press and project documents, list in data/health/examples", "Tisk a projektové dokumenty, seznam v data/health/examples"))


def obstacles():
    rows = [(t("Move", "Krok"), t("Who decides", "Kdo rozhoduje"), t("What stands in the way", "Co stojí v cestě"), t("Way through", "Řešení")),
            (t("Forest", "Les"), t("state, municipal and private owners", "stát, obce a soukromí vlastníci"), t("plans count wood, not water", "plány počítají dřevo, ne vodu"), t("water as a goal in ten-year forest plans", "voda jako cíl v lesních hospodářských plánech")),
            (t("Soil care", "Půda"), t("tenants: 72 % of farmland is leased", f"nájemci: pronajato je 72{NB}% půdy"), t("decree acts only after repeated mud flows; 27 areas in the country", "vyhláška zasáhne až po opakované události; v ČR 27 ploch"), t("limit of 9 t/ha as a condition of leases and support", "limit 9 t/ha jako podmínka pachtu a dotací")),
            (t("Pools, hedges", "Tůně, větrolamy"), t("hundreds of land owners", "stovky vlastníků"), t("owners refuse: 204 of 500 river works not begun", "vlastníci odmítají: 204 z 500 staveb na tocích nezačalo"), t("land consolidation in the six valleys first", "pozemkové úpravy nejdřív v šesti údolích")),
            (t("Ponds", "Rybníky"), t("fish farmers, water offices", "rybníkáři, vodoprávní úřady"), t("permits ask only for what flows in", "povolení ukládají jen pouštět dál přítok"), t("pay for summer water, new outlet", "platit letní vodu, nová výpust")),
            (t("Sewage", "Splašky"), t("municipalities, water offices", "obce, vodoprávní úřady"), t("no phosphorus limit under 2,000 people, a mean of 3 mg/l up to 10,000", "do 2 000 EO není limit fosforu, do 10 000 EO průměr 3 mg/l"), t("limit where the stream is over 0.15 mg/l", "limit tam, kde má tok nad 0,15 mg/l")),
            (t("Wells", "Studny"), t("water companies, towns", "vodárny, města"), t("the fee is 2 to 3 CZK per m³; 7 voted for April 2027 (press)", "poplatek je 2 až 3 Kč za m³; od dubna 2027 schváleno 7 (tisk)"), t("price by the state of the stream", "cena podle stavu toku"))]
    s = header(S6, t("Owners and rules decide more than money", "Víc než peníze rozhodují vlastníci a pravidla"))
    s += table(rows, [180, 390, 550, 500], 128, 260, 1664, 25)
    section("obstacles", s, notes=t("Money exists: of the 5.4 billion crowns in the European programme for climate and nature about seven per cent was paid in 2025. What is missing is permission from many owners and rules that ask for the result. The erosion decree sets nine tonnes per hectare, but a check starts only after a second reported mud flow on the same field; in December 2025 the ministry counted 27 areas in that regime. The higher groundwater fee was voted by the lower house according to the press; we did not check it in the law. The right column is our proposal, not law.",
                                    "Peníze jsou: z 5,4 miliardy korun v evropském programu pro klima a přírodu bylo v roce 2025 vyplaceno asi sedm procent. Chybí souhlas mnoha vlastníků a pravidla, která se ptají na výsledek. Protierozní vyhláška stanoví devět tun na hektar, kontrola ale začne až po druhé nahlášené události na stejném poli; v prosinci 2025 ministerstvo uvádělo 27 ploch v tomto režimu. Vyšší poplatek za podzemní vodu schválila podle tisku sněmovna, v zákoně jsme ho neověřili. Pravý sloupec je náš návrh, ne zákon."),
            source=t("MZe and MŽP reports 2023–2025, Supreme Audit Office, decree 401/2015, own proposals", "Zprávy MZe a MŽP 2023–2025, NKÚ, nařízení vlády 401/2015 Sb., vlastní návrhy"))


def proof():
    s = header(S6, t("A fair verdict needs 240 loggers, not 60", "Spolehlivý verdikt potřebuje 240 čidel, ne 60"))
    ax = Axis(0, 400, 0, 40, 90, 1060, 520, 10)
    g = "".join(f'<line x1="90" x2="1060" y1="{ax.Y(v):.0f}" y2="{ax.Y(v):.0f}" stroke="{RULE}" stroke-width="1"/>' for v in (0, 10, 20, 30, 40))
    for k, c, w in (("5+5", BLUE_L, 4), ("2+3", BLUE, 6)):
        q = LOGT[LOGT.years == k]
        g += f'<path d="{path(q.loggers.tolist(), (100 * q.wrong).tolist(), ax)}" fill="none" stroke="{c}" stroke-width="{w}"/>'
    w23 = LOGT[LOGT.years == "2+3"].set_index("loggers").wrong * 100
    for k in (10, 60, 240):
        g += f'<circle cx="{ax.X(k):.0f}" cy="{ax.Y(w23[k]):.0f}" r="12" fill="{ORANGE if k < 240 else DEEP}" stroke="{PAPER}" stroke-width="3"/>'
    X, Y = 128, 330
    s += text(X, 280, 1100, t("Chance of a wrong verdict, %, against number of loggers", "Pravděpodobnost chybného verdiktu v % podle počtu čidel"), "tag", f"color:{INK}")
    s += svg(X, Y, 1080, 540, g, t("Chance of a wrong verdict falls with the number of loggers", "Pravděpodobnost chybného verdiktu klesá s počtem čidel"))
    for v in (0, 10, 20, 30, 40):
        s += lab(X + 78, Y + ax.Y(v), str(v), align="right")
    for v in (0, 100, 200, 300, 400):
        s += lab(X + ax.X(v), Y + 548, str(v), align="center")
    s += lab(X + ax.X(10) + 24, Y + ax.Y(w23[10]) - 6, t(f"one valley, 10 loggers: {n(w23[10])} %", f"jedno údolí, 10 čidel: {n(w23[10])} %"), w=460, color=INK)
    s += lab(X + ax.X(60) + 24, Y + ax.Y(w23[60]) - 14, t(f"60 loggers: {n(w23[60])} %", f"60 čidel: {n(w23[60])} %"), w=360, color=INK)
    s += lab(X + ax.X(240) + 10, Y + ax.Y(w23[240]) - 34, t(f"240 loggers: {n(w23[240])} %", f"240 čidel: {n(w23[240])} %"), w=360, color=DEEP, style="font-weight:600;")
    x = 1320
    for k, (big, c, d) in enumerate([(t("", "o ") + n(LOG["pair_2_3"]) + NB + t("days", "dní"), "o", t("is how far two neighbouring streams drift apart by chance alone", "se rozdíl dvou sousedních toků změní jen náhodou")),
                                     (n(LOG["gain"]) + NB + t("days", "dní"), "b", t("is the gain the model expects in the first three years", "je zisk, který model čeká v prvních třech letech")),
                                     (pct(100 * LOG["early"]), "b", t("of the full gain comes that soon", "plného zisku přijde takto brzy"))]):
        s += text(x, 285 + k * 185, 470, big, "num " + c, "font-size:64px", i=k + 2) + text(x, 365 + k * 185, 470, d, "", "font-size:28px", i=k + 2)
    section("proof", s, notes=t(f"This is measured, not modelled. At {LOG['gauges']} gauges on streams under 100 square kilometres without large dams we counted the days below a low mark, 90 a year on average, about as dry as the core of the plan. Nobody treated these streams, so every change of the difference between two neighbours, two years before against three years after, is chance: {n(LOG['pair_2_3'])} days for one pair, from {LOG['pairs']} pairs. The gain comes from the model: we switched the plan on in nine different years, from the soil and groundwater of that year. In the six groups the first year brings about three quarters of the full {n(LOG['gain_full'])} days, the third over nine tenths, even if hedges need ten years to grow. Boreholes agree: the typical one follows the rain that reached the ground in the last four months. A verdict is wrong when a useless plan passes the mark of half the expected gain, or a good one misses it. With ten loggers in one valley that happens in {n(w23[10])} of 100 cases, with 60 in {n(w23[60])}, with 240 in {n(w23[240])}. The light line is for five years before and five after. An earlier version of this plan judged each valley alone with ten loggers; that would have been little better than tossing a coin. The comparison needs streams that are left alone: a draw decides which brook of each pair waits until 2033. A proposal with coordinates for {len(SITES)} brooks in {len(SITES) // 2} like pairs, usually {n(SITES.km_apart.median(), 1)} km apart, is in the repository (logger_sites.csv); every place has to be walked first. The loggers will stand on smaller streams than the gauges, where chance may be larger still.",
                                f"Tohle je změřené, ne spočítané modelem. Na {LOG['gauges']} stanicích na tocích s povodím do 100 km² bez velkých přehrad jsme spočítali dny pod nízkou mezí, v průměru 90 za rok, tedy asi tak suché jako jádro plánu. Na těchto tocích nikdo nic nedělal, takže každá změna rozdílu mezi dvěma sousedy, dva roky před proti třem rokům po, je náhoda: {n(LOG['pair_2_3'])} dní na jednu dvojici, ze {LOG['pairs']} dvojic. Zisk je z modelu: plán jsme zapnuli v devíti různých letech, se stavem půdy a podzemní vody toho roku. V šesti skupinách dá první rok asi tři čtvrtiny plných {n(LOG['gain_full'])} dní, třetí přes devět desetin, i když větrolamy rostou deset let. Souhlasí s tím vrty: typický sleduje vodu, která se vsákla v posledních čtyřech měsících. Verdikt je chybný, když neúčinný plán překročí mez poloviny očekávaného zisku, nebo ji dobrý plán nesplní. S deseti čidly v jednom údolí se to stane ve {n(w23[10])} případech ze 100, se 60 čidly ve {n(w23[60])}, se 240 v {n(w23[240])}. Světlá čára platí pro pět let před a pět po. Dřívější verze plánu hodnotila každé údolí zvlášť s deseti čidly; to by bylo jen o málo lepší než hod mincí. Srovnání potřebuje toky, kde se nic nedělá: los určí, který potok z dvojice počká do roku 2033. Návrh se souřadnicemi {len(SITES)} potoků ve {len(SITES) // 2} podobných dvojicích, obvykle {n(SITES.km_apart.median(), 1)} km od sebe, je v repozitáři (logger_sites.csv); každé místo je třeba nejdřív obejít. Čidla budou na menších tocích než stanice a náhoda tam může být ještě větší."),
            source=t("Drift: ČHMÚ open data, daily flow 1991–2025. Gain: model", "Náhoda: otevřená data ČHMÚ, denní průtoky 1991–2025. Zisk: model"))


def decade():
    s = header(S6, t("Ten years, with a check before each larger step", "Deset let a kontrola před každým větším krokem"))
    st = [("2027–2028", t("Measure", "Měřit"), [t("water level loggers in 240 small streams, in pairs", "čidla hladiny ve 240 malých tocích, po dvojicích"), t("phosphorus at the outflow of 180 villages", "fosfor na odtoku z ČOV 180 obcí"), t("ten test ponds, soaking from 30 existing pools", "deset zkušebních rybníků, vsak ze 30 stávajících tůní")]),
          ("2029–2030", t("Start in six valleys", "Začít v šesti údolích"), [t("thinning, roads, pools, hedges", "probírky, cesty, tůně, větrolamy"), t("dosing where samples say so", "srážení tam, kde to ukážou vzorky"), t("weirs from the mouth upwards, first pipes opened", "jezy od ústí proti proudu, první potoky z potrubí")]),
          ("2031–2033", t("Compare and correct", "Porovnat a opravit"), [t("treated streams against untreated ones", "toky s opatřeními proti tokům bez nich"), t("drop what does not work", "zrušit, co nefunguje"), t("one winter-water site", "jedno místo pro vsak zimní vody")]),
          ("2034–2036", t("Spread", "Rozšířit"), [t("the cheapest water in other catchments", "nejlevnější voda v dalších povodích"), t("soil care on every field over 9 t/ha", "péče na každém poli nad 9 t/ha"), t("all eleven weirs", "všech jedenáct jezů")])]
    s += box(128, 330, 1664, 6, BLUE)
    for i, (y, h, l_) in enumerate(st):
        x = 128 + i * 424
        s += box(x, 320, 26, 26, DEEP, i, "13px")
        s += text(x, 262, 380, y, "tag", "font-size:30px", i=i) + text(x, 372, 372, h, "", f"font-size:34px;font-weight:600;color:{INK}", i=i)
        for k, q in enumerate(l_):
            s += text(x, 440 + k * 96, 360, q, "", "font-size:27px", i=i)
    s += box(128, 748, 1664, 128, "#E3EEF6", 5, "12px")
    s += text(160, 766, 1600, t(f"A stop rule: all pairs are judged together. The model expects {n(LOG['gain'])} dry days a year fewer. If treated streams have not won half of that on their neighbours by 2033, the plan is wrong and must change.", f"Pravidlo pro zastavení: všechny dvojice se hodnotí společně. Model čeká o {n(LOG['gain'])} suchých dní ročně méně. Když toky s opatřeními proti sousedním do roku 2033 nezískají ani polovinu, je plán chybný a změní se."), "", f"color:{INK}", i=5)
    section("decade", s, notes=t("The model can be wrong, so the plan is built as an experiment. A level logger costs about 15,000 crowns by the retail lists we saw; without two years of measurement before the work nothing can be proved later. The previous slide shows why the six groups are judged together and not valley by valley. Effects as weak as the lowest studies say would bring about 40 per cent of the gain; then the plan would be too dear for what it does, and the rule stops such a weak plan in about 62 cases of 100. A logger counts a day as dry when no water runs over it and no rain has fallen for three days; the comparison is with streams next door in the same years, so a wet year does not hide a failure. The dates are a proposal and fit the planning period 2027 to 2033. The full amounts of the plan are meant for about 2050.",
                                 "Model se může mýlit, plán je proto postavený jako pokus. Čidlo hladiny stojí podle ceníků obchodů asi 15 000 korun; bez dvou let měření před zásahem se později nic neprokáže. Předchozí snímek ukazuje, proč se šest skupin hodnotí společně, a ne údolí po údolí. Účinky na dolním okraji studií by přinesly asi 40 procent zisku; pak by byl plán na svůj výsledek příliš drahý a pravidlo takový slabý plán zastaví asi v 62 případech ze 100. Čidlo počítá den jako suchý, když přes ně neteče voda a tři dny nepršelo; srovnává se se sousedními toky ve stejných letech, takže vlhký rok nezakryje neúspěch. Termíny jsou návrh a odpovídají plánovacímu období 2027 až 2033. Plný rozsah plánu je myšlený asi do roku 2050."),
            source=t("Own proposal; full amounts of the plan by about 2050", "Vlastní návrh; plný rozsah plánu asi do roku 2050"))


def firstyears():
    a = pd.read_csv(R + "first_years.csv")
    a = {w: v for w, v in zip(a.what, a.mil_czk)}
    k = lambda *q: sum(v for w, v in a.items() if any(w.startswith(x) for x in q))  # noqa: E731
    six = k("six groups")
    tot = sum(a.values())
    rows = [(t("2027–2030", "2027–2030"), t("Who should lead (our proposal)", "Kdo má vést (náš návrh)"), t("Who could pay", "Kdo může platit"), t("Mil. CZK", "Mil. Kč")),
            (t("240 loggers, 180 sewage works, ten ponds and 30 pools measured", "240 čidel; měření u 180 čistíren, deseti rybníků a 30 tůní"), t("water research institute, river authority", "výzkumný ústav vodohospodářský, správce povodí"), t("state budget; no programme found", "státní rozpočet; program jsme nenašli"), n(k("240", "phosphorus", "ten test", "thirty"))),
            (t("Work in six groups of valleys", "Práce v šesti skupinách údolí"), t("land offices, forest owners, municipalities", "pozemkové úřady, vlastníci lesa, obce"), t("OPŽP 1.3 and NPŽP, 60 to 100 %; own share", "OPŽP 1.3 a NPŽP, 60 až 100 %; vlastní podíl"), n(six)),
            (t("Phosphorus dosing at the first 180 places", "Srážení fosforu na prvních 180 místech"), t("municipalities, water companies", "obce, vodárenské společnosti"), t("water bills or the region", "vodné a stočné nebo kraj"), n(k("dosing"))),
            (t("Fish passes at the six lowest weirs and two ramps", "Rybí přechody na šesti nejnižších jezech a dvou skluzech"), t("river authority, weir owners", "správce povodí, vlastníci jezů"), t("OPŽP 1.3", "OPŽP 1.3"), n(k("six lowest"))),
            (t("The first 5 km of piped streams opened", "Odtrubnit prvních 5 km potoků"), t("land owners, stream manager", "vlastníci pozemků, správce toku"), t("OPŽP 1.3 and NPŽP", "OPŽP 1.3 a NPŽP"), n(k("first 5")))]
    s = header(S6, t(f"The first four years need about {n(tot / 1000, 1)} billion crowns", f"První čtyři roky potřebují asi {n(tot / 1000, 1)} mld. korun"))
    s += table(rows, [560, 460, 460, 184], 128, 270, 1664, 26, align="lllr")
    s += text(128, 760, 1664, t(f"Pools are {pct(100 * k('six groups of valleys, small') / tot)} of the sum and bring half of the gain. The plan needs them to soak 50 mm a day when full; common ponds lose 1 to 10. So measure 30 existing pools first, then dig shallow hollows on permeable ground that fall dry after rain. Aiming first for 70{NB}% of the lost days instead of 90 saves {n(CH.invest_mil['plan', 0.9] - CH.invest_mil['cheapest mix', 0.7], -1)} million.",
                                    f"Tůně jsou {pct(100 * k('six groups of valleys, small') / tot)} částky a přinášejí polovinu zisku. Plán potřebuje, aby plné vsákly 50 mm denně; běžné rybníčky ztrácejí 1 až 10. Nejdřív tedy změřit 30 stávajících tůní a pak hloubit mělké prohlubně na propustné půdě, které po dešti vyschnou. Vrátit nejdřív 70{NB}% ztracených dní místo 90 ušetří {n(CH.invest_mil['plan', 0.9] - CH.invest_mil['cheapest mix', 0.7], -1)} mil. Kč."), "", f"font-size:30px;color:{INK}", i=5)
    section("firstyears", s, notes=t(f"We asked the model what a smaller first step would bring. Winning back 70 per cent of the lost days instead of 90 takes {n(CH.cost_mil_a["cheapest mix", 0.7])} instead of {n(CH.cost_mil_a["plan", 0.9])} million a year and still brings {n(CH.days_won["cheapest mix", 0.7], 0)} of {n(CH.days_won["plan", 0.9], 0)} days and {n(CH.km30["cheapest mix", 0.7] - CH.km30_today["plan", 0.9])} of {n(CH.km30["plan", 0.9] - CH.km30_today["plan", 0.9])} km of living streams. The price is a weaker test: with a smaller gain the 240 loggers give a wrong verdict in about 12 cases of 100 instead of 7. We also let each measure work only as well as the weakest studies say, one at a time. Most of them cost the valleys less than two days of the {n(CH.days_won["plan", 0.9], 0)}. Pools are the exception: if few of them catch the runoff the valleys win back {pct(100 * WK["pools", "weak"])} of the lost days instead of 90. And the plan lets a full pool lose 50 mm a day into the ground, while small ponds measured in the United States lose 1 to 10 mm. At 10 mm a day the valleys win back {pct(100 * WK["pools silted", "0.2"])}, at 2.5 mm {pct(100 * WK["pools silted", "0.05"])}. So these must be shallow hollows on permeable ground that fall dry after rain and keep an open soil, not ponds with a muddy bed. A level logger in an existing pool shows the rate within one dry summer. There is a safe version of the plan, chosen for pools as slow as common ponds. It digs almost the same pools and adds more thinning, mixed forest, soil care and hedges. It returns {n(SKN, -2)} km with slow pools and {n(float(SK.km90["chosen for 5 mm", 50]), -1)} km with fast ones, for {n(SKC, -1)} million a year more in all the valleys that can return. So measuring thirty pools for under a million decides about {n(SKC, -1)} million a year. Leaving the pools out does not work: the other measures would have to go to their limits, cost {n(CH.cost_mil_a["no pools", 0.9])} million a year and still fall short. All measuring together is under one per cent of the sum. This is mostly money to build once. Spread over the life of the works the six groups cost {n(SIX.cost_mil.sum())} million a year. For comparison, across the whole country the European programme OPŽP 1.3 for climate and nature holds 5.4 billion for its period and has paid out slowly, and the national programme NPŽP opened a call of 3 billion in October 2025. So the start could be paid from existing programmes, but it would take a large part of them. Works on streams and ponds need a permit from the water office, which sets the flow that must stay in the stream; the same holds for winter water. Prices are the usual ones and tend to miss upwards. Our own guesses without a quote: a logger 15,000 crowns, a visit 1,500 four times a year, a phosphorus sample 1,000. The six lowest weirs would raise the river length joined to the Danube from 102 to about 213 kilometres; the other five follow by 2036. Soil care on the worst fields is not in the table, because it should come with leases and farm support in the whole basin.",
                                      f"Modelu jsme se zeptali, co by přinesl menší první krok. Vrátit 70 procent ztracených dní místo 90 stojí {n(CH.cost_mil_a["cheapest mix", 0.7])} místo {n(CH.cost_mil_a["plan", 0.9])} milionů ročně a pořád přinese {n(CH.days_won["cheapest mix", 0.7], 0)} z {n(CH.days_won["plan", 0.9], 0)} dní a {n(CH.km30["cheapest mix", 0.7] - CH.km30_today["plan", 0.9])} z {n(CH.km30["plan", 0.9] - CH.km30_today["plan", 0.9])} km živých toků. Cenou je slabší zkouška: při menším zisku dá 240 čidel chybný verdikt asi ve 12 případech ze 100 místo 7. Každému opatření jsme také zvlášť dovolili působit jen tak, jak uvádějí nejslabší studie. Většina tím ubere méně než dva dny z {n(CH.days_won["plan", 0.9], 0)}. Výjimkou jsou tůně: když zachytí jen málo odtoku, vrátí se {pct(100 * WK["pools", "weak"])} ztracených dní místo 90. A plán počítá s tím, že plná tůň ztratí do země 50 mm denně, zatímco malé rybníky měřené ve Spojených státech ztrácejí 1 až 10 mm. Při 10 mm denně vrátí údolí {pct(100 * WK["pools silted", "0.2"])}, při 2,5 mm {pct(100 * WK["pools silted", "0.05"])}. Musí to tedy být mělké prohlubně na propustné půdě, které po dešti vyschnou a jejichž půda zůstane otevřená, ne rybníčky s bahnitým dnem. Čidlo hladiny ve stávající tůni ukáže rychlost vsaku za jedno suché léto. Existuje i bezpečná verze plánu, vybraná pro tůně pomalé jako běžné rybníčky. Hloubí skoro stejné tůně a přidává víc probírek, smíšeného lesa, péče o půdu a větrolamů. S pomalými tůněmi vrátí {n(SKN, -2)} km, s rychlými {n(float(SK.km90["chosen for 5 mm", 50]), -1)} km, za dalších {n(SKC, -1)} milionů ročně ve všech údolích, která se mohou vrátit. Měření třiceti tůní za méně než milion tedy rozhodne asi o {n(SKC, -1)} milionech ročně. Vynechat tůně nejde: ostatní opatření by musela až na hranici možností, stála by {n(CH.cost_mil_a["no pools", 0.9])} milionů ročně a stejně by nestačila. Všechno měření dohromady je pod jedním procentem částky. Jde hlavně o jednorázové investice. Rozložené na dobu životnosti stojí šest skupin {n(SIX.cost_mil.sum())} milionů ročně. Pro srovnání: v celé zemi má evropský program OPŽP 1.3 pro klima a přírodu na své období 5,4 miliardy a vyplácí je pomalu, národní program NPŽP otevřel v říjnu 2025 výzvu za 3 miliardy. Začátek by tedy šlo platit ze stávajících programů, vzal by si z nich ale velký díl. Práce na tocích a rybnících potřebují povolení vodoprávního úřadu, který stanoví minimální zůstatkový průtok; totéž platí pro zimní vodu. Ceny jsou obvyklé a bývají podhodnocené. Bez nabídky jsme odhadli: čidlo 15 000 korun, návštěva 1 500 čtyřikrát ročně, vzorek na fosfor 1 000. Šest nejnižších jezů by zvýšilo délku řek spojených s Dunajem ze 102 asi na 213 kilometrů; zbylých pět přijde na řadu do roku 2036. Péče o nejhorší pole v tabulce není, protože má přijít s pachtem a dotacemi v celém povodí."),
            source=t("Usual prices 2024; programmes: MZe and MŽP report on drought 2025; own estimate for measuring", "Obvyklé ceny 2024; programy: zpráva MZe a MŽP o suchu 2025; měření vlastní odhad"))


def limits():
    s = header(S6, t("What this study cannot tell you", "Co vám tato studie neřekne"))
    it = [(t("Dry in the model is not dry to the eye", "Suchý v modelu není suchý na pohled"), t(f"It counts days without water from the ground: over a month for {pct(RMAP.over30_pct)} of small streams. The state map draws {pct(RMAP.map_intermittent_pct)} as intermittent. Trust the change, not the level.", f"Počítá dny bez podzemní vody: přes měsíc jich má {pct(RMAP.over30_pct)} malých toků. Státní mapa kreslí jako občasné {pct(RMAP.map_intermittent_pct)}. Věřte změně, ne výšce čísla.")),
          (t("Single streams may be wrong", "Jednotlivý tok může být špatně"), t("Sums over many catchments are firmer. Streams with over 3 km² of catchment dry more often. The east, where most streams return, has 17 % too much water.", "Součty za mnoho povodí jsou spolehlivější. Toky s povodím nad 3 km² vysychají častěji, než model říká. Na východě, kde se vrací nejvíc toků, má o 17 % víc vody.")),
          (t("Effects come from elsewhere", "Účinky jsou odjinud"), t("Thinning, pond releases and shade were measured mostly abroad. We let full pools soak 50 mm a day; ponds measured abroad lose 1 to 10.", "Probírky, upouštění rybníků a stín se měřily hlavně v cizině. Plné tůně u nás vsáknou 50 mm denně; rybníky měřené v cizině 1 až 10.")),
          (t("Poisons need other plans too", "Nebezpečné látky potřebují i jiné plány"), t("Heating and extra cleaning at large sewage works are not in our costs. Mercury and old pesticides fade only with time.", "Topení a čtvrtý stupeň čištění na velkých čistírnách v našich nákladech nejsou. Rtuť a staré pesticidy vymizí až časem.")),
          (t("Prices are wide", "Rozpětí cen je široké"), t("Winter water, flood plain and soil care carry the largest doubt.", "Největší nejistotu mají zimní voda, nivy a péče o půdu.")),
          (t("Pesticides and heat are only partly in", "Pesticidy a teplo jen zčásti"), t("Half of the groundwater sites hold too much pesticide residue. Shade helps heat, nothing here removes old residues.", "Podzemní voda má na polovině míst nadlimitní zbytky pesticidů. Stín pomůže proti teplu, staré zbytky plán neodstraní."))]
    for i, (h, d) in enumerate(it):
        x, y = 128 + (i % 2) * 850, 270 + (i // 2) * 200
        s += text(x, y, 780, h, "", f"font-size:32px;font-weight:600;color:{INK}", i=i) + text(x, y + 48, 780, d, "", "font-size:28px", i=i)
    section("limits", s, "mist", t("The first point matters most. Under every one of twelve rules more small streams run dry in the model (40 to 80 per cent for over a month) than the state map marks as intermittent. Part of it is the word: a stream can carry water from the upper soil when groundwater no longer feeds it, and map makers mark only the clear cases. A European project that trained its model of the Velička on field observations found about two thirds of that network dry in the worst event; ours has 54 per cent. So our level is of the right order. Still, compare the 1960s, today and the plan with each other, and do not read 120 days as 120 days of dry stones. Four corrections were made during this work and change earlier versions of this presentation. Wells had not been taken out of the small streams; now they are, in the 1960s as well as today. Pools now catch only the runoff of the land above them. The claim that 306 catchments could return for 5.4 billion crowns was wrong: that sum paid only for the digging. And the streams to keep alive are no longer chosen under a single rule of drying. The report in the repository lists the sources and the assumptions.",
                                     "Nejdůležitější je první bod. Při každém z dvanácti pravidel vysychá v modelu víc malých toků (40 až 80 procent přes měsíc), než kolik jich státní mapa značí jako občasné. Zčásti jde o význam slova: tokem může téct voda z horní vrstvy půdy, i když ho podzemní voda už nenapájí, a mapa značí jen jasné případy. Evropský projekt, který svůj model Veličky učil na terénních pozorováních, má v nejhorší události suché asi dvě třetiny sítě; my 54 procent. Naše úroveň tedy řádově sedí. Přesto srovnávejte 60. léta, dnešek a plán mezi sebou a nečtěte 120 dní jako 120 dní suchých kamenů. Během práce vznikly čtyři opravy, které mění dřívější verze této prezentace. Odběry ze studní nebyly odečtené od průtoku malých toků; teď jsou, v 60. letech i dnes. Tůně nyní zachytí jen odtok z plochy nad sebou. Tvrzení, že se 306 povodí může vrátit za 5,4 miliardy korun, bylo chybné: ta částka platila jen výkopy. A toky, které mají zůstat živé, se už nevybírají podle jediného pravidla vysychání. Zpráva v repozitáři uvádí zdroje a předpoklady."),
            source=t("Methods, data and code: docs/ and voda/ in the project repository", "Metody, data a kód: docs/ a voda/ v repozitáři projektu"))


def decision():
    s = '<div style="position:absolute;left:128px;top:128px;width:1664px">\n'
    s += f'<p class="eyebrow">{t("The decision with a date", "Rozhodnutí s termínem")}</p>\n<h2 style="font-size:72px">{t("Say it before 28 February 2027", "Ozvat se do 28. února 2027")}</h2>\n</div>'
    s += text(128, 300, 1500, t("Until then anyone can comment on the river basin plans for 2027–2033. Four sentences would change most:", "Do té doby může kdokoli připomínkovat plány povodí na léta 2027–2033. Nejvíc by změnily čtyři věty:"))
    it = [t("Small streams that keep flowing are a goal, measured, in six valleys first.", "Cílem je, aby malé toky nevysychaly; měří se to a začne se v šesti údolích."),
          t("Small sewage works get a phosphorus limit where the stream below is over 0.15 mg/l.", "Malé čistírny dostanou limit fosforu tam, kde má tok pod nimi nad 0,15 mg/l."),
          t("The limit of 9 tonnes of soil per hectare holds on every field, not only after mud flows.", "Limit 9 tun půdy na hektar platí na každém poli, ne až po splachu."),
          t("Every measure is measured, at least two years before and three years after.", "Každé opatření se měří, aspoň dva roky předem a tři roky potom.")]
    for i, q in enumerate(it):
        s += text(128, 440 + i * 108, 80, str(i + 1), "num b", "font-size:64px", i=i + 1) + text(220, 450 + i * 108, 1500, q, "", f"font-size:36px;color:{PAPER}", i=i + 1)
    s += text(128, 905, 1664, t("Write to pdp2027@pmo.cz about the Morava and Dyje plans, to pp@mze.gov.cz about the plan for the Danube basin.", "Připomínky k plánům Moravy a Dyje: pdp2027@pmo.cz, k Národnímu plánu povodí Dunaje: pp@mze.gov.cz."), "", f"font-size:28px;color:{PAPER}", i=5)
    section("decision", s, "deep", t("Three drafts are open for written comments until 28 February 2027: the national plan for the Danube basin and the plans of the Morava and Dyje sub-basins. A comment must carry the exact name of the plan and the name and address of the sender; paper post works too, the addresses are in the ministry's notice. The numbers on the slides before can be used for it, with the limits given. Which of the four sentences is worth fighting for first is a decision for people who live here.",
                                       "Do 28. února 2027 lze písemně připomínkovat tři návrhy: návrh Národního plánu povodí Dunaje, návrh Plánu dílčího povodí Moravy a přítoků Váhu a návrh Plánu dílčího povodí Dyje. Připomínka musí být označena přesným názvem plánu a obsahovat jméno a adresu odesílatele; lze ji poslat i poštou, adresy jsou v oznámení ministerstva. Čísla z předchozích snímků k tomu lze použít, s uvedenými výhradami. Za kterou ze čtyř vět se vyplatí bojovat nejdřív, mají rozhodnout lidé, kteří tu žijí."))


# ------------------------------------------------------------------ write
def effects(j):
    z = pd.read_parquet(R + f"full_health_{j}_reaches.parquet").dry_base
    re = pd.read_parquet("data/model/reaches.parquet").set_index("rid")
    sm = re.strahler <= 2
    km, d, u = re.length_m[sm] / 1000, z.reindex(re.index)[sm], re.uid[sm]
    f = u.isin(np.flatnonzero(F))
    return dict(alive=float(km[d <= 30].sum()), focus=float((d * km)[f].sum() / km[f].sum()))


EFFL, EFFH = effects("low"), effects("high")
SECTIONS = [(S1, "", [cover, healthy, answer, status, repairs]),
            (S2, "", [measured, lost, checked, alive, cause, purity, poisons, shape, soilheat]),
            (S3, "", [method, price_slide, myths, frontier, aim]),
            (S4, "", [focusmap, moves, landscapes, recipes, pondslide, pipeslide, winter, rivers, banks, fields, villages]),
            (S5, "", [report, versions, future, money, payback, draftplan]),
            (S6, "", [start, examples, failures, obstacles, proof, decade, firstyears, limits, decision])]
DESC = [t("Five signs of a healthy basin and the official state", "Pět znaků zdravého povodí a úřední stav"), t("What is wrong and why: water, purity, shape, soil", "Co je špatně a proč: voda, čistota, tvar, půda"),
        t("How the measures were chosen for each catchment", "Jak se vybírala opatření pro každé povodí"), t("Where and what: map, moves, recipes", "Kde a co: mapa, kroky, recepty"),
        t("Results, doubts and costs", "Výsledky, pochybnosti a náklady"), t("First valleys, examples, obstacles, ten years, the decision", "První údolí, příklady, překážky, deset let, rozhodnutí")]
ORDER, META = [], {}
_section = L.section


def tracked(id_, *a, **k):
    ORDER.append(id_)
    _section(id_, *a, **k)


section = tracked
for i, (name, _, fs) in enumerate(SECTIONS):
    start_at = len(ORDER)
    for f in fs:
        f()
    META[f"s{i + 1}"] = dict(description=f"{name}: {DESC[i]}", start=ORDER[start_at])
base = json.load(open(HERE + ("deck.json" if LANG == "en" else "cs/deck.json")))
base.update(title=t("How to make the Morava basin healthy", "Jak uzdravit povodí Moravy"), cover="cover", order=ORDER, sections=META)
json.dump(base, open(OUTDIR + "/project/deck.json", "w"), ensure_ascii=False, indent=1)
shutil.copy(HERE + "deck.css", OUTDIR + "/project/deck.css")
if LANG == "cs":                                                      # the language of the words, for screen readers and hyphens
    for f in os.listdir(OUTDIR + "/project/slides"):
        q = OUTDIR + "/project/slides/" + f
        x = open(q).read()
        open(q, "w").write(x.replace("<section id=", '<section lang="cs" id=', 1))
print(LANG, len(ORDER), "slides;", "untranslated:", L.MISSING)
