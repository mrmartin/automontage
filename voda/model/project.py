"""Simulation experiments: history, future baseline, interventions.

    python -m voda.model.project hist                 # 1961-2025 observed climate: natural and actual system
    python -m voda.model.project measures_obs         # each measure under the observed climate 1991-2025
    python -m voda.model.project future [n_workers]   # every available CMIP6 model x scenario, present system
    python -m voda.model.project measures_future      # measures under a spread of climate models
    python -m voda.model.project collect              # ensemble tables for the report

Per run the following is stored (data/results/runs/<name>/):
  units.parquet     per unit and period: mean flow, summer flow, Q355, mean annual 7-day minimum,
                    runoff, precipitation, PET, actual ET, recharge
  gauges_m.parquet  monthly mean discharge at every gauge unit
  basin_y.parquet   yearly basin water balance (area-weighted) and mean temperature
  res_y.parquet     yearly minimum filling and shortage of each reservoir
"""
from __future__ import annotations

import json
import sys
import time as _time
from pathlib import Path

import numpy as np
import pandas as pd

from . import human as hum
from . import params, scenarios
from .basin import Basin

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "data/results"
RUNS = RES / "runs"
PERIODS = {"1961-1990": (1961, 1990), "1981-2010": (1981, 2010), "1991-2020": (1991, 2020),
           "2011-2025": (2011, 2025), "2021-2050": (2021, 2050), "2041-2070": (2041, 2070),
           "2071-2100": (2071, 2100)}
OUTPUTS = ("runoff", "aet", "recharge", "base")
ROUTING_ONLY = {"nm_storage", "new_reservoirs", "lapv_all", "rules_conserve", "danube_2", "danube_4", "skim_mar",
                "demand_minus20", "irrigation_growth", "dukovany_new"}
MEASURE_SETS = {
    **{m: [m] for m in scenarios.MEASURES},
    "storage_all": ["nm_storage", "new_reservoirs", "rules_conserve"],
    "landscape_all": ["drain_block", "soil_health", "landcover", "ponds_wetlands"],
    "transfers_all": ["danube_4", "skim_mar"],
    "all_improvements": ["nm_storage", "new_reservoirs", "rules_conserve", "drain_block", "soil_health", "landcover",
                         "ponds_wetlands", "danube_4", "skim_mar", "demand_minus20"],
}


def load_theta() -> np.ndarray:
    f = ROOT / "data/model/calib/theta.json"
    if f.exists():
        d = json.loads(f.read_text())
        return np.array([d["theta"].get(n, df) for n, df in zip(params.NAMES, params.DEFAULT)])
    print("WARNING: no calibrated parameters found - using defaults")
    return params.DEFAULT


def _min7(q, years, yidx):
    """Lowest 7-day mean flow of each year, (N, n_years). Year by year, to keep memory low."""
    out = np.zeros((q.shape[0], len(years)), np.float32)
    for j, yy in enumerate(years):
        i = np.where(yidx == yy)[0]
        i0, i1 = max(i[0] - 6, 0), i[-1] + 1
        c = np.cumsum(q[:, i0:i1], axis=1, dtype=np.float64)
        out[:, j] = ((c[:, 7:] - c[:, :-7]) / 7.0).min(1)
    return out


