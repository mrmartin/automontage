"""Does soil care pay back? Soil kept on the field, valued with the ministry's numbers.

    python -m voda.health.payback        # data/results/health/payback.csv

Ministry of Agriculture, Situační a výhledová zpráva Půda 2018, p. 30: 20.858 million tonnes of soil lost from arable land a
year in the country cost 17.851 billion CZK, of it 4.2 billion the value of the topsoil and 13.651 billion repairs.
ASSUMED: every tonne costs the same; prices are left as printed (not raised to 2024), so the gain is on the low side.
"""
import json

import numpy as np
import pandas as pd

from voda.model import project

R, H = project.ROOT / "data/results/health", project.ROOT / "data/health"
TONNES, SOIL, REPAIR = 20.858e6, 4.2e9, 13.651e9

if __name__ == "__main__":
    s = pd.read_csv(H / "soils/soils_units.csv")
    u = pd.read_parquet(project.ROOT / "data/model/units.parquet").set_index("uid")
    cz = (1 - u.foreign_frac.reindex(s.uid).values)
    g = json.load(open(R / "health_signs.json"))
    c = pd.read_csv(R / "health_costs.csv")
    care = c[c.part == "soil"].sum(numeric_only=True)                    # soil care, banks across the slope, meadow on the steepest fields
    rows = []
    for e in ("low", "central", "high"):
        kept = float(s.loss_arable_t.sum() * (1 - g[f"soil_left_{e}"]))
        rows.append(dict(effect=e, kept_mil_t=kept / 1e6, kept_cz_mil_t=float(np.nansum(s.loss_arable_t * cz)) * (1 - g[f"soil_left_{e}"]) / 1e6,
                         topsoil_mil=kept * SOIL / TONNES / 1e6, repairs_mil=kept * REPAIR / TONNES / 1e6, cost_mil=float(care.mil_a_central)))
    o = pd.DataFrame(rows).round(2)
    o.to_csv(R / "payback.csv", index=False)
    print("CZK per tonne: topsoil", round(SOIL / TONNES), "with repairs", round((SOIL + REPAIR) / TONNES))
    print(o.to_string())
    print("cost low, central, high", care.mil_a_low, care.mil_a_central, care.mil_a_high)
