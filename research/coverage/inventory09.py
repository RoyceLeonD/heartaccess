"""Reconcile the complete WPRDC indexed parcel table with the download products."""

import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
from blocks import require

TOTAL = 587044
RESOURCE = "3f50d47a-ab54-4da2-9f03-8519006e9fc9"
URL = "https://data.wprdc.org/api/3/action/datastore_search"


def fetch(i):
    for attempt in range(4):
        try:
            r = requests.get(
                URL,
                params={
                    "resource_id": RESOURCE,
                    "fields": "_id,pin,municode",
                    "sort": "_id asc",
                    "limit": 20000,
                    "offset": i,
                },
                timeout=90,
            )
            r.raise_for_status()
            return r.json()["result"]
        except (ValueError, requests.RequestException):
            if attempt == 3:
                raise
            time.sleep(2**attempt)


def validate(a, i):
    require(
        a["resource_id"] == RESOURCE
        and a["total"] == TOTAL
        and len(a["records"]) == min(20000, TOTAL - i)
        and all(set(r) == {"_id", "pin", "municode"} for r in a["records"]),
        "Page mismatch",
    )


def collect(root, live=False):
    d = root / "indexed"
    d.mkdir(exist_ok=True)

    def page(i):
        p = d / f"{i:06d}.gz"
        if p.exists():
            a = json.load(gzip.open(p))
        else:
            require(live, "Missing page")
            a = fetch(i)
        validate(a, i)
        if not p.exists():
            t = p.with_suffix(".tmp")
            t.write_bytes(
                gzip.compress(json.dumps(a, separators=(",", ":")).encode(), mtime=0)
            )
            t.rename(p)
        return pd.DataFrame(a["records"])

    with ThreadPoolExecutor(3) as pool:
        x = pd.concat(list(pool.map(page, range(0, TOTAL, 20000))), ignore_index=True)
    require(
        len(x) == TOTAL and x._id.is_unique and x._id.is_monotonic_increasing,
        "Repeated id",
    )
    if live:
        a = fetch(0)
        validate(a, 0)
        require(
            a["records"] == json.load(gzip.open(d / "000000.gz"))["records"],
            "Changed start",
        )
    return x


if __name__ == "__main__":
    print(len(collect(Path(sys.argv[1]), True)))
