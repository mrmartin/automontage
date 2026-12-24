"""Effects of nature-based measures and of stream drying, from published studies.

effects.csv (typed in by hand from the sources, one row per number) is the input that this script checks.
It then works out our own numbers from it and from three open data sets on Zenodo, and writes
  derived.csv              own calculations: drying and invertebrates, shade, valley-floor storage, beaver dams, recharge
  catchment_potential.csv  per catchment (all 2,918): where gravel and sand aquifers lie, what restored streams could store

The Zenodo files are untrusted input, so run it isolated from the current directory:
  python -I voda/health/evidence.py
"""
import subprocess
from math import log, pi
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW, OUT, MODEL = ROOT / "data/raw/evidence", ROOT / "data/health/evidence", ROOT / "data/model"
FILES = {4944787: ["Meta-analysis_PRs_IRs.xlsx"], 5507248: ["sites.csv", "fauna.csv"],
         4383174: ["Environmental_And_Ecological_Data.xlsx"]}
COLUMNS = ["measure", "quantity", "low", "central", "high", "unit", "conditions", "place", "study", "year", "link",
           "read_how", "strength"]
READ = {"paper", "report", "report part", "abstract", "extract"}  # extract = text shown by the search engine
rows = []


def add(topic, quantity, low, central, high, unit, how):
    rows.append(dict(topic=topic, quantity=quantity, low=low, central=central, high=high, unit=unit, how=how))


def download():
    for record, names in FILES.items():
        for name in names:
            path = RAW / f"zenodo_{record}" / name
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(["curl", "-sSfL", "-A", "voda-morava-research/0.1", "-o", path,
                                f"https://zenodo.org/api/records/{record}/files/{name}/content"], check=True)


def check_effects():
    e = pd.read_csv(OUT / "effects.csv")
    assert list(e.columns) == COLUMNS, list(e.columns)
    needed = e.drop(columns=["low", "central", "high", "year"])  # year is blank where the text we saw has no date
    assert needed.notna().all().all(), e[needed.isna().any(axis=1)]
    assert set(e.read_how) <= READ, set(e.read_how) - READ
    assert e.strength.between(1, 5).all() and e.link.str.startswith("http").all()
    v = e[["low", "central", "high"]]
    assert v.notna().any(axis=1).all(), "row without a number"
    ordered = v.apply(lambda r: r.dropna().is_monotonic_increasing, axis=1)
    assert ordered.all(), e[~ordered]
    assert not e.duplicated(["measure", "quantity", "place", "study"]).any()
    return e


def pooled_ratio(d):
    """Random-effects mean (DerSimonian-Laird) of ln(intermittent / perennial), as % change with 95 % interval."""
    y = np.log(d.Int_M / d.P_M)
    v = d.P_SD**2 / (d.P_N * d.P_M**2) + d.Int_SD**2 / (d.Int_N * d.Int_M**2)
    y, v = y[v > 0], v[v > 0]
    w = 1 / v
    q = (w * (y - (w * y).sum() / w.sum())**2).sum()
    between = max(0, (q - len(y) + 1) / (w.sum() - (w**2).sum() / w.sum()))
    w = 1 / (v + between)
    mean, se = (w * y).sum() / w.sum(), w.sum()**-0.5
    return [round(100 * (np.exp(m) - 1), 1) for m in (mean - 1.96 * se, mean, mean + 1.96 * se)], len(y)


def drying_and_life():
    d = pd.read_excel(RAW / "zenodo_4944787/Meta-analysis_PRs_IRs.xlsx").rename(columns=str.strip)
    bugs = d[d.group == "Macroinvertebrate"]
    for label, part in [("all climates", bugs), ("temperate and mediterranean (Koeppen C)", bugs[bugs.Climate == "C"])]:
        ci, n = pooled_ratio(part)
        add("drying", f"invertebrate richness, intermittent against perennial rivers, {label}", *ci, "%",
            f"random-effects mean of {n} comparisons, data of Soria et al. 2017 (Zenodo 4944787)")

    sites = pd.read_csv(RAW / "zenodo_5507248/sites.csv", sep=None, engine="python", decimal=",")
    fauna = pd.read_csv(RAW / "zenodo_5507248/fauna.csv", sep=None, engine="python", decimal=",")
    taxa = fauna.groupby(["code_station", "date"]).size().rename("taxa").reset_index()
    s = sites.merge(taxa, on=["code_station", "date"]).rename(columns={"flow intermittence": "dry"})
    s = s[(s.climate == "temperate") & s.country.isin(["France", "Germany", "United Kingdom"])]

    # richness against % of the year without flow, each river compared only with itself
    x = s.dry - s.groupby("catchment").dry.transform("mean")
    y = np.log(s.taxa) - np.log(s.taxa).groupby(s.catchment).transform("mean")
    slope = (x * y).sum() / (x**2).sum()
    se = (((y - slope * x)**2).sum() / (len(s) - s.catchment.nunique() - 1) / (x**2).sum())**0.5
    add("drying", "invertebrate taxa per 30 more days a year without flow",
        *[round(100 * (np.exp(b * 30 / 3.65) - 1), 1) for b in (slope - 1.96 * se, slope, slope + 1.96 * se)], "%",
        f"{len(s)} samples, {s.catchment.nunique()} rivers in France, Germany, England; data of Crabot et al. 2021 "
        "(Zenodo 5507248); samples not independent, interval too narrow")

    always = s[s.dry < 0.01].groupby("catchment").taxa.mean().rename("always")
    s = s.join(always, on="catchment").dropna(subset="always")
    s["share"] = 100 * s.taxa / s.always
    bins = pd.cut(s.dry * 3.65, [0.01, 10, 30, 60, 90, 150, 366], labels=["up to 10", "10-30", "30-60", "60-90",
                                                                         "90-150", "over 150"])
    for b, g in s.groupby(bins, observed=True):
        lo, mid, hi = g.share.quantile([.25, .5, .75]).round(0)
        add("drying", f"taxa left, {b} days a year without flow", lo, mid, hi, "% of always-flowing sites, same river",
            f"quartiles of {len(g)} samples in {g.catchment.nunique()} rivers, same data")


