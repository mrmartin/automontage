"""Builds the slide files of the presentation from the project's result tables."""
import sys
sys.path.insert(0, '/home/user/automontage')
import os
import numpy as np
import pandas as pd

ROOT = '/home/user/automontage/'
T = ROOT + 'data/results/tables/'
OUT = '/tmp/claude-0/-home-user-automontage/5431fa9b-52ee-524e-ab37-1ab75af14ff2/scratchpad/deck/project/slides/'
IMG_DARK = '/_blob/3a0e309fe8e5bdca48b1fcac03d6d0f4'
IMG_LIGHT = '/_blob/3bf790f30789404c14a298f5c6fb245c'
IMG_ROCK = '/_blob/9c640d182804e803b84439e16b9bde5b'
IMG_PLAN = '/_blob/83b7cbc46abdecfc2928476dcedd7f05'
INK, PAPER, BODY, MUTED, RULE = '#0E2433', '#F4F2EC', '#3D4C59', '#62707B', '#C9D2D6'
BLUE, BLUE_L, ORANGE, ORANGE_L, DEEP = '#2B6FA6', '#8CC0E4', '#C8641E', '#F0A765', '#1D4F78'
MM = 25.379   # mil. m3 per mm over the basin


def th(v, d=0):
    return f"{v:,.{d}f}"


def sg(v, d=0):
    r = round(float(v), d)
    if r == 0:
        return "0"
    s = f"{abs(r):,.{d}f}"
    return ("+" if r > 0 else "−") + s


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
    s = f'<section id="{id_}" class="{c.strip()}" data-transition="{transition}">\n{body}\n'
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
body = header('The two goals', 'Two gaps to close, measured against 1961–1990')
body += f'''<div class="row" style="margin-top:56px;gap:48px;flex:1">
<div class="card rise" style="--i:1;flex:1;padding:48px;gap:20px">
<p class="tag">Goal 1 · water held in the basin</p>
<div style="display:flex;flex-direction:row;align-items:baseline;gap:20px"><p class="num o">−{th(GAP_S)}</p><p style="font-family:'Fraunces',Georgia,serif;font-size:56px;font-weight:600;color:{MUTED}">mil. m³</p></div>
<p>held in soils, groundwater and reservoirs in 2011–2025, against 1961–1990: {th(100 * GAP_S / R61.store_mil_m3)} % less.</p>
<hr class="rule">
<p class="sm">Soils {sg(-d_soil)} · groundwater {sg(-d_gw)} · reservoirs built since {sg(d_res)} mil. m³</p>
</div>
<div class="card rise" style="--i:2;flex:1;padding:48px;gap:20px">
<p class="tag">Goal 2 · small streams flowing as they did</p>
<div style="display:flex;flex-direction:row;align-items:baseline;gap:20px"><p class="num o">+{GAP_D:.0f}</p><p style="font-family:'Fraunces',Georgia,serif;font-size:56px;font-weight:600;color:{MUTED}">days</p></div>
<p>a year without groundwater-fed flow on 23,140 km of streams of order 1 and 2: {R61.days_without_groundwater_flow:.0f} days then, {TOD.days_without_groundwater_flow:.0f} now.</p>
<hr class="rule">
<p class="sm">Length dry over 90 days a year: {th(R61.km_dry_over_90_days)} → {th(TOD.km_dry_over_90_days)} km</p>
</div>
</div>'''
section('goals', body, notes=(
    "1961–1990 is the earliest thirty years the records allow; daily records start in 1961. Water held is a stock: soils and wetlands, "
    "both groundwater stores, reservoirs. Less outflow is not the same thing, because outflow also falls when water evaporates. "
    "Goal 2 counts a small stream as flowing only when groundwater feeds it, so a pulse after a shower does not count as flow. "
    f"By the looser count (any water in the channel) the numbers are {R61.days_any_flow:.0f} and {TOD.days_any_flow:.0f} days."),
    source='Model, observed climate. Water held: mean of each period. Small streams: length-weighted mean of 55,611 mapped reaches.')

# ====================================================================== 3 basin map
mw, mh = 1020, 1020 / 1.4565
mx, my = 128, 262
cities = {'Brno': (0.401, 0.623), 'Olomouc': (0.548, 0.38), 'Zlín': (0.669, 0.574), 'Jihlava': (0.136, 0.541),
          'Znojmo': (0.269, 0.833), 'Hodonín': (0.546, 0.803)}
body = header('The basin', 'The Morava and Dyje basin, catchment by catchment')
body += f'<img class="fadein" src="{IMG_ROCK}" alt="Map of the Morava and Dyje basin coloured by the five rock groups of the model, with the main rivers in blue" style="position:absolute;left:{mx}px;top:{my}px;width:{mw}px;height:{mh:.0f}px;object-fit:contain;--i:1">\n'
for n, (fx, fy) in cities.items():
    cx, cy = mx + fx * mw, my + fy * mh
    body += f'<x-shape kind="ellipse" style="position:absolute;left:{cx - 7:.0f}px;top:{cy - 7:.0f}px;width:14px;height:14px;background:{INK};border:3px solid {PAPER}"></x-shape>\n'
    body += lab(cx + 12, cy, n, cls='lab', w=len(n) * 15 + 16, style=f'font-weight:600;color:{INK};background:{PAPER};padding:0 6px;border-radius:4px')
rocks = [('#C9B79C', 'Crystalline rock', '9,131 km²'), ('#D9782D', 'Flysch', '6,187 km²'),
         ('#E9DDB5', 'Neogene basins', '6,606 km²'), ('#8FA3AE', 'Culm', '2,168 km²'), ('#B9C7A2', 'Cretaceous and Permian', '1,287 km²')]
facts = [('25,379 km²', 'model domain, Czech, Austrian and Slovak parts'), ('2,918', 'catchment units, run day by day'),
         ('55,611', 'mapped streams, down to 1:10 000 headwaters'), ('39', 'reservoirs, each with its own rule'),
         ('1960–2025', 'observed climate; 68 climate-model runs to 2100')]
body += '<div style="position:absolute;left:1220px;top:280px;width:572px;display:flex;flex-direction:column;gap:16px">\n'
for i, (a, b) in enumerate(facts):
    body += (f'<div class="rise" style="--i:{i + 1};display:flex;flex-direction:column;gap:2px">'
             f'<p style="font-family:\'Fraunces\',Georgia,serif;font-size:44px;font-weight:600;color:{INK};line-height:1.1">{a}</p>'
             f'<p class="sm">{b}</p></div>\n')
body += '</div>\n'
body += '<div style="position:absolute;left:1220px;top:790px;width:572px;display:flex;flex-direction:row;flex-wrap:wrap;gap:12px 28px">\n'
for c, n, a in rocks:
    body += (f'<div style="display:flex;flex-direction:row;align-items:center;gap:12px"><div style="width:22px;height:22px;border-radius:4px;background:{c}"></div>'
             f'<p class="lab">{n}</p></div>\n')
body += '</div>\n'
section('basin', body, notes=(
    "Five rock groups set how fast rain gets into the ground and how long groundwater feeds the streams. The flysch of the "
    "Carpathian east, in orange, lets little water through: most rain there runs off fast. That will matter for where retention pays."))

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
body = header('Climate', 'Rain held, evaporative demand rose, runoff fell')
body += svg(cx0, cy0, W_, H_, g, 'Five-year running mean of basin precipitation, evaporative demand and simulated runoff, 1961 to 2025, indexed to 1961–1990 = 100')
for v in (60, 80, 100, 120):
    body += lab(cx0 + ax.X0 - 12, cy0 + ax.Y(v), str(v), align='right', w=60)
for y in (1970, 1980, 1990, 2000, 2010, 2020):
    body += lab(cx0 + ax.X(y), cy0 + H_ - 14, str(y), align='center', w=80)
body += lab(cx0 + ax.X(1975.5), cy0 + ax.Y(123), '1961–1990 = 100', align='center', w=260)
last = idx.dropna().iloc[-1]
ends = (('Evaporative demand', 'pet_mm', ORANGE), ('Precipitation', 'p_mm', BLUE), ('Runoff', 'runoff_mm', INK))
for name, k, c in ends:
    body += lab(cx0 + ax.X(yrs[-3]) + 14, cy0 + ax.Y(last[k]), f'{name}', style='font-weight:600', color=c, w=260)
