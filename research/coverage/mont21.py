"""Quarantined MCAD A1 lots with prior-year geometry and postal point checks."""

import sys, json, gzip
from pathlib import Path
import pandas as pd, numpy as np, shapely as sh
from blocks import digest, require
from houston21 import SPEC
from spatial16 import boundaries
from orleans08 import exclusive
from macomb03 import XY
from brazoria15 import same_footprint
from screen10 import run

BOX = (-95.90, 29.95, -95.00, 30.72)
ADDR = "Montgomery_County_Address_Points"


def project(root, name):
    ispoint = name == ADDR
    d = root / name
    meta = json.loads((d / "start.json").read_text())
    v = json.loads((d / "verified.json").read_text())
    if ispoint:
        require(
            meta["edit"] == v["edit"] and v["ids"] == meta["ids"],
            "Changed address snapshot",
        )
        v = v["hashes"]
    n = 282669 if ispoint else SPEC[int(name)][1]
    require(len(set(meta["ids"])) == len(meta["ids"]) == meta["count"] == n, "Total")
    pages = []
    for i in range(0, n, 2000):
        path = d / f"{i:06d}.json.gz"
        require(digest(path) == v[path.name], "Page checksum")
        page = json.loads(gzip.decompress(path.read_bytes()))["features"]
        x = pd.DataFrame([f["properties"] for f in page])
        require(
            x["FID" if ispoint else "OBJECTID"].tolist() == meta["ids"][i : i + 2000],
            "Repeated or missing",
        )
        g = sh.from_geojson(
            np.array(
                [json.dumps(f["geometry"]) if f["geometry"] else None for f in page],
                dtype=object,
            ),
            on_invalid="ignore",
        )
        ok = (
            sh.is_valid(g)
            & ~sh.is_empty(g)
            & np.isin(sh.get_type_id(g), [0] if ispoint else [3, 6])
        )
        g[~ok] = None
        x["wkb"] = sh.to_wkb(g)
        pages.append(x)
    a = pd.concat(pages, ignore_index=True)
    print(name, len(a), a.wkb.isna().sum(), flush=True)
    a.to_parquet(root / f"{name}.parquet", index=False, compression="zstd")


def load(root, name):
    a = pd.read_parquet(root / f"{name}.parquet")
    return a, sh.from_wkb(a.pop("wkb").to_numpy())


def eligible(d, year):
    return (
        d.PARCEL_ID.gt(0)
        & d.PARCEL_ID.mod(1).eq(0)
        & ~d.PARCEL_ID.duplicated(False)
        & d.STATECLASS.eq("A1")
        & d.YEAR_BUILT.between(1700, 2022)
        & d.IMPR_SQ_FT.gt(0)
        & d.TAX_YEAR.eq(year)
    )


def inventory(d, g):
    return dict(
        rows=len(d),
        years=d.TAX_YEAR.fillna(-1).astype(int).value_counts().to_dict(),
        repeated=int(d.PARCEL_ID.duplicated(False).sum()),
        bad_id=int((~d.PARCEL_ID.gt(0)).sum()),
        invalid=int(sh.is_missing(g).sum()),
        a1=int(d.STATECLASS.eq("A1").sum()),
    )


def screen(root, work, bounds):
    a, g = load(root, "2026")
    b, h = load(root, "2024")
    p, pts = load(root, ADDR)
    require([len(a), len(b), len(p)] == [329989, 322899, 282669], "Inventory")
    z = dict(
        quarantine=True,
        current=inventory(a, g),
        historic=inventory(b, h),
        new=int((~a.PARCEL_ID.isin(b.PARCEL_ID)).sum()),
        gone=int((~b.PARCEL_ID.isin(a.PARCEL_ID)).sum()),
        addresses=len(p),
        invalid_address=int(sh.is_missing(pts).sum()),
        missing_postcode=int((~p.Post_Code.str.fullmatch("[0-9]{5}", na=False)).sum()),
    )
    early = (
        b[eligible(b, 2024) & ~sh.is_missing(h)].reset_index().set_index("PARCEL_ID")
    )
    x = a[eligible(a, 2026) & ~sh.is_missing(g)].copy()
    z.update(early=len(early), current_eligible=len(x))
    x = x[x.PARCEL_ID.isin(early.index)].copy()
    z["both"] = len(x)
    x = x[
        x.YEAR_BUILT.eq(x.PARCEL_ID.map(early.YEAR_BUILT))
        & x.IMPR_SQ_FT.eq(x.PARCEL_ID.map(early.IMPR_SQ_FT))
    ].copy()
    z["stable_attributes"] = len(x)
    print(z, flush=True)
    x["old_row"] = x.PARCEL_ID.map(early["index"])
    x = x[same_footprint(g[x.index], h[x.old_row])].copy()
    z["stable_polygon"] = len(x)
    # Reject multiple address interests, overlaps, boundary hits and repeated coordinates.
    i, j = sh.STRtree(g).query(pts, predicate="intersects")
    keep = (
        (np.bincount(i)[i] == 1) & (np.bincount(j)[j] == 1) & sh.contains(g[j], pts[i])
    )
    linked = pd.Series(i[keep], index=j[keep])
    x = x[x.index.isin(linked.index)].copy()
    z["one_address"] = len(x)
    p["x"] = sh.get_x(pts)
    p["y"] = sh.get_y(pts)
    p[XY] = np.rint(p[["x", "y"]] * 1e6)
    ok = (
        ~p.duplicated(XY, False)
        & p.FIPS.astype(str).eq("48339")
        & p.County.eq("MONTGOMERY")
        & p.Date_Acq.astype(str).eq("202307")
        & p.Source.eq("HGAC")
        & p.Post_Code.str.fullmatch("77[0-9]{3}", na=False)
    )
    z["reference_ok"] = int(ok.sum())
    x = x[linked.loc[x.index].isin(p.index[ok])].copy()
    ref = p.loc[linked.loc[x.index]].set_axis(x.index)
    x = x[exclusive(g, ref, x.index) & exclusive(h, ref, x.old_row.to_numpy())].copy()
    x["PROPERTYZIP"] = ref.Post_Code
    x["secondary"] = ref.FID
    x["key"] = x.PARCEL_ID.astype("int64").astype(str)
    x["USEDESC"] = "A1"
    z["postal_point"] = len(x)
    centroid = sh.centroid(g[x.index])
    x["x"] = sh.get_x(centroid)
    x["y"] = sh.get_y(centroid)
    x[XY] = np.rint(x[["x", "y"]] * 1e6).astype("int32")
    x = x[exclusive(h, x, x.old_row.to_numpy())].copy()
    print(z, flush=True)
    require(len(x) > 0, "Empty screen")
    del h, b, pts
    boundaries(root, work, bounds, x, g, z, "TX", "48339", BOX, 52)


if __name__ == "__main__":
    root, work, bounds, dest = map(Path, sys.argv[1:5])
    stage = sys.argv[5]
    if stage == "screen":
        screen(root, work, bounds)
    elif stage == "route":
        run(root, work, dest, "TX", "texas", "mont", "48339")
    else:
        project(root, stage)
