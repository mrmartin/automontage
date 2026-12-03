"""Open large-sample hydrology datasets covering the Morava/Dyje region.

Usage:  python -m voda.download.largesample [camels_cz] [estreams] [grdc_caravan]   (default: all)

* CAMELS-CZ (CHMI, Krejčí & Nearing), Zenodo record 17769325 (concept 17338510), CC-BY-4.0:
  CAMELS-CZ.zip only (Caravan format, daily streamflow + CHMI and ERA5-Land forcings +
  attributes + shapefiles). The ERA5-only Caravan-Extension-CZ.zip and the 2.3 GB hourly
  zip are not downloaded.
* EStreams v1.4 (do Nascimento et al.), Zenodo record 17598150, CC-BY-NC-4.0:
  README, streamflow_gauges.zip (catalogue), attributes.zip, hydroclimatic_signatures.zip,
  appendix.zip. Not: meteorology.zip (11 GB), streamflow_indices.zip (2.3 GB), shapefiles.zip.
* GRDC-Caravan v0.6, Zenodo record 15349031, CC-BY-4.0: 7.6/8.8 GB zips; only the central
  directory is read with HTTP range requests and the attribute CSVs + data description
  are extracted, to see which stations fall inside the bbox. The per-gauge series
  of those stations are then pulled individually by range request.
Everything lands under data/raw/largesample/<dataset>/ ; files are treated as untrusted data.
"""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

from ._http import fetch, session

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "largesample"
Z = "https://zenodo.org/api/records/{rec}/files/{key}/content"
BBOX = (14.7, 48.2, 18.7, 50.4)


def camels_cz():
    for key in ("CAMELS-CZ.zip",):
        print(key, fetch(Z.format(rec=17769325, key=key), RAW / "camels_cz" / key, timeout=900, retries=8,
                         min_bytes=700_000_000))


def estreams():
    for key in ("README.md", "streamflow_gauges.zip", "attributes.zip", "hydroclimatic_signatures.zip", "appendix.zip"):
        print(key, fetch(Z.format(rec=17598150, key=key), RAW / "estreams" / key, timeout=900))
    import pandas as pd
    base = RAW / "estreams"
    for z in base.glob("*.zip"):
        with zipfile.ZipFile(z) as zf:
            for i in zf.infolist():
                n = i.filename
                if n.startswith(("__MACOSX", "/")) or ".." in n or n.endswith(".DS_Store"):
                    continue
                zf.extract(i, base / "extract")
    g = pd.read_csv(base / "extract/streamflow_gauges/estreams_gauging_stations.csv")
    g = g[g.lon.between(BBOX[0], BBOX[2]) & g.lat.between(BBOX[1], BBOX[3])]
    g.to_csv(base / "gauges_in_bbox.csv", index=False)
    print(len(g), "EStreams gauges in bbox", g.gauge_country.value_counts().to_dict())


