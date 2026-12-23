"""Map for the plan slides: effort needed to bring a catchment's small streams back to 1961-1970 (transparent PNG)."""
import sys

import geopandas as gpd
import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt                     # noqa: E402

OUT = sys.argv[1]
T = "data/results/tables/"
o = pd.read_csv(T + "feasible_catchments.csv", index_col=0)
un = gpd.read_file("data/model/units.gpkg").set_index("uid")
re = gpd.read_file("data/model/reaches.gpkg")
outline = un.dissolve()
xmin, ymin, xmax, ymax = outline.total_bounds
pad = 4000                                          # same frame as the maps of deck_maps.py
W, H = xmax - xmin + 2 * pad, ymax - ymin + 2 * pad
lv, core = o.least_effort_pct.reindex(un.index), un.index.isin(o.index[o.core])
listed = un.index.isin(o.index)
f = plt.figure(figsize=(9, 9 * H / W), dpi=220)
ax = f.add_axes([0, 0, 1, 1])
ax.set_axis_off()
ax.set_xlim(xmin - pad, xmax + pad)
ax.set_ylim(ymin - pad, ymax + pad)
for m, c in ((core, "#123B5E"), ((lv <= 50) & ~core, "#3F86C0"), (lv.isin([75, 100]), "#86B5DA"), (listed & lv.isna(), "#DCD6CA"), (~listed, "#ECE9E1")):
    un[m].plot(ax=ax, color=c, edgecolor="#F4F2EC", linewidth=0.15)
    print(c, int(m.sum()), "catchments,", round(un[m].area.sum() / 1e6), "km2")
r5 = re[re.strahler >= 5]
r5.plot(ax=ax, color="#62707B", lw=[0.9 if s < 7 else 1.5 for s in r5.strahler])
outline.boundary.plot(ax=ax, color="#B8C2C7", lw=0.8)
f.savefig(OUT, transparent=True)
