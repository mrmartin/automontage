"""Two tables the whole plan needs: the fields that lose too much soil, and who lives in towns of which size.

    python -m voda.health.targets soil       # data/health/soils/worst_fields_units.csv, field_curve.csv
    python -m voda.health.targets people     # data/human/population/people_by_town_size_units.csv

soil     Soil care is aimed at whole fields (LPIS blocks), worst first. The Czech decree on erosion (240/2021) allows 9 t per
         ha and year on medium deep and deep soils: every arable block over that is a target. Abroad there are no blocks: the
         share of arable land over 10 t/ha of the catchment is taken, with the share of the loss it holds in Czech catchments.
people   Phosphorus dosing depends on the size of the place, the model on the people in each catchment. The people of a
         town live in several catchments, some without a town centre inside. Both sums are kept: people of each catchment
         (population grid) and people of each municipality (register 2025), split by distance from the centre against the
         size of the municipality (iterative proportional fitting).
"""
from __future__ import annotations

import sys

import geopandas as gpd
import numpy as np
import pandas as pd

from voda.health import nutrients
from voda.model import project

ROOT = project.ROOT
LIMIT = 9.0
SIZES = [0, 1000, 5000, 20000, 1e9]


def soil():
    w = ROOT / "data/raw/soils/_work"
    e = pd.read_parquet(w / "erosion_fields.parquet", columns=["fid", "loss", "slope_dem", "path_m"])
    f = pd.read_parquet(w / "fields.parquet", columns=["fid", "uid", "VYMERA", "KULTURAKOD"])
    b = f[f.uid.notna() & f.KULTURAKOD.isin(["R", "U"])].merge(e, on="fid", how="left")
    b["loss"] = b.loss.fillna(0.0)
    b["t"] = b.loss * b.VYMERA
    b = b.sort_values("loss", ascending=False)
    a, l_ = 100 * b.VYMERA.cumsum() / b.VYMERA.sum(), 100 * b.t.cumsum() / b.t.sum()
    c = pd.DataFrame({"land_pct": np.arange(0, 101)})
    c["loss_pct"] = np.interp(c.land_pct, np.r_[0, a], np.r_[0, l_]).round(2)
    c["worst_left_t_ha"] = np.interp(c.land_pct, np.r_[0, a], np.r_[b.loss.max(), b.loss]).round(2)
    c.to_csv(ROOT / "data/health/soils/field_curve.csv", index=False)
    over = b.loss > LIMIT
    g = b.groupby("uid")
    u = pd.read_csv(ROOT / "data/health/soils/soils_units.csv").set_index("uid")
    o = pd.DataFrame(index=u.index)
    o["share_ha"] = (b[over].groupby("uid").VYMERA.sum() / g.VYMERA.sum()).reindex(g.size().index).fillna(0)
    o["share_loss"] = (b[over].groupby("uid").t.sum() / g.t.sum()).reindex(g.size().index).fillna(0)
    lpis = g.VYMERA.sum().reindex(u.index).fillna(0)
    home = lpis >= 0.5 * u.arable_ha                                     # catchments whose arable land is mostly in the Czech register
    x = u.share_arable_over_10.fillna(0)
    k = np.polyfit(x[home & o.share_loss.notna()], o.share_loss[home & o.share_loss.notna()], 2)
    o.loc[~home, "share_ha"] = x[~home]
    o.loc[~home, "share_loss"] = np.where(x[~home] > 0, np.clip(np.polyval(k, x[~home]), x[~home], 1), 0)
    o["abroad"] = ~home & (u.arable_ha > 0)
    o.round(4).to_csv(ROOT / "data/health/soils/worst_fields_units.csv")
    ladder(b).reindex(u.index).fillna(0).round(4).to_csv(ROOT / "data/health/soils/slope_banks_units.csv")
    print("Czech blocks over", LIMIT, "t/ha:", round(b.VYMERA[over].sum()), "ha =", round(b.VYMERA[over].sum() / b.VYMERA.sum(), 3), "of the land,", round(b.t[over].sum() / b.t.sum(), 3), "of the loss")
    print("whole basin:", round((o.share_ha * u.arable_ha).sum()), "ha of", round(u.arable_ha.sum()), ", loss", round((o.share_loss * u.loss_arable_t.fillna(0)).sum() / u.loss_arable_t.sum(), 3))


BANK_M, MIN_STRIP = 6.0, 50.0       # width of a grassed bank across the slope; shortest strip of field between two banks (ASSUMED), m
GRASS = 0.03                        # soil loss of meadow against the same field under the plough


