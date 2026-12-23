"""docs/fig/feasible_catchments.png: effort needed to bring small streams back to 1961-1970, by catchment."""
import geopandas as gpd
import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt                     # noqa: E402
from matplotlib.patches import Patch                # noqa: E402

from . import project                               # noqa: E402

o = pd.read_csv(project.ROOT / "data/results/tables/feasible_catchments.csv", index_col=0)
u = gpd.read_file(project.ROOT / "data/model/units.gpkg").set_index("uid")
lv, core = o.least_effort_pct.reindex(u.index), u.index.isin(o.index[o.core])
listed = u.index.isin(o.index)
groups = [(core, "#0d366b", "Half effort, also if effects are weak, or if no pumping is saved"),
          ((lv <= 50) & ~core, "#3987e5", "Half effort is enough"), (lv == 75, "#86b6ef", "Three quarters of full effort"),
          (lv == 100, "#b7d3f6", "Full effort"), (listed & lv.isna(), "#d6d5d1", "Not reached even with full effort"),
          (~listed, "#ececea", "Little change since the 1960s, or no small streams")]
fig, ax = plt.subplots(figsize=(9, 8.6), dpi=170)
for m, c, _ in groups:
    u[m].plot(ax=ax, color=c, edgecolor="white", linewidth=0.15)
ax.set_axis_off()
ax.legend(handles=[Patch(color=c, label=f"{t} ({int(m.sum()):,})") for m, c, t in groups], loc="lower center",
          bbox_to_anchor=(0.5, -0.13), ncol=2, frameon=False, fontsize=8.5)
ax.set_title("Effort needed to bring small streams back to 1961–1970 in today's climate\n(number of catchments in brackets)",
             fontsize=12, loc="left")
fig.savefig(project.ROOT / "docs/fig/feasible_catchments.png", bbox_inches="tight", facecolor="white")
