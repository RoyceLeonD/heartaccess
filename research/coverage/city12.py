"""Audit city scope separately. Exclude boundary, identifier and use conflicts."""

import gzip
import json
import sys
from pathlib import Path

import geopandas as gp
import numpy as np
import pandas as pd
import pyogrio
import shapely as sh
from blocks import digest, require
from macomb03 import XY
from orleans08 import exclusive
from peachtree12 import FIELDS, REV, URL, N
from screen10 import boundaries, run, unique, valid


def identity(a):
    return (
        a.PIN.str.fullmatch("[0-9]{4}[ A-Z][0-9]{3,4}", na=False)
        & a.PIN.eq(a.PIN_1)
        & ("R" + a.PIN).eq(a.TAXPIN)
        & a.TAXPIN.eq(a.RPIN)
        & a.LRSN.eq(a.LRSN_1)
        & a.LRSN.gt(0)
    ).fillna(False)


def improved(a):
    return (
        a.PARCELTYPE.eq("P")
        & a.LOCSTATE.eq("GA")
        & (
            (a.PROPCLAS.eq("101") & a.PCDESC.eq("Residential SFR"))
            | (a.PROPCLAS.eq("107") & a.PCDESC.eq("Townhome"))
        )
        & pd.to_numeric(a.DWLGVAL1, errors="coerce").gt(0)
    ).fillna(False)


def screen(root, work, bounds):
    p = root / "pages"
    a = json.loads((p / "before.json").read_text())
    ids = a["ids"]
    require(
        a == json.loads((p / "after.json").read_text())
        and ids == sorted(set(ids))
        and len(ids) == N
        and a["url"] == URL
        and a["revision"] == REV
        and a["fields"] == FIELDS,
        "Source mismatch",
    )
    parts = []
    for i in range(0, N, 2000):
        doc = json.loads(gzip.decompress((p / f"{i}.json.gz").read_bytes()))
        doc.pop("exceededTransferLimit", None)
        v = pyogrio.read_dataframe(json.dumps(doc).encode())
        require(
            v.OBJECTID.tolist() == ids[i : i + 2000]
            and v.crs.to_epsg() == 2240
            and set(v.columns) == set(FIELDS.split(",")) | {"geometry"},
            "Page mismatch",
        )
        parts.append(v)
    t = pd.concat(parts, ignore_index=True)
    a = pd.DataFrame(t.drop(columns="geometry"))
    g = t.to_crs(4326).geometry.to_numpy()
    good = valid(g) & valid(t.geometry.to_numpy())
    g[~good] = None
    a["wkb"] = sh.to_wkb(g)
    a.to_parquet(root / "inventory.parquet", index=False, compression="zstd")
    del a["wkb"]
    u = unique(a, ["PIN", "TAXPIN", "LRSN", "LRSN_1", "RPIN", "PIN_1"])
    ok = identity(a)
    z = dict(
        scope="Peachtree Corners municipal subset only, county incomplete",
        advertised=N,
        rows=len(t),
        pages=len(parts),
        internal_gaps=ids[-1] - ids[0] + 1 - N,
        revision=REV,
        invalid_geometry=int((~good).sum()),
        repeat_rows=int((~u).sum()),
        bad_identity=int((~ok).sum()),
        improved=int(improved(a).sum()),
    )
    require(
        digest(root / "place.zip")
        == "85af23730c518c008e6869ce63dfa02d17ae61de601dd204b880ff43f5d31ff5",
        "Place source",
    )
    city = (
        gp.read_file(root / "place.zip", where="GEOID='1359735'")
        .to_crs(4326)
        .geometry.item()
    )
    sh.prepare(city)
    d = a[good & u & ok & improved(a)].copy()
    z["eligible_before_place"] = len(d)
    d = d[sh.covers(city, g[d.index])].copy()
    z["city_covered"] = len(d)
    pts = t.loc[d.index].geometry.centroid.to_crs(4326)
    d["x"], d["y"] = pts.x, pts.y
    d[XY] = np.rint(d[["x", "y"]] * 1e6).astype("int32")
    d = d[~d.duplicated(XY, keep=False)]
    z["unique_xy"] = len(d)
    d = d[exclusive(g, d, d.index)].copy()
    z["single_lot"] = len(d)
    d["key"] = d.TAXPIN
    d["secondary"] = d.LRSN_1
    d["USEDESC"] = d.PCDESC
    boundaries(
        root, work, bounds, d, g, z, "GA", "13135", (-84.30, 33.90, -84.15, 34.02), 107
    )
    b = pd.read_parquet(root / "screen.parquet")
    m = b.LOCZIP.str.fullmatch("[0-9]{5}", na=False) & b.LOCZIP.eq(b.zcta)
    z["failed_property_zip"] = int((~m).sum())
    b["pass_screen"] &= m
    b.to_parquet(root / "screen.parquet", compression="zstd")
    (root / "screen.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    root, work, bounds, dest = map(Path, sys.argv[1:])
    screen(root, work, bounds)
    run(root, work, dest, "GA", "georgia", "peachtree", "13135")
