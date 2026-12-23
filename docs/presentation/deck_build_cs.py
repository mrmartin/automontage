"""Builds the slide files of the presentation from the project's result tables."""
import sys
sys.path.insert(0, '/home/user/automontage')
import os
import numpy as np
import pandas as pd

ROOT = '/home/user/automontage/'
T = ROOT + 'data/results/tables/'
OUT = '/tmp/claude-0/-home-user-automontage/5431fa9b-52ee-524e-ab37-1ab75af14ff2/scratchpad/deck_cs/project/slides/'
IMG_DARK = '/_blob/e7d01c4fde733f2f1c6e6ff9a23c0273'
IMG_LIGHT = '/_blob/f24f548a32797766c00e8322123dd35a'
IMG_ROCK = '/_blob/dc6de311c5904975d3a5c0252229ed17'
IMG_PLAN = '/_blob/d1e30a9e4a59b7e986db5aaa09661ff0'
INK, PAPER, BODY, MUTED, RULE = '#0E2433', '#F4F2EC', '#3D4C59', '#62707B', '#C9D2D6'
BLUE, BLUE_L, ORANGE, ORANGE_L, DEEP = '#2B6FA6', '#8CC0E4', '#C8641E', '#F0A765', '#1D4F78'
MM = 25.379   # mil. m3 per mm over the basin


NB = "\u00a0"


def th(v, d=0):
    return f"{v:,.{d}f}".replace(",", "~").replace(".", ",").replace("~", NB)


def cz(v, d=1):
    return th(v, d)


def sg(v, d=0):
    r = round(float(v), d)
    if r == 0:
        return "0"
    return ("+" if r > 0 else "−") + th(abs(r), d)


def lab(x, y, text, cls='lab', align='left', w=None, style='', color=None):
    """A label pinned to the slide: (x, y) is its anchor (left, centre or right edge; vertical centre)."""
    if w is None:
        w = max(40, int(len(text) * 14.5) + 8)
    left = x if align == 'left' else (x - w if align == 'right' else x - w / 2)
    c = f'color:{color};' if color else ''
    return (f'<p class="{cls}" style="position:absolute;left:{left:.0f}px;top:{y - 15:.0f}px;width:{w:.0f}px;'
            f'text-align:{align};{c}{style}">{text}</p>')


def svg(x, y, w, h, inner, label, cls='fadein', i=2):
    return (f'<svg class="{cls}" style="position:absolute;left:{x:.0f}px;top:{y:.0f}px;--i:{i}" width="{w:.0f}" height="{h:.0f}" '
            f'viewBox="0 0 {w:.0f} {h:.0f}" aria-label="{label}">{inner}</svg>')


def header(eyebrow, title, lead=None):
    s = f'<p class="eyebrow">{eyebrow}</p>\n<h2>{title}</h2>\n'
    if lead:
        s += f'<p class="lead">{lead}</p>\n'
    return s


def section(id_, body, cls='', notes='', transition='fade', source=None):
    c = cls + (' foot' if source else '')
    s = f'<section id="{id_}" class="{c.strip()}" lang="cs" data-transition="{transition}">\n{body}\n'
    if source:
        s += f'<p class="source">{source}</p>\n'
    if notes:
        s += f'<aside>{notes}</aside>\n'
    s += '</section>\n'
    open(OUT + id_ + '.html', 'w').write(s)
    n = s.count('<p ') + s.count('<div') + s.count('<h') + s.count('<svg') + s.count('<img') + s.count('<x-') + s.count('<tr') * 3
    print(id_, len(s), 'chars, approx elements', n)


class Axis:
    def __init__(self, x0, x1, y0, y1, X0, X1, Y0, Y1):
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1        # data range
        self.X0, self.X1, self.Y0, self.Y1 = X0, X1, Y0, Y1        # pixels inside the svg (Y0 bottom)

    def X(self, v):
        return self.X0 + (v - self.x0) / (self.x1 - self.x0) * (self.X1 - self.X0)

    def Y(self, v):
        return self.Y0 - (v - self.y0) / (self.y1 - self.y0) * (self.Y0 - self.Y1)


def path(xs, ys, ax):
    pts = [(ax.X(x), ax.Y(y)) for x, y in zip(xs, ys) if np.isfinite(y)]
    return 'M' + ' L'.join(f'{a:.1f} {b:.1f}' for a, b in pts)


# ====================================================================== data
ref = pd.read_csv(T + 'levers_reference.csv').set_index('item')
TOD, R61 = ref.loc['today (2011-2025)'], ref.loc['1961-1990']
GAP_S = R61.store_mil_m3 - TOD.store_mil_m3
GAP_D = TOD.days_without_groundwater_flow - R61.days_without_groundwater_flow
hs = pd.read_parquet(ROOT + 'data/results/goals/hist_scores.parquet').set_index('period')
sto = pd.read_parquet(ROOT + 'data/results/goals/hist_storage_m.parquet')
r_ = pd.read_csv(T + 'levers_runs.csv')                                      # every lever run: designed sample and optima
NR, NS = len(r_), int((r_['round'].astype(str) == '0').sum())
NO = NR - NS
ERR = pd.read_csv(T + 'levers_portfolios.csv').surrogate_error_days.abs().mean()

# ====================================================================== 2 goals
s61, s11 = hs.loc['1961-1990'], hs.loc['2011-2025']
d_soil = (s61.store_soil - s11.store_soil) * MM
d_gw = (s61.store_groundwater - s11.store_groundwater) * MM
d_res = (s11.store_reservoirs - s61.store_reservoirs) * MM
body = header('Dva cíle', 'Dva deficity, měřené proti letům 1961–1990')
body += f'''<div class="row" style="margin-top:56px;gap:48px;flex:1">
<div class="card rise" style="--i:1;flex:1;padding:48px;gap:20px">
<p class="tag">Cíl 1 · voda zadržená v povodí</p>
<div style="display:flex;flex-direction:row;align-items:baseline;gap:20px"><p class="num o">−{th(GAP_S)}</p><p style="font-family:'Fraunces',Georgia,serif;font-size:56px;font-weight:600;color:{MUTED}">mil. m³</p></div>
<p>méně vody v půdách, podzemní vodě a nádržích v letech 2011–2025 než v letech 1961–1990, tedy o {th(100 * GAP_S / R61.store_mil_m3)} %.</p>
<hr class="rule">
<p class="sm">Půdy {sg(-d_soil)} · podzemní voda {sg(-d_gw)} · nově postavené nádrže {sg(d_res)} mil. m³</p>
</div>
<div class="card rise" style="--i:2;flex:1;padding:48px;gap:20px">
<p class="tag">Cíl 2 · malé toky tečou jako dřív</p>
<div style="display:flex;flex-direction:row;align-items:baseline;gap:20px"><p class="num o">+{GAP_D:.0f}</p><p style="font-family:'Fraunces',Georgia,serif;font-size:56px;font-weight:600;color:{MUTED}">dní</p></div>
<p>ročně bez průtoku z podzemní vody na 23{NB}140 km toků 1. a 2. řádu: tehdy {R61.days_without_groundwater_flow:.0f} dní, dnes {TOD.days_without_groundwater_flow:.0f}.</p>
<hr class="rule">
<p class="sm">Délka toků suchých přes 90 dní v roce: {th(R61.km_dry_over_90_days)} → {th(TOD.km_dry_over_90_days)} km</p>
</div>
</div>'''
section('goals', body, notes=(
    "1961–1990 je nejstarší třicetiletí, které záznamy dovolí; denní řady začínají v roce 1961. Zadržená voda je zásoba: půdy a mokřady, "
    "obě zásoby podzemní vody, nádrže. Menší odtok není totéž, protože odtok klesá i tehdy, když se voda vypaří. "
    "Cíl 2 počítá malý tok jako tekoucí jen tehdy, když ho napájí podzemní voda, takže vlna po přeháňce se jako průtok nepočítá. "
    f"Při volnějším počítání (jakákoli voda v korytě) vychází {R61.days_any_flow:.0f} a {TOD.days_any_flow:.0f} dní."),
    source=f'Model, pozorované klima. Zadržená voda: průměr období. Malé toky: průměr 55{NB}611 mapovaných úseků vážený délkou.')

# ====================================================================== 3 basin map
mw, mh = 1020, 1020 / 1.4565
mx, my = 128, 262
cities = {'Brno': (0.401, 0.623), 'Olomouc': (0.548, 0.38), 'Zlín': (0.669, 0.574), 'Jihlava': (0.136, 0.541),
          'Znojmo': (0.269, 0.833), 'Hodonín': (0.546, 0.803)}
body = header('Povodí', 'Povodí Moravy a Dyje, dílčí povodí po dílčím povodí')
body += f'<img class="fadein" src="{IMG_ROCK}" alt="Mapa povodí Moravy a Dyje zbarvená podle pěti skupin hornin modelu, hlavní řeky modře" style="position:absolute;left:{mx}px;top:{my}px;width:{mw}px;height:{mh:.0f}px;object-fit:contain;--i:1">\n'
for n, (fx, fy) in cities.items():
    cx, cy = mx + fx * mw, my + fy * mh
    body += f'<x-shape kind="ellipse" style="position:absolute;left:{cx - 7:.0f}px;top:{cy - 7:.0f}px;width:14px;height:14px;background:{INK};border:3px solid {PAPER}"></x-shape>\n'
    body += lab(cx + 12, cy, n, cls='lab', w=len(n) * 15 + 16, style=f'font-weight:600;color:{INK};background:{PAPER};padding:0 6px;border-radius:4px')
rocks = [('#C9B79C', 'Krystalinikum', ''), ('#D9782D', 'Flyš', ''),
         ('#E9DDB5', 'Neogenní pánve', ''), ('#8FA3AE', 'Kulm', ''), ('#B9C7A2', 'Křída a perm', '')]
facts = [(f'25{NB}379 km²', 'modelová oblast v ČR, Rakousku a na Slovensku'), (f'2{NB}918', 'dílčích povodí, počítaných den po dni'),
         (f'55{NB}611', 'mapovaných toků až po prameny'), ('39', 'nádrží, každá s vlastním pravidlem'),
         ('1960–2025', 'pozorované klima; 68 scénářů do roku 2100')]
body += '<div style="position:absolute;left:1220px;top:280px;width:572px;display:flex;flex-direction:column;gap:16px">\n'
for i, (a, b) in enumerate(facts):
    body += (f'<div class="rise" style="--i:{i + 1};display:flex;flex-direction:column;gap:2px">'
             f'<p style="font-family:\'Fraunces\',Georgia,serif;font-size:44px;font-weight:600;color:{INK};line-height:1.1">{a}</p>'
             f'<p class="sm">{b}</p></div>\n')
body += '</div>\n'
body += '<div style="position:absolute;left:1220px;top:830px;width:572px;display:flex;flex-direction:row;flex-wrap:wrap;gap:12px 28px">\n'
for c, n, a in rocks:
    body += (f'<div style="display:flex;flex-direction:row;align-items:center;gap:12px"><div style="width:22px;height:22px;border-radius:4px;background:{c}"></div>'
             f'<p class="lab">{n}</p></div>\n')
body += '</div>\n'
section('basin', body, notes=(
    "Pět skupin hornin určuje, jak rychle se déšť dostane do země a jak dlouho podzemní voda napájí toky. Flyš karpatského "
    "východu, oranžově, propouští málo vody: většina deště tam rychle odteče. To bude rozhodovat o tom, kde se retence vyplatí."))

# ====================================================================== 4 climate
h = pd.read_csv(T + 'hist_basin_yearly.csv', index_col=0)
base = h.loc[1961:1990].mean()
idx = (h / base * 100).rolling(5, center=True).mean()
yrs = idx.index.values
ch = {k: 100 * (h.loc[2011:2025, k].mean() / base[k] - 1) for k in ('p_mm', 'pet_mm', 'runoff_mm', 'recharge_mm')}
W_, H_ = 1180, 560
ax = Axis(1960, 2026, 60, 125, 70, W_ - 10, H_ - 40, 10)
g = ''
for v in (60, 80, 100, 120):
    g += f'<line x1="{ax.X0}" x2="{ax.X1}" y1="{ax.Y(v):.1f}" y2="{ax.Y(v):.1f}" stroke="{INK if v == 100 else RULE}" stroke-width="{1.5 if v == 100 else 1}"/>'
