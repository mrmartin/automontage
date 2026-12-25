"""Could the ponds that exist keep the small streams below them alive in dry weeks?

    python -m voda.health.ponds           # data/results/health/ponds_below.csv, ponds_cases.csv

Every mapped pond dam on the stream network (data/health/barriers/barriers.csv, 3,771) is followed downstream over small
streams (order 1-2) to the next pond dam or to a stream of order 3. On those reaches the model says how many more days a year
now pass without groundwater-fed flow than in 1961-1970. A trickle let out of the pond on exactly those days needs

    volume = (START + LOSS x km) x days,       LOSS = what trees on the bank and the bed take, per km

and the pond can give area x DRAW before its level falls further than DRAW below what it falls today. If the pond holds less,
the share of the days is lower in proportion. This does not bring groundwater back: it keeps pools wet and the stream joined.

ASSUMED (no measured value found for this basin): LOSS 0.5 / 1.2 / 4 l/s per km (10 m of bank trees at 5 mm a day = 0.6, a bed
1 m wide leaking 5 cm a day = 0.6), START 0.3 l/s, DRAW 0.2 / 0.3 / 0.4 m, new outlet 100,000 CZK for 30 years, fish farmers
paid 5,000 CZK per ha and year.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from voda.model import project

D = project.ROOT / "data"
OUT = project.RES / "health"
CASES = {"low": (4.0, 0.2), "central": (1.2, 0.3), "high": (0.5, 0.4)}
START, OUTLET, YEARS, FISH = 0.3, 100_000, 30, 5_000
MIN_HA = 0.3
ALIVE = 30                 # dry days a year a stream may have and still count as living (voda/model/health.py)
PAY = 150_000.0            # CZK a year per km of stream kept alive: a pond with a short stream below is left alone


def network():
    r = pd.read_parquet(D / "model/reaches.parquet").set_index("rid")
    ref = pd.read_parquet(OUT / "ref_reaches.parquet")
    now = pd.read_parquet(OUT / "full_today_reaches.parquet")
    plan = pd.read_parquet(OUT / "full_plan_reaches.parquet")
    r["km"] = r.length_m / 1000
    r["small"] = r.strahler <= 2
    r["extra"] = (now.dry_base - ref.dry_1961_1970).reindex(r.index).clip(lower=0).fillna(0)
    r["dry"] = now.dry_base.reindex(r.index)
    r["after"] = plan.dry_base.reindex(r.index)                    # dry days left when the measures on land have done their part
    return r


def follow(r, p):
    """Reaches below each dam down to the next dam or a stream of order 3. Returns one row per (dam, reach)."""
    nxt, small = r.next_rid.to_dict(), r.small.to_dict()
    km = r.km.to_dict()
    stop = p.sort_values("pos_m").groupby("rid").pos_m.apply(list).to_dict()
    rows = []
    for i, d in p.iterrows():
        a, pos = d.rid, d.pos_m
        first = True
        while a in small and small[a]:
            lower = [x for x in stop.get(a, []) if x > pos + 1] if first else stop.get(a, [])
            end = min(lower) / 1000 if lower else km[a]
            start = pos / 1000 if first else 0.0
            if end - start > 0:
                rows.append((i, a, min(end, km[a]) - min(start, km[a])))
            if lower:
                break
            a, first = nxt.get(a, -1), False
    return pd.DataFrame(rows, columns=["dam", "rid", "km"])


def main():
    r = network()
    b = pd.read_csv(D / "health/barriers/barriers.csv")
    p = b[(b.type == "pond dam") & (b.pond_ha >= MIN_HA) & b.rid.isin(r.index[r.small])].copy()
    f = follow(r, p)
    f = f[f.km > 0].join(r[["extra", "dry", "after", "uid"]], on="rid")
    g = f.groupby("dam")
    t = pd.DataFrame(dict(km=g.km.sum(), extra=g.apply(lambda d: np.average(d.extra, weights=d.km), include_groups=False),
                          dry=g.apply(lambda d: np.average(d.dry, weights=d.km), include_groups=False), uid=g.uid.first()))
    t = t.join(p[["pond_ha", "rid", "lon", "lat", "name", "river"]])
    n_all = len(t)
    need = t.extra >= 5
    small_km, lost_km = r.km[r.small].sum(), r.km[r.small & (r.extra >= 5)].sum()
    rows = []
    for c, (loss, draw) in CASES.items():
        vol = (START + loss * t.km) * t.extra * 86.4                    # m3 a year
        give = t.pond_ha * 1e4 * draw
        share = np.minimum(1, give / vol.where(vol > 0)).fillna(0).where(need, 0)
        used = np.minimum(vol, give).where(need, 0)
        t[f"need_m3_{c}"], t[f"share_{c}"], t[f"used_m3_{c}"] = vol, share, used
        full, half = share >= 0.9, share >= 0.5
        cost = OUTLET / YEARS * 1.3 + FISH * t.pond_ha
        won = (share * t.extra * t.km)
        order = (cost / won.where(won > 0)).sort_values()
        ok = order[order <= 1500].index
        rows.append(dict(case=c, loss_ls_km=loss, draw_m=draw, dams=int(need.sum()), km_below=t.km[need].sum(), km_full=t.km[full].sum(), km_half=t.km[half].sum(),
                         dams_full=int(full.sum()), used_mil_m3=used[full].sum() / 1e6, km_days_won=won.sum(), cost_mil=cost[full].sum() / 1e6,
                         czk_per_km_day=cost[full].sum() / won[full].sum(), median_ls=float(np.median(START + loss * t.km[full])), pond_ha=t.pond_ha[full].sum(),
                         cheap_dams=len(ok), cheap_km=t.km[ok].sum(), cheap_cost_mil=cost[ok].sum() / 1e6, cheap_czk=cost[ok].sum() / max(won[ok].sum(), 1), cheap_m3=used[ok].sum() / 1e6))
        t[f"czk_km_day_{c}"] = cost / won.where(won > 0)
    # living streams: water on every day beyond ALIVE dry days, on the reaches the land measures leave drier than that
    f["days"] = (f.after - ALIVE).clip(lower=0)
    alive = f[f.days > 0]
    h = alive.groupby("dam")
    for k, (c, (loss, draw)) in enumerate(CASES.items()):
        length, days = h.km.sum(), h.days.max()                              # the driest reach below sets the days
        vol = (START + loss * length) * days * 86.4
        ha = t.pond_ha.reindex(length.index)
        ok = vol <= ha * 1e4 * draw
        cost = OUTLET / YEARS * 1.3 + FISH * ha
        good = ok & (cost / length <= PAY)
        rows[k] |= dict(alive_dams=int(good.sum()), alive_km=length[good].sum(), alive_cost_mil=cost[good].sum() / 1e6, alive_mil_m3=vol[good].sum() / 1e6, alive_ls=float(np.median((START + loss * length)[good])),
                        alive_days=float(np.average(days[good], weights=length[good])), alive_all_km=length[ok].sum(), alive_below_km=length.sum())
        t[f"alive_{c}"] = good.reindex(t.index).fillna(False)
    q = pd.DataFrame(rows).set_index("case")
    # the same if every stream dried half as long again (dry years, or a drier model): how many ponds and km are left
    days = (f.after * 1.5 - ALIVE).clip(lower=0)
    x = f.assign(days=days)[days > 0].groupby("dam")
    length, days = x.km.sum(), x.days.max()
    loss, draw = CASES["central"]
    ha = t.pond_ha.reindex(length.index)
    good = ((START + loss * length) * days * 86.4 <= ha * 1e4 * draw) & ((OUTLET / YEARS * 1.3 + FISH * ha) / length <= PAY)
    q["alive_dams_drier"], q["alive_km_drier"] = int(good.sum()), float(length[good].sum())
    still = good & t.alive_central.reindex(good.index)                          # of the ponds chosen for a mean year, those that still have enough water
    q["still_dams_drier"], q["still_km_drier"] = int(still.sum()), float(length[still].sum())
    q["small_km"], q["lost_km"] = small_km, lost_km
    q.round(3).to_csv(OUT / "ponds_cases.csv")
    t.rename_axis("bid").reset_index().round(4).to_csv(OUT / "ponds_below.csv", index=False)
    F = np.load(OUT / "plan_focus.npy")
    print("dams", len(p), "with small stream below", n_all, "of", (b.type == "pond dam").sum(), "| km outside focus catchments, full:", round(t.km[(t.share_central >= .9) & ~F[t.uid]].sum()))
    print(q.T.round(2).to_string())


if __name__ == "__main__":
    main()
