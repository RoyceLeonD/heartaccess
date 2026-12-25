"""Test cadastral locations against mapped residential ways strictly inside the same lot."""

import json
import sys
from pathlib import Path

import county10
import numpy as np
import pandas as pd
import screen10
import shapely as sh
from blocks import polygons, require, verify_network
from macomb03 import XY, route
from orleans08 import exclusive
from pyproj import Transformer


def run(root, work, bounds, dest):
    tx = root.name != "pa"
    state, slug, fips, parcels, BOX, col = (
        ("TX", "texas", "48157", "fortbend", screen10.BOX, "CAD_Reference_Number")
        if tx
        else ("PA", "pennsylvania", "42049", "erie", county10.BOX, "taxpin")
    )
    verify_network(work, slug)
    stats = {}
    if tx:
        d = pd.read_parquet(root / "CamaSummary.parquet").reset_index(drop=True)
        g = sh.from_wkb(d.wkb.to_numpy())
        g[~screen10.valid(g)] = None
        g = sh.transform(
            g,
            Transformer.from_crs(2278, 4326, always_xy=True).transform,
            interleaved=False,
        )
        g[~sh.is_valid(g)] = None
    else:
        d, g = county10.inventory(root, "erie", 113168, {})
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
                for k, v in [("x", "x"), ("y", "y"), ("way", "ids"), ("tag", "kind")]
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
    v = v[exclusive(g, v, v.index)]
    require(d.loc[v.index, col].eq(s.loc[v.index, "key"]).all(), "Lot keys")
    if not tx:
        t, h = county10.inventory(root, "second", 112682, {})
        t["j"] = t.index
        j = t.set_index("taxpin").loc[s.loc[v.index, "key"], "j"].to_numpy()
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
