"""CMIP6 daily climate projections subset to the Povodí Moravy domain.

Usage
-----
    python -m voda.download.cmip6 nex      [options]   # harvest NEX-GDDP-CMIP6 domain slices (cache)
    python -m voda.download.cmip6 pangeo   [options]   # harvest raw CMIP6 (Pangeo GCS Zarr) domain slices
    python -m voda.download.cmip6 assemble [--source nex|pangeo|all]   # cache -> data/interim/cmip6/<source>/*.nc
    python -m voda.download.cmip6 stats                # QC + summary_stats.csv + INDEX.csv
    python -m voda.download.cmip6 all                  # pangeo (pr,tas,tasmin,tasmax; historical,ssp245,ssp585)
                                                       # + assemble + stats.  NEX is NOT harvested by
                                                       # default (only via the explicit `nex` command).
    python -m voda.download.cmip6 manifest             # rewrite source_files.csv + MANIFEST.md

Typical re-run (resumes, skips cached pieces, refreshes outputs atomically):
    python -m voda.download.cmip6 pangeo --scenarios historical,ssp245,ssp585 --vars pr,tas,tasmin,tasmax --workers 2
    python -m voda.download.cmip6 assemble --source pangeo
    python -m voda.download.cmip6 stats

Pangeo ordering: pr+tas for historical/ssp245/ssp585 model by model first (a model/scenario is
usable once historical and the scenario both have pr and tas), then tasmin/tasmax, then the rest;
each model/scenario file is re-assembled as soon as one of its variables is fetched.

Options for ``nex``:
    --models M1,M2      (default: all in the bucket index except the duplicate GFDL-CM4_gr2)
    --scenarios S1,..   (default: historical,ssp245,ssp585,ssp126,ssp370 -> priority order)
    --vars V1,..        (default: pr,tasmin,tasmax[,tas]  then hurs,rsds,sfcWind by priority)
    --years 1981-2010,2041-2070   restrict to these year ranges
    --step N            take every N-th year inside each range (ensemble-signal pass)
    --plan NAME         "full" (default): every year, priority tiers (1) pr+tasmin+tasmax
                        [pr+tas if no tasmin/tasmax] historical/ssp245/ssp585, (2) ssp126/ssp370,
                        (3) hurs/rsds/sfcWind; models alphabetically inside a tier.
                        "signal": every 3rd year of 1981-2010 (1982..2009), 2041-2070 (2042..2069)
                        and 2071-2100 (2072..2099), pr+tas, all models, historical/ssp245/ssp585,
                        round-robin so an interrupted pass leaves a balanced sample.
    --workers N         concurrent download streams (threads, default 4, max 4; machine is shared)
    --decoders N        decode processes (default 3)
    --max-hours H       stop submitting new jobs after H hours

Design notes
------------
NEX-GDDP-CMIP6 files are NetCDF4/HDF5 with one chunk per day covering the whole globe
(1 x 600 x 1440, shuffle+deflate).  Any spatial subset therefore needs every chunk of the
file, i.e. ~100 % of the bytes (verified: chunks ~0.66 MB each, 365 per file, the domain
rows sit at 72-74 % of each chunk and the 4-byte shuffle spreads every value over all four
quarters of the decompressed stream, so a partial inflate cannot stop early).  Remote
"range reads" thus cost the full file.  Measured options: s3fs/fsspec in one event loop
~48 MB/s total; whole-object streaming GETs ~25-30 MB/s per stream (curl or requests),
roughly additive up to the proxy/bandwidth share (118 MB/s with 4 streams on an idle
link, ~55 MB/s with 3 streams while other harvesters ran).  Chosen: up to 4 curl streams
into RAM-backed temp files (/dev/shm), decoded in a separate process pool: daily chunks
are inflated with zlib-ng (1.5 s/file vs 3.7 s with HDF5's filter pipeline) and only the
domain bytes are un-shuffled and kept (cache in data/cache/cmip6/); global bytes are
deleted immediately.

``tas`` in NEX-GDDP-CMIP6 is *derived* as (tasmin+tasmax)/2 (file attribute ``comment``;
verified bit-identical for MPI-ESM1-2-HR ssp245 2050 v2.0), so for models that provide
tasmin/tasmax we do not download tas but derive it at assembly; where tas was downloaded
anyway (signal pass, or models without tasmin/tasmax) the downloaded field is used.

Everything is idempotent: cached slices are skipped, assembled files are rebuilt only when
the set of cached slices changed (attribute ``cache_signature``).
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import hashlib
import io
import json
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "cache" / "cmip6"
OUT = ROOT / "data" / "interim" / "cmip6"
LOG = ROOT / "data" / "logs" / "cmip6.log"

BBOX = (14.7, 48.2, 18.7, 50.4)  # lon_min, lat_min, lon_max, lat_max (WGS84)
VARS_ALL = ["pr", "tas", "tasmin", "tasmax", "hurs", "rsds", "sfcWind"]
SCEN_ALL = ["historical", "ssp245", "ssp585", "ssp126", "ssp370"]
PERIOD = {"historical": (1950, 2014)}
PERIOD.update({s: (2015, 2100) for s in SCEN_ALL[1:]})

NEX_BUCKET = "nex-gddp-cmip6"
NEX_HTTP = f"https://{NEX_BUCKET}.s3.us-west-2.amazonaws.com/"
NEX_INDEXES = ["index_md5.txt", "index_v1.1_md5.txt", "index_v1.2_md5.txt", "index_v2.0_md5.txt"]
NEX_DUPLICATES = {"GFDL-CM4_gr2"}  # same model as GFDL-CM4, different source grid
VER_RANK = {"": 0, "_v1.1": 1, "_v1.2": 2, "_v2.0": 3}
NEX_RES = 0.25

PANGEO_CSV = "https://storage.googleapis.com/cmip6/pangeo-cmip6.csv"

UNIT_OUT = {"pr": "mm/day", "tas": "degC", "tasmin": "degC", "tasmax": "degC",
            "hurs": "%", "rsds": "W m-2", "sfcWind": "m s-1"}
# plausible ranges of the converted daily values (QC)
RANGE = {"pr": (0, 400), "tas": (-45, 45), "tasmin": (-50, 40), "tasmax": (-40, 50),
         "hurs": (0, 105), "rsds": (0, 450), "sfcWind": (0, 40)}


def log(msg: str) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


# --------------------------------------------------------------------------- domain
def domain_index(lat: np.ndarray, lon: np.ndarray, res_lat: float, res_lon: float, min_cells: int = 3):
    """Index slices of cells overlapping BBOX plus one-cell margin (>= min_cells per axis).

    lon may be 0..360 or -180..180 (domain is east of Greenwich so both work)."""
    lon = np.where(lon > 180, lon - 360, lon)
    def sl(c, lo, hi, res):
        # cell overlaps bbox if |centre-limit| < res/2 ; one-cell margin -> 1.5 res
        idx = np.where((c >= lo - 1.5 * res) & (c <= hi + 1.5 * res))[0]
        while len(idx) < min_cells:
            idx = np.arange(max(idx.min() - 1, 0), min(idx.max() + 2, len(c)))
        return slice(int(idx.min()), int(idx.max()) + 1)
    return sl(lat, BBOX[1], BBOX[3], res_lat), sl(lon, BBOX[0], BBOX[2], res_lon)


# --------------------------------------------------------------------------- NEX inventory
def nex_inventory(refresh: bool = False) -> dict:
    """{(model, scen, var, year): dict(path, version, member, grid)} -- newest version only."""
    import requests
    d = CACHE / "nex_index"
    d.mkdir(parents=True, exist_ok=True)
    rx = re.compile(r"NEX-GDDP-CMIP6/([^/]+)/([^/]+)/([^/]+)/([^/]+)/[^/]*_(g\w+?)_(\d{4})(_v[\d.]+)?\.nc$")
    inv: dict = {}
    for name in NEX_INDEXES:
        f = d / name
        if refresh or not f.exists():
            r = requests.get(NEX_HTTP + name, timeout=120)
            r.raise_for_status()
            f.write_bytes(r.content)
        for line in f.read_text().splitlines():
            parts = line.split()
            if len(parts) != 2:
                continue
            m = rx.search(parts[1])
            if not m:
                continue
            mo, sc, me, v, g, y, ver = m.groups()
            ver = ver or ""
            key = (mo, sc, v, int(y))
            if key not in inv or VER_RANK.get(ver, 0) > VER_RANK.get(inv[key]["version"], 0):
                inv[key] = dict(path=parts[1], version=ver, member=me, grid=g, md5=parts[0])
    return inv


def nex_models(inv) -> list[str]:
    return sorted({k[0] for k in inv} - NEX_DUPLICATES)


def nex_cache_path(model, scen, var, year) -> Path:
    return CACHE / "nex" / model / scen / var / f"{year}.npz"


def _fast_slice(dset, raw, sy: slice, sx: slice) -> np.ndarray:
    """Domain slice of a (t, y, x) float32 dataset chunked (1, ny, nx) with shuffle+deflate.

    Inflates each daily chunk with zlib-ng (~2.5x faster than HDF5's own filter pipeline here)
    and un-shuffles only the domain bytes.  Falls back to h5py for any other layout."""
    nt, ny, nx = dset.shape
    pl = dset.id.get_create_plist()
    filters = [pl.get_filter(i)[0] for i in range(pl.get_nfilters())]
    if dset.chunks != (1, ny, nx) or dset.dtype != np.dtype("<f4") or filters != [2, 1]:
        return dset[:, sy, sx].astype("float32")
    try:
        from zlib_ng import zlib_ng as zl
    except ImportError:  # pragma: no cover
        import zlib as zl
    out = np.empty((nt, sy.stop - sy.start, sx.stop - sx.start), "float32")
    mv = memoryview(raw)
    for i in range(nt):
        ci = dset.id.get_chunk_info_by_coord((i, 0, 0))
        b = np.frombuffer(zl.decompress(mv[ci.byte_offset:ci.byte_offset + ci.size]), np.uint8)
        b = b.reshape(4, ny, nx)[:, sy, sx]
        out[i] = np.ascontiguousarray(b.transpose(1, 2, 0)).view("<f4")[..., 0]
    return out


SHM = Path("/dev/shm/voda_cmip6") if Path("/dev/shm").is_dir() else CACHE / "tmp"


def _nex_download(job: dict) -> Path:
    """Fetch one whole object to a RAM-backed temp file with curl (no GIL, ~25-30 MB/s per
    stream through the proxy).  Raises FileNotFoundError on 404, IOError after retries."""
    import subprocess
    import uuid
    SHM.mkdir(parents=True, exist_ok=True)
    url = NEX_HTTP + job["path"]
    tmp = SHM / f"{uuid.uuid4().hex}.nc"
    last = ""
    for attempt in range(5):
        r = subprocess.run(["curl", "-sS", "-L", "--fail-with-body", "--connect-timeout", "30",
                            "--speed-limit", "100000", "--speed-time", "60", "-o", str(tmp),
                            "-w", "%{http_code} %{size_download}", url], capture_output=True, text=True)
        code = r.stdout.split()[0] if r.stdout else "000"
        if code == "404":
            tmp.unlink(missing_ok=True)
            raise FileNotFoundError(url)
        if r.returncode == 0 and code == "200":
            return tmp
        last = f"curl rc={r.returncode} http={code} {r.stderr.strip()[:120]}"
        tmp.unlink(missing_ok=True)
        time.sleep(min(60, 3 * 2 ** attempt))
    raise IOError(last)


def _nex_decode(job: dict, path) -> dict:
    """Slice the domain out of one temp NEX file, save the cache npz, delete the temp (subprocess)."""
    import h5py
    t1 = time.time()
    path = Path(path)
    raw = path.read_bytes()
    path.unlink(missing_ok=True)
    dest = Path(job["dest"])
    url = NEX_HTTP + job["path"]
    try:
        with h5py.File(io.BytesIO(raw), "r") as h:
            v = job["var"]
            lat = h["lat"][:]
            lon = h["lon"][:]
            sy, sx = domain_index(lat, lon, NEX_RES, NEX_RES)
            data = _fast_slice(h[v], raw, sy, sx)
            tm = h["time"][:]
            ta = h["time"].attrs
            va = h[v].attrs
            fill = float(np.asarray(va.get("_FillValue", va.get("missing_value", 1e20))).ravel()[0])
            data[data >= fill * 0.99] = np.nan
            dec = lambda x: x.decode() if isinstance(x, bytes) else str(x)  # noqa: E731
            meta = dict(time_units=dec(ta["units"]), calendar=dec(ta.get("calendar", b"standard")),
                        units=dec(va["units"]), url=url, version=job["version"], nbytes=len(raw),
                        cmip6_license=dec(h.attrs.get("cmip6_license", b"")))
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.stem + ".part.npz")
        np.savez(tmp, data=data, time=tm, lat=lat[sy], lon=np.where(lon[sx] > 180, lon[sx] - 360, lon[sx]),
                 meta=json.dumps(meta))
        os.replace(tmp, dest)
        return dict(job, status="ok", nbytes=len(raw), decode_secs=time.time() - t1)
    except Exception as e:  # noqa: BLE001
        return dict(job, status=f"fail:decode {type(e).__name__}: {str(e)[:150]}", nbytes=len(raw))


def _nex_fetch(job: dict) -> dict:
    """Download + decode in one call (single-file use / debugging)."""
    if Path(job["dest"]).exists():
        return dict(job, status="skip", nbytes=0)
    t0 = time.time()
    try:
        raw = _nex_download(job)
    except FileNotFoundError:
        return dict(job, status="fail:404", nbytes=0)
    except Exception as e:  # noqa: BLE001
        return dict(job, status=f"fail:{e}", nbytes=0)
    r = _nex_decode(job, raw)
    r["dl_secs"] = time.time() - t0 - r.get("decode_secs", 0)
    return r


SIGNAL_YEARS = {"historical": list(range(1982, 2011, 3)),
                "future": list(range(2042, 2070, 3)) + list(range(2072, 2101, 3))}


def nex_jobs(inv, models=None, scenarios=None, variables=None, years=None, step=1, plan="full"):
    """Ordered job list.  plan=full: priority tiers of the task description; plan=signal:
    every 3rd year in 1981-2010 / 2041-2070 / 2071-2100, pr+tas, hist/ssp245/ssp585."""
    models = models or nex_models(inv)
    have = defaultdict(set)
    for (mo, sc, v, y) in inv:
        have[(mo, sc)].add(v)
    def mk(mo, sc, v, y):
        k = (mo, sc, v, y)
        if k not in inv:
            return None
        e = inv[k]
        return dict(model=mo, scen=sc, var=v, year=y, path=e["path"], version=e["version"],
                    member=e["member"], grid=e["grid"], dest=str(nex_cache_path(mo, sc, v, y)))
    jobs = []
    if plan == "signal":
        # round-robin: each round adds one more sampled year to every window of every
        # model/scenario, so an interrupted pass still leaves a balanced sample
        wins = []
        for sc in scenarios or ["historical", "ssp245", "ssp585"]:
            if sc == "historical":
                wins.append((sc, SIGNAL_YEARS["historical"]))
            else:
                fy = SIGNAL_YEARS["future"]
                wins += [(sc, fy[:len(fy) // 2]), (sc, fy[len(fy) // 2:])]
        order = [5, 0, 8, 2, 6, 3, 9, 1, 7, 4]  # spread the first rounds across each window
        for k in order:
            for sc, yrs in wins:
                if k >= len(yrs):
                    continue
                for mo in models:
                    for v in variables or ["pr", "tas"]:
                        j = mk(mo, sc, v, yrs[k])
                        if j:
                            jobs.append(j)
        return jobs
    # full plan: tiers
    def p1vars(mo, sc):
        hv = have[(mo, sc)]
        vs = ["pr", "tasmin", "tasmax"] if {"tasmin", "tasmax"} <= hv else ["pr", "tas"]
        return [v for v in vs if v in hv]
    tiers = [
        (["historical", "ssp245", "ssp585"], p1vars),
        (["ssp126", "ssp370"], p1vars),
        (SCEN_ALL, lambda mo, sc: [v for v in ("hurs", "rsds", "sfcWind") if v in have[(mo, sc)]]),
    ]
    yr_ok = None
    if years:
        rngs = [tuple(int(x) for x in r.split("-")) if "-" in r else (int(r), int(r)) for r in years.split(",")]
        yr_ok = lambda y: any(a <= y <= b for a, b in rngs) and (y - min(a for a, _ in rngs)) % step == 0  # noqa: E731
    for scs, vf in tiers:
        scs = [s for s in scs if not scenarios or s in scenarios]
        for mo in models:
            for sc in scs:
                y0, y1 = PERIOD[sc]
                for v in vf(mo, sc):
                    if variables and v not in variables:
                        continue
                    for y in range(y0, y1 + 1):
                        if yr_ok and not yr_ok(y):
                            continue
                        j = mk(mo, sc, v, y)
                        if j:
                            jobs.append(j)
    return jobs


def run_nex(args) -> None:
    inv = nex_inventory()
    sp = lambda s: s.split(",") if s else None  # noqa: E731
    jobs = nex_jobs(inv, sp(args.models), sp(args.scenarios), sp(args.vars), args.years, args.step, args.plan)
    todo = [j for j in jobs if not Path(j["dest"]).exists()]
    log(f"nex plan={args.plan}: {len(jobs)} jobs, {len(jobs) - len(todo)} cached, {len(todo)} to fetch, "
        f"workers={args.workers}")
    if not todo:
        return
    for f in SHM.glob("*.nc"):  # stale temp files of an interrupted run
        f.unlink(missing_ok=True)
    t0 = time.time()
    deadline = t0 + args.max_hours * 3600 if args.max_hours else None
    import threading
    stats_ = dict(done=0, nbytes=0, nfail=0)
    fails = []
    lock = threading.Lock()
    inflight = threading.BoundedSemaphore(args.workers + args.decoders)  # caps buffered bytes
    it = iter(todo)
    decoders = cf.ProcessPoolExecutor(args.decoders)

    def finish(r):
        with lock:
            stats_["done"] += 1
            stats_["nbytes"] += r.get("nbytes", 0)
            if r["status"].startswith("fail"):
                stats_["nfail"] += 1
                fails.append(r)
                log(f"FAIL {r['path']} {r['status']}")
            d = stats_["done"]
            if d % 25 == 0:
                el = time.time() - t0
                log(f"  {d}/{len(todo)} files, {stats_['nbytes'] / 1e9:.1f} GB, "
                    f"{stats_['nbytes'] / 1e6 / max(el, 1):.0f} MB/s, {d / max(el, 1) * 3600:.0f} files/h, "
                    f"fails {stats_['nfail']}, elapsed {el / 60:.1f} min")

    def downloader():
        while True:
            if deadline and time.time() > deadline:
                return
            with lock:
                j = next(it, None)
            if j is None:
                return
            inflight.acquire()
            try:
                raw = _nex_download(j)
            except FileNotFoundError:
                inflight.release()
                finish(dict(j, status="fail:404", nbytes=0))
                continue
            except Exception as e:  # noqa: BLE001
                inflight.release()
                finish(dict(j, status=f"fail:{e}", nbytes=0))
                continue
            fut = decoders.submit(_nex_decode, j, raw)
            del raw
            fut.add_done_callback(lambda f: (inflight.release(), finish(f.result())))

    threads = [threading.Thread(target=downloader, daemon=True) for _ in range(args.workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    decoders.shutdown(wait=True)
    el = time.time() - t0
    log(f"nex done: {stats_['done']} files, {stats_['nbytes'] / 1e9:.1f} GB in {el / 60:.1f} min "
        f"({stats_['nbytes'] / 1e6 / max(el, 1):.0f} MB/s), fails {stats_['nfail']}")
    if fails:
        with open(CACHE / "nex_failures.json", "a") as f:
            for r in fails:
                f.write(json.dumps({k: r[k] for k in ("path", "status")}) + "\n")


# --------------------------------------------------------------------------- Pangeo raw CMIP6
def pangeo_catalog(refresh=False, dedup=True):
    import pandas as pd
    import requests
    f = CACHE / "pangeo-cmip6.csv"
    if refresh or not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(requests.get(PANGEO_CSV, timeout=300).content)
    df = pd.read_csv(f)
    df = df[(df.table_id == "day") & df.variable_id.isin(VARS_ALL) & df.experiment_id.isin(SCEN_ALL)]
    df = df[((df.experiment_id == "historical") & (df.activity_id == "CMIP")) |
            ((df.experiment_id != "historical") & (df.activity_id == "ScenarioMIP"))]
    df = df.sort_values("version")
    if not dedup:
        return df
    return df.drop_duplicates(["source_id", "experiment_id", "member_id", "variable_id", "grid_label"], keep="last")


def pangeo_select(df):
    """First member per model: the member covering most (experiment, variable) pairs, r1i1p1f1 preferred
    on ties, then lexical order; one grid_label per model (gn preferred)."""
    rows = []
    for mo, g in df.groupby("source_id"):
        if "historical" not in set(g.experiment_id) or len(set(g.experiment_id)) < 2:
            continue
        gl = "gn" if "gn" in set(g.grid_label) else sorted(set(g.grid_label))[0]
        g = g[g.grid_label == gl]
        cov = g.groupby("member_id").size()
        cov = cov[[m for m in cov.index if not g[(g.member_id == m) & (g.experiment_id == "historical")].empty]]
        if cov.empty:
            continue
        best = sorted(cov.index, key=lambda m: (-cov[m], m != "r1i1p1f1", m))[0]
        rows.append(g[g.member_id == best])
    import pandas as pd
    return pd.concat(rows) if rows else df.iloc[:0]


def _pangeo_fetch(job: dict) -> dict:
    import xarray as xr
    dest = Path(job["dest"])
    if dest.exists():
        return dict(job, status="skip")
    t0 = time.time()
    y0, y1 = PERIOD[job["scen"]]
    need = (y1 - y0 + 1) * 360 * 0.8
    tried = []
    try:
        for zstore in job["candidates"]:
            ds = xr.open_zarr(zstore, storage_options={"token": "anon"}, consolidated=True,
                              decode_times=xr.coders.CFDatetimeCoder(use_cftime=True))
            latn = "lat" if "lat" in ds.coords else "latitude"
            lonn = "lon" if "lon" in ds.coords else "longitude"
            lat, lon = ds[latn].values, ds[lonn].values
            if lat.ndim != 1:
                tried.append("curvilinear")
                continue
            n_in = int(((ds.time.dt.year >= y0) & (ds.time.dt.year <= y1)).sum())
            if n_in < need:  # e.g. a newer version that only holds the 2101-2300 extension
                tried.append(f"{zstore.split('/')[-6]}/{zstore.split('/')[-2]}:{n_in}d")
                continue
            break
        else:
            return dict(job, status=f"fail:no store covers {y0}-{y1} ({'; '.join(tried)})",
                        secs=time.time() - t0)
        job = dict(job, zstore=zstore, member=zstore.split("/")[-6], version=zstore.split("/")[-2])
        rl, rn = float(np.abs(np.diff(lat)).mean()), float(np.abs(np.diff(lon)).mean())
        if lat[0] > lat[-1]:
            ds = ds.isel({latn: slice(None, None, -1)})
            lat = lat[::-1]
        sy, sx = domain_index(lat, lon, rl, rn, min_cells=3)
        da = ds[job["var"]].isel({latn: sy, lonn: sx})
        da = da.isel(time=np.where((da.time.dt.year >= y0).values & (da.time.dt.year <= y1).values)[0])
        data = da.values.astype("float32")
        tt = da.time.values
        cal = tt[0].calendar if hasattr(tt[0], "calendar") else "proleptic_gregorian"
        import cftime
        tnum = cftime.date2num(tt, "days since 1850-01-01", calendar=cal)
        meta = dict(time_units="days since 1850-01-01", calendar=cal, units=da.attrs.get("units", ""),
                    url=job["zstore"], version=str(job["version"]), res=[rl, rn], member=job["member"],
                    license=str(ds.attrs.get("license", ""))[:300], skipped_stores="; ".join(tried))
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.stem + ".part.npz")
        lo = ds[lonn].values[sx]
        np.savez(tmp, data=data, time=tnum, lat=lat[sy], lon=np.where(lo > 180, lo - 360, lo), meta=json.dumps(meta))
        os.replace(tmp, dest)
        return dict(job, status="ok", secs=time.time() - t0)
    except Exception as e:  # noqa: BLE001
        return dict(job, status=f"fail:{type(e).__name__}: {str(e)[:150]}", secs=time.time() - t0)


def run_pangeo(args) -> None:
    full = pangeo_catalog(dedup=False)
    sel = pangeo_select(pangeo_catalog())
    sp = lambda s: s.split(",") if s else None  # noqa: E731
    models, scens, vs = sp(args.models), sp(args.scenarios) or SCEN_ALL, sp(args.vars) or VARS_ALL
    jobs = []
    rnum = lambda m: tuple(int(x) for x in re.findall(r"\d+", m))  # noqa: E731
    for mo, g in sel.groupby("source_id"):
        if models and mo not in models:
            continue
        best, gl = g.member_id.iloc[0], g.grid_label.iloc[0]
        fm = full[(full.source_id == mo) & (full.grid_label == gl)]
        for (sc, v), h in fm.groupby(["experiment_id", "variable_id"]):
            if sc not in scens or v not in vs:
                continue
            # chosen member first (newest version first), then the other members in r/i/p/f order
            h = h.assign(_own=h.member_id != best, _r=h.member_id.map(rnum))
            h = h.sort_values(["_own", "_r", "version"], ascending=[True, True, False])
            jobs.append(dict(model=mo, scen=sc, var=v, member=best, grid=gl, candidates=list(h.zstore),
                             zstore=h.zstore.iloc[0], version=h.version.iloc[0],
                             dest=str(CACHE / "pangeo" / mo / sc / f"{v}.npz")))
    order = {s: i for i, s in enumerate(SCEN_ALL)}
    vord = {v: i for i, v in enumerate(VARS_ALL)}
    # usable sets first: pr+tas of historical+ssp245+ssp585 model by model, then tasmin/tasmax,
    # then hurs/rsds/sfcWind, then ssp126/ssp370
    tier = lambda j: (order[j["scen"]] > 2, 0 if j["var"] in ("pr", "tas") else 1 if j["var"] in ("tasmin", "tasmax") else 2)  # noqa: E731
    jobs.sort(key=lambda j: (tier(j), j["model"], order[j["scen"]], vord[j["var"]]))
    todo = [j for j in jobs if not Path(j["dest"]).exists()]
    log(f"pangeo: {len(jobs)} jobs, {len(todo)} to fetch")
    t0 = time.time()
    deadline = t0 + args.max_hours * 3600 if args.max_hours else None
    with cf.ProcessPoolExecutor(min(args.workers, 3)) as ex:  # pass --workers 2 on a busy machine
        futs = {}
        it = iter(todo)
        def submit():
            if deadline and time.time() > deadline:
                return
            j = next(it, None)
            if j:
                futs[ex.submit(_pangeo_fetch, j)] = j
        for _ in range(min(args.workers, 3)):
            submit()
        while futs:
            fin, _ = cf.wait(list(futs), return_when=cf.FIRST_COMPLETED)
            for f in fin:
                futs.pop(f)
                r = f.result()
                log(f"pangeo {r['model']} {r['scen']} {r['var']} {r.get('member', '')}: {r['status']} "
                    f"({r.get('secs', 0):.0f}s)")
                submit()
                # incremental assembly: refresh this model/scenario file now (atomic rename)
                if r["status"] == "ok":
                    try:
                        assemble("pangeo", only={(r["model"], r["scen"])})
                    except Exception as e:  # noqa: BLE001
                        log(f"assemble {r['model']} {r['scen']} failed: {type(e).__name__}: {e}")


# --------------------------------------------------------------------------- assemble
def _convert_units(var, a, units):
    u = units.strip()
    if var == "pr":
        if u in ("kg m-2 s-1", "kg m-2 s-1 ", "kg/m2/s", "kg m^-2 s^-1"):
            return a * 86400.0, "kg m-2 s-1 *86400"
        if u in ("mm/day", "mm d-1", "mm"):
            return a, "none"
    elif var in ("tas", "tasmin", "tasmax"):
        if u == "K":
            return a - 273.15, "K -273.15"
        if u in ("degC", "C", "Celsius"):
            return a, "none"
    elif var == "hurs" and u == "%":
        return a, "none"
    elif var == "rsds" and u in ("W m-2", "W/m2", "W m^-2"):
        return a, "none"
    elif var == "sfcWind" and u in ("m s-1", "m/s"):
        return a, "none"
    raise ValueError(f"unexpected units {var}: {units!r}")


def _cache_dirs(source):
    base = CACHE / source
    if not base.exists():
        return []
    return sorted((p.parent.name, p.name) for p in base.glob("*/*") if p.is_dir())


def _load_pieces(source, model, scen):
    """-> {var: list of (time_num, data, lat, lon, meta)}"""
    base = CACHE / source / model / scen
    out = defaultdict(list)
    files = sorted(base.glob("*/*.npz")) if source == "nex" else sorted(base.glob("*.npz"))
    for f in files:
        if ".part" in f.name:
            continue
        var = f.parent.name if source == "nex" else f.stem
        z = np.load(f, allow_pickle=False)
        out[var].append((z["time"], z["data"], z["lat"], z["lon"], json.loads(str(z["meta"]))))
    return out, files


def _to_daily_standard(var, tnum, data, meta, lat, lon):
    """Native-calendar pieces -> xarray DataArray on a proleptic-Gregorian daily axis (00:00)."""
    import cftime
    import pandas as pd
    import xarray as xr
    cal = meta["calendar"]
    dates = cftime.num2date(tnum, meta["time_units"], calendar=cal)
    t = xr.DataArray(dates, dims="time")
    da = xr.DataArray(data, dims=("time", "lat", "lon"), coords={"time": dates, "lat": lat, "lon": lon})
    da = da.assign_coords(time=da.indexes["time"].floor("D") if hasattr(da.indexes["time"], "floor")
                          else [cftime.datetime(d.year, d.month, d.day, calendar=cal) for d in dates])
    da = da.sortby("time")
    _, uniq = np.unique(da.time.values, return_index=True)
    ndup = da.sizes["time"] - len(uniq)
    da = da.isel(time=np.sort(uniq))
    if cal in ("360_day",):
        da = da.convert_calendar("proleptic_gregorian", align_on="year", missing=np.nan, use_cftime=False)
    elif cal in ("noleap", "365_day", "all_leap", "366_day", "julian"):
        da = da.convert_calendar("proleptic_gregorian", missing=np.nan, use_cftime=False)
    else:
        idx = pd.DatetimeIndex([pd.Timestamp(d.year, d.month, d.day) for d in da.time.values])
        da = da.assign_coords(time=idx)
    del t
    return da, ndup


def _fill_single_days(da):
    """Fill isolated all-NaN days (inserted by calendar conversion) with the mean of the
    neighbouring day(s) of the same year; longer gaps (unharvested years) stay NaN."""
    import pandas as pd
    a = da.values.copy()
    yr = pd.DatetimeIndex(da.time.values).year.values
    empty = np.isnan(a).reshape(len(a), -1).all(1)
    for t in np.where(empty)[0]:
        nb = [k for k in (t - 1, t + 1) if 0 <= k < len(a) and not empty[k] and yr[k] == yr[t]]
        if nb:
            a[t] = np.mean([a[k] for k in nb], axis=0)
    return da.copy(data=a)


def assemble(source="nex", force=False, only=None) -> list[dict]:
    import pandas as pd
    import xarray as xr
    outdir = OUT / ("nex-gddp-cmip6" if source == "nex" else "pangeo-cmip6")
    outdir.mkdir(parents=True, exist_ok=True)
    rows = []
    for model, scen in _cache_dirs(source):
        if only is not None and (model, scen) not in only:
            continue
        pieces, files = _load_pieces(source, model, scen)
        if not pieces:
            continue
        sig = hashlib.md5("|".join(f"{f.relative_to(CACHE)}:{f.stat().st_size}" for f in files).encode()).hexdigest()
        dest = outdir / f"{model}_{scen}.nc"
        if dest.exists() and not force:
            try:
                with xr.open_dataset(dest) as o:
                    if o.attrs.get("cache_signature") == sig:
                        continue
            except Exception:  # noqa: BLE001
                pass
        y0, y1 = PERIOD[scen]
        full = pd.date_range(f"{y0}-01-01", f"{y1}-12-31", freq="D")
        dvars, notes, cal0, years_by_var, ndups, conv = {}, [], None, {}, {}, {}
        lat = lon = None
        native_res = None
        for var, plist in pieces.items():
            plist.sort(key=lambda p: p[0][0])
            meta = plist[0][4]
            cal0 = meta["calendar"]
            lat, lon = plist[0][2], plist[0][3]
            native_res = meta.get("res", [NEX_RES, NEX_RES])
            parts, ndups[var] = [], 0
            for tnum, data, _, _, pm in plist:  # each piece is a continuous run (one year for NEX)
                data, conv[var] = _convert_units(var, data, pm["units"])
                d1, nd = _to_daily_standard(var, tnum, data, pm, lat, lon)
                parts.append(d1)
                ndups[var] += nd
            da = xr.concat(parts, "time") if len(parts) > 1 else parts[0]
            _, uniq = np.unique(da.time.values, return_index=True)
            ndups[var] += da.sizes["time"] - len(uniq)
            da = da.isel(time=np.sort(uniq))
            yrs = sorted(set(pd.DatetimeIndex(da.time.values).year))
            years_by_var[var] = yrs
            # fill only the calendar-conversion holes (isolated days inside harvested years)
            if cal0 not in ("proleptic_gregorian", "standard", "gregorian"):
                da = _fill_single_days(da)
            da = da.reindex(time=full)
            dvars[var] = da.astype("float32")
            versions = sorted({p[4].get("version", "") for p in plist})
            notes.append(f"{var}: {len(plist)} pieces, versions {versions or ['-']}, units {meta['units']} -> "
                         f"{UNIT_OUT[var]}")
        if "tas" not in dvars and "tasmin" in dvars and "tasmax" in dvars:
            dvars["tas"] = ((dvars["tasmin"] + dvars["tasmax"]) / 2).astype("float32")
            dvars["tas"].attrs["derivation"] = "(tasmin+tasmax)/2, identical to the NEX-GDDP-CMIP6 tas definition"
            years_by_var["tas"] = sorted(set(years_by_var["tasmin"]) & set(years_by_var["tasmax"]))
        elif "tas" in dvars and "tasmin" in dvars and "tasmax" in dvars and source == "nex":
            der = ((dvars["tasmin"] + dvars["tasmax"]) / 2)
            dvars["tas"] = dvars["tas"].fillna(der).astype("float32")
            years_by_var["tas"] = sorted(set(years_by_var["tas"]) | (set(years_by_var["tasmin"]) & set(years_by_var["tasmax"])))
        ds = xr.Dataset(dvars)
        for v in ds.data_vars:
            ds[v].attrs.update(units=UNIT_OUT[v], years_present=_ranges(years_by_var[v]))
        ds["lat"].attrs.update(units="degrees_north", standard_name="latitude")
        ds["lon"].attrs.update(units="degrees_east", standard_name="longitude")
        member = _member_of(source, model, scen)
        ds.attrs.update(
            title=f"{'NEX-GDDP-CMIP6' if source == 'nex' else 'CMIP6 (Pangeo GCS)'} {model} {scen} {member}, "
                  f"daily, subset to Povodi Moravy domain",
            source_dataset="NASA NEX-GDDP-CMIP6 (BCSD, 0.25 deg)" if source == "nex" else "CMIP6 raw model output, Pangeo gs://cmip6",
            model=model, scenario=scen, member=member, original_calendar=cal0,
            calendar_conversion=("none" if cal0 in ("proleptic_gregorian", "standard", "gregorian") else
                                 f"xarray convert_calendar(proleptic_gregorian{', align_on=year' if cal0 == '360_day' else ''})"
                                 " then the inserted single missing days are filled by linear interpolation (mean of the two neighbouring days)"),
            domain_bbox_lonlat=str(BBOX), domain_margin="one native grid cell (>=3x3 cells)",
            native_resolution_deg=str(native_res), years_harvested=_ranges(years_by_var.get("pr", [])),
            harvest_complete=int(all(len(y) == y1 - y0 + 1 for y in years_by_var.values())),
            duplicated_time_steps_dropped=json.dumps(ndups), unit_conversion=json.dumps(conv),
            processing="; ".join(notes), cache_signature=sig,
            history=f"{time.strftime('%Y-%m-%d')} voda.download.cmip6 assemble",
        )
        enc = {v: dict(zlib=True, complevel=4, dtype="float32", chunksizes=(366, ds.sizes["lat"], ds.sizes["lon"]))
               for v in ds.data_vars}
        enc["time"] = dict(units="days since 1850-01-01", calendar="proleptic_gregorian", dtype="float64")
        tmp = dest.with_name(f".{dest.stem}.{os.getpid()}.nc.part")
        ds.to_netcdf(tmp, encoding=enc, engine="netcdf4")
        os.replace(tmp, dest)
        log(f"assembled {dest} vars={list(ds.data_vars)} years={ds.attrs['years_harvested']}")
    return rows


def _ranges(yrs) -> str:
    yrs = sorted(yrs)
    if not yrs:
        return ""
    out, a, b = [], yrs[0], yrs[0]
    for y in yrs[1:]:
        if y == b + 1:
            b = y
        else:
            out.append(f"{a}-{b}" if a != b else f"{a}")
            a = b = y
    out.append(f"{a}-{b}" if a != b else f"{a}")
    return ",".join(out)


_INV = None


def _member_of(source, model, scen):
    global _INV
    if source == "nex":
        if _INV is None:
            _INV = nex_inventory()
        for (mo, sc, v, y), e in _INV.items():
            if mo == model and sc == scen:
                return e["member"]
        return ""
    mem = set()
    for f in (CACHE / "pangeo" / model / scen).glob("*.npz"):
        if ".part" not in f.name:
            mem.add(json.loads(str(np.load(f)["meta"])).get("url", "").split("/")[-6])
    return "+".join(sorted(mem))


# --------------------------------------------------------------------------- QC / stats
def basin_weights(lat, lon):
    """Fraction of each grid cell inside the model domain (data/model/units.gpkg union);
    falls back to the BBOX if that file is missing."""
    from shapely.geometry import box
    res_y = float(np.abs(np.diff(lat)).mean()) if len(lat) > 1 else NEX_RES
    res_x = float(np.abs(np.diff(lon)).mean()) if len(lon) > 1 else NEX_RES
    poly, how = None, "bbox"
    f = ROOT / "data" / "model" / "units.gpkg"
    if f.exists():
        try:
            import geopandas as gpd
            poly = gpd.read_file(f).to_crs(4326).union_all()
            how = "units.gpkg"
        except Exception:  # noqa: BLE001
            poly = None
    if poly is None:
        poly = box(*BBOX)
    w = np.zeros((len(lat), len(lon)))
    for i, la in enumerate(lat):
        for j, lo in enumerate(lon):
            c = box(lo - res_x / 2, la - res_y / 2, lo + res_x / 2, la + res_y / 2)
            w[i, j] = c.intersection(poly).area / c.area * np.cos(np.deg2rad(la))
    return w / w.sum(), how


PERIODS = {"1981-2010": (1981, 2010), "2041-2070": (2041, 2070), "2071-2100": (2071, 2100)}
SEASONS = {"DJF": (12, 1, 2), "MAM": (3, 4, 5), "JJA": (6, 7, 8), "SON": (9, 10, 11)}


def stats() -> None:
    import pandas as pd
    import xarray as xr
    rows, index = [], []
    wcache = {}
    for src_dir in sorted(p for p in OUT.iterdir() if p.is_dir()):
        for f in sorted(src_dir.glob("*.nc")):
            ds = xr.open_dataset(f)
            key = (tuple(np.round(ds.lat.values, 4)), tuple(np.round(ds.lon.values, 4)))
            if key not in wcache:
                wcache[key] = basin_weights(ds.lat.values, ds.lon.values)
            w, how = wcache[key]
            W = xr.DataArray(w, dims=("lat", "lon"), coords={"lat": ds.lat, "lon": ds.lon})
            flags = []
            for v in ds.data_vars:
                a = ds[v]
                if bool(a.isnull().all()):
                    flags.append(f"{v}:all-NaN")
                    continue
                lo, hi = RANGE[v]
                mn, mx = float(a.min()), float(a.max())
                if mn < lo - 1e-3 or mx > hi:
                    flags.append(f"{v}:range[{mn:.1f},{mx:.1f}]")
            # gaps: missing days inside harvested years
            yrs = sorted({int(y) for y in pd.DatetimeIndex(ds.time.values).year})
            bm = {v: (ds[v] * W).sum(("lat", "lon"), min_count=1) for v in ("pr", "tas") if v in ds}
            for v, s in bm.items():
                s = s.to_series()
                got = s.groupby(s.index.year).count()
                partial = got[(got > 0) & (got < 365)]
                if len(partial):
                    flags.append(f"{v}:partial-years{list(partial.index)[:5]}")
            if "duplicated_time_steps_dropped" in ds.attrs:
                d = json.loads(ds.attrs["duplicated_time_steps_dropped"])
                if any(d.values()):
                    flags.append(f"duplicated-steps{d}")
            src = src_dir.name
            index.append(dict(source=src, model=ds.attrs["model"], member=ds.attrs.get("member", ""),
                              scenario=ds.attrs["scenario"], variables=" ".join(ds.data_vars),
                              period=f"{str(ds.time.values[0])[:10]}..{str(ds.time.values[-1])[:10]}",
                              years_harvested=ds.attrs.get("years_harvested", ""),
                              harvest_complete=ds.attrs.get("harvest_complete", ""),
                              native_resolution_deg=ds.attrs.get("native_resolution_deg", ""),
                              calendar=ds.attrs.get("original_calendar", ""),
                              file=str(f.relative_to(ROOT)), size_MB=round(f.stat().st_size / 1e6, 2)))
            for pname, (a, b) in PERIODS.items():
                rec = dict(source=src, model=ds.attrs["model"], scenario=ds.attrs["scenario"], period=pname,
                           basin_mask=how)
                if "pr" in bm:
                    s = bm["pr"].sel(time=slice(f"{a}-01-01", f"{b}-12-31")).to_series()
                    cnt = s.groupby(s.index.year).count()
                    full = cnt[cnt >= 365].index
                    rec["n_years_pr"] = len(full)
                    if len(full):
                        s2 = s[s.index.year.isin(full)]
                        rec["P_annual_mm"] = round(float(s2.groupby(s2.index.year).sum().mean()), 1)
                        for sn, ms in SEASONS.items():
                            ss = s2[s2.index.month.isin(ms)]
                            rec[f"P_{sn}_mm"] = round(float(ss.groupby(ss.index.year).sum().mean()), 1)
                if "tas" in bm:
                    s = bm["tas"].sel(time=slice(f"{a}-01-01", f"{b}-12-31")).to_series().dropna()
                    rec["n_years_tas"] = int((s.groupby(s.index.year).count() >= 365).sum())
                    if len(s):
                        rec["T_annual_C"] = round(float(s.mean()), 2)
                        for sn, ms in SEASONS.items():
                            rec[f"T_{sn}_C"] = round(float(s[s.index.month.isin(ms)].mean()), 2)
                if rec.get("n_years_pr") or rec.get("n_years_tas"):
                    if "P_annual_mm" in rec and not (300 < rec["P_annual_mm"] < 1500):
                        flags.append(f"implausible-P{pname}={rec['P_annual_mm']}")
                    if "T_annual_C" in rec and not (2 < rec["T_annual_C"] < 25):
                        flags.append(f"implausible-T{pname}={rec['T_annual_C']}")
                    rows.append(rec)
            for r in rows:
                if r["source"] == src and r["model"] == ds.attrs["model"] and r["scenario"] == ds.attrs["scenario"]:
                    r["flags"] = ";".join(flags)
            index[-1]["flags"] = ";".join(flags)
            ds.close()
    if rows:
        pd.DataFrame(rows).to_csv(OUT / "summary_stats.csv", index=False)
    if index:
        pd.DataFrame(index).to_csv(OUT / "INDEX.csv", index=False)
    log(f"stats: {len(index)} files, {len(rows)} period rows -> summary_stats.csv, INDEX.csv")


def deltas() -> "object":
    """Ensemble change signals (future period minus the model's own historical 1981-2010)."""
    import pandas as pd
    s = pd.read_csv(OUT / "summary_stats.csv")
    out = []
    for src, g in s.groupby("source"):
        ref = g[(g.scenario == "historical") & (g.period == "1981-2010")].set_index("model")
        for (sc, per), h in g[g.scenario != "historical"].groupby(["scenario", "period"]):
            if per == "1981-2010":
                continue
            h = h.set_index("model")
            m = h.index.intersection(ref.index)
            for k in ["annual"] + list(SEASONS):
                tcol, pcol = f"T_{k}_C", f"P_{k}_mm"
                dT = (h.loc[m, tcol] - ref.loc[m, tcol]).dropna()
                dP = (100 * (h.loc[m, pcol] / ref.loc[m, pcol] - 1)).dropna()
                out.append(dict(source=src, scenario=sc, period=per, season=k, n_models=len(dT),
                                dT_med=dT.median(), dT_p10=dT.quantile(.1), dT_p90=dT.quantile(.9),
                                dP_med=dP.median(), dP_p10=dP.quantile(.1), dP_p90=dP.quantile(.9)))
    d = pd.DataFrame(out).round(2)
    d.to_csv(OUT / "ensemble_deltas.csv", index=False)
    return d


def source_files() -> "object":
    """data/interim/cmip6/source_files.csv: every remote object a cached slice came from."""
    import pandas as pd
    rows = []
    for f in sorted((CACHE / "nex").glob("*/*/*/*.npz")):
        if ".part" in f.name:
            continue
        m = json.loads(str(np.load(f)["meta"]))
        mo, sc, v = f.parts[-4:-1]
        rows.append(dict(source="nex-gddp-cmip6", model=mo, scenario=sc, variable=v, year=int(f.stem),
                         version=m.get("version", "").lstrip("_") or "v1.0(unversioned)",
                         url=m["url"], s3_uri="s3://" + NEX_BUCKET + "/" + m["url"].split(".amazonaws.com/")[1],
                         bytes_read=m.get("nbytes", ""), units=m["units"], calendar=m["calendar"]))
    for f in sorted((CACHE / "pangeo").glob("*/*/*.npz")):
        if ".part" in f.name:
            continue
        m = json.loads(str(np.load(f)["meta"]))
        mo, sc = f.parts[-3:-1]
        rows.append(dict(source="pangeo-cmip6", model=mo, scenario=sc, variable=f.stem, year="",
                         version=m.get("version", ""), url=m["url"], s3_uri=m["url"], bytes_read="",
                         units=m["units"], calendar=m["calendar"]))
    d = pd.DataFrame(rows)
    d.to_csv(OUT / "source_files.csv", index=False)
    return d


MANIFEST_TEXT = """# CMIP6 daily projections for the Povodí Moravy domain — MANIFEST

Generated by `python -m voda.download.cmip6` (module `voda/download/cmip6.py`) on {date}.
Re-run the same command to resume/extend: cached slices (`data/cache/cmip6/`) are skipped and
the assembled files are rebuilt only when their set of cached slices changed.

## Domain
WGS84 bbox lon {bbox[0]}–{bbox[2]}, lat {bbox[1]}–{bbox[3]}, plus a one-native-cell margin
(cells whose centre lies within 1.5 cell widths of the bbox edges; at least 3×3 cells).
NEX-GDDP-CMIP6: 12 lat × 19 lon cells of 0.25° (centres 47.875–50.625 N, 14.375–18.875 E).

## Sources
### A. NASA NEX-GDDP-CMIP6 (primary)
* Bucket: `s3://nex-gddp-cmip6/NEX-GDDP-CMIP6/<model>/<scenario>/<member>/<var>/<var>_day_<model>_<scenario>_<member>_<grid>_<year>[_v1.1|_v1.2|_v2.0].nc`
  (anonymous, us-west-2; read over HTTPS `https://nex-gddp-cmip6.s3.us-west-2.amazonaws.com/...`).
  File inventory from the bucket's `index_md5.txt`, `index_v1.1_md5.txt`, `index_v1.2_md5.txt`, `index_v2.0_md5.txt`;
  the newest version is used for every (model, scenario, variable, year) (v2.0 > v1.2 > v1.1 > unversioned).
  Every object actually read is listed with its exact URL and version in `source_files.csv`.
* Citation: Thrasher, B., Wang, W., Michaelis, A., Melton, F., Lee, T., Nemani, R. (2022): NASA Global Daily
  Downscaled Projections, CMIP6. Scientific Data 9, 262, doi:10.1038/s41597-022-01393-4. Tech notes:
  `s3://nex-gddp-cmip6/NEX-GDDP-CMIP6-Tech_Note.pdf`, `...-v2-Tech_Note.pdf`. Method: BCSD (Thrasher et al. 2012,
  HESS 16, 3309) against GMFD observations.
* Licence: per-model CMIP6 licence recorded in each file's `cmip6_license` attribute (CC-BY-SA 4.0 / CC-BY 4.0;
  NEX-GDDP-CMIP6 is distributed by NASA without restriction; cite the dataset and the CMIP6 modelling groups).
* Access method: the files are HDF5 chunked one global day per chunk (1×600×1440, shuffle+deflate), so a
  spatial subset needs ~100 % of the bytes; each object is streamed once (whole-object HTTPS GET into memory),
  daily chunks are inflated with zlib-ng and only the domain bytes are kept. Global data are never stored.
* `tas` in NEX-GDDP-CMIP6 is defined as (tasmin+tasmax)/2 (file attribute `comment`, verified bit-identical);
  where tas was not downloaded it is derived that way (variable attribute `derivation`).

### B. Raw CMIP6, Pangeo Google Cloud archive (secondary, independent check)
* Catalogue `https://storage.googleapis.com/cmip6/pangeo-cmip6.csv`; stores `gs://cmip6/CMIP6/<activity>/<institution>/<model>/<experiment>/<member>/day/<var>/<grid>/<version>/`
  (anonymous Zarr). Exact store URLs in `source_files.csv`. Table `day`, activity CMIP (historical) / ScenarioMIP (ssp*).
  One member per model: the member covering most (experiment, variable) pairs, r1i1p1f1 preferred on ties;
  grid `gn` preferred. Native grids, no bias correction.
* Citation/licence: CMIP6 data of each modelling group (Eyring et al. 2016, GMD 9, 1937), licences CC-BY 4.0 /
  CC-BY-SA 4.0 / CC0 per model (see each Zarr store's `license` attribute); Pangeo/Google Public Datasets hosting.

## Processing (both sources)
* Output `<source>/<model>_<scenario>.nc`: all available variables, float32, zlib level 4, daily `time` on a
  proleptic-Gregorian axis at 00:00 covering the nominal period (historical 1950-01-01–2014-12-31,
  ssp* 2015-01-01–2100-12-31). Days/years not (yet) harvested are NaN; see variable attribute `years_present`
  and global `years_harvested`, `harvest_complete`.
* Units: pr kg m-2 s-1 ×86400 → mm/day; tas/tasmin/tasmax K −273.15 → °C; rsds W m-2; hurs %; sfcWind m s-1.
* Calendars: 360_day → `xarray.convert_calendar("proleptic_gregorian", align_on="year")` (5–6 inserted days per
  year, evenly spread); noleap/365_day → `convert_calendar("proleptic_gregorian")` (Feb 29 inserted). The inserted
  single missing days are filled with the mean of the two neighbouring days (same year). Global attribute
  `original_calendar` keeps the native calendar. Conversion is done per continuous piece (one year for NEX).
* QC (`summary_stats.csv`, `INDEX.csv` column `flags`): all-NaN variables, values outside plausible ranges,
  partially filled years, duplicated time steps, basin-mean annual P outside 300–1500 mm or T outside 2–25 °C.
  Basin means are area-weighted (cell-fraction inside the union of `data/model/units.gpkg`, cos-lat weighted).
* `ensemble_deltas.csv`: per source, scenario, period, season: ensemble median and 10/90 % quantiles of the change
  vs. each model's own historical 1981–2010 (ΔT in K, ΔP in %).

## State of this harvest
{state}
"""


def manifest(state_text: str = "") -> None:
    import pandas as pd
    st = state_text
    if not st and (OUT / "INDEX.csv").exists():
        ix = pd.read_csv(OUT / "INDEX.csv")
        st = (f"{len(ix)} files, {ix.size_MB.sum():.0f} MB total. Complete series: "
              f"{int((ix.harvest_complete == 1).sum())}; partial (sampled years): {int((ix.harvest_complete != 1).sum())}. "
              "See INDEX.csv for the per-file period, years harvested, calendar and flags.")
    (OUT / "MANIFEST.md").write_text(MANIFEST_TEXT.format(date=time.strftime("%Y-%m-%d"), bbox=BBOX, state=st))


# --------------------------------------------------------------------------- CLI
def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m voda.download.cmip6", description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["nex", "pangeo", "assemble", "stats", "deltas", "manifest", "all"])
    ap.add_argument("--models")
    ap.add_argument("--scenarios")
    ap.add_argument("--vars")
    ap.add_argument("--years")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--plan", default="full", choices=["full", "signal"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--decoders", type=int, default=3)
    ap.add_argument("--max-hours", type=float, default=None)
    ap.add_argument("--source", default="all", choices=["nex", "pangeo", "all"])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    a.workers = max(1, min(a.workers, 4))
    if a.cmd == "nex":
        run_nex(a)
    if a.cmd == "pangeo":
        run_pangeo(a)
    if a.cmd == "all":
        a.scenarios = a.scenarios or "historical,ssp245,ssp585"
        a.vars = a.vars or "pr,tas,tasmin,tasmax"
        a.workers = min(a.workers, 2)
        run_pangeo(a)
    if a.cmd in ("assemble", "all"):
        for s in (["nex", "pangeo"] if a.source == "all" else [a.source]):
            assemble(s, force=a.force)
    if a.cmd in ("stats", "all"):
        stats()
        print(deltas().to_string())
        source_files()
        manifest()
    if a.cmd == "deltas":
        print(deltas().to_string())
    if a.cmd == "manifest":
        source_files()
        manifest()


if __name__ == "__main__":
    main(sys.argv[1:])
