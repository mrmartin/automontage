"""Measures scored against the two goals of the work.

    1. more water held in the basin  -> water stored in soils and wetlands, groundwater, reservoirs
       and recharge aquifers (mm over the basin; 1 mm = area in km2 / 1000 mil. m3)
    2. small streams no drier than they were -> dry days a year on streams of order 1 and 2,
       against the dry days of the same streams in 1961-1990 of the historical run

    python -m voda.model.goals reference          # historical run: reference base flow, dry days, storage
    python -m voda.model.goals obs                # each measure under the observed climate 1986-2025
    python -m voda.model.goals future [workers]   # each measure in 2031-2070 of the selected climate models
    python -m voda.model.goals tables             # data/results/tables/goals_*.csv

The flow of rivers at the reporting profiles stays in project.py (measures_obs, measures_future).
"""
from __future__ import annotations

import sys
import time as _time

import numpy as np
import pandas as pd

from . import core, project, reachflow, route, scenarios
from .basin import Basin

OUT = project.RES / "goals"
TAB = project.RES / "tables"
GOUT = ("runoff", "quick", "base", "aet", "recharge", "soil_mm", "uz", "lz")
REF = ("1961-01-01", "1990-12-31")
PARTS = ("soil", "groundwater", "reservoirs", "aquifers")
FLUX = ("aet", "runoff", "quick", "base", "recharge")


def _dates(p: str):
    a, b = p.split("-")
    return f"{a}-01-01", f"{b}-12-31"


def storage(basin: Basin, res: dict, human: dict | None) -> pd.DataFrame:
    """Water held in the basin day by day, mm over the basin, by store."""
    A = basin.area.sum()
    w = (basin.area / A).astype(np.float32)
    d = dict(soil=w @ res["soil_mm"],                       # soils, wetlands and ponds (detention)
             groundwater=w @ res["lz"] + w @ res["uz"])      # both groundwater stores and the fast store above them
    r = res["route"]
    rv = r["res_v"]
    if human is not None and "res_t0" in human and rv.shape[0]:
        rv = rv * (np.arange(rv.shape[1])[None, :] >= np.asarray(human["res_t0"])[:, None])   # not yet built: empty
    d["reservoirs"] = rv.sum(0) / (A * 1e3) if rv.shape[0] else np.zeros(len(res["time"]))
    aq = np.zeros(len(res["time"]))
    if human is not None and r["aq_h"].shape[0]:
        par = human["aq_par"]
        aq = (r["aq_h"].astype(np.float64) * (par[:, route.A_AREA] * 1e6 * par[:, route.A_SY])[:, None]).sum(0) / (A * 1e3)
    d["aquifers"] = aq
    df = pd.DataFrame(d, index=res["time"]).astype(np.float64)
    df["total"] = df.sum(1)
    return df


def _score(basin, res, human, periods, reaches, rattrs, base_ref, ref_dry, forcing=None):
    """One row per period: storage, fluxes and small-stream drying of a run. Returns (rows, storage, reach stats)."""
    st = reachflow.reach_statistics(basin, res, reaches, rattrs, {p: _dates(p) for p in periods},
                                    base_ref_units=base_ref)
    sto = storage(basin, res, human)
    t = res["time"]
    w = (basin.area / basin.area.sum()).astype(np.float32)
    P = basin.P if forcing is None else forcing["P"]
    flux = pd.DataFrame({k: w @ res[k] for k in FLUX}, index=t)
    flux["p"] = w @ P
    rows = []
    for p in periods:
        a, b = _dates(p)
        s = sto.loc[a:b]
        row = dict(period=p)
        for c in PARTS + ("total",):
            row[f"store_{c}"] = s[c].mean()
        ymin = s.total.groupby(s.index.year).min()
        row["store_low"] = ymin.mean()                       # low point of the year, mean over the years
        row["store_low5"] = ymin.nsmallest(5).mean()         # the five driest years
        ny = len(s) / 365.25
        for k in FLUX + ("p",):
            row[f"{k}_mm"] = flux[k].loc[a:b].sum() / ny
        row.update(reachflow.drying_summary(st, ref_dry, reaches, p))
        rows.append(row)
    return rows, sto, st


def _inputs():
    re = pd.read_parquet(project.ROOT / "data/model/reaches.parquet")
    ra = pd.read_parquet(project.ROOT / "data/model/reach_attrs.parquet")
    base_ref = np.load(project.ROOT / "data/model/reach_base_ref.npy")
    hr = pd.read_parquet(OUT / "hist_reaches.parquet")
    ref_dry = pd.DataFrame({"dry_days": hr["1961-1990:dry_days"]})
    if "1961-1990:dry_base" in hr:
        ref_dry["dry_base"] = hr["1961-1990:dry_base"]
    return re, ra, base_ref, ref_dry


