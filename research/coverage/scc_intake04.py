"""Download only non-owner columns and polygons from Santa Clara County."""

import concurrent.futures
import gzip
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from blocks import require
from macomb_intake import query

URL = "https://services2.arcgis.com/tcv2cMrq63AgvbHF/arcgis/rest/services/Parcels_Public_View/FeatureServer/0"
ITEM = "beb8b2e587d1450792e66cf07d831616"
FIELDS = ["OBJECTID_1", "APN", "APNdashed", "Year_Built"]


def inventory():
    m = query(URL)
    require(
        m["serviceItemId"] == ITEM and m["geometryType"] == "esriGeometryPolygon",
        "Changed layer",
    )
    ids = []
    for where in ["OBJECTID_1 <= 250000", "OBJECTID_1 > 250000"]:
        part = query(URL + "/query", where=where, returnIdsOnly="true")
        require(not part.get("exceededTransferLimit"), "Truncated ID partition")
        ids.extend(part["objectIds"])
    ids.sort()
    n = query(URL + "/query", where="1=1", returnCountOnly="true")["count"]
    require(len(ids) == n == len(set(ids)), "ID gap")
    return {
        "url": URL,
        "item": ITEM,
        "revision": m["editingInfo"],
        "count": n,
        "oid_sha256_le64": hashlib.sha256(
            np.asarray(ids, dtype="<i8").tobytes()
        ).hexdigest(),
    }, ids


def page(path, ids):
    if path.exists():
        data = json.loads(gzip.decompress(path.read_bytes()))
    else:
        data = query(
            URL + "/query",
            where=f"OBJECTID_1 BETWEEN {ids[0]} AND {ids[-1]}",
            outFields=",".join(FIELDS),
            returnGeometry="true",
            outSR=4326,
            f="geojson",
        )
    require(
        not data.get("exceededTransferLimit")
        and sorted(f["properties"]["OBJECTID_1"] for f in data["features"]) == ids,
        "Truncated page",
    )
    require(
        all(set(f["properties"]) == set(FIELDS) for f in data["features"]),
        "Unexpected columns",
    )
    if not path.exists():
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(
            gzip.compress(
                json.dumps(data, separators=(",", ":")).encode(),
                compresslevel=4,
                mtime=0,
            )
        )
        tmp.replace(path)
    return path.name


def run(folder):
    manifest, ids = inventory()
    print(manifest, flush=True)
    p = folder / "source.json"
    if p.exists():
        require(
            json.loads(p.read_text()) == manifest, "New revision, use fresh directory"
        )
    else:
        p.write_text(json.dumps(manifest, indent=2) + "\n")
    parts = [ids[i : i + 2000] for i in range(0, len(ids), 2000)]

    def fetch(part):
        result = page(folder / f"{part[0]:06d}.json.gz", part)
        time.sleep(0.35)
        return result

    print(fetch(parts[0]), flush=True)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for i, v in enumerate(pool.map(fetch, parts[1:]), 2):
            if i % 10 == 0:
                print(i, v, flush=True)
    require(inventory() == (manifest, ids), "Changed source")
    (folder / "complete.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Verified", len(parts), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
