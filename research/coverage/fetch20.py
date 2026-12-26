"""Capture Smith County public GIS without owner, address or legal text."""

import json, time, requests, gzip, sys, hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from blocks import require

BASE = "https://services5.arcgis.com/KgTmADyzXWOLUPKd/arcgis/rest/services/"
SOURCES = [
    (
        "Parcels",
        142400,
        2000,
        "ACCOUNT,PIN,PARCELID,ZIPCODE,LASTUPDATE,PARCEL_CHG_DATE,GlobalID,Type",
    ),
    (
        "Tax_Parcels_Improvements",
        17391,
        1000,
        "ACCOUNT,PIN,MOTHER,LASTUPDATE,GlobalID,Type,TAXYR",
    ),
]


def fetch(url, **params):
    for n in range(4):
        try:
            r = requests.get(url, params={"f": "json", **params}, timeout=90)
            r.raise_for_status()
            j = r.json()
            require("error" not in j, str(j.get("error")))
            return j
        except Exception:
            if n == 3:
                raise
            time.sleep(2 ** (n + 1))


def freeze(folder, i):
    name, count, size, fields = SOURCES[i]
    url = BASE + name + "/FeatureServer/0"
    d = folder / name
    d.mkdir(exist_ok=True, parents=True)

    def snap():
        layer = fetch(url)
        n = fetch(url + "/query", where="1=1", returnCountOnly="true")["count"]
        ids = sorted(
            fetch(url + "/query", where="1=1", returnIdsOnly="true")["objectIds"]
        )
        require(n == count == len(ids) == len(set(ids)), "Inventory")
        return dict(
            url=url,
            count=n,
            ids=ids,
            edit=layer["editingInfo"],
            item=layer["serviceItemId"],
        )

    start = snap()
    path = d / "start.json"
    if path.exists():
        require(json.loads(path.read_text()) == start, "Snapshot changed")
    else:
        path.write_text(json.dumps(start))
    print(name, start["edit"], flush=True)

    def page(offset):
        path = d / f"{offset:06d}.json.gz"
        if path.exists():
            data = json.loads(gzip.decompress(path.read_bytes()))
        else:
            data = fetch(
                url + "/query",
                where="1=1",
                orderByFields="OBJECTID ASC",
                outFields="OBJECTID," + fields,
                returnGeometry="true",
                outSR=4326,
                resultOffset=offset,
                resultRecordCount=size,
                f="geojson",
            )
        require(
            [x["properties"]["OBJECTID"] for x in data["features"]]
            == start["ids"][offset : offset + size],
            "Page identity",
        )
        if not path.exists():
            path.write_bytes(
                gzip.compress(
                    json.dumps(data, separators=(",", ":")).encode(),
                    compresslevel=4,
                    mtime=0,
                )
            )
        print(name, offset, flush=True)

    with ThreadPoolExecutor(5) as pool:
        list(pool.map(page, range(0, count, size)))
    require(snap() == start, "Edited during fetch")
    (d / "verified.json").write_text(
        json.dumps(
            dict(
                start,
                hashes={
                    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted(d.glob("*.gz"))
                },
            )
        )
    )


if __name__ == "__main__":
    freeze(Path(sys.argv[1]), int(sys.argv[2]))