def reference():
    """Historical run: the reference base flow of every unit, dry days of every reach, storage through time."""
    OUT.mkdir(parents=True, exist_ok=True)
    theta = project.load_theta()
    b = Basin("1960-01-01", "2025-12-31")
    warm = b.run(theta, tslice=slice(0, 3653))["state"]
    h = project.present_system(b, history=True)
    res = b.run(theta, human=project._routing(h), outputs=GOUT, class_yield=True, state=warm)
    base_ref = reachflow.reference_base(res["base"], res["time"], REF)
    np.save(project.ROOT / "data/model/reach_base_ref.npy", base_ref.astype(np.float32))
    re = pd.read_parquet(project.ROOT / "data/model/reaches.parquet")
    ra = pd.read_parquet(project.ROOT / "data/model/reach_attrs.parquet")
    periods = ("1961-1990", "1991-2020", "2011-2025", "2015-2019")
    st = reachflow.reach_statistics(b, res, re, ra, {p: _dates(p) for p in periods}, base_ref_units=base_ref)
    st.index.name = "rid"
    st.to_parquet(OUT / "hist_reaches.parquet")
    rows, sto, _ = _score(b, res, h, periods, re, ra, base_ref,
                          pd.DataFrame({"dry_days": st["1961-1990:dry_days"], "dry_base": st["1961-1990:dry_base"]}))
    sto.resample("MS").mean().round(3).to_parquet(OUT / "hist_storage_m.parquet")
    pd.DataFrame(rows).assign(climate="hist", measure="history").to_parquet(OUT / "hist_scores.parquet")
    print("reference done")


def run_sets(b, theta, tag, sets, periods, forcing=None, state=None, qmean=None, qdesign=None, keep=False, meta=None):
    """Baseline (today's system) and each measure set, scored on the two goals. Returns the rows."""
    re, ra, base_ref, ref_dry = _inputs()
    h0 = project.present_system(b)
    if forcing is not None:
        h0["use_scale"] = np.ones(len(forcing["time"]))
    base = b.run(theta, human=project._routing(h0), outputs=GOUT, forcing=forcing, class_yield=True, state=state)
    if forcing is not None:
        base["time"] = forcing["time"]
    if qmean is None:
        qmean = base["q"].mean(1)
    if qdesign is None:
        tt = base["time"]
        dsel = (tt.year >= 1991) & (tt.year <= 2020)
        qdesign = pd.DataFrame(base["q"][:, dsel].T, index=tt[dsel]).resample("MS").mean().values.T
    out = []

    def add(name, r, human):
        rows, sto, st = _score(b, r, human, periods, re, ra, base_ref, ref_dry, forcing)
        for x in rows:
            out.append(dict(climate=tag, measure=name, **(meta or {}), **x))
        if keep:
            st.astype(np.float32).to_parquet(OUT / f"{tag}__{name}_reaches.parquet")
            sto.resample("MS").mean().round(3).to_parquet(OUT / f"{tag}__{name}_storage_m.parquet")

    add("baseline", base, h0)
    for name, ms in sets.items():
        s = scenarios.make(b, theta, ms, human=h0, qmean=qmean, qdesign=qdesign)
        kw = s.run_kwargs()
        if set(ms) <= project.ROUTING_ONLY:
            r = b.run(theta, outputs=GOUT, forcing=forcing, generated=base, **kw)
            r["class_yield"] = base["class_yield"]
        else:
            r = b.run(theta, outputs=GOUT, forcing=forcing, class_yield=True, state=state, **kw)
        if forcing is not None:
            r["time"] = forcing["time"]
        add(name, r, s.human)
        del r
        print(tag, name, flush=True)
    return out


def obs(sets=None):
    OUT.mkdir(parents=True, exist_ok=True)
    theta = project.load_theta()
    b = Basin("1986-01-01", "2025-12-31")
    t0 = _time.time()
    rows = run_sets(b, theta, "obs", project.MEASURE_SETS if sets is None else sets, ("1991-2020", "2011-2025", "2015-2019"),
                    keep=True)
    pd.DataFrame(rows).to_parquet(OUT / "obs_scores.parquet")
    print("goals obs done", round(_time.time() - t0), "s")


