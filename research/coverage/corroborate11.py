"""Test cadastral locations against mapped residential ways strictly inside the same lot."""

import json
import sys
import tempfile
import zipfile
from pathlib import Path

import county11
import numpy as np
import pandas as pd
import pyogrio as pg
import shapely as sh
from blocks import digest, polygons, require, verify_network
from macomb03 import XY, route
from orleans08 import exclusive


def addresses(root, stats):
    src = root.parent / "address.zip"
    meta = json.loads((root.parent / "leads/addresses.json").read_text())
    require(
        src.stat().st_size == meta["size"] == 5270029
        and digest(src)
        == "7876f162a0864bb15066769f2cd0154f8495a85b173eb5896be85ad2bf264ba4",
        "Address file",
    )
    with zipfile.ZipFile(src) as z, tempfile.TemporaryDirectory(dir=root) as d:
        require(
            len(set(z.namelist())) == len(z.namelist()) == 50 and z.testzip() is None,
            "Archive integrity",
        )
        z.extractall(d)
        db = Path(d) / "KentAddressPts.gdb"
        layer = "KentAddressPts_Dec26"
        a = pg.read_dataframe(
            db,
            layer=layer,
            columns=["County", "Unit"],
            fid_as_index=True,
            use_arrow=True,
        )
        require(
            a.index.is_unique
            and len(a) == pg.read_info(db, layer=layer)["features"] == 256810,
            "Addresses",
        )
        stats["input"] = len(a)
        g = a.to_crs(4326).geometry
        require(
            g.is_valid.all() and g.geom_type.eq("Point").all() and not g.is_empty.any(),
            "Invalid address",
        )
        return pd.DataFrame(
            dict(
                x=g.x,
                y=g.y,
                way=a.index,
                tag="address",
                eligible=a.County.eq("Kent County") & a.Unit.isna(),
            )
        ).reset_index(drop=True)


def run(root, work, bounds, dest):
    state, slug, fips, parcels, BOX, col = (
        "MI",
        "michigan",
        "26081",
        "kent",
        county11.BOX,
        "PPN_TEXT",
    )
    verify_network(work, slug)
    stats = {}
    d, g = county11.load(root, "dec")
    if root.name == "addresses":
        a = addresses(root, stats)
    else:
        with np.load(work / f"nat/building/{slug}.npz") as b:
            mask = (
                (b["x"] > BOX[0])
                & (b["x"] < BOX[2])
                & (b["y"] > BOX[1])
                & (b["y"] < BOX[3])
                & np.isin(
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
            )
            a = pd.DataFrame(
                {
                    k: b[v][mask]
                    for k, v in [
                        ("x", "x"),
                        ("y", "y"),
                        ("way", "ids"),
                        ("tag", "kind"),
                    ]
                }
            )
    a[XY] = np.rint(a[["x", "y"]] * 1e6).astype("int32")
    pts = sh.points(a[XY].to_numpy() / 1e6)
    i, j = sh.STRtree(g).query(pts, predicate="intersects")
    only = (np.bincount(i)[i] == 1) & (np.bincount(j)[j] == 1)
    v = a.iloc[i[only]].copy()
    v["row"] = j[only]
    stats["single_hit"] = len(v)
    v = v[~v.way.duplicated(False) & ~v.duplicated(XY, keep=False)]
    s = pd.read_parquet(root / "screen.parquet")
    s = s[s.pass_screen]
    v = v[v.row.isin(s.index)].set_index("row")
    if root.name == "addresses":
        existing = pd.read_parquet(root.parent / "ways.parquet")
        stats["also_mapped"] = int(s.loc[v.index, "key"].isin(existing.key).sum())
        v = v[v.eligible & ~s.loc[v.index, "key"].isin(existing.key)]
    v = v[exclusive(g, v, v.index)]
    require(d.loc[v.index, col].eq(s.loc[v.index, "key"]).all(), "Lot keys")
    t, h = county11.load(root, "common")
    j = s.loc[v.index, "j"].to_numpy()
    require(
        np.array_equal(t.PPN_TEXT.to_numpy()[j], s.loc[v.index, "key"].to_numpy()),
        "Service key mismatch",
    )
    v = v[exclusive(h, v, j)]
    v = v.join(s[["key", "block_id", "zcta", "housing_units"]], validate="one_to_one")
    stats["matched_lots"] = len(v)
    del g, d
    b = pd.read_parquet(work / f"block/results/{state}.parquet").set_index("block_id")
    ids, h = polygons(bounds / f"{state}.zip", b[b.index.str.startswith(fips)])
    p = sh.points(v[XY].to_numpy() / 1e6)
    i, j = sh.STRtree(h).query(p, predicate="within")
    same = (
        (np.bincount(i)[i] == 1)
        & (ids[j] == v.block_id.to_numpy()[i])
        & sh.is_valid(h[j])
    )
    a = v.iloc[i[same]].sort_index().reset_index(drop=True)
    stats["different_block"] = len(v) - len(a)
    require(
        a.key.is_unique and a.way.is_unique and a.zcta.eq(a.block_id.map(b.zcta)).all(),
        "Support",
    )
    a = route(work, root, a, stats, state)
    a.to_parquet(root / "ways.parquet", index=False, compression="zstd")
    p = (
        pd.read_parquet(root / f"{parcels}.parquet")
        .set_index("key")
        .loc[a.key]
        .reset_index()
    )
    require(p.block_id.equals(a.block_id), "Wrong block")
    stats.update(
        tags=a.tag.value_counts().to_dict(),
        reference_status=a.status.value_counts().to_dict(),
        centroid_status=p.status.value_counts().to_dict(),
        centroid_only=int((p.status.eq(0) & a.status.ne(0)).sum()),
        way_only=int((p.status.ne(0) & a.status.eq(0)).sum()),
    )
    both = p.status.eq(0) & a.status.eq(0)
    stats.update(
        common=int(both.sum()),
        common_blocks=a[both].block_id.nunique(),
        common_areas=a[both].zcta.nunique(),
        baseline_missing=int(a.block_id.map(b.route_status).ne("both").sum()),
    )
    for k in ["clinic", "accredited"]:
        stats[k + "_swaps"] = int(
            a.loc[both, k + "_id"].ne(p.loc[both, k + "_id"]).sum()
        )
        for unit in ["meters", "seconds"]:
            col = k + "_" + unit
            diff = (
                a.loc[both, col].astype(float) - p.loc[both, col].astype(float)
            ).abs()
            stats[col] = [
                float(diff.mean()),
                *diff.quantile([0.5, 0.95, 0.99]).tolist(),
            ]
    print(stats, flush=True)
    (dest / f"{parcels}_ways.json").write_text(json.dumps(stats, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
