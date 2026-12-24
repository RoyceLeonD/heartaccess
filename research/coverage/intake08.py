"""Archive Orleans parcel geometry only after checking source identity and exact page membership."""

import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import intake06
from blocks import require
from intake06 import inventory, query, validate

SOURCES = {
    "assess": (
        "https://maps.nola.gov/server/rest/services/Assessor/Landbase_Layers/MapServer/0",
        "8686150059ff44649caa252562c09017",
        151247,
        None,
        "OBJECTID,GEOPIN",
    ),
    "prop": (
        "https://gis.nola.gov/arcgis/rest/services/apps/property3/MapServer/15",
        None,
        161891,
        None,
        "OBJECTID,PARCELID,TAXBILLID,PARID,USECD",
    ),
}


def acquire(name, root):
    intake06.SPEC[name] = SOURCES[name]
    limit = 1000 if name == "prop" else 2000
    folder = root / name
    folder.mkdir(exist_ok=True)
    m, a = inventory(name)
    p = folder / "source.json"
    if p.exists():
        require(m == json.loads(p.read_text()), "Revision changed")
    else:
        p.write_text(json.dumps(m, indent=2))
    print(m, flush=True)
    fields = m["fields"].split(",")

    def page(ids):
        path = folder / f"{ids[0]:09d}.json.gz"
        if path.exists():
            data = json.loads(gzip.decompress(path.read_bytes()))
        else:
            data = query(
                m["url"] + "/query",
                where=f"{fields[0]} BETWEEN {ids[0]} AND {ids[-1]}",
                outFields=m["fields"],
                returnGeometry="true",
                outSR=4326,
                f="geojson",
            )
            time.sleep(0.45)
        validate(data, ids, fields)
        if not path.exists():
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(
                gzip.compress(
                    json.dumps(data, separators=(",", ":")).encode(),
                    compresslevel=3,
                    mtime=0,
                )
            )
            tmp.replace(path)

    page(a[:limit])
    print("first", flush=True)
    with ThreadPoolExecutor(3) as pool:
        for i, _ in enumerate(
            pool.map(page, [a[i : i + limit] for i in range(limit, len(a), limit)]), 2
        ):
            if not i % 10:
                print(i, flush=True)
    require((m, a) == inventory(name), "Changed during acquisition")
    (folder / "complete.json").write_text(p.read_text())
    print("complete")


if __name__ == "__main__":
    acquire(sys.argv[1], Path(sys.argv[2]))
