"""Five landscapes and the recipe the plan gives each of them.

    python -m voda.health.landscapes      # data/results/health/landscapes.csv, landscape_units.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.model import core, health as H, project
from voda.model.basin import Basin

NAMES = ["river plain", "lowland fields", "flysch hills", "highland", "wooded mountains"]


def classes():
    b = Basin("1971-01-01", "1971-01-02", load_forcing=False)
    u = b.units
    f = b.attrs["frac"]
    forest, crop = f[:, core.FOREST], f[:, core.CROP] + f[:, core.CROP_DRAINED]
    quat = (u.quat_km2.fillna(0) / u.area_km2).values
    elev = u.elev.values
    flysch = b.attrs["geo"] == 1
    c = np.full(len(u), 3)
    c[(crop > 0.5) & (elev < 330)] = 1
    c[(forest > 0.55) & (elev > 450)] = 4
    c[flysch] = 2
    c[(quat > 0.5) & (elev < 260)] = 0
    return pd.Series(c, index=u.uid.values, name="landscape"), u


def main(plan="health"):
    c, u = classes()
    z = np.load(H.OUT / f"plan_{plan}.npz")
    F = np.load(H.OUT / "plan_focus.npy")
    pot = pd.read_parquet(project.ROOT / "data/health/potential_most.parquet").set_index("uid")
    con = pd.read_csv(project.ROOT / "data/health/constraints/constraints_units.csv").set_index("uid")
    q = pd.read_csv(project.ROOT / "data/health/quality/units_quality.csv").set_index("uid")
    ch = pd.read_csv(project.ROOT / "data/health/channels/unit_channels.csv").set_index("uid")
    so = pd.read_csv(project.ROOT / "data/health/soils/soils_units.csv").set_index("uid")
    rows = []
    for k, n in enumerate(NAMES):
        m = (c == k).values
        km = z["km"][m]
        w = km / km.sum()
        r = dict(landscape=n, catchments=int(m.sum()), km2=z["area"][m].sum(), stream_km=km.sum(), dry_1960s=np.nansum(z["ref60"][m] * w), dry_today=np.nansum(z["today"][m] * w),
                 dry_plan=np.nansum(z["dry"][m] * w), focus=int((m & F).sum()), focus_km=z["km"][m & F].sum(), cost_mil=z["cost"][:, m].sum() / 1e6,
                 tp_over=float((q.tp_pred.values[m] > .15).mean()), people_p=float(q.tp_sewage_share[m].median()), straight=ch.straightened_km[m].sum() / ch.stream_km[m].sum(),
                 bare=ch.no_tree_km[m].sum() / ch.stream_km[m].sum(), loss_t_ha=so.loss_arable_t[m].sum() / so.arable_ha[m].sum(), slides_pct=float(np.average(con.slides_pct[m].fillna(0), weights=z["area"][m])))
        for i, a in enumerate(H.MEASURES):
            r[f"q_{a}"] = float((z["X"][i][m] * pot[f"{a}_qty"].values[m]).sum())
            r[f"c_{a}"] = float(z["cost"][i][m].sum() / 1e6)
        rows.append(r)
    t = pd.DataFrame(rows).set_index("landscape")
    t.round(3).to_csv(H.OUT / "landscapes.csv")
    c.rename_axis("uid").to_frame().assign(focus=F).to_csv(H.OUT / "landscape_units.csv")
    print(t.T.round(2).to_string())


if __name__ == "__main__":
    main()
