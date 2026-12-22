"""Stand-level tree species from the forest management guidelines (LHO, forests of owners under 50 ha).

Source: the forest institute's (NLI, formerly ÚHÚL) plan service, operation BboxJprl of
https://gp.nli.gov.cz/DsNli.Lhpo.Service/LhpoService.svc. Over the whole LHO dataset (Jid=islh_lhc_data) it
returns, for every stand (JPRL: oddělení-dílec-porost-porostní skupina-etáž) in a map box, the record of the
forest management book as HTML: area, forest type, age, stocking, and per tree species its share (%), mean
diameter, mean height, stem volume, site class and growing stock. Large owners (state forests, towns) keep
their own plans (LHP) and are not in this dataset.

    python3 -I voda/prep/forest_stands.py grid      # 10 km boxes over the forest of the Czech part of the basin
    python3 -I voda/prep/forest_stands.py count     # stand IDs per box (cheap); writes the plan of the download
    python3 -I voda/prep/forest_stands.py fetch     # stand records, box by box (5 km sub-boxes), parsed at once
    python3 -I voda/prep/forest_stands.py geom      # stand polygons, one GML per forest unit (LHC)
    python3 -I voda/prep/forest_stands.py tables    # data/veg/forest/stands_*.parquet and summaries

Requests are sequential with a pause; the raw answers are kept gzipped per sub-box (data/raw, not in git)
so that the parser can be rerun without downloading again.
Box coordinates are S-JTSK with positive axes (the service's convention: -EPSG:5514).
"""
from __future__ import annotations

import gzip
import html
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/forest/nli/stands"
OUT = ROOT / "data/veg/forest"
SVC = "https://gp.nli.gov.cz/DsNli.Lhpo.Service/LhpoService.svc"
UA = "voda-morava-research/0.1"
PAUSE = 1.0
BOX = 10000.0


def _get(url, timeout=900, tries=5):
    import requests
    s = _get.s if hasattr(_get, "s") else None
    if s is None:
        s = requests.Session()
        s.headers["User-Agent"] = UA
        _get.s = s
    err = None
    for k in range(tries):
        try:
            r = s.get(url, timeout=timeout)
            if r.status_code == 200:
                return r.content
            err = f"HTTP {r.status_code}"
        except Exception as e:      # network hiccups: back off and retry
            err = str(e)
        time.sleep(10 * (k + 1))
    raise RuntimeError(f"{url}: {err}")


def _bbox_url(x0, y0, x1, y1, vypis):
    return (f"{SVC}/BboxJprl?Jid=islh_lhc_data&EpsgCode=5514&Xmin={x0:.0f}&Ymin={y0:.0f}&Xmax={x1:.0f}&Ymax={y1:.0f}"
            f"&SchvStav=true&Vypis={'true' if vypis else 'false'}")


# ------------------------------------------------------------------------------------------------ grid
def grid():
    """10 km boxes (positive S-JTSK) that touch forest in the Czech part of the model domain."""
    import geopandas as gpd
    import numpy as np
    import pandas as pd
    from shapely.geometry import box
    un = gpd.read_file(ROOT / "data/model/units.gpkg").to_crs(5514)
    ua = pd.read_parquet(ROOT / "data/model/unit_attrs.parquet")[["uid", "f_forest"]]
    un = un.merge(ua, on="uid")
    un = un[(un.foreign_frac < 0.99) & (un.f_forest > 0.01)]
    dom = un.union_all() if hasattr(un, "union_all") else un.unary_union
    xmin, ymin, xmax, ymax = dom.bounds
    rows = []
    for x in np.arange(np.floor(xmin / BOX) * BOX, xmax, BOX):
        for y in np.arange(np.floor(ymin / BOX) * BOX, ymax, BOX):
            b = box(x, y, x + BOX, y + BOX)
            if b.intersects(dom):
                # positive axes for the service
                rows.append(dict(box=f"{int(-x - BOX)}_{int(-y - BOX)}", x0=-x - BOX, y0=-y - BOX, x1=-x, y1=-y))
    RAW.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(RAW / "_grid.csv", index=False)
    print(len(rows), "boxes")


