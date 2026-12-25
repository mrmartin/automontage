"""What the first four years of the plan would cost: measuring in 2027-2028, first works in 2029-2030.

    python -m voda.health.firstyears     # data/results/health/first_years.csv

Works: amounts of the six groups of valleys (start_valleys.csv) at the usual prices of 2024, split into money to build and money every year with the
ratio each measure has in health_costs.csv. ASSUMED, no quotes: a level logger 15,000 CZK (retail list prices of 570-690 EUR, search extract), a visit
to a logger 1,500 CZK four times a year, a phosphorus sample 1,000 CZK, twelve a year at 180 outflows for two years, the first 5 km of pipes.
"""
from __future__ import annotations

import pandas as pd

from voda.model import project

R = project.RES / "health"


def main():
    c = pd.read_csv(R / "health_costs.csv").set_index("what")
    v = pd.read_csv(R / "start_valleys.csv")
    v = v[(v.abroad < 0.3) & (v.catchments >= 3)].sort_values("km", ascending=False).head(6)
    build = run = pools = 0.0
    for m in ("conv", "thin", "care", "hedge", "barley", "pools", "unseal", "drains", "pump", "roads"):
        a, b = c.mil_a_central[m], c.invest_mil_central[m]
        if a <= 0:
            continue
        q = v[f"c_{m}"].sum() / a                                                 # share of the basin's amount
        build += q * b
        pools += q * b if m == "pools" else 0.0
        print(m, "yearly", round(q * a, 1), "to build", round(q * b))
        run += q * a if b == 0 else 0.0                                            # paid every year with nothing to build
    d = pd.read_csv(R / "dosing_order.csv").head(180)
    per = c.mil_a_central["phosphorus dosing at small plants"] / c.amount["phosphorus dosing at small plants"]
    w = c.loc["weirs passable"]
    h = pd.read_csv(project.ROOT / "data/health/barriers/weir_heads.csv")
    low = h[h.rank_from_sea <= 6].head_m.sum()                                     # m, laser survey; the ramps 2.9 m as in whole.py
    pond = c.loc["water let out of ponds"]
    pipe = c.loc["piped streams opened"]
    rows = [("measure", "240 loggers, four years of visits", 240 * 15e3 / 1e6 + 240 * 4 * 1500 * 4 / 1e6), ("measure", "phosphorus samples at 180 outflows, two years", 180 * 12 * 2 * 1000 / 1e6),
            ("measure", "ten test ponds", 10 * (pond.invest_mil_central + 4 * pond.mil_a_central) / pond.amount),
            ("measure", "thirty existing pools, level loggers for two years", 30 * (15e3 + 2 * 4 * 1500) / 1e6),
            ("start", "six groups of valleys, small pools", pools), ("start", "six groups of valleys, all else to build", build - pools), ("start", "six groups of valleys, two years of yearly payments", 2 * run),
            ("start", "dosing at the first 180 places, two years", 2 * d.people.sum() * per), ("start", "six lowest weirs and two ramps", w.invest_mil_central * (low + 2.9) / w.amount), ("start", "first 5 km of pipes", 5 * pipe.invest_mil_central / pipe.amount)]
    t = pd.DataFrame(rows, columns=["step", "what", "mil_czk"])
    t.round(2).to_csv(R / "first_years.csv", index=False)
    print(t.round(1).to_string(), "\nsum", round(t.mil_czk.sum()), "| yearly cost of the six groups", round(v.cost_mil.sum()), "| people at 180 places", round(d.people.sum()))


if __name__ == "__main__":
    main()