g += f'<rect x="{ax.X(1961):.1f}" y="{ax.Y1}" width="{ax.X(1990) - ax.X(1961):.1f}" height="{ax.Y0 - ax.Y1}" fill="{INK}" fill-opacity="0.05"/>'
for k, c, wdt in (('pet_mm', ORANGE, 4), ('p_mm', BLUE, 4), ('runoff_mm', INK, 6)):
    g += f'<path d="{path(yrs, idx[k].values, ax)}" fill="none" stroke="{c}" stroke-width="{wdt}" stroke-linejoin="round" stroke-linecap="round"/>'
cx0, cy0 = 128, 330
body = header('Klima', 'Srážky beze změny, výpar nahoru, odtok dolů')
body += svg(cx0, cy0, W_, H_, g, 'Pětiletý klouzavý průměr srážek, potenciálního výparu a modelovaného odtoku v povodí, 1961 až 2025, index 1961–1990 = 100')
for v in (60, 80, 100, 120):
    body += lab(cx0 + ax.X0 - 12, cy0 + ax.Y(v), str(v), align='right', w=60)
for y in (1970, 1980, 1990, 2000, 2010, 2020):
    body += lab(cx0 + ax.X(y), cy0 + H_ - 14, str(y), align='center', w=80)
body += lab(cx0 + ax.X(1975.5), cy0 + ax.Y(123), '1961–1990 = 100', align='center', w=260)
last = idx.dropna().iloc[-1]
ends = (('Potenciální výpar', 'pet_mm', ORANGE), ('Srážky', 'p_mm', BLUE), ('Odtok', 'runoff_mm', INK))
for name, k, c in ends:
    body += lab(cx0 + ax.X(yrs[-3]) + 14, cy0 + ax.Y(last[k]), f'{name}', style='font-weight:600', color=c, w=260)
body += f'''<div style="position:absolute;left:1572px;top:350px;width:220px;display:flex;flex-direction:column;gap:28px">
<div class="rise" style="--i:3"><p class="num b" style="font-size:72px">{sg(ch["p_mm"])} %</p><p class="sm">srážky</p></div>
<div class="rise" style="--i:4"><p class="num o" style="font-size:72px">{sg(ch["pet_mm"])} %</p><p class="sm">potenciální výpar</p></div>
<div class="rise" style="--i:5"><p class="num" style="font-size:72px">{sg(ch["runoff_mm"])} %</p><p class="sm">odtok;<br>stanice −28 %</p></div>
</div>'''
body = body.replace(f'left:{cx0 + ax.X(yrs[-3]) + 14:.0f}px', f'left:{cx0 + ax.X(yrs[-3]) + 14:.0f}px')
section('climate', body, notes=(
    f"Změny jsou 2011–2025 proti 1961–1990. Srážky se téměř nezměnily. Potenciální výpar vzrostl o {ch['pet_mm']:.0f} % s oteplením o 1,7 °C, "
    "větším slunečním zářením u země a opraveným větrem. Model zachycuje měřený pokles průtoků: −27 % proti −28 % na 96 stanicích. "
    f"Doplňování podzemní vody kleslo o {abs(ch['recharge_mm']):.0f} %. Vysychání je klimatické: užívání vody bere asi 2 % odtoku."),
    source='Průměry za povodí, pětiletý klouzavý průměr. Odtok modelovaný; měřený průměrný průtok na 96 stanicích klesl o 28 %.')

# ====================================================================== 5 stored water
y = sto.groupby(sto.index.year).mean()
y = y.loc[1960:2025] * MM
anom = y - y.loc[1961:1990].mean()
anom = anom.rolling(5, center=True).mean()
W_, H_ = 1180, 560
ax = Axis(1960, 2026, -1300, 500, 90, W_ - 10, H_ - 40, 10)
g = ''
for v in (-1200, -800, -400, 0, 400):
    g += f'<line x1="{ax.X0}" x2="{ax.X1}" y1="{ax.Y(v):.1f}" y2="{ax.Y(v):.1f}" stroke="{INK if v == 0 else RULE}" stroke-width="{1.5 if v == 0 else 1}"/>'
g += f'<rect x="{ax.X(2011):.1f}" y="{ax.Y1}" width="{ax.X(2025) - ax.X(2011):.1f}" height="{ax.Y0 - ax.Y1}" fill="{ORANGE}" fill-opacity="0.07"/>'
series = (('soil', 'Půdy a mokřady', ORANGE_L, 4), ('groundwater', 'Podzemní voda', BLUE, 4), ('reservoirs', 'Nádrže', '#8FA3AE', 4), ('total', 'Celkem', INK, 6))
for k, n, c, wdt in series:
    g += f'<path d="{path(anom.index.values, anom[k].values, ax)}" fill="none" stroke="{c}" stroke-width="{wdt}" stroke-linejoin="round" stroke-linecap="round"/>'
cx0, cy0 = 128, 330
body = header('Cíl 1 · zadržená voda', 'Povodí zadržuje méně vody než dřív')
body += svg(cx0, cy0, W_, H_, g, 'Pětiletý klouzavý průměr vody zadržené v půdách, podzemní vodě a nádržích, rozdíl proti 1961–1990 v milionech m³, 1962 až 2023')
for v in (-1200, -800, -400, 0, 400):
    body += lab(cx0 + ax.X0 - 12, cy0 + ax.Y(v), th(v) if v <= 0 else '+' + th(v), align='right', w=90)
for yy in (1970, 1980, 1990, 2000, 2010, 2020):
    body += lab(cx0 + ax.X(yy), cy0 + H_ - 14, str(yy), align='center', w=80)
lasty = anom.dropna().index[-1]
ys = sorted([(ax.Y(anom.loc[lasty, k]), k, n, c) for k, n, c, wdt in series])
placed = []
for yy, k, n, c in ys:
    if placed and yy < placed[-1] + 32:
        yy = placed[-1] + 32
    placed.append(yy)
    body += lab(cx0 + ax.X(lasty) + 14, cy0 + yy, n, style='font-weight:600', color={ORANGE_L: '#A8551A', '#8FA3AE': MUTED}.get(c, c), w=250)
body += lab(cx0 + ax.X(2018), cy0 + ax.Y(440), '2011–2025', align='center', w=160, color=ORANGE)
body += f'''<div class="rise" style="--i:3;position:absolute;left:1572px;top:350px;width:220px;display:flex;flex-direction:column;gap:6px">
<p class="num o" style="font-size:72px">−{th(GAP_S)}</p><p class="sm">mil. m³, průměr 2011–2025 proti 1961–1990</p></div>'''
section('stored', body, notes=(
    f"Každá čára je rozdíl proti průměru 1961–1990, vyhlazený přes pět let. Půdy drží o {th(d_soil)} mil. m³ méně, podzemní voda o {th(d_gw)} méně. "
    f"Nádrže postavené po roce 1961 drží o {th(d_res)} více, což vyrovná jen část. Suché roky 2015–2019 stáhly povodí asi o 1 200 mil. m³ pod dřívější průměr. "
    "1 mm vody nad povodím je 25,4 mil. m³."),
    source='Model, historický běh s nádržemi od roku jejich výstavby. 1 mm nad povodím = 25,4 mil. m³.')

# ====================================================================== 6 streams
body = header('Cíl 2 · malé toky', 'Malé toky jsou déle bez podzemní vody')
iw, ih = 980, 980 / 1.4565
body += f'<img class="fadein" src="{IMG_LIGHT}" alt="Mapa všech mapovaných toků v povodí; malé toky zbarvené od modré (méně dní bez průtoku z podzemní vody než v letech 1961–1990) po oranžovou (více dní)" style="position:absolute;left:128px;top:262px;width:{iw}px;height:{ih:.0f}px;object-fit:contain;--i:1">\n'
# legend
body += f'<div style="position:absolute;left:128px;top:356px;width:330px;height:18px;border-radius:9px;background:linear-gradient(90deg,#2B7BB9 0%,#9FC3DD 15%,#E7E1D6 25%,#F0B27A 50%,#D9782D 75%,#9C4A12 100%)"></div>\n'
for v, fx in ((-30, 0.0), (0, 0.25), ('+30', 0.5), ('+90 dní', 1.0)):
    body += lab(128 + fx * 330, 404, str(v).replace('-', '−'), align='center' if fx > 0 else 'left', w=130 if fx < 1 else 110, style=f'background:{PAPER};border-radius:4px' if fx == 1 else '')
body += lab(128, 300, 'Změna počtu dní v roce bez průtoku z podzemní vody, 2011–2025', w=520, style=f'white-space:normal;line-height:1.2;background:{PAPER};padding:2px 6px;border-radius:4px')
# bars
per = [('1961–1990', s61), ('1991–2020', hs.loc['1991-2020']), ('2011–2025', s11), ('sucho 2015–2019', hs.loc['2015-2019'])]
bx, bw = 1210, 440
body += f'<p class="tag" style="position:absolute;left:1210px;top:300px;width:582px">Dní v roce bez průtoku z podzemní vody</p>\n'
body += f'<p class="sm" style="position:absolute;left:1210px;top:338px;width:582px">Toky 1. a 2. řádu, 23{NB}140 km</p>\n'
for i, (n, r) in enumerate(per):
    yv = 430 + i * 96
    v = r['small:dry_base']
    body += lab(bx, yv - 14, n, w=400, style=f'color:{BODY}')
    col = BLUE if i == 0 else ORANGE
    body += f'<div class="rise" style="--i:{i + 2};position:absolute;left:{bx}px;top:{yv + 12}px;width:{v / 160 * bw:.0f}px;height:34px;border-radius:0 6px 6px 0;background:{col}"></div>\n'
    body += lab(bx + v / 160 * bw + 14, yv + 29, f'{v:.0f}', w=80, style=f'font-weight:600;color:{INK};font-size:28px')
body += f'<p class="sm" style="position:absolute;left:1210px;top:840px;width:582px">1. řád: {s61["o1:dry_base"]:.0f} → {s11["o1:dry_base"]:.0f} dní. 2. řád, potoky, které lidé znají jako stálé: {s61["o2:dry_base"]:.0f} → {s11["o2:dry_base"]:.0f}.</p>\n'
section('streams', body, notes=(
    "Simuluje se každý z 55 611 mapovaných úseků. Úsek se v daný den počítá jako suchý, když ho nenapájí podzemní voda: vlny po deštích se nepočítají. "
    "Změna je soustředěna v pramenných oblastech; větší toky se téměř nemění. Terénní průzkum vyschlých toků nebyl k dispozici, takže údaj pro jednotlivý potok "
    "je orientační; na 77 malých stanicích model sleduje měřené dny s téměř nulovým průtokem (5,9 % proti 7,3 % v letech 2015–2019)."))
print('ok part 1')

# ====================================================================== 7 data
rows = [('Počasí', f'Stanice ČHMÚ: 1{NB}018 srážkoměrných, 486 teplotních, 403 větrných; měřené záření; E-OBS v zahraničí', 'Denní vstupy pro každé povodí, 1960–2025'),
        ('Průtoky', '225 stanic ČHMÚ, 11 rakouských stanic eHYD', 'Kalibrace a ověření na 174 stanicích'),
        ('Podzemní voda', f'1{NB}124 vrtů a pramenů (ČHMÚ)', 'Ověření paměti podzemní vody'),
        ('Toky a terén', 'Toky DIBAVOD 1 : 10 000, povodí ČHMÚ, Copernicus DEM', f'55{NB}611 úseků ve 2{NB}918 dílčích povodích'),
        ('Půdy a horniny', 'ISRIC SoilGrids 250 m, hydrogeologické rajony', 'Vodní kapacita, pět skupin hornin'),
        ('Krajina, plodiny, les', 'WorldCover, CORINE, HILDA+, osevní plochy ČSÚ, NLI', 'Využití území a plodiny po letech, holiny'),
        ('Užívání vody a stavby', 'Povodí Moravy, mapa meliorací MZe, Generel LAPV, ČSÚ', 'Pravidla 39 nádrží, odběry, drenáže'),
        ('Budoucí klima', 'CMIP6, 33 + 35 běhů modelů (SSP2-4.5, SSP5-8.5)', 'Klima do roku 2100, hodnoceno 2041–2070')]
body = header('Data', 'Co vstoupilo do modelu')
body += '<div class="rise" style="--i:1;margin-top:40px"><table style="width:1664px;font-size:26px">\n<tr><th style="width:330px">Co</th><th style="width:790px">Zdroj</th><th>K čemu</th></tr>\n'
for a, b, c in rows:
    body += f'<tr><td style="font-weight:600">{a}</td><td>{b}</td><td>{c}</td></tr>\n'