def summarise(basin: Basin, res: dict, forcing: dict | None = None, periods=PERIODS) -> dict:
    t = res["time"]
    yr, mon = t.year.values, t.month.values
    q = res["q"]
    P = basin.P if forcing is None else forcing["P"]
    PET = basin.PET if forcing is None else forcing["PET"]
    T = basin.T if forcing is None else forcing["T"]
    cols = {}
    years_all = np.unique(yr)
    full = [y for y in years_all if (yr == y).sum() >= 365]
    m7 = _min7(q, full, yr)
    for name, (a, b) in periods.items():
        m = (yr >= a) & (yr <= b)
        if m.sum() < 0.9 * 365.25 * (b - a + 1):
            continue
        qq = q[:, m]
        cols[f"{name}:q_mean"] = qq.mean(1)
        cols[f"{name}:q_summer"] = qq[:, np.isin(mon[m], (6, 7, 8, 9))].mean(1)
        cols[f"{name}:q355"] = np.quantile(qq, 1 - 355 / 365.25, axis=1)
        cols[f"{name}:q_min7"] = m7[:, [(y >= a) and (y <= b) for y in full]].mean(1)
        ny = m.sum() / 365.25
        for o in OUTPUTS:
            if o in res:
                cols[f"{name}:{o}_mm"] = res[o][:, m].sum(1) / ny
        cols[f"{name}:p_mm"] = P[:, m].sum(1) / ny
        cols[f"{name}:pet_mm"] = PET[:, m].sum(1) / ny
        cols[f"{name}:t"] = T[:, m].mean(1)
    units = pd.DataFrame({k: np.asarray(v, np.float32) for k, v in cols.items()})
    units.insert(0, "uid", res["idx"])
    guid = np.unique(basin.gauges.uid.values)
    out_uid = np.where(basin.down < 0)[0]
    keep = np.unique(np.r_[guid, out_uid[np.argsort(-basin.area_up[out_uid])[:3]]])
    ym = pd.PeriodIndex.from_fields(year=yr, month=mon, freq="M")
    gm = pd.DataFrame(q[keep].T, index=t).groupby(ym).mean().astype(np.float32)
    gm.columns = [str(k) for k in keep]
    w = (basin.area / basin.area.sum()).astype(np.float32)
    by = {"p_mm": w @ P, "pet_mm": w @ PET}
    for o in OUTPUTS:
        if o in res:
            by[f"{o}_mm"] = w @ res[o]
    basin_y = pd.DataFrame(by, index=t).groupby(yr).sum()
    basin_y["t"] = pd.Series(w @ T, index=t).groupby(yr).mean()
    out = dict(units=units, gauges_m=gm, basin_y=basin_y)
    r = res["route"]
    if r["res_v"].shape[0]:
        out["res_v_min_y"] = pd.DataFrame(r["res_v"].T, index=t).groupby(yr).min()
        out["res_rel_min7_y"] = pd.DataFrame(_min7(r["res_rel"].astype(np.float64), full, yr).T, index=full)
    out["unmet_mil_m3"] = float(r["unmet"].sum() / 1e6)
    if r["link_q"].shape[0]:
        out["link_y"] = pd.DataFrame(r["link_q"].T, index=t).groupby(yr).mean()
    return out


def save(name: str, s: dict, meta: dict | None = None):
    d = RUNS / name
    d.mkdir(parents=True, exist_ok=True)
    for k, v in s.items():
        if isinstance(v, pd.DataFrame):
            v.columns = [str(c) for c in v.columns]
            v.to_parquet(d / f"{k}.parquet")
    m = dict(meta or {})
    m["unmet_mil_m3"] = s.get("unmet_mil_m3")
    (d / "meta.json").write_text(json.dumps(m, indent=1, default=str))


USE_CASE = dict(wells="central")      # history of water use in the historical run (human.use_tables)


def present_system(basin, history=False, use=None):
    """Today's system; history=True: reservoirs appear in their year and water use follows its history."""
    h = hum.build(basin)
    if not history:
        h["use_scale"] = np.ones(len(basin.time))
        h["res_t0"] = np.zeros_like(h["res_t0"])
    else:
        h["hist"] = hum.use_tables(basin, h, basin.time, **(USE_CASE if use is None else use))
    return h


def _routing(h):
    return {k: v for k, v in h.items() if isinstance(v, np.ndarray) or k == "hist"}


