"""Verify all inventories, ids, page digests and geometry before selection."""

from valley22 import Path, spec, hashlib, gzip, json, check, sys
import numpy as np, pandas as pd, shapely as sh
from blocks import require
from mont21 import load


def project(root, name):
    url, n, key, cols = spec[name]
    d = root / name
    start = json.loads((d / "start.json").read_text())
    ids = start["ids"]
    dig = json.loads((d / "verified.json").read_text())
    size = 1000 if name == "postal" else 2000
    require(
        len(ids) == len(set(ids)) == start["count"] == n
        and start["url"] == url
        and len(dig) == (n + size - 1) // size,
        "Inventory",
    )
    pages = []
    for i in range(0, n, size):
        f = d / ("%06d.json.gz" % i)
        b = f.read_bytes()
        require(dig[f.name] == hashlib.sha256(b).hexdigest(), "Digest")
        page = json.loads(gzip.decompress(b))
        check(page, key, ids[i : i + size])
        x = pd.DataFrame([a["properties"] for a in page["features"]])
        require(set(x) == set([key] + cols.split(",")), "Unexpected fields")
        g = sh.from_geojson(
            np.array(
                [
                    json.dumps(a["geometry"]) if a["geometry"] else None
                    for a in page["features"]
                ],
                object,
            ),
            on_invalid="ignore",
        )
        ok = (
            sh.is_valid(g)
            & ~sh.is_empty(g)
            & np.isin(sh.get_type_id(g), [0] if name == "postal" else [3, 6])
        )
        g[~ok] = None
        x["wkb"] = sh.to_wkb(g)
        pages.append(x)
    a = pd.concat(pages, ignore_index=True)
    a = a.rename(
        columns=dict(
            PROP_ID="prop_id",
            geoID="geo_id",
            propType="prop_type_cd",
            stateCd="state_cd",
            imprvActualYearBuilt="yr_blt",
            imprvMainArea="imp_sqft",
        )
    )
    if name != "postal":
        for k in ["prop_id", "yr_blt", "imp_sqft"]:
            a[k] = pd.to_numeric(a[k], errors="coerce")
        for k in ["geo_id", "prop_type_cd", "state_cd"]:
            a[k] = a[k].astype("string").str.strip()
    print(name, len(a), a.wkb.isna().sum(), flush=True)
    a.to_parquet(root / (name + ".parquet"), compression="zstd", index=False)


if __name__ == "__main__":
    for n in sys.argv[2:]:
        project(Path(sys.argv[1]), n)
