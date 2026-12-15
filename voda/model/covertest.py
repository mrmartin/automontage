"""What each land cover does with rain, and how much of each cover the basin has.

    python -m voda.model.covertest balance    # the whole basin under one cover at a time -> cover_balance.csv
    python -m voda.model.covertest areas      # areas by cover, crop and tree species    -> cover_areas.csv

'balance' runs the fitted model over 1986-2025 with every unit set to a single cover, so that all covers
get the same rain, the same evaporative demand and the same soils. Per cover it gives where the rain of
1991-2020 goes: evaporation, fast runoff (surface, storm and drain flow) and water reaching groundwater.

Variants inside a model class are literature or assumption, not fitted:
  single crops      FAO-56 monthly coefficients of voda/prep/veg_history.py with the canopy of 2016-2025
  bare field        coefficient 0.35 all year, no canopy
  spruce / broadleaved forest   the model's assumption that a broadleaved or mixed stand evaporates 12 %
                    less than spruce (veg_history.MIXED_ET), around today's mix of species
  fresh clear-cut   45 % less evaporation than the standing forest (fitted to gauges, foresttest)
  sealed surface    the built-up class with all of its area impervious
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import core, params, project
from .basin import Basin

TAB = project.RES / "tables"
PERIOD = (1991, 2020)
OUTS = ("runoff", "quick", "base", "aet", "recharge", "soil_mm", "lz", "uz")
CONIFER_SHARE = 0.63          # spruce, pine, larch, fir in the stocked forest area (species_area.csv, 2020)


def _crop_factors() -> dict:
    """Monthly factor of single crops against the reference crop mix (the model's cropland = 1)."""
    from voda.prep import veg_history as vh
    mix = pd.read_csv(vh.VEG / "crop_mix_cz.csv", index_col=0)
    yld = pd.read_csv(vh.VEG / "crop_yield_smooth_cz.csv", index_col=0)
    full = vh.kc_history(mix, yld)
    base = full[(mix.index >= vh.REF[0]) & (mix.index <= vh.REF[1])].mean(0)
    ref, now = yld.loc[vh.REF[0]:vh.REF[1]].mean(), yld.loc[2016:2025].mean()
    out = {}
    for crop in vh.KC_CROP:
        if crop in vh.LAI_OF_YIELD and crop in yld.columns:
            a0, b0 = vh.LAI_OF_YIELD[crop]
            kc = vh.crop_kc(crop, a0 + b0 * now[crop], a0 + b0 * ref[crop])
        else:
            kc = np.asarray(vh.KC_CROP[crop], float)
        out[crop] = kc / base
    out["bare"] = np.full(12, vh.KC_BARE) / base
    out["mix_now"] = full[mix.index >= 2016].mean(0) / base
    return out


def variants(b: Basin) -> list:
    """(key, label, class, veg factor (12,) or scalar or None, par_override or None, kind)."""
    from voda.prep import veg_history as vh
    cf = _crop_factors()
    mixf = 1.0 - vh.MIXED_ET * (1.0 - CONIFER_SHARE)          # today's forest against pure conifer
    v = [("forest", "forest, today's mix of species", core.FOREST, "hist", None, "fitted class"),
         ("forest_conifer", "conifer forest (spruce, pine)", core.FOREST, 1.0 / mixf, None, "assumed 12 % apart"),
         ("forest_broadleaved", "broadleaved or mixed forest (beech, oak)", core.FOREST, (1.0 - vh.MIXED_ET) / mixf, None,
          "assumed 12 % apart"),
         ("clearcut", "fresh forest clear-cut", core.FOREST, 1.0 - vh.CUT_ET, None, "fitted to gauges"),
         ("grass", "meadow and pasture", core.GRASS, "hist", None, "fitted class"),
         ("crop", "arable land, today's mix of crops", core.CROP, cf["mix_now"], None, "fitted class"),
         ("crop_drained", "arable land with tile drains", core.CROP_DRAINED, cf["mix_now"], None, "fitted class")]
    for crop, lab in (("winter wheat", "winter wheat"), ("spring barley", "spring barley"),
                      ("winter rapeseed", "winter rapeseed"), ("grain maize", "maize"), ("sugar beet", "sugar beet"),
                      ("potatoes", "potatoes"), ("sunflower", "sunflower"),
                      ("perennial fodder", "clover, alfalfa and grass on arable land"), ("fallow", "fallow (weedy)")):
        v.append(("crop_" + crop.replace(" ", "_"), lab, core.CROP, cf[crop], None, "literature coefficients"))
    v.append(("bare", "bare soil all year", core.CROP, cf["bare"], dict(no_canopy=True), "literature coefficient"))
    v.append(("builtup", "built-up area (houses, gardens, streets)", core.URBAN, None, None, "fitted class"))
    v.append(("sealed", "sealed surface (parking lot, roof, road)", core.URBAN, None, dict(imperv=1.0), "class limit"))
    v.append(("water", "open water and wetland", core.WATER, None, None, "class"))
    return v


def balance():
    theta = project.load_theta()
    b = Basin("1986-01-01", "2025-12-31")
    t = b.time
    m = (t.year >= PERIOD[0]) & (t.year <= PERIOD[1])
    ny = m.sum() / 365.25
    w = b.area / b.area.sum()
    Pu = b.P[:, m].sum(1) / ny
    # driest and wettest third of the basin area by precipitation
    o = np.argsort(Pu)
    cw = np.cumsum(w[o])
    dry, wet = np.zeros(b.n, bool), np.zeros(b.n, bool)
    dry[o[cw <= 1 / 3]] = True
    wet[o[cw > 2 / 3]] = True
    a0 = params.build(theta, b.attrs)
    rows = []
    for key, label, k, vf, over, kind in variants(b):
        attrs = {kk: (vv.copy() if isinstance(vv, np.ndarray) else vv) for kk, vv in b.attrs.items()}
        fr = np.zeros_like(attrs["frac"])
        fr[:, k] = 1.0
        attrs["frac"] = fr
        veg = b.veg.copy()
        if not isinstance(vf, str):
            veg[:, k, :, :] = 1.0 if vf is None else np.broadcast_to(np.asarray(vf, np.float32), (12,))[None, None, :]
        po = {}
        if over and "imperv" in over:
            imp = a0["imperv"].copy()
            imp[k] = over["imperv"]
            po["imperv"] = imp
        if over and over.get("no_canopy"):
            im = a0["imax"].copy()
            im[k] = 0.0
            po["imax"] = im
        land, b.landuse = b.landuse, False                      # the cover is held fixed
        r = b.run(theta, attrs=attrs, outputs=OUTS, veg=veg, par_override=po or None)
        b.landuse = land
        u = {o_: r[o_][:, m].sum(1) / ny for o_ in ("quick", "recharge", "aet", "base")}
        sto = {o_: r[o_][:, m].mean(1) for o_ in ("soil_mm", "lz", "uz")}
        for zone, sel in (("basin", np.ones(b.n, bool)), ("driest third", dry), ("wettest third", wet)):
            ww = w[sel] / w[sel].sum()
            p, q, g = ww @ Pu[sel], ww @ u["quick"][sel], ww @ u["recharge"][sel]
            rows.append(dict(cover=key, label=label, basis=kind, zone=zone, rain_mm=p, evaporation_mm=p - q - g,
                             fast_runoff_mm=q, to_groundwater_mm=g, evaporation_pct=100 * (p - q - g) / p,
                             fast_runoff_pct=100 * q / p, to_groundwater_pct=100 * g / p,
                             soil_water_mm=ww @ sto["soil_mm"][sel], groundwater_store_mm=ww @ (sto["lz"] + sto["uz"])[sel]))
        print(key, {kk: round(float(vv), 1) for kk, vv in rows[-3].items() if isinstance(vv, float)}, flush=True)
    pd.DataFrame(rows).round(1).to_csv(TAB / "cover_balance.csv", index=False)


def areas():
    """Areas in the model domain: model classes (WorldCover 2021), CORINE 2018 classes, crops, tree species."""
    import geopandas as gpd
    import rasterio
    from rasterio import features
    from voda.prep import veg_history as vh
    b = Basin("1981-01-01", "1981-12-31", load_forcing=False)
    A = b.area.sum()
    fr = b.attrs["frac"]
    rows = []
    for k, n in enumerate(core.CLASS_NAMES):
        a = float((fr[:, k] * b.area).sum())
        rows.append(dict(source="model classes (ESA WorldCover 2021, 10 m)", cover=n, km2=a, pct=100 * a / A))
    # CORINE 2018, 100 m
    un = gpd.read_file(project.ROOT / "data/model/units.gpkg")
    leg = pd.read_csv(vh.VEG / "clc_legend.csv").set_index("grid_code")
    with rasterio.open(vh.VEG / "clc_2018.tif") as src:
        g = un.to_crs(src.crs)
        mask = features.rasterize(((geom, 1) for geom in g.geometry), out_shape=src.shape, transform=src.transform,
                                  fill=0, dtype="uint8")
        clc = src.read(1)
        px = abs(src.res[0] * src.res[1]) / 1e6
    val, cnt = np.unique(clc[mask == 1], return_counts=True)
    tot = cnt.sum() * px
    for v_, c_ in sorted(zip(val, cnt), key=lambda x: -x[1]):
        lab = leg.label.get(int(v_), f"code {v_}")
        rows.append(dict(source="CORINE Land Cover 2018 (100 m)", cover=lab, km2=c_ * px, pct=100 * c_ * px / tot))
    # crops: national mix 2021-2025 with the regional pattern, on the cropland of each unit
    mix = pd.read_csv(vh.VEG / "crop_mix_cz.csv", index_col=0).loc[2021:2025].mean()
    pat = pd.read_csv(vh.VEG / "crop_region_pattern.csv", index_col=0)
    uk = vh.unit_keys().set_index("uid").key.reindex(range(b.n))
    crop_km2 = (fr[:, core.CROP] + fr[:, core.CROP_DRAINED]) * b.area
    tot_c = pd.Series(0.0, index=mix.index)
    for key_, idx in uk.groupby(uk).groups.items():
        s = mix * (pat.loc[key_].reindex(mix.index).values if key_ in pat.index else 1.0)
        tot_c += s / s.sum() * crop_km2[np.asarray(idx)].sum()
    for c_, a in tot_c.sort_values(ascending=False).items():
        rows.append(dict(source="crops on arable land (sown areas 2021-2025, national mix with regional pattern)", cover=c_,
                         km2=a, pct=100 * a / A))
    rows.append(dict(source="arable land", cover="tile-drained part", km2=float((fr[:, core.CROP_DRAINED] * b.area).sum()),
                     pct=100 * float((fr[:, core.CROP_DRAINED] * b.area).sum()) / A))
    # tree species: share of stocked forest area in the forest management plans of the core regions, 2020
    sp = pd.read_csv(vh.VEG / "forest/species_area.csv")
    sp = sp[(sp.area == "LHO_core_kraje") & sp.variable.str.startswith("lho_area_share")]
    sp = sp[sp.year == sp.year.max()].copy()
    sp["name"] = sp.variable.str.extract(r"\) (.+)\]")[0]
    fa = float((fr[:, core.FOREST] * b.area).sum())
    for r in sp.sort_values("value", ascending=False).itertuples():
        if r.value >= 0.5:
            rows.append(dict(source="tree species (share of stocked forest area, forest plans of the Czech part, applied to all forest)",
                             cover=r.name, km2=fa * r.value / 100, pct=100 * fa * r.value / 100 / A))
    out = pd.DataFrame(rows)
    out.round(2).to_csv(TAB / "cover_areas.csv", index=False)
    pd.set_option("display.width", 220); pd.set_option("display.max_rows", 200); pd.set_option("display.max_colwidth", 70)
    print("domain km2", round(A), "CORINE total", round(tot))
    print(out.round(1).to_string())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "balance"
    {"balance": balance, "areas": areas}[cmd]()