body += '</table></div>\n'
section('data', body, notes=(
    "Vše z veřejných zdrojů. Asi 22 GB surových dat, která znovu stáhnou skripty projektu. Co se získat nepodařilo: "
    "manipulační řády přehrad (veřejný je jen dispečerský graf Vranova), slovenské stanice, krajské řady osevních ploch před rokem 2000. "
    "Pravidla přehrad byla místo toho odvozena z jejich měřených odtoků a objemů."),
    source='Úplný seznam s licencemi: docs/DATA.md v repozitáři projektu.')

# ====================================================================== 8 model
steps = [('Počasí', 'Déšť, sníh a potenciální výpar, každý den, každé povodí'),
         ('Povrch', 'Koruny, sníh a půda na šesti typech pokryvu; přívalový déšť plnou půdu obteče'),
         ('Rychlá zásoba', 'Povrchový a drenážní odtok; sem opatření přidávají retenci a vsakování'),
         ('Podzemní voda', 'Dvě zásoby na pěti skupinách hornin; čerpají z ní stromy v nivách'),
         ('Toky a řeky', f'55{NB}611 úseků, 39 nádrží, užívání vody')]
body = header('Model', 'Jeden den, jedno povodí: kam jde déšť')
body += '<div style="display:flex;flex-direction:row;align-items:stretch;margin-top:64px">\n'
for i, (a, b) in enumerate(steps):
    if i:
        body += f'<div style="width:44px;display:flex;flex-direction:column;justify-content:center"><x-shape kind="arrow-right" style="width:40px;height:22px;background:{BLUE}"></x-shape></div>\n'
    bg = DEEP if i == 3 else '#FBFAF6'
    tc = PAPER if i == 3 else INK
    bc = '#BCD2DE' if i == 3 else BODY
    body += (f'<div class="rise" style="--i:{i + 1};flex:1;background:{bg};border:2px solid {DEEP if i == 3 else RULE};border-radius:16px;padding:28px;display:flex;flex-direction:column;gap:12px">'
             f'<p style="font-size:24px;font-weight:600;color:{BLUE_L if i == 3 else BLUE}">{i + 1}</p><h3 style="color:{tc}">{a}</h3><p class="sm" style="color:{bc}">{b}</p></div>\n')
body += '</div>\n'
facts = [('46', 'parametrů; 44 kalibrováno na 118 stanicích metodou DDS, 1981–2010'),
         ('0,70', 'medián KGE na kalibračních stanicích; 0,64 v letech 2011–2025, které kalibrace neviděla'),
         ('40 s', 'na celé povodí, 1960–2025, všechna dílčí povodí a všechny úseky')]
body += '<div class="row" style="margin-top:56px;gap:48px">\n'
for i, (a, b) in enumerate(facts):
    body += f'<div class="rise" style="--i:{i + 6};flex:1;display:flex;flex-direction:column;gap:8px"><p class="num" style="font-size:72px">{a}</p><p class="sm">{b}</p></div>\n'
body += '</div>\n'
section('model', body, notes=(
    "Denní model typu HBV napsaný pro toto povodí. Každé z 2 918 dílčích povodí má šest typů pokryvu s vlastní půdní zásobou; "
    "ty odtékají do rychlé zásoby a dvou zásob podzemní vody, jejichž chování závisí na skupině hornin. Průtok se vede sítí "
    "přes 39 nádrží, každou řízenou pravidlem odvozeným z jejích záznamů, a kolem všech evidovaných odběrů. "
    "Průtok v každém mapovaném úseku se odvozuje z jeho dílčího povodí a aktivní síť koryt se zkracuje, jak klesá podzemní voda. "
    "Retence a vsakování byly přidány pro tuto studii; když jsou vypnuté, model přesně opakuje dřívější výsledky."))

# ====================================================================== 9 validation
c = pd.read_csv(T + 'validation_change_gauges.csv')
v = pd.read_csv(T + 'validation_summary.csv')
k = lambda per, cal: v[(v.period == per) & (v.calibrated == cal)].kge.iloc[0]
W_ = H_ = 620
ax = Axis(-60, 10, -60, 10, 70, W_ - 10, H_ - 50, 10)
g = ''
for t in (-60, -40, -20, 0):
    g += f'<line x1="{ax.X0}" x2="{ax.X1}" y1="{ax.Y(t):.1f}" y2="{ax.Y(t):.1f}" stroke="{RULE}"/>'
    g += f'<line y1="{ax.Y1}" y2="{ax.Y0}" x1="{ax.X(t):.1f}" x2="{ax.X(t):.1f}" stroke="{RULE}"/>'
g += f'<line x1="{ax.X(-60):.1f}" y1="{ax.Y(-60):.1f}" x2="{ax.X(10):.1f}" y2="{ax.Y(10):.1f}" stroke="{INK}" stroke-width="2" stroke-dasharray="6 5"/>'
for r in c.itertuples():
    yv = min(max(r.dq_actual, -59), 9)
    g += f'<circle cx="{ax.X(r.dq_obs):.1f}" cy="{ax.Y(yv):.1f}" r="7" fill="{BLUE}" fill-opacity="0.75" stroke="{PAPER}" stroke-width="1.5"/>'
med_o, med_m = c.dq_obs.median(), c.dq_actual.median()
g += f'<circle cx="{ax.X(med_o):.1f}" cy="{ax.Y(med_m):.1f}" r="13" fill="{ORANGE}" stroke="{PAPER}" stroke-width="3"/>'
cx0, cy0 = 128, 290
body = header('Ověření', 'Model zachycuje vysychání stanici po stanici')
body += svg(cx0, cy0, W_, H_, g, f'Změna průměrného průtoku mezi 1961–1990 a 2011–2025 na {len(c)} stanicích, měřená proti modelované')
for t in (-60, -40, -20, 0):
    body += lab(cx0 + ax.X0 - 10, cy0 + ax.Y(t), f'{t}'.replace('-', '−') + ' %', align='right', w=90)
    body += lab(cx0 + ax.X(t), cy0 + H_ - 20, f'{t}'.replace('-', '−') + ' %', align='center', w=90)
body += lab(cx0 + ax.X(-25), cy0 + H_ + 16, 'Měřená změna průměrného průtoku', align='center', w=420)
body += lab(cx0 + ax.X0 - 60, cy0 - 18, 'Modelovaná změna', w=300)
body += lab(cx0 + ax.X(-58), cy0 + ax.Y(4), f'Medián: měřeno {med_o:.0f} %, model {med_m:.0f} %'.replace('-', '−'), w=480, color=ORANGE, style='font-weight:600')
tab = [('Stanice', '1981–2010', '1962–1980', '2011–2025'), ('Kalibrační (118)', f'{k("cal 1981-2010", True):.2f}', f'{k("val 1962-1980", True):.2f}', f'{k("val 2011-2025", True):.2f}'),
       ('Nepoužité při kalibraci', f'{k("cal 1981-2010", False):.2f}', f'{k("val 1962-1980", False):.2f}', f'{k("val 2011-2025", False):.2f}')]
tab = [tuple(x.replace('.', ',') if x[:1] == '0' else x for x in r) for r in tab]
body += '<div style="position:absolute;left:920px;top:300px;width:872px;display:flex;flex-direction:column;gap:22px">\n<p class="tag">Denní průtok, medián Kling–Gupta efektivity (KGE)</p>\n<table style="width:872px;font-size:26px">\n'
for i, r in enumerate(tab):
    cell = 'th' if i == 0 else 'td'
    body += '<tr>' + ''.join(f'<{cell}{" style=&quot;width:340px&quot;" if j == 0 and i == 0 else ""}>{x}</{cell}>' for j, x in enumerate(r)).replace('&quot;', '"') + '</tr>\n'
body += '</table>\n<p class="tag" style="margin-top:24px">Změna 1961–1990 → 2011–2025</p>\n<table style="width:872px;font-size:26px">\n<tr><th style="width:340px"></th><th>Měřeno</th><th>Model</th></tr>\n'
body += f'<tr><td>Průměrný průtok</td><td>{med_o:.0f} %</td><td>{med_m:.0f} %</td></tr>\n<tr><td>Malý průtok Q355</td><td>{c.dq355_obs.median():.0f} %</td><td>{c.dq355_actual.median():.0f} %</td></tr>\n'.replace('-', '−')
body += '</table>\n</div>\n'
section('validation', body, notes=(
    "Každý bod je stanice se záznamy v obou obdobích. Body na čárkované čáře znamenají, že model zachycuje měřenou změnu. "
    "Vysychání sedí v mediánu i ve většině rozptylu; jednotlivé pětileté bloky se stále liší asi o 10 %. "
    "Shoda na stanicích nepoužitých při kalibraci, v letech, které kalibrace neviděla, je 0,56. Známé chyby: velké letní povodně jsou stále "
    "příliš malé a od roku 2021 tečou řeky od srpna do ledna o 10–30 % pod modelem, z důvodů, které se nenašly."),
    source=f'{len(c)} stanic se záznamy v obou obdobích. Modelováno s historickými nádržemi a užíváním vody.')

# ====================================================================== 10 land cover
cb = pd.read_csv(T + 'cover_balance.csv')
cb = cb[cb.zone == 'basin'].set_index('cover')
covs = [('forest_conifer', 'Jehličnatý les'), ('forest_broadleaved', 'Listnatý nebo smíšený les'), ('clearcut', 'Čerstvá holina'),
        ('grass', 'Louka a pastvina'), ('crop', 'Orná půda, dnešní plodiny'), ('crop_drained', 'Orná půda s drenáží'),
        ('crop_spring_barley', 'Jarní ječmen'), ('crop_winter_wheat', 'Ozimá pšenice'), ('crop_perennial_fodder', 'Jetel a vojtěška'),
        ('bare', 'Holá půda celý rok'), ('builtup', 'Zastavěná plocha'), ('sealed', 'Zcela zpevněná plocha'), ('water', 'Vodní plocha a mokřad')]
body = header('Krajinný pokryv', 'Kam jde roční srážka podle krajinného pokryvu')
x0, bw, y0, rh = 560, 1000, 330, 44
body += f'<div style="position:absolute;left:{x0}px;top:278px;display:flex;flex-direction:row;gap:36px">'
for cc, n in ((ORANGE_L, 'Vypaří se'), ('#9FB2BD', 'Rychle odteče'), (BLUE, 'Doplní podzemní vodu')):
    body += f'<div style="display:flex;flex-direction:row;align-items:center;gap:10px"><div style="width:22px;height:22px;border-radius:4px;background:{cc}"></div><p class="lab">{n}</p></div>'
body += '</div>\n'
for i, (key, n) in enumerate(covs):
    r = cb.loc[key]
    yy = y0 + i * rh
    body += lab(128, yy + 17, n, w=420, style=f'color:{INK}')
    xa = x0
    for val, col in ((r.evaporation_pct, ORANGE_L), (r.fast_runoff_pct, '#9FB2BD'), (r.to_groundwater_pct, BLUE)):
        wv = bw * val / 100
        if wv > 0.5:
            body += f'<div style="position:absolute;left:{xa:.0f}px;top:{yy:.0f}px;width:{wv:.0f}px;height:34px;background:{col}"></div>\n'
        xa += wv
    body += lab(x0 + bw + 18, yy + 17, f'{r.to_groundwater_pct:.0f} %', w=90, style=f'font-weight:600;color:{BLUE}')
body += lab(x0 + bw + 18, 300, 'do podzemí', w=170, style=f'color:{BLUE}')
section('landcover', body, notes=(
    "Model běžel s celým povodím vždy pod jedním pokryvem, takže každý pokryv dostane stejné srážky (661 mm ročně, 1991–2020) "
    "a stejné půdy. Vegetace vodu spotřebovává: čím déle pokryv zelená, tím méně vody dojde do podzemí. Holiny a holá půda "
    "pošlou dolů nejvíc; zpevněné plochy a vodní hladiny nic. Řádky jehličnatého a listnatého lesa stojí na jednom předpokladu, že "
    "listnaté porosty vypaří o 12 % méně. Měření ukazují stejným směrem: lyzimetry pod bukem propustí 15–25 % srážek, pod mladou borovicí téměř nic."),
    source='Model, celé povodí vždy pod jedním pokryvem, 1991–2020, 661 mm srážek ročně. Plodiny: koeficienty FAO-56.')
print('ok part 2')

