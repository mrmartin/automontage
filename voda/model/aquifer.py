"""Deep groundwater under the surface model, solved with MODFLOW 6.

    python -m voda.model.aquifer dump      # history once more, monthly recharge / base flow / storage per unit
    python -m voda.model.aquifer memory    # how long boreholes and springs remember, against the model's stores

The surface model keeps groundwater in two linear stores per unit; the slower one empties with a
time constant of about 320 days everywhere. This module tests whether real aquifers remember longer.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import params, project
from .basin import Basin

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data/cache"
TAB = ROOT / "data/results/tables"
START = "1961-01-01"


def mf6_exe() -> str:
    for c in (os.environ.get("MF6_EXE"), "/opt/mf6env/bin/mf6", shutil.which("mf6")):
        if c and Path(c).exists():
            return c
    raise SystemExit("MODFLOW 6 not found: run tools/install_mf6.sh")


def history(b: Basin | None = None, outputs=("runoff", "recharge", "base", "lz")):
    """Natural generation run of the fitted model (no reservoirs, no use)."""
    b = b or Basin("1960-01-01", "2025-12-31")
    theta = project.load_theta()
    warm = b.run(theta, tslice=slice(0, 3653))["state"]
    nat = b.run(theta, outputs=outputs, state=warm)
    nat["warm"] = warm
    return b, theta, nat


def dump():
    b, theta, nat = history()
    a = params.build(theta, b.attrs)
    t = nat["time"]
    ym = t.to_period("M")
    keep = t >= START
    out = {}
    for k in ("runoff", "recharge", "base"):
        out[k] = pd.DataFrame(nat[k][:, keep].T, index=t[keep]).groupby(ym[keep]).sum().T.values.astype(np.float32)   # mm/month
    out["lz"] = pd.DataFrame(nat["lz"][:, keep].T, index=t[keep]).groupby(ym[keep]).mean().T.values.astype(np.float32)
    months = pd.period_range(START, t[-1], freq="M").to_timestamp()
    np.savez_compressed(CACHE / "aq_hist.npz", months=months.values, geo=np.asarray(b.attrs["geo"]), fslow=a["fslow"], k2=a["k2"],
                        k3=a["k3"], area_km2=b.units.area_km2.values, **out)
    print("saved", {k: v.shape for k, v in out.items()}, "geo groups", params.GEO_GROUPS)


CELL = 500.0


def grid(cell=CELL):
    """Basin grid in EPSG:3035: unit of each cell, ground level, stream length and bed level per cell."""
    f = CACHE / f"aq_grid_{int(cell)}.npz"
    if f.exists():
        return dict(np.load(f, allow_pickle=False))
    import geopandas as gpd
    import rasterio
    import shapely
    from rasterio import features
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, reproject

    ug = gpd.read_file(ROOT / "data/model/units.gpkg", engine="pyogrio")[["uid", "geometry"]].to_crs(3035)
    x0, y0, x1, y1 = ug.total_bounds
    x0, y1 = np.floor(x0 / cell) * cell, np.ceil(y1 / cell) * cell
    ncol, nrow = int(np.ceil((x1 - x0) / cell)), int(np.ceil((y1 - y0) / cell))
    tr = from_origin(x0, y1, cell, cell)
    uid = features.rasterize(((g, int(u)) for g, u in zip(ug.geometry, ug.uid)), out_shape=(nrow, ncol), transform=tr,
                             fill=-1, dtype="int32")
    top = np.zeros((nrow, ncol), np.float32)
    with rasterio.open(ROOT / "data/interim/grids/dem_30m.tif") as src:
        reproject(rasterio.band(src, 1), top, dst_transform=tr, dst_crs="EPSG:3035", resampling=Resampling.average)
    rg = gpd.read_file(ROOT / "data/model/reaches.gpkg", engine="pyogrio").to_crs(3035)
    rp = pd.read_parquet(ROOT / "data/model/reaches.parquet").set_index("rid")
    L = np.zeros((nrow, ncol)); EL = np.zeros((nrow, ncol)); ORD = np.zeros((nrow, ncol), np.int8)
    step = cell / 8
    for rid, geom in zip(rg.rid.values, rg.geometry.values):
        ln = geom.length
        if ln <= 0 or rid not in rp.index:
            continue
        n = max(int(ln / step), 1)
        d = (np.arange(n) + 0.5) / n
        pts = shapely.get_coordinates(shapely.line_interpolate_point(geom, d, normalized=True))
        cc = ((pts[:, 0] - x0) / cell).astype(int); rr = ((y1 - pts[:, 1]) / cell).astype(int)
        ok = (rr >= 0) & (rr < nrow) & (cc >= 0) & (cc < ncol)
        eu, ed = rp.elev_up_m[rid], rp.elev_down_m[rid]
        np.add.at(L, (rr[ok], cc[ok]), ln / n)
        np.add.at(EL, (rr[ok], cc[ok]), (eu + (ed - eu) * d[ok]) * ln / n)
        np.maximum.at(ORD, (rr[ok], cc[ok]), int(rp.strahler[rid]))
    bed = np.where(L > 0, EL / np.maximum(L, 1e-9), np.nan).astype(np.float32)
    out = dict(uid=uid, top=top, stream_m=L.astype(np.float32), bed=bed, order=ORD, x0=x0, y1=y1, cell=cell)
    np.savez_compressed(f, **out)
    return out


# transmissivity (m2/day) and storage coefficient by rock group; starting values from textbook ranges
PRIOR = {"crystalline": (5.0, 0.010), "flysch": (2.0, 0.008), "neogene": (30.0, 0.05), "culm": (5.0, 0.010),
         "cretaceous_perm": (150.0, 0.03), "quaternary": (500.0, 0.12)}
SEEP = 0.1          # 1/day: groundwater reaching the ground surface leaves at once
THICK = 100.0       # nominal thickness; only transmissivity and storage coefficient matter (confined form)
WORK = CACHE / "mf6"


def cell_fields(par: dict, g=None, z=None, b=None):
    """Transmissivity, storage and drain conductance per cell from the rock group of its unit."""
    g = g or grid()
    z = z or np.load(CACHE / "aq_hist.npz")
    uid = g["uid"]; act = uid >= 0
    u = np.where(act, uid, 0)
    geo = z["geo"][u]
    quat = np.load(CACHE / "aq_quat.npy")[u]
    T = np.zeros(uid.shape); S = np.zeros(uid.shape)
    for i, nm in enumerate(params.GEO_GROUPS):
        T[geo == i], S[geo == i] = par[nm]
    T = (1 - quat) * T + quat * par["quaternary"][0]
    S = (1 - quat) * S + quat * par["quaternary"][1]
    area = float(g["cell"]) ** 2
    cstr = 12.0 * T * g["stream_m"].astype(float) ** 2 / area          # hillslope draining to the stream inside the cell
    return act, T, S, cstr


def build(par: dict, tag: str, g=None, z=None, months=None):
    """Write and run the MODFLOW 6 model; returns heads (nper, nrow, ncol) at the end of each month."""
    import flopy
    g = g or grid()
    z = z or np.load(CACHE / "aq_hist.npz")
    act, T, S, cstr = cell_fields(par, g, z)
    uid = g["uid"]; nrow, ncol = uid.shape; cell = float(g["cell"])
    u = np.where(act, uid, 0)
    mon = pd.DatetimeIndex(z["months"])
    days = mon.days_in_month.values.astype(float)
    # recharge to the deep store: the slow share of the surface model's recharge, volume kept per unit
    ncell = np.bincount(uid[act], minlength=len(z["geo"]))
    scale = np.where(ncell > 0, z["area_km2"] * 1e6 / np.maximum(ncell * cell * cell, 1.0), 0.0)
    r_u = z["recharge"] * (z["fslow"] * scale)[:, None] / 1000.0 / days[None, :]            # m/day, unit x month
    ws = WORK / tag
    if ws.exists():
        shutil.rmtree(ws)
    ws.mkdir(parents=True)
    sim = flopy.mf6.MFSimulation(sim_name="aq", sim_ws=str(ws), exe_name=mf6_exe())
    nper = len(mon) + 1
    flopy.mf6.ModflowTdis(sim, nper=nper, perioddata=[(1.0, 1, 1.0)] + [(d, 1, 1.0) for d in days], time_units="DAYS")
    flopy.mf6.ModflowIms(sim, complexity="SIMPLE", linear_acceleration="BICGSTAB", outer_maximum=100, inner_maximum=200,
                         outer_dvclose=1e-3, inner_dvclose=1e-4, rcloserecord=[10.0, "STRICT"])
    gwf = flopy.mf6.ModflowGwf(sim, modelname="aq", save_flows=False)
    top = g["top"].astype(float)
    flopy.mf6.ModflowGwfdis(gwf, nlay=1, nrow=nrow, ncol=ncol, delr=cell, delc=cell, top=top, botm=top - THICK,
                            idomain=act.astype(int), length_units="METERS")
    flopy.mf6.ModflowGwfnpf(gwf, icelltype=0, k=np.where(act, T / THICK, 1.0))
    flopy.mf6.ModflowGwfsto(gwf, iconvert=0, ss=np.where(act, S / THICK, 1e-5), steady_state={0: True}, transient={1: True})
    flopy.mf6.ModflowGwfic(gwf, strt=top)
    rr, cc = np.where(act)
    drn = [((0, int(r), int(c)), float(top[r, c]), SEEP * cell * cell) for r, c in zip(rr, cc)]
    sr, sc = np.where(act & (cstr > 0))
    drn += [((0, int(r), int(c)), float(min(g["bed"][r, c], top[r, c])), float(cstr[r, c])) for r, c in zip(sr, sc)]
    flopy.mf6.ModflowGwfdrn(gwf, stress_period_data={0: drn}, maxbound=len(drn))
    mean = r_u[:, :360].mean(1)
    rch = {0: {"filename": "rch_000.bin", "binary": True, "data": np.where(act, mean[u], 0.0)}}
    for k in range(len(mon)):
        rch[k + 1] = {"filename": f"rch_{k + 1:03d}.bin", "binary": True, "data": np.where(act, r_u[u, k], 0.0)}
    flopy.mf6.ModflowGwfrcha(gwf, recharge=rch)
    flopy.mf6.ModflowGwfoc(gwf, head_filerecord="aq.hds", saverecord=[("HEAD", "LAST")])
    sim.write_simulation(silent=True)
    ok, _ = sim.run_simulation(silent=True)
    if not ok:
        raise RuntimeError(f"MODFLOW 6 did not converge: see {ws}/mfsim.lst")
    hf = flopy.utils.HeadFile(str(ws / "aq.hds"))
    h = hf.get_alldata()[:, 0].astype(np.float32)
    h[:, ~act] = np.nan
    for f in ws.glob("rch_*.bin"):
        f.unlink()
    (ws / "aq.hds").unlink()
    return h


def discharge(h, par, g=None, z=None):
    """Groundwater leaving to streams and to the surface, mm per month and unit, from the heads."""
    g = g or grid()
    z = z or np.load(CACHE / "aq_hist.npz")
    act, T, S, cstr = cell_fields(par, g, z)
    uid = g["uid"]; cell = float(g["cell"]); top = g["top"]
    bed = np.where(cstr > 0, np.minimum(np.nan_to_num(g["bed"], nan=0.0), top), 0.0)
    days = pd.DatetimeIndex(z["months"]).days_in_month.values
    n = len(z["geo"]); ui = uid[act]
    out = np.zeros((n, h.shape[0] - 1), np.float32)
    for k in range(1, h.shape[0]):
        hk = h[k]
        q = cstr * np.clip(hk - bed, 0, None) + SEEP * cell * cell * np.clip(hk - top, 0, None)     # m3/day
        out[:, k - 1] = np.bincount(ui, weights=q[act], minlength=n) * days[k - 1]
    return out / (z["area_km2"][:, None] * 1e6) * 1000.0


def slow_outflow(b, theta, nat):
    """Daily outflow of the surface model's slow store (mm/day), rebuilt from its recharge."""
    from .core import K_CLASSES
    a = params.build(theta, b.attrs)
    f, k3 = a["fslow"].astype(np.float64), a["k3"].astype(np.float64)
    lz2 = nat["warm"][:, 2 * K_CLASSES + 2].astype(np.float64).copy()
    rech = nat["recharge"]
    b2 = np.empty(rech.shape, np.float32)
    for i in range(rech.shape[1]):
        lz2 += rech[:, i] * f
        q = k3 * lz2
        b2[:, i] = q
        lz2 -= q
    return b2


