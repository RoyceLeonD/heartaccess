"""Freeze Genesee county parcel inventory privately. Never publish records."""

import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from blocks import require
from kent11 import fetch

URL = "https://services2.arcgis.com/PrYwGqAi1wKjoFb1/arcgis/rest/services/Parcels2025County/FeatureServer/0"
FIELDS = (
    "FID,ParIDShort,ParcelID,PARIDPACK,ParcelType,PropClass,ClassType,PropZip,IsExempt"
)
N = 189790
REV = 1772634064439
CLASS = "401-RESIDENTIAL IMPROVED"


def check(d):
    with requests.Session() as s:
        meta = fetch(s, URL, f="json")
        require(
            meta["editingInfo"]["lastEditDate"] == REV
            and meta["objectIdField"] == "FID",
            "Revision drift",
        )
        q = URL + "/query"
        ids = sorted(
            fetch(s, q, f="json", where="1=1", returnIdsOnly="true")["objectIds"]
        )
        total = fetch(s, q, f="json", where="1=1", returnCountOnly="true")["count"]
        count = fetch(
            s, q, f="json", where=f"PropClass='{CLASS}'", returnCountOnly="true"
        )["count"]
        require(len(ids) == len(set(ids)) == total == N, "Changed inventory")
        return dict(ids=ids, count=count, revision=REV, url=URL, fields=FIELDS)


def collect(d):
    d.mkdir(exist_ok=True)
    a = check(d)
    f = d / "before.json"
    if f.exists():
        require(json.loads(f.read_text()) == a, "Use fresh staging")
    else:
        require(not list(d.glob("*.gz")), "Missing inventory")
        f.write_text(json.dumps(a))

    def page(i):
        p = d / f"{i}.json.gz"
        if p.exists():
            doc = json.loads(gzip.decompress(p.read_bytes()))
        else:
            with requests.Session() as s:
                doc = fetch(
                    s,
                    URL + "/query",
                    f="json",
                    where="1=1",
                    outFields=FIELDS,
                    orderByFields="FID ASC",
                    resultOffset=i,
                    resultRecordCount=2000,
                    returnGeometry="true",
                )
        require(
            [r["attributes"]["FID"] for r in doc["features"]] == a["ids"][i : i + 2000],
            "Page drift",
        )
        require(doc["spatialReference"]["latestWkid"] == 3857, "Wrong CRS")
        if not p.exists():
            t = p.with_suffix(".tmp")
            t.write_bytes(gzip.compress(json.dumps(doc).encode(), 3, mtime=0))
            t.replace(p)
        print(i, flush=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(page, range(0, N, 2000)))
    b = check(d)
    require(a == b, "Changed revision")
    (d / "after.json").write_text(json.dumps(b))


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
