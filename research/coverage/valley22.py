"""Complete GIS captures, restricted to non-owner fields. Never merge edited pages."""

from houston21 import query, Path, gzip, json, hashlib, sys, ThreadPoolExecutor

base = "https://services5.arcgis.com/pp0wkqkFnyISMkfp/arcgis/rest/services/"
fields = "PROP_ID,geo_id,prop_type_cd,state_cd,yr_blt,imp_sqft"
spec = {
    "regional": (
        "https://gis.rgv911.org/server/rest/services/RGV911_Basemap_MIL1/MapServer/7",
        338151,
        "objectid_12",
        "prop_id,f_prop_id,geo_id,prop_type_cd,state_cd,yr_blt,imp_sqft,imp_val,globalid,created_date,last_edited_date",
    ),
    "palm23": (
        base + "HCAD_Palmview_Parcels_Official/FeatureServer/12",
        5837,
        "OBJECTID",
        fields,
    ),
    "palm25": (
        base + "07_2024_HCAD_Palmview_Parcels/FeatureServer/0",
        5736,
        "OBJECTID",
        fields,
    ),
}
newfields = "PROP_ID,geoID,propType,stateCd,imprvActualYearBuilt,imprvMainArea"
spec.update(
    edinburg=(
        "https://services7.arcgis.com/z3I4HxFCWafiHSiG/arcgis/rest/services/COE_HCAD/FeatureServer/0",
        61036,
        "OBJECTID",
        newfields + ",improvementValue",
    ),
    palm26=(
        base + "HCAD_Palmview_Parcels_08_2026/FeatureServer/0",
        5804,
        "OBJECTID",
        newfields,
    ),
    palm24=(base + "Palmview_HCAD_Parcels/FeatureServer/0", 5818, "OBJECTID", fields),
)
spec["postal"] = (
    "https://services7.arcgis.com/z3I4HxFCWafiHSiG/arcgis/rest/services/COE_SSAP/FeatureServer/0",
    59964,
    "OBJECTID",
    "PID,parcel_id,ACTIVE,ZIPCODE,CITY,STATE,PROP_TYPE",
)


def check(page, key, ids):
    if [x["properties"][key] for x in page["features"]] != ids:
        raise ValueError("Page gap or duplicate")


def fetch(d, name):
    url, n, key, cols = spec[name]
    size = 1000 if name == "postal" else 2000
    q = url + "/query"
    d = d / name
    d.mkdir(exist_ok=True, parents=True)

    def inventory():
        layer = query(url)
        ids = sorted(query(q, where="1=1", returnIdsOnly="true")["objectIds"])
        count = query(q, where="1=1", returnCountOnly="true")["count"]
        if count != n or len(ids) != n or len(set(ids)) != n:
            raise ValueError("Changed inventory")
        return dict(url=url, layer=layer, ids=ids, count=count)

    start = inventory()
    p = d / "start.json"
    if p.exists() and json.loads(p.read_text()) != start:
        raise ValueError("Edited source")
    if not p.exists():
        p.write_text(json.dumps(start))

    def page(i):
        f = d / ("%06d.json.gz" % i)
        if f.exists():
            a = json.loads(gzip.decompress(f.read_bytes()))
        else:
            a = query(
                q,
                where="1=1",
                outFields=key + "," + cols,
                outSR=4326,
                orderByFields=key + " ASC",
                resultOffset=i,
                resultRecordCount=size,
                f="geojson",
            )
        check(a, key, start["ids"][i : i + size])
        if not f.exists():
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(
                gzip.compress(
                    json.dumps(a, separators=(",", ":")).encode(),
                    compresslevel=3,
                    mtime=0,
                )
            )
            tmp.replace(f)
        if i % 20000 == 0:
            print(name, i, flush=True)
        return f.name, hashlib.sha256(f.read_bytes()).hexdigest()

    with ThreadPoolExecutor(5) as pool:
        hashes = dict(pool.map(page, range(0, n, size)))
    if inventory() != start:
        raise ValueError("Changed during fetch")
    (d / "verified.json").write_text(json.dumps(hashes, indent=1))


if __name__ == "__main__":
    for k in sys.argv[2:]:
        fetch(Path(sys.argv[1]), k)
