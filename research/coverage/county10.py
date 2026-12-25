"""Compare two public Erie County inventories on stable tax pins."""

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import screen10
import shapely as sh
from blocks import require
from macomb03 import XY
from orleans08 import exclusive
from pyproj import Transformer

BOX = (-80.6, 41.79, -79.58, 42.32)


def inventory(root, k, n, z):
    p = root.parent / k
    rev, ids = json.loads((p / "ids.json").read_text())
    receipt = json.loads((p / "complete.json").read_text())
    require(
        receipt["revision"] == rev and receipt["n"] == len(set(ids)) == len(ids) == n,
        "Wrong inventory",
    )
    rows = []
    geos = []
    for off in range(0, n, 2000):
        a = json.loads(gzip.decompress((p / f"{off}.json.gz").read_bytes()))
        fs = a["features"]
        require(
            [f["properties"]["fid"] for f in fs] == ids[off : off + 2000], "Page order"
        )
        rows.extend(f["properties"] for f in fs)
        geos.extend(
            sh.from_geojson(
                [json.dumps(f["geometry"]) if f["geometry"] else None for f in fs]
            )
        )
    d = pd.DataFrame(rows)
    g = np.array(geos, dtype=object)
    ok = sh.is_valid(g) & (sh.area(g) > 0) & np.isin(sh.get_type_id(g), [3, 6])
    g[~ok] = None
    fmt = d.taxpin.str.fullmatch("[0-9]{14}", na=False)
    rep = d.taxpin.duplicated(False)
    z[k] = dict(
        receipt,
        invalid=int((~ok).sum()),
        invalid_id=int((~fmt).sum()),
        duplicate_valid_rows=int((fmt & rep).sum()),
        unique_id=d.taxpin.nunique(),
        pages=len(range(0, n, 2000)),
        fid_holes=max(ids) - min(ids) + 1 - n,
    )
    return d[ok & fmt & ~rep].copy(), g


def homes(d):
    return (
        d["class"].eq("R")
        & d.luc.eq("R-10")
        & d.lucdesc.eq("SINGLE FAMILY")
        & d.bldgval.gt(0)
        & d.sqft.gt(0)
    )


def audit(root, z):
    d, g = inventory(root, "erie", 113168, z)
    t, h = inventory(root, "second", 112682, z)
    z.update(
        old_only=int((~d.taxpin.isin(t.taxpin)).sum()),
        new_only=int((~t.taxpin.isin(d.taxpin)).sum()),
    )
    d = d[homes(d)].copy()
    z["eligible"] = len(d)
    t["lot"] = t.index
    d = d.join(
        t.set_index("taxpin")[["lot", "sqft"]],
        on="taxpin",
        how="inner",
        rsuffix="_new",
        validate="1:1",
    )
    z["matched"] = len(d)
    d = d[d.sqft.eq(d.sqft_new)].copy()
    z["equal_sqft"] = len(d)
    f = g[d.index]
    b = h[d.lot.to_numpy()]
    z["exact_geometry"] = int(sh.equals(f, b).sum())
    same = sh.equals_exact(f, b, 1e-6, normalize=True) & (
        np.abs(sh.area(f) / sh.area(b) - 1) < 0.001
    )
    d = d[same].copy()
    z["consistent"] = len(d)
    print(z, flush=True)
    require(len(d) > 0, "No stable lot")

    def proj(a, b, v):
        return sh.transform(
            v, Transformer.from_crs(a, b, always_xy=True).transform, interleaved=False
        )

    pt = proj(26917, 4326, sh.centroid(proj(4326, 26917, g[d.index])))
    d["x"], d["y"] = sh.get_x(pt), sh.get_y(pt)
    d[XY] = np.rint(d[["x", "y"]] * 1e6).astype("int32")
    d = d[~d.duplicated(XY, keep=False)]
    z["unique_xy"] = len(d)
    d = d[exclusive(g, d, d.index) & exclusive(h, d, d.lot.to_numpy())].copy()
    z["exclusive"] = len(d)
    d = d.rename(columns=dict(taxpin="key", luc="USEDESC", fid="secondary"))
    return d[["key", "secondary", "USEDESC", "x", "y", *XY]], g, h[d.lot.to_numpy()]


def screen(root, work, bounds):
    z = {}
    d, g, h = audit(root, z)
    g[d.index] = sh.union(g[d.index], h)
    d = d[sh.is_valid(g[d.index])].copy()
    screen10.boundaries(root, work, bounds, d, g, z, "PA", "42049", BOX, 0)


if __name__ == "__main__":
    if sys.argv[1] == "screen":
        screen(*map(Path, sys.argv[2:]))
    else:
        screen10.run(*map(Path, sys.argv[2:]), "PA", "pennsylvania", "erie", "42049")
