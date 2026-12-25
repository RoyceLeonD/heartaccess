"""Request original layer coordinates for an independent check against the GDB."""

import concurrent.futures as cf
import gzip
import json
import sys
from pathlib import Path

import requests
from blocks import require
from kent11 import FIELDS, URL, fetch


def collect(root):
    source = root / "kent"
    p = root / "native"
    p.mkdir(exist_ok=True)
    revision, ids = json.loads((source / "ids.json").read_text())

    def check():
        with requests.Session() as s:
            require(
                fetch(s, URL, f="json")["serviceItemId"] == revision, "Layer changed"
            )
            q = dict(where="1=1", f="json")
            require(
                fetch(s, URL + "/query", **q, returnCountOnly="true")["count"]
                == len(ids)
                == 232441,
                "Count",
            )
            require(
                sorted(fetch(s, URL + "/query", **q, returnIdsOnly="true")["objectIds"])
                == ids,
                "IDs changed",
            )

    def page(off):
        path = p / f"{off}.json.gz"
        with requests.Session() as s:
            x = (
                json.loads(gzip.decompress(path.read_bytes()))
                if path.exists()
                else fetch(
                    s,
                    URL + "/query",
                    where="1=1",
                    f="json",
                    outFields=FIELDS,
                    orderByFields="OBJECTID ASC",
                    resultOffset=off,
                    resultRecordCount=2000,
                    returnGeometry="true",
                )
            )
        old = json.loads(gzip.decompress((source / path.name).read_bytes()))["features"]
        require(
            [v["attributes"] for v in x["features"]] == [v["properties"] for v in old],
            "Attribute drift",
        )
        if not path.exists():
            path.write_bytes(gzip.compress(json.dumps(x).encode(), 3, mtime=0))
        print(off, flush=True)

    check()
    with cf.ThreadPoolExecutor(3) as pool:
        list(pool.map(page, range(0, len(ids), 2000)))
    check()
    (p / "complete.json").write_text(json.dumps(dict(count=len(ids), layer=revision)))


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
