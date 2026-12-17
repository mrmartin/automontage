import sys
sys.path.insert(0, '/home/user/automontage')
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from voda.model.basin import Basin
OUT = '/tmp/claude-0/-home-user-automontage/5431fa9b-52ee-524e-ab37-1ab75af14ff2/scratchpad/deck/img/'
re = gpd.read_file('data/model/reaches.gpkg')
un = gpd.read_file('data/model/units.gpkg')
h = pd.read_parquet('data/results/goals/hist_reaches.parquet')
re = re.join(h[['1961-1990:dry_base', '2011-2025:dry_base']], on='rid')
re['d'] = re['2011-2025:dry_base'] - re['1961-1990:dry_base']
b = Basin("1981-01-01", "1981-12-31", load_forcing=False)
geo = b.attrs['geo'].astype(int)
un['geo'] = geo[un.uid.values] if len(un) == b.n else geo
outline = un.dissolve()
xmin, ymin, xmax, ymax = outline.total_bounds
pad = 4000
W = (xmax - xmin + 2 * pad); H = (ymax - ymin + 2 * pad)
print('aspect w/h', W / H)
lw = {1: .25, 2: .45, 3: .7, 4: 1.0, 5: 1.4, 6: 1.9, 7: 2.4, 8: 3.0, 9: 3.0}
# diverging: blue (wetter) - pale - orange (drier)
cm = LinearSegmentedColormap.from_list('d', ['#2B7BB9', '#9FC3DD', '#E7E1D6', '#F0B27A', '#D9782D', '#9C4A12'])
norm = TwoSlopeNorm(vmin=-30, vcenter=0, vmax=90)

def fig(dark, path, small_only=False, dpi=220, width_in=8.0):
    f = plt.figure(figsize=(width_in, width_in * H / W), dpi=dpi)
    ax = f.add_axes([0, 0, 1, 1]); ax.set_axis_off()
    ax.set_xlim(xmin - pad, xmax + pad); ax.set_ylim(ymin - pad, ymax + pad)
    outline.plot(ax=ax, facecolor='#13303F' if dark else '#ECE9E1', edgecolor='#2C4B5C' if dark else '#B8C2C7', lw=0.8)
    big = re[re.strahler >= 3]
    sm = re[re.strahler <= 2]
    for o, g in sm.groupby('strahler'):
        g.plot(ax=ax, color=[cm(norm(v)) for v in g.d.fillna(0)], lw=lw[o], alpha=.95)
    big.plot(ax=ax, color='#4B6B7C' if dark else '#8FA3AE', lw=[lw[o] for o in big.strahler])
    f.savefig(path, transparent=True)
    plt.close(f)

fig(True, OUT + 'map_drying_dark.png', width_in=9)
fig(False, OUT + 'map_drying_light.png', width_in=9)
# rock groups map
cols = {0: '#C9B79C', 1: '#D9782D', 2: '#E9DDB5', 3: '#8FA3AE', 4: '#B9C7A2'}
f = plt.figure(figsize=(9, 9 * H / W), dpi=220)
ax = f.add_axes([0, 0, 1, 1]); ax.set_axis_off()
ax.set_xlim(xmin - pad, xmax + pad); ax.set_ylim(ymin - pad, ymax + pad)
for k, c in cols.items():
    un[un.geo == k].plot(ax=ax, color=c, lw=0)
outline.boundary.plot(ax=ax, color='#0E2433', lw=0.8)
r4 = re[re.strahler >= 4]
r4.plot(ax=ax, color='#1F5E8C', lw=[lw[o] * 0.9 for o in r4.strahler])
f.savefig(OUT + 'map_rock.png', transparent=True); plt.close(f)
# label anchor positions (fractions) for a few places
import pyproj
t = pyproj.Transformer.from_crs(4326, 3035, always_xy=True)
for n, (lon, lat) in {'Brno': (16.61, 49.20), 'Olomouc': (17.25, 49.59), 'Zlín': (17.67, 49.22), 'Jihlava': (15.59, 49.40), 'Znojmo': (16.05, 48.86), 'Hodonín': (17.13, 48.85), 'Vienna side': (16.4, 48.6)}.items():
    x, y = t.transform(lon, lat)
    print(n, round((x - xmin + pad) / W, 3), round(1 - (y - ymin + pad) / H, 3))
# rock group area centroid fractions
for k in range(5):
    c = un[un.geo == k].dissolve().centroid.iloc[0]
    print('geo', k, round((c.x - xmin + pad) / W, 3), round(1 - (c.y - ymin + pad) / H, 3))
print(re.groupby('strahler').d.describe()[['mean', '50%']])
