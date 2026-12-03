"""Small resumable parallel HTTP downloader shared by all source modules."""
from __future__ import annotations

import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

UA = {"User-Agent": "voda-morava-research/0.1 (python-requests)"}
_session = None


def session() -> requests.Session:
    global _session
    if _session is None:
        s = requests.Session()
        s.headers.update(UA)
        ad = requests.adapters.HTTPAdapter(pool_connections=32, pool_maxsize=32)
        s.mount("https://", ad)
        s.mount("http://", ad)
        _session = s
    return _session


def get(url: str, timeout: int = 120, retries: int = 5, **kw) -> requests.Response:
    last = None
    for i in range(retries):
        try:
            r = session().get(url, timeout=timeout, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"{r.status_code}")
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 ** i)
    raise RuntimeError(f"GET failed {url}: {last}")


def fetch(url: str, dest: Path, timeout: int = 300, retries: int = 5, min_bytes: int = 1) -> str:
    """Download url to dest atomically. Returns 'skip', 'ok' or 'fail:<reason>'."""
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size >= min_bytes:
        return "skip"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    last = ""
    for i in range(retries):
        try:
            with session().get(url, timeout=timeout, stream=True) as r:
                if r.status_code == 404:
                    return "fail:404"
                if r.status_code != 200:
                    raise requests.HTTPError(str(r.status_code))
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            os.replace(tmp, dest)
            return "ok"
        except Exception as e:  # noqa: BLE001
            last = str(e)[:120]
            time.sleep(min(60, 2 ** i))
    return f"fail:{last}"


def fetch_many(jobs: list[tuple[str, Path]], workers: int = 12, label: str = "") -> dict:
    """jobs = [(url, dest)]. Returns counts by status; prints sparse progress."""
    counts = {"ok": 0, "skip": 0, "fail": 0}
    fails = []
    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(fetch, u, d): (u, d) for u, d in jobs}
        for n, fut in enumerate(as_completed(futs), 1):
            st = fut.result()
            if st.startswith("fail"):
                counts["fail"] += 1
                fails.append((futs[fut][0], st))
            else:
                counts[st] += 1
            if n % 500 == 0 or n == len(jobs):
                print(f"[{label}] {n}/{len(jobs)} {counts} {time.time() - t0:.0f}s", flush=True)
    for u, st in fails[:20]:
        print(f"[{label}] FAIL {st} {u}", file=sys.stderr)
    return counts


_HREF = re.compile(r'href="([^"?][^"]*)"')


def listdir(url: str) -> list[str]:
    """Names in an nginx/apache autoindex directory (no parent link)."""
    html = get(url).text
    return [h for h in _HREF.findall(html) if not h.startswith("../") and not h.startswith("/")]
