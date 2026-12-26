"""Private capture of two full MCAD layers hosted by the City of Houston."""

import requests, json, gzip, sys, hashlib, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://geohwp.houstontx.gov/arcgis/rest/services/03_BaseData_External/Parcels_"
SPEC = {
    2026: ("Current/FeatureServer/3", 329989),
    2024: ("Historic/FeatureServer/38", 322899),
}


def query(url, **params):
    for it in range(4):
        try:
            r = requests.get(url, params={"f": "json", **params}, timeout=(12, 95))
            r.raise_for_status()
            d = r.json()
            if "error" in d:
                raise ValueError(str(d["error"])[:150])
            return d
        except Exception:
            if it == 3:
                raise
            time.sleep(3 * (it + 1))


def valid(data, ids):
    if [x["properties"]["OBJECTID"] for x in data["features"]] != ids:
        raise ValueError("Inventory mismatch")


def fetch(root, year):
    path, n = SPEC[year]
    d = root / str(year)
    d.mkdir(parents=True, exist_ok=True)
    url = BASE + path
    q = url + "/query"

    def inventory():
        layer = query(url)
        ids = sorted(query(q, where="1=1", returnIdsOnly="true")["objectIds"])
        if (
            n != len(ids)
            or len(set(ids)) != n
            or query(q, where="1=1", returnCountOnly="true")["count"] != n
        ):
            raise ValueError("Changed total")
        return dict(layer=layer, ids=ids, url=url, count=n)

    a = inventory()
    s = d / "start.json"
    if s.exists() and json.loads(s.read_text()) != a:
        raise ValueError("Version changed")
    if not s.exists():
        s.write_text(json.dumps(a))

    def page(i):
        p = d / f"{i:06}.json.gz"
        if p.exists():
            data = json.loads(gzip.decompress(p.read_bytes()))
        else:
            data = query(
                q,
                where="1=1",
                outFields="OBJECTID,PARCEL_ID,STATECLASS,TAX_YEAR,YEAR_BUILT,IMPR_SQ_FT",
                outSR=4326,
                orderByFields="OBJECTID ASC",
                resultOffset=i,
                resultRecordCount=2000,
                f="geojson",
            )
        valid(data, a["ids"][i : i + 2000])
        if not p.exists():
            tmp = p.with_suffix(".temp")
            tmp.write_bytes(
                gzip.compress(
                    json.dumps(data, separators=(",", ":")).encode(),
                    compresslevel=3,
                    mtime=0,
                )
            )
            tmp.replace(p)
        if i % 20000 == 0:
            print(year, i, flush=True)
        return p.name, hashlib.sha256(p.read_bytes()).hexdigest()

    with ThreadPoolExecutor(7) as pool:
        checks = dict(pool.map(page, range(0, n, 2000)))
    if inventory() != a:
        raise ValueError("Source changed")
    (d / "verified.json").write_text(json.dumps(checks, indent=1))


if __name__ == "__main__":
    for year in SPEC:
        fetch(Path(sys.argv[1]), year)
