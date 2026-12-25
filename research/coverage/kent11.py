"""Download only non-owner fields. Keep native identifiers and reconcilable page boundaries."""

import gzip
import json
import sys
import time
from pathlib import Path

import requests
from blocks import require

URL = "https://gis.kentcountymi.gov/agisprod/rest/services/ParcelsPublicView/FeatureServer/0"
FIELDS = "OBJECTID,PPN_TEXT,PPN,PNUM,TAXPARCEL_FLAG,INROW_FLAG,PROPADDRESSSTATE_ZIPCODE,PROPERTYCLASS,CONDO_FLAG,HYDRO_FLAG,RAILRDROW_FLAG,COMMONELEMENT_FLAG"


def fetch(s, url, **kw):
    for wait in [1, 3, 8]:
        try:
            r = s.get(url, params=kw, timeout=70)
            r.raise_for_status()
            a = r.json()
            require("error" not in a, "Server error")
            return a
        except Exception:
            if wait == 8:
                raise
            time.sleep(wait)


def collect(p, URL=URL, FIELDS=FIELDS, expected=232441):
    p.mkdir(exist_ok=True)
    with requests.Session() as s:

        def version():
            return fetch(s, URL, f="json")["serviceItemId"]

        def query(**kw):
            return fetch(s, URL + "/query", where="1=1", **kw)

        def ids():
            return sorted(query(f="json", returnIdsOnly="true")["objectIds"])

        rev = version()
        full = ids()
        n = query(f="json", returnCountOnly="true")["count"]
        require(len(full) == len(set(full)) == n == expected, "New inventory")
        print(rev, n, flush=True)
        ledger = p / "ids.json"
        if ledger.exists():
            require(json.loads(ledger.read_text()) == [rev, full], "Use fresh staging")
        else:
            require(not list(p.glob("*.gz")), "Missing original revision")
            ledger.write_text(json.dumps([rev, full]))
        for off in range(0, n, 2000):
            path = p / f"{off}.json.gz"
            x = (
                json.loads(gzip.decompress(path.read_bytes()))
                if path.exists()
                else query(
                    f="geojson",
                    outFields=FIELDS,
                    outSR=4326,
                    orderByFields="OBJECTID ASC",
                    resultOffset=off,
                    resultRecordCount=2000,
                    returnGeometry="true",
                )
            )
            require(
                [i["properties"]["OBJECTID"] for i in x["features"]]
                == full[off : off + 2000],
                "Page mismatch",
            )
            if not path.exists():
                path.write_bytes(gzip.compress(json.dumps(x).encode(), 3, mtime=0))
            print(off, flush=True)
        require(full == ids() and rev == version(), "Changed")
        (p / "complete.json").write_text(
            json.dumps(dict(url=URL, n=n, revision=rev, fields=FIELDS))
        )


if __name__ == "__main__":
    collect(Path(sys.argv[1]) / "kent")
