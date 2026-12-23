"""Stage a restricted projection privately. Do not treat an assessment as a geolocated parcel."""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
from blocks import require

URL = "https://data.wprdc.org/api/3/action/"
RID = "65855e14-549e-4992-b5be-d629afc676fa"
FIELDS = "_id,PARID,CLASSDESC,USEDESC,YEARBLT,FINISHEDLIVINGAREA,PROPERTYHOUSENUM"


def fetch(operation, **params):
    for attempt in range(3):
        try:
            r = requests.get(URL + operation, params=params, timeout=(12, 65))
            r.raise_for_status()
            return r.json()["result"]
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def part(folder, offset):
    path = folder / f"{offset:06d}.parquet"
    if path.is_file():
        return pd.read_parquet(path)
    j = fetch(
        "datastore_search",
        resource_id=RID,
        fields=FIELDS,
        limit=10000,
        offset=offset,
        sort="_id asc",
    )
    require(
        j["total"] == 584996 and len(j["records"]) == min(10000, 584996 - offset),
        "Page gap",
    )
    a = pd.DataFrame(j["records"])
    require(set(a) == set(FIELDS.split(",")), "Field projection")
    a["has_number"] = pd.to_numeric(a.pop("PROPERTYHOUSENUM"), errors="coerce").gt(0)
    a.to_parquet(path, index=False, compression="zstd")
    return a


def version():
    j = fetch("package_show", id="property-assessments")
    v = next(r for r in j["resources"] if r["id"] == RID)
    return v["last_modified"], v["hash"]


def run(folder):
    ver = version()
    require(
        ver == ("2026-12-01T05:57:36.254363", "1619ee3892349f4c074689789544f1eb"),
        "New resource revision",
    )
    first = part(folder, 0)
    print(len(first), flush=True)
    with ThreadPoolExecutor(4) as pool:
        a = pd.concat(
            [first, *pool.map(lambda i: part(folder, i), range(10000, 584996, 10000))],
            ignore_index=True,
        )
    require(
        a._id.is_unique
        and a._id.is_monotonic_increasing
        and len(a) == 584996
        and version() == ver,
        "Revision or IDs shifted",
    )
    result = {
        "resource": RID,
        "version": ver,
        "rows": len(a),
        "distinct_parid": a.PARID.nunique(),
        "repeated_rows": int(a.PARID.duplicated(keep=False).sum()),
        "missing": int(a.PARID.isna().sum()),
        "id_gaps": int(a._id.max() - a._id.min() + 1 - len(a)),
    }
    (folder / "inventory.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
