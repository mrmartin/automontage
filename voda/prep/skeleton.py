"""Spatial skeleton of the model: catchment units, downstream topology, gauges, reservoirs.

    python -m voda.prep.skeleton

Units are the ČHMÚ "4th-order plus" basic catchments (1:10 000; split at dams and gauging
stations), which carry the downstream pointer chp_14_s_d. The domain is everything
draining to the Morava-Dyje confluence (hydrological orders 4-10 .. 4-17, including the
Austrian and Slovak parts) plus the Czech tributaries of the Váh (4-21).

Outputs (data/model/):
  units.gpkg / units.parquet   one row per unit: uid, chp, down (uid or -1), order rank, area, upstream
                               area, river, reservoir, gauge, centroid, hydrogeology
  gauges.parquet               ČHMÚ gauges mapped to units (exact split or snapped with an area ratio)
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
GIS = ROOT / "data/raw/chmi/hydrology/product/data/gis_layer"
OUT = ROOT / "data/model"
CRS = 3035

DOMAIN_CHP2 = [f"4-{i}" for i in range(10, 18)] + ["4-21"]
SUBBASIN = {"4-10": "Morava", "4-11": "Morava", "4-12": "Morava", "4-13": "Morava", "4-21": "Váh",
            "4-14": "Dyje", "4-15": "Dyje", "4-16": "Dyje", "4-17": "Dyje"}


def topo_order(down: np.ndarray) -> np.ndarray:
    n = len(down)
    indeg = np.zeros(n, int)
    for d in down:
        if d >= 0:
            indeg[d] += 1
    order, stack = [], [i for i in range(n) if indeg[i] == 0]
    while stack:
        u = stack.pop()
        order.append(u)
        d = down[u]
        if d >= 0:
            indeg[d] -= 1
            if indeg[d] == 0:
                stack.append(d)
    assert len(order) == n, "cycle in network"
    return np.array(order, np.int32)


def build_units() -> gpd.GeoDataFrame:
    w = gpd.read_file(GIS / "watersheds.gpkg", layer="watersheds_4_order_extended", engine="pyogrio")
    u = w[w.chp_2.isin(DOMAIN_CHP2)].copy()
    u = u.sort_values("chp_14").reset_index(drop=True)
    u["uid"] = np.arange(len(u), dtype=np.int32)
    idx = dict(zip(u.chp_14_s, u.uid))
    u["down"] = u.chp_14_s_d.map(idx).fillna(-1).astype(np.int32)
    order = topo_order(u.down.values)
    rank = np.empty(len(u), np.int32)
    rank[order] = np.arange(len(u))
    u["rank"] = rank
    # accumulate area along the network as an independent check of the pointers
    acc = u.a_km2.values.copy()
    for i in order:
        d = u.down.values[i]
        if d >= 0:
            acc[d] += acc[i]
    assert np.abs(acc - u.asum_km2.values).max() < 0.5, "accumulated area disagrees with asum_km2"
    u["subbasin"] = u.chp_2.map(SUBBASIN)
    # Morava below the Dyje confluence belongs to neither Czech sub-basin
    u.loc[u.chp_3 == "4-17-02", "subbasin"] = "Morava_dolni"
    u["reservoir"] = u.vd.fillna("").str.strip().replace("neaktualizované vodní toky", "")
    u["gauge"] = u.dbcn.fillna("").str.strip()
    u["foreign_frac"] = (u.aa_km2 / u.a_km2).clip(0, 1)
    u = u.rename(columns={"chp_14_s": "chp", "a_km2": "area_km2", "asum_km2": "area_up_km2", "naz_tok": "river",
                          "delka_toku": "river_len_m"})
    u = u.to_crs(CRS)
    c = u.geometry.representative_point()
    ll = gpd.GeoSeries(c, crs=CRS).to_crs(4326)
    u["x"], u["y"] = c.x.values, c.y.values
    u["lon"], u["lat"] = ll.x.values, ll.y.values
    keep = ["uid", "chp", "down", "rank", "area_km2", "area_up_km2", "foreign_frac", "river", "river_len_m",
            "tok_id", "reservoir", "gauge", "subbasin", "chp_2", "chp_3", "chp_4", "x", "y", "lon", "lat", "geometry"]
    return u[keep]


def add_hydrogeology(u: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Dominant basic HGR (and its geology group) and share of Quaternary alluvial HGR per unit."""
    basic = gpd.read_file(GIS / "hydrogeological_regions.gpkg", layer="hgr_basic", engine="pyogrio").to_crs(CRS)
    quat = gpd.read_file(GIS / "hydrogeological_regions.gpkg", layer="hgr_quaternary", engine="pyogrio").to_crs(CRS)
    for name, layer in (("b", basic), ("q", quat)):
        layer["geometry"] = layer.geometry.buffer(0)
    ub = u[["uid", "geometry"]]
    ib = gpd.overlay(ub, basic[["HGR_ID", "NAZ_HGR", "GEO_HGR", "SKUP_HGR", "geometry"]], how="intersection", keep_geom_type=True)
    ib["a"] = ib.area
    dom = ib.sort_values("a").groupby("uid").tail(1).set_index("uid")
    for col_src, col in (("HGR_ID", "hgr"), ("NAZ_HGR", "hgr_name"), ("GEO_HGR", "hgr_geo"), ("SKUP_HGR", "hgr_group")):
        u[col] = u.uid.map(dom[col_src])
    iq = gpd.overlay(ub, quat[["HGR_ID", "NAZ_HGR", "geometry"]], how="intersection", keep_geom_type=True)
    iq["a"] = iq.area / 1e6
    qa = iq.groupby("uid").a.sum()
    u["quat_km2"] = u.uid.map(qa).fillna(0.0)
    qdom = iq.sort_values("a").groupby("uid").tail(1).set_index("uid")
    u["hgr_quat"] = u.uid.map(qdom.HGR_ID)
    return u


