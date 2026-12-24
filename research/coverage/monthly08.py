"""Freeze the public Orleans parcel crosswalk. No taxpayer or owner columns."""

import gzip
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from blocks import require

URL = "https://data.nola.gov/resource/pzqp-4ri7.json"
META = "https://data.nola.gov/api/views/pzqp-4ri7.json"
TOTAL = 163625
STAMP = 1798111739


def fetch(url, **args):
    for i in range(4):
        try:
            r = requests.get(
                url, params={"$" + k: v for k, v in args.items()}, timeout=100
            )
            r.raise_for_status()
            return r.json()
        except (ValueError, requests.RequestException):
            if i == 3:
                raise
            time.sleep(2**i)


def inventory():
    m = fetch(META)
    n = int(fetch(URL, select="count(*)")[0]["count"])
    require(
        m["id"] == "pzqp-4ri7" and m["rowsUpdatedAt"] == STAMP and n == TOTAL,
        "Changed dataset",
    )
    ids = [
        int(a["objectid"])
        for i in range(0, n, 40000)
        for a in fetch(URL, select="objectid", order="objectid", limit=40000, offset=i)
    ]
    require(len(ids) == len(set(ids)) == n and ids == sorted(ids), "Inventory gap")
    return ids


def validate(rows, ids):
    require(
        [int(a["objectid"]) for a in rows] == ids
        and all(
            set(a) <= set(["objectid", "geopin", "parid", "the_geom"]) for a in rows
        ),
        "Bad page",
    )


def run(root):
    d = root / "monthly"
    d.mkdir(exist_ok=True)
    ids = inventory()

    def page(i):
        p = d / f"{i:06d}.gz"
        if p.exists():
            rows = json.load(gzip.open(p))
        else:
            rows = fetch(
                URL,
                select="objectid,geopin,parid,the_geom",
                order="objectid",
                limit=4000,
                offset=i,
            )
        validate(rows, ids[i : i + 4000])
        if not p.exists():
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(
                gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0)
            )
            tmp.replace(p)

    page(0)
    with ThreadPoolExecutor(3) as pool:
        for i, _ in enumerate(pool.map(page, range(4000, TOTAL, 4000)), 2):
            if not i % 5:
                print(i, flush=True)
    require(ids == inventory(), "Changed inventory")
    (d / "complete.json").write_text(
        json.dumps(
            dict(
                url=URL,
                total=len(ids),
                rowsUpdatedAt=STAMP,
                id_sha256=hashlib.sha256(json.dumps(ids).encode()).hexdigest(),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