POND_DEPTH_M = 1.0                     # ASSUMED mean depth of new ponds and wetlands (Czech fishponds: about 1.2 m)
WIN = ("2031-01-01", "2070-12-31")      # ten years for the measures to settle, then 2041-2070


def _future_one(args):
    model, scen = args
    from . import future
    tag = f"fut_{model}_{scen}"
    f_out = OUT / f"{tag}_scores.parquet"
    if f_out.exists():
        return tag, "skip"
    theta = project.load_theta()
    b = Basin("1971-01-01", "1971-12-31", load_forcing=False)
    C = future.Climate(b.units)
    f = C.forcing(model, scen)
    del C
    t = f["time"]
    i0, i1 = int(np.searchsorted(t, pd.Timestamp(WIN[0]))), int(np.searchsorted(t, pd.Timestamp(WIN[1]))) + 1
    b.time, b.month = t, f["month"]
    re, ra, base_ref, ref_dry = _inputs()
    # 1971-2030 with today's system: the state at the start of the window and the design flows of the new
    # reservoirs; 1991-2020 is run once more with full output, as a check of the model climate against the
    # observed one (its reservoirs start from their initial filling in 1991)
    h0 = project.present_system(b)
    h0["use_scale"] = np.ones(len(t))
    hr = project._routing(h0)
    ia, ib = int(np.searchsorted(t, pd.Timestamp("1991-01-01"))), int(np.searchsorted(t, pd.Timestamp("2021-01-01")))
    s91 = b.run(theta, human=hr, forcing=f, tslice=slice(0, ia))["state"]
    chk = b.run(theta, human=hr, outputs=GOUT, forcing=f, tslice=slice(ia, ib), class_yield=True, state=s91)
    rows0, _, _ = _score(b, chk, h0, ("1991-2020",), re, ra, base_ref, ref_dry, dict(P=f["P"][:, ia:ib]))
    del chk
    meta = dict(model=model, scenario=scen)
    rows = [dict(climate=tag, measure="baseline", **meta, **x) for x in rows0]
    pre = b.run(theta, human=hr, forcing=f, tslice=slice(0, i0))
    tp = t[:i0]
    qmean = pre["q"].mean(1)
    dsel = (tp.year >= 1981) & (tp.year <= 2010)
    qdesign = pd.DataFrame(pre["q"][:, dsel].T, index=tp[dsel]).resample("MS").mean().values.T
    state = pre["state"].copy()
    del pre
    f2 = {k: np.ascontiguousarray(f[k][:, i0:i1]) for k in ("P", "T", "PET")}
    f2["time"], f2["month"] = t[i0:i1], f["month"][i0:i1]
    del f
    b.time, b.month = f2["time"], f2["month"]
    rows += run_sets(b, theta, tag, project.FUTURE_SETS, ("2041-2070",), forcing=f2, state=state, qmean=qmean,
                     qdesign=qdesign, meta=meta)
    pd.DataFrame(rows).to_parquet(f_out)
    return tag, "ok"


def future_runs(n_workers=2):
    from concurrent.futures import ProcessPoolExecutor
    OUT.mkdir(parents=True, exist_ok=True)
    sel = pd.read_csv(project.RES / "measure_models.csv")
    jobs = [(r.model, r.scenario) for r in sel.itertuples()]
    t0 = _time.time()
    with ProcessPoolExecutor(n_workers) as ex:
        for tag, st in ex.map(_future_one, jobs):
            print(tag, st, round(_time.time() - t0), "s", flush=True)


KEYS = ("store_total", "store_soil", "store_groundwater", "store_reservoirs", "store_aquifers", "store_low", "store_low5",
        "small:dry_days", "o1:dry_days", "o2:dry_days", "small:dry90_km", "small:dry30_km", "small:worse_km",
        "o2:dry90_km", "aet_mm", "runoff_mm", "quick_mm", "base_mm", "recharge_mm")


