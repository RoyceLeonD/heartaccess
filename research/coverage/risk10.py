"""Paired loss and road-gap calibration on untouched county groups."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from interval05 import load, medoid
from local06 import local_scale
from model02 import errors
from model07 import ci
from validate import DRIVES, MILES


def choose(t, speed):
    costs = []
    for _, f in t.groupby("block_id"):
        a = f[DRIVES[:2] + MILES].to_numpy(dtype=float)
        diff = np.abs(a[:, None] - a[None, :])
        worst = np.maximum(
            diff[:, :, :2].max(axis=2), diff[:, :, 2:].max(axis=2) / speed
        )
        costs.append(
            f.assign(
                cost=worst.sum(axis=1).round(6), tie=diff[:, :, :2].sum(axis=(1, 2))
            )
        )
    return (
        pd.concat(costs)
        .sort_values(["cost", "tie", "way"])
        .drop_duplicates("block_id")
        .set_index("block_id")
    )


def point(p, n, speed):
    d = pd.read_parquet(p / f"{n}_points.parquet")
    t, y, _ = load(p, n)
    f = t[t.block_id.isin(d.index)]
    r = y[y.route_status.eq("both") & y.block_id.isin(d.index)]
    m = medoid(f)
    a = choose(f, speed)
    v = errors(a, r)
    require(
        v.index.equals(d.index) and errors(m, r).equals(d.medoid), "Different support"
    )
    d["change", "way"] = a.way.ne(m.way)
    d = pd.concat([d, pd.concat({"worst": v}, axis=1)], axis=1)
    d = pd.concat([d, pd.concat({"gate": gate(d.census, d.balanced)}, axis=1)], axis=1)
    d.to_parquet(p / f"{n}_choice.parquet", compression="zstd")
    return d


def gate(c, b):
    require(c.index.equals(b.index), "Mismatched block")
    return c.where(c.gap_m.le(50), b, axis=0)


def compare(d):
    sel = d.worst
    out = dict(
        blocks=len(d),
        changed=int(d.change.way.sum()),
        tracts=d.index.str[:11].nunique(),
        methods={},
    )
    for k in ["census", "geographic", "medoid", "balanced", "joint", "worst", "gate"]:
        z = d[k]
        out["methods"][k] = dict(
            means=z.mean().round(6).to_dict(),
            worst_minus={c: ci(sel[c] - z[c]) for c in z},
            gate_minus={c: ci(d.gate[c] - z[c]) for c in z},
            medoid_minus={c: ci(d.medoid[c] - z[c]) for c in z},
        )
    return out


def calibration(a, b):
    require(
        set(a.index.str[:5]).isdisjoint(b.index.str[:5])
        and a.index.is_unique
        and b.index.is_unique,
        "County leakage",
    )
    factors = {}
    b = b.copy()
    for tag, x in [
        ("pooled", a),
        ("near", a[a.gap_m.le(50)]),
        ("far", a[a.gap_m.gt(50)]),
    ]:
        factors[tag] = dict(n=len(x), scale=local_scale(x.range_resid, x.spatial))
    b["uniform"] = np.ceil(b.spatial.clip(lower=1) * factors["pooled"]["scale"])
    b["road"] = np.ceil(
        b.spatial.clip(lower=1)
        * np.where(b.gap_m.le(50), factors["near"]["scale"], factors["far"]["scale"])
    )
    for k in ["uniform", "road"]:
        b[k + "_hit"] = 100.0 * b.range_resid.le(b[k])
        b[k + "_width"] = b.span_s + 2 * b[k]
    return b, factors


def coverage(t):
    out = dict(n=len(t), tracts=t.index.str[:11].nunique(), methods={})
    for k in ["census", "prior", "stratified", "spatial", "uniform", "road"]:
        out["methods"][k] = {}
        for j in ["hit", "width"]:
            v = t[k + "_" + j]
            out["methods"][k][j] = ci(v)
            out["methods"][k]["road_minus_" + j] = ci(t["road_" + j] - v)
    return out


def group(d, mask, fn):
    return {
        k: fn(x)
        for k, x in [("all", d), ("near", d[mask]), ("far", d[~mask])]
        if len(x)
    }


def run(folder, dest, speed, names):
    root = folder / "p10"
    q = {n: point(root, n, speed) for n in names}
    d = pd.concat(q.values())
    z = dict(
        speed=speed,
        point=group(d, d.census.gap_m.le(50), compare),
        by_county={n: compare(v) for n, v in q.items()},
    )
    for mode in ["all", "single"]:
        a = pd.concat(
            [
                pd.read_parquet(f)
                for f in sorted((folder / "p9").glob("*_" + mode + ".parquet"))
            ]
        )
        b = pd.concat([pd.read_parquet(root / f"{n}_{mode}.parquet") for n in names])
        t, f = calibration(a, b)
        t.to_parquet(root / f"{names[0]}_transfer_{mode}.parquet", compression="zstd")
        z[mode] = dict(
            fit=f,
            tests=group(t, t.gap_m.le(50), coverage),
            county={k: coverage(v) for k, v in t.groupby(t.index.str[:5])},
        )
    (dest / f"transfer_{names[0]}.json").write_text(
        json.dumps(z, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