# ---------------------------------------------------------------- experiments
def hist():
    theta = load_theta()
    b = Basin("1960-01-01", "2025-12-31")
    t0 = _time.time()
    # the forcing starts in 1960: run the first ten years once to fill the slow groundwater store
    warm = b.run(theta, tslice=slice(0, 3653))["state"]
    nat = b.run(theta, outputs=OUTPUTS, state=warm)
    save("hist_natural", summarise(b, nat), dict(kind="hist", system="none"))
    act = b.run(theta, human=_routing(present_system(b, history=True)), outputs=OUTPUTS, generated=nat)
    save("hist_actual", summarise(b, act), dict(kind="hist", system="historical development"))
    # daily series at gauges for validation
    for nm, r in (("natural", nat), ("actual", act)):
        b.gauge_series(r).astype(np.float32).to_parquet(RES / f"hist_gauges_daily_{nm}.parquet")
    rt = present_system(b)["res_table"]
    pd.DataFrame(act["route"]["res_v"].T, index=act["time"], columns=rt.name.values).astype(np.float32) \
        .to_parquet(RES / "hist_reservoir_volume_daily.parquet")
    print("hist done", round(_time.time() - t0), "s")


FUTURE_SETS = {k: v for k, v in MEASURE_SETS.items() if k in scenarios.MEASURES or k == "all_improvements"}


def _measure_runs(b, theta, tag, forcing=None, sets=MEASURE_SETS, meta=None, outputs=OUTPUTS, save_baseline=True):
    """Baseline (present system) + each measure set; returns nothing, saves runs."""
    h0 = present_system(b)
    if forcing is not None:
        h0["use_scale"] = np.ones(len(forcing["time"]))
    base = b.run(theta, human=_routing(h0), outputs=outputs, forcing=forcing)
    if forcing is not None:
        base["time"] = forcing["time"]
    if save_baseline:
        save(f"{tag}__baseline", summarise(b, base, forcing), dict(meta or {}, measures=[]))
    qmean = base["q"].mean(1)
    # design period for new reservoirs: 1991-2020 of the observed climate, 1981-2010 of a climate model
    tt = base["time"]
    dsel = (tt.year >= 1991) & (tt.year <= 2020) if forcing is None else (tt.year >= 1981) & (tt.year <= 2010)
    qdesign = pd.DataFrame(base["q"][:, dsel].T, index=tt[dsel]).resample("MS").mean().values.T
    for name, ms in sets.items():
        s = scenarios.make(b, theta, ms, human=h0, qmean=qmean, qdesign=qdesign)
        kw = s.run_kwargs()
        gen = base if set(ms) <= ROUTING_ONLY else None
        r = b.run(theta, outputs=outputs, forcing=forcing, generated=gen, **kw)
        if forcing is not None:
            r["time"] = forcing["time"]
        save(f"{tag}__{name}", summarise(b, r, forcing), dict(meta or {}, measures=ms, notes=s.notes))
    return base


def measures_obs():
    theta = load_theta()
    b = Basin("1986-01-01", "2025-12-31")
    t0 = _time.time()
    _measure_runs(b, theta, "obs", meta=dict(kind="measures_obs"))
    print("measures_obs done", round(_time.time() - t0), "s")


def _future_one(args):
    model, scen, with_measures = args
    from . import future
    tag = f"{model}_{scen}"
    done = RUNS / f"fut_{tag}__baseline" / "meta.json"
    if done.exists() and not with_measures:
        return tag, "skip"
    theta = load_theta()
    b = Basin("1971-01-01", "1971-12-31", load_forcing=False)
    C = future.Climate(b.units)
    f = C.forcing(model, scen)
    del C
    b.time, b.month = f["time"], f["month"]
    meta = dict(kind="future", model=model, scenario=scen)
    if with_measures:
        # flows only (keeps memory low); the baseline of the ensemble run is kept as it is
        _measure_runs(b, theta, f"fut_{tag}", forcing=f, meta=meta, sets=FUTURE_SETS, outputs=("runoff",),
                      save_baseline=not done.exists())
    else:
        h0 = present_system(b)
        r = b.run(theta, human=_routing(h0), outputs=OUTPUTS, forcing=f)
        r["time"] = f["time"]
        save(f"fut_{tag}__baseline", summarise(b, r, f), dict(meta, measures=[]))
    return tag, "ok"