def tables():
    """goals_reference.csv: where the basin stood and stands. goals_measures.csv: what each measure changes."""
    b = Basin("1981-01-01", "1981-12-31", load_forcing=False)
    mm = b.area.sum() / 1000.0                            # mil. m3 per mm over the basin
    fr = b.attrs["frac"]
    pond_km2 = 0.01 * float(((fr[:, core.CROP] + fr[:, core.CROP_DRAINED] + fr[:, core.GRASS]) * b.area).sum())
    pond_mil_m3 = pond_km2 * POND_DEPTH_M                 # km2 x m = mil. m3
    hist = pd.read_parquet(OUT / "hist_scores.parquet")
    obs_ = pd.read_parquet(OUT / "obs_scores.parquet")
    fut = [pd.read_parquet(f) for f in sorted(OUT.glob("fut_*_scores.parquet"))]
    fut = pd.concat(fut, ignore_index=True) if fut else pd.DataFrame(columns=obs_.columns)
    ref = hist[hist.period == "1961-1990"].iloc[0]
    # ---- reference states
    rows = []
    for x in hist.to_dict("records"):
        rows.append(dict(case="history", period=x["period"], **{k: x[k] for k in KEYS}))
    for x in obs_[obs_.measure == "baseline"].to_dict("records"):
        rows.append(dict(case="today's system, observed climate", period=x["period"], **{k: x[k] for k in KEYS}))
    fb = fut[fut.measure == "baseline"]
    for per, g in fb.groupby("period"):
        for stat, fn in (("median", np.median), ("min", np.min), ("max", np.max)):
            rows.append(dict(case=f"today's system, six climate models ({stat})", period=per,
                             **{k: float(fn(g[k].values)) for k in KEYS}))
    r = pd.DataFrame(rows)
    r["store_total_mil_m3"] = r.store_total * mm
    r.round(2).to_csv(TAB / "goals_reference.csv", index=False)
    # ---- measures: change against the baseline of the same climate and period
    gap_days = lambda base: base["small:dry_days"] - ref["small:dry_days"]
    out = []

    def delta(df, case):
        for (clim, per), g in df.groupby(["climate", "period"]):
            base = g[g.measure == "baseline"]
            if not len(base):
                continue
            base = base.iloc[0]
            for x in g[g.measure != "baseline"].to_dict("records"):
                d = dict(measure=x["measure"], case=case, climate=clim, period=per)
                for k in KEYS:
                    d["d_" + k.replace(":", "_")] = x[k] - base[k]
                # the water standing in new ponds is not in the model's stores (only their detention is)
                d["d_store_ponds_mil_m3"] = pond_mil_m3 if "ponds_wetlands" in project.MEASURE_SETS[x["measure"]] else 0.0
                d["d_store_total"] += d["d_store_ponds_mil_m3"] / mm
                d["d_store_low"] += d["d_store_ponds_mil_m3"] / mm
                for k in ("soil", "groundwater", "reservoirs", "aquifers"):
                    d[f"d_store_{k}_mil_m3"] = d[f"d_store_{k}"] * mm
                d["d_store_mil_m3"] = d["d_store_total"] * mm
                d["d_store_low_mil_m3"] = d["d_store_low"] * mm
                # share of the extra dry days since 1961-1990 that the measure takes back (negative: adds to them)
                d["drying_undone_pct"] = -100.0 * d["d_small_dry_days"] / gap_days(base) if gap_days(base) > 1 else np.nan
                # share of the loss of stored water since 1961-1990 that the measure puts back
                d["store_regained_pct"] = 100.0 * d["d_store_total"] / (ref["store_total"] - base["store_total"]) \
                    if ref["store_total"] - base["store_total"] > 1 else np.nan
                out.append(d)

    delta(obs_, "observed climate")
    delta(fut[fut.period == "2041-2070"], "climate model")
    d = pd.DataFrame(out)
    d.round(3).to_csv(TAB / "goals_measures_runs.csv", index=False)
    num = [c for c in d.columns if c.startswith("d_") or c.endswith("_pct")]
    o = d[d.case == "observed climate"].drop(columns=["climate"]).assign(stat="value")
    f = d[d.case == "climate model"]
    parts = [o]
    for stat in ("median", "min", "max"):
        if len(f):
            parts.append(f.groupby(["measure", "period"])[num].agg(stat).reset_index().assign(case="six climate models", stat=stat))
    t = pd.concat(parts, ignore_index=True)
    t = t[["measure", "case", "period", "stat"] + num]
    t.round(3).to_csv(TAB / "goals_measures.csv", index=False)
    print(r.round(1).to_string())
    print(t[(t.period == "2011-2025")].round(2)[["measure", "d_store_mil_m3", "d_store_low_mil_m3", "store_regained_pct",
          "d_small_dry_days", "drying_undone_pct", "d_small_dry90_km", "d_small_worse_km"]].to_string())


if __name__ == "__main__":
    a = sys.argv[1:]
    cmd = a[0] if a else "obs"
    if cmd == "reference":
        reference()
    elif cmd == "obs":
        obs()
    elif cmd == "future":
        future_runs(int(a[1]) if len(a) > 1 else 2)
    elif cmd == "tables":
        tables()
