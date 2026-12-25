"""Every single site of the plan in one map file, for QGIS or any web map (GeoJSON, WGS 84).

    python -m voda.health.places           # data/results/health/plan_places.geojson

Ponds that can feed a stream, weirs from the mouth upwards, two boulder ramps to test, pipes worth opening, logger places. All are desk proposals.
"""
from __future__ import annotations

import geopandas as gpd
import pandas as pd

from voda.model import project

R, B = project.RES / "health", project.ROOT / "data/health/barriers"


def main():
    w = pd.read_csv(B / "priority_barriers.csv")
    w = w[w.rank_from_sea <= 11].sort_values("rank_from_sea")
    b = pd.read_csv(B / "barriers.csv").set_index("bid")
    w["lon"], w["lat"] = b.lon.reindex(w.bid).values, b.lat.reindex(w.bid).values                     # five decimals there
    w["name"] = w["name"].where(w.rank_from_sea != 10, "Bělov")                                    # nameless on the map
    r = pd.DataFrame(dict(name=["Morava, Lanžhot (km 79.5)", "Morava, Kopčany (km 92.8)"], lon=[16.994, 17.082], lat=[48.689, 48.782]))
    p = pd.read_csv(R / "ponds_below.csv")
    p = p[p.alive_central].drop_duplicates("bid")
    q, l_ = pd.read_csv(R / "pipes_runs.csv"), pd.read_csv(R / "logger_sites.csv")
    t = pd.concat([
        pd.DataFrame(dict(kind="weir to make passable", druh="jez ke zprůchodnění", name=w.river + (", " + w["name"]).where(w["name"].notna(), ""), order=w.rank_from_sea, lon=w.lon, lat=w.lat)),
        pd.DataFrame(dict(kind="ramp: test whether fish pass", druh="skluz: ověřit, zda jím ryby projdou", name=r["name"], lon=r.lon, lat=r.lat)),
        pd.DataFrame(dict(kind="pond that can feed the stream below", druh="rybník, který může dotovat tok", name=p["name"], lon=p.lon, lat=p.lat, area_ha=p.pond_ha)),
        pd.DataFrame(dict(kind="pipe worth opening", druh="potrubí k otevření", name=q.stream, lon=q.lon, lat=q.lat, length_m=q.length_m, dry_days_today=q.dry_days_today, dry_days_plan=q.dry_days_plan)),
        pd.DataFrame(dict(kind="logger, " + l_.role, druh=l_.role.map({"measures first": "čidlo, opatření hned", "waits until 2033": "čidlo, čeká do roku 2033"}), name=l_.stream, pair=l_.group + " " + l_.pair.astype(str), lon=l_.lon, lat=l_.lat,
                          dry_days_today=l_.dry_days_today, dry_days_plan=l_.dry_days_plan))], ignore_index=True)
    assert t.lon.between(14.5, 19).all() and t.lat.between(48, 50.5).all()
    g = gpd.GeoDataFrame(t.drop(columns=["lon", "lat"]), geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326)
    g.to_file(R / "plan_places.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)
    print(g.kind.value_counts().to_string())


if __name__ == "__main__":
    main()