# ====================================================================== 11 levers
lv = [('Přeměna lesa', '0–100 % jehličnatých porostů', 'Listnaté a smíšené porosty vypaří o 12 % méně (předpoklad)'),
      ('Malá retence, ×5', '0–6 mm na každé skupině hornin', 'Zadrží povrchový odtok a nechá ho vsáknout'),
      ('Zpevněné plochy', '0–100 % ze 149 km²', 'Střechy, silnice a dvory odvádějí vodu do země, ne do kanalizace'),
      ('Uzavřené drenáže', f'0–100 % z 1{NB}806 km²', 'Odvodněná pole se chovají jako neodvodněná'),
      ('Péče o půdu', '0–20 %', 'Víc vody dostupné rostlinám na orné půdě'),
      ('Víceleté pícniny', '3–30 % (dnes 12 %)', 'Jetel, vojtěška a tráva na orné půdě'),
      ('Jarní obiloviny', '5–40 % (dnes 12 %)', 'Jarní ječmen, pšenice a oves; strniště od července'),
      ('Orná půda na louky', '0–30 % orné půdy', 'Přesun do třídy luk'),
      ('Orná půda na les', '0–20 % orné půdy', 'Přesun do třídy lesa'),
      ('Rybníky a mokřady', '0–3 % zemědělské půdy', 'Vodní plocha; stojatá voda počítána do hloubky 1 m')]
body = header('Páky', 'Čtrnáct pák, každá od dneška po technické maximum')
body += '<div class="rise" style="--i:1;margin-top:40px"><table style="width:1664px;font-size:26px">\n<tr><th style="width:360px">Páka</th><th style="width:460px">Rozsah</th><th>Co se v modelu mění</th></tr>\n'
for a, b, c_ in lv:
    body += f'<tr><td style="font-weight:600">{a}</td><td>{b}</td><td>{c_}</td></tr>\n'
body += '</table></div>\n'
body += f'<p class="sm" style="margin-top:28px">Mezi pákami nejsou nádrže (přidají zadrženou vodu, ale žádný malý tok nezasáhnou), náklady ani úpravy koryt. Plán na konci přidává čtyři další.</p>\n'
section('levers', body, notes=(
    "Retence se nastavuje zvlášť pro pět skupin hornin, proto je pák čtrnáct. Zastupuje suché nádrže, zasakovací pásy, "
    "obnovené mokré nivy a malé přehrážky. Předpoklad: zachytí polovinu rychlého odtoku povodí, denně nechá vsáknout "
    "desetinu obsahu a je půl metru hluboká. Páky plodin používají koeficienty FAO-56 s dnešním porostem. "
    "Do modelu kvůli tomu přibyly dva mechanismy: retenční zásoba a vsakování odtoku ze zpevněných ploch. "
    "Zadržená voda se vsakuje jen tak rychle, jak ji hornina přijme: od 0,5 mm denně ve flyši po 4,6 v krystaliniku."))

# ====================================================================== 12 method
st_ = [('Vzorek', f'{NS} nastavení pák: dnešek, každá páka na obou koncích a latinská hyperkrychle. Každé je plný běh modelu.'),
       ('Učení', 'Lineární model a Gaussovský proces pro každý výstup, naučené na bězích modelu.'),
       ('Hledání', 'SLSQP z 51 startů na náhradním modelu: čtyři úrovně ambicí, váhy cílů, objemy retence.'),
       ('Ověření', f'Každé optimum znovu spočteno modelem a přidáno do trénovacích dat. Dvě kola a závěrečná kontrola, běhů: {NO}.')]
fit = pd.read_csv(T + 'levers_surrogate_fit.csv').set_index('output')
body = header('Metoda', 'Vzorek, náhradní model, hledání, ověření')
body += '<div style="display:flex;flex-direction:row;align-items:stretch;margin-top:56px">\n'
for i, (a, b) in enumerate(st_):
    if i:
        body += f'<div style="width:56px;display:flex;flex-direction:column;justify-content:center;align-items:center"><x-shape kind="arrow-right" style="width:44px;height:24px;background:{BLUE}"></x-shape></div>\n'
    body += (f'<div class="card rise" style="--i:{i + 1};flex:1"><p class="num b" style="font-size:72px">{i + 1}</p>'
             f'<h3>{a}</h3><p class="sm">{b}</p></div>\n')
body += '</div>\n'
body += f'''<div class="row" style="margin-top:56px;gap:48px">
<div class="rise" style="--i:5;flex:1"><p class="num" style="font-size:72px">{cz(fit.loc["dryb_small", "rmse"], 1)} dne</p><p class="sm">typická chyba náhradního modelu na bězích, které neviděl (deficit je {GAP_D:.0f} dní)</p></div>
<div class="rise" style="--i:6;flex:1"><p class="num" style="font-size:72px">{fit.loc["store_total", "rmse"]:.0f} mil. m³</p><p class="sm">totéž pro zadrženou vodu (deficit je {th(GAP_S)} mil. m³)</p></div>
<div class="rise" style="--i:7;flex:1"><p class="num" style="font-size:72px">{cz(ERR, 1)} dne</p><p class="sm">chyba ve výsledných optimech, ověřeno modelem</p></div>
</div>'''
section('method', body, notes=(
    "Běh modelu pro období pák trvá asi 15 sekund, což je na přímou optimalizaci ve čtrnácti rozměrech příliš pomalé. "
    "Náhradní model odpoví za mikrosekundy. Cíl 2 se hodnotí jako dny bez průtoku z podzemní vody 2011–2025 při pozorovaném klimatu, "
    "s opatřeními od roku 1996. Všechna čísla ve výsledcích jsou skutečné běhy modelu, ne hodnoty náhradního modelu."))

# ====================================================================== 13 stand-in
cv = pd.read_csv(T + 'levers_crossval.csv')
body = header('Náhradní model', 'Náhradní model předpovídá běhy, které neviděl')
for j, (t, lo, hi, step, name, unit, x0) in enumerate((('dryb_small', 85, 125, 10, 'Dny bez průtoku, malé toky', 'dne', 128),
                                                         ('store_total', 6100, 7700, 400, 'Zadržená voda, mil. m³', 'mil. m³', 990))):
    W_, H_ = 660, 560
    ax = Axis(lo, hi, lo, hi, 90, W_ - 20, H_ - 50, 10)
    g = ''
    for tt in range(lo, hi + 1, step):
        g += f'<line x1="{ax.X0}" x2="{ax.X1}" y1="{ax.Y(tt):.1f}" y2="{ax.Y(tt):.1f}" stroke="{RULE}"/>'
    g += f'<line x1="{ax.X(lo):.1f}" y1="{ax.Y(lo):.1f}" x2="{ax.X(hi):.1f}" y2="{ax.Y(hi):.1f}" stroke="{INK}" stroke-width="2" stroke-dasharray="6 5"/>'
    for r in cv.itertuples():
        col = '#8FA3AE' if str(r.round) == '0' else BLUE
        g += f'<circle cx="{ax.X(getattr(r, t)):.1f}" cy="{ax.Y(getattr(r, t + "_cv")):.1f}" r="7" fill="{col}" fill-opacity="0.8" stroke="{PAPER}" stroke-width="1.5"/>'
    y0_ = 330
    body += svg(x0, y0_, W_, H_, g, f'{name}: běh modelu proti předpovědi náhradního modelu pro běhy vynechané z učení')
    body += lab(x0, 296, name, w=640, style=f'font-weight:600;color:{INK}')
    for tt in range(lo, hi + 1, step):
        body += lab(x0 + ax.X0 - 12, y0_ + ax.Y(tt), th(tt), align='right', w=90)
        body += lab(x0 + ax.X(tt), y0_ + H_ - 22, th(tt), align='center', w=90)
    body += lab(x0 + ax.X0, y0_ + H_ + 14, 'Běh modelu →', w=240)
    body += lab(x0 + ax.X0 + 14, y0_ + 30, f'R² {cz(fit.loc[t, "r2"], 3)} · typická chyba {cz(fit.loc[t, "rmse"], 1 if j == 0 else 0)} {unit}', w=520, style=f'color:{INK}')
body += f'''<div style="position:absolute;left:1690px;top:400px;width:102px;display:flex;flex-direction:column;gap:18px">
<div style="display:flex;flex-direction:column;gap:6px"><div style="width:22px;height:22px;border-radius:11px;background:#8FA3AE"></div><p class="lab" style="white-space:normal">Vzorek</p></div>
<div style="display:flex;flex-direction:column;gap:6px"><div style="width:22px;height:22px;border-radius:11px;background:{BLUE}"></div><p class="lab" style="white-space:normal">Optima</p></div>
</div>'''
section('standin', body, notes=(
    f"Pětinásobná křížová validace na všech {NR} bězích: každý bod je běh, na kterém se náhradní model neučil. Svislá osa je "
    "jeho předpověď. Model sleduje těsně v celém rozsahu, včetně krajních nastavení, kam ho optimalizátor dotlačil. "
    "Proto je hledání důvěryhodné, a přesto bylo každé optimum znovu spočteno modelem."),
    source=f'Pětinásobná křížová validace, {NR} běhů modelu. Svisle: předpověď náhradního modelu pro běhy, na kterých se neučil.')

# ====================================================================== 14 single levers
ef = pd.read_csv(T + 'levers_effects.csv')
short = {'drains': 'Všechny drenáže uzavřené', 'forest_mix': 'Jehličnany na listnaté či smíšené', 'unseal': 'Odtok ze zpevněných ploch do země',
         'soil_cap': 'Péče o půdu, +20 % zadržené vody', 'to_grass': '30 % orné půdy na louky', 'to_forest': '20 % orné půdy na les',
         'ponds': 'Rybníky na 3 % zemědělské půdy'}
gname = {'ret_crystalline': 'krystalinikum', 'ret_flysch': 'flyš', 'ret_neogene': 'neogenní pánve', 'ret_culm': 'kulm', 'ret_cretaceous_perm': 'křída, perm'}
garea = {'ret_crystalline': 9131, 'ret_flysch': 6187, 'ret_neogene': 6606, 'ret_culm': 2168, 'ret_cretaceous_perm': 1287}


def lname(r):
    if r.lever in gname:
        return f'Retence, {gname[r.lever]} ({6 * garea[r.lever] / 1000:.0f} mil. m³)'
    if r.lever == 'fodder':
        return f'Víceleté pícniny {100 * r.value:.0f} % (dnes 12 %)'
    if r.lever == 'spring':
        return f'Jarní obiloviny {100 * r.value:.0f} % (dnes 12 %)'
    return short[r.lever]


ef = ef.sort_values('goal2_pct', ascending=False).reset_index(drop=True)
body = header('Každá páka zvlášť', 'Každá páka zvlášť, na konci svého rozsahu')
pA = (700, 1160, -20, 35)
pB = (1300, 1700, -45, 65)
y0_, rh = 350, 35
for (xa, xb, lo, hi), ttl in ((pA, 'Malé toky: vyrovnáno z deficitu 2'), (pB, 'Voda: vyrovnáno z deficitu 1')):
    body += lab(xa, 300, ttl, w=xb - xa + 80, style=f'font-weight:600;color:{INK}')
    z = xa + (0 - lo) / (hi - lo) * (xb - xa)
    body += f'<div style="position:absolute;left:{z - 1:.0f}px;top:{y0_ - 8}px;width:2px;height:{len(ef) * rh + 8}px;background:{INK}"></div>\n'
    for tt in ((-20, 0, 20) if lo == -20 else (-40, 0, 40)):
        body += lab(xa + (tt - lo) / (hi - lo) * (xb - xa), y0_ + len(ef) * rh + 18, f'{tt:+d} %'.replace('+0', '0').replace('-', '−'), align='center', w=100)
for i, r in ef.iterrows():
    yy = y0_ + i * rh
    body += lab(128, yy + 13, lname(r), w=560, style=f'color:{INK}')
    for (xa, xb, lo, hi), val in ((pA, r.goal2_pct), (pB, r.goal1_pct)):
        z = xa + (0 - lo) / (hi - lo) * (xb - xa)
        e = xa + (max(min(val, hi), lo) - lo) / (hi - lo) * (xb - xa)
        col = BLUE if val >= 0 else ORANGE
        body += f'<div style="position:absolute;left:{min(z, e):.0f}px;top:{yy:.0f}px;width:{max(abs(e - z), 2):.0f}px;height:26px;background:{col};border-radius:3px"></div>\n'
        if val >= 0:
            body += lab(e + 8, yy + 13, f'{val:+.0f}'.replace('+', '+'), w=70, style=f'font-size:24px;color:{INK}')
        else:
            body += lab(e - 8, yy + 13, f'{val:.0f}'.replace('-', '−'), w=70, align='right', style=f'font-size:24px;color:{INK}')
