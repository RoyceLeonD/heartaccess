"""Municipal inventory only. Quarantine separately from county releases."""

import gzip
import json
import sys
from pathlib import Path

import requests
from blocks import require
from kent11 import fetch

URL = "https://services3.arcgis.com/jEYjQXUX2JTVoctH/arcgis/rest/services/PTC_Parcels_2022/FeatureServer/118"
FIELDS = "OBJECTID,PIN,PARCELTYPE,TAXPIN,LRSN,LRSN_1,RPIN,PIN_1,LOCSTATE,LOCZIP,DWLGVAL1,PROPCLAS,PCDESC"
REV = 1794932458139
N = 10752


def collect(root):
    root.mkdir(exist_ok=True)
    with requests.Session() as s:

        def inventory():
            l = fetch(s, URL, f="json")
            require(l["editingInfo"]["lastEditDate"] == REV, "Changed layer")
            q = URL + "/query"
            n = fetch(s, q, where="1=1", returnCountOnly="true", f="json")["count"]
            ids = sorted(
                fetch(s, q, where="1=1", returnIdsOnly="true", f="json")["objectIds"]
            )
            require(len(ids) == len(set(ids)) == n == N, "Inventory")
            return dict(url=URL, n=n, revision=REV, ids=ids, fields=FIELDS)

        a = inventory()
        p = root / "before.json"
        if p.exists():
            require(json.loads(p.read_text()) == a, "Changed source")
        else:
            p.write_text(json.dumps(a))
        for i in range(0, N, 2000):
            f = root / f"{i}.json.gz"
            v = (
                json.loads(gzip.decompress(f.read_bytes()))
                if f.exists()
                else fetch(
                    s,
                    URL + "/query",
                    f="json",
                    where="1=1",
                    outFields=FIELDS,
                    orderByFields="OBJECTID ASC",
                    resultOffset=i,
                    resultRecordCount=2000,
                    returnGeometry="true",
                )
            )
            require(
                [r["attributes"]["OBJECTID"] for r in v["features"]]
                == a["ids"][i : i + 2000],
                "Page drift",
            )
            if not f.exists():
                f.write_bytes(gzip.compress(json.dumps(v).encode(), 3, mtime=0))
        b = inventory()
        require(a == b, "Drift")
        (root / "after.json").write_text(json.dumps(b))


if __name__ == "__main__":
    collect(Path(sys.argv[1]) / "pages")