def ladder(b):
    """Czech fields over the limit: soil care first; where that is not enough, one to three grassed banks (meze) across the slope; where even
    that is not enough, meadow. A bank ends the run of the water, so k strips lose k^-m of the soil (RUSLE, m from the slope).
    -> per catchment ha with banks, m2 of banks, ha to meadow, share of today's loss the banks would stop without care; field_ladder.csv"""
    cut = nutrients.CARE_EROSION["central"]
    sin = np.sin(np.arctan(b.slope_dem.fillna(0).clip(0.005)))
    beta = (sin / 0.0896) / (3 * sin**0.8 + 0.56)
    m, path = (beta / (1 + beta)).values, b.path_m.clip(lower=MIN_STRIP).values
    over, care = (b.loss > LIMIT).values, b.loss.values * (1 - cut)
    n, part = np.zeros(len(b)), np.ones(len(b))
    for k in (2, 3, 4):
        ok = (care > LIMIT) & (n == 0) & (care * k ** (-m) <= LIMIT) & (path / k >= MIN_STRIP)
        n[ok], part[ok] = k - 1, k ** (-m[ok])
    meadow = (care > LIMIT) & (n == 0)
    after = np.where(meadow, b.loss * GRASS, np.where(over, care * part, b.loss))
    ha = b.VYMERA.values
    d = pd.DataFrame(dict(uid=b.uid.values, banks_ha=ha * (n > 0), banks_m2=n * ha * 1e4 / path * BANK_M, meadow_ha=ha * meadow, stopped=b.t.values * (1 - part), t=b.t.values))
    g = d.groupby("uid").sum()
    g["banks_cut"] = (g.stopped / g.t.replace(0, np.nan)).fillna(0)
    share = 100 * np.cumsum(ha) / ha.sum()
    c = pd.DataFrame(dict(bin=np.floor(share * 4) / 4, w=ha, today=b.loss.values * ha, care=np.where(over, care, b.loss) * ha, all=after * ha)).groupby("bin").sum()
    c = c[["today", "care", "all"]].div(c.w, axis=0)
    c.round(3).to_csv(ROOT / "data/health/soils/field_ladder.csv")
    T = b.t.sum()
    pd.Series(dict(fields=len(b), ha=ha.sum(), under_ha=ha[~over].sum(), care_ha=ha[over & (n == 0) & ~meadow].sum(), banks_ha=ha[n > 0].sum(), banks_fields=int((n > 0).sum()), one_ha=ha[n == 1].sum(), meadow_ha=ha[meadow].sum(),
                   banks_km=d.banks_m2.sum() / BANK_M / 1000, over_after_care_ha=ha[care > LIMIT].sum(), over_after_care_loss=float(b.t.values[care > LIMIT].sum() / T), left_care=float((np.where(over, care, b.loss) * ha).sum() / T),
                   left_all=float((after * ha).sum() / T))).to_json(ROOT / "data/health/soils/field_ladder.json")
    print((ROOT / "data/health/soils/field_ladder.json").read_text())
    return g[["banks_ha", "banks_m2", "meadow_ha", "banks_cut"]]


def muni_weights(rounds=200):
    """W[i, j] = people of municipality j who live in catchment i (Czech part, both totals kept)."""
    p = pd.read_parquet(ROOT / "data/human/population/population_units.parquet")
    p = p[p.year == 2025].set_index("uid")
    m = pd.read_csv(ROOT / "data/human/population/municipality_population.csv")
    m = m[(m.share_in_basin > 0) & (m.j2025 > 0)].reset_index(drop=True)
    m["people"] = m.j2025 * m.share_in_basin
    g = gpd.GeoDataFrame(m, geometry=gpd.points_from_xy(m.lon, m.lat), crs=4326).to_crs(3035)
    un = gpd.read_file(ROOT / "data/model/units.gpkg")[["uid", "geometry"]].to_crs(3035).set_index("uid").reindex(p.index)
    c = un.representative_point()
    d = np.hypot(c.x.values[:, None] - g.geometry.x.values[None], c.y.values[:, None] - g.geometry.y.values[None])
    size = np.sqrt(m.area_ha.values * 1e4 / np.pi)[None] + np.sqrt(un.area.values / np.pi)[:, None]           # radius of the town + radius of the catchment
    W = np.exp(-(d / size) ** 2 * 1.5) + 1e-9 * np.exp(-d / 5000.0) + 1e-15        # the small terms let every catchment find somebody
    row, col = p.pop_cz.values, m.people.values * p.pop_cz.sum() / m.people.sum()
    for _ in range(rounds):
        W *= (row / np.maximum(W.sum(1), 1e-300))[:, None]
        W *= (col / np.maximum(W.sum(0), 1e-300))[None]
    return m, W, p.index


def people():
    p = pd.read_parquet(ROOT / "data/human/population/population_units.parquet")
    p = p[p.year == 2025].set_index("uid")
    m, W, _ = muni_weights()
    un = gpd.read_file(ROOT / "data/model/units.gpkg")[["uid", "geometry"]].set_index("uid").reindex(p.index)
    row = p.pop_cz.values
    k = pd.cut(m.j2025, SIZES, labels=False).values.astype(int)
    o = pd.DataFrame({f"s{i}": W[:, k == i].sum(1) for i in range(4)}, index=p.index)
    o["cz_share"] = (p.pop_cz / p["pop"].where(p["pop"] > 0)).fillna((un.area * 0 + 1))
    o.round(2).to_csv(ROOT / "data/human/population/people_by_town_size_units.csv")
    print("worst catchment error", np.abs(W.sum(1) - row).max().round(1), "people by size", o[["s0", "s1", "s2", "s3"]].sum().round(0).to_dict(), "register", np.bincount(k, m.people).round(0))
    b = p[["pop_cz"]].assign(o3=o.s3)
    print("catchments mostly in towns over 20,000:", int((b.o3 > .5 * b.pop_cz).sum()), "people there", round(b.pop_cz[b.o3 > .5 * b.pop_cz].sum()))


if __name__ == "__main__":
    {"soil": soil, "people": people}[sys.argv[1]]()