def shade():
    e = pd.read_excel(RAW / "zenodo_4383174/Environmental_And_Ecological_Data.xlsx", sheet_name=1)
    e = e.rename(columns=str.strip)
    e["stream"] = e.Site.str.split().str[0].str.replace("_yläosa", "")
    for name, col in [("mean", "Mean water temperature (C)"), ("highest", "maximum water temperature (C)")]:
        d = e.pivot_table(index="stream", columns="Reach type", values=col)
        d = (d.forest - d.open).dropna()
        half = 2.23 * d.std() / len(d)**0.5  # t for 10 degrees of freedom
        add("shade", f"{name} summer water temperature, wooded minus open reach", round(d.mean() - half, 1),
            round(d.mean(), 1), round(d.mean() + half, 1), "deg C",
            f"{len(d)} paired farm streams in Finland, canopy about 53 against 19 %; data of Turunen et al. 2021 "
            "(Zenodo 4383174)")


def drain_days(width_m, storage, transmissivity):
    """Time constant (days) of water draining sideways to a stream from a strip that ends at a hillside."""
    return 4 * storage * width_m**2 / (pi**2 * transmissivity)


def valley_storage():
    """Water that a raised stream holds in its banks: rise x half-distance (Bring et al. 2022) x drainable pores."""
    store = {}
    for case, (rise, half, pores) in dict(low=(.16, 5, .05), central=(.22, 9, .10), high=(.28, 26, .20)).items():
        store[case] = 2 * rise * half / log(2) * pores * 1000
    add("restoration", "extra groundwater beside 1 km of raised stream", *[round(store[c], -1) for c in store], "m3/km",
        "rise 0.16/0.22/0.28 m halving at 5/9/26 m (Bring et al. 2022, mostly peat), drainable pores 5/10/20 % (assumed)")
    add("restoration", "same, whole gravel valley floor lifted", 2500, 10000, 32000, "m3/km",
        "assumed: 25/50/80 m each side, rise 0.5/0.5/1 m, drainable pores 10/20/20 %")
    strip = 2 * 9 / log(2)
    add("restoration", "extra evaporation from that strip in summer", *[round(strip * e, 0) for e in (.5, 1, 2)],
        "m3/km a day", f"strip of {strip:.0f} m wetter, 0.5/1/2 mm a day more evaporation (assumed)")
    for name, cases in {
        "loamy valley floor of a small stream, 50 m wide each side": [(50, .05, 10), (50, .10, 4), (50, .10, 1)],
        "gravel on flysch, 50 m each side": [(50, .15, 400), (50, .15, 150), (50, .20, 50)],
        "lowland gravel aquifer, 500 m from the river": [(500, .10, 500), (500, .15, 200), (500, .20, 100)],
        "lowland gravel aquifer, 2 km from the river": [(2000, .10, 500), (2000, .15, 200), (2000, .20, 100)]}.items():
        add("storage time", f"time constant of groundwater drainage: {name}",
            *[float(f"{drain_days(*c):.2g}") for c in cases], "days",
            "4 S L^2 / (pi^2 T); width m, storage, transmissivity m2/day assumed: " + "; ".join(map(str, cases)))
    dams = {c: n * v for c, (n, v) in dict(low=(1, 58 + 182), central=(3, 65 + 248), high=(7, 73 + 313)).items()}
    add("beaver", "water held by dams in 1 km of settled stream", *[round(v, -1) for v in dams.values()], "m3/km",
        "surface + ground per dam from Hafen et al. 2024 (model); 1/3/7 dams per km assumed (7 = Cropton, 6 on 824 m)")
    return store