section('single', body, notes=(
    "Každá páka na konci svého rozsahu, ostatní na dnešní hodnotě. Modré pruhy pomáhají, oranžové škodí. Přeměna lesa je "
    "největší jednotlivá páka pro oba cíle. Retence nejvíc znamená ve flyši. Dvě páky cíle rozdělují: péče o půdu a rybníky přidají "
    "nejvíc zadržené vody, ale malým tokům uberou dny, protože voda, kterou drží, se vypaří a do podzemí nedojde. "
    "Víc víceletých pícnin škodí oběma: transpirují celé léto."))

# ====================================================================== 15 retention
efi = ef.set_index('lever')
body = header('Retence', 'O účinku retence rozhoduje, kde stojí')
mw2, mh2 = 900, 900 / 1.4565
body += f'<img class="fadein" src="{IMG_ROCK}" alt="Mapa povodí zbarvená podle pěti skupin hornin" style="position:absolute;left:128px;top:300px;width:{mw2}px;height:{mh2:.0f}px;object-fit:contain;--i:1">\n'
cent = {'ret_crystalline': (0.252, 0.577), 'ret_flysch': (0.677, 0.622), 'ret_neogene': (0.47, 0.701), 'ret_culm': (0.506, 0.395), 'ret_cretaceous_perm': (0.376, 0.38)}
for kk, (fx, fy) in cent.items():
    r = efi.loc[kk]
    vol = 6 * garea[kk] / 1000
    x, yv = 128 + fx * mw2, 300 + fy * mh2
    if kk == 'ret_cretaceous_perm':
        x -= 90
    body += (f'<p style="position:absolute;left:{x - 95:.0f}px;top:{yv - 32:.0f}px;width:190px;padding:6px 8px;border-radius:8px;background:#FBFAF6;'
             f'border:2px solid {INK if kk == "ret_flysch" else RULE};font-size:24px;line-height:1.15;text-align:center;color:{INK}">'
             f'<b>{sg(r.d_days_without_groundwater_flow, 1)} dne</b><br>{vol:.0f} mil. m³</p>\n')
body += lab(128, 300 + mh2 + 20, 'Dny získané zpět 6 mm retence na každé skupině hornin', w=880)
pts = pd.DataFrame([(0, 0)] + [(V, pd.read_csv(T + 'levers_portfolios.csv').set_index('search').loc[f'retention {V} mil. m3: fewest dry days', 'goal2_pct'])
                    for V in (10, 25, 50, 100)], columns=['v', 'g'])
W_, H_ = 640, 440
ax = Axis(0, 100, 0, 35, 70, W_ - 20, H_ - 50, 10)
g = ''
for tt in (0, 10, 20, 30):
    g += f'<line x1="{ax.X0}" x2="{ax.X1}" y1="{ax.Y(tt):.1f}" y2="{ax.Y(tt):.1f}" stroke="{INK if tt == 0 else RULE}"/>'
g += f'<path d="{path(pts.v, pts.g, ax)}" fill="none" stroke="{BLUE}" stroke-width="5" stroke-linejoin="round"/>'
for r in pts.itertuples():
    g += f'<circle cx="{ax.X(r.v):.1f}" cy="{ax.Y(r.g):.1f}" r="9" fill="{BLUE}" stroke="{PAPER}" stroke-width="2.5"/>'
x0_, y0_ = 1130, 330
body += lab(x0_, 300, 'Nejlepší rozmístění daného objemu retence', w=660, style=f'font-weight:600;color:{INK}')
body += svg(x0_, y0_, W_, H_, g, 'Vyrovnaný podíl deficitu malých toků podle objemu retence, nejlepší rozmístění')
for tt in (0, 10, 20, 30):
    body += lab(x0_ + ax.X0 - 10, y0_ + ax.Y(tt), f'{tt} %', align='right', w=80)
for tt in (0, 25, 50, 75, 100):
    body += lab(x0_ + ax.X(tt), y0_ + H_ - 22, str(tt), align='center', w=70)
body += lab(x0_ + ax.X0, y0_ + H_ + 12, 'Objem, mil. m³', w=300)
for r in pts.itertuples():
    if r.v:
        body += lab(x0_ + ax.X(r.v), y0_ + ax.Y(r.g) - 28, f'{r.g:.0f} %', align='center', w=80, style=f'color:{INK};font-weight:600')
body += f'<p class="sm" style="position:absolute;left:{x0_}px;top:{y0_ + H_ + 40}px;width:662px">Z 25 mil. m³ jde 15 do flyše a 10 do krystalinika. Nejvíc udělá prvních 10; každý další krychlový metr už méně.</p>\n'
section('retention', body, notes=(
    "Flyš propouští do země málo vody, většina deště tam rychle odteče, a proto se zadržení vyplatí nejvíc: "
    f"{cz(abs(efi.loc['ret_flysch'].d_days_without_groundwater_flow), 1)} dne za 37 mil. m³, proti {cz(abs(efi.loc['ret_crystalline'].d_days_without_groundwater_flow), 1)} za 55 mil. m³ na krystaliniku. "
    "Křivka vpravo je nejlepší rozmístění, které optimalizátor našel pro každý objem. Předpoklady o retenci (zachycený podíl odtoku, doba vsakování) "
    "se testují na jednom z dalších snímků."))

# ====================================================================== 16 statement
lc = pd.read_csv(T + 'levers_chosen.csv').set_index('portfolio')
full, half = lc.loc['everything for the streams'], lc.loc['half of everything, for the streams']
body = f'''<p class="eyebrow">Odpověď</p>
<div style="display:flex;flex-direction:row;align-items:center;gap:72px;margin-top:80px">
<p class="num rise" style="--i:1;font-size:240px;line-height:0.9">{full.goal2_pct:.0f} %</p>
<div class="rise" style="--i:2;display:flex;flex-direction:column;gap:24px;width:900px">
<p style="font-family:'Fraunces',Georgia,serif;font-size:56px;font-weight:600;line-height:1.15;color:{PAPER}">deficitu malých toků a {full.goal1_pct:.0f} % deficitu zadržené vody model vyrovná, když je téměř každá užitečná páka na technickém maximu.</p>
</div></div>
<div class="row rise" style="--i:3;margin-top:96px;gap:96px">
<div><p class="num" style="font-size:72px">{half.goal2_pct:.0f} %</p><p>deficitu malých toků s polovinou všeho</p></div>
<div><p class="num" style="font-size:72px">{lc.loc["no change of crops or land use, full"].goal2_pct:.0f} %</p><p>bez změny plodin a využití území</p></div>
<div><p class="num" style="font-size:72px">{lc.loc["25 mil. m³ of retention where it works best" if "25 mil. m³ of retention where it works best" in lc.index else "25 mil. m3 of retention where it works best"].goal2_pct:.0f} %</p><p>jen z nejlepších 25 mil. m³ retence</p></div>
</div>'''
section('statement', body, cls='deep', notes=(
    "To je hlavní zjištění. V modelu se lze oběma cílům přiblížit, ne je úplně splnit, a optimum není nijak rafinované: každá páka, která pomáhá, jde "
    "na své maximum a žádná chytrá kombinace to nepřekoná. Hledání přidává pořadí pák a to, kam má jít retence."))
print('ok part 3a')

# ====================================================================== 17 front
lr = pd.read_csv(T + 'levers_runs.csv')
lc = pd.read_csv(T + 'levers_chosen.csv')
lc['portfolio'] = lc.portfolio.str.replace('m3', 'm³')
names = {'everything for the streams': 'Vše, pro malé toky', 'everything for stored water': 'Vše, pro zadrženou vodu',
         'half of everything, for the streams': 'Polovina všeho, pro malé toky', 'half of everything, for both goals': 'Polovina všeho, pro oba cíle',
         'no change of crops or land use, full': 'Bez změny plodin a území, plně', 'no change of crops or land use, half': 'Bez změny plodin a území, napůl',
         '25 mil. m³ of retention where it works best': 'Nejlepších 25 mil. m³ retence'}
W_, H_ = 1060, 620
ax = Axis(-60, 210, -30, 105, 80, W_ - 20, H_ - 50, 10)
g = ''
for t in (-25, 0, 25, 50, 75, 100):
    g += f'<line x1="{ax.X0}" x2="{ax.X1}" y1="{ax.Y(t):.1f}" y2="{ax.Y(t):.1f}" stroke="{INK if t == 0 else RULE}" stroke-width="{1.5 if t == 0 else 1}"/>'
for t in (-50, 0, 50, 100, 150, 200):
    g += f'<line y1="{ax.Y1}" y2="{ax.Y0}" x1="{ax.X(t):.1f}" x2="{ax.X(t):.1f}" stroke="{INK if t == 0 else RULE}" stroke-width="{1.5 if t == 0 else 1}"/>'
g += f'<rect x="{ax.X(100):.1f}" y="{ax.Y1}" width="{ax.X(210) - ax.X(100):.1f}" height="{ax.Y(100) - ax.Y1:.1f}" fill="{BLUE}" fill-opacity="0.08"/>'
g += f'<line x1="{ax.X(100):.1f}" x2="{ax.X(100):.1f}" y1="{ax.Y1}" y2="{ax.Y0}" stroke="{INK}" stroke-width="2" stroke-dasharray="6 5"/>'
g += f'<line x1="{ax.X0}" x2="{ax.X1}" y1="{ax.Y(100):.1f}" y2="{ax.Y(100):.1f}" stroke="{INK}" stroke-width="2" stroke-dasharray="6 5"/>'
for r in lr.itertuples():
    col = '#9FB2BD' if str(r.round) == '0' else BLUE
    g += f'<circle cx="{ax.X(r.goal1_pct):.1f}" cy="{ax.Y(min(r.goal2_pct, 104)):.1f}" r="7" fill="{col}" fill-opacity="0.85" stroke="{PAPER}" stroke-width="1.5"/>'
for i, r in enumerate(lc.itertuples()):
    g += f'<circle cx="{ax.X(r.goal1_pct):.1f}" cy="{ax.Y(r.goal2_pct):.1f}" r="15" fill="{ORANGE}" stroke="{PAPER}" stroke-width="3"/>'
x0_, y0_ = 128, 300
body = header('Oba cíle najednou', 'Každý běh modelu, hodnocený na obou cílech')
body += svg(x0_, y0_, W_, H_, g, 'Vyrovnaný podíl deficitu zadržené vody a deficitu malých toků v každém běhu modelu')
for i, r in enumerate(lc.itertuples()):
    body += f'<p style="position:absolute;left:{x0_ + ax.X(r.goal1_pct) - 15:.0f}px;top:{y0_ + ax.Y(r.goal2_pct) - 17:.0f}px;width:30px;font-size:24px;font-weight:600;color:{PAPER};text-align:center;line-height:34px">{i + 1}</p>\n'
for t in (-25, 0, 25, 50, 75, 100):
    body += lab(x0_ + ax.X0 - 10, y0_ + ax.Y(t), f'{t} %'.replace('-', '−'), align='right', w=90)
for t in (-50, 0, 50, 100, 150, 200):
    body += lab(x0_ + ax.X(t), y0_ + H_ - 22, f'{t} %'.replace('-', '−'), align='center', w=100)
body += lab(x0_ + ax.X0, y0_ + H_ + 12, 'Zadržená voda: vyrovnáno z deficitu 1 →', w=600)
body += lab(x0_ + ax.X0 - 60, y0_ - 16, 'Malé toky: vyrovnáno z deficitu 2', w=520)
body += '<div style="position:absolute;left:1240px;top:300px;width:552px;display:flex;flex-direction:column;gap:14px">\n'
body += '<div style="display:flex;flex-direction:row;gap:28px;margin-bottom:10px">'
for col, n in (('#9FB2BD', 'Navržený vzorek'), (BLUE, 'Optimalizátor')):
    body += f'<div style="display:flex;flex-direction:row;align-items:center;gap:10px"><div style="width:20px;height:20px;border-radius:10px;background:{col}"></div><p class="lab">{n}</p></div>'