def future_runs(n_workers=2, with_measures=False, pairs=None):
    from concurrent.futures import ProcessPoolExecutor
    from . import future
    av = future.available() if pairs is None else pairs
    jobs = [(r.model, r.scenario, with_measures) for r in av.itertuples()]
    print(len(jobs), "model-scenario runs", flush=True)
    t0 = _time.time()
    with ProcessPoolExecutor(n_workers) as ex:
        for tag, st in ex.map(_future_one, jobs):
            print(tag, st, round(_time.time() - t0), "s", flush=True)


# ---------------------------------------------------------------- collecting results
STATS = ("q_mean", "q_summer", "q355", "q_min7")


def _profiles(b: Basin) -> pd.DataFrame:
    """Reporting profiles: gauges draining at least 300 km2 plus the domain outlet."""
    g = b.gauges[b.gauges.area_km2 >= 300][["id", "name", "river", "area_km2", "uid"]].copy()
    out = int(np.argmax(b.area_up))
    g = pd.concat([g, pd.DataFrame([dict(id="outlet", name="Morava below the Dyje (domain outlet)", river="Morava",
                                         area_km2=float(b.area_up[out]), uid=out)])], ignore_index=True)
    return g.drop_duplicates("uid").reset_index(drop=True)


def select_models(n=6) -> pd.DataFrame:
    """Model-scenario pairs spanning the ensemble spread of the change in summer flow at the outlet (2041-2070)."""
    b = Basin("1981-01-01", "1981-12-31", load_forcing=False)
    out = int(np.argmax(b.area_up))
    rows = []
    for d in sorted(RUNS.glob("fut_*__baseline")):
        m = json.loads((d / "meta.json").read_text())
        u = pd.read_parquet(d / "units.parquet").set_index("uid")
        rows.append(dict(model=m["model"], scenario=m["scenario"],
                         dq=float(u.loc[out, "2041-2070:q_summer"] / u.loc[out, "1981-2010:q_summer"] - 1)))
    df = pd.DataFrame(rows).sort_values("dq").reset_index(drop=True)
    pick = np.unique(np.round(np.linspace(0, len(df) - 1, min(n, len(df)))).astype(int))
    sel = df.iloc[pick]
    sel.to_csv(RES / "measure_models.csv", index=False)
    return sel


