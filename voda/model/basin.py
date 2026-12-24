"""Assemble data and run the model for the Morava/Dyje basin."""
from __future__ import annotations

from pathlib import Path

import os

import numpy as np
import pandas as pd

from . import core, params, pheno, route

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "data/model"
OBS = ROOT / "data/interim/obs"


class Basin:
    """Static description of the basin plus forcing; `run` executes one simulation."""

    def __init__(self, start="1961-01-01", end="2025-12-31", forcing: dict | None = None, load_forcing=True):
        import xarray as xr
        u = pd.read_parquet(MODEL / "units.parquet").sort_values("uid").reset_index(drop=True)
        a = pd.read_parquet(MODEL / "unit_attrs.parquet").sort_values("uid").reset_index(drop=True)
        self.units = u.merge(a, on="uid")
        self.n = len(u)
        self.down = u.down.values.astype(np.int32)
        self.order = np.argsort(u["rank"].values).astype(np.int32)
        self.area = u.area_km2.values.astype(np.float64)
        self.area_up = u.area_up_km2.values
        self.time = pd.date_range(start, end, freq="D")
        self.month = (self.time.month.values - 1).astype(np.int64)
        self.phenology = True      # vegetation season follows temperature (pheno.py); False = fixed calendar
        # vegetation history (crop mix, yields, canopy density): factors on kc and interception
        # by unit, class, year and month, 1 = the 1981-2010 mean (voda/prep/veg_history.py).
        # None = vegetation held at that mean. Years outside the table use its first / last slab;
        # the last slab is the mean of the final ten years (used for all future years).
        self.veg = None
        self.veg_years = None
        self.dfrac = None          # change of land-cover shares against today by unit, class and year
        self.landuse = True        # False = land cover held at today's shares
        vf = MODEL / "veg_history.npz"
        if vf.exists():
            z = np.load(vf)
            self.veg, self.veg_years = z["factor"], z["years"]
            self.dfrac = z["dfrac"] if "dfrac" in z else None
        geo = self.units.hgr_group.map(params.GEO_OF)
        # units outside Czechia have no HGR: take the group of the nearest unit that has one
        if geo.isna().any():
            from scipy.spatial import cKDTree
            ok = geo.notna().values
            t = cKDTree(self.units.loc[ok, ["x", "y"]].values)
            geo[~ok] = geo[ok].values[t.query(self.units.loc[~ok, ["x", "y"]].values)[1]]
        fr = self.units[["f_forest", "f_grass", "f_crop", "f_crop_drained", "f_builtup", "f_water"]].values.copy()
        fr[fr.sum(1) == 0, 1] = 1.0
        fr = fr / fr.sum(1, keepdims=True)
        if "awc_mm" not in self.units:
            print("WARNING: soil water capacity raster not processed yet - using 150 mm everywhere")
            self.units["awc_mm"] = 150.0
        self.attrs = dict(
            frac=fr, awc_mm=self.units.awc_mm.values, geo=geo.values.astype(int),
            quat_frac=np.clip(self.units.quat_km2.values / self.units.area_km2.values, 0, 1),
            river_len_m=np.nan_to_num(self.units.river_len_m.values, nan=1000.0),
        )
        if forcing is not None:
            self.P, self.T, self.PET = forcing["P"], forcing["T"], forcing["PET"]
        elif load_forcing:
            ds = xr.open_dataset(MODEL / "forcing.nc").sel(time=slice(start, end))
            assert (ds.unit.values == u.uid.values).all()
            self.P = np.ascontiguousarray(ds.P.values, np.float32)
            self.T = np.ascontiguousarray(ds["T"].values, np.float32)
            self.PET = np.ascontiguousarray(ds.PET.values, np.float32)
            alt = os.environ.get("VODA_PET")          # test another evaporative demand: (unit, day from 1960) array
            if alt:
                t0 = (pd.Timestamp(start) - pd.Timestamp("1960-01-01")).days
                self.PET = np.ascontiguousarray(np.load(alt, mmap_mode="r")[:, t0:t0 + self.PET.shape[1]], np.float32)
            ds.close()
        self.gauges = pd.read_parquet(MODEL / "gauges.parquet")
        self.gauges = self.gauges[self.gauges.uid >= 0].reset_index(drop=True)
        self._upstream_cache = {}

    # ---- network helpers -------------------------------------------------
    def upstream_mask(self, uids) -> np.ndarray:
        """Boolean mask of all units upstream of (and including) the given units."""
        m = np.zeros(self.n, bool)
        m[np.asarray(list(uids), int)] = True
        for u in self.order[::-1]:          # downstream first
            d = self.down[u]
            if d >= 0 and m[d]:
                m[u] = True
        return m

    def accumulate(self, x: np.ndarray) -> np.ndarray:
        """Sum a per-unit quantity over everything upstream (inclusive)."""
        acc = np.array(x, float)
        for u in self.order:
            d = self.down[u]
            if d >= 0:
                acc[d] += acc[u]
        return acc

    def reservoir_control(self) -> np.ndarray:
        """Share of each unit's upstream area lying above a dam."""
        res = (self.units.reservoir.fillna("") != "").values
        ctrl = np.zeros(self.n)
        for u in self.order:
            if res[u]:
                ctrl[u] = self.area_up[u]
            d = self.down[u]
            if d >= 0:
                ctrl[d] += ctrl[u]
        return ctrl / self.area_up

    # ---- simulation ------------------------------------------------------
    def run(self, theta=None, human: dict | None = None, outputs=("runoff",), sel: np.ndarray | None = None,
            state=None, forcing=None, attrs=None, class_yield=False, par_override=None, tslice=None,
            generated: dict | None = None, veg=None):
        """Run generation + routing.

        sel: optional boolean mask of units to simulate (must be closed upstream).
        tslice: optional slice into the time axis.
        veg: vegetation-history factors (N,K,ny,12) replacing self.veg; False = hold vegetation constant.
        generated: result of an earlier run with the same land set-up and forcing; its runoff is
                   reused and only the routing (reservoirs, use, transfers) is recomputed.
        Returns dict with 'q' (N,nt) m3/s, requested generation outputs (N,nt), routing extras, 'state'.
        """
        theta = params.DEFAULT if theta is None else theta
        attrs = self.attrs if attrs is None else attrs
        a = params.build(theta, attrs)
        if par_override:
            a.update(par_override)
        P, T, PET = (self.P, self.T, self.PET) if forcing is None else (forcing["P"], forcing["T"], forcing["PET"])
        month = self.month if forcing is None or "month" not in forcing else forcing["month"]
        ts = slice(None) if tslice is None else tslice
        idx = np.arange(self.n) if sel is None else np.where(sel)[0]
        if sel is None:                          # views, no copies (the future runs hold 130 years)
            P, T, PET = P[:, ts], T[:, ts], PET[:, ts]
        else:
            P, T, PET = P[idx][:, ts], T[idx][:, ts], PET[idx][:, ts]
        month = month[ts]
        if a.get("mx") is None:             # measures given for the whole basin at once (snow_p[9:12])
            a["mx"] = np.zeros((self.n, core.N_MX), np.float32)
            a["mx"][:, :3] = a["snow_p"][9:12]
        nt = P.shape[1]
        n = len(idx)
        want = [core.OUT_NAMES.index(o) for o in outputs]
        mask = np.zeros(len(core.OUT_NAMES), np.bool_)
        mask[want] = True
        mask[core.O_RUNOFF] = True
        out = np.zeros((len(core.OUT_NAMES), n, nt), np.float32) if len(want) > 1 or True else None
        st = core.initial_state(n, a["smax"][idx]) if state is None else state.copy()
        if st.shape[1] < 2 * core.K_CLASSES + 5:                  # state saved before the valley-floor store existed
            st = np.hstack([st, np.zeros((n, 2 * core.K_CLASSES + 5 - st.shape[1]), np.float32)])
        # vegetation season: monthly tables read at a temperature-shifted position (pheno.py)
        Tall = self.T if forcing is None else forcing["T"]
        key = (id(Tall), Tall.shape)
        if getattr(self, "_tb_key", None) != key:
            self._tb_key, self._tb = key, (self.area / self.area.sum()).astype(Tall.dtype) @ Tall
        time_all = self.time if forcing is None or "time" not in forcing else forcing["time"]
        tb = self._tb[ts] if self.phenology else None
        kc_t = pheno.daily_table(a["kc"], time_all[ts], tb)
        imax_t = pheno.daily_table(a["imax"], time_all[ts], tb)
        day = np.arange(nt, dtype=month.dtype)
        veg = self.veg if veg is None else veg
        fr = np.asarray(a["frac"][idx], np.float32)
        if veg is None or veg is False:
            veg_a, vidx = np.ones((n, core.K_CLASSES, 1), np.float32), np.zeros(nt, np.int64)
            frac_a = np.ascontiguousarray(fr[:, :, None])
        else:
            tt = time_all[ts]
            yi = np.clip(tt.year.values - int(self.veg_years[0]), 0, veg.shape[2] - 1)
            vidx = (yi * 12 + tt.month.values - 1).astype(np.int64)
            veg_a = np.ascontiguousarray(veg[idx].reshape(n, core.K_CLASSES, -1), np.float32)
            frac_a = np.repeat(fr[:, :, None], veg.shape[2], axis=2)
            if self.dfrac is not None and self.landuse:
                d = self.dfrac[idx].copy()
                # arable land: shared between plain and tile-drained cropland in the unit's own proportion
                cr = fr[:, core.CROP] + fr[:, core.CROP_DRAINED]
                sd = np.where(cr > 0, fr[:, core.CROP_DRAINED] / np.maximum(cr, 1e-9), 0.0)
                d[:, core.CROP_DRAINED] = d[:, core.CROP] * sd[:, None]
                d[:, core.CROP] *= (1 - sd)[:, None]
                frac_a = np.clip(frac_a + d, 0.0, None)
                frac_a /= frac_a.sum(1, keepdims=True)
            frac_a = np.ascontiguousarray(frac_a, np.float32)
        args = (np.ascontiguousarray(P), np.ascontiguousarray(T), np.ascontiguousarray(PET), day,
                frac_a, a["smax"][idx], a["beta"][idx], a["lp"][idx], kc_t, imax_t, a["ddf"][idx],
                a["imperv"], a["snow_p"], a["k0"][idx], a["uzl"][idx], a["k1"][idx], a["cperc"][idx], a["k2"][idx],
                a["k3"][idx], a["fslow"][idx], a["kd"][idx], a["fd"][idx], a["loss"][idx], a["rip"][idx], a["rcap"][idx],
                a["mx"][idx], veg_a, vidx)
        cls = None
        if generated is not None:
            out[core.O_RUNOFF] = generated["runoff"]
            for o in outputs:
                if o in generated:
                    out[core.OUT_NAMES.index(o)] = generated[o]
            st = generated["state"]
        elif class_yield:
            cls = np.zeros((n, core.K_CLASSES, nt), np.float32)
            core.run_units_classes(*args, st, out, mask, cls)
        else:
            core.run_units(*args, st, out, mask)
        # routing on the sub-network
        remap = -np.ones(self.n, np.int32)
        remap[idx] = np.arange(n, dtype=np.int32)
        down = np.where(self.down[idx] >= 0, remap[np.clip(self.down[idx], 0, None)], -1).astype(np.int32)
        order = remap[self.order[np.isin(self.order, idx)]] if sel is not None else self.order
        h = route.empty_human(n, nt) if human is None else human
        w = self.area[idx] / self.area[idx].sum()
        r = route.run_route(order.astype(np.int32), down, self.area[idx], out[core.O_RUNOFF], a["kch"][idx], month,
                            (PET * w[:, None]).sum(0) * 1.05, (P * w[:, None]).sum(0), h)
        res = dict(q=r["q"], idx=idx, state=st, route=r, time=self.time[ts])
        res["runoff"] = out[core.O_RUNOFF]
        for o in outputs:
            res[o] = out[core.OUT_NAMES.index(o)]
        if cls is not None:
            res["class_yield"] = cls
        return res

    def gauge_series(self, res: dict, gauges: pd.DataFrame | None = None) -> pd.DataFrame:
        """Simulated discharge at gauges (date x gauge id)."""
        g = self.gauges if gauges is None else gauges
        remap = -np.ones(self.n, int)
        remap[res["idx"]] = np.arange(len(res["idx"]))
        cols = {}
        for r in g.itertuples():
            j = remap[r.uid]
            if j < 0:
                continue
            q = res["q"][j].astype(np.float64)
            if r.frac_local < 1.0:
                q = q - (1.0 - r.frac_local) * res["runoff"][j] * self.area[r.uid] / 86.4
            cols[r.id] = np.clip(q, 0, None)
        return pd.DataFrame(cols, index=res["time"])


def load_obs_q(start=None, end=None) -> pd.DataFrame:
    q = pd.read_parquet(OBS / "q_daily.parquet")
    extra = OBS / "q_daily_extra.parquet"       # foreign gauges (eHYD), same wide layout
    if extra.exists():
        q = q.join(pd.read_parquet(extra), how="outer")
    return q.loc[start:end]
