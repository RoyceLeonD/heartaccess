"""Test parcel center choices only on existing reference lots. Never add origins."""

import sys, json
from pathlib import Path
import numpy as np
import pandas as pd
import shapely as sh
from pyproj import Transformer
from blocks import require, polygons, verify_network
from macomb03 import XY, route
from county11 import load
from abstain11 import ci


def centers(g):
    radius = sh.length(sh.maximum_inscribed_circle(g, tolerance=0.25))
    return {
        "rectangle": sh.centroid(sh.oriented_envelope(g)),
        "core": sh.centroid(sh.buffer(g, -radius * 0.5)),
    }


def exclusive(points, g, idx):
    i, j = sh.STRtree(g).query(points, predicate="intersects")
    keep = np.zeros(len(points), bool)
    keep[i] = (np.bincount(i)[i] == 1) & (idx[i] == j) & sh.within(points[i], g[j])
    return keep


def generate(root, work, bounds):
    verify_network(work, "texas")
    a, g = load(root, "august")
    b, h = load(root, "april")
    v = pd.concat(
        [
            pd.read_parquet(p / "validation.parquet")
            .query("prior == True")
            .assign(group=tag)
            for p, tag in [(root, "primary"), (root / "secondary", "secondary")]
        ],
        ignore_index=True,
    )
    require(v.key.is_unique and v.status.eq(0).all(), "Reference eligibility")

    def idx(t):
        return (
            t[~t.PROP_ID.duplicated(False)]
            .reset_index()
            .set_index("PROP_ID")
            .loc[v.PROP_ID, "index"]
            .values
        )

    j = idx(a)
    l = idx(b)
    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    ids, blocks = polygons(bounds / "TX.zip", base[base.index.str.startswith("48041")])
    bi = pd.Index(ids).get_indexer(v.block_id)
    require((bi >= 0).all(), "Missing blocks")
    out = []
    for n, c in centers(
        sh.transform(
            g[j],
            Transformer.from_crs(4326, 32614, always_xy=True).transform,
            interleaved=False,
        )
    ).items():
        p = sh.transform(
            c,
            Transformer.from_crs(32614, 4326, always_xy=True).transform,
            interleaved=False,
        )
        xy = np.rint(sh.get_coordinates(p) * 1e6).astype("int32")
        r = sh.points(xy / 1e6)
        ok = (
            exclusive(p, g, j)
            & exclusive(r, g, j)
            & exclusive(p, h, l)
            & exclusive(r, h, l)
            & exclusive(r, blocks, bi)
            & ~pd.DataFrame(xy).duplicated(keep=False).to_numpy()
        )
        u = v[["key", "block_id", "zcta", "housing_units", "group"]].copy()
        u[XY] = xy
        out.append(u[ok].assign(method=n))
    t = pd.concat(out, ignore_index=True)
    y = route(work, root, t, {}, "TX")
    require(y.equals(route(work, root, t, {}, "TX")), "Repeat routing")
    y.to_parquet(root / "interior.parquet", compression="zstd", index=False)


def metrics(a, r):
    d = {}
    for k in ["clinic", "accredited"]:
        for u in ["seconds", "meters"]:
            c = k + "_" + u
            d[c] = (a[c].astype(float) - r[c].astype(float)).abs()
        d[k + "_wrong"] = a[k + "_id"].ne(r[k + "_id"]) * 100.0
    t = pd.DataFrame(d)
    t["loss"] = (t.clinic_seconds + t.accredited_seconds) / 2 + (
        t.clinic_meters + t.accredited_meters
    ) / 30
    t["within50"] = a.road_gap_m.le(50) * 100.0
    t["gap_error"] = (a.road_gap_m.astype(float) - r.road_gap_m.astype(float)).abs()
    t["minute"] = t[["clinic_seconds", "accredited_seconds"]].max(axis=1).ge(60) * 100.0
    t.index = r.block_id
    return t


def score(folder, dest):
    root = folder / "p18"
    old = pd.read_parquet(folder / "p1/cache/TX.residential.parquet")
    t = pd.read_parquet(root / "interior.parquet")
    out = {}
    for p, tag in [(root, "primary"), (root / "secondary", "secondary")]:
        r = pd.read_parquet(p / "ways.parquet").set_index("key")
        a = pd.read_parquet(p / "validation.parquet").set_index("key").loc[r.index]
        require(
            a.prior.all() and a.block_id.equals(r.block_id) and r.status.eq(0).all(),
            "Alignment",
        )
        masks = {"all": r.status.eq(0)}
        if tag == "primary":
            seen = set(r.block_id)
        else:
            masks["unseen_blocks"] = (
                ~r.block_id.isin(seen)
                & ~r.block_id.str[:11].isin(old.block_id.str[:11])
                & ~r.way.isin(old.way)
            )
        for name, mask in masks.items():
            ix = r.index[mask]
            z = out[tag + "_" + name] = {"references": len(ix), "methods": {}}
            for k, v in [
                ("centroid", a),
                ("rectangle", t[t.method.eq("rectangle")].set_index("key")),
                ("core", t[t.method.eq("core")].set_index("key")),
            ]:
                ok = ix.intersection(v.index)
                keep = ok[v.loc[ok].status.eq(0)]
                m = metrics(v.loc[keep], r.loc[keep])
                base = metrics(a.loc[keep], r.loc[keep])
                diff = m.loss - base.loss
                z["methods"][k] = dict(
                    geometry=len(ok),
                    paired=len(keep),
                    blocks=m.index.nunique(),
                    tracts=m.index.str[:11].nunique(),
                    means=m.mean().to_dict(),
                    versus_centroid=ci(diff),
                    block_equal=ci(diff.groupby(level=0).mean()),
                    improved=int(diff.lt(0).sum()),
                    worse=int(diff.gt(0).sum()),
                )
    (dest / "interior.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    folder, work, bounds, dest = map(Path, sys.argv[1:5])
    if sys.argv[5] == "build":
        generate(folder / "p18", work, bounds)
    score(folder, dest)
