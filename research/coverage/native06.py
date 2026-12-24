"""Restore native DeKalb polygons, verifying every object and parcel identifier."""

import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gp
import pandas as pd
from blocks import require
from intake05 import SPEC, inventory
from macomb_intake import query


def page(path, cache, name):
    u, _, _, _, fields = SPEC[name]
    sr = 2240 if name == "dk25" else 3857
    cols = fields.split(",")[:2]
    t = json.loads(gzip.decompress(path.read_bytes()))["features"]
    prop = pd.DataFrame([v["properties"] for v in t]).sort_values("OBJECTID")
    ids = prop.OBJECTID
    out = cache / (name + path.name)
    if not out.exists():
        j = query(
            u + "/query",
            where=f"OBJECTID BETWEEN {ids.min()} AND {ids.max()}",
            outFields=",".join(cols),
            returnGeometry="true",
            outSR=sr,
        )
        require(
            not j.get("exceededTransferLimit")
            and len(j["features"]) == len(t)
            and all(set(v["attributes"]) == set(cols) for v in j["features"]),
            "Incomplete",
        )
        tmp = out.with_suffix(".tmp")
        tmp.write_bytes(
            gzip.compress(
                json.dumps(j, separators=(",", ":")).encode(), compresslevel=4, mtime=0
            )
        )
        tmp.replace(out)
        time.sleep(0.4)
    frame = gp.read_file(
        gzip.decompress(out.read_bytes()), engine="pyogrio"
    ).sort_values("OBJECTID")
    require(
        frame.crs.to_epsg() == sr
        and frame[cols]
        .astype("string")
        .reset_index(drop=True)
        .equals(prop[cols].astype("string").reset_index(drop=True)),
        "Native ID mismatch",
    )
    return len(frame)


def run(prev, root, name):
    raw = prev / "dk25" if name == "dk25" else root / "dk"
    cache = root / "native"
    cache.mkdir(exist_ok=True)
    m = json.loads((raw / "complete.json").read_text())
    require(inventory(name)[0] == m, "Source changed")
    total = 0
    with ThreadPoolExecutor(5) as pool:
        for i, n in enumerate(
            pool.map(lambda p: page(p, cache, name), sorted(raw.glob("*.json.gz"))), 1
        ):
            total += n
            if not i % 10:
                print(i, total, flush=True)
    require(total == m["count"] and inventory(name)[0] == m, "Incomplete inventory")
    (cache / (name + ".verified")).write_text(str(total) + "\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