def couple(b, theta, nat, d_month, b2=None):
    """Replace the slow store's outflow by the aquifer's and route again with reservoirs and water use.
    d_month: (units, months from 1961) mm per month. Returns daily flow at the gauges."""
    t = nat["time"]
    b2 = slow_outflow(b, theta, nat) if b2 is None else b2
    mi = (t.year - 1961) * 12 + t.month - 1
    ok = mi >= 0
    new = nat["runoff"].copy()
    has = d_month.sum(1) > 0                      # units too small to hold a grid cell keep their store
    D = d_month[:, mi[ok]] / t.days_in_month.values[ok][None, :]
    new[np.ix_(has, np.where(ok)[0])] += (D - b2[:, ok])[has]
    np.clip(new, 0, None, out=new)
    gen = dict(nat); gen["runoff"] = new
    h = project.present_system(b, history=True)
    r = b.run(theta, human=project._routing(h), outputs=("runoff",), generated=gen)
    return b.gauge_series(r).loc[START:]


def wells(h, g=None):
    """Simulated head at the cells of the observation boreholes against measured levels (monthly anomalies)."""
    from . import validate as V
    g = g or grid()
    from pyproj import Transformer
    z = np.load(CACHE / "aq_hist.npz"); mon = pd.DatetimeIndex(z["months"])
    gw = pd.read_parquet(V.OBS / "gw_monthly.parquet").reindex(mon)
    st = pd.read_parquet(V.OBS / "stations_gw.parquet").set_index("id")
    st = st.loc[[c for c in gw.columns if c in st.index]]
    st = st[st.type == "bore"]
    x, y = Transformer.from_crs(4326, 3035, always_xy=True).transform(st.lon.values, st.lat.values)
    c = ((x - float(g["x0"])) / float(g["cell"])).astype(int); r = ((float(g["y1"]) - y) / float(g["cell"])).astype(int)
    an = lambda v: v - v.groupby(v.index.month).transform("mean")      # noqa: E731
    rows = []
    for sid, ri, ci in zip(st.index, r, c):
        if not (0 <= ri < h.shape[1] and 0 <= ci < h.shape[2]) or g["uid"][ri, ci] < 0:
            continue
        o = gw[sid].loc["1966":].dropna()
        if len(o) < 360:
            continue
        sm = pd.Series(h[1:, ri, ci], index=mon).reindex(o.index)
        oa, sa = an(o), an(sm)
        rows.append(dict(id=sid, uid=int(g["uid"][ri, ci]), geo=params.GEO_GROUPS[z["geo"][g["uid"][ri, ci]]], rho=oa.corr(sa, method="spearman"),
                         sd_obs=float(oa.std()), sd_sim=float(sa.std()), stream_m=float(g["stream_m"][ri, ci])))
    return pd.DataFrame(rows)


