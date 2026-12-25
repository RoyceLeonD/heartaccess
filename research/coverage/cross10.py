"""Reverse the location test. Predict routes on separate lots from mapped ways only."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import holdout10
import numpy as np
import pandas as pd
import risk10
from blocks import require
from interval05 import radius
from macomb03 import XY
from model07 import ci
from scipy.spatial import cKDTree

TEST = {"bend_other": "TX", "erie_other": "PA"}


def score(a):
    return a[["clinic_s", "accredited_s"]].max(axis=1).round(7)


def bands(cal, t):
    require(set(cal.index.str[:5]).isdisjoint(t.index.str[:5]), "Repeated county")
    a = cal.census.gap_m.le(50)
    b = t.census.gap_m.le(50)
    data = {}
    for name in ["census", "geographic", "medoid", "same_lot"]:
        x = score(cal[name])
        y = score(t[name])
        q, n, f = radius(x), radius(x[a]), radius(x[~a])
        r = pd.Series(np.where(b, n, f), index=y.index)
        data[name] = dict(
            pooled_near_far=[q, n, f],
            blocks=len(t),
            tracts=t.index.str[:11].nunique(),
            tests={},
        )
        for k, v in [("all", y), ("near", y[b]), ("far", y[~b])]:
            w = r.loc[v.index]
            p = v.le(q) * 100.0
            z = v.le(w) * 100.0
            data[name]["tests"][k] = dict(
                n=len(v),
                pooled=ci(p),
                split=ci(z),
                hit_change=ci(z - p),
                width_change=ci(2.0 * (w - q)),
                over_min=int(v.gt(60).sum()),
                p95=float(v.quantile(0.95)),
            )
    return data


def prepare(root, sub, work, state, n, name):
    base = pd.read_parquet(work / f"block/results/{state}.parquet").set_index(
        "block_id"
    )
    t = pd.read_parquet(sub / "ways.parquet")
    a = pd.read_parquet(sub / (name + ".parquet"))
    require(a.key.is_unique and t.key.is_unique and t.key.isin(a.key).all(), "Unlinked")
    both = base.route_status.eq("both")
    z = dict(by_status={}, parcel_count=len(a))
    for k, d in a.groupby(a.block_id.map(base.route_status)):
        g = d.groupby("block_id").status
        z["by_status"][k] = dict(
            blocks=d.block_id.nunique(),
            outcomes=d.status.value_counts().to_dict(),
            all_paired=int(g.max().eq(0).sum()),
            mixed=int((g.min().eq(0) & g.max().gt(0)).sum()),
            none=int(g.min().gt(0).sum()),
        )
    a = a[a.block_id.map(both) & ~a.key.isin(t.key)].copy()
    t = t[t.block_id.map(both)].copy()
    gap, _ = cKDTree(t[XY]).query(a[XY])
    sep = np.linalg.norm(
        a[XY].to_numpy(float) - base.loc[a.block_id, XY].to_numpy(), axis=1
    )
    a = a[(gap > 63) & (sep > 63)].reset_index(drop=True)
    require(not a.key.isin(t.key).any(), "Reused lot")
    a["route_status"] = a.status.map(
        {0: "both", 2: "no_road_300m", 8: "clinic_only", 12: "no_path"}
    )
    a["feature_id"] = a.key
    for col in ["clinic", "accredited"]:
        a[col] = a[col + "_seconds"].astype(float) / 60
        a[col + "_miles"] = a[col + "_meters"].astype(float) / 1609.344
    a["extra"] = a.accredited - a.clinic
    z.update(
        training_origins=len(t),
        training_blocks=t.block_id.nunique(),
        training_status=t.status.value_counts().to_dict(),
        controls=len(a),
    )
    t.to_parquet(root / f"{n}_train.parquet", index=False, compression="zstd")
    a.to_parquet(root / f"{n}_controls.parquet", index=False, compression="zstd")
    (root / f"{n}.json").write_text(json.dumps(z, indent=2) + "\n")


def run(folder, work, dest):
    root = folder / "p10"
    c = pd.read_parquet(folder / "p9/lot_errors.parquet")
    z = {}
    for n, s in TEST.items():
        sub, name = (root, "fortbend") if s == "TX" else (root / "pa", "erie")
        z[name] = bands(c, pd.read_parquet(sub / "lot_errors.parquet"))
        prepare(root, sub, work, s, n, name)
    (dest / "lot_transfer.json").write_text(
        json.dumps(z, indent=2, allow_nan=False) + "\n"
    )
    with patch.object(holdout10, "TEST", TEST):
        holdout10.run(folder, work, None, dest, "baseline", list(TEST))
    risk10.run(folder, dest, 15, list(TEST))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
