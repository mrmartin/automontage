"""Soot compounds (PAH) in rivers against homes heated with coal and wood.

    python -m voda.health.air homes      # census 2021: homes by fuel per catchment -> data/health/air/homes_units.csv
    python -m voda.health.air samples    # measured PAH per site and year            -> data/health/air/pah_yearly.csv
    python -m voda.health.air test       # sites and water bodies against homes upstream -> data/results/health/air_*.csv

Sources: ČSÚ, census 2021, occupied homes by main source of energy for heating, per municipality (open data);
ČHMÚ open data, river samples; draft river basin plans 2027-2033 (reasons of failure).
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW, OUT, RES = ROOT / "data/raw/air_poisons", ROOT / "data/health/air", ROOT / "data/results/health"
CODES = dict(FD0050="fluoranthene", FD0060="benzo(a)pyrene", FD0065="benzo(b)fluoranthene", FD0070="benzo(ghi)perylene", FD0075="benzo(k)fluoranthene", FD0040="pyrene")
LIMIT = {"fluoranthene": 0.0063, "benzo(a)pyrene": 0.00017}          # µg/l, yearly mean (directive 2013/39/EU)
SOLID = {"2": "coal", "3": "wood"}


def homes():
    from voda.health.targets import muni_weights
    d = pd.read_csv(RAW / "energie.csv", dtype=str)
    d = d[d.uzemi_typ == "obec"].assign(v=lambda x: x.hodnota.astype(float), kod=lambda x: x.uzemi_kod.astype(int))
    p = d.pivot_table(index="kod", columns=d.energie_kod.fillna("all"), values="v", aggfunc="sum").fillna(0)
    m, W, idx = muni_weights()                                       # people of municipality j living in catchment i
    q = p.reindex(m.kod_obec).fillna(0)
    share = W / np.maximum(W.sum(0), 1e-9)[None] * m.share_in_basin.values[None]      # part of the municipality's homes in the catchment
    o = pd.DataFrame({"homes": share @ q["all"].values, "coal": share @ q["2"].values, "wood": share @ q["3"].values, "pellets": share @ q["11"].values if "11" in q else 0,
                      "unknown": share @ q["99"].values}, index=idx)
    OUT.mkdir(parents=True, exist_ok=True)
    o.round(2).to_csv(OUT / "homes_units.csv")
    print("homes in the Czech part", o.sum().round(0).to_dict())


def samples():
    rows = []
    for f in glob.glob(str(ROOT / "data/raw/quality/sw_water/*.json")):
        d = json.load(open(f))
        ident = Path(f).stem.split("0-203-1-")[1]
        for s in d["sampleList"]:
            if s["matrix"] != "Water":
                continue
            for v in s["data"]["data"]["values"] if "data" in s["data"] and isinstance(s["data"]["data"], dict) else s["data"]["values"]:
                if v[0] in CODES:
                    rows.append((ident, s["dt"][:10], CODES[v[0]], v[1], v[2], v[3]))
    r = pd.DataFrame(rows, columns=["id", "date", "sub", "value", "unit", "aspect"])
    print(len(r), "values;", r.unit.unique(), r.aspect.value_counts(dropna=False).to_dict())
    r["value"] = pd.to_numeric(r.value, errors="coerce")
    r["less"] = r.aspect.astype(str).str.contains("<|LT|less|L", regex=True) & r.aspect.notna()
    r["year"] = r.date.str[:4].astype(int)
    r.to_parquet(RAW / "pah_samples.parquet")
    g = r.dropna(subset=["value"]).groupby(["id", "sub", "year"])
    y = g.agg(n=("value", "size"), n_less=("less", "sum"), mean=("value", "mean"), median=("value", "median"), max=("value", "max")).reset_index()
    y.to_csv(OUT / "pah_yearly.csv", index=False)
    print(y.groupby(["sub", "year"]).agg(sites=("id", "nunique"), n=("n", "sum"), less=("n_less", "sum"), med=("mean", "median")).loc["fluoranthene"].to_string())


def test():
    from scipy.stats import spearmanr
    u = pd.read_parquet(ROOT / "data/model/units.parquet").set_index("uid").sort_index()
    h = pd.read_csv(OUT / "homes_units.csv").set_index("uid").reindex(u.index).fillna(0)
    so = pd.read_csv(ROOT / "data/health/soils/soils_units.csv").set_index("uid").reindex(u.index)
    pop = pd.read_csv(ROOT / "data/human/population/people_by_town_size_units.csv").set_index("uid").reindex(u.index)
    up = pd.DataFrame({"solid": h.coal + h.wood, "coal": h.coal, "wood": h.wood, "people": pop[["s0", "s1", "s2", "s3"]].sum(axis=1), "mud": so.loss_arable_t.fillna(0),
                       "cz": u.area_km2 * (1 - u.foreign_frac.fillna(0)), "area": u.area_km2})
    for i in u.sort_values("rank").index if u["rank"].iloc[0] >= 0 else u.index:       # upstream sums: from the headwaters down
        d = u.down[i]
        if d >= 0 and d in up.index:
            up.loc[d] += up.loc[i]
    err = (up.area - u.area_up_km2).abs() / u.area_up_km2
    print("upstream area, largest relative difference", round(float(err.max()), 3))
    up = up[up.cz / up.area > 0.8]
    dens = up.div(up.cz, axis=0)
    # (a) measured sites
    y = pd.read_csv(OUT / "pah_yearly.csv")
    st = pd.read_csv(ROOT / "data/health/quality/stations.csv").set_index("id")
    f = y[y["sub"] == "fluoranthene"]
    early, late = (f[f.year.between(*k)].groupby("id")["mean"].mean() for k in ((2000, 2002), (2006, 2008)))
    both = pd.concat([early, late], axis=1, keys=["early", "late"]).dropna()
    print("same sites", len(both), both.median().round(4).to_dict(), "median ratio", round((both.late / both.early).median(), 2), "fell at", int((both.late < both.early).sum()))
    s = late.to_frame("flu").join(st[["uid", "name", "river"]]).dropna(subset=["uid"])
    s = s.join(dens, on="uid").dropna(subset=["solid"])
    s.round(4).to_csv(RES / "air_sites.csv")
    print("sites 2006-2008:", len(s), "over the limit", int((s.flu > LIMIT["fluoranthene"]).sum()))
    for k in ("solid", "coal", "wood", "people", "mud"):
        r, p = spearmanr(s.flu, s[k])
        print(f"   fluoranthene ~ {k:7s} per km2 upstream: rank corr {r:.2f} (p {p:.3f})")
    # (b) water bodies in the draft plan
    b = pd.read_csv(ROOT / "data/health/status/status_by_uid.csv").dropna(subset=["wb_id"])
    b["up"] = u.area_up_km2.reindex(b.uid).values
    out = b.sort_values("up").groupby("wb_id").uid.last()                               # lowest catchment of each body
    fl = pd.read_csv(ROOT / "data/health/status/surface_failures.csv")
    fl = fl[fl["round"] == 2024]
    soot = fl[fl.indicator.isin(["fluoranthene", "benzo(ghi)perylene", "benzo(b)fluoranthene", "benzo(a)pyrene", "benzo(k)fluoranthene"])].wb_id.unique()
    q = pd.DataFrame({"uid": out, "soot": out.index.isin(soot).astype(int)}).join(dens, on="uid").dropna()
    print("water bodies", len(q), "failing by soot compounds", int(q.soot.sum()))
    for k in ("solid", "coal", "wood", "people", "mud"):
        g = q.groupby(pd.qcut(q[k], 4, labels=False, duplicates="drop")).soot.mean().round(2).tolist()
        x, z = q[k][q.soot == 1], q[k][q.soot == 0]
        auc = (x.values[:, None] > z.values[None]).mean() + .5 * (x.values[:, None] == z.values[None]).mean()
        print(f"   {k:7s} share failing by quarter {g}  AUC {auc:.2f}")
    q["quarter"] = pd.qcut(q.solid, 4, labels=False)
    q.round(4).to_csv(RES / "air_bodies.csv")
    X = np.column_stack([np.ones(len(q))] + [(np.log(q[k] + .1) - np.log(q[k] + .1).mean()) / np.log(q[k] + .1).std() for k in ("solid", "people", "mud")])
    w = np.zeros(4)
    for _ in range(50):                                                                # logistic regression, Newton steps
        pr = 1 / (1 + np.exp(-X @ w))
        H = (X * (pr * (1 - pr))[:, None]).T @ X
        w += np.linalg.solve(H, X.T @ (q.soot.values - pr))
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    print("logistic, per standard deviation of the logarithm:", {k: f"{a:.2f} +- {b:.2f}" for k, a, b in zip(("const", "solid homes", "people", "mud"), w, se)})


if __name__ == "__main__":
    {k: v for k, v in globals().items() if k in ("homes", "samples", "test")}[sys.argv[1]]()
