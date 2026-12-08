"""Human water system for the routing model: reservoirs, abstractions, returns, transfers.

    from voda.model.human import build
    h = build(basin)            # dict accepted by Basin.run(human=h) / route.run_route

Sources are the tables in data/human/ (Povodí Moravy water-balance reports and dam pages,
see data/human/README.md). What is taken from them and what is assumed:

Reservoirs (data/human/reservoirs.csv)
  volumes, flooded area, minimum release, harmless outflow, yield QN, commissioning year: quoted.
  Operating rule: ASSUMED. PM does not publish dispatch graphs or operation records, so every
  reservoir gets the same simple rule: release max(minimum flow, QN - direct abstraction);
  water above a seasonal target level (TARGET) is released within TAU days up to the
  harmless outflow; below HEDGE of active storage the release drops to the minimum flow.
  Pumped storage (Dlouhé stráně) is a closed cycle and is left out.

Water use (major_users.csv, abstractions_*_by_year.csv; evaluated year 2025)
  Named users (>500 000 m3/yr) are placed on the network: groundwater abstractions by their
  catchment number, surface abstractions and discharges by river + river km. Monthly volumes
  are the reported ones. The rest of the sub-basin totals is spread over built-up land.
  Sewage-plant discharges also carry storm water and groundwater leaking into sewers, which
  the runoff model already produces. All discharges are therefore scaled by one factor so
  that total returns equal RETURN_FRAC of non-irrigation abstractions (printed by build()).
  Irrigation abstractions have no return. No use data exist for the Austrian and Slovak parts.

History of use: ASSUMED multiplier on all use terms (USE_HISTORY), following the national
  rise to about 1990 and the fall afterwards; 2002-2024 sub-basin totals are flat.

Transfers
  Hodonín power plant: Morava -> Teplý járek -> Kyjovka, 60 mil. m3/yr (reported) as a link.
  Dukovany: net consumption (abstraction - discharge) drawn from Mohelno.
  Small feeders (Hubenov, Svitavský náhon, Malá Bečva) are not represented.
"""
from __future__ import annotations

import re
import unicodedata
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import route

ROOT = Path(__file__).resolve().parents[2]
HUM = ROOT / "data/human"
MODEL = ROOT / "data/model"

