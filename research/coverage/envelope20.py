"""Use the spread of nearby distinct destination routes for uncertainty only."""

import sys, json
from pathlib import Path
import numpy as np, pandas as pd
from scipy.spatial import cKDTree
from compare20 import band, collect, summary, ci, medoid, load, require
from macomb03 import XY


def edges(center, neighbors, mask, radius):
    # Include alternatives on the side where the alternative lies. Retain both tails.
    values = np.where(mask, neighbors, center[:, None])
    return (
        np.minimum(values.min(axis=1), center) - radius,
        np.maximum(values.max(axis=1), center) + radius,
    )


def evaluate(root, work, x, cal):
    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    a = base[base.route_status.eq("both")]
    xy = a[XY].astype(float).to_numpy() * [0.085, 0.111]
    near, j = cKDTree(xy).query(xy[a.index.get_indexer(x.index)], k=10)
    loc = pd.concat(
        [load(root, n)[0] for n in x["info"].county.unique()], ignore_index=True
    )
    m = medoid(loc).loc[x.index]
    r = pd.read_parquet(root / "TX_control_routes.parquet")
    r = r[r.status.eq(0) & r.block_id.isin(m.index)]
    ix = m.index.get_indexer(r.block_id)
    time, dist = band(cal, "medoid")
    out = pd.DataFrame(index=m.index)
    for label, factor in [("base", 1.0), ("wide", 1.26), ("envelope", 1.0)]:
        hits = np.ones(len(r), bool)
        for unit, k in [("seconds", time), ("meters", dist)]:
            width = []
            for end in ["clinic", "accredited"]:
                col = end + "_" + unit
                different = (
                    a[end + "_id"].to_numpy(int)[j]
                    != m[end + "_id"].to_numpy(int)[:, None]
                )
                mask = (near < 1600) & different & (label == "envelope")
                left, right = edges(
                    m[col].to_numpy(float),
                    a[col].to_numpy(float)[j],
                    mask,
                    np.ceil(k * x["info"].scale.to_numpy() * factor),
                )
                actual = r[col].to_numpy(float)
                hits &= (actual >= left[ix]) & (actual <= right[ix])
                width.append(right - left)
            out[label + "_" + unit] = np.mean(width, axis=0)
        out[label] = 100.0 * pd.Series(hits, index=r.block_id).groupby(level=0).all()
    require(out.notna().all().all() and out.envelope.ge(out.base).all(), "Envelope")
    return out


def run(folder, work, dest):
    p = folder / "p20"
    root = p / "edges"
    cal = pd.read_parquet(p / "contest/cal.parquet")
    dev = pd.read_parquet(p / "contest/model.parquet")
    x = collect(root, work, pd.read_parquet(root / "gate21.parquet"), True)
    require(
        x["info"].competition.all()
        and not set(x.index.str[:5])
        & (set(cal.index.str[:5]) | set(dev.index.str[:5])),
        "New competing geography only",
    )
    bands = evaluate(root, work, x, cal)
    bands.to_parquet(root / "envelope.parquet", compression="zstd")
    x.to_parquet(root / "model.parquet", compression="zstd")
    z = x["info"]
    out = {}
    for name, mask in {
        "all": z.competition,
        "near": ~z.far,
        "far": z.far,
        "dallas": z.county.eq("dallas"),
        "denton": z.county.eq("denton"),
    }.items():
        y = bands[mask]
        out[name] = dict(
            summary=summary(x[mask]),
            width_coverage=y.mean().to_dict(),
            coverage={k: ci(y[k]) for k in ["base", "wide", "envelope"]},
            change={k: ci(y.envelope - y[k]) for k in ["base", "wide"]},
        )
    (dest / "envelope.json").write_text(
        json.dumps(out, indent=1, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
