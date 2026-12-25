"""Route new Tarrant lots separately from the existing mapped-point controls."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blocks import polygons, require
from lots14 import BOX, FIPS
from macomb03 import XY, route
from screen10 import run


def matched(work, q):
    with np.load(work / "nat/building/texas.npz") as b:
        x, y = b["x"], b["y"]
        ok = (
            (x > BOX[0])
            & (x < BOX[2])
            & (y > BOX[1])
            & (y < BOX[3])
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
        t = pd.DataFrame(
            dict(
                way=b["ids"][ok],
                lon_e6=np.rint(1e6 * x[ok]).astype("int32"),
                lat_e6=np.rint(1e6 * y[ok]).astype("int32"),
            )
        )
    t = t[~t.duplicated(XY, keep=False) & ~t.way.duplicated(False)]
    return q.join(t.set_index(XY), on=XY, how="inner", validate="1:1")


def trial(root, work, bounds, dest, mode=None):
    a = pd.read_parquet(root / "all.parquet")
    if mode is not None:
        require(root.name == "dual" and mode.name == "alpha", "Holdout")
        old = pd.read_parquet(root.parent / "control.parquet", columns=["key"])
        a = a[a.key.str.contains("[A-Z]") & ~a.key.isin(old.key)]
        return controls(root, work, bounds, dest, a, "alpha")
    s = a[a.pass_screen & ~a.prior]
    s.to_parquet(root / "screen.parquet", compression="zstd")
    print(s.zcta.eq("76071").sum(), flush=True)
    run(root, work, dest, "TX", "texas", "tarrant", FIPS)
    if root.name == "dual":
        return
    return controls(root, work, bounds, dest, a, "control")


def controls(root, work, bounds, dest, a, name):
    u = a[a.pass_screen & a.prior]
    q = pd.read_parquet(root / "controls_xy.parquet").loc[u.index]
    q = q[q.zcta.eq(u.zcta)].copy()
    q = matched(work, q)
    print("matches", len(q), flush=True)
    q = q.join(u[["block_id", "key", "housing_units"]])
    b = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    labels, g = polygons(bounds / "TX.zip", b[b.index.str.startswith(FIPS)])
    i, j = sh.STRtree(g).query(sh.points(q[XY].to_numpy() / 1e6), predicate="within")
    ok = (
        (np.bincount(i)[i] == 1)
        & (labels[j] == q.block_id.to_numpy()[i])
        & sh.is_valid(g[j])
    )
    v = q.iloc[i[ok]].sort_index()
    require(
        len(v) > 0 and v.way.is_unique and v.key.eq(v.parcel_id).all(), "Match keys"
    )
    w = route(work, root, v.reset_index(drop=True), {}, "TX")
    u = route(work, root, u.loc[v.index].reset_index(drop=True), {}, "TX")
    require(w.key.equals(u.key), "pair order")
    for k, d in [("ways", w), (name, u)]:
        d.to_parquet(root / (k + ".parquet"), compression="zstd", index=False)
    both = w.status.eq(0) & u.status.eq(0)
    out = dict(
        recovered=len(q),
        sites=len(w),
        common=int(both.sum()),
        only_centroid=int((~both & u.status.eq(0)).sum()),
        only_way=int((~both & w.status.eq(0)).sum()),
    )
    for c in ["clinic", "accredited"]:
        out[c + "_changed"] = int((both & w[c + "_id"].ne(u[c + "_id"])).sum())
        for k in ["seconds", "meters"]:
            d = c + "_" + k
            err = (w.loc[both, d].astype(float) - u.loc[both, d].astype(float)).abs()
            out[d] = [float(err.mean()), *err.quantile([0.5, 0.95, 0.99]).tolist()]
    (
        dest / ("tarrant_pairs.json" if name == "control" else "alpha_pairs.json")
    ).write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    trial(*map(Path, sys.argv[1:]))