# ------------------------------------------------------------------------------------------------ count
def count():
    import pandas as pd
    g = pd.read_csv(RAW / "_grid.csv")
    f = RAW / "_count.csv"
    done = set(pd.read_csv(f).box) if f.exists() else set()
    t0 = time.time()
    for r in g.itertuples():
        if r.box in done:
            continue
        d = json.loads(_get(_bbox_url(r.x0, r.y0, r.x1, r.y1, False)))
        ids = [s["Jid"] for s in (d.get("SeznamJprl") or [])]
        (RAW / "ids").mkdir(exist_ok=True)
        (RAW / "ids" / f"{r.box}.json").write_text(json.dumps(ids))
        pd.DataFrame([dict(box=r.box, n=len(ids), err=d.get("Chyba"))]).to_csv(f, mode="a", header=not f.exists(), index=False)
        print(r.box, len(ids), round(time.time() - t0), "s", flush=True)
        time.sleep(PAUSE)


# ------------------------------------------------------------------------------------------------ parse
_TD = re.compile(r"<td(?P<b>[^>]*)/>|<td(?P<a>[^>]*[^/])>(?P<t>.*?)</td>|<td>(?P<t2>.*?)</td>", re.S)


def _txt(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def _num(s):
    s = (s or "").strip().replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _field(v, label):
    """Value that follows a label 'Label:' in the header part of a record."""
    m = re.search(re.escape(label) + r"\s*</span>\s*</div>\s*<div[^>]*>\s*<span[^>]*>(.*?)</span>", v, re.S)
    return _txt(m.group(1)) if m else None


def _flat(v):
    return re.sub(r"\s+", " ", _txt(v))


def _after(flat, label, pat=r"([^\s]+)"):
    m = re.search(re.escape(label) + r"\s*" + pat, flat)
    return m.group(1) if m else None


def parse_record(jid, v):
    """One stand record -> (list of layer dicts, list of species dicts). A record is a stand group (porostní
    skupina) or a non-forest patch; a stand group has one or more layers (etáž), each with its own species."""
    starts = [m.start() for m in re.finditer(r"<span[^>]*>Etáž:</span>", v)]
    head = _flat(v[: starts[0]] if starts else v)
    base = dict(jid=jid, forest_type=_after(head, "LT:"), katuze=_after(head, "Kód k.ú.:"),
                category=_after(head, "Kategorie/překryv:"), psk_area_ha=_num(_after(head, "Por.sk.:", r"[^\s]+ Plocha: ([^\s]+)")),
                parcels=_after(head, "Par:", r"([0-9/,]+)"))
    m = re.search(r"Popis porostu:\s*(.*?)\s*(Por\.sk\.:|Popis porostní skupiny:|$)", head)
    base["stand_note"] = m.group(1)[:300] if m else None
    m = re.search(r"Bezlesí:\s*(\S+)\s*Plocha:\s*(\S+)", head)
    if m:
        base.update(nonforest=m.group(1), area_ha=_num(m.group(2)), nonforest_kind=_after(head, "Druh:", r"(\([A-Z]+\)[^:]*?) Skutečné"))
        return [base], []
    layers, sp = [], []
    for k, a in enumerate(starts):
        seg = v[a: starts[k + 1] if k + 1 < len(starts) else len(v)]
        f = _flat(seg)
        lay = dict(base, layer=_after(f, "Etáž:"), area_ha=_num(_after(f, "Skut. plocha etáže:")),
                   parcel_area_ha=_num(_after(f, "Parc. plocha etáže:")), rotation=_after(f, "Obmýtí/obnovní doba:"),
                   mzd_pct=_num(_after(f, "% MZD:")))
        m = re.search(r"HS Věk Zakm\.\s+(\S+)\s+(\S+)\s+(\S+)", f)
        if m:
            lay.update(hs=m.group(1), age=_num(m.group(2)), stocking=_num(m.group(3)))
        layers.append(lay)
        t = re.search(r'<table class="HkEtazTab HkDrTab[^"]*">(.*?)</table>', seg, re.S)
        if not t:
            continue
        for row in re.findall(r"<tr>(.*?)</tr>", t.group(1), re.S):
            m = re.match(r'\s*<td title="\(([^)]+)\)\s*([^"]*)">', row)
            if not m:
                continue
            cells = [_txt(c.group("t") if c.group("t") is not None else (c.group("t2") or "")) for c in _TD.finditer(row)]
            if len(cells) < 13:
                continue
            sp.append(dict(jid=jid, layer=lay["layer"], code=m.group(1), name=html.unescape(m.group(2)).strip(),
                           share_pct=_num(cells[1]), dbh_cm=_num(cells[2]), height_m=_num(cells[3]), stem_m3=_num(cells[4]),
                           avb=_num(cells[5]), rvb=_num(cells[6]), stock_m3_ha=_num(cells[11]), stock_m3=_num(cells[12])))
    return layers, sp


# ------------------------------------------------------------------------------------------------ fetch
def fetch(sub=2):
    """Stand records box by box; each 10 km box in sub x sub sub-boxes. Parsed rows per box to parquet."""
    import pandas as pd
    g = pd.read_csv(RAW / "_grid.csv")
    c = pd.read_csv(RAW / "_count.csv").set_index("box")
    (RAW / "parsed").mkdir(exist_ok=True)
    t0, n_done = time.time(), 0
    todo = [r for r in g.itertuples() if c.n.get(r.box, 0) > 0]
    for k, r in enumerate(todo):
        f_st = RAW / "parsed" / f"{r.box}_stands.parquet"
        if f_st.exists():
            continue
        stands, species = [], []
        w = (r.x1 - r.x0) / sub
        for i in range(sub):
            for j in range(sub):
                x0, y0 = r.x0 + i * w, r.y0 + j * w
                fr = RAW / "html" / f"{r.box}_{i}{j}.json.gz"
                if fr.exists():
                    raw = gzip.decompress(fr.read_bytes())
                else:
                    raw = _get(_bbox_url(x0, y0, x0 + w, y0 + w, True))
                    fr.parent.mkdir(exist_ok=True)
                    fr.write_bytes(gzip.compress(raw, 6))
                    time.sleep(PAUSE)
                d = json.loads(raw)
                for s in d.get("SeznamJprl") or []:
                    if not s.get("Vypis"):
                        continue
                    a, b = parse_record(s["Jid"], s["Vypis"])
                    stands.extend(a)
                    species.extend(b)
        # a stand on a sub-box edge comes back twice
        sd = pd.DataFrame(stands).drop_duplicates(["jid", "layer"])
        pd.DataFrame(species).drop_duplicates(["jid", "layer", "code"]).to_parquet(RAW / "parsed" / f"{r.box}_species.parquet")
        sd.to_parquet(f_st)
        n_done += len(sd)
        el = time.time() - t0
        print(f"{k + 1}/{len(todo)} {r.box} {len(sd)} stands, {n_done} total, {el / 60:.0f} min", flush=True)


# ------------------------------------------------------------------------------------------------ points
def points():
    """A reference point per stand record (BboxJprlDefBod), box by box."""
    import pandas as pd
    g = pd.read_csv(RAW / "_grid.csv")
    c = pd.read_csv(RAW / "_count.csv").set_index("box")
    (RAW / "points").mkdir(exist_ok=True)
    for r in g.itertuples():
        f = RAW / "points" / f"{r.box}.parquet"
        if f.exists() or c.n.get(r.box, 0) == 0:
            continue
        url = (f"{SVC}/BboxJprlDefBod?Jid=islh_lhc_data&EpsgCode=5514&Xmin={r.x0:.0f}&Ymin={r.y0:.0f}&Xmax={r.x1:.0f}"
               f"&Ymax={r.y1:.0f}&SchvStav=true&Vypis=false")
        d = json.loads(_get(url))
        rows = [dict(jid=s["Jid"], lhc=s.get("LhcKod"), typ=s.get("TypJprl"), x=s["X"], y=s["Y"]) for s in d.get("SeznamJprlDefBod") or []]
        pd.DataFrame(rows).to_parquet(f)
        print(r.box, len(rows), flush=True)
        time.sleep(PAUSE)


# ------------------------------------------------------------------------------------------------ tables
CONIFERS = {"SM", "JD", "BO", "MD", "DG", "VJ", "BOC", "BL", "KS", "JDO", "SMP", "SMC", "BOV", "TS", "JX", "OJ", "BKA"}


def tables():
    """Stand layers and species with a catchment unit each; species composition by unit and for the basin."""
    import geopandas as gpd
    import numpy as np
    import pandas as pd
    st = pd.concat([pd.read_parquet(f) for f in sorted((RAW / "parsed").glob("*_stands.parquet"))]).drop_duplicates(["jid", "layer"])
    sp = pd.concat([pd.read_parquet(f) for f in sorted((RAW / "parsed").glob("*_species.parquet"))]).drop_duplicates(["jid", "layer", "code"])
    pts = pd.concat([pd.read_parquet(f) for f in sorted((RAW / "points").glob("*.parquet"))]).drop_duplicates("jid")
    # stand IDs differ in the first block between listing (approved state) and points: match on the rest
    key = lambda s: s.str.split("-", n=1).str[1]
    st["key"], sp["key"], pts["key"] = key(st.jid), key(sp.jid), key(pts.jid)
    pts = pts.drop_duplicates("key")
    g = gpd.GeoDataFrame(pts, geometry=gpd.points_from_xy(-pts.x, -pts.y), crs=5514)
    un = gpd.read_file(ROOT / "data/model/units.gpkg")[["uid", "geometry"]].to_crs(5514)
    g = gpd.sjoin(g, un, how="left", predicate="within")[["key", "x", "y", "uid"]]
    st = st.merge(g, on="key", how="left")
    in_basin = st.uid.notna()
    print(f"{len(st)} layer rows, {in_basin.mean():.1%} placed in a model unit")
    st = st[in_basin].copy()
    st["uid"] = st.uid.astype(int)
    sp = sp.merge(st[["key", "layer", "uid", "area_ha", "age"]], on=["key", "layer"], how="inner")
    sp["area_sp_ha"] = sp.area_ha * sp.share_pct / 100.0
    sp["conifer"] = sp.code.isin(CONIFERS)
    OUT.mkdir(parents=True, exist_ok=True)
    st.drop(columns=["key"]).to_parquet(OUT / "stands_lho.parquet")
    sp.drop(columns=["key"]).to_parquet(OUT / "stands_lho_species.parquet")
    # species composition by catchment unit (area of each species, ha) and summary columns
    a = sp.pivot_table(index="uid", columns="code", values="area_sp_ha", aggfunc="sum", fill_value=0.0)
    tot = a.sum(axis=1)
    unit = pd.DataFrame({"lho_forest_ha": tot,
                         "conifer_pct": 100 * sp[sp.conifer].groupby("uid").area_sp_ha.sum().reindex(a.index).fillna(0) / tot,
                         "spruce_pct": 100 * a.get("SM", 0) / tot, "pine_pct": 100 * a.get("BO", 0) / tot,
                         "beech_pct": 100 * a.get("BK", 0) / tot,
                         "oak_pct": 100 * (a.get("DB", 0) + a.get("DBZ", 0) + a.get("DBL", 0) + a.get("DBC", 0)) / tot,
                         "mean_age": st.assign(w=st.area_ha * st.age).groupby("uid").w.sum() / st[st.age.notna()].groupby("uid").area_ha.sum(),
                         "stock_m3_ha": sp.groupby("uid").stock_m3.sum() / tot})
    unit.round(2).reset_index().to_csv(OUT / "stands_lho_units.csv", index=False)
    sp["name"] = sp.groupby("code").name.transform("first")
    b = sp.groupby(["code", "name"]).agg(area_ha=("area_sp_ha", "sum"), stock_m3=("stock_m3", "sum"),
                                         stands=("key", "nunique")).reset_index().sort_values("area_ha", ascending=False)
    b["share_pct"] = 100 * b.area_ha / b.area_ha.sum()
    b.round(2).to_csv(OUT / "stands_lho_species_basin.csv", index=False)
    print(f"{st.area_ha.sum():,.0f} ha of small-owner forest in {st.uid.nunique()} units; {len(sp)} species rows")
    print(b.head(15).round(1).to_string(index=False))


if __name__ == "__main__":
    {"grid": grid, "count": count, "fetch": fetch, "points": points, "tables": tables}[sys.argv[1]]()
