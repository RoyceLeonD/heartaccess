"""Reconcile three rolling Jefferson KY inventories. Preserve pages and stop on drift."""

import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from blocks import require
from kent11 import fetch

URL = {
    "ky": "https://gis.lojic.org/maps/rest/services/LojicSolutions/OpenDataPVA/MapServer/1",
    "land": "https://gis.lojic.org/maps/rest/services/LojicSolutions/OpenDataDevelopment/MapServer/6",
    "addr": "https://gis.lojic.org/maps/rest/services/LojicSolutions/OpenDataAddresses/MapServer/0",
}
FIELDS = dict(
    ky="OBJECTID,PARCELID,PARCEL_TYPE,LRSN,GLOBALID,PIN",
    land="OBJECTID,LANDUSE_CODE,LANDUSE_NAME",
    addr="OBJECTID,PARCELID,LRSN,ZIPCODE,ACTIVE,CAD_PRIMARY,STATE",
)
N = dict(ky=293489, land=287934, addr=452054)


def ids(n):
    with requests.Session() as s:
        q = URL[n] + "/query"
        m = fetch(s, q, f="json", where="1=1", returnCountOnly="true")["count"]
        a = sorted(
            fetch(s, q, f="json", where="1=1", returnIdsOnly="true")["objectIds"]
        )
        require(len(a) == len(set(a)) == m == N[n], "Inventory drift")
        return a


def check(doc, n, chunk):
    require(
        [x["attributes"]["OBJECTID"] for x in doc["features"]] == chunk, "Page mismatch"
    )
    require(doc["spatialReference"]["latestWkid"] == 2246, "CRS")
    require(
        all(set(x["attributes"]) == set(FIELDS[n].split(",")) for x in doc["features"]),
        "Unexpected fields",
    )


def run(root, names):
    root.mkdir(exist_ok=True)

    def one(n, i):
        p = root / n / f"{i}.json.gz"
        if p.exists():
            doc = json.loads(gzip.decompress(p.read_bytes()))
        else:
            with requests.Session() as s:
                doc = fetch(
                    s,
                    URL[n] + "/query",
                    where="1=1",
                    f="json",
                    outFields=FIELDS[n],
                    returnGeometry="true",
                    orderByFields="OBJECTID ASC",
                    resultRecordCount=2000,
                    resultOffset=i,
                )
        check(doc, n, inv[n][i : i + 2000])
        if not p.exists():
            t = p.with_suffix(".tmp")
            t.write_bytes(gzip.compress(json.dumps(doc).encode(), 3, mtime=0))
            t.replace(p)
        print(n, i, flush=True)

    inv = {}
    for n in names:
        f = root / (n + ".json")
        if not f.exists():
            f.write_text(json.dumps(ids(n)))
        a = json.loads(f.read_text())
        require(len(a) == N[n] and a == sorted(set(a)), "Initial inventory")
        inv[n] = a
        (root / n).mkdir(exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        for n in names:
            one(n, 0)
            jobs = [pool.submit(one, n, i) for i in range(2000, N[n], 2000)]
            try:
                for j in as_completed(jobs):
                    j.result()
            except Exception:
                for j in jobs:
                    j.cancel()
                raise
            require(ids(n) == inv[n], "Revised inventory")
            (root / n / "complete.json").write_text(
                json.dumps(dict(n=N[n], url=URL[n], fields=FIELDS[n]))
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2:])