def recharge():
    rate = [q * 86.4 / 70000 for q in (700, 800, 900)]
    add("recharge", "water through the basin floor at Karany, all basins", *[round(r, 2) for r in rate], "m/day",
        "700-900 l/s over 7 ha (operator); upper bound, wells may also draw natural groundwater")
    add("recharge", "water one hectare of basins takes in 100 winter days", 0.3, 0.86, 1.1, "mil. m3/ha",
        "1 m/day on 1 ha is 1 mil. m3 in 100 days; 0.3 m/day assumed for loamy or clogged floors, rest from Karany")
    add("recharge", "pilot cost per m3/day of capacity", 18.1e6 / 400, None, 18e6 / 80, "CZK per m3/day",
        "Jordan meander 18.1 mil. CZK for 400 m3/day, Mezibori 18 mil. CZK for 80 m3/day (Komise VODA-SUCHO)")
    mm = [900 * density * width / 1e4 * share for density, width, share in ((15, 4, .3), (40, 5, .5), (80, 5, .7))]
    add("forest roads", "quick runoff made by the road surface itself", *[round(v, 1) for v in mm],
        "mm a year over the forest", "900 mm rain, 15/40/80 m of road per ha, 4/5/5 m wide, 30/50/70 % runs off "
        "(assumed); seepage caught by cut slopes and skid trails come on top")
    add("ponds", "stream flow a pond evaporates in July", None, round(2.8 * 1e4 / 86400, 2), None, "l/s per ha of water",
        "2.8 mm a day (tank at Usti nad Orlici, 2001-2014); more in South Moravia")
    held = [100 / (d / 365) for d in (900, 300, 80)]
    add("recharge", "yearly recharge needed to hold 100 mil. m3 more on average",
        *[round(h, -1) for h in held], "mil. m3/yr", "steady state: store / time constant of 900/300/80 days")
    add("recharge", "mean extra store from 8 m3/s taken on 100 winter days a year",
        *[round(8 * 86400 * 100 / 1e6 * d / 365) for d in (80, 300, 900)], "mil. m3",
        "69 mil. m3 a year times 80/300/900 days of memory; before losses; the scenario skim_mar holds 4")
    add("mires", "water put back by the Sumava mires", None, round(200000 / 610 / 10), None, "mm over the restored area",
        "200,000 m3 on 610 ha (Bufkova, NP Sumava)")
    add("mires", "water put back per km of blocked ditch", None, round(200000 / 62, -2), None, "m3/km",
        "200,000 m3 by 62 km (same)")


def catchments(store):
    u = pd.read_parquet(MODEL / "units.parquet")
    a = pd.read_parquet(MODEL / "unit_attrs.parquet")[["uid", "sand"]]
    r = pd.read_parquet(MODEL / "reaches.parquet")
    r = r[(r.strahler <= 2) & ~r.in_pond.astype(bool)]
    plan = pd.read_csv(ROOT / "data/results/tables/feasible_catchments.csv")
    t = u[["uid", "area_km2", "quat_km2", "hgr_quat", "foreign_frac"]].merge(a, on="uid")
    t["small_stream_km"] = t.uid.map(r.groupby("uid").length_m.sum() / 1000).fillna(0)
    known = t.foreign_frac < 0.5  # the aquifer map ends at the border
    t["gravel_sand_share"] = (t.quat_km2.fillna(0) / t.area_km2).clip(0, 1).where(known)
    t["recharge_geology"] = pd.cut(t.gravel_sand_share, [-1, .1, .5, 1], labels=["none", "part", "good"])
    for case, v in store.items():
        t[f"bank_store_{case}_mm"] = t.small_stream_km * v / t.area_km2 / 1000
    t["in_plan"] = t.uid.isin(plan[plan.least_effort_pct <= 50].uid)
    t["core"] = t.uid.isin(plan[plan.core].uid)
    t["quat_km2"] = t.quat_km2.where(known)
    t.round(3).to_csv(OUT / "catchment_potential.csv", index=False)

    for name, g in {"basin": t, "306 catchments of the plan": t[t.in_plan], "108 core catchments": t[t.core]}.items():
        add("where", f"gravel and sand aquifer area, {name}", None, round(g.quat_km2.sum(), 0), None, "km2",
            f"Quaternary groundwater bodies (DIBAVOD A13) in {len(g)} catchments of {g.area_km2.sum():,.0f} km2")
        mm = [round((g[f"bank_store_{c}_mm"] * g.area_km2).sum() / g.area_km2.sum(), 1) for c in store]
        add("where", f"bank storage if ALL small streams were raised, {name}", *mm, "mm over the catchments",
            f"bank storage per km times {g.small_stream_km.sum():,.0f} km of streams of orders 1-2")
    assert len(t) == 2918 and t.uid.is_unique
    return t


if __name__ == "__main__":
    download()
    effects = check_effects()
    drying_and_life()
    shade()
    catchments(valley_storage())
    recharge()
    pd.DataFrame(rows).to_csv(OUT / "derived.csv", index=False)
    print(effects.groupby("measure").agg(rows=("quantity", "size"), best=("strength", "max")))
    print(pd.DataFrame(rows).drop(columns="how").to_string())