TAUS = np.array([1, 2, 3, 4, 6, 9, 12, 18, 24, 36, 48, 72, 108, 160])        # months


def memory():
    """How long do boreholes and springs remember? Each record is compared with the surface model's
    recharge of its unit passed through one linear store, for time constants of a month to 13 years.
    Writes aq_memory.csv (by kind and rock group) and aq_memory_blocks.csv (measured level against the
    model's groundwater storage in five-year blocks, standard deviations of 1971-1990)."""
    from . import validate as V
    z = np.load(CACHE / "aq_hist.npz"); mon = pd.DatetimeIndex(z["months"]); R = z["recharge"]; LZ = z["lz"]; geo = z["geo"]
    b = Basin("2020-01-01", "2020-12-31")
    gw = pd.read_parquet(V.OBS / "gw_monthly.parquet").reindex(mon)
    st = pd.read_parquet(V.OBS / "stations_gw.parquet").set_index("id")
    st = st.loc[[c for c in gw.columns if c in st.index]]
    st["uid"] = V._locate(b, st.lon.values, st.lat.values)
    st = st[st.uid >= 0]

    def store(r, tau):
        s = np.zeros_like(r); a = np.exp(-1 / tau); x = r[:120].mean() / (1 - a)
        for i in range(len(r)):
            x = x * a + r[i]; s[i] = x
        return s
    an = lambda v: v - v.groupby(v.index.month).transform("mean")      # noqa: E731
    stores = {}
    rows, blk = [], []
    for sid, r in st.iterrows():
        o = gw[sid].loc["1966":].dropna()
        if len(o) < (360 if r.type == "bore" else 150):
            continue
        if r.uid not in stores:
            stores[r.uid] = [pd.Series(store(R[r.uid], t), index=mon) for t in TAUS]
        oa = an(o)
        cs = np.array([oa.corr(an(s_.reindex(o.index)), method="spearman") for s_ in stores[r.uid]])
        lz = pd.Series(LZ[r.uid], index=mon)
        k = int(np.nanargmax(cs))
        rows.append(dict(id=sid, kind=r.type, rock=params.GEO_GROUPS[geo[r.uid]], months=len(o), tau_months=int(TAUS[k]),
                         rho_best=cs[k], rho_model_store=oa.corr(an(lz.reindex(o.index)), method="spearman")))
        oy = o.groupby(o.index.year).mean()[o.groupby(o.index.year).size() >= 9]
        my = lz.groupby(mon.year).mean().reindex(oy.index)
        base = (oy.index >= 1971) & (oy.index <= 1990)
        if base.sum() >= 15:
            blk.append(pd.DataFrame(dict(id=sid, year=oy.index, obs=((oy - oy[base].mean()) / oy[base].std()).values,
                                         model=((my - my[base].mean()) / my[base].std()).values)))
    T = pd.DataFrame(rows)
    q = lambda p: (lambda x: x.quantile(p))      # noqa: E731
    t = T.groupby(["kind", "rock"]).agg(n=("id", "size"), tau_median=("tau_months", "median"), tau_q25=("tau_months", q(.25)),
                                        tau_q75=("tau_months", q(.75)), share_2y_or_more=("tau_months", lambda x: (x >= 24).mean()),
                                        rho_best=("rho_best", "median"), rho_model_store=("rho_model_store", "median")).round(2)
    allr = pd.DataFrame(dict(n=len(T), tau_median=T.tau_months.median(), tau_q25=T.tau_months.quantile(.25), tau_q75=T.tau_months.quantile(.75),
                             share_2y_or_more=(T.tau_months >= 24).mean(), rho_best=T.rho_best.median(),
                             rho_model_store=T.rho_model_store.median()), index=pd.MultiIndex.from_tuples([("all", "all")], names=["kind", "rock"])).round(2)
    t = pd.concat([t, allr]); t.to_csv(TAB / "aq_memory.csv")
    B = pd.concat(blk); B = B[B.year >= 1966]
    B["years"] = [f"{1961 + 5 * k}-{min(1965 + 5 * k, 2025)}" for k in (B.year - 1961) // 5]
    x = B.groupby("years").agg(measured=("obs", "median"), model=("model", "median"), objects=("id", "nunique")).round(2)
    x["measured_minus_model"] = (x.measured - x.model).round(2)
    x.to_csv(TAB / "aq_memory_blocks.csv")
    print(t.to_string()); print(x.to_string())


RUNS = CACHE / "aq_runs"


def scaled(tm=1.0, sm=1.0, base=None):
    return {k: (v[0] * float(tm), v[1] * float(sm)) for k, v in (base or PRIOR).items()}


def stage1(tag, tm=1.0, sm=1.0, par=None):
    """One solver run: outflow per unit and the borehole comparison are kept, heads are not."""
    import json
    RUNS.mkdir(exist_ok=True)
    par = par or scaled(tm, sm)
    g = grid(); z = np.load(CACHE / "aq_hist.npz")
    h = build(par, tag, g, z)
    np.save(RUNS / f"{tag}_d.npy", discharge(h, par, g, z))
    w = wells(h, g)
    w.to_parquet(RUNS / f"{tag}_wells.parquet")
    (RUNS / f"{tag}.json").write_text(json.dumps(par))
    print(tag, "wells", len(w), w.groupby("geo").agg(n=("rho", "size"), rho=("rho", "median"), sd_obs=("sd_obs", "median"),
                                                     sd_sim=("sd_sim", "median")).round(2).to_dict("index"))


def stage2(*tags):
    """Route each run through the river model and compare with the gauges."""
    from . import gaptest as G, metrics as M, validate as V
    b, theta, nat = history(outputs=("runoff", "recharge"))
    b2 = slow_outflow(b, theta, nat)
    obs = V.load_obs_q(START, "2025-12-31")
    gt = V.gauge_table(b) if hasattr(V, "gauge_table") else None
    sims = {"model": pd.read_parquet(project.RES / "hist_gauges_daily_actual.parquet").loc[START:]}
    for tag in tags:
        sims[tag] = couple(b, theta, nat, np.load(RUNS / f"{tag}_d.npy"), b2)
        sims[tag].astype(np.float32).to_parquet(RUNS / f"{tag}_gauges.parquet")
    ev = G.evaluate(b, sims)
    rows = []
    for tag, sim in sims.items():
        r = dict(case=tag)
        for nm, (a, e) in dict(cal=("1981", "2010"), early=("1962", "1980"), late=("2011", "2025")).items():
            k, kq = [], []
            for i in obs.columns:
                if i in sim:
                    o, s_ = obs[i].loc[a:e], sim[i].loc[a:e]
                    if o.notna().sum() > 3650:
                        k.append(M.kge(s_.values, o.values)); kq.append(M.kge(s_.values, o.values, transform=np.sqrt))
            r[f"kge_{nm}"] = float(np.nanmedian(k)); r[f"kge_sqrt_{nm}"] = float(np.nanmedian(kq))
        bl = G.blocks(sim, name=f"../../cache/aq_runs/{tag}_blocks.csv")
        for y in ("1991-1995", "1996-2000", "2001-2005", "2006-2010", "2011-2015", "2016-2020", "2021-2025"):
            r["blk_" + y] = float(bl.loc[y, "year"]) if y in bl.index else float(bl.set_index("years").loc[y, "year"])
        rows.append(r)
    out = ev.join(pd.DataFrame(rows).set_index("case"))
    out.to_csv(RUNS / ("stage2_" + "_".join(tags)[:60] + ".csv"))
    cols = ["mean_2011-2025", "q355_2011-2025", "kge_cal", "kge_early", "kge_late", "kge_sqrt_cal"] + [c for c in out.columns if c.startswith("blk_")]
    print(out[cols].round(3).to_string())


CASES = {"t1s1": (1, 1), "t03s1": (1 / 3, 1), "t3s1": (3, 1), "t1s3": (1, 3), "t1s03": (1, 1 / 3), "t03s3": (1 / 3, 3),
         "t3s03": (3, 1 / 3), "t01s3": (0.1, 3), "t10s03": (10, 1 / 3)}
KEY = ["Bílovice nad Svitavou", "Letovice", "Dluhonice", "Strážnice", "Židlochovice", "Ivančice", "Ladná"]


def summary():
    """One table of all solver runs (aq_test.csv) and low flow at key gauges (aq_test_gauges.csv)."""
    from . import validate as V
    rows = {}
    for f in sorted(RUNS.glob("stage2_*.csv")):
        t = pd.read_csv(f).set_index("case")
        for c, r in t.iterrows():
            rows[c] = r
    t = pd.DataFrame(rows).T
    keep = {"mean_2011-2025": "mean_flow_change", "summer_2011-2025": "summer_flow_change", "q355_2011-2025": "q355_change",
            "kge_cal": "kge_1981_2010", "kge_early": "kge_1962_1980", "kge_late": "kge_2011_2025"}
    keep.update({c: "gap_" + c[4:] for c in t.columns if c.startswith("blk_")})
    out = t[list(keep)].rename(columns=keep).astype(float)
    out.insert(0, "storage_x", [CASES.get(c, (np.nan, np.nan))[1] for c in out.index])
    out.insert(0, "transmissivity_x", [CASES.get(c, (np.nan, np.nan))[0] for c in out.index])
    for c in out.index:
        f = RUNS / f"{c}_wells.parquet"
        if f.exists():
            w = pd.read_parquet(f)
            out.loc[c, "boreholes_rho"] = w.rho.median(); out.loc[c, "boreholes_sd_ratio"] = (w.sd_sim / w.sd_obs).median()
            out.loc[c, "boreholes_n"] = len(w)
    order = ["measured", "model"] + [c for c in CASES if c in out.index]
    out = out.loc[order].round(3)
    out.to_csv(TAB / "aq_test.csv")
    b = Basin("2020-01-01", "2020-12-31"); g = b.gauges.drop_duplicates("id").set_index("id")
    obs = V.load_obs_q(START, "2025-12-31")
    sims = {"model": pd.read_parquet(project.RES / "hist_gauges_daily_actual.parquet").loc[START:]}
    sims.update({c: pd.read_parquet(RUNS / f"{c}_gauges.parquet") for c in CASES if (RUNS / f"{c}_gauges.parquet").exists()})
    q = lambda x: float(np.nanquantile(x, 1 - 355 / 365.25))      # noqa: E731
    rr = []
    for nm in KEY:
        ids = [i for i in g.index[g.name == nm] if i in obs.columns and i in sims["model"].columns]
        if not ids:
            continue
        i = ids[0]
        for a, e in (("1961", "1990"), ("2011", "2025")):
            o = obs[i].loc[a:e]; ok = o.notna().values
            if ok.sum() < 3650:
                continue
            r = dict(gauge=nm, river=g.river[i], period=f"{a}-{e}", measured=q(o))
            r.update({c: q(s_[i].loc[a:e].where(ok)) for c, s_ in sims.items()})
            rr.append(r)
    kg = pd.DataFrame(rr).round(2)
    kg.to_csv(TAB / "aq_test_gauges.csv", index=False)
    print(out.T.to_string()); print(kg.to_string())


if __name__ == "__main__":
    {"dump": dump, "grid": grid, "memory": memory, "stage1": stage1, "stage2": stage2, "summary": summary}[sys.argv[1]](*sys.argv[2:])
