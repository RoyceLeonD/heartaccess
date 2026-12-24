"""Compare the full alternate official layers with the exact pass 05 inventories."""

import json
import sys
from pathlib import Path

import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from blocks import require, verify_network
from macomb03 import grid, route
from paired05 import clean, load
from will05 import overlap


def valid(g):
    return sh.is_valid(g) & (sh.area(g) > 0) & np.isin(sh.get_type_id(g), [3, 6])


def run(prev, root, work, dest, name):
    tx = name == "travis"
    key, state, slug, epsg, region = (
        ("tcad", "TX", "texas", 2277, "west-south-central")
        if tx
        else ("dk25", "GA", "georgia", 2240, "south-atlantic")
    )
    verify_network(work, slug)
    old, _, m = load(prev, name, False)
    cur, g, meta = load(root, name, True)
    require(
        m == meta
        and old.sort_values("OBJECTID")
        .reset_index(drop=True)
        .equals(cur.sort_values("OBJECTID").reset_index(drop=True)),
        "Changed inventory or attributes",
    )
    del old
    s = pd.read_parquet(prev / (key + ".parquet"))
    cur["key"] = clean(cur.PROP_ID if tx else cur.PARCELID)
    idx = cur[~cur.key.duplicated(False)].set_index("key").loc[s.key]
    if tx:
        require(
            np.array_equal(clean(idx.geo_id), s.secondary), "Secondary key mismatch"
        )
    pos = cur.index[~cur.key.duplicated(False)]
    ix = pd.Series(pos, index=cur.key.loc[pos]).loc[s.key].to_numpy()
    y = g[ix]
    pt = sh.points(s.lon_e6 / 1e6, s.lat_e6 / 1e6)
    good = valid(g)
    i, _j = sh.STRtree(g[good]).query(pt, predicate="intersects")
    unique = np.bincount(i, minlength=len(s)) == 1
    inside = (
        good[ix]
        & sh.contains(y, pt)
        & sh.contains_xy(y, s.x.to_numpy(), s.y.to_numpy())
    )
    result = {
        "comparison": meta,
        "equal_attribute_rows": len(cur),
        "invalid_comparison": int((~good).sum()),
        "tested": len(s),
        "matched_valid": int(good[ix].sum()),
        "unique_hit": int(unique.sum()),
        "inside": int(inside.sum()),
    }
    del cur, g, idx
    d, h, _ = load(prev, key, True)
    field = "OBJECTID_1" if tx else "OBJECTID"
    row = pd.Series(d.index, index=d[field]).loc[s[field]].to_numpy()
    x = h[row]
    require(valid(x).all() and sh.contains(x, pt).all(), "Primary mismatch")
    del d, h
    x = gp.GeoSeries(x, crs=4326).to_crs(epsg).to_numpy()
    y = gp.GeoSeries(y, crs=4326).to_crs(epsg).to_numpy()
    ok = valid(x) & valid(y)
    z = np.full(len(s), np.nan)
    z[ok] = overlap(x[ok], y[ok])
    keep = inside & unique & (z >= 0.999)
    s[["key"]].assign(inside=inside, unique=unique, iou=z, keep=keep).to_parquet(
        root / (name + "_flags.parquet"), index=False
    )
    result.update(
        under99=int((z < 0.99).sum()),
        under999=int((z < 0.999).sum()),
        kept=int(keep.sum()),
        dropped_pairs=int((~keep & s.status.eq(0)).sum()),
    )
    print(result, flush=True)
    if keep.any():
        q = s[keep].reset_index(drop=True)
        cols = [
            "clinic_id",
            "clinic_meters",
            "clinic_seconds",
            "accredited_id",
            "accredited_meters",
            "accredited_seconds",
            "status",
            "road_gap_m",
        ]
        r = route(work, root, q.drop(columns=cols), result, state)
        require(r[cols].equals(q[cols]), "Changed route")
        r.to_parquet(
            root / (name + "_checked.parquet"), compression="zstd", index=False
        )
        result.update(status=r.status.value_counts().to_dict(), zctas=r.zcta.nunique())
        grid(r, dest, result, state, region, name + "_grid.csv")
    (dest / (name + ".json")).write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5])
