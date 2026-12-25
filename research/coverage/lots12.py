"""Genesee 2025 service. Reconcile private pages and require improved lots."""

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyogrio
import shapely as sh
from blocks import require
from genesee12 import CLASS, FIELDS, REV, URL, N
from macomb03 import XY
from orleans08 import exclusive
from pyproj import Transformer
from screen10 import boundaries, run, unique, valid

BOX = (-84.08, 42.73, -83.34, 43.32)
IDS = ["ParIDShort", "ParcelID", "PARIDPACK"]


def identity(a):
    return (
        a.PARIDPACK.str.fullmatch("[0-9]{10}", na=False)
        & a.ParIDShort.str.replace("-", "", regex=False).eq(a.PARIDPACK)
        & a.ParcelID.eq("25-" + a.ParIDShort)
    ).fillna(False)


def improved(a):
    return (
        a.ParcelType.isin(["Lot", "Tract"])
        & a.PropClass.eq(CLASS)
        & a.ClassType.eq("Residential")
        & a.IsExempt.eq("No")
    ).fillna(False)


def decode(root):
    p = root / "genesee"
    before = json.loads((p / "before.json").read_text())
    ids = before["ids"]
    require(
        before == json.loads((p / "after.json").read_text())
        and ids == sorted(set(ids))
        and len(ids) == N
        and before["revision"] == REV
        and before["fields"] == FIELDS
        and before["url"] == URL,
        "Inventory",
    )
    rows = []
    for i in range(0, N, 2000):
        doc = json.loads(gzip.decompress((p / f"{i}.json.gz").read_bytes()))
        doc.pop("exceededTransferLimit", None)
        a = pyogrio.read_dataframe(json.dumps(doc).encode())
        require(
            a.FID.tolist() == ids[i : i + 2000] and a.crs.to_epsg() == 3857,
            "Page order or CRS",
        )
        require(
            set(a.columns) == set(FIELDS.split(",")) | {"geometry"}, "Unexpected fields"
        )
        rows.append(a)
    d = pd.concat(rows, ignore_index=True).to_crs(4326)
    require(d.PropClass.eq(CLASS).sum() == before["count"], "Class count drift")
    b = pd.DataFrame(d.drop(columns="geometry"))
    b["wkb"] = sh.to_wkb(d.geometry.to_numpy())
    b.to_parquet(root / "inventory.parquet", index=False, compression="zstd")


def screen(root, work, bounds):
    a = pd.read_parquet(root / "inventory.parquet")
    g = sh.from_wkb(a.pop("wkb").to_numpy())
    good = valid(g)
    g[~good] = None
    ids = identity(a)
    u = unique(a, IDS)
    z = dict(
        advertised=N,
        pages=(N + 1999) // 2000,
        revision=REV,
        rows=len(a),
        internal_gaps=int(a.FID.max() - a.FID.min() + 1 - len(a)),
        invalid_geometry=int((~good).sum()),
        bad_identity=int((~ids).sum()),
        repeat_rows=int((~u).sum()),
        improved=int(a.PropClass.eq(CLASS).sum()),
        residential_filter=int(improved(a).sum()),
    )
    d = a[good & ids & u & improved(a)].copy()
    z["matched"] = len(d)

    def crs(x, y):
        return Transformer.from_crs(x, y, always_xy=True).transform

    pt = sh.centroid(sh.transform(g[d.index], crs(4326, 26917), interleaved=False))
    d["x"], d["y"] = crs(26917, 4326)(sh.get_x(pt), sh.get_y(pt))
    d[XY] = np.rint(d[["x", "y"]] * 1e6).astype("int32")
    d = d[~d.duplicated(XY, keep=False)]
    z["unique_xy"] = len(d)
    d = d[exclusive(g, d, d.index)].copy()
    z["single_lot"] = len(d)
    d["key"] = d.ParcelID
    d["secondary"] = d.PARIDPACK
    d["USEDESC"] = d.ParcelType
    boundaries(root, work, bounds, d, g, z, "MI", "26049", BOX, 0)
    b = pd.read_parquet(root / "screen.parquet")
    ok = b.PropZip.str.fullmatch("[0-9]{5}", na=False) & b.PropZip.eq(b.zcta)
    z["failed_property_zip"] = int((~ok).sum())
    b["pass_screen"] &= ok
    b.to_parquet(root / "screen.parquet", compression="zstd")
    (root / "screen.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    root, work, bounds, dest = map(Path, sys.argv[1:])
    decode(root)
    screen(root, work, bounds)
    run(root, work, dest, "MI", "michigan", "genesee", "26049")