body += f'''<div style="position:absolute;left:1572px;top:350px;width:220px;display:flex;flex-direction:column;gap:28px">
<div class="rise" style="--i:3"><p class="num b" style="font-size:72px">{sg(ch["p_mm"])} %</p><p class="sm">precipitation</p></div>
<div class="rise" style="--i:4"><p class="num o" style="font-size:72px">{sg(ch["pet_mm"])} %</p><p class="sm">evaporative demand</p></div>
<div class="rise" style="--i:5"><p class="num" style="font-size:72px">{sg(ch["runoff_mm"])} %</p><p class="sm">runoff; gauges −28 %</p></div>
</div>'''
body = body.replace(f'left:{cx0 + ax.X(yrs[-3]) + 14:.0f}px', f'left:{cx0 + ax.X(yrs[-3]) + 14:.0f}px')
section('climate', body, notes=(
    f"Changes are 2011–2025 against 1961–1990. Precipitation barely moved. Evaporative demand rose by {ch['pet_mm']:.0f} % with 1.7 °C of warming, "
    "more sunshine reaching the ground and corrected wind. The model reproduces the measured fall of river flow: −27 % against −28 % at 96 gauges. "
    f"Water reaching groundwater fell by {abs(ch['recharge_mm']):.0f} %. The drying is climatic: water use takes about 2 % of the outflow."),
    source='Basin means, five-year running mean. Runoff simulated; measured mean flow at 96 gauges fell 28 %.')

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
series = (('soil', 'Soils and wetlands', ORANGE_L, 4), ('groundwater', 'Groundwater', BLUE, 4), ('reservoirs', 'Reservoirs', '#8FA3AE', 4), ('total', 'Total held', INK, 6))
for k, n, c, wdt in series:
    g += f'<path d="{path(anom.index.values, anom[k].values, ax)}" fill="none" stroke="{c}" stroke-width="{wdt}" stroke-linejoin="round" stroke-linecap="round"/>'