body += '</div>\n'
for i, r in enumerate(lc.itertuples()):
    body += (f'<div style="display:flex;flex-direction:row;align-items:center;gap:14px"><p style="width:40px;height:40px;border-radius:20px;background:{ORANGE};color:{PAPER};'
             f'font-size:24px;font-weight:600;text-align:center;line-height:40px">{i + 1}</p><p class="sm" style="color:{INK}">{names[r.portfolio]}</p></div>\n')
body += '<p class="sm" style="margin-top:20px">Oba cíle jsou splněny v pravém horním rohu. Žádný běh tam nedosáhl.</p>\n</div>\n'
section('front', body, notes=(
    "Každý bod je jeden běh modelu, umístěný podle toho, kolik z každého deficitu vyrovná. Šedé jsou navržený vzorek; modré jsou "
    "nastavení navržená optimalizátorem, která lemují vnější okraj. Očíslované body jsou pojmenované varianty. Zadrženou vodu lze s péčí o půdu "
    f"a rybníky dostat i nad deficit (varianta 2), ale malé toky se pak zastaví na {lc.goal2_pct[1]:.0f} %. Oběma cílům se blíží jen varianta 1."))

# ====================================================================== 18 ambition
lp = pd.read_csv(T + 'levers_portfolios.csv').set_index('search')
amb = [0, 0.25, 0.5, 0.75, 1.0]
g2 = [0] + [lp.loc[f'ambition {a:g}: fewest dry days', 'goal2_pct'] for a in amb[1:]]
g1 = [0] + [lp.loc[f'ambition {a:g}: fewest dry days', 'goal1_pct'] for a in amb[1:]]
W_, H_ = 1100, 600
ax = Axis(0, 1, 0, 105, 80, W_ - 40, H_ - 50, 10)
g = ''
for t in (0, 25, 50, 75, 100):
    g += f'<line x1="{ax.X0}" x2="{ax.X1}" y1="{ax.Y(t):.1f}" y2="{ax.Y(t):.1f}" stroke="{INK if t in (0, 100) else RULE}" stroke-width="{1.5 if t in (0, 100) else 1}" {"stroke-dasharray=&quot;6 5&quot;" if t == 100 else ""}/>'.replace('&quot;', '"')
for vals, col in ((g1, '#8FA3AE'), (g2, BLUE)):
    g += f'<path d="{path(amb, vals, ax)}" fill="none" stroke="{col}" stroke-width="6" stroke-linejoin="round"/>'
    for a_, v_ in zip(amb, vals):
        g += f'<circle cx="{ax.X(a_):.1f}" cy="{ax.Y(v_):.1f}" r="10" fill="{col}" stroke="{PAPER}" stroke-width="3"/>'
x0_, y0_ = 128, 300
body = header('Ambice', 'Každá další čtvrtina ambice přinese o něco méně')
body += svg(x0_, y0_, W_, H_, g, 'Vyrovnaný podíl každého deficitu podle toho, jak daleko se páky smějí posunout k maximu')
for t in (0, 25, 50, 75, 100):
    body += lab(x0_ + ax.X0 - 10, y0_ + ax.Y(t), f'{t} %', align='right', w=90)
for a_ in amb:
    body += lab(x0_ + ax.X(a_), y0_ + H_ - 22, f'{a_ * 100:.0f} %', align='center', w=90)
body += lab(x0_ + ax.X0, y0_ + H_ + 12, 'Jak daleko se každá páka posune k technickému maximu →', w=820)
for a_, v_ in zip(amb[1:], g2[1:]):
    if a_ == 1:
        body += lab(x0_ + ax.X(a_) + 20, y0_ + ax.Y(v_), f'{v_:.0f} %', w=80, style=f'color:{BLUE};font-weight:600')
    else:
        body += lab(x0_ + ax.X(a_), y0_ + ax.Y(v_) - 32, f'{v_:.0f} %', align='center', w=90, style=f'color:{BLUE};font-weight:600')
body += lab(x0_ + ax.X(1) + 20, y0_ + ax.Y(g1[-1]), f'{g1[-1]:.0f} %', w=80, style=f'color:{MUTED};font-weight:600')
body += f'''<div style="position:absolute;left:1300px;top:320px;width:492px;display:flex;flex-direction:column;gap:28px">
<div style="display:flex;flex-direction:row;align-items:center;gap:12px"><div style="width:36px;height:6px;background:{BLUE}"></div><p class="sm" style="color:{INK}">Malé toky, deficit 2</p></div>
<div style="display:flex;flex-direction:row;align-items:center;gap:12px"><div style="width:36px;height:6px;background:#8FA3AE"></div><p class="sm" style="color:{INK}">Zadržená voda, deficit 1</p></div>
<p>První čtvrtina vyrovná {g2[1]:.0f} % deficitu malých toků. Každá další přidá {g2[2] - g2[1]:.0f}, {g2[3] - g2[2]:.0f} a {g2[4] - g2[3]:.0f} procentních bodů.</p>
<p class="sm">Nejlepší nastavení pro malé toky na každé úrovni, spočtené modelem.</p>
</div>'''
section('ambition', body, notes=(
    "Úroveň ambice omezuje, jak daleko se smí každá páka posunout od dneška ke konci svého rozsahu: čtvrtina, polovina, tři čtvrtiny, celá. "
    "Na každé úrovni optimalizátor najde nejlepší nastavení pro malé toky a model ho spočte. První čtvrtina přinese nejvíc; "
    "potom je křivka skoro přímá, takže neexistuje bod, kde by se úsilí přestalo vyplácet."))

# ====================================================================== 19 portfolios
fu = pd.read_csv(T + 'levers_chosen_future.csv')
fu['portfolio'] = fu.portfolio.str.replace('m3', 'm³')
fu = fu.set_index('portfolio')
body = header('Varianty', 'Varianty opatření, jak je spočetl model')
body += '<div class="rise" style="--i:1;margin-top:36px"><table style="width:1664px;font-size:26px">\n'
body += '<tr><th style="width:600px">Varianta</th><th style="width:230px">Zadržená voda</th><th style="width:200px">Malé toky</th><th style="width:230px">Dny bez průtoku</th><th>Malý průtok na výstupu</th></tr>\n'
body += f'<tr><td>Dnešní stav</td><td>0 %</td><td>0 %</td><td>{TOD.days_without_groundwater_flow:.0f}</td><td>0 %</td></tr>\n'
for i, r in enumerate(lc.itertuples()):
    hl = f' style="background:#E3EEF6"' if i == 0 else ''
    body += (f'<tr{hl}><td>{i + 1} · {names[r.portfolio]}</td><td>{r.goal1_pct:.0f} %</td><td><b>{r.goal2_pct:.0f} %</b></td>'
             f'<td>{r.days_without_groundwater_flow:.0f}</td><td>{sg(r.q355_outlet_pct)} %</td></tr>\n')
body += f'<tr><td>1961–1990</td><td>100 %</td><td>100 %</td><td>{R61.days_without_groundwater_flow:.0f}</td><td></td></tr>\n'
body += '</table></div>\n'
section('portfolios', body, notes=(
    "Podíly jsou z každého deficitu proti 1961–1990, pozorované klima 2011–2025. ‚Polovina všeho‘ posune každou páku do poloviny cesty ke konci "
    f"rozsahu. Získají i velké řeky: malý průtok na výstupu povodí vzroste s plným programem pro malé toky o {lc.q355_outlet_pct[0]:.0f} %, protože se méně vody "
    "vypaří. Zvýrazněna je varianta 1, nejbližší oběma cílům. První verze prezentace ukazovala vyšší čísla, například 94 % obou deficitů u "
    "varianty 1: zadržená voda se tehdy vsakovala bez ohledu na to, jak rychle ji hornina přijme. Opraveno 23. prosince 2026."),
    source='Běhy modelu, pozorované klima 2011–2025. Podíly z každého deficitu proti 1961–1990. Malý průtok: Q355 na výstupu povodí.')

# ====================================================================== 20 on the ground
f1 = lc.iloc[0]
cards = [(th(f1.forest_converted_km2), 'km²', 'jehličnatých porostů převedených na listnaté či smíšené: 63 % lesa, během desetiletí'),
         (th(f1.retention_mil_m3), 'mil. m³', f'malé retence: asi {th(f1.retention_mil_m3 / 0.5)} km² nádrží a mokrých niv při hloubce půl metru'),
         (th(f1.sealed_soaked_km2), 'km²', 'střech, silnic a dvorů odvodněných do země místo do kanalizace'),
         (th(f1.drains_closed_km2), 'km²', 'odvodněných polí s uzavřenými drenážemi'),
         (f'{100 * f1.spring:.0f} %', 'orné půdy', f's jarními obilovinami ({th(f1.spring_cereals_km2)} km²), víceleté pícniny sníženy na {100 * f1.fodder:.0f} %'),
         (th(f1.arable_to_forest_km2), 'km²', 'orné půdy převedené na les (20 %)')]
body = header('V terénu', 'Co varianta 1 znamená v terénu')
body += '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:28px;margin-top:44px">\n'
for i, (a, u, b) in enumerate(cards):
    body += (f'<div class="card rise" style="--i:{i + 1};gap:10px"><div style="display:flex;flex-direction:row;align-items:baseline;gap:14px">'
             f'<p class="num" style="font-size:72px">{a}</p><p style="font-size:32px;font-weight:600;color:{MUTED}">{u}</p></div><p class="sm">{b}</p></div>\n')
body += '</div>\n'
body += f'<p class="sm" style="margin-top:32px">Model nepočítá s náklady: „nejlepší“ znamená největší účinek, ne nejlepší poměr ceny a užitku.</p>\n'
section('ground', body, notes=(
    "Tohle znamená ‚vše pro malé toky‘ v praxi. Rozsah je samo zjištění. Přeměna lesa je otázkou desetiletí a "
    "po kůrovcových těžbách už probíhá. Objem retence je proti nádržím malý, ale rozložený do stovek čtverečních "
    "kilometrů malých prvků. Páky plodin jdou proti ochraně půdy; varianty bez změny plodin ukazují, co zbude bez nich."))

# ====================================================================== 21 future
rows_ = [("today's system", 'Dnešní stav')] + [(p_, f'{i + 1} · {names[p_]}') for i, p_ in enumerate(lc.portfolio)]
x0_, x1_ = 760, 1560
lo, hi = 30, 190
X = lambda v: x0_ + (v - lo) / (hi - lo) * (x1_ - x0_)
y0_, rh = 360, 64
body = header('Budoucí klima', 'Při šesti klimatických modelech přínosy trvají')
body += lab(x0_, 304, 'Dní v roce bez průtoku z podzemní vody, 2041–2070', w=840, style=f'font-weight:600;color:{INK}')
for v_, n_, col in ((R61.days_without_groundwater_flow, '1961–1990', BLUE), (TOD.days_without_groundwater_flow, 'dnes', ORANGE)):
    body += f'<div style="position:absolute;left:{X(v_) - 1:.0f}px;top:{y0_ - 14}px;width:3px;height:{len(rows_) * rh + 4}px;background:{col}"></div>\n'
    body += lab(X(v_) + (-10 if n_ == '1961–1990' else 10), y0_ + len(rows_) * rh + 22, f'{n_}: {v_:.0f}', align='right' if n_ == '1961–1990' else 'left', w=220, color=col, style='font-weight:600')
for i, (k_, n_) in enumerate(rows_):
    r = fu.loc[k_]
    yy = y0_ + i * rh
    body += lab(128, yy + 18, n_, w=600, style=f'color:{INK}{";font-weight:600" if i == 0 else ""}')
    body += f'<div style="position:absolute;left:{X(r.days_min):.0f}px;top:{yy + 12:.0f}px;width:{X(r.days_max) - X(r.days_min):.0f}px;height:12px;border-radius:6px;background:{"#C9D2D6" if i == 0 else BLUE_L}"></div>\n'
    body += f'<x-shape kind="ellipse" style="position:absolute;left:{X(r.days_median) - 12:.0f}px;top:{yy + 6:.0f}px;width:24px;height:24px;background:{INK if i == 0 else DEEP};border:3px solid {PAPER}"></x-shape>\n'
    txt = f'{r.days_median:.0f}' if i == 0 else f'{r.days_median:.0f} ({sg(r.d_days_median)})'
    body += lab(1600, yy + 18, txt, w=192, style=f'color:{INK};font-weight:600')
for t in (50, 100, 150):
    body += lab(X(t), y0_ - 22, str(t), align='center', w=60)
