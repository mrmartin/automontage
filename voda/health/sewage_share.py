"""How much of a stream is treated sewage in dry weeks?      python -m voda.health.sewage_share

Water let out by people upstream (110 l a day per person, ASSUMED: Czech households use about 90, plus small trade) over
the flow exceeded on 330 / 355 days at the outlet of each catchment, 2011-2025 (model, water use included).
"""
import numpy as np
import pandas as pd

from voda.health import nutrients as N

L = 110.0


def main():
    m = N.Quality()
    u = m.u
    s = pd.read_parquet(N.ROOT / "data/results/reach_stats_hist.parquet")
    r = pd.read_parquet(N.ROOT / "data/model/reaches.parquet", columns=["rid", "uid"])
    q355 = r.assign(q=r.rid.map(s["2011-2025:q355"])).groupby("uid").q.max().reindex(u.index).clip(lower=0).values
    out = m.up(u["pop"].values * (1 - m.no_plant)) * L / 1000 / 86400                      # m3/s through sewage works
    rows = []
    for name, q in (("330 days", np.maximum(u.q330.values, 1e-6)), ("355 days", np.maximum(q355, 1e-6))):
        sh = np.minimum(out / q, 1.0)
        for lim in (0.1, 0.25, 0.5):
            rows.append(dict(flow=name, share=lim, area_pct=100 * u.area_km2[sh >= lim].sum() / u.area_km2.sum(), catchments=int((sh >= lim).sum())))
    t = pd.DataFrame(rows)
    t["basin_share_355"] = out.max() / q355[np.argmax(u.area_up_km2.values)]
    t.round(3).to_csv(N.OUT / "sewage_share.csv", index=False)
    print(t.round(2).to_string())


if __name__ == "__main__":
    main()