cx0, cy0 = 128, 330
body = header('Goal 1 · water held', 'The basin holds less water than it did')
body += svg(cx0, cy0, W_, H_, g, 'Five-year running mean of water held in soils, groundwater and reservoirs, difference from 1961–1990 in million cubic metres, 1962 to 2023')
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
<p class="num o" style="font-size:72px">−{th(GAP_S)}</p><p class="sm">mil. m³ held, 2011–2025 mean against 1961–1990</p></div>'''
section('stored', body, notes=(
    f"Each line is the difference from the 1961–1990 mean, smoothed over five years. Soils hold {th(d_soil)} mil. m³ less, groundwater {th(d_gw)} less. "
    f"Reservoirs built since 1961 hold {th(d_res)} more, which offsets only part of it. The drought years 2015–2019 took the basin about 1,200 mil. m³ below the old mean. "
    "1 mm of water over the basin is 25.4 mil. m³."),
    source='Model, historical run with reservoirs added in the year they were built. 1 mm over the basin = 25.4 mil. m³.')

# ====================================================================== 6 streams
body = header('Goal 2 · small streams', 'Small streams go longer without groundwater')
iw, ih = 980, 980 / 1.4565
body += f'<img class="fadein" src="{IMG_LIGHT}" alt="Map of every mapped stream in the basin; small streams coloured from blue (fewer days without groundwater-fed flow than in 1961–1990) to orange (more days)" style="position:absolute;left:128px;top:262px;width:{iw}px;height:{ih:.0f}px;object-fit:contain;--i:1">\n'
# legend
body += f'<div style="position:absolute;left:128px;top:356px;width:330px;height:18px;border-radius:9px;background:linear-gradient(90deg,#2B7BB9 0%,#9FC3DD 15%,#E7E1D6 25%,#F0B27A 50%,#D9782D 75%,#9C4A12 100%)"></div>\n'
for v, fx in ((-30, 0.0), (0, 0.25), ('+30', 0.5), ('+90 days', 1.0)):
    body += lab(128 + fx * 330, 404, str(v).replace('-', '−'), align='center' if fx > 0 else 'left', w=130)
body += lab(128, 300, 'Change in days a year without groundwater-fed flow, 2011–2025', w=520, style=f'white-space:normal;line-height:1.2;background:{PAPER};padding:2px 6px;border-radius:4px')
# bars
per = [('1961–1990', s61), ('1991–2020', hs.loc['1991-2020']), ('2011–2025', s11), ('2015–2019 drought', hs.loc['2015-2019'])]
bx, bw = 1210, 440
body += f'<p class="tag" style="position:absolute;left:1210px;top:300px;width:582px">Days a year without groundwater-fed flow</p>\n'
body += f'<p class="sm" style="position:absolute;left:1210px;top:338px;width:582px">Streams of order 1 and 2, 23,140 km</p>\n'
for i, (n, r) in enumerate(per):
    yv = 430 + i * 96
    v = r['small:dry_base']
    body += lab(bx, yv - 14, n, w=400, style=f'color:{BODY}')
    col = BLUE if i == 0 else ORANGE
    body += f'<div class="rise" style="--i:{i + 2};position:absolute;left:{bx}px;top:{yv + 12}px;width:{v / 160 * bw:.0f}px;height:34px;border-radius:0 6px 6px 0;background:{col}"></div>\n'
    body += lab(bx + v / 160 * bw + 14, yv + 29, f'{v:.0f}', w=80, style=f'font-weight:600;color:{INK};font-size:28px')
body += f'<p class="sm" style="position:absolute;left:1210px;top:840px;width:582px">Order 1: {s61["o1:dry_base"]:.0f} → {s11["o1:dry_base"]:.0f} days. Order 2, the brooks people know as permanent: {s61["o2:dry_base"]:.0f} → {s11["o2:dry_base"]:.0f}.</p>\n'
section('streams', body, notes=(
    "Every one of the 55,611 mapped reaches is simulated. A reach counts as dry on a day when groundwater does not feed it: storm pulses are left out. "
    "The change is concentrated in the headwaters; larger streams barely change. No field survey of dry streams was available, so a single brook's "
    "count is indicative; at 77 small gauges the model's near-zero days follow the measured ones (5.9 % against 7.3 % in 2015–2019)."))
print('ok part 1')

# ====================================================================== 7 data
rows = [('Weather', 'ČHMÚ stations: 1,018 rain, 486 temperature, 403 wind; measured radiation; E-OBS abroad', 'Daily forcing of every catchment, 1960–2025'),
        ('River flow', '225 ČHMÚ gauges, 11 Austrian eHYD gauges', 'Fitting and testing at 174 gauges'),
        ('Groundwater', '1,124 boreholes and springs (ČHMÚ)', 'Checking groundwater memory'),
        ('Streams and terrain', 'DIBAVOD 1:10 000 streams, ČHMÚ catchments, Copernicus DEM', '55,611 reaches in 2,918 units'),
        ('Soils and rock', 'ISRIC SoilGrids 250 m, hydrogeological regions', 'Water capacity, five rock groups'),
        ('Land, crops, forest', 'WorldCover, CORINE, HILDA+, ČSÚ crop areas, forestry institute', 'Land use and crops by year, clear-cuts'),
        ('Water use and works', 'Povodí Moravy, MZe drainage map, Generel LAPV, ČSÚ', '39 reservoir rules, abstractions, drains'),
        ('Future climate', 'CMIP6, 33 + 35 model runs (SSP2-4.5, SSP5-8.5)', 'Climate to 2100, scored 2041–2070')]
body = header('Data', 'What went into the model')
body += '<div class="rise" style="--i:1;margin-top:40px"><table style="width:1664px;font-size:26px">\n<tr><th style="width:300px">What</th><th style="width:820px">Source</th><th>Used for</th></tr>\n'
for a, b, c in rows:
    body += f'<tr><td style="font-weight:600">{a}</td><td>{b}</td><td>{c}</td></tr>\n'
body += '</table></div>\n'
section('data', body, notes=(
    "All public sources. About 22 GB of raw downloads, rebuilt by the project's downloaders. What could not be obtained: "
    "the operating manuals of the dams (not public except Vranov's graph), Slovak gauges, regional crop series before 2000. "
    "Rules for the dams were fitted to their measured outflow and storage instead."),
    source='Full list with licences: docs/DATA.md in the project repository.')

# ====================================================================== 8 model
steps = [('Weather', 'Rain, snow and evaporative demand, every day, every unit'),
         ('Land surface', 'Canopy, snow and soil on six land covers; heavy rain runs past full soil'),
         ('Fast store', 'Storm and drain flow; measures add retention and soak-away here'),
         ('Groundwater', 'Two stores on five rock groups; valley-floor trees draw on it'),
         ('Streams and rivers', '55,611 reaches, 39 reservoirs, water use')]
body = header('The model', 'One day, one catchment: where the rain goes')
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
facts = [('46', 'parameters; 44 fitted to 118 gauges by dynamically dimensioned search, 1981–2010'),
         ('0.70', 'median KGE at the fitted gauges; 0.64 in 2011–2025, which the fit never saw'),
         ('40 s', 'for the whole basin, 1960–2025, every unit and every reach')]
body += '<div class="row" style="margin-top:56px;gap:48px">\n'
for i, (a, b) in enumerate(facts):
    body += f'<div class="rise" style="--i:{i + 6};flex:1;display:flex;flex-direction:column;gap:8px"><p class="num" style="font-size:72px">{a}</p><p class="sm">{b}</p></div>\n'
body += '</div>\n'
section('model', body, notes=(
    "An HBV-type daily model written for this basin. Each of the 2,918 units has six land covers with their own soil store; "
    "the units drain to a fast store and two groundwater stores whose behaviour depends on the rock group. Flow is routed down "
    "the network through 39 reservoirs, each run by a rule fitted to its records, and past every registered abstraction. "
    "Flow in every mapped reach is downscaled from its unit, with the active channel network shrinking as groundwater falls. "
    "Retention and soak-away were added for this study; with them switched off the model reproduces earlier results exactly."))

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
body = header('Validation', 'The model reproduces the drying gauge by gauge')
body += svg(cx0, cy0, W_, H_, g, f'Change of mean flow from 1961–1990 to 2011–2025 at {len(c)} gauges, measured against simulated')
for t in (-60, -40, -20, 0):
    body += lab(cx0 + ax.X0 - 10, cy0 + ax.Y(t), f'{t}'.replace('-', '−') + ' %', align='right', w=90)
    body += lab(cx0 + ax.X(t), cy0 + H_ - 20, f'{t}'.replace('-', '−') + ' %', align='center', w=90)
body += lab(cx0 + ax.X(-25), cy0 + H_ + 16, 'Measured change of mean flow', align='center', w=420)
body += lab(cx0 + ax.X0 - 60, cy0 - 18, 'Simulated change', w=300)
body += lab(cx0 + ax.X(-58), cy0 + ax.Y(4), f'Median: measured {med_o:.0f} %, model {med_m:.0f} %'.replace('-', '−'), w=480, color=ORANGE, style='font-weight:600')
tab = [('Gauges', '1981–2010', '1962–1980', '2011–2025'), ('Fitted (118)', f'{k("cal 1981-2010", True):.2f}', f'{k("val 1962-1980", True):.2f}', f'{k("val 2011-2025", True):.2f}'),
       ('Never used in fitting', f'{k("cal 1981-2010", False):.2f}', f'{k("val 1962-1980", False):.2f}', f'{k("val 2011-2025", False):.2f}')]
body += '<div style="position:absolute;left:920px;top:300px;width:872px;display:flex;flex-direction:column;gap:22px">\n<p class="tag">Daily flow, median Kling–Gupta efficiency</p>\n<table style="width:872px;font-size:26px">\n'
for i, r in enumerate(tab):
    cell = 'th' if i == 0 else 'td'
    body += '<tr>' + ''.join(f'<{cell}{" style=&quot;width:340px&quot;" if j == 0 and i == 0 else ""}>{x}</{cell}>' for j, x in enumerate(r)).replace('&quot;', '"') + '</tr>\n'
body += '</table>\n<p class="tag" style="margin-top:24px">Change 1961–1990 → 2011–2025</p>\n<table style="width:872px;font-size:26px">\n<tr><th style="width:340px"></th><th>Measured</th><th>Model</th></tr>\n'
body += f'<tr><td>Mean flow</td><td>{med_o:.0f} %</td><td>{med_m:.0f} %</td></tr>\n<tr><td>Low flow Q355</td><td>{c.dq355_obs.median():.0f} %</td><td>{c.dq355_actual.median():.0f} %</td></tr>\n'.replace('-', '−')
body += '</table>\n</div>\n'
section('validation', body, notes=(
    "Each dot is a gauge with records in both periods. Dots on the dashed line mean the model reproduces the measured change. "
    "The drying is reproduced at the median and over most of the spread; single five-year blocks are still off by about 10 %. "
    "The fit at gauges never used in fitting, in years the fit never saw, is 0.56. Known errors: large summer floods are still "
    "too small, and since 2021 rivers run 10–30 % below the model from August to January, for reasons not found."),
    source=f'{len(c)} gauges with records in both periods. Simulated with the historical reservoirs and water use.')

# ====================================================================== 10 land cover
cb = pd.read_csv(T + 'cover_balance.csv')
cb = cb[cb.zone == 'basin'].set_index('cover')
covs = [('forest_conifer', 'Conifer forest'), ('forest_broadleaved', 'Broadleaved or mixed forest'), ('clearcut', 'Fresh clear-cut'),
        ('grass', 'Meadow and pasture'), ('crop', 'Arable land, today’s crops'), ('crop_drained', 'Arable land with tile drains'),
        ('crop_spring_barley', 'Spring barley'), ('crop_winter_wheat', 'Winter wheat'), ('crop_perennial_fodder', 'Clover and alfalfa'),
        ('bare', 'Bare soil all year'), ('builtup', 'Built-up area'), ('sealed', 'Fully sealed surface'), ('water', 'Open water and wetland')]
body = header('Land cover', 'Where a year’s rain goes, by land cover')
x0, bw, y0, rh = 560, 1000, 330, 44
body += f'<div style="position:absolute;left:{x0}px;top:278px;display:flex;flex-direction:row;gap:36px">'
for cc, n in ((ORANGE_L, 'Evaporates'), ('#9FB2BD', 'Runs off fast'), (BLUE, 'Reaches groundwater')):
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
body += lab(x0 + bw + 18, 300, 'to ground', w=170, style=f'color:{BLUE}')
section('landcover', body, notes=(
    "The model was run with the whole basin under one cover at a time, so every cover gets the same rain (661 mm a year, 1991–2020) "
    "and the same soils. Vegetation is a water user: the longer a cover stays green, the less reaches groundwater. Clear-cuts and bare "
    "soil send the most down; sealed surfaces and open water send none. The conifer and broadleaved rows rest on one assumption, that "
    "broadleaved stands evaporate 12 % less. Measurements point the same way: lysimeters under beech pass 15–25 % of rain, under young pine almost none."),
    source='Model, whole basin under one cover at a time, 1991–2020, 661 mm of rain a year. Crops: FAO-56 coefficients.')
print('ok part 2')

# ====================================================================== 11 levers
lv = [('Forest conversion', '0–100 % of conifer stands', 'Broadleaved or mixed stands evaporate 12 % less (assumed)'),
      ('Small retention, ×5', '0–6 mm on each rock group', 'Holds storm runoff and soaks it into the ground'),
      ('Sealed runoff', '0–100 % of 149 km²', 'Roofs, roads and yards drain into the ground, not the sewer'),
      ('Tile drains closed', '0–100 % of 1,806 km²', 'Drained fields behave as undrained'),
      ('Soil care', '0–20 %', 'More water held for plants on arable land'),
      ('Perennial fodder', '3–30 % (today 12 %)', 'Clover, alfalfa and grass on arable land'),
      ('Spring cereals', '5–40 % (today 12 %)', 'Spring barley, wheat and oats; stubble from July'),
      ('Arable to grass', '0–30 % of arable land', 'Moved to the meadow class'),
      ('Arable to forest', '0–20 % of arable land', 'Moved to the forest class'),
      ('Ponds and wetlands', '0–3 % of farmland', 'Open water; standing water counted at 1 m depth')]
body = header('The levers', 'Fourteen levers, each from today to a technical maximum')
body += '<div class="rise" style="--i:1;margin-top:40px"><table style="width:1664px;font-size:26px">\n<tr><th style="width:360px">Lever</th><th style="width:440px">Range</th><th>What changes in the model</th></tr>\n'
for a, b, c_ in lv:
    body += f'<tr><td style="font-weight:600">{a}</td><td>{b}</td><td>{c_}</td></tr>\n'
body += '</table></div>\n'
body += f'<p class="sm" style="margin-top:28px">Not among the levers: reservoirs (they add stored water but reach no small stream), costs, channel works. The plan at the end adds four more.</p>\n'
section('levers', body, notes=(
    "Retention is set separately for the five rock groups, which makes fourteen levers. It stands for dry basins, swales, "
    "restored wet valley floors and small check dams. Assumed: it meets half of the fast runoff of a catchment, soaks away "
    "a tenth of its content a day and is half a metre deep. The crop levers use FAO-56 crop coefficients with today's canopy. "
    "Two mechanisms were added to the model for this: the retention store and soak-away of sealed runoff. "
    "Held-back water enters the ground no faster than the rock takes it: from 0.5 mm a day in the flysch to 4.6 in crystalline rock."))

# ====================================================================== 12 method
st_ = [('Sample', f'{NS} lever settings: today, each lever at both ends, and a Latin hypercube. Each a full model run.'),
       ('Learn', 'A linear model plus a Gaussian process for each output, trained on the runs.'),
       ('Search', 'SLSQP from 51 starts on the stand-in: four ambition levels, goal weights, retention budgets.'),
       ('Verify', f'Every optimum run again with the model and added to the training set. Two rounds, {NO} runs.')]
fit = pd.read_csv(T + 'levers_surrogate_fit.csv').set_index('output')
body = header('The method', 'Sample, learn a stand-in, search, verify')
body += '<div style="display:flex;flex-direction:row;align-items:stretch;margin-top:56px">\n'
for i, (a, b) in enumerate(st_):
    if i:
        body += f'<div style="width:56px;display:flex;flex-direction:column;justify-content:center;align-items:center"><x-shape kind="arrow-right" style="width:44px;height:24px;background:{BLUE}"></x-shape></div>\n'
    body += (f'<div class="card rise" style="--i:{i + 1};flex:1"><p class="num b" style="font-size:72px">{i + 1}</p>'
             f'<h3>{a}</h3><p class="sm">{b}</p></div>\n')
body += '</div>\n'
body += f'''<div class="row" style="margin-top:56px;gap:48px">
<div class="rise" style="--i:5;flex:1"><p class="num" style="font-size:72px">{fit.loc["dryb_small", "rmse"]:.1f} days</p><p class="sm">typical error of the stand-in on runs it had not seen (the gap is {GAP_D:.0f} days)</p></div>
<div class="rise" style="--i:6;flex:1"><p class="num" style="font-size:72px">{fit.loc["store_total", "rmse"]:.0f} mil. m³</p><p class="sm">the same for water held (the gap is {th(GAP_S)} mil. m³)</p></div>
<div class="rise" style="--i:7;flex:1"><p class="num" style="font-size:72px">{ERR:.1f} days</p><p class="sm">error at the final optima, checked with the model</p></div>
</div>'''
section('method', body, notes=(
    "A model run of the lever period takes about 15 seconds, too slow to optimise directly over fourteen dimensions. "
    "The stand-in answers in microseconds. Goal 2 is scored as days without groundwater-fed flow, 2011–2025, observed climate, "
    "with measures in place from 1996. All numbers shown in the results are real model runs, not stand-in values."))

# ====================================================================== 13 stand-in
cv = pd.read_csv(T + 'levers_crossval.csv')
body = header('The stand-in', 'The stand-in predicts runs it has not seen')
for j, (t, lo, hi, step, name, unit, x0) in enumerate((('dryb_small', 85, 125, 10, 'Days without flow, small streams', 'days', 128),
                                                         ('store_total', 6100, 7700, 400, 'Water held, mil. m³', 'mil. m³', 990))):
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
    body += svg(x0, y0_, W_, H_, g, f'{name}: model run against the stand-in’s prediction for runs left out of its training')
    body += lab(x0, 296, name, w=640, style=f'font-weight:600;color:{INK}')
    for tt in range(lo, hi + 1, step):
        body += lab(x0 + ax.X0 - 12, y0_ + ax.Y(tt), th(tt), align='right', w=90)
        body += lab(x0 + ax.X(tt), y0_ + H_ - 22, th(tt), align='center', w=90)
    body += lab(x0 + ax.X0, y0_ + H_ + 14, 'Model run →', w=240)
    body += lab(x0 + ax.X0 + 14, y0_ + 30, f'R² {fit.loc[t, "r2"]:.3f} · typical error {fit.loc[t, "rmse"]:.{1 if j == 0 else 0}f} {unit}', w=520, style=f'color:{INK}')
body += f'''<div style="position:absolute;left:1690px;top:400px;width:102px;display:flex;flex-direction:column;gap:18px">
<div style="display:flex;flex-direction:column;gap:6px"><div style="width:22px;height:22px;border-radius:11px;background:#8FA3AE"></div><p class="lab" style="white-space:normal">Sample</p></div>
<div style="display:flex;flex-direction:column;gap:6px"><div style="width:22px;height:22px;border-radius:11px;background:{BLUE}"></div><p class="lab" style="white-space:normal">Optima</p></div>
</div>'''
section('standin', body, notes=(
    f"Five-fold cross-validation over all {NR} runs: each point is a run the stand-in was not trained on. The vertical axis is "
    "the stand-in's prediction. It follows the model closely over the whole range, including the extreme settings the optimiser "
    "pushed to. That is what makes the search trustworthy, and why every optimum was still re-run with the model."),
    source=f'Five-fold cross-validation, {NR} model runs. Vertical: stand-in prediction for runs it was not trained on.')

# ====================================================================== 14 single levers
ef = pd.read_csv(T + 'levers_effects.csv')
short = {'drains': 'All tile drains closed', 'forest_mix': 'All conifers to broadleaved or mixed', 'unseal': 'All sealed runoff into the ground',
         'soil_cap': 'Soil care, +20 % water held', 'to_grass': '30 % of arable land to grass', 'to_forest': '20 % of arable land to forest',
         'ponds': 'Ponds on 3 % of farmland'}
gname = {'ret_crystalline': 'crystalline', 'ret_flysch': 'flysch', 'ret_neogene': 'Neogene basins', 'ret_culm': 'Culm', 'ret_cretaceous_perm': 'Cretaceous, Permian'}
garea = {'ret_crystalline': 9131, 'ret_flysch': 6187, 'ret_neogene': 6606, 'ret_culm': 2168, 'ret_cretaceous_perm': 1287}


def lname(r):
    if r.lever in gname:
        return f'Retention, {gname[r.lever]} ({6 * garea[r.lever] / 1000:.0f} mil. m³)'
    if r.lever == 'fodder':
        return f'Perennial fodder {100 * r.value:.0f} % (today 12 %)'
    if r.lever == 'spring':
        return f'Spring cereals {100 * r.value:.0f} % (today 12 %)'
    return short[r.lever]


ef = ef.sort_values('goal2_pct', ascending=False).reset_index(drop=True)
body = header('Each lever alone', 'Each lever alone, at the end of its range')
pA = (700, 1160, -20, 35)
pB = (1300, 1700, -45, 65)
y0_, rh = 350, 35
for (xa, xb, lo, hi), ttl in ((pA, 'Small streams: share of gap 2 closed'), (pB, 'Water held: share of gap 1 closed')):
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
    "Every lever set to the end of its range, all others at today. Blue bars help, orange bars hurt. Forest conversion is the "
    "largest single lever for both goals. Retention matters most in the flysch. Two levers split the goals: soil care and ponds add "
    "the most stored water but cost small streams days, because the water they hold evaporates instead of reaching groundwater. "
    "More perennial fodder hurts both: it transpires all summer."))

# ====================================================================== 15 retention
efi = ef.set_index('lever')
body = header('Retention', 'Where retention is built decides what it does')
mw2, mh2 = 900, 900 / 1.4565
body += f'<img class="fadein" src="{IMG_ROCK}" alt="Map of the basin coloured by the five rock groups" style="position:absolute;left:128px;top:300px;width:{mw2}px;height:{mh2:.0f}px;object-fit:contain;--i:1">\n'
cent = {'ret_crystalline': (0.252, 0.577), 'ret_flysch': (0.677, 0.622), 'ret_neogene': (0.47, 0.701), 'ret_culm': (0.506, 0.395), 'ret_cretaceous_perm': (0.376, 0.38)}
for kk, (fx, fy) in cent.items():
    r = efi.loc[kk]
    vol = 6 * garea[kk] / 1000
    x, yv = 128 + fx * mw2, 300 + fy * mh2
    if kk == 'ret_cretaceous_perm':
        x -= 90
    body += (f'<p style="position:absolute;left:{x - 95:.0f}px;top:{yv - 32:.0f}px;width:190px;padding:6px 8px;border-radius:8px;background:#FBFAF6;'
             f'border:2px solid {INK if kk == "ret_flysch" else RULE};font-size:24px;line-height:1.15;text-align:center;color:{INK}">'
             f'<b>{sg(r.d_days_without_groundwater_flow, 1)} days</b><br>{vol:.0f} mil. m³</p>\n')
body += lab(128, 300 + mh2 + 20, 'Days taken back by 6 mm of retention on each rock group', w=880)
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
body += lab(x0_, 300, 'Best placement of a retention budget', w=660, style=f'font-weight:600;color:{INK}')
body += svg(x0_, y0_, W_, H_, g, 'Share of the small-stream gap closed against the volume of retention, best placement')
for tt in (0, 10, 20, 30):
    body += lab(x0_ + ax.X0 - 10, y0_ + ax.Y(tt), f'{tt} %', align='right', w=80)
for tt in (0, 25, 50, 75, 100):
    body += lab(x0_ + ax.X(tt), y0_ + H_ - 22, str(tt), align='center', w=70)
body += lab(x0_ + ax.X0, y0_ + H_ + 12, 'Volume, mil. m³', w=300)
for r in pts.itertuples():
    if r.v:
        body += lab(x0_ + ax.X(r.v), y0_ + ax.Y(r.g) - 28, f'{r.g:.0f} %', align='center', w=80, style=f'color:{INK};font-weight:600')
body += f'<p class="sm" style="position:absolute;left:{x0_}px;top:{y0_ + H_ + 40}px;width:662px">The first 25 mil. m³ go 15 to the flysch and 10 to crystalline rock. Returns fall fast after that.</p>\n'
section('retention', body, notes=(
    "Flysch lets little water into the ground, so most rain runs off fast there, and holding it back pays most: "
    f"{abs(efi.loc['ret_flysch'].d_days_without_groundwater_flow):.1f} days for 37 mil. m³, against {abs(efi.loc['ret_crystalline'].d_days_without_groundwater_flow):.1f} for 55 mil. m³ on crystalline rock. "
    "The curve on the right is the optimiser's best placement for each budget. The retention assumptions (share of runoff met, days to soak) "
    "are tested on a later slide."))

# ====================================================================== 16 statement
lc = pd.read_csv(T + 'levers_chosen.csv').set_index('portfolio')
full, half = lc.loc['everything for the streams'], lc.loc['half of everything, for the streams']
body = f'''<p class="eyebrow">The answer</p>
<div style="display:flex;flex-direction:row;align-items:center;gap:72px;margin-top:80px">
<p class="num rise" style="--i:1;font-size:240px;line-height:0.9">{full.goal2_pct:.0f} %</p>
<div class="rise" style="--i:2;display:flex;flex-direction:column;gap:24px;width:900px">
<p style="font-family:'Fraunces',Georgia,serif;font-size:56px;font-weight:600;line-height:1.15;color:{PAPER}">of the stream gap and {full.goal1_pct:.0f} % of the stored-water gap close in the model, with nearly every helpful lever at its technical maximum.</p>
</div></div>
<div class="row rise" style="--i:3;margin-top:96px;gap:96px">
<div><p class="num" style="font-size:72px">{half.goal2_pct:.0f} %</p><p>of the stream gap with half of everything</p></div>
<div><p class="num" style="font-size:72px">{lc.loc["no change of crops or land use, full"].goal2_pct:.0f} %</p><p>without touching crops or land use</p></div>
<div><p class="num" style="font-size:72px">{lc.loc["25 mil. m³ of retention where it works best" if "25 mil. m³ of retention where it works best" in lc.index else "25 mil. m3 of retention where it works best"].goal2_pct:.0f} %</p><p>from the best 25 mil. m³ of retention alone</p></div>
</div>'''
section('statement', body, cls='deep', notes=(
    "This is the headline. In the model both goals can be approached and not quite met, and the optimum is not subtle: every lever that helps goes "
    "to its limit, and no clever mix beats that. What the search adds is the order of the levers and where retention should go."))
print('ok part 3a')

# ====================================================================== 17 front
lr = pd.read_csv(T + 'levers_runs.csv')
lc = pd.read_csv(T + 'levers_chosen.csv')
lc['portfolio'] = lc.portfolio.str.replace('m3', 'm³')
names = {'everything for the streams': 'Everything, for streams', 'everything for stored water': 'Everything, for stored water',
         'half of everything, for the streams': 'Half of everything, for streams', 'half of everything, for both goals': 'Half of everything, for both',
         'no change of crops or land use, full': 'No crop or land-use change, full', 'no change of crops or land use, half': 'No crop or land-use change, half',
         '25 mil. m³ of retention where it works best': 'Best 25 mil. m³ of retention'}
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
body = header('Both goals at once', 'Every model run, scored on both goals')
body += svg(x0_, y0_, W_, H_, g, 'Share of the stored-water gap and of the small-stream gap closed in each model run')
for i, r in enumerate(lc.itertuples()):
    body += f'<p style="position:absolute;left:{x0_ + ax.X(r.goal1_pct) - 15:.0f}px;top:{y0_ + ax.Y(r.goal2_pct) - 17:.0f}px;width:30px;font-size:24px;font-weight:600;color:{PAPER};text-align:center;line-height:34px">{i + 1}</p>\n'
for t in (-25, 0, 25, 50, 75, 100):
    body += lab(x0_ + ax.X0 - 10, y0_ + ax.Y(t), f'{t} %'.replace('-', '−'), align='right', w=90)
for t in (-50, 0, 50, 100, 150, 200):
    body += lab(x0_ + ax.X(t), y0_ + H_ - 22, f'{t} %'.replace('-', '−'), align='center', w=100)
body += lab(x0_ + ax.X0, y0_ + H_ + 12, 'Water held: share of gap 1 closed →', w=520)
body += lab(x0_ + ax.X0 - 60, y0_ - 16, 'Small streams: share of gap 2 closed', w=520)
body += lab(x0_ + ax.X(155), y0_ + ax.Y(-20), 'Both goals met: upper right', align='center', w=380, color=BLUE)
body += '<div style="position:absolute;left:1240px;top:300px;width:552px;display:flex;flex-direction:column;gap:14px">\n'
body += '<div style="display:flex;flex-direction:row;gap:28px;margin-bottom:10px">'
for col, n in (('#9FB2BD', 'Designed sample'), (BLUE, 'Optimiser')):
    body += f'<div style="display:flex;flex-direction:row;align-items:center;gap:10px"><div style="width:20px;height:20px;border-radius:10px;background:{col}"></div><p class="lab">{n}</p></div>'
body += '</div>\n'
for i, r in enumerate(lc.itertuples()):
    body += (f'<div style="display:flex;flex-direction:row;align-items:center;gap:14px"><p style="width:40px;height:40px;border-radius:20px;background:{ORANGE};color:{PAPER};'
             f'font-size:24px;font-weight:600;text-align:center;line-height:40px">{i + 1}</p><p class="sm" style="color:{INK}">{names[r.portfolio]}</p></div>\n')
body += '</div>\n'
section('front', body, notes=(
    "Each dot is one model run, placed by how much of each gap it closes. The grey ones are the designed sample; the blue ones are the "
    "settings the optimiser proposed, which line the outer edge. The numbered dots are the named portfolios. Stored water can be pushed "
    f"past its gap (portfolio 2) with soil care and ponds, but small streams then stop at {lc.goal2_pct[1]:.0f} %. Only portfolio 1 comes close to both."))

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
body = header('Ambition', 'Every quarter of ambition buys a little less')
body += svg(x0_, y0_, W_, H_, g, 'Share of each gap closed against how far each lever may move towards its maximum')
for t in (0, 25, 50, 75, 100):
    body += lab(x0_ + ax.X0 - 10, y0_ + ax.Y(t), f'{t} %', align='right', w=90)
for a_ in amb:
    body += lab(x0_ + ax.X(a_), y0_ + H_ - 22, f'{a_ * 100:.0f} %', align='center', w=90)
body += lab(x0_ + ax.X0, y0_ + H_ + 12, 'How far every lever moves towards its technical maximum →', w=800)
for a_, v_ in zip(amb[1:], g2[1:]):
    if a_ == 1:
        body += lab(x0_ + ax.X(a_) - 24, y0_ + ax.Y(v_) + 4, f'{v_:.0f} %', align='right', w=90, style=f'color:{BLUE};font-weight:600')
    else:
        body += lab(x0_ + ax.X(a_), y0_ + ax.Y(v_) - 32, f'{v_:.0f} %', align='center', w=90, style=f'color:{BLUE};font-weight:600')
body += lab(x0_ + ax.X(1) - 24, y0_ + ax.Y(g1[-1]) + 40, f'{g1[-1]:.0f} %', align='right', w=90, style=f'color:{MUTED};font-weight:600')
body += f'''<div style="position:absolute;left:1300px;top:320px;width:492px;display:flex;flex-direction:column;gap:28px">
<div style="display:flex;flex-direction:row;align-items:center;gap:12px"><div style="width:36px;height:6px;background:{BLUE}"></div><p class="sm" style="color:{INK}">Small streams, gap 2</p></div>
<div style="display:flex;flex-direction:row;align-items:center;gap:12px"><div style="width:36px;height:6px;background:#8FA3AE"></div><p class="sm" style="color:{INK}">Water held, gap 1</p></div>
<p>The first quarter closes {g2[1]:.0f} % of the stream gap. Each further quarter adds {g2[2] - g2[1]:.0f}, {g2[3] - g2[2]:.0f} and {g2[4] - g2[3]:.0f} points.</p>
<p class="sm">Best settings for small streams at each level, run with the model.</p>
</div>'''
section('ambition', body, notes=(
    "The ambition level caps how far every lever may move from today towards the end of its range: a quarter, a half, three quarters, all. "
    "At each level the optimiser finds the best setting for small streams, and the model runs it. The first quarter buys the most; "
    "after that the curve is almost straight, so there is no point where the effort stops paying."))

# ====================================================================== 19 portfolios
fu = pd.read_csv(T + 'levers_chosen_future.csv')
fu['portfolio'] = fu.portfolio.str.replace('m3', 'm³')
fu = fu.set_index('portfolio')
body = header('Portfolios', 'The portfolios, as run by the model')
body += '<div class="rise" style="--i:1;margin-top:36px"><table style="width:1664px;font-size:26px">\n'
body += '<tr><th style="width:600px">Portfolio</th><th style="width:200px">Water held</th><th style="width:220px">Small streams</th><th style="width:200px">Days without flow</th><th>Low flow at the outlet</th></tr>\n'
body += f'<tr><td>Today’s system</td><td>0 %</td><td>0 %</td><td>{TOD.days_without_groundwater_flow:.0f}</td><td>0 %</td></tr>\n'
for i, r in enumerate(lc.itertuples()):
    hl = f' style="background:#E3EEF6"' if i == 0 else ''
    body += (f'<tr{hl}><td>{i + 1} · {names[r.portfolio]}</td><td>{r.goal1_pct:.0f} %</td><td><b>{r.goal2_pct:.0f} %</b></td>'
             f'<td>{r.days_without_groundwater_flow:.0f}</td><td>{sg(r.q355_outlet_pct)} %</td></tr>\n')
body += f'<tr><td>1961–1990</td><td>100 %</td><td>100 %</td><td>{R61.days_without_groundwater_flow:.0f}</td><td></td></tr>\n'
body += '</table></div>\n'
section('portfolios', body, notes=(
    "Shares are of each gap to 1961–1990, observed climate 2011–2025. 'Half of everything' lets every lever move half of the way to the end "
    f"of its range. The large rivers gain too: low flow at the outlet rises by {lc.q355_outlet_pct[0]:.0f} % with the full programme for streams, because less water "
    "evaporates. Portfolio 1 is highlighted: the closest to both goals. The first version of this deck showed higher numbers, for example 94 % of both gaps for "
    "portfolio 1: held-back water then entered the ground without regard to how fast the rock can take it. Corrected on 23 December 2026."),
    source='Model runs, observed climate 2011–2025. Shares of each gap to 1961–1990. Low flow: Q355 at the basin outlet.')

# ====================================================================== 20 on the ground
f1 = lc.iloc[0]
cards = [(th(f1.forest_converted_km2), 'km²', 'of conifer stands turned broadleaved or mixed: 63 % of the forest, over decades'),
         (th(f1.retention_mil_m3), 'mil. m³', f'of small retention: about {th(f1.retention_mil_m3 / 0.5)} km² of basins and wet valley floors at half a metre'),
         (th(f1.sealed_soaked_km2), 'km²', 'of roofs, roads and yards draining into the ground instead of the sewer'),
         (th(f1.drains_closed_km2), 'km²', 'of tile-drained fields with the drains closed'),
         (f'{100 * f1.spring:.0f} %', 'of arable land', f'in spring cereals ({th(f1.spring_cereals_km2)} km²), perennial fodder down to {100 * f1.fodder:.0f} %'),
         (th(f1.arable_to_forest_km2), 'km²', 'of arable land turned to forest (20 %)')]
body = header('On the ground', 'What portfolio 1 means on the ground')
body += '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:28px;margin-top:44px">\n'
for i, (a, u, b) in enumerate(cards):
    body += (f'<div class="card rise" style="--i:{i + 1};gap:10px"><div style="display:flex;flex-direction:row;align-items:baseline;gap:14px">'
             f'<p class="num" style="font-size:72px">{a}</p><p style="font-size:32px;font-weight:600;color:{MUTED}">{u}</p></div><p class="sm">{b}</p></div>\n')
body += '</div>\n'
body += f'<p class="sm" style="margin-top:32px">No costs are in the model: “best” means most effect, not best value.</p>\n'
section('ground', body, notes=(
    "This is what 'everything for the streams' means in practice. The size is the finding. Forest conversion is a matter of decades and "
    "already under way after the bark-beetle clear-cuts. The retention volume is small next to reservoirs but spread over hundreds of square "
    "kilometres of small features. The crop levers conflict with soil protection; the no-crop portfolios show what remains without them."))

# ====================================================================== 21 future
rows_ = [("today's system", 'Today’s system')] + [(p_, f'{i + 1} · {names[p_]}') for i, p_ in enumerate(lc.portfolio)]
x0_, x1_ = 760, 1560
lo, hi = 30, 190
X = lambda v: x0_ + (v - lo) / (hi - lo) * (x1_ - x0_)
y0_, rh = 360, 64
body = header('Future climate', 'Under six climate models the gains hold')
body += lab(x0_, 304, 'Days a year without groundwater-fed flow, 2041–2070', w=840, style=f'font-weight:600;color:{INK}')
for v_, n_, col in ((R61.days_without_groundwater_flow, '1961–1990', BLUE), (TOD.days_without_groundwater_flow, 'today', ORANGE)):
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
    "The same portfolios run from 2031 under six climate-model runs chosen to span the ensemble, scored over 2041–2070. Dot: median of the six; "
    f"bar: lowest to highest. In brackets: the change against today's system in the same climate. The full programme takes back {abs(fu.d_days_max.iloc[1]):.0f} to {abs(fu.d_days_min.iloc[1]):.0f} days "
    "depending on the run. Which climate arrives matters as much as the programme: the wettest run is far below 1961–1990 even without measures, the driest "
    "stays far above it even with all of them."),
    source='Six CMIP6 runs spanning the ensemble (SSP2-4.5 and SSP5-8.5); measures in place from 2031. In brackets: change against today’s system.')

# ====================================================================== 22 robustness
asu = pd.read_csv(T + 'levers_chosen_assumptions.csv')
asu['portfolio'] = asu.portfolio.str.replace('m3', 'm³')
x0_, x1_ = 760, 1560
X = lambda v: x0_ + v / 100 * (x1_ - x0_)
y0_, rh = 380, 66
body = header('Robustness', 'How much rests on the retention assumptions')
body += lab(x0_, 312, 'Share of the small-stream gap closed', w=840, style=f'font-weight:600;color:{INK}')
body += lab(x0_, 346, 'Range: a quarter to three quarters of storm runoff met, 3 to 30 days to soak away', w=840)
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
    "The dot is the result with the assumed values: half of the fast runoff met, ten days to soak away. The bar spans the four other cases. "
    f"The full programme stays between {rg(0)[0]:.0f} and {rg(0)[1]:.0f} %. The best 25 mil. m³ of retention give {rg(6)[0]:.0f} to {rg(6)[1]:.0f} %. "
    "The forest lever rests on one number: broadleaved stands evaporate 12 % less than conifers. That is disputed. The plan on the next slides was run with 0, 8 and 15 %."),
    source='Model runs, observed climate 2011–2025. Dot: assumed values (half of the fast runoff met, ten days to soak away).')

# ====================================================================== the plan: back to 1961-1970
fp = pd.read_csv(T + 'feasible_programmes.csv').set_index('programme')
fa_ = pd.read_csv(T + 'feasible_attribution.csv').set_index('case')
fc = pd.read_csv(T + 'feasible_catchments.csv')
ff_ = pd.read_csv(T + 'feasible_future.csv')
P306, CORE = fc[fc.least_effort_pct <= 50], fc[fc.core]
wm = lambda d, k: float((d[k] * d.km).sum() / d.km.sum())               # mean over stream length
D60 = fa_.loc['historical run 1961-1970', 'small_stream_dry_days']

# ---------------------------------------------------------------------- 23 cause
cs_ = [("today's land, climate 2011-2025", 'Today', ORANGE), ("today's land, rain of 1961-1970", 'Rain of the 1960s', '#8FA3AE'),
       ("today's land, evaporative demand and temperature of 1961-1970", 'Evaporative demand of the 1960s', '#8FA3AE'),
       ("today's land, both", 'Both', BLUE), ('historical run 1961-1970', 'The 1960s as they were, old land included', DEEP)]
body = header('Back to the 1960s', 'Today’s land under the climate of the 1960s')
x0_, x1_, y0_, rh = 740, 1290, 372, 92
X = lambda v: x0_ + v / 125 * (x1_ - x0_)
body += lab(x0_, 304, 'Days a year without groundwater-fed flow', w=620, style=f'font-weight:600;color:{INK}')
body += lab(1500, 304, 'Recharge', align='right', w=160, style=f'font-weight:600;color:{INK}')
body += lab(1792, 304, 'Groundwater', align='right', w=220, style=f'font-weight:600;color:{INK}')
body += lab(1500, 336, 'mm a year', align='right', w=160)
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
body += '<p style="position:absolute;left:128px;top:862px;width:1664px">Undoing old damage to the land is not enough: the effect of a drier climate has to be offset.</p>\n'
section('cause', body, notes=(
    "Today's land and water use were run through the climate of 1961–1970, one part at a time. With both rain and evaporative demand of the 1960s, "
    "today's landscape gives streams that are dry 72 days a year, the same as the 1960s themselves. So in the model almost all of the loss comes from the climate. "
    "The model does not contain soil compaction or straightened headwater channels, so their part may be missed. "
    "The target of this part is stricter than before: 1961–1970, the first ten years of the records, instead of 1961–1990."),
    source='Model. Rows 2 to 4: today’s land and water use with the weather of 1961–1970. The target here is 1961–1970, stricter than 1961–1990.')

# ---------------------------------------------------------------------- 24 concentrate
mw3, mh3 = 960, 960 / 1.4565
body = header('Back to the 1960s', 'Effort in 306 catchments does more than effort everywhere')
body += (f'<img class="fadein" src="{IMG_PLAN}" alt="Map of the basin: catchments whose small streams can be brought back to 1961–1970, shaded by the effort needed. The darkest lie along the Slovak border in the east." '
         f'style="position:absolute;left:104px;top:276px;width:{mw3}px;height:{mh3:.0f}px;object-fit:contain;--i:1">\n')
leg = [('#123B5E', f'Half effort, core ({len(CORE)})'), ('#3F86C0', f'Half effort, others ({len(P306) - len(CORE)})'),
       ('#86B5DA', f'More than half ({int(fc.least_effort_pct.isin([75, 100]).sum())})'), ('#DCD6CA', f'Out of reach ({th(fc.least_effort_pct.isna().sum())})')]
body += f'<div style="position:absolute;left:128px;top:290px;width:400px;display:flex;flex-direction:column;gap:10px">\n'
for c_, t_ in leg:
    body += f'<div style="display:flex;flex-direction:row;align-items:center;gap:12px"><div style="width:26px;height:26px;border-radius:6px;background:{c_}"></div><p class="lab" style="color:{INK}">{t_}</p></div>\n'
body += '</div>\n'
rows3 = [('Feasible programme, spread', '25,379 km²', fp.loc['feasible_central'], '#8FA3AE'), ('Half effort, 306 catchments', '2,715 km²', fp.loc['maximum50_central'], BLUE)]
xx, ww = 1130, 480
body += lab(xx, 304, 'Small streams back at their 1960s level, km', w=660, style=f'font-weight:600;color:{INK}')
for i, (n_, a_, r, col) in enumerate(rows3):
    yy = 340 + i * 118
    body += lab(xx, yy + 14, f'{n_} · {a_}', w=660, style=f'color:{INK}')
    body += f'<div class="rise" style="--i:{i + 2};position:absolute;left:{xx}px;top:{yy + 36}px;width:{r.small_streams_back_km / 3000 * ww:.0f}px;height:44px;background:{col};border-radius:0 6px 6px 0"></div>\n'
    body += lab(xx + r.small_streams_back_km / 3000 * ww + 12, yy + 58, th(r.small_streams_back_km), w=120, style=f'color:{INK};font-weight:600')
body += f'<table style="position:absolute;left:{xx}px;top:596px;width:662px;font-size:26px">\n<tr><th style="width:300px">Share of full effort</th><th>Catchments</th><th>Streams, km</th></tr>\n'
for n_, k_ in (('A quarter', 'maximum25_central'), ('Half', 'maximum50_central'), ('Three quarters', 'maximum75_central'), ('Full', 'maximum_central')):
    r = fp.loc[k_]
    hl = ' style="background:#E3EEF6"' if k_ == 'maximum50_central' else ''
    body += f'<tr{hl}><td>{n_}</td><td>{th(r.catchments_back)}</td><td>{th(r.small_streams_back_km)}</td></tr>\n'
body += '</table>\n'
section('concentrate', body, notes=(
    "Brought back means that 90 % of the extra dry days since 1961–1970 are undone. 2,128 of 2,478 catchments with small streams have a gap of more than five days. "
    f"Spread over the whole basin, the feasible programme closes {fp.loc['feasible_central'].stream_gap_closed_pct:.0f} % of the gap ({fp.loc['feasible_low'].stream_gap_closed_pct:.0f} to {fp.loc['feasible_high'].stream_gap_closed_pct:.0f} % depending on how strong each effect is), "
    f"and even the technical maximum closes {fp.loc['maximum_central'].stream_gap_closed_pct:.0f} %. So the basin as a whole cannot be brought back by feasible means. Part of it can. "
    "The 306 are the easier part: they have lost 24 days since the 1960s, the basin as a whole 47. The centre, the Highlands and the south-west lost most and stay out of reach."),
    source='Model, climate 2011–2025. Full effort: every measure at its technical maximum. In brackets: catchments.')

# ---------------------------------------------------------------------- 25 plan
gw = lambda d, k: float((d[k] * d.area).sum() / 1000)
body = header('Back to the 1960s', 'The plan: half effort in 306 catchments')
body += '<div style="display:flex;flex-direction:row;gap:24px;margin-top:30px">\n'
for i, (t_, now, plan_, then) in enumerate((('Dry days a year', wm(P306, 'today'), wm(P306, 'days_at_half'), wm(P306, 'ref')),
                                             ('Groundwater, mil. m³', gw(P306, 'groundwater_today_mm'), gw(P306, 'groundwater_at_half_mm'), gw(P306, 'groundwater_1960s_mm')))):
    body += (f'<div class="card rise" style="--i:{i + 1};flex:1;flex-direction:row;align-items:center;gap:40px;padding:16px 36px"><p class="tag" style="width:220px">{t_}</p>'
             f'<div style="display:flex;flex-direction:row;align-items:baseline;gap:20px"><p class="num" style="font-size:72px;color:{MUTED}">{now:.0f}</p><p style="font-size:48px;color:{MUTED}">→</p>'
             f'<p class="num b" style="font-size:72px">{plan_:.0f}</p><p class="sm" style="white-space:nowrap">1960s: {then:.0f}</p></div></div>\n')
body += '</div>\n'
work = [('8 mil. m³', 'of small retention: 16 km² of pools and wet valley floors, about 5.4 billion CZK'), ('440 km²', 'of conifer stands replanted as broadleaved or mixed'),
        ('700 km²', 'of forest kept open by repeated thinning'), ('A quarter', 'less groundwater pumped'),
        ('40 %', 'of sealed ground drained into the soil; half of the tile drains closed'), ('280 km²', 'of fields kept under crop residues')]
body += '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:22px;margin-top:22px">\n'
for i, (a, b) in enumerate(work):
    body += f'<div class="card rise" style="--i:{i + 3};gap:6px;padding:18px 32px"><p class="num" style="font-size:52px">{a}</p><p class="sm">{b}</p></div>\n'
body += '</div>\n'
body += (f'<div class="rise" style="--i:9;margin-top:22px;display:flex;flex-direction:row;gap:28px;align-items:center;background:#E3EEF6;border-radius:16px;padding:14px 36px">'
         f'<h3 style="width:420px">Start with the core: {len(CORE)} catchments</h3><p class="sm" style="flex:1;color:{INK}">{th(CORE.area.sum())} km², {th(CORE.km.sum())} km of small streams, 77 of the {len(CORE)} in the flysch: '
         f'Rožnovská and Vsetínská Bečva, Senice, Bystřička, Vlára. Retention 2.9 mil. m³, about 1.9 billion CZK.</p></div>\n')
section('plan', body, notes=(
    "Half effort means every measure goes half of the way to its technical maximum. What carries the result is retention and less pumping: alone and at full size they close 78 % and 74 % of the gap of these "
    "catchments, conifer conversion 24 %, thinning 23 %, sealed surfaces 16 %, residues 10 %. Without any saving in pumping, 217 catchments come back instead of 306. "
    "The core catchments come back at half effort even if every effect is at its weak end, and also if no pumping is saved. "
    "Only retention is priced, at the ministry's 2024 price of 330 CZK per square metre without VAT. 14 % of the area of the 306 lies in Austria and Slovakia, 22 % of the core. "
    "In the flysch, retention belongs on valley floors: its slopes slide when they are wetted, and the model does not know that. Check every catchment in the field before building."),
    source='Model, climate 2011–2025, means over the 306 catchments. Only retention is priced (330 CZK/m², without VAT).')

# ---------------------------------------------------------------------- 26 lasting
g_ = ff_.groupby('programme')
fq = pd.DataFrame(dict(med=g_.priority_dry_days.median(), lo=g_.priority_dry_days.min(), hi=g_.priority_dry_days.max()))
ks = (100 * ff_.priority_km_at_1960s / ff_.priority_km).groupby(ff_.programme).agg(['median', 'min', 'max'])
x0_, x1_ = 560, 1280
X = lambda v: x0_ + (v - 20) / (170 - 20) * (x1_ - x0_)
y0_, rh = 420, 130
body = header('Back to the 1960s', 'By mid-century half effort no longer holds the level')
body += lab(x0_, 304, 'Days without groundwater-fed flow, 306 catchments, 2041–2070', w=760, style=f'font-weight:600;color:{INK}')
body += lab(1792, 304, 'Streams at the 1960s level', align='right', w=400, style=f'font-weight:600;color:{INK}')
for v_, n_, col, al in ((wm(P306, 'ref'), '1960s', BLUE, 'right'), (wm(P306, 'today'), 'today', ORANGE, 'left')):
    body += f'<div style="position:absolute;left:{X(v_) - 1:.0f}px;top:{y0_ - 40}px;width:3px;height:{3 * rh}px;background:{col}"></div>\n'
    body += lab(X(v_) + (-10 if al == 'right' else 10), y0_ + 3 * rh - 24, f'{n_}: {v_:.0f}', align=al, w=160, color=col, style='font-weight:600')
for t in (50, 100, 150):
    body += lab(X(t), y0_ - 66, str(t), align='center', w=60)
for i, (k_, n_, col, cl) in enumerate((('today', 'No measures', INK, '#C9D2D6'), ('maximum50_central', 'Half effort', DEEP, BLUE_L), ('maximum_central', 'Full effort', DEEP, BLUE_L))):
    r, s_ = fq.loc[k_], ks.loc[k_]
    yy = y0_ + i * rh
    body += lab(128, yy + 18, n_, w=400, style=f'color:{INK};font-weight:600;font-size:32px')
    body += f'<div style="position:absolute;left:{X(r.lo):.0f}px;top:{yy + 10}px;width:{X(r.hi) - X(r.lo):.0f}px;height:16px;border-radius:8px;background:{cl}"></div>\n'
    body += f'<x-shape kind="ellipse" style="position:absolute;left:{X(r.med) - 15:.0f}px;top:{yy + 3}px;width:30px;height:30px;background:{col};border:3px solid {PAPER}"></x-shape>\n'
    body += lab(X(r.med), yy - 16, f'{r.med:.0f}', align='center', w=70, style=f'color:{INK};font-weight:600')
    body += lab(1560, yy + 18, f'{s_["median"]:.0f} %', align='right', w=140, style=f'color:{INK};font-weight:600;font-size:32px')
    body += lab(1792, yy + 18, f'{s_["min"]:.0f} to {s_["max"]:.0f} %', align='right', w=200)
body += '<p style="position:absolute;left:128px;top:852px;width:1664px">Half effort is enough for today’s climate. After that it takes more. Retention can be added and pumping cut at any time; converting all conifers has to wait until the stands are old enough, to about 2065.</p>\n'
section('lasting', body, notes=(
    "Six climate-model runs that span the ensemble, scored over 2041–2070. Dot: median; bar: lowest to highest. At right the share of the stream length of the 306 catchments that is back at its 1961–1970 level. "
    "The spread between climate models is larger than the effect of the programme, so the plan should be reviewed as the climate shows itself. 57 % of the conifer area in small-owner stands is 60 years or older."),
    source='Six CMIP6 runs spanning the ensemble (SSP2-4.5 and SSP5-8.5). Median and range.')

# ====================================================================== 27 first
firsts = [('1', 'Build small retention in the 108 core catchments', '2.9 mil. m³ on valley floors, about 1.9 billion CZK. Check each catchment in the field first.'),
          ('2', 'Pump less groundwater in the 306 catchments', 'Beside retention the strongest measure there. The plan needs a quarter less.'),
          ('3', 'Replant conifer stands as broadleaved or mixed when they are felled', f'The largest lever for the whole basin: at full size {efi.loc["forest_mix"].goal2_pct:.0f} % of the stream gap to 1961–1990 and +{efi.loc["forest_mix"].d_store_mil_m3:.0f} mil. m³ held. It takes decades.'),
          ('4', 'Drain sealed surfaces into the ground, close tile drains', f'149 km² of roofs, roads and yards close {efi.loc["unseal"].goal2_pct:.0f} % of that gap, 1,806 km² of drains {efi.loc["drains"].goal2_pct:.0f} %.')]
body = header('What to do first', 'What to do first')
body += '<div style="display:flex;flex-direction:column;gap:18px;margin-top:40px">\n'
for i, (n_, a, b) in enumerate(firsts):
    body += (f'<div class="rise" style="--i:{i + 1};display:flex;flex-direction:row;align-items:center;gap:32px;background:#FBFAF6;border:2px solid {RULE};border-radius:16px;padding:22px 32px">'
             f'<p class="num b" style="font-size:72px;width:60px">{n_}</p><div style="display:flex;flex-direction:column;gap:4px;flex:1"><h3>{a}</h3><p class="sm">{b}</p></div></div>\n')
body += '</div>\n'
body += (f'<div class="rise" style="--i:5;margin-top:28px;display:flex;flex-direction:row;gap:24px;align-items:flex-start">'
         f'<p class="tag o" style="width:260px">Weigh with care</p>'
         f'<p class="sm" style="flex:1">Soil care and ponds add stored water but cost small streams days. More spring cereals and less clover help water and hurt soil protection.</p></div>\n')
section('first', body, notes=(
    f"None of these changes crops or land use. Conifers, retention, sealed surfaces and drains at full size in the whole basin close {lc.goal2_pct[4]:.0f} % of the stream gap to 1961–1990 and {lc.goal1_pct[4]:.0f} % of the stored-water gap; "
    f"at half size {lc.goal2_pct[5]:.0f} % and {lc.goal1_pct[5]:.0f} %. Crop levers add a little more in the model, but the model does not see erosion, crusting or better infiltration "
    "under permanent cover, so they need a separate judgement."))

# ====================================================================== 28 limits
body = header('Next', 'What the model cannot say yet, and what comes next')
body += f'''<div class="row" style="margin-top:56px;gap:64px;flex:1">
<div class="col rise" style="--i:1;flex:1;gap:22px">
<p class="tag o">Limits</p>
<p>Only retention is priced: the optimum is most effect, not best value.</p>
<p>The effect of broadleaved forest is disputed: tested from 0 to 15 % less evaporation.</p>
<p>No storage in channels or valley floors; no restored streams or beaver wetlands.</p>
<p>Dry days of a single brook are indicative: no field survey of dry streams.</p>
</div>
<div class="col rise" style="--i:2;flex:1;gap:22px">
<p class="tag">Next steps</p>
<p>Check the 108 core catchments in the field: landslides, wells, room on valley floors.</p>
<p>Price the other measures, then search for the best value.</p>
<p>Add channel and valley-floor storage to the model.</p>
<p>Check the drying count against a field survey of small streams.</p>
</div>
</div>'''
section('limits', body, cls='dark', notes=(
    "The model and every table behind these slides are in the project repository: voda/model/levers.py and leveropt.py for the levers and the "
    "optimiser, feasible.py for the plan, docs/REPORT.md section 6 and docs/METHODS.md section 8 for the full numbers and assumptions."))
print('ok part 3b')