def collect():
    b = Basin("1981-01-01", "1981-12-31", load_forcing=False)
    prof = _profiles(b)
    prof.to_csv(RES / "profiles.csv", index=False)
    pu = prof.uid.values
    # ---- future baseline ensemble
    fut, bal, uni = [], [], {}
    for d in sorted(RUNS.glob("fut_*__baseline")):
        m = json.loads((d / "meta.json").read_text())
        u = pd.read_parquet(d / "units.parquet").set_index("uid")
        for c in u.columns:
            per, st = c.split(":")
            if st in STATS:
                fut.append(pd.DataFrame(dict(model=m["model"], scenario=m["scenario"], period=per, stat=st, uid=pu,
                                             value=u.loc[pu, c].values)))
                if per != "1981-2010":
                    ref = u[f"1981-2010:{st}"].values
                    uni.setdefault((m["scenario"], per, st), []).append(
                        np.where(ref > 1e-6, u[c].values / np.maximum(ref, 1e-6) - 1, np.nan))
        by = pd.read_parquet(d / "basin_y.parquet")
        by["model"], by["scenario"] = m["model"], m["scenario"]
        bal.append(by.reset_index(names="year"))
    if fut:
        pd.concat(fut, ignore_index=True).merge(prof[["uid", "name", "river"]], on="uid").to_parquet(RES / "future_profiles.parquet")
        pd.concat(bal, ignore_index=True).to_parquet(RES / "future_basin_yearly.parquet")
        cols = {}
        for (sc, per, st), arrs in uni.items():
            a = np.array(arrs) * 100
            for qn, qv in (("p10", 10), ("p50", 50), ("p90", 90)):
                cols[f"{sc}:{per}:{st}:{qn}"] = np.nanpercentile(a, qv, axis=0).astype(np.float32)
            cols[f"{sc}:{per}:{st}:n"] = np.full(a.shape[1], len(arrs), np.float32)
        pd.DataFrame(cols).assign(uid=np.arange(b.n)).to_parquet(RES / "future_units_change_pct.parquet")
    # ---- measures: effect relative to the baseline with the same climate
    rows, unit_tabs = [], {}
    for d in sorted(RUNS.glob("*__baseline")):
        tag = d.name[: -len("__baseline")]
        u0 = pd.read_parquet(d / "units.parquet").set_index("uid")
        m0 = json.loads((d / "meta.json").read_text())
        for dd in sorted(RUNS.glob(f"{tag}__*")):
            ms = dd.name.split("__", 1)[1]
            if ms == "baseline":
                continue
            u1 = pd.read_parquet(dd / "units.parquet").set_index("uid")
            for c in u0.columns:
                per, st = c.split(":")
                if st not in STATS:
                    continue
                rows.append(pd.DataFrame(dict(climate=tag, model=m0.get("model", "observed"), scenario=m0.get("scenario", "observed"),
                                              measure=ms, period=per, stat=st, uid=pu, base=u0.loc[pu, c].values,
                                              value=u1.loc[pu, c].values)))
            if tag == "obs":
                for st in ("q355", "q_summer", "q_mean"):
                    c = f"1991-2020:{st}"
                    unit_tabs[f"{ms}:{st}"] = (u1[c].values - u0[c].values).astype(np.float32)
    if rows:
        df = pd.concat(rows, ignore_index=True).merge(prof[["uid", "name", "river"]], on="uid")
        df["delta"] = df.value - df.base
        df.to_parquet(RES / "measures_profiles.parquet")
    if unit_tabs:
        pd.DataFrame(unit_tabs).assign(uid=np.arange(b.n)).to_parquet(RES / "measures_units_obs_delta.parquet")
    print("collected:", len(fut) and len(bal), "future runs;", len(rows), "measure tables")


def reaches_hist():
    """Flow statistics of every mapped stream reach for three periods of the observed climate."""
    from . import reachflow
    theta = load_theta()
    b = Basin("1960-01-01", "2025-12-31")
    warm = b.run(theta, tslice=slice(0, 3653))["state"]
    h = _routing(present_system(b, history=True))
    res = b.run(theta, human=h, outputs=("runoff", "quick", "base"), class_yield=True, state=warm)
    re = pd.read_parquet(ROOT / "data/model/reaches.parquet")
    ra = pd.read_parquet(ROOT / "data/model/reach_attrs.parquet")
    periods = {"1961-1990": ("1961-01-01", "1990-12-31"), "1991-2020": ("1991-01-01", "2020-12-31"),
               "2011-2025": ("2011-01-01", "2025-12-31"), "2015-2019": ("2015-01-01", "2019-12-31")}
    st = reachflow.reach_statistics(b, res, re, ra, periods, ref_period=("1961-01-01", "1990-12-31"))
    st.index.name = "rid"
    st.to_parquet(RES / "reach_stats_hist.parquet")
    print("reach statistics written", st.shape)


def _main():
    a = sys.argv[1:]
    cmd = a[0] if a else "hist"
    if cmd == "hist":
        hist()
    elif cmd == "measures_obs":
        measures_obs()
    elif cmd == "future":
        future_runs(int(a[1]) if len(a) > 1 else 2)
    elif cmd == "measures_future":
        sel = pd.read_csv(RES / "measure_models.csv")
        future_runs(int(a[1]) if len(a) > 1 else 2, with_measures=True, pairs=sel)
    elif cmd == "select_models":
        print(select_models(int(a[1]) if len(a) > 1 else 6))
    elif cmd == "collect":
        collect()
    elif cmd == "reaches":
        reaches_hist()


if __name__ == "__main__":
    _main()
