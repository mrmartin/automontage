"""Map foreign (Austrian eHYD) discharge gauges onto model units and export their series.

    python -m voda.prep.gauges_extra

Appends rows to data/model/gauges.parquet (source='ehyd') and writes
data/interim/obs/q_daily_extra.parquet (wide, date x gauge id).
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "data/model"
FOR = ROOT / "data/interim/foreign"
OBS = ROOT / "data/interim/obs"


def main():
    u = gpd.read_file(MODEL / "units.gpkg", engine="pyogrio")
    st = pd.read_parquet(FOR / "ehyd_stations.parquet")
    st = st[st.variable == "q_daily"].drop_duplicates("id")
    pts = gpd.GeoDataFrame(st, geometry=gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(u.crs)
    j = gpd.sjoin(pts, u[["uid", "geometry"]], predicate="within", how="inner")
    up, loc, down = u.set_index("uid").area_up_km2, u.set_index("uid").area_km2, u.set_index("uid").down
    children = u.groupby("down").uid.apply(list).to_dict()
    rows = []
    for r in j.itertuples():
        a = float(r.catchment_area_km2) if pd.notna(r.catchment_area_km2) else np.nan
        if not np.isfinite(a) or a <= 0:
            continue
        # candidate units: the containing one, its upstream neighbours and its downstream neighbour
        cands = [int(r.uid)] + children.get(int(r.uid), []) + ([int(down[r.uid])] if down[r.uid] >= 0 else [])
        best, err = None, 1e9
        for c in cands:
            lo, hi = up[c] - loc[c], up[c]
            e = 0.0 if lo <= a <= hi else min(abs(a - lo), abs(a - hi)) / a
            if e < err:
                best, err = c, e
        if err > 0.12:
            continue
        frac = float(np.clip((a - (up[best] - loc[best])) / loc[best], 0, 1))
        rows.append(dict(id=r.id, DBC=r.id, name=r.name, river=r.river, lon=r.lon, lat=r.lat, area_km2=a, chp4="",
                         uid=best, how="ehyd", area_model_km2=up[best], frac_local=frac,
                         area_ratio=a / (up[best] - (1 - frac) * loc[best])))
    g2 = pd.DataFrame(rows)
    g = pd.read_parquet(MODEL / "gauges.parquet")
    g = g[g.how != "ehyd"]
    if "area_ratio" in g:
        # for gauges inside a unit the comparable model area is the area upstream of the gauge itself
        ins = g.how == "inside"
        g.loc[ins, "area_ratio"] = g.area_km2[ins] / (g.area_model_km2[ins] - (1 - g.frac_local[ins]) *
                                                         g.uid[ins].map(loc).values)
    pd.concat([g, g2], ignore_index=True).to_parquet(MODEL / "gauges.parquet", index=False)
    q = pd.read_parquet(FOR / "ehyd_q_daily.parquet")
    q = q[q.station_id.isin(g2.id)]
    w = q.pivot_table(index="date", columns="station_id", values="value", aggfunc="first").astype("float32")
    w.index.name = "date"
    w.to_parquet(OBS / "q_daily_extra.parquet")
    print("eHYD gauges in domain:", len(j), "mapped:", len(g2))
    print(g2.sort_values("area_km2", ascending=False)[["id", "name", "river", "area_km2", "area_model_km2", "frac_local"]].head(25).to_string())


if __name__ == "__main__":
    main()
