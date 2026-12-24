"""Contains information licensed under the Open Geo-Spatial Data License – Will County."""

import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from blocks import require
from macomb_intake import query
from will_keys04 import URL, N, inventory


def acquire(folder):
    inventory()
    folder.mkdir(exist_ok=True)

    def page(start):
        end = min(start + 1999, N)
        p = folder / f"{start:06d}.json.gz"
        if p.exists():
            d = json.loads(gzip.decompress(p.read_bytes()))
        else:
            d = query(
                URL + "/query",
                where=f"fid BETWEEN {start} AND {end}",
                outFields="fid,pin,globalid,subtype",
                returnGeometry="true",
                outSR=3435,
            )
            time.sleep(0.6)
        require(
            not d.get("exceededTransferLimit")
            and sorted(x["attributes"]["fid"] for x in d["features"])
            == list(range(start, end + 1)),
            "Incomplete",
        )
        require(
            d["spatialReference"].get("latestWkid", d["spatialReference"]["wkid"])
            == 3435,
            "CRS",
        )
        require(
            all(
                set(t["attributes"]) == {"fid", "pin", "globalid", "subtype"}
                for t in d["features"]
            ),
            "Wrong fields",
        )
        if not p.exists():
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(
                gzip.compress(
                    json.dumps(d, separators=(",", ":")).encode(),
                    mtime=0,
                    compresslevel=3,
                )
            )
            tmp.replace(p)

    page(1)
    print("first page", flush=True)
    with ThreadPoolExecutor(5) as pool:
        for i, _ in enumerate(pool.map(page, range(2001, N + 1, 2000)), 1):
            if not i % 10:
                print(i, flush=True)
    inventory()
    (folder / "verified").write_text(URL + "\n")


if __name__ == "__main__":
    acquire(Path(sys.argv[1]))
