"""Proxy map of tile-drained agricultural land.

    python -m voda.prep.drainage_proxy

The official polygons of drained plots (MZe/ZVHS register, state 1993) could not be
downloaded in this environment. As a stand-in, drained land is taken to be agricultural
land (cropland or grassland, ESA WorldCover) within a distance d of the mapped drainage
canals (DIBAVOD A04, from the 1:50 000 map: the open main drains that tile systems
discharge into). d is chosen so that the drained area inside the Czech part of the
"Morava a přítoky Váhu" sub-basin equals the published register total of 122 034 ha
(PDP Morava 2021-2027, ch. V). The same d is used everywhere in Czechia; outside Czechia
(no canal layer) the drained share is zero.

This fixes the amount per sub-basin and puts it in plausible places, but individual
fields are not reliable. Replace data/interim/drainage_poz.gpkg with the real register
polygons when available; nothing else needs to change.
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio import features
from rasterio.enums import Resampling

ROOT = Path(__file__).resolve().parents[2]
A04 = ROOT / "data/raw/dibavod/dib_A04zvm_Melioracni_kanaly/A04zvm_Melioracni_kanaly.shp"
OUT = ROOT / "data/interim/drainage_poz.gpkg"
TARGET_HA = 122_034.0          # Morava a přítoky Váhu, register of drainage structures (1993)


def main():
    u = gpd.read_file(ROOT / "data/model/units.gpkg", engine="pyogrio")
    with rasterio.open(ROOT / "data/interim/grids/landcover_25m.tif") as src:
        f = 4
        h, w = src.height // f, src.width // f
        lc = src.read(1, out_shape=(h, w), resampling=Resampling.nearest)
        tr = src.transform * src.transform.scale(src.width / w, src.height / h)
        crs = src.crs
    cell_ha = abs(tr.a * tr.e) / 1e4
    ag = np.isin(lc, (30, 40))
    mor = u[u.subbasin.isin(["Morava", "Váh"]) & (u.foreign_frac < 0.5)].to_crs(crs)
    zone = features.rasterize(((g, 1) for g in mor.geometry), out_shape=(h, w), transform=tr, fill=0, dtype="uint8") == 1
    dom = u.to_crs(crs).total_bounds
    can = gpd.read_file(A04, engine="pyogrio").set_crs(5514, allow_override=True).to_crs(crs)
    can = can.cx[dom[0]:dom[2], dom[1]:dom[3]]
    print("drainage canals in domain:", len(can), "km:", round(can.length.sum() / 1e3))
    ds = np.array([50, 100, 150, 200, 300, 400, 600, 800, 1200])
    areas = []
    for d in ds:
        m = features.rasterize(((g, 1) for g in can.buffer(d).geometry), out_shape=(h, w), transform=tr, fill=0,
                               dtype="uint8", all_touched=True) == 1
        areas.append((m & ag & zone).sum() * cell_ha)
    areas = np.array(areas)
    print(dict(zip(ds.tolist(), areas.round().tolist())), "target", TARGET_HA)
    d_best = float(np.interp(TARGET_HA, areas, ds))
    buf = can.buffer(d_best)
    poly = gpd.GeoDataFrame(geometry=[buf.union_all()], crs=crs).explode(index_parts=False).reset_index(drop=True)
    poly["quality"] = "proxy_A04_buffer"
    poly["buffer_m"] = d_best
    poly.to_file(OUT, driver="GPKG", engine="pyogrio")
    m = features.rasterize(((g, 1) for g in poly.geometry), out_shape=(h, w), transform=tr, fill=0, dtype="uint8") == 1
    whole = features.rasterize(((g, 1) for g in u.to_crs(crs).geometry), out_shape=(h, w), transform=tr, fill=0,
                               dtype="uint8") == 1
    print(f"buffer distance {d_best:.0f} m | drained (proxy) in Morava sub-basin {(m & ag & zone).sum() * cell_ha:.0f} ha"
          f" | whole domain {(m & ag & whole).sum() * cell_ha:.0f} ha")


if __name__ == "__main__":
    main()