class HttpRangeFile(io.RawIOBase):
    """Seekable read-only file over HTTP range requests (enough for zipfile)."""

    def __init__(self, url: str):
        self.url, self.pos = url, 0
        r = session().head(url, allow_redirects=True, timeout=60)
        self.url = r.url
        self.size = int(r.headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def readinto(self, b):
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        r = session().get(self.url, headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}"}, timeout=300)
        data = r.content
        b[:len(data)] = data
        self.pos += len(data)
        return len(data)


def grdc_caravan():
    import pandas as pd
    out = RAW / "grdc_caravan"
    out.mkdir(parents=True, exist_ok=True)
    fetch(Z.format(rec=15349031, key="grdc-caravan_data_description.pdf"), out / "grdc-caravan_data_description.pdf")
    zf = zipfile.ZipFile(io.BufferedReader(HttpRangeFile(Z.format(rec=15349031, key="GRDC_Caravan_extension_csv.zip")),
                                           buffer_size=1 << 20))
    names = zf.namelist()
    (out / "zip_listing.txt").write_text("\n".join(names))
    attr = [n for n in names if "/attributes/" in n and n.endswith(".csv")]
    for n in attr:
        t = out / Path(n).name
        if not t.exists():
            t.write_bytes(zf.read(n))
    other = [out / Path(n).name for n in attr if "other" in n]
    sel = []
    for f in other:
        a = pd.read_csv(f)
        m = a.gauge_lon.between(BBOX[0], BBOX[2]) & a.gauge_lat.between(BBOX[1], BBOX[3])
        sel.append(a[m])
    sel = pd.concat(sel) if sel else pd.DataFrame()
    sel.to_csv(out / "gauges_in_bbox.csv", index=False)
    print(len(sel), "GRDC-Caravan gauges in bbox")
    ids = set(sel.get("gauge_id", []))
    for n in names:
        if n.endswith(".csv") and "/timeseries/" in n and Path(n).stem in ids:
            t = out / "timeseries" / Path(n).name
            if not t.exists():
                t.parent.mkdir(exist_ok=True)
                t.write_bytes(zf.read(n))


OUT = ROOT / "data" / "interim" / "foreign"


def _caravan_ts(f: Path, sid: str, area_km2: float):
    """Caravan csv -> (q long table in m3/s, wide forcing table). Caravan streamflow is mm/d."""
    import pandas as pd
    d = pd.read_csv(f, parse_dates=["date"])
    q = d[["date", "streamflow"]].dropna()
    q = pd.DataFrame({"station_id": sid, "date": q["date"],
                      "value": (q["streamflow"] * area_km2 / 86.4).astype("float32")})
    fo = d.drop(columns=["streamflow"])
    for c in fo.columns:
        if c != "date":
            fo[c] = fo[c].astype("float32")
    fo.insert(0, "station_id", sid)
    return q, fo


def _write_caravan(prefix: str, attrs, ts_dir: Path, source: str, name_col="gauge_name"):
    import pandas as pd
    qs, fs, rows = [], [], []
    for _, a in attrs.iterrows():
        f = ts_dir / f"{a.gauge_id}.csv"
        if not f.exists():
            continue
        sid = str(a.gauge_id).lower()  # camelscz_b4421500, grdc_6142110
        q, fo = _caravan_ts(f, sid, float(a.area))
        qs.append(q)
        fs.append(fo)
        nm = str(a.get(name_col, ""))
        rows.append(dict(id=sid, source=source, name=nm, river=nm.split(",")[0] if "," in nm else None,
                         lon=a.gauge_lon, lat=a.gauge_lat, catchment_area_km2=float(a.area), variable="q_daily",
                         start=q.date.min(), end=q.date.max()))
    OUT.mkdir(parents=True, exist_ok=True)
    st = pd.DataFrame(rows)
    st["catchment_area_km2"] = st["catchment_area_km2"].astype("float32")
    st.to_parquet(OUT / f"{prefix}_stations.parquet", index=False)
    pd.concat(qs, ignore_index=True).to_parquet(OUT / f"{prefix}_q_daily.parquet", index=False)
    pd.concat(fs, ignore_index=True).to_parquet(OUT / f"{prefix}_forcing_daily.parquet", index=False)
    print(prefix, len(rows), "gauges")


def parse_grdc_caravan():
    import pandas as pd
    out = RAW / "grdc_caravan"
    _write_caravan("grdc_caravan", pd.read_csv(out / "gauges_in_bbox.csv"), out / "timeseries", "GRDC-Caravan")


def parse_camels_cz():
    """Extract CSV part of CAMELS-CZ.zip (no netCDF), select gauges in bbox, write parquet.
    Gauge names: CAMELS-CZ only gives codes like B4421500 (= CHMI branch letter + '4' + DBC);
    names/rivers are attached from the CHMI open-data station metadata (data/raw/chmi, if
    present) by nearest station (< 0.5 km)."""
    import json
    import zipfile as zf_
    import numpy as np
    import pandas as pd
    base = RAW / "camels_cz"
    ex = base / "extract"
    if not (ex / "CAMELS-CZ" / "attributes").exists():
        with zf_.ZipFile(base / "CAMELS-CZ.zip") as z:
            for i in z.infolist():
                n = i.filename
                if "/netcdf/" in n or ".." in n or n.startswith("/"):
                    continue
                z.extract(i, ex)
    root = ex / "CAMELS-CZ"
    a = pd.read_csv(root / "attributes/camelscz/attributes_other_camelscz.csv")
    a = a[a.gauge_lon.between(BBOX[0], BBOX[2]) & a.gauge_lat.between(BBOX[1], BBOX[3])].copy()
    meta = ROOT / "data/raw/chmi/hydrology/historical/metadata/meta1.json"
    if meta.exists():
        d = json.loads(meta.read_text())["data"]["data"]
        c = pd.DataFrame(d["values"], columns=d["header"].split(","))
        names, dbcs = [], []
        for _, r in a.iterrows():
            dist = np.hypot((c.GEOGR2 - r.gauge_lon) * 73, (c.GEOGR1 - r.gauge_lat) * 111)
            i = dist.idxmin()
            ok = dist[i] < 0.5
            names.append(f"{c.at[i, 'STREAM_NAME']}, {c.at[i, 'STATION_NAME']}" if ok else str(r.gauge_name))
            dbcs.append(c.at[i, "DBC"] if ok else None)
        a["gauge_name"], a["chmi_dbc"] = names, dbcs
    a.to_csv(base / "gauges_in_bbox.csv", index=False)
    _write_caravan("camels_cz", a, root / "timeseries/csv/camelscz", "CAMELS-CZ")


def main(argv):
    for s in argv or ["camels_cz", "estreams", "grdc_caravan", "parse_grdc_caravan", "parse_camels_cz"]:
        {"camels_cz": camels_cz, "estreams": estreams, "grdc_caravan": grdc_caravan,
         "parse_grdc_caravan": parse_grdc_caravan, "parse_camels_cz": parse_camels_cz}[s]()


if __name__ == "__main__":
    main(sys.argv[1:])