def build_gauges(u: gpd.GeoDataFrame) -> pd.DataFrame:
    d = json.loads((ROOT / "data/raw/chmi/hydrology/historical/metadata/meta1.json").read_text())["data"]["data"]
    st = pd.DataFrame(d["values"], columns=d["header"].split(","))
    st = st[st.HLGP4.fillna("").str.startswith("4-")].copy()
    st = st.rename(columns={"objID": "id", "STATION_NAME": "name", "STREAM_NAME": "river", "GEOGR1": "lat",
                            "GEOGR2": "lon", "PLO_STA": "area_km2", "HLGP4": "chp4"})
    by_gauge = {g: i for g, i in zip(u.gauge, u.uid) if g}
    pts = gpd.GeoDataFrame(st[["id"]], geometry=gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(CRS)
    inside = gpd.sjoin(pts, u[["uid", "geometry"]], predicate="within", how="left").drop_duplicates("id").set_index("id").uid
    rows = []
    up_area = u.set_index("uid").area_up_km2
    loc_area = u.set_index("uid").area_km2
    for r in st.itertuples():
        a = float(r.area_km2) if r.area_km2 else np.nan
        if r.DBC in by_gauge:
            uid, how = by_gauge[r.DBC], "split"
            a_model = up_area[uid]
        else:
            uid = inside.get(r.id, np.nan)
            if not np.isfinite(uid):
                rows.append(dict(id=r.id, uid=-1, how="outside"))
                continue
            uid, how = int(uid), "inside"
            a_model = up_area[uid]
        # fraction of the unit's local area that lies upstream of the gauge (1 = gauge at unit outlet)
        if how == "split" or not np.isfinite(a) or a <= 0:
            frac_local = 1.0
        else:
            frac_local = float(np.clip((a - (a_model - loc_area[uid])) / loc_area[uid], 0, 1))
        rows.append(dict(id=r.id, DBC=r.DBC, name=r.name, river=r.river, lon=r.lon, lat=r.lat, area_km2=a,
                         chp4=r.chp4, uid=uid, how=how, area_model_km2=a_model, frac_local=frac_local))
    g = pd.DataFrame(rows)
    g["area_ratio"] = g.area_km2 / g.area_model_km2
    return g


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    u = build_units()
    u = add_hydrogeology(u)
    u.to_file(OUT / "units.gpkg", driver="GPKG", engine="pyogrio")
    pd.DataFrame(u.drop(columns="geometry")).to_parquet(OUT / "units.parquet", index=False)
    g = build_gauges(u)
    g.to_parquet(OUT / "gauges.parquet", index=False)
    print("units:", len(u), "area km2:", round(u.area_km2.sum()), "| reservoirs:", sorted(set(u.reservoir) - {""}))
    print("gauges:", g.how.value_counts().to_dict())
    print(u.groupby("subbasin").area_km2.agg(["count", "sum"]).round(0))
    print(u.groupby("hgr_group").area_km2.sum().round(0).sort_values(ascending=False).head(20))
    print(u.groupby("hgr_geo").area_km2.sum().round(0).sort_values(ascending=False).head(20))
    print("quaternary alluvial area km2:", round(u.quat_km2.sum()))


if __name__ == "__main__":
    main()