section('future', body, notes=(
    "Tytéž varianty spočtené od roku 2031 pod šesti běhy klimatických modelů, vybranými tak, aby pokryly celý soubor, hodnoceno 2041–2070. Bod: medián šesti; "
    f"pruh: od nejnižšího po nejvyšší. V závorce: změna proti dnešnímu stavu ve stejném klimatu. Plný program vrátí podle běhu {abs(fu.d_days_max.iloc[1]):.0f} až {abs(fu.d_days_min.iloc[1]):.0f} dní. "
    "Na tom, jaké klima přijde, záleží víc než na programu: nejvlhčí běh je hluboko pod 1961–1990 i bez opatření, nejsušší "
    "zůstává vysoko nad ním i se všemi."),
    source='Šest běhů CMIP6 pokrývajících soubor (SSP2-4.5 a SSP5-8.5); opatření od roku 2031. V závorce: změna proti dnešnímu stavu.')

# ====================================================================== 22 robustness
asu = pd.read_csv(T + 'levers_chosen_assumptions.csv')
asu['portfolio'] = asu.portfolio.str.replace('m3', 'm³')
x0_, x1_ = 760, 1560
X = lambda v: x0_ + v / 100 * (x1_ - x0_)
y0_, rh = 380, 66
body = header('Robustnost', 'Jak moc výsledek závisí na předpokladech o retenci')
body += lab(x0_, 312, 'Vyrovnaný podíl deficitu malých toků', w=840, style=f'font-weight:600;color:{INK}')
body += lab(x0_, 346, 'Rozpětí: zachycena čtvrtina až tři čtvrtiny přívalového odtoku, vsakování 3 až 30 dní', w=840)
for t in (0, 25, 50, 75, 100):
    body += f'<div style="position:absolute;left:{X(t):.0f}px;top:{y0_ - 6}px;width:1px;height:{len(lc) * rh}px;background:{RULE}"></div>\n'
    body += lab(X(t), y0_ + len(lc) * rh + 16, f'{t} %', align='center', w=80)
for i, p_ in enumerate(lc.portfolio):
    a = asu[asu.portfolio == p_]
    base_ = a[(a.ret_catch == 0.5) & (a.days_to_soak == 10)].goal2_pct.iloc[0]
    yy = y0_ + i * rh
    body += lab(128, yy + 18, f'{i + 1} · {names[p_]}', w=600, style=f'color:{INK}')
    body += f'<div style="position:absolute;left:{X(a.goal2_pct.min()):.0f}px;top:{yy + 12:.0f}px;width:{X(a.goal2_pct.max()) - X(a.goal2_pct.min()):.0f}px;height:12px;border-radius:6px;background:{BLUE_L}"></div>\n'
    body += f'<x-shape kind="ellipse" style="position:absolute;left:{X(base_) - 12:.0f}px;top:{yy + 6:.0f}px;width:24px;height:24px;background:{DEEP};border:3px solid {PAPER}"></x-shape>\n'
    body += lab(1600, yy + 18, f'{a.goal2_pct.min():.0f}–{a.goal2_pct.max():.0f} %', w=192, style=f'color:{INK};font-weight:600')
rg = lambda i: (lambda g: (g.min(), g.max()))(asu[asu.portfolio == lc.portfolio[i]].goal2_pct)
section('robust', body, notes=(
    "Bod je výsledek s předpokládanými hodnotami: zachycena polovina rychlého odtoku, vsakování deset dní. Pruh pokrývá čtyři další případy. "
    f"Plný program zůstává mezi {rg(0)[0]:.0f} a {rg(0)[1]:.0f} %. Nejlepších 25 mil. m³ retence dá {rg(6)[0]:.0f} až {rg(6)[1]:.0f} %. "
    "Páka lesa stojí na jednom čísle: listnaté porosty vypaří o 12 % méně než jehličnaté. O tom se vedou spory. Plán na dalších snímcích byl spočten s 0, 8 a 15 %."),
    source='Běhy modelu, pozorované klima 2011–2025. Bod: předpokládané hodnoty (zachycena polovina rychlého odtoku, vsakování deset dní).')

# ====================================================================== the plan: back to 1961-1970
fp = pd.read_csv(T + 'feasible_programmes.csv').set_index('programme')
fa_ = pd.read_csv(T + 'feasible_attribution.csv').set_index('case')
fc = pd.read_csv(T + 'feasible_catchments.csv')
ff_ = pd.read_csv(T + 'feasible_future.csv')
P306, CORE = fc[fc.least_effort_pct <= 50], fc[fc.core]
wm = lambda d, k: float((d[k] * d.km).sum() / d.km.sum())               # mean over stream length
D60 = fa_.loc['historical run 1961-1970', 'small_stream_dry_days']

# ---------------------------------------------------------------------- 23 cause
cs_ = [("today's land, climate 2011-2025", 'Dnes', ORANGE), ("today's land, rain of 1961-1970", 'Srážky 60. let', '#8FA3AE'),
       ("today's land, evaporative demand and temperature of 1961-1970", 'Potenciální výpar 60. let', '#8FA3AE'),
       ("today's land, both", 'Obojí', BLUE), ('historical run 1961-1970', '60. léta, jak byla, i s tehdejší krajinou', DEEP)]
body = header('Zpět k 60. letům', 'Dnešní krajina v klimatu 60. let')
x0_, x1_, y0_, rh = 740, 1290, 372, 92
X = lambda v: x0_ + v / 125 * (x1_ - x0_)
body += lab(x0_, 304, 'Dny v roce bez průtoku z podzemní vody', w=620, style=f'font-weight:600;color:{INK}')
body += lab(1500, 304, 'Doplňování', align='right', w=200, style=f'font-weight:600;color:{INK}')
body += lab(1792, 304, 'Podzemní voda', align='right', w=240, style=f'font-weight:600;color:{INK}')
body += lab(1500, 336, 'mm za rok', align='right', w=160)
body += lab(1792, 336, 'mil. m³', align='right', w=220)
for i, (k_, n_, col) in enumerate(cs_):
    r = fa_.loc[k_]
    yy = y0_ + i * rh + (24 if i == 4 else 0)
    body += lab(128, yy + 26, n_, w=600, style=f'color:{INK}{";font-weight:600" if i in (0, 4) else ""}')
    body += f'<div class="rise" style="--i:{i + 1};position:absolute;left:{x0_}px;top:{yy}px;width:{X(r.small_stream_dry_days) - x0_:.0f}px;height:52px;background:{col};border-radius:0 6px 6px 0"></div>\n'
    body += lab(X(r.small_stream_dry_days) + 12, yy + 26, f'{int(r.small_stream_dry_days + 0.5)}', w=80, style=f'color:{INK};font-weight:600')
    body += lab(1500, yy + 26, th(r.recharge_mm), align='right', w=160, style=f'color:{INK}')
    body += lab(1792, yy + 26, th(r.groundwater_mil_m3), align='right', w=220, style=f'color:{INK}')
body += f'<div style="position:absolute;left:{x0_ - 1}px;top:{y0_ - 10}px;width:2px;height:{5 * rh + 6}px;background:{INK}"></div>\n'
body += '<p style="position:absolute;left:128px;top:862px;width:1664px">Napravit staré škody v krajině nestačí: je třeba vyrovnat účinek suššího klimatu.</p>\n'
section('cause', body, notes=(
    "Dnešní krajina a užívání vody byly spuštěny v klimatu let 1961–1970, vždy s jednou jeho částí. Se srážkami i potenciálním výparem 60. let "
    "jsou malé toky v dnešní krajině suché 72 dní v roce, prakticky stejně jako v samotných 60. letech. V modelu tedy téměř celá ztráta pochází z klimatu. "
    "Model neobsahuje utužení půd ani napřímená koryta pramenných toků, takže jejich podíl může chybět. "
    "Cíl této části je přísnější než předtím: léta 1961–1970, prvních deset let záznamů, místo let 1961–1990."),
    source='Model. Řádky 2 až 4: dnešní krajina a užívání vody s počasím let 1961–1970. Cílem jsou zde léta 1961–1970, přísněji než 1961–1990.')

# ---------------------------------------------------------------------- 24 concentrate
mw3, mh3 = 960, 960 / 1.4565
body = header('Zpět k 60. letům', 'Opatření ve 306 povodích vrátí víc než opatření všude')
body += (f'<img class="fadein" src="{IMG_PLAN}" alt="Mapa povodí: dílčí povodí, kde lze malé toky vrátit na úroveň let 1961–1970, odstín podle potřebného rozsahu opatření. Nejtmavší leží na východě u slovenské hranice." '
         f'style="position:absolute;left:104px;top:276px;width:{mw3}px;height:{mh3:.0f}px;object-fit:contain;--i:1">\n')
leg = [('#123B5E', f'Poloviční rozsah, jádro ({len(CORE)})'), ('#3F86C0', f'Poloviční rozsah, další ({len(P306) - len(CORE)})'),
       ('#86B5DA', f'Víc než polovina ({int(fc.least_effort_pct.isin([75, 100]).sum())})'), ('#DCD6CA', f'Mimo dosah ({th(fc.least_effort_pct.isna().sum())})')]
body += f'<div style="position:absolute;left:128px;top:290px;width:400px;display:flex;flex-direction:column;gap:10px">\n'
for c_, t_ in leg:
    body += f'<div style="display:flex;flex-direction:row;align-items:center;gap:12px"><div style="width:26px;height:26px;border-radius:6px;background:{c_}"></div><p class="lab" style="color:{INK}">{t_}</p></div>\n'
body += '</div>\n'
rows3 = [('Proveditelný program, všude', '25\u00a0379 km²', fp.loc['feasible_central'], '#8FA3AE'), ('Poloviční rozsah, 306 povodí', '2\u00a0715 km²', fp.loc['maximum50_central'], BLUE)]
xx, ww = 1130, 480
body += lab(xx, 304, 'Malé toky zpět na úrovni 60. let, km', w=660, style=f'font-weight:600;color:{INK}')
for i, (n_, a_, r, col) in enumerate(rows3):
    yy = 340 + i * 118
    body += lab(xx, yy + 14, f'{n_} · {a_}', w=660, style=f'color:{INK}')
    body += f'<div class="rise" style="--i:{i + 2};position:absolute;left:{xx}px;top:{yy + 36}px;width:{r.small_streams_back_km / 3000 * ww:.0f}px;height:44px;background:{col};border-radius:0 6px 6px 0"></div>\n'
    body += lab(xx + r.small_streams_back_km / 3000 * ww + 12, yy + 58, th(r.small_streams_back_km), w=120, style=f'color:{INK};font-weight:600')
body += f'<table style="position:absolute;left:{xx}px;top:596px;width:662px;font-size:26px">\n<tr><th style="width:300px">Podíl plného rozsahu</th><th>Povodí</th><th>Toky, km</th></tr>\n'
for n_, k_ in (('Čtvrtina', 'maximum25_central'), ('Polovina', 'maximum50_central'), ('Tři čtvrtiny', 'maximum75_central'), ('Plný rozsah', 'maximum_central')):
    r = fp.loc[k_]
    hl = ' style="background:#E3EEF6"' if k_ == 'maximum50_central' else ''
    body += f'<tr{hl}><td>{n_}</td><td>{th(r.catchments_back)}</td><td>{th(r.small_streams_back_km)}</td></tr>\n'
body += '</table>\n'
section('concentrate', body, notes=(
    "Vráceno znamená, že zmizí 90 % suchých dní, které od let 1961–1970 přibyly. Z 2478 dílčích povodí s malými toky má 2128 deficit přes pět dní. "
    f"Proveditelný program rozložený po celém povodí vyrovná {fp.loc['feasible_central'].stream_gap_closed_pct:.0f} % deficitu ({fp.loc['feasible_low'].stream_gap_closed_pct:.0f} až {fp.loc['feasible_high'].stream_gap_closed_pct:.0f} % podle toho, jak silně opatření působí) "
    f"a ani technické maximum nevyrovná víc než {fp.loc['maximum_central'].stream_gap_closed_pct:.0f} %. Celé povodí tedy proveditelnými prostředky vrátit nejde. Část ano. "
    "Těch 306 je ta snazší část: od 60. let ztratila 24 dní, povodí jako celek 47. Střed, Vysočina a jihozápad ztratily nejvíc a zůstávají mimo dosah."),
    source='Model, klima 2011–2025. Plný rozsah: každé opatření na technickém maximu. V závorce počet dílčích povodí.')

