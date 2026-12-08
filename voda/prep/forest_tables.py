"""Write the tidy forest tables in data/veg/forest/ (one CSV per topic).

    python -I voda/prep/forest_tables.py

Inputs: voda/prep/forest_curated.py (quoted national series), data/raw/forest/nli/tiles/_parsed_areas.csv
(written by ``python -I voda/prep/forest.py parse``) and data/raw/forest/nli/lhpo/_lho_3c_parsed.csv
(``python -I voda/prep/forest.py lhoparse``). Columns of every file:
area, year, variable, value, unit, source, quality, note.
"""
from __future__ import annotations

import csv
import importlib.util
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/veg/forest"
COLS = ["area", "year", "variable", "value", "unit", "source", "quality", "note"]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def write(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: (str(r[0]), str(r[2]), int(r[1]) if str(r[1]).isdigit() else 0))
    with open(OUT / name, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        for r in rows:
            w.writerow(["" if v is None else v for v in r])
    print("wrote", OUT / name, len(rows))


NLI_DPZ = "NLI Datový sklad, app Dpz (https://ga.nli.gov.cz/DsNli/Dpz/), map tiles "
TILE_SRC = {
    "kuro": (NLI_DPZ + "https://gpc.nli.gov.cz/tiles/mercator/dpze/kuro/2024_08/{z}/{y}/{x}.webp (Kůrovcová mapa, stav 08/2024; "
             "legend ServiceMap.svc/MapLegend?Jmeno=DpzeKurovcovaMapa)"),
    "dete": (NLI_DPZ + "https://gpc.nli.gov.cz/tiles/mercator/DPZE/DETE/2019/{z}/{y}/{x}.png (Detekce těžeb 2003-2019; "
             "legend MapLegend?Jmeno=DpzeDetekceTezeb)"),
    "drpo1950": NLI_DPZ + "https://gpc.nli.gov.cz/tiles/mercator/DPZE/DRPO/1950/{z}/{y}/{x}.png (Dřevinný pokryv 1950)",
    "drpo2022": NLI_DPZ + "https://gpc.nli.gov.cz/tiles/mercator/DPZE/DRPO/2022/{z}/{y}/{x}.png (Dřevinný pokryv 2022)",
    "ledr2017": NLI_DPZ + "https://apollo.nli.gov.cz/wmts_dpz/service.svc/static/r/135F0DC0.../{z}/{y}/{x} (Lesní dřeviny 2017)",
    "ledr2022": NLI_DPZ + "https://apollo.nli.gov.cz/wmts_dpz/service.svc/static/r/F0F574DA.../{z}/{y}/{x} (Lesní dřeviny 2022)",
}
METHOD = ("colour-classified rendered map tiles (zoom {zoom}, ~{px} m pixels) over the zone, ground area = Web-Mercator pixel "
          "area x cos^2(lat); zone = {zone}; {miss} tiles missing")


# Sentinel-2 species tiles are lossy WebP; at zoom 11 (~75 m pixels) class colours blend, giving spurious classes
# (e.g. 'dwarf pine' in lowlands, near-white 'other') and an implausible spruce increase 2017->2022. Not tabulated.
INCLUDE_LEDR = False


def tile_rows():
    f = ROOT / "data/raw/forest/nli/tiles/_parsed_areas.csv"
    if not f.exists():
        return {}
    out = defaultdict(list)
    recs = list(csv.DictReader(open(f, encoding="utf-8")))
    # forest area 2022 by zone for shares
    forest22 = {r["zone"]: float(r["area_ha"]) for r in recs if r["layer"] == "drpo2022" and r["cls"] == "forest"}
    for r in recs:
        lay, zone, cls, a = r["layer"], r["zone"], r["cls"], float(r["area_ha"])
        z = int(r["zoom"])
        px = {11: 50, 12: 25}.get(z, "")
        note = METHOD.format(zoom=z, px=px, zone=zone, miss=r["missing_tiles"])
        src = TILE_SRC[lay].replace("{z}", str(z))
        if lay == "kuro":
            yr = int(cls.split("_")[-1][:4])
            out["clearcut_regeneration.csv"].append((zone, yr, f"bark_beetle_map_{cls}", round(a), "ha", src, "derived",
                                                    note + "; PlanetScope-based detection within mainly coniferous stands "
                                                    "(NLI); season Sep(prev)-Sep(year)"))
            if zone in forest22 and forest22[zone] > 0:
                out["clearcut_regeneration.csv"].append((zone, yr, f"bark_beetle_map_{cls}_pct_of_forest2022",
                                                        round(100 * a / forest22[zone], 2), "% of forest (DRPO 2022 'Les')",
                                                        src, "derived", note))
        elif lay == "dete":
            last = cls.split("_")[-1]
            yr = int(last.split("-")[-1])
            out["clearcut_regeneration.csv"].append((zone, yr, f"felling_detection_{cls}", round(a), "ha", src, "derived",
                                                    note + "; clear-cuts (holé seče, řediny) from nDSM time series, from 2016 "
                                                    "also Sentinel-2; a class 'survey_YYYY-YYYY' = detected in the aerial survey "
                                                    "of that period (east/centre/west Czechia surveyed in turn), cut any time since "
                                                    "the previous survey; a pixel is shown once (cumulative map)"))
        elif lay.startswith("drpo"):
            yr = int(lay[4:])
            out["forest_area.csv"].append((zone, yr, f"tree_cover_{cls}", round(a), "ha", src, "derived",
                                           note + "; NLI 'Dřevinný pokryv' automated classification (NIL2 definitions; 1950 from "
                                           "historical aerial photographs)"))
            if cls == "forest":
                out["forest_area.csv"].append((zone, yr, "zone_area_mapped", round(float(r["zone_area_ha"])), "ha", src,
                                               "derived", note))
        elif lay.startswith("ledr") and INCLUDE_LEDR:
            yr = int(lay[4:])
            out["species_area.csv"].append((zone, yr, f"s2_species_map_{cls}", round(a), "ha", src, "derived",
                                            note + "; Sentinel-2 supervised classification trained on NIL plots; accuracy "
                                            "spruce 95 %, beech 74 %, oak 73 %, pine 71 % (legend text)"))
    return out


def lho_rows():
    f = ROOT / "data/raw/forest/nli/lhpo/_lho_3c_parsed.csv"
    if not f.exists():
        return []
    recs = list(csv.DictReader(open(f, encoding="utf-8")))
    core = {"CZ063", "CZ064", "CZ071", "CZ072"}
    src = ("NLI LhpoService LhcTab?Jid=islh_lhc_data-<LHO>&Tab=3c (Závěrečné tabulky souhrnných údajů LHP a LHO, "
           "'Základní údaje podle dřevin'), https://gp.nli.gov.cz/DsNli.Lhpo.Service/LhpoService.svc")
    agg = defaultdict(lambda: [0.0, 0.0])
    lhos = set()
    years = []
    rows = []
    for r in recs:
        if not r["kraj"] or not set(r["kraj"].split(";")) <= core:
            continue
        sp = r["species"]
        if not sp.startswith("(") or "Celkem" in sp:
            continue
        a = float(r["area_ha"] or 0)
        s = float(r["stock_m3"] or 0)
        agg[sp][0] += a
        agg[sp][1] += s
        lhos.add(r["lho"])
        years.append(int(r["plan_from"]))
    if not lhos:
        return []
    A = sum(v[0] for v in agg.values())
    S = sum(v[1] for v in agg.values())
    area = "LHO_core_kraje"
    note = (f"sum over {len(lhos)} valid LHO (forest management guidelines for owners < 50 ha) lying only in kraje Vysočina, "
            f"Jihomoravský, Olomoucký, Zlínský; plans valid from {min(years)}-{max(years)}; stand data at plan start; not "
            "representative of state forests")
    yr = round(sum(years) / len(years))
    rows.append((area, yr, "lho_stocked_area_total", round(A), "ha", src, "derived", note))
    rows.append((area, yr, "lho_growing_stock_total", round(S), "m3 u.b.", src, "derived", note))
    rows.append((area, yr, "lho_growing_stock_per_ha", round(S / A, 1), "m3 u.b./ha", src, "derived", note))
    for sp, (a, s) in sorted(agg.items()):
        rows.append((area, yr, f"lho_area_share[{sp}]", round(100 * a / A, 2), "% of LHO stocked area", src, "derived", note))
        rows.append((area, yr, f"lho_stock_share[{sp}]", round(100 * s / S, 2), "% of LHO growing stock", src, "derived", note))
    # by plan-start period (different LHO units in each group: spatial and temporal differences are confounded)
    grp = defaultdict(lambda: defaultdict(float))
    gl = defaultdict(set)
    for r in recs:
        if not r["kraj"] or not set(r["kraj"].split(";")) <= core:
            continue
        sp = r["species"]
        if not sp.startswith("(") or "Celkem" in sp:
            continue
        y = int(r["plan_from"])
        g = (2014, 2018) if y <= 2018 else ((2019, 2021) if y <= 2021 else (2022, 2025))
        a = float(r["area_ha"] or 0)
        grp[g]["A"] += a
        grp[g]["S"] += float(r["stock_m3"] or 0)
        if "Holina" in sp:
            grp[g]["H"] += a
        if sp.startswith("(01)"):
            grp[g]["SM"] += a
        gl[g].add(r["lho"])
    for g, d in sorted(grp.items()):
        gn = (f"{len(gl[g])} LHO in the core kraje with plan start {g[0]}-{g[1]}; different LHO units in each period, so "
              "spatial and temporal differences are confounded; stand data at plan start")
        yr = g[1]
        rows.append((area + f"_plan{g[0]}-{g[1]}", yr, "lho_stocked_area_total", round(d["A"]), "ha", src, "derived", gn))
        rows.append((area + f"_plan{g[0]}-{g[1]}", yr, "lho_clearcut_share", round(100 * d["H"] / d["A"], 2),
                     "% of LHO stocked area ('(99) Holina')", src, "derived", gn))
        rows.append((area + f"_plan{g[0]}-{g[1]}", yr, "lho_area_share[(01) smrk]", round(100 * d["SM"] / d["A"], 1),
                     "% of LHO stocked area", src, "derived", gn))
        rows.append((area + f"_plan{g[0]}-{g[1]}", yr, "lho_growing_stock_per_ha", round(d["S"] / d["A"], 1),
                     "m3 u.b./ha", src, "derived", gn))
    return rows


def main():
    c = _load("forest_curated")
    t = tile_rows()
    # derived: SLHP stock per ha of stocked land = total stock / sum of age-class areas (Tab. 4.4.3) of the same year
    area_by_year = defaultdict(float)
    for r in c.AGE:
        if r[2].startswith("age_class_area["):
            area_by_year[r[1]] += r[3]
    derived = []
    for r in c.GROWING_STOCK:
        if r[2] == "growing_stock_total" and r[1] in area_by_year:
            a = area_by_year[r[1]]
            derived.append((r[0], r[1], "growing_stock_per_ha_stocked_derived", round(r[3] * 1e6 / a, 1), "m3 u.b./ha",
                            f"{c.ZZ24}, p.63 Tab. 4.5.1 and p.62 Tab. 4.4.3", "derived",
                            f"total stock / stocked area incl. clear-cuts ({a:.0f} ha, sum of age classes); 1950 area "
                            "includes non-forest land for afforestation; method change 1960s-70s inflates the early rise"))
    write("growing_stock.csv", c.GROWING_STOCK + derived)
    write("age_classes.csv", c.AGE)
    write("felling.csv", c.FELLING)
    write("clearcut_regeneration.csv", c.REGEN + t.get("clearcut_regeneration.csv", []))
    write("forest_area.csv", c.AREA + t.get("forest_area.csv", []))
    write("species_area.csv", t.get("species_area.csv", []) + lho_rows())


if __name__ == "__main__":
    main()
