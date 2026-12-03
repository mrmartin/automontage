"""Combine the per-source parsed foreign / large-sample tables into common tidy outputs.

Usage:  python -m voda.download.foreign

Inputs (data/interim/foreign/, written by voda.download.ehyd / lamah / largesample):
  <src>_stations.parquet, <src>_<variable>.parquet   with src in ehyd, lamah, grdc_caravan, camels_cz
Outputs:
  stations.parquet  (id, source, name, river, lon, lat, catchment_area_km2, variable, start, end)
  <variable>.parquet (station_id, date, value float32) for every variable present, e.g.
  q_daily (m3/s), w_daily (cm), p_daily (mm), t_daily (degC), snow_depth_daily (cm),
  snow_new_daily (cm), gw_level (m a.s.l., monthly means), spring_q_daily (l/s).
Station ids carry the source: ehyd_<HZBNR>, lamah_<LamaH ID>, grdc_<GRDC no>, camelscz_<code>.
The same physical gauge can appear under several sources (e.g. Bernhardsthal = ehyd_207290 =
lamah_393 = grdc_6242830); nothing is deduplicated here.
Catchment-mean forcings stay in <src>_forcing_daily.parquet (wide).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[2] / "data" / "interim" / "foreign"
SOURCES = ("ehyd", "lamah", "grdc_caravan", "camels_cz")
COLS = ["id", "source", "name", "river", "lon", "lat", "catchment_area_km2", "variable", "start", "end"]


def main():
    st = pd.concat([pd.read_parquet(OUT / f"{s}_stations.parquet")[COLS]
                    for s in SOURCES if (OUT / f"{s}_stations.parquet").exists()], ignore_index=True)
    st["catchment_area_km2"] = st["catchment_area_km2"].astype("float32")
    st.to_parquet(OUT / "stations.parquet", index=False)
    for var in sorted(st["variable"].unique()):
        parts = [pd.read_parquet(OUT / f"{s}_{var}.parquet") for s in SOURCES if (OUT / f"{s}_{var}.parquet").exists()]
        df = pd.concat(parts, ignore_index=True)
        df["station_id"] = df["station_id"].astype("string")
        df["date"] = pd.to_datetime(df["date"]).astype("datetime64[ns]")
        df["value"] = df["value"].astype("float32")
        df.to_parquet(OUT / f"{var}.parquet", index=False)
        print(f"{var}: {df.station_id.nunique()} stations, {len(df)} rows, {df.date.min().date()}..{df.date.max().date()}")


if __name__ == "__main__":
    main()
