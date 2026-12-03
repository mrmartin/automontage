"""Hand-over of the surface model to a groundwater model (MODFLOW 6) for one hydrogeological region.

    python -m voda.model.mf6_export 1652            # Quaternary of the lower Dyje/Morava, 250 m grid
    python -m voda.model.mf6_export 1621 200        # other region, 200 m cells

Writes data/results/mf6/<hgr>/ :
  grid.json           origin, cell size, rows, columns, CRS (EPSG:3035), stress periods (monthly)
  idomain.npy         1 inside the region (units whose Quaternary aquifer is this HGR), 0 outside
  top.npy             ground surface from the 25 m DEM (m a.s.l.)
  recharge.npy        (nper, nrow, ncol) m/day - groundwater recharge simulated by the surface model
  streams.csv         one row per stream reach x cell: reach id, row, col, length in the cell (m),
                      bed elevation (m, DEM based), monthly mean flow is in stream_flow.parquet
  stream_flow.parquet (month x unit) routed discharge m3/s of the units in the region
  wells.csv           named groundwater abstractions in the region, m3/day per calendar month

If FloPy is installed a ready-to-edit MODFLOW 6 model is also written (mf6/): DIS, NPF, STO,
RCH, RIV, WEL, monthly transient. Hydraulic conductivity, storage, aquifer base and river-bed
conductance in it are PLACEHOLDERS (the surface model knows nothing about them); they must
come from hydrogeological data before the model means anything.

The coupling is one-way: recharge and river flow go to MODFLOW. To close the loop, the
river-aquifer exchange computed by MODFLOW can be fed back as an aquifer box in the router.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PLACEHOLDER = dict(k_m_per_day=20.0, sy=0.15, ss=1e-5, thickness_m=12.0, riverbed_k_m_per_day=0.5, riverbed_thick_m=0.5)


def export(hgr: int, cell=250.0, start="1991-01-01", end="2020-12-31"):
    import geopandas as gpd
    import rasterio
    from rasterio import features
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, reproject
    from . import human as hum
    from .basin import Basin
    from .project import RES, load_theta, present_system, _routing

    out = RES / "mf6" / str(hgr)
    out.mkdir(parents=True, exist_ok=True)
    b = Basin("1981-01-01", end)
    ug = gpd.read_file(ROOT / "data/model/units.gpkg", engine="pyogrio")[["uid", "geometry"]].to_crs(3035)
    inreg = (b.units.hgr_quat == hgr).values | (b.units.hgr == hgr).values
    if not inreg.any():
        raise SystemExit(f"no unit belongs to HGR {hgr}")
    reg = ug[ug.uid.isin(np.where(inreg)[0])]
    x0, y0, x1, y1 = reg.total_bounds
    x0, y1 = np.floor(x0 / cell) * cell, np.ceil(y1 / cell) * cell
    ncol, nrow = int(np.ceil((x1 - x0) / cell)), int(np.ceil((y1 - y0) / cell))
    tr = from_origin(x0, y1, cell, cell)
    uid_r = features.rasterize(((g, int(u)) for g, u in zip(reg.geometry, reg.uid)), out_shape=(nrow, ncol),
                               transform=tr, fill=-1, dtype="int32")
    idomain = (uid_r >= 0).astype(np.int8)
    top = np.zeros((nrow, ncol), np.float32)
    with rasterio.open(ROOT / "data/interim/grids/dem_30m.tif") as src:
        reproject(rasterio.band(src, 1), top, dst_transform=tr, dst_crs="EPSG:3035", resampling=Resampling.average)
    # surface model run
    theta = load_theta()
    h = present_system(b, history=True)
    res = b.run(theta, human=_routing(h), outputs=("runoff", "recharge"))
    t = res["time"]
    keep = t >= pd.Timestamp(start)
    ym = pd.PeriodIndex(year=t.year, month=t.month, freq="M")[keep]
    months = ym.unique()
    rch_u = pd.DataFrame(res["recharge"][inreg][:, keep].T, index=ym).groupby(level=0).mean()       # mm/d
    rch_u.columns = np.where(inreg)[0]
    pos = {u: i for i, u in enumerate(rch_u.columns)}
    idx = np.vectorize(lambda u: pos.get(u, 0))(uid_r)
    rech = (rch_u.values[:, idx] * 1e-3 * idomain[None]).astype(np.float32)                       # m/d
    q_u = pd.DataFrame(res["q"][inreg][:, keep].T, index=ym).groupby(level=0).mean().astype(np.float32)
    q_u.columns = [str(u) for u in np.where(inreg)[0]]
    q_u.index = q_u.index.to_timestamp()
    # streams: reach x cell
    rg = gpd.read_file(ROOT / "data/model/reaches.gpkg", engine="pyogrio")
    rp = pd.read_parquet(ROOT / "data/model/reaches.parquet").set_index("rid")
    rg = rg[rg.rid.isin(rp.index[rp.uid.isin(np.where(inreg)[0])])].to_crs(3035)
    rows = []
    for rid, geom in zip(rg.rid, rg.geometry):
        L = geom.length
        if L <= 0:
            continue
        n = max(int(L / (cell / 4)), 1)
        d = (np.arange(n) + 0.5) / n
        pts = [geom.interpolate(f, normalized=True) for f in d]
        cc = ((np.array([p.x for p in pts]) - x0) / cell).astype(int)
        rr = ((y1 - np.array([p.y for p in pts])) / cell).astype(int)
        eu, ed = rp.elev_up_m[rid], rp.elev_down_m[rid]
        df = pd.DataFrame(dict(row=rr, col=cc, f=d)).groupby(["row", "col"]).agg(n=("f", "size"), f=("f", "mean")).reset_index()
        for z in df.itertuples():
            if 0 <= z.row < nrow and 0 <= z.col < ncol and idomain[z.row, z.col]:
                rows.append(dict(rid=int(rid), uid=int(rp.uid[rid]), row=z.row, col=z.col, length_m=L * z.n / n,
                                 bed_elev_m=float(eu + (ed - eu) * z.f), up_area_km2=float(rp.up_area_km2[rid]),
                                 strahler=int(rp.strahler[rid])))
    streams = pd.DataFrame(rows)
    us = h["user_table"]
    w = us[(us.kind == "POD") & us.uid.isin(np.where(inreg)[0])]
    wells = []
    for x in w.itertuples():
        r = hum.monthly_rate(x._asdict()) * 86400.0
        cx, cy = reg[reg.uid == x.uid].geometry.iloc[0].representative_point().coords[0]
        wells.append(dict(name=x.name, uid=x.uid, row=int((y1 - cy) / cell), col=int((cx - x0) / cell),
                          **{f"m{m + 1:02d}_m3_per_day": float(r[m]) for m in range(12)},
                          note="placed at the unit's interior point; move to the real well field"))
    wells = pd.DataFrame(wells)
    np.save(out / "idomain.npy", idomain)
    np.save(out / "top.npy", top)
    np.save(out / "recharge.npy", rech)
    streams.to_csv(out / "streams.csv", index=False)
    q_u.to_parquet(out / "stream_flow.parquet")
    wells.to_csv(out / "wells.csv", index=False)
    grid = dict(hgr=hgr, crs="EPSG:3035", x_origin=float(x0), y_origin_top=float(y1), cell_m=cell, nrow=nrow, ncol=ncol,
                stress_periods=[str(m) for m in months], active_cells=int(idomain.sum()),
                area_km2=float(idomain.sum() * cell * cell / 1e6), placeholders=PLACEHOLDER,
                mean_recharge_mm_per_year=float(rech[:, idomain == 1].mean() * 1e3 * 365.25))
    (out / "grid.json").write_text(json.dumps(grid, indent=1))
    print(json.dumps({k: v for k, v in grid.items() if k != "stress_periods"}, indent=1))
    print("stream cells:", len(streams), "| wells:", len(wells))
    try:
        import flopy  # noqa: F401
    except ImportError:
        print("FloPy not installed: wrote arrays and tables only (pip install flopy to get MODFLOW 6 input files)")
        return out
    _write_mf6(out, grid, idomain, top, rech, streams, q_u, wells, months)
    return out


def _write_mf6(out, grid, idomain, top, rech, streams, q_u, wells, months):
    import flopy
    P = PLACEHOLDER
    ws = out / "mf6"
    sim = flopy.mf6.MFSimulation(sim_name=f"hgr{grid['hgr']}", sim_ws=str(ws))
    days = [m.days_in_month for m in months]
    flopy.mf6.ModflowTdis(sim, nper=len(days), perioddata=[(float(d), 1, 1.0) for d in days], time_units="DAYS")
    flopy.mf6.ModflowIms(sim, complexity="MODERATE")
    gwf = flopy.mf6.ModflowGwf(sim, modelname="gwf", newtonoptions="NEWTON")
    flopy.mf6.ModflowGwfdis(gwf, nlay=1, nrow=grid["nrow"], ncol=grid["ncol"], delr=grid["cell_m"], delc=grid["cell_m"],
                            top=top, botm=top - P["thickness_m"], idomain=idomain, xorigin=grid["x_origin"],
                            yorigin=grid["y_origin_top"] - grid["nrow"] * grid["cell_m"], length_units="METERS")
    flopy.mf6.ModflowGwfic(gwf, strt=top - 2.0)
    flopy.mf6.ModflowGwfnpf(gwf, k=P["k_m_per_day"], icelltype=1)
    flopy.mf6.ModflowGwfsto(gwf, sy=P["sy"], ss=P["ss"], iconvert=1, transient={0: True})
    flopy.mf6.ModflowGwfrcha(gwf, recharge={i: rech[i] for i in range(len(days))})
    riv = {}
    for i, m in enumerate(months):
        q = q_u.iloc[i]
        spd = []
        for s in streams.itertuples():
            depth = 0.3 * max(float(q.get(str(s.uid), 0.0)), 0.001) ** 0.4 * min(1.0, (s.up_area_km2 / 50.0) ** 0.3 + 0.1)
            width = max(1.0, 2.5 * s.up_area_km2 ** 0.3)
            cond = P["riverbed_k_m_per_day"] * s.length_m * width / P["riverbed_thick_m"]
            spd.append(((0, s.row, s.col), s.bed_elev_m + depth, cond, s.bed_elev_m))
        riv[i] = spd
    flopy.mf6.ModflowGwfriv(gwf, stress_period_data=riv)
    if len(wells):
        wel = {i: [((0, w.row, w.col), -getattr(w, f"m{m.month:02d}_m3_per_day")) for w in wells.itertuples()]
               for i, m in enumerate(months)}
        flopy.mf6.ModflowGwfwel(gwf, stress_period_data=wel)
    flopy.mf6.ModflowGwfoc(gwf, head_filerecord="gwf.hds", budget_filerecord="gwf.cbc",
                           saverecord=[("HEAD", "LAST"), ("BUDGET", "LAST")])
    sim.write_simulation(silent=True)
    print("MODFLOW 6 input written to", ws)


if __name__ == "__main__":
    a = sys.argv[1:]
    export(int(a[0]) if a else 1652, float(a[1]) if len(a) > 1 else 250.0)
