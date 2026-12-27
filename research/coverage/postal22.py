"""Same-lot postal point check. Never turn a postal point alone into residential evidence."""

from pathlib import Path
import json, sys
import pandas as pd, numpy as np, shapely as sh
from mont21 import ADDR, load, XY
from blocks import require, polygons, verify_network
from macomb03 import route
from paired10 import sample
from abstain11 import ci
from validate import DEST


def eval_pair(a, b):
    def score(v):
        q = pd.DataFrame(index=b.index)
        for side in ["clinic", "accredited"]:
            for suffix in ["seconds", "meters"]:
                col = side + "_" + suffix
                q[col] = (v[col].astype(float) - b[col].astype(float)).abs()
        q["wrong_pct"] = 100.0 * v[DEST].ne(b[DEST]).any(axis=1)
        q["near_pct"] = 100.0 * v.road_gap_m.le(50)
        q["loss"] = (q.clinic_seconds + q.accredited_seconds) / 2 + (
            q.clinic_meters + q.accredited_meters
        ) / 30
        return q

    return {k: score(v) for k, v in a.items()}


def run(root, work, bounds, dest):
    verify_network(work, "texas")
    t = pd.read_parquet(root / "coe.parquet")
    a, geom = load(root.parent, "postal")
    a["Post_Code"] = a.ZIPCODE.astype("Int64").astype(str)
    a["x"] = sh.get_x(geom)
    a["y"] = sh.get_y(geom)
    a = a.set_index("OBJECTID").loc[t.secondary].reset_index()
    require(np.isfinite(a[["x", "y"]]).all().all(), "Selected missing geometry")
    a[XY] = np.rint(a[["x", "y"]] * 1e6).astype("int32")
    require(a.Post_Code.eq(t.zcta).all() and a.OBJECTID.is_unique, "Postcode")
    b = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    ids, h = polygons(bounds / "TX.zip", b[b.index.str.startswith("48215")])
    tree = sh.STRtree(h)
    ok = np.ones(len(t), bool)
    for pts in [sh.points(a[XY].to_numpy() / 1e6), sh.points(a.x, a.y)]:
        i, j = tree.query(pts, predicate="within")
        valid = (
            (np.bincount(i)[i] == 1)
            & sh.is_valid(h[j])
            & (ids[j] == t.block_id.to_numpy()[i])
        )
        ok &= np.isin(np.arange(len(t)), i[valid])
    x = (
        t[["key", "block_id", "housing_units", "zcta"]]
        .join(a[XY])[ok]
        .reset_index(drop=True)
    )
    z = dict(lots=len(t), same_block=len(x))
    p = route(work, root, x, z, "TX")
    p.to_parquet(root / "postal.parquet", compression="zstd", index=False)
    c = t.set_index("key").loc[p.key].reset_index()
    z.update(
        postal_status=p.status.value_counts().to_dict(),
        centroid_only=int((p.status.ne(0) & c.status.eq(0)).sum()),
        postal_only=int((c.status.ne(0) & p.status.eq(0)).sum()),
    )
    # Hash the parcel key before looking at either route. One mapped building per block.
    ways = pd.read_parquet(root / "ways.parquet")
    r = sample(ways[ways.key.isin(p.key)].copy())
    old = pd.read_parquet("p1/cache/TX.residential.parquet")
    v = {
        k: m.set_index("key").loc[r.key].set_axis(r.index)
        for k, m in [("centroid", c), ("postal", p)]
    }
    v["census"] = b.loc[r.index]

    def apart(a, u):
        return (
            np.linalg.norm(a[XY].to_numpy(float) - u[XY].to_numpy(float), axis=1) > 63
        )

    distinct = apart(r, v["centroid"]) & apart(r, v["postal"]) & apart(r, v["census"])
    both = (
        r.status.eq(0)
        & v["postal"].status.eq(0)
        & v["centroid"].status.eq(0)
        & v["census"].route_status.eq("both")
    )
    fresh = ~r.index.str[:11].isin(old.block_id.str[:11]) & ~r.way.isin(old.way)
    z.update(
        sample=len(r),
        separated=int(distinct.sum()),
        paired=int(both.sum()),
        centroid_pairs=int(v["centroid"].status.eq(0).sum()),
        postal_pairs=int(v["postal"].status.eq(0).sum()),
        reference_pairs=int(r.status.eq(0).sum()),
    )
    errors = eval_pair({k: a[both] for k, a in v.items()}, r[both])
    pd.concat(errors, axis=1).to_parquet(
        root / "postal_errors.parquet", compression="zstd"
    )
    for n, mask in {
        "common": both,
        "distinct": both & distinct,
        "fresh": both & distinct & fresh,
        "far": both & distinct & fresh & v["centroid"].road_gap_m.gt(50),
        "near": both & distinct & fresh & v["centroid"].road_gap_m.le(50),
    }.items():
        idx = r[mask].index
        if len(idx):
            diff = errors["postal"].loc[idx] - errors["centroid"].loc[idx]
            z[n] = dict(
                blocks=len(idx),
                tracts=idx.str[:11].nunique(),
                methods={k: q.loc[idx].mean().to_dict() for k, q in errors.items()},
                postal_minus_centroid={k: ci(diff[k]) for k in diff},
            )
    (dest / "postal.json").write_text(json.dumps(z, indent=1, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