# ---------------------------------------------------------------------- 25 plan
gw = lambda d, k: float((d[k] * d.area).sum() / 1000)
body = header('Zpět k 60. letům', 'Plán: poloviční rozsah ve 306 povodích')
body += '<div style="display:flex;flex-direction:row;gap:24px;margin-top:30px">\n'
for i, (t_, now, plan_, then) in enumerate((('Suché dny v roce', wm(P306, 'today'), wm(P306, 'days_at_half'), wm(P306, 'ref')),
                                             ('Podzemní voda, mil. m³', gw(P306, 'groundwater_today_mm'), gw(P306, 'groundwater_at_half_mm'), gw(P306, 'groundwater_1960s_mm')))):
    body += (f'<div class="card rise" style="--i:{i + 1};flex:1;flex-direction:row;align-items:center;gap:40px;padding:16px 36px"><p class="tag" style="width:220px">{t_}</p>'
             f'<div style="display:flex;flex-direction:row;align-items:baseline;gap:20px"><p class="num" style="font-size:72px;color:{MUTED}">{now:.0f}</p><p style="font-size:48px;color:{MUTED}">→</p>'
             f'<p class="num b" style="font-size:72px">{plan_:.0f}</p><p class="sm" style="white-space:nowrap">60. léta: {then:.0f}</p></div></div>\n')
body += '</div>\n'
work = [('8 mil. m³', 'malé retence: 16 km² tůní a mokrých niv, asi 5,4 miliardy Kč'), ('440 km²', 'jehličnatých porostů obnovených jako listnaté nebo smíšené'),
        ('700 km²', 'lesa rozvolněného opakovanými probírkami'), ('O čtvrtinu', 'méně odebrané podzemní vody'),
        ('40 %', 'zpevněných ploch odvodněno do půdy; polovina drenáží uzavřena'), ('280 km²', 'polí s posklizňovými zbytky na povrchu')]
body += '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:22px;margin-top:22px">\n'
for i, (a, b) in enumerate(work):
    body += f'<div class="card rise" style="--i:{i + 3};gap:6px;padding:18px 32px"><p class="num" style="font-size:52px">{a}</p><p class="sm">{b}</p></div>\n'
body += '</div>\n'
body += (f'<div class="rise" style="--i:9;margin-top:22px;display:flex;flex-direction:row;gap:28px;align-items:center;background:#E3EEF6;border-radius:16px;padding:14px 36px">'
         f'<h3 style="width:420px">Začít jádrem: {len(CORE)} povodí</h3><p class="sm" style="flex:1;color:{INK}">{th(CORE.area.sum())} km², {th(CORE.km.sum())} km malých toků, 77 ze {len(CORE)} ve flyši: '
         f'Rožnovská a Vsetínská Bečva, Senice, Bystřička, Vlára. Retence 2,9 mil. m³, asi 1,9 miliardy Kč.</p></div>\n')
section('plan', body, notes=(
    "Poloviční rozsah znamená, že každé opatření jde do poloviny svého technického maxima. Výsledek nesou retence a menší odběry: samy v plném rozsahu vyrovnají 78 % a 74 % deficitu těchto "
    "povodí, přeměna jehličnanů 24 %, probírky 23 %, zpevněné plochy 16 %, posklizňové zbytky 10 %. Bez úspory odběrů se vrátí 217 povodí místo 306. "
    "Povodí jádra se při polovičním rozsahu vrátí, i když každé opatření působí na slabém konci rozpětí, a také tehdy, když se odběry vůbec nesníží. "
    "Oceněna je jen retence, cenou ministerstva z roku 2024: 330 Kč za metr čtvereční bez DPH. 14 % plochy všech 306 povodí leží v Rakousku a na Slovensku, u jádra 22 %. "
    "Ve flyši patří retence do niv: svahy se po zavodnění sesouvají a model to neví. Každé povodí je třeba před stavbou prověřit v terénu."),
    source='Model, klima 2011–2025, průměry za 306 povodí. Oceněna je jen retence (330 Kč/m², bez DPH).')

# ---------------------------------------------------------------------- 26 lasting
g_ = ff_.groupby('programme')
fq = pd.DataFrame(dict(med=g_.priority_dry_days.median(), lo=g_.priority_dry_days.min(), hi=g_.priority_dry_days.max()))
ks = (100 * ff_.priority_km_at_1960s / ff_.priority_km).groupby(ff_.programme).agg(['median', 'min', 'max'])
x0_, x1_ = 560, 1280
X = lambda v: x0_ + (v - 20) / (170 - 20) * (x1_ - x0_)
y0_, rh = 420, 130
body = header('Zpět k 60. letům', 'V polovině století už poloviční rozsah nestačí')
body += lab(x0_, 304, 'Dny bez průtoku z podzemní vody, 306 povodí, 2041–2070', w=760, style=f'font-weight:600;color:{INK}')
body += lab(1792, 304, 'Toky na úrovni 60. let', align='right', w=400, style=f'font-weight:600;color:{INK}')
for v_, n_, col, al in ((wm(P306, 'ref'), '60. léta', BLUE, 'right'), (wm(P306, 'today'), 'dnes', ORANGE, 'left')):
    body += f'<div style="position:absolute;left:{X(v_) - 1:.0f}px;top:{y0_ - 40}px;width:3px;height:{3 * rh}px;background:{col}"></div>\n'
    body += lab(X(v_) + (-10 if al == 'right' else 10), y0_ + 3 * rh - 24, f'{n_}: {v_:.0f}', align=al, w=160, color=col, style='font-weight:600')
for t in (50, 100, 150):
    body += lab(X(t), y0_ - 66, str(t), align='center', w=60)
for i, (k_, n_, col, cl) in enumerate((('today', 'Bez opatření', INK, '#C9D2D6'), ('maximum50_central', 'Poloviční rozsah', DEEP, BLUE_L), ('maximum_central', 'Plný rozsah', DEEP, BLUE_L))):
    r, s_ = fq.loc[k_], ks.loc[k_]
    yy = y0_ + i * rh
    body += lab(128, yy + 18, n_, w=400, style=f'color:{INK};font-weight:600;font-size:32px')
    body += f'<div style="position:absolute;left:{X(r.lo):.0f}px;top:{yy + 10}px;width:{X(r.hi) - X(r.lo):.0f}px;height:16px;border-radius:8px;background:{cl}"></div>\n'
    body += f'<x-shape kind="ellipse" style="position:absolute;left:{X(r.med) - 15:.0f}px;top:{yy + 3}px;width:30px;height:30px;background:{col};border:3px solid {PAPER}"></x-shape>\n'
    body += lab(X(r.med), yy - 16, f'{r.med:.0f}', align='center', w=70, style=f'color:{INK};font-weight:600')
    body += lab(1560, yy + 18, f'{s_["median"]:.0f} %', align='right', w=140, style=f'color:{INK};font-weight:600;font-size:32px')
    body += lab(1792, yy + 18, f'{s_["min"]:.0f} až {s_["max"]:.0f} %', align='right', w=200)
body += '<p style="position:absolute;left:128px;top:852px;width:1664px">Poloviční rozsah stačí pro dnešní klima, potom je třeba víc. Retenci lze přidat a odběry snížit kdykoli; přeměna všech jehličnanů musí počkat, až porosty dorostou, zhruba do roku 2065.</p>\n'
section('lasting', body, notes=(
    "Šest běhů klimatických modelů pokrývajících celý soubor, hodnoceno za roky 2041–2070. Bod: medián; pruh: nejnižší až nejvyšší. Vpravo podíl délky toků ve 306 povodích, který je zpět na úrovni let 1961–1970. "
    "Rozptyl mezi klimatickými modely je větší než účinek programu, takže plán je třeba průběžně upravovat podle toho, jaké klima přijde. V lesích drobných vlastníků je 57 % plochy jehličnanů starších 60 let."),
    source='Šest běhů CMIP6 pokrývajících soubor (SSP2-4.5 a SSP5-8.5). Medián a rozpětí.')

# ====================================================================== 27 first
firsts = [('1', 'Vybudovat malou retenci ve 108 povodích jádra', '2,9 mil. m³ v nivách, asi 1,9 miliardy Kč. Každé povodí nejdřív prověřit v terénu.'),
          ('2', 'Snížit odběry podzemní vody ve 306 povodích', 'Vedle retence tam nejsilnější opatření. Plán počítá se snížením o čtvrtinu.'),
          ('3', 'Jehličnaté porosty po těžbě obnovovat jako listnaté nebo smíšené', f'Největší páka pro celé povodí: v plném rozsahu {efi.loc["forest_mix"].goal2_pct:.0f} % deficitu malých toků proti 1961–1990 a +{efi.loc["forest_mix"].d_store_mil_m3:.0f} mil. m³ vody. Trvá desetiletí.'),
          ('4', 'Odvodnit zpevněné plochy do země, uzavřít drenáže', f'149 km² střech, silnic a dvorů vyrovná {efi.loc["unseal"].goal2_pct:.0f} % tohoto deficitu, 1{NB}806 km² drenáží {efi.loc["drains"].goal2_pct:.0f} %.')]
body = header('Co udělat nejdřív', 'Co udělat nejdřív')
body += '<div style="display:flex;flex-direction:column;gap:18px;margin-top:40px">\n'
for i, (n_, a, b) in enumerate(firsts):
    body += (f'<div class="rise" style="--i:{i + 1};display:flex;flex-direction:row;align-items:center;gap:32px;background:#FBFAF6;border:2px solid {RULE};border-radius:16px;padding:22px 32px">'
             f'<p class="num b" style="font-size:72px;width:60px">{n_}</p><div style="display:flex;flex-direction:column;gap:4px;flex:1"><h3>{a}</h3><p class="sm">{b}</p></div></div>\n')
body += '</div>\n'
body += (f'<div class="rise" style="--i:5;margin-top:28px;display:flex;flex-direction:row;gap:24px;align-items:flex-start">'
         f'<p class="tag o" style="width:260px">Zvážit opatrně</p>'
         f'<p class="sm" style="flex:1">Péče o půdu a rybníky přidají zadrženou vodu, ale malým tokům uberou dny. Víc jarních obilovin a méně jetele pomáhá vodě, ale škodí ochraně půdy.</p></div>\n')
section('first', body, notes=(
    f"Žádný z těchto kroků nemění plodiny ani využití území. Jehličnany, retence, zpevněné plochy a drenáže v plném rozsahu v celém povodí vyrovnají {lc.goal2_pct[4]:.0f} % deficitu malých toků proti 1961–1990 a {lc.goal1_pct[4]:.0f} % deficitu zadržené vody; "
    f"v polovičním rozsahu {lc.goal2_pct[5]:.0f} % a {lc.goal1_pct[5]:.0f} %. Páky plodin v modelu přidají o něco víc, ale model nevidí erozi, slévání půdy ani lepší vsakování "
    "pod trvalým porostem, takže vyžadují samostatné posouzení."))

# ====================================================================== 28 limits
body = header('Dál', 'Co model zatím neřekne a co přijde dál')
body += f'''<div class="row" style="margin-top:56px;gap:64px;flex:1">
<div class="col rise" style="--i:1;flex:1;gap:22px">
<p class="tag o">Meze</p>
<p>Oceněna je jen retence: optimum je největší účinek, ne nejlepší poměr ceny a užitku.</p>
<p>Účinek listnatého lesa je sporný: testován výpar menší o 0 až 15 %.</p>
<p>Chybí zásoba v korytech a nivách; žádné revitalizované toky ani bobří mokřady.</p>
<p>Suché dny jednotlivého potoka jsou orientační: chybí terénní průzkum vyschlých toků.</p>
</div>
<div class="col rise" style="--i:2;flex:1;gap:22px">
<p class="tag">Další kroky</p>
<p>Prověřit 108 povodí jádra v terénu: sesuvy, studny, místo v nivách.</p>
<p>Ocenit ostatní opatření a hledat nejlepší poměr ceny a užitku.</p>
<p>Doplnit do modelu zásobu v korytech a nivách.</p>
<p>Ověřit počet suchých dní terénním průzkumem malých toků.</p>
</div>
</div>'''
section('limits', body, cls='dark', notes=(
    "Model i všechny tabulky za těmito snímky jsou v repozitáři projektu: voda/model/levers.py a leveropt.py pro páky a "
    "optimalizátor, feasible.py pro plán, docs/REPORT.md oddíl 6 a docs/METHODS.md oddíl 8 pro úplná čísla a předpoklady."))
print('ok part 3b')
