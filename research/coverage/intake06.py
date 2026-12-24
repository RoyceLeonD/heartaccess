"""Inventory non-owner fields against the complete ID list on both sides of each acquisition."""

import gzip
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from blocks import require
from macomb_intake import query

SPEC = {
    "foot": (
        "https://www.horrycountysc.gov/parcelapp/rest/services/HorryCountyGIS/MapServer/27",
        None,
        417124,
        None,
        "OBJECTID,FTR_CODE,SOURCE,RuleID",
    ),
    "roll": (
        "https://www.horrycountysc.gov/parcelapp/rest/services/HorryCountyGIS/MapServer/24",
        None,
        303003,
        None,
        "OBJECTID,PIN,TMS,PARCELTYPE,LandUseCode,MarketImprv",
    ),
    "zip": (
        "https://www.horrycountysc.gov/parcelapp/rest/services/HorryCountyGIS/MapServer/42",
        None,
        245083,
        None,
        "OBJECTID,PIN,TMS,ZIPCODE",
    ),
    "ep": (
        "https://services2.arcgis.com/fKvlzLJczghwPYHS/arcgis/rest/services/ElPasoCADWebService/FeatureServer/0",
        "47bef768aea0456a9a67d449b0a72b97",
        402126,
        1798074019024,
        "ObjectID_1,prop_id,prop_id_text,geo_id,owner_tax_yr,imprv_val,situs_zip",
    ),
    "horry": (
        "https://www.horrycountysc.gov/parcelapp/rest/services/HorryCountyGIS/MapServer/40",
        None,
        303004,
        None,
        "OBJECTID,PARCELTYPE,PIN,TMS,GlobalID,EffectiveDate",
    ),
    "dk": (
        "https://dcgis.dekalbcountyga.gov/mapping/rest/services/TaxParcels/FeatureServer/0",
        "c388629ef4214ee7972dc66201afd3c0",
        245755,
        None,
        "OBJECTID,PARCELID,CLASSCD,CLASSDSCRP,STATUS,ZIP",
    ),
    "tcad": (
        "https://services.arcgis.com/0L95CJ0VTaxqcmED/arcgis/rest/services/EXTERNAL_tcad_parcel/FeatureServer/0",
        "6f5f919cf5c948cfaa3b3c326af3fba3",
        386682,
        1796608571607,
        "OBJECTID_1,PROP_ID,PID_10",
    ),
    "dk25": (
        "https://services2.arcgis.com/IxVN2oUE9EYLSnPE/arcgis/rest/services/Tax_Parcels_2025/FeatureServer/0",
        "7aa40e4967744cb0abadd6cb0dc23c97",
        246602,
        1784134766573,
        "OBJECTID,ParcelID,TAXYR,STATUS,PROPERTY_CLASS,LANDUSECODE,BLDG_VALUE",
    ),
    "travis": (
        "https://gis.traviscountytx.gov/server1/rest/services/Boundaries_and_Jurisdictions/TCAD_public/MapServer/0",
        "04536aa9d78e41ce8d7da622554b937c",
        389622,
        None,
        "OBJECTID,PROP_ID,geo_id",
    ),
}


def inventory(name):
    u, item, n, rev, fields = SPEC[name]
    m = query(u)
    require(
        m.get("serviceItemId") == item
        and m.get("editingInfo", {}).get("lastEditDate") == rev
        and m["geometryType"]
        == ("esriGeometryPoint" if name == "zip" else "esriGeometryPolygon"),
        "Source changed",
    )
    parts = ["ObjectID_1 <= 200000", "ObjectID_1 > 200000"] if name == "ep" else ["1=1"]
    lists = [query(u + "/query", where=part, returnIdsOnly="true") for part in parts]
    count = query(u + "/query", where="1=1", returnCountOnly="true")["count"]
    a = sorted(i for ids in lists for i in ids["objectIds"])
    require(
        all(not ids.get("exceededTransferLimit") for ids in lists)
        and count == len(a) == len(set(a)) == n,
        "Inventory mismatch",
    )
    return {
        "url": u,
        "item": item,
        "revision": rev,
        "count": n,
        "fields": fields,
        "id_sha256": hashlib.sha256(np.asarray(a, dtype="<i8").tobytes()).hexdigest(),
    }, a


def validate(data, ids, fields):
    rows = data["features"]
    require(
        not data.get("exceededTransferLimit")
        and sorted(f["properties"][fields[0]] for f in rows) == ids
        and all(set(f["properties"]) == set(fields) for f in rows),
        "Bad page",
    )


def acquire(name, root):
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
                returnGeometry="false" if name in ("roll", "zip") else "true",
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

    page(a[:2000])
    print("first", flush=True)
    with ThreadPoolExecutor(3) as pool:
        for i, _ in enumerate(
            pool.map(page, [a[i : i + 2000] for i in range(2000, len(a), 2000)]), 2
        ):
            if not i % 10:
                print(i, flush=True)
    require((m, a) == inventory(name), "Changed during acquisition")
    (folder / "complete.json").write_text(p.read_text())
    print("complete")


if __name__ == "__main__":
    acquire(sys.argv[1], Path(sys.argv[2]))
