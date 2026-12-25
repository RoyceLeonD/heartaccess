"""Jefferson KY. Historical land use is a stratum for location tests only.
Never credit it as an observed current dwelling or as expanded residential coverage.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blocks import polygons, require, verify_network
from county11 import load
from lojic13 import N
from macomb03 import XY, route
from orleans08 import exclusive
from screen10 import boundaries, run, unique

BOX = (-86.05, 37.92, -85.27, 38.44)


def coords(d):
    d = d[np.isfinite(d.x) & np.isfinite(d.y)].copy()
    d[XY] = np.rint(d[["x", "y"]] * 1e6).astype("int32")
    return d[~d.duplicated(XY, keep=False)].copy()


def ids(a):
    return (
        a.PARCEL_TYPE.eq(0)
        & a.LRSN.gt(0)
        & a.PARCELID.str.fullmatch("[A-Z0-9]{12}", na=False)
        & a.GLOBALID.notna()
        & unique(a, ["LRSN", "PARCELID", "GLOBALID"])
    )


def verify(a, n):
    require(len(a) == N[n] and a.OBJECTID.is_unique, "ID totals")
    return dict(
        total=len(a), gaps=int(a.OBJECTID.max() - a.OBJECTID.min() + 1 - len(a))
    )


def parcels(root, work, bounds):
    verify_network(work, "kentucky")
    a, g = load(root, "ky")
    z = {"ky": verify(a, "ky")}
    keep = ids(a)
    z.update(
        repeat_lrsn=int(a.LRSN.duplicated(False).sum()),
        repeat_parcel=int(a.PARCELID.duplicated(False).sum()),
        repeat_guid=int(a.GLOBALID.duplicated(False).sum()),
        invalid=int(sh.is_missing(g).sum()),
        parcel_type=int(a.PARCEL_TYPE.eq(0).sum()),
        id_pass=int(keep.sum()),
    )
    d = coords(a[keep & ~sh.is_missing(g)])
    z["unique_centroid"] = len(d)
    d = d[exclusive(g, d, d.index)].copy()
    z["interior"] = len(d)
    d["key"] = d.PARCELID
    d["secondary"] = d.LRSN
    d["USEDESC"] = "Historical single-family location test"
    # Mark separately whether a pinned mapped residential point is present.
    with np.load(work / "nat/building/kentucky.npz") as b:
        ok = np.isin(
            b["kind"],
            [
                "house",
                "residential",
                "detached",
                "semidetached_house",
                "terrace",
                "bungalow",
            ],
        )
        w = coords(pd.DataFrame(dict(x=b["x"][ok], y=b["y"][ok], way=b["ids"][ok])))
    i, j = sh.STRtree(g).query(
        sh.points(w[XY].to_numpy() / 1e6), predicate="intersects"
    )
    only = (np.bincount(i)[i] == 1) & (np.bincount(j)[j] == 1)
    v = w.iloc[i[only]].copy()
    v.index = j[only]
    v = v[exclusive(g, v, v.index)]
    d["mapped"] = d.index.isin(v.index)
    z["mapped_before_release_exclusion"] = int(d.mapped.sum())
    boundaries(root, work, bounds, d, g, z, "KY", "21111", BOX, 11865)
    s = pd.read_parquet(root / "screen.parquet")
    z["mapped_after_exclusion"] = int(s.loc[s.pass_screen, "mapped"].sum())
    s.to_parquet(root / "base.parquet", compression="zstd")
    (root / "base.json").write_text(json.dumps(z, indent=2) + "\n")


def land(root):
    z = json.loads((root / "base.json").read_text())
    s = pd.read_parquet(root / "base.parquet")
    d = s[s.pass_screen].copy()
    a, g = load(root, "ky")
    t, h = load(root, "land")
    z["land"] = verify(t, "land")
    z["invalid_land"] = int(sh.is_missing(h).sum())
    i, j = sh.STRtree(h).query(
        sh.points(d[XY].to_numpy() / 1e6), predicate="intersects"
    )
    un = (np.bincount(i)[i] == 1) & (np.bincount(j)[j] == 1)
    one = t.LANDUSE_CODE.eq(1) & t.LANDUSE_NAME.eq("SINGLE FAMILY")
    z["historic_one"] = int(one.sum())
    sel = un & one.to_numpy()[j]
    d = d.iloc[i[sel]].copy()
    d["j"] = j[sel]
    d = d[exclusive(h, d, d.j.to_numpy())]
    z["unique_land"] = len(d)
    x, y = g[d.index], h[d.j.to_numpy()]
    area = sh.area(sh.intersection(x, y))
    iou = area / (sh.area(x) + sh.area(y) - area)
    z["median_iou"] = float(np.median(iou))
    d = d[iou >= 0.995].copy()
    z["historic_overlap"] = len(d)
    d.to_parquet(root / "historical.parquet", compression="zstd")
    (root / "historical.json").write_text(json.dumps(z, indent=2) + "\n")
    print(z, flush=True)


def linked(a):
    # ACTIVE has only code zero in the public layer. Make no active-status inference.
    return (
        a.STATE.eq("KY")
        & a.ZIPCODE.str.fullmatch("[0-9]{5}", na=False)
        & unique(a, ["PARCELID", "LRSN"])
    )


def addresses(root, work, bounds, dest):
    z = json.loads((root / "historical.json").read_text())
    a = pd.read_parquet(root / "addr.parquet")
    z["addr"] = verify(a, "addr")
    z["active_codes"] = int(a.ACTIVE.nunique())
    z["repeat_address_parcel_rows"] = int(a.PARCELID.duplicated(False).sum())
    a = coords(a[linked(a)])
    z["unique_addresses"] = len(a)
    s = pd.read_parquet(root / "historical.parquet")
    s["row"] = s.index
    a = a.merge(
        s[["row", "PARCELID", "LRSN"]], on=["PARCELID", "LRSN"], validate="1:1"
    ).set_index("row")
    z["address_dual_key"] = len(a)
    a = a[a.ZIPCODE.eq(s.loc[a.index, "zcta"])]
    z["site_zip_match"] = len(a)
    _, g = load(root, "ky")
    a = a[exclusive(g, a, a.index)]
    del g
    _, h = load(root, "land")
    a = a[exclusive(h, a, s.loc[a.index, "j"].to_numpy())]
    del h
    z["unique_both"] = len(a)
    a = a.join(
        s[["key", "block_id", "zcta", "housing_units", "mapped"]], validate="1:1"
    )
    b = pd.read_parquet(work / "block/results/KY.parquet").set_index("block_id")
    labels, g = polygons(bounds / "KY.zip", b[b.index.str.startswith("21111")])
    i, j = sh.STRtree(g).query(sh.points(a[XY].to_numpy() / 1e6), predicate="within")
    ok = (
        (np.bincount(i)[i] == 1)
        & (labels[j] == a.block_id.to_numpy()[i])
        & sh.is_valid(g[j])
    )
    a = a.iloc[i[ok]].sort_index()
    s = s.loc[a.index]
    z["same_block"] = len(a)
    z["mapped_final"] = int(s.mapped.sum())
    z["cad_primary_y"] = int(a.CAD_PRIMARY.eq("Y").sum())
    require(len(a) > 0 and a.key.is_unique, "No test")
    s.to_parquet(root / "screen.parquet", compression="zstd")
    (root / "screen.json").write_text(json.dumps(z, indent=2) + "\n")
    run(root, work, dest, "KY", "kentucky", "louisville", "21111")
    a["way"] = a.OBJECTID
    a = route(work, root, a.reset_index(drop=True), {}, "KY")
    a.to_parquet(root / "ways.parquet", compression="zstd", index=False)
    p = pd.read_parquet(root / "louisville.parquet")
    require(p.key.equals(a.key), "Test alignment")
    both = a.status.eq(0) & p.status.eq(0)
    out = dict(
        sites=len(a),
        centroid_only=int((p.status.eq(0) & ~both).sum()),
        address_only=int((a.status.eq(0) & ~both).sum()),
        common=int(both.sum()),
        mapped_common=int((both & p.mapped).sum()),
    )
    for k in ["clinic", "accredited"]:
        out[k + "_swaps"] = int((p[k + "_id"].ne(a[k + "_id"]) & both).sum())
        for u in ["seconds", "meters"]:
            v = k + "_" + u
            e = (a.loc[both, v].astype(float) - p.loc[both, v].astype(float)).abs()
            out[v] = [float(e.mean()), *e.quantile([0.5, 0.95, 0.99]).tolist()]
    (dest / "louisville_pairs.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    mode = sys.argv[1]
    dict(parcels=parcels, land=land, addresses=addresses)[mode](
        *map(Path, sys.argv[2:])
    )