MONTH_DAYS = np.array([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
MCOLS = [f"m{m:02d}_tis_m3" for m in range(1, 13)]
RETURN_FRAC = 0.88
# fraction of active storage aimed for, Jan..Dec (lower in autumn/winter: room for floods, refill in spring)
TARGET = np.array([0.85, 0.85, 0.92, 1.0, 1.0, 1.0, 0.97, 0.93, 0.88, 0.85, 0.85, 0.85])
TAU_DAYS = 5.0
HEDGE = 0.2
USE_HISTORY = {1950: 0.6, 1965: 1.0, 1980: 1.6, 1990: 1.8, 1995: 1.35, 2002: 1.02, 2010: 1.0, 2100: 1.0}
MORAVA_KM_AT_DOMAIN_OUTLET = 69.4     # river km of the Dyje confluence (Morava km counts from the Danube)
NEW_WELLS_FROM = 2010       # the drilling boom in the borehole records starts after this year
NEW_WELLS_SHARE = 0.8       # share of the new summer use placed by recorded new wells, rest by people (ASSUMED)
WELL_DENSITY = 300.0        # people per km2 at which the weight of a unit for private wells is halved (ASSUMED)
SKIP_RES = ("Dlouhé stráně",)
RIVER_ALIAS = {"kanal krhovice hevlin": ("Dyje", 105.0)}     # canal intake at the Krhovice weir (approx. km)
# users that are pure transfers or handled elsewhere
TRANSFER_USERS = ("převod do Teplého járku", "převod z kanálu EHO", "JE Dukovany")
RES_ALIAS = {"Dukovany": "Mohelno", "COO": "Nové Mlýny - dolní", "Štítary": "Vranov", "Vír (VN)": "Vír I",
             "Karolinka": "Karolinka", "SV Znojmo": "Znojmo"}


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", "", s).replace("–", "-")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def monthly_rate(row) -> np.ndarray:
    """Reported monthly volumes (thousand m3) -> m3/s per month; falls back to the yearly volume."""
    v = np.array([row.get(c, np.nan) for c in MCOLS], float)
    if not np.isfinite(v).all() or v.sum() <= 0:
        v = np.full(12, float(row["year_tis_m3"]) / 365.25) * MONTH_DAYS
    return v * 1e3 / (MONTH_DAYS * 86400.0)


# ---------------------------------------------------------------- reservoirs
def reservoirs(basin) -> pd.DataFrame:
    """Reservoir table matched to model units (one per unit; the unit outlet is the dam)."""
    r = pd.read_csv(HUM / "reservoirs.csv")
    u = basin.units
    by_name = {_norm(n): i for i, n in zip(u.uid, u.reservoir.fillna("")) if n}
    rows = []
    for x in r.itertuples():
        if any(x.name.startswith(s) for s in SKIP_RES):
            continue
        uid = by_name.get(_norm(x.name), -1)
        how = "name"
        if uid < 0 and np.isfinite(x.lon) and np.isfinite(x.catchment_area_km2):
            # dam inside a unit: accept if it controls most of what the unit drains
            d2 = (u.lon - x.lon) ** 2 * 0.43 + (u.lat - x.lat) ** 2
            for cand in np.argsort(d2.values)[:6]:
                if 0.7 < x.catchment_area_km2 / basin.area_up[cand] < 1.4 and u.reservoir.fillna("")[cand] == "":
                    uid, how = int(cand), "area"
                    break
        if uid < 0:
            continue
        nz = lambda v, d=0.0: d if not np.isfinite(v) else float(v)
        vd = nz(x.dead_storage_mil_m3)
        vs = vd + nz(x.active_storage_mil_m3)
        vf = vs + nz(x.flood_ctrl_storage_mil_m3)
        vm = max(nz(x.total_volume_mil_m3), vf + nz(x.flood_unctrl_storage_mil_m3), vf * 1.02 + 1e-3)
        qa = nz(x.mean_inflow_qa_m3s, basin.area_up[uid] * 0.005)
        rows.append(dict(
            name=x.name, uid=uid, how=how, year=nz(x.year_commissioned, 1900.0),
            vdead=vd * 1e6, vsup=vs * 1e6, vflood=vf * 1e6, vmax=vm * 1e6, area_ha=nz(x.flooded_area_ha),
            qmin=nz(x.min_release_m3s), qn=nz(x.augmented_outflow_qn_m3s, np.nan),
            qsafe=nz(x.harmless_outflow_m3s, 10.0 * qa), qa=qa, draw_ls=nz(x.drinking_abstraction_ls)))
    out = pd.DataFrame(rows).drop_duplicates("uid").reset_index(drop=True)
    return out


# ---------------------------------------------------------------- locating users
class RiverKm:
    """Place a point given as (river name, river km) on the unit network using named reaches."""

    def __init__(self, basin):
        r = pd.read_parquet(MODEL / "reaches.parquet", columns=["rid", "name", "tok_id", "uid", "length_m", "up_area_km2"])
        r = r[r.name.notna() & (r.name != "")].copy()
        r["key"] = r.name.map(_norm)
        self.sub = basin.units.subbasin.values
        self.tok = {}
        for (key, tok), g in r.groupby(["key", "tok_id"]):
            g = g.sort_values("up_area_km2", ascending=False)
            km = (g.length_m.cumsum() - g.length_m / 2).values / 1e3
            self.tok.setdefault(key, []).append((km, g.uid.values, g.length_m.sum() / 1e3))

    def locate(self, river, km, sub_basin) -> int:
        key = _norm(river)
        if key in RIVER_ALIAS:
            river, km = RIVER_ALIAS[key]
            key = _norm(river)
        cands = self.tok.get(key, [])
        if not cands and " " in key:
            cands = self.tok.get(key.split(" ")[0], [])
        if key == "morava":
            km = km - MORAVA_KM_AT_DOMAIN_OUTLET
        want = ("Dyje",) if sub_basin == "Dyje" else ("Morava", "Váh", "Morava_dolni")
        best = (-1, -1.0)
        for kms, uids, length in cands:
            if km > length + 3 or km < -1:
                continue
            uid = int(uids[np.argmin(np.abs(kms - km))])
            ok = self.sub[uid] in want or key in ("morava", "stara morava")
            if ok and length > best[1]:
                best = (uid, length)
        return best[0]


def users(basin) -> pd.DataFrame:
    """Named users of the latest edition with their unit (uid = -1 where they could not be placed)."""
    m = pd.read_csv(HUM / "major_users.csv")
    m = m[m.edition_year == m.edition_year.max()].reset_index(drop=True)
    u = basin.units
    chp = np.asarray(u.chp.astype(str).tolist())
    rk = RiverKm(basin)
    res = reservoirs(basin)
    res_by = {_norm(n): i for n, i in zip(res.name, res.uid)}
    uid, kind2 = [], []
    for x in m.itertuples():
        k, target = x.kind, -1
        if any(t in x.name for t in TRANSFER_USERS):
            k = "TRANSFER"
        elif isinstance(x.chp, str):
            hit = np.where(np.char.startswith(chp, x.chp))[0]
            if len(hit) == 0:
                hit = np.where(np.char.startswith(chp, x.chp[:12]))[0]
            target = int(hit[np.argmax(basin.area_up[hit])]) if len(hit) else -1
        else:
            if k == "POV" and x.source_type == "N":       # abstraction from a reservoir
                nm = _norm(x.name)
                for alias, rn in RES_ALIAS.items():
                    if _norm(alias) in nm:
                        target = res_by.get(_norm(rn), -1)
                        break
                else:
                    for rn, ru in res_by.items():
                        if rn in nm:
                            target = ru
                            break
                if target >= 0:
                    k = "RES"
            if target < 0 and isinstance(x.river, str) and np.isfinite(x.river_km):
                target = rk.locate(x.river, x.river_km, x.sub_basin)
        uid.append(target)
        kind2.append(k)
    m["uid"], m["kind2"] = uid, kind2
    return m


# ---------------------------------------------------------------- assembling
SECTORS = ("ps", "ind", "energy", "agr")     # public supply and sewerage, industry and other, energy, agriculture


def sector_of(x) -> str:
    """Sector of a named user (major_users.csv row)."""
    nm = x.name
    if "Závlahy" in nm or "SPÚ" in nm or "Lesy ČR" in nm:
        return "agr"
    if "Dukovany" in nm or "Elektrárna" in nm or "Teplárna" in nm:
        return "energy"
    if x.kind == "VYP":
        return "ps" if "ČOV" in nm else "ind"
    return "ps" if x.purpose == "public_supply" else "ind"


def use_history(time: pd.DatetimeIndex) -> np.ndarray:
    yrs = np.array(sorted(USE_HISTORY))
    return np.interp(time.year + (time.dayofyear - 1) / 365.25, yrs, [USE_HISTORY[y] for y in yrs])


# ---------------------------------------------------------------- history of water use
USE_HIST = HUM / "use_history"
WELLS = HUM / "wells"
# Before 1980 there are no figures: each sector rises linearly from this share of its 1980 volume in 1961. ASSUMED.
EARLY = {"ps": 0.5, "ind": 0.6, "agr": 0.15}
DUKOVANY = {1984: 0.0, 1985: 0.25, 1986: 0.75, 1987: 1.0}       # four units started 1985-1987
GARDEN_MONTHS = np.array([0, 0, 0, 0.05, 0.2, 0.25, 0.25, 0.2, 0.05, 0, 0, 0])   # share of the outdoor use by month
IND_CONSUMED = 0.1            # share of industrial water not returned at the plant (ASSUMED; national abstraction and
                              # discharge of industry differ by 0-7 % in 1980-1990)
HOUSEHOLD_LOSS = 0.2          # share of household well water not returned through septic tanks and sewers


def sector_history(years, early=None) -> pd.DataFrame:
    """Volume of each sector relative to 2025, by year: columns ps_gw, ps_sw, ps_ret, ind_gw, ind_sw, ind_ret,
    agr_gw, agr_sw, energy.

    1998-2025: Povodí Moravy area, yearly water-management reports of the ministry (quoted).
    1980-1997: the national course of the same sector, joined to the Povodí Moravy value of 1998.
    1961-1979: linear rise from EARLY x the 1980 value (assumed; no figures were found).
    """
    early = dict(EARLY, **(early or {}))
    a = pd.read_csv(USE_HIST / "abstractions_by_sector.csv")
    dis = a[(a.sector == "industry") & (a.source_type == "discharge")].groupby(["area", "year"]).volume_mil_m3.sum().unstack("year")
    a["sector"] = a.sector.replace({"public_supply": "ps", "industry": "ind", "other": "ind", "agriculture": "agr"})
    a = a[a.sector.isin(["ps", "ind", "agr"]) & a.source_type.isin(["groundwater", "surface"])]
    g = a.groupby(["area", "sector", "source_type", "year"]).volume_mil_m3.sum().unstack("year")
    yy = np.arange(1961, 2026)
    out = pd.DataFrame(index=yy, dtype=float)
    vol = {}
    for sec in ("ps", "ind", "agr"):
        for src, tag in (("groundwater", "gw"), ("surface", "sw")):
            pm = g.loc[("PM", sec, src)].dropna()
            cz = g.loc[("CZ", sec, src)].dropna()
            s = pd.Series(np.nan, index=yy)
            s.loc[pm.index] = pm.values
            first = int(pm.index.min())
            k = float(pm.loc[first]) / float(cz.loc[first])
            for y in cz.index[cz.index < first]:
                s.loc[y] = k * float(cz.loc[y])
            y80 = int(s.dropna().index.min())
            s.loc[1961] = early[sec] * float(s.loc[y80])
            vol[f"{sec}_{tag}"] = s.interpolate()
    v = pd.DataFrame(vol)
    v.attrs["note"] = "mil. m3 per year, Povodí Moravy area"
    for c in v:
        ref = float(v[c].loc[2025])
        if c == "agr_sw":       # the 2025 edition moved irrigation users to another class; the 2024 volume matches the register
            ref = float(v[c].loc[2024])
        out[c] = v[c] / ref
    out.loc[2025, "agr_sw"] = 1.0
    # returns: sewage follows the water supplied; industrial discharges follow their own reported volumes
    tot = v["ps_gw"] + v["ps_sw"]
    out["ps_ret"] = tot / float(tot.loc[2025])
    pm, czd = dis.loc["PM"].dropna(), dis.loc["CZ"].dropna()
    s = pd.Series(np.nan, index=yy)
    s.loc[pm.index] = pm.values
    first = int(pm.index.min())
    for y in czd.index[czd.index < first]:
        s.loc[y] = float(pm.loc[first]) / float(czd.loc[first]) * float(czd.loc[y])
    s.loc[1961] = early["ind"] * float(s.loc[int(s.dropna().index.min())])
    v["ind_ret"] = s.interpolate()
    out["ind_ret"] = v["ind_ret"] / float(v["ind_ret"].loc[2025])
    out["energy"] = np.interp(yy, sorted(DUKOVANY), [DUKOVANY[y] for y in sorted(DUKOVANY)])
    out = out.reindex(np.arange(min(yy.min(), int(np.min(years))), max(yy.max(), int(np.max(years))) + 1)).ffill().bfill()
    out.attrs["volumes"] = v
    return out.loc[np.asarray(years)]


def unregistered(years, case="central") -> pd.DataFrame:
    """Water lost through wells below the reporting threshold, mil. m3/yr in the Czech part of the basin:
    columns 'flat' (household supply not returned) and 'summer' (garden, pool, small farms and firms).
    case: 'central', 'low', 'high', or 'growth' = low values up to 1990 and high values in 2025 (largest
    increase the estimates allow). All of it is ESTIMATED (data/human/wells/README_wells.md)."""
    t = pd.read_csv(WELLS / "unregistered_scenarios.csv")
    yrs = np.array(sorted(t.year.unique()))
    def col(comp):
        x = t[t.component.str.startswith(comp)].set_index("year").loc[yrs]
        if case == "growth":
            v = np.where(yrs <= 1990, x.low.values, np.where(yrs >= 2025, x.high.values, x.central.values))
        else:
            v = x[case].values
        return np.interp(np.asarray(years, float), yrs, v)
    return pd.DataFrame({"flat": HOUSEHOLD_LOSS * col("a_"), "summer": col("b_") + col("c_")}, index=np.asarray(years))


def population(basin):
    """(years, people per unit and year) from data/human/population, or None."""
    f = HUM / "population" / "population_units.parquet"
    if not f.exists():
        return None
    p = pd.read_parquet(f, columns=["uid", "year", "pop"]).pivot(index="uid", columns="year", values="pop")
    p = p.reindex(np.arange(basin.n)).fillna(0.0)             # uid = position of the unit in the basin tables
    return p.columns.values.astype(int), p.values.astype(float)


def recorded_wells(basin, since=None, until=None) -> np.ndarray:
    """Water wells per unit in the borehole records of the geological survey (data/human/wells/wells_units.parquet;
    about 9 % of the wells in use, Czech part only), drilled in [since, until]."""
    w = pd.read_parquet(WELLS / "wells_units.parquet")
    w = w[(w.cls == "water_well") & w.year.notna()]
    if since is not None:
        w = w[w.year >= since]
    if until is not None:
        w = w[w.year <= until]
    return w.groupby("uid")["count"].sum().reindex(np.arange(basin.n)).fillna(0.0).values


def use_tables(basin, h, time, wells="central", early=None, sectors=True, move_people=True, verbose=False, spread="people") -> dict:
    """Water use year by year for route.run_route (h['hist']): today's use by sector (h['components'])
    times the history of each sector, the distributed part of public supply following the population,
    reservoir withdrawals taken from the river before the reservoir existed, and the wells below the
    reporting threshold.

    wells: None | 'central' | 'low' | 'high' | 'growth' (see unregistered)
    spread: 'people' = wells follow the people of each unit, damped where it is dense;
            'recorded' = the growth of the summer part since NEW_WELLS_FROM goes where new wells were recorded
    sectors=False keeps the old single multiplier (USE_HISTORY) for the registered use.
    """
    comp, res = h["components"], h["res_table"]
    yrs = np.unique(time.year)
    yi = np.searchsorted(yrs, time.year)
    n, ny = basin.n, len(yrs)
    F = sector_history(yrs, early)
    if not sectors:
        old = np.interp(yrs + 0.5, sorted(USE_HISTORY), [USE_HISTORY[y] for y in sorted(USE_HISTORY)])
        F = pd.DataFrame({c: old for c in F.columns}, index=yrs)
    u = basin.units
    cz = (u.foreign_frac.values < 0.5)
    sub_of = np.where(u.subbasin.values == "Dyje", "Dyje", "Morava")
    pop = population(basin) if move_people else None
    if pop is not None:
        py, pv = pop
        pw = np.stack([np.interp(yrs, py, pv[i]) for i in range(n)], 1) * cz[None, :]          # (ny, n)
    out = {k: np.zeros((ny, n, 12)) for k in ("sw_abs", "sw_ret", "gw_abs")}
    out["res_draw"] = np.zeros((ny, len(res), 12))
    key = {"gw_abs": "gw", "sw_abs": "sw", "sw_ret": "ret"}
    for c in SECTORS:
        for k in ("gw_abs", "sw_abs", "sw_ret"):
            col = "energy" if c == "energy" else f"{c}_{key[k]}"
            f = F[col].values if col in F else np.ones(ny)
            if c == "energy":
                f = np.ones(ny)                    # only the Dukovany withdrawal has a history (below)
            if c == "ind" and sectors:
                # industry took several times more water in the 1980s and returned it at the plant: the
                # abstraction and the discharge of today stay in place and only the consumed share of the
                # additional through-flow is taken
                f = np.ones(ny) if k == "sw_ret" else 1.0 + IND_CONSUMED * (f - 1.0)
            named = comp[c][k] - comp[c]["rest"][k]
            out[k] += f[:, None, None] * named[None]
            rest = comp[c]["rest"][k]
            if c == "ps" and pop is not None:
                # the part not tied to a named user moves with the people of each sub-basin
                for s in ("Morava", "Dyje"):
                    m = (sub_of == s) & cz
                    tot = rest[m].sum(0)                                   # (12,)
                    w = pw[:, m] / pw[:, m].sum(1, keepdims=True)
                    idx = np.where(m)[0]
                    out[k][:, idx, :] += f[:, None, None] * w[:, :, None] * tot[None, None, :]
            else:
                out[k] += f[:, None, None] * rest[None]
        f = F["energy"].values if c == "energy" else (F[f"{c}_sw"].values if f"{c}_sw" in F else np.ones(ny))
        out["res_draw"] += f[:, None, None] * comp[c]["res_draw"][None]
    # a withdrawal from a reservoir that did not exist yet was a withdrawal from the river
    for r, (uid, y0) in enumerate(zip(res.uid.values, res.year.values)):
        before = yrs < int(y0)
        if before.any() and out["res_draw"][:, r].any():
            out["sw_abs"][before, int(uid)] += out["res_draw"][before, r]
            out["res_draw"][before, r] = 0.0
    if wells:
        W = unregistered(yrs, wells)
        base = (pw if pop is not None else (u.f_builtup.values * basin.area * cz)[None].repeat(ny, 0))
        # wells are a matter of villages and suburbs: weight the people of each unit down where it is dense
        dens = base / np.maximum(basin.area[None], 1e-6)
        wt = base / (1.0 + dens / WELL_DENSITY) if pop is not None else base
        wt = wt / wt.sum(1, keepdims=True)
        rate = 1e6 / (365.25 * 86400.0)
        mon = GARDEN_MONTHS * 365.25 / MONTH_DAYS                       # monthly rate relative to the yearly mean
        summer, new = W.summer.values, np.zeros(ny)
        if spread == "recorded":
            # the increase of garden, pool and small commercial use since the drilling boom is put where the
            # survey recorded new wells (suburbs of Brno, Olomouc, Jihlava); the rest stays with the people
            new = np.maximum(summer - np.interp(NEW_WELLS_FROM, yrs, summer), 0.0) * (yrs > NEW_WELLS_FROM)
            g = recorded_wells(basin, since=NEW_WELLS_FROM + 1) * cz
            wn = NEW_WELLS_SHARE * g / g.sum() + (1.0 - NEW_WELLS_SHARE) * wt[-1]
            out["gw_abs"] += wn[None, :, None] * new[:, None, None] * rate * mon[None, None, :]
        out["gw_abs"] += wt[:, :, None] * (W.flat.values[:, None, None] * rate + (summer - new)[:, None, None] * rate * mon[None, None, :])
    out["year_index"], out["years"] = yi, yrs
    if verbose:
        sec = 365.25 * 86400.0 / 1e6
        mm = lambda a: (a * MONTH_DAYS / 365.25).sum((1, 2)) * sec
        tab = pd.DataFrame({k: mm(out[k]) for k in ("gw_abs", "sw_abs", "res_draw", "sw_ret")}, index=yrs)
        tab["net"] = tab.gw_abs + tab.sw_abs + tab.res_draw - tab.sw_ret
        print(tab.loc[[y for y in (1961, 1970, 1980, 1985, 1990, 1995, 2000, 2010, 2015, 2020, 2025) if y in tab.index]].round(1).to_string())
    return out


def generic_rule(qnorm, qmin, target=None, hedge=None) -> dict:
    """Rule arrays (route.py) of the generic rule for R reservoirs: seasonal target filling, release
    qnorm while the active storage is above the hedging level, qmin below; withdrawals never cut.
    Used where no documented or fitted rule exists."""
    qnorm, qmin = np.atleast_1d(np.asarray(qnorm, float)), np.atleast_1d(np.asarray(qmin, float))
    r = len(qnorm)
    zb = np.full((r, route.NPER, route.NZONE - 1, 12), -1.0)
    zb[:, :, 0, :] = HEDGE if hedge is None else hedge
    zq = np.zeros((r, route.NPER, route.NZONE, 12))
    zq[:, :, 0, :] = qnorm[:, None, None]
    zq[:, :, 1:, :] = qmin[:, None, None, None]
    return dict(res_target=np.tile(TARGET if target is None else target, (r, route.NPER, 1)).astype(float),
                res_zb=zb, res_zq=zq, res_zw=np.ones((r, route.NPER, route.NZONE)),
                res_tsw=np.full((r, route.NPER - 1), route.NEVER, np.int64))


RULE_KEYS = ("res_target", "res_zb", "res_zq", "res_zw", "res_tsw")


def add_release(h, i, dq, lowest=True):
    """Raise the prescribed release of reservoir i by dq (m3/s) in all rule periods: in every storage
    zone, or (lowest=False) in all but the lowest zone the rule uses, so that the saving rule of an
    almost empty reservoir stays as it is."""
    k = 1 + int((h["res_zb"][i, 0, :, 0] >= 0).sum())          # zones the rule uses
    h["res_zq"][i, :, :(route.NZONE if lowest else max(k - 1, 1)), :] += dq


def follow_withdrawals(h, draw_before):
    """After a measure changed the direct withdrawals: in a cascade the upper reservoir passes on
    what is taken from the lower one (see apply_rules), so its releases follow the change."""
    names = list(h["res_table"].name)
    for low, up in SYSTEM_LOWER.items():
        if low in names and up in h.get("rule_names", ()):
            il, iu = names.index(low), names.index(up)
            d = h["res_draw"][il] - draw_before[il]
            if np.any(d != 0):
                h["res_zq"][iu] += d[None, None, :] * h["res_zw"][iu][:, :, None]


COMPENSATION = {"Znojmo": "Vranov"}     # small reservoir below a large one, no own guaranteed flow published
CAPTURE_KM = 12.0


def _capture(basin, uid, hgr):
    """Units whose base flow a well field depletes: those of the same hydrogeological region
    within CAPTURE_KM of the well's unit (area-weighted); the unit itself if the region is unknown."""
    u = basin.units
    try:
        h = float(hgr)
    except (TypeError, ValueError):
        h = np.nan
    if np.isfinite(h):
        hq = pd.to_numeric(u.hgr_quat, errors="coerce").values
        hb = pd.to_numeric(u.hgr, errors="coerce").values
        near = np.hypot(u.x.values - u.x.values[uid], u.y.values - u.y.values[uid]) <= CAPTURE_KM * 1e3
        wq = np.where((hq == h) & near, u.quat_km2.fillna(0).values, 0.0)
        wb = np.where((hb == h) & near, u.area_km2.values, 0.0)
        w = wq if wq.sum() > 0 else wb
        if w.sum() > 0:
            i = np.where(w > 0)[0]
            return i, w[i] / w[i].sum()
    return np.array([uid]), np.array([1.0])


RULES_FILE = MODEL / "reservoir_rules.json"
QNORM_CAP = 0.5      # generic rule: the normal release is at most this share of the mean inflow
#                      (the published "augmented flow" QN refers to a profile downstream for some dams)
# lower reservoir of a system (evens out the power plant's daily peaks): passes on what the upper one releases
SYSTEM_LOWER = {"Vír II": "Vír I", "Mohelno": "Dalešice", "Znojmo": "Vranov"}


RELATIVE_RELEASE = True
SYSTEM_UPPER = {v: k for k, v in SYSTEM_LOWER.items()}


def apply_rules(h, res, rules: dict, verbose=False):
    """Replace the generic rule by the documented / fitted one (voda/prep/res_rules.py) where there is one."""
    names = list(res.name)
    h["rule_names"] = [n for n in rules if n in names]
    for name, o in rules.items():
        if name not in names:
            continue
        i = names.index(name)
        h["res_target"][i, :] = np.asarray(o["target"])
        zb, zq, zw = np.asarray(o["zb"]), np.asarray(o["zq"]), np.asarray(o["zw"])
        # The rule was fitted with the inflow scaled to close the water balance with the observed
        # outflow. The model's own inflow at the dam is 1 / inflow_factor of that, so the releases
        # are taken in the same proportion: the reservoir then fills and empties as in the fit
        # instead of running dry (or spilling) on the model's bias in the inflow.
        if RELATIVE_RELEASE:
            zq = zq / float(o.get("inflow_factor", 1.0))
        # Systems: the rule gives the release below the lower reservoir, so the upper one also
        # passes on what is withdrawn directly from the lower one.
        low = SYSTEM_UPPER.get(name)
        if low in names:
            zq = zq + h["res_draw"][names.index(low)][None, :] * np.asarray(zw)[:, None]
        k = zq.shape[0]                              # zones in the stored rule; the last one extends downwards
        h["res_zb"][i, :, :, :] = -1.0
        h["res_zb"][i, :, :k - 1, :] = zb
        h["res_zq"][i, :, :k, :] = zq
        h["res_zq"][i, :, k:, :] = zq[-1]
        h["res_zw"][i, :, :k] = zw
        h["res_zw"][i, :, k:] = zw[-1]
        h["res_par"][i, route.R_TAU] = o["tau"]
        if verbose:
            print(f"rule of {name}: fitted to {o['gauges'][0]}")
    for low, up in SYSTEM_LOWER.items():
        if low in names and up in rules and up in names:
            i = names.index(low)
            h["res_target"][i, :] = 0.9
            h["res_zb"][i, :] = -1.0
            h["res_zq"][i, :] = res.qmin.values[i]
            h["res_par"][i, route.R_TAU] = 1.0        # passes the surplus on within the day


def build(basin, tslice=None, with_reservoirs=True, with_use=True, with_links=True, verbose=False, rules="file") -> dict:
    """Arrays for route.run_route for the present-day (2025) system on the basin's time axis.

    rules: "file" = operating rules from data/model/reservoir_rules.json where available,
           "generic" = the generic rule for every reservoir, or a dict in the file's format.
    Extra keys (ignored by the router, used by scenarios): 'res_table', 'user_table'.
    """
    time = basin.time if tslice is None else basin.time[tslice]
    n, nt = basin.n, len(time)
    h = route.empty_human(n, nt)
    h = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in h.items()}
    u = basin.units
    res = reservoirs(basin)
    us = users(basin)
    h["res_table"], h["user_table"] = res, us
    cz = (u.foreign_frac.values < 0.5)
    built = u.f_builtup.values * basin.area * cz
    sub_of = np.where(u.subbasin.values == "Dyje", "Dyje", "Morava")

    res_draw = np.zeros((len(res), 12))
    if with_use:
        # every term is kept by sector, so that each sector can follow its own history (use_tables)
        comp = {s: dict(sw_abs=np.zeros((n, 12)), sw_ret=np.zeros((n, 12)), gw_abs=np.zeros((n, 12)),
                        res_draw=np.zeros((len(res), 12)), rest=dict(sw_abs=np.zeros((n, 12)), sw_ret=np.zeros((n, 12)), gw_abs=np.zeros((n, 12))))
                for s in SECTORS}
        KEY = {"POD": "gw_abs", "POV": "sw_abs", "VYP": "sw_ret"}
        tot_all = pd.read_csv(HUM / "abstractions_morava_by_year.csv")
        last = tot_all[tot_all.year == tot_all.year.max()].set_index(["sub_basin", "category"])
        tot = tot_all[(tot_all.category == "all")].sort_values("year").groupby("sub_basin").last()
        placed = {(s, k): 0.0 for s in ("Morava", "Dyje") for k in ("POD", "POV", "VYP")}
        placed_sec = {(s, k, c): 0.0 for s in ("Morava", "Dyje") for k in ("POD", "POV", "VYP") for c in SECTORS}
        irrig = 0.0
        ridx = {int(uu): i for i, uu in enumerate(res.uid)}
        for x in us.itertuples():
            row = x._asdict()
            rate = monthly_rate(row)
            sec = sector_of(x)
            if x.kind2 == "TRANSFER":
                placed[(x.sub_basin, x.kind)] += x.year_tis_m3 / 1e3
                placed_sec[(x.sub_basin, x.kind, sec)] += x.year_tis_m3 / 1e3
                continue
            if x.uid < 0:
                continue                                       # stays in the distributed remainder
            placed[(x.sub_basin, x.kind)] += x.year_tis_m3 / 1e3
            placed_sec[(x.sub_basin, x.kind, sec)] += x.year_tis_m3 / 1e3
            if x.kind2 == "RES":
                comp[sec]["res_draw"][ridx[x.uid]] += rate
            elif x.kind == "POD":
                w = _capture(basin, x.uid, getattr(x, "hgr", np.nan))
                comp[sec]["gw_abs"][w[0]] += w[1][:, None] * rate[None]
            elif x.kind == "POV":
                comp[sec]["sw_abs"][x.uid] += rate
                if sec == "agr":
                    irrig += x.year_tis_m3 / 1e3
            else:
                comp[sec]["sw_ret"][x.uid] += rate
        # Dukovany: net consumption from Mohelno
        duk = us[us.name.str.contains("JE Dukovany")]
        if len(duk) and "Mohelno" in set(res.name):
            net = sum((1 if x.kind == "POV" else -1) * monthly_rate(x._asdict()) for x in duk.itertuples())
            comp["energy"]["res_draw"][ridx[int(res.uid[res.name == "Mohelno"].iloc[0])]] += np.clip(net, 0, None)
        # irrigation taken from Nové Mlýny (SPÚ COO) is consumptive too
        irrig += us[(us.kind2 == "RES") & us.name.str.contains("SPÚ")].year_tis_m3.sum() / 1e3
        # remainder of the sub-basin totals spread over built-up land, split between the sectors in
        # proportion to what the sector totals leave after the named users
        CAT = {"ps": ("public_water_supply", "public_sewerage"), "ind": ("industry", "other"), "energy": ("energy",), "agr": ("agriculture",)}
        for s in ("Morava", "Dyje"):
            w = built * (sub_of == s)
            w = w / w.sum()
            for k, col in (("POD", "pod_mil_m3"), ("POV", "pov_mil_m3"), ("VYP", "vyp_mil_m3")):
                rest = max(float(tot.loc[s, col]) - placed[(s, k)], 0.0)
                left = {c: max(sum(float(last.loc[(s, cat), col]) for cat in CAT[c] if (s, cat) in last.index) - placed_sec[(s, k, c)], 0.0)
                        for c in SECTORS}
                tl = sum(left.values())
                for c in SECTORS:
                    share = left[c] / tl if tl > 0 else (1.0 if c == "ps" else 0.0)
                    comp[c]["rest"][KEY[k]] += (w * rest * share * 1e6 / (365.25 * 86400.0))[:, None]
                if verbose:
                    print(f"{s} {k}: total {tot.loc[s, col]:.1f} mil m3, named {placed[(s, k)]:.1f}, spread {rest:.1f}",
                          {c: round(rest * left[c] / tl, 1) if tl > 0 else 0 for c in SECTORS})
        for c in SECTORS:
            for k in ("sw_abs", "sw_ret", "gw_abs"):
                comp[c][k] += comp[c]["rest"][k]
        sw_abs, sw_ret, gw_abs = (sum(comp[c][k] for c in SECTORS) for k in ("sw_abs", "sw_ret", "gw_abs"))
        res_draw = sum(comp[c]["res_draw"] for c in SECTORS)
        sec = 365.25 * 86400.0 / 1e6
        mean = lambda a: float((a * MONTH_DAYS / 365.25).sum()) * sec
        a_tot = mean(gw_abs) + mean(sw_abs) + mean(res_draw) - (mean(res_draw[ridx[int(res.uid[res.name == "Mohelno"].iloc[0])]]) if "Mohelno" in set(res.name) else 0.0)
        f = RETURN_FRAC * (a_tot - irrig) / mean(sw_ret)
        sw_ret = sw_ret * f
        for c in SECTORS:
            comp[c]["sw_ret"] *= f
            comp[c]["rest"]["sw_ret"] *= f
        h.update(sw_abs=sw_abs, sw_ret=sw_ret, gw_abs=gw_abs)
        h["components"] = comp
        h["use_summary"] = dict(abstraction_mil_m3=a_tot, irrigation_mil_m3=irrig, returns_mil_m3=mean(sw_ret),
                                discharge_scale=f, consumptive_mil_m3=a_tot - mean(sw_ret))
        if verbose:
            print("use summary:", {k: round(v, 2) for k, v in h["use_summary"].items()})
            for c in SECTORS:
                print(f"  {c}: gw {mean(comp[c]['gw_abs']):.1f}  sw {mean(comp[c]['sw_abs']):.1f}  reservoir {mean(comp[c]['res_draw']):.1f}  returns {mean(comp[c]['sw_ret']):.1f} mil m3/yr")
        h["use_scale"] = use_history(time)

    if with_reservoirs and len(res):
        par = np.zeros((len(res), route.N_RPAR))
        par[:, route.R_VDEAD] = res.vdead
        par[:, route.R_VSUP] = res.vsup
        par[:, route.R_VFLOOD] = res.vflood
        par[:, route.R_VMAX] = res.vmax
        par[:, route.R_AREA] = res.area_ha
        draw_mean = (res_draw * MONTH_DAYS / 365.25).sum(1)
        if not with_use:
            res_draw[:] = 0.0
        qn = np.where(np.isfinite(res.qn), res.qn - draw_mean, res.qmin)
        qnorm = np.maximum(res.qmin, np.minimum(qn, QNORM_CAP * res.qa)).values.astype(float)
        # compensation reservoirs pass on the guaranteed release of the main reservoir above them
        names = list(res.name)
        for low, up in COMPENSATION.items():
            if low in names and up in names:
                i, j = names.index(low), names.index(up)
                qnorm[i] = max(qnorm[i], qnorm[j] - draw_mean[i])
        par[:, route.R_QSAFE] = np.maximum(res.qsafe, 2.0 * res.qa)
        # small storage relative to inflow (Nové Mlýny): surplus has to leave faster
        resid = (res.vsup - res.vdead) / (res.qa.clip(lower=1e-3) * 86400.0)
        par[:, route.R_TAU] = np.clip(0.1 * resid, 0.5, TAU_DAYS)
        t0 = np.searchsorted(time.values, pd.to_datetime(res.year.astype(int).astype(str) + "-01-01").values)
        h.update(res_unit=res.uid.values.astype(np.int32), res_par=par, res_draw=res_draw,
                 res_v0=(res.vdead + 0.8 * (res.vsup - res.vdead)).values.astype(float), res_t0=t0.astype(np.int64),
                 **generic_rule(qnorm, res.qmin.values))
        if rules == "file":
            rules = json.loads(RULES_FILE.read_text()) if RULES_FILE.exists() else {}
        if isinstance(rules, dict) and rules:
            apply_rules(h, res, rules, verbose)

    if with_links and with_use:
        chp = np.asarray(u.chp.astype(str).tolist())
        src = np.where(np.char.startswith(chp, "4-13-02-0921"))[0]
        d = RiverKm(basin).locate("Kyjovka", 6.48, "Dyje")
        dst = np.array([d]) if d >= 0 else np.zeros(0, int)
        hod = us[us.name.str.contains("převod do Teplého járku") & (us.kind == "POV")]
        if len(src) and len(dst) and len(hod):
            cap = float(hod.year_tis_m3.iloc[0]) * 1e3 / (365.25 * 86400.0)
            L = np.zeros((1, route.N_LPAR))
            L[0] = [src[0], dst[0], route.DST_RIVER, cap, 3.0, 1.0, 1.0, 0, 11, route.SRC_RIVER]
            h["links"] = L
            h["link_names"] = ["Hodonín: Morava -> Teplý járek -> Kyjovka"]
    return h


if __name__ == "__main__":
    from .basin import Basin
    b = Basin("2000-01-01", "2000-12-31", load_forcing=False)
    h = build(b, verbose=True)
    r, us = h["res_table"], h["user_table"]
    pd.set_option("display.width", 200)
    print(r[["name", "uid", "how", "year", "vsup", "qmin", "qn", "qsafe"]].to_string())
    print("users placed:", (us.uid >= 0).sum(), "of", len(us), "| by kind:", us.groupby("kind2").size().to_dict())
    print(us[(us.uid < 0) & (us.kind2 != "TRANSFER")][["kind", "name", "river", "river_km", "year_tis_m3"]].to_string())
