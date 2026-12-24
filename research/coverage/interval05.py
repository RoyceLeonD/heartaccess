"""Calibrate joint time ranges on Los Angeles only. Evaluate two untouched counties."""

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from destination04 import contrast, eligibility
from geography import spatial
from model02 import errors, interval
from oakland03 import tie_break
from validate import DEST, DRIVES, MILES, select


def abs_total(x):
    # Cost of selecting each value against every observation in its block.
    z = x.sort_values(["block_id", "v"])
    g = z.groupby("block_id").v
    return (
        z.v * (2 * (g.cumcount() + 1) - g.transform("size"))
        + g.transform("sum")
        - 2 * g.cumsum()
    )


def medoid(f):
    t = f.copy()
    t["extra_seconds"] = t.accredited_seconds - t.clinic_seconds
    for k, cols in [("time", DRIVES), ("distance", MILES)]:
        t[k] = sum(
            abs_total(t[["block_id", col]].rename(columns={col: "v"})) for col in cols
        )
    return (
        t.sort_values(["time", "distance", "way"])
        .drop_duplicates("block_id")
        .set_index("block_id")
    )


def radius(score):
    # One worst joint residual per calibration block, rounded outward to whole seconds.
    n = len(score)
    k = math.ceil(0.90 * (n + 1))
    require(k <= n, "Too few calibration blocks")
    return int(np.ceil(np.sort(score)[k - 1]))


def scores(t, refs, base):
    cols = DRIVES[:2]
    g = t.groupby("block_id")
    low = g[cols].min()
    high = g[cols].max()
    r = refs[refs.block_id.isin(low.index) & refs.route_status.eq("both")].copy()
    ids = r.block_id
    y = r[["clinic", "accredited"]].to_numpy(dtype=float) * 60
    r["range_resid"] = np.maximum(
        0, np.maximum(low.loc[ids].to_numpy() - y, y - high.loc[ids].to_numpy())
    ).max(axis=1)
    r["census_resid"] = np.abs(y - base.loc[ids, cols].to_numpy(dtype=float)).max(
        axis=1
    )
    keys = ["block_id"] + DEST
    r["miss_set"] = ~pd.MultiIndex.from_frame(r[keys]).isin(
        pd.MultiIndex.from_frame(t[keys])
    )
    r["miss_census"] = (r[DEST].to_numpy() != base.loc[ids, DEST].to_numpy()).any(
        axis=1
    )
    by = r.groupby("block_id")
    a = by[["range_resid", "census_resid"]].max()
    a["miss_set"] = by.miss_set.mean()
    a["miss_census"] = by.miss_census.mean()
    a["distinct_pairs"] = t.drop_duplicates(keys).groupby("block_id").size()
    a["units"] = g.housing_units.first()
    a["span_s"] = (high - low).mean(axis=1)
    a["controls"] = by.size()
    return a


def summary(a, rad):
    if a.empty:
        return {"blocks": 0}
    hit = a.range_resid.le(rad["range"]).astype(float)
    return {
        "blocks": len(a),
        "tracts": a.index.str[:11].nunique(),
        "controls": int(a.controls.sum()),
        "raw_joint_pct": round(100 * a.range_resid.eq(0).mean(), 4),
        "adjusted_joint_pct": round(100 * hit.mean(), 4),
        "ci95_pct": interval(hit * 100, 11)["ci95_s"],
        "census_joint_pct": round(100 * a.census_resid.le(rad["census"]).mean(), 4),
        "mean_width_s": round(a.span_s.mean() + 2 * rad["range"], 3),
        "census_width_s": 2 * rad["census"],
        "mean_pairs": round(a.distinct_pairs.mean(), 4),
        "miss_pair_pct": round(100 * a.miss_set.mean(), 4),
        "census_miss_pct": round(100 * a.miss_census.mean(), 4),
    }


def load(folder, name):
    x = pd.read_parquet(folder / (name + "_train.parquet"))
    refs = pd.read_parquet(folder / (name + "_controls.parquet"))
    m = json.loads((folder / (name + ".json")).read_text())
    require(
        x.way.is_unique
        and refs.feature_id.is_unique
        and len(x) == m["training_origins"]
        and len(refs) == m["controls"],
        "Support",
    )
    g = x.groupby("block_id").status
    t = x[g.transform("max").eq(0) & g.transform("size").ge(3)].copy()
    for k in DEST + MILES + DRIVES[:2]:
        t[k] = t[k].astype("int64")
    return t, refs, m


def calibrate(folder, base):
    t, refs, _ = load(folder, "la")
    a = scores(t, refs, base)
    return {k: radius(a[k + "_resid"]) for k in ["range", "census"]} | {
        "blocks": len(a)
    }


def run(prev, root, work, dest):
    base = pd.read_parquet(work / "block/results/CA.parquet").set_index("block_id")
    rad = calibrate(prev, base)
    print(rad, flush=True)
    for name in ["sb", "alameda", "sac"]:
        t, refs, m = load(root, name)
        a = scores(t, refs, base)
        require(not a.index.str.startswith("06037").any(), "Calibration overlap")
        a.to_parquet(root / (name + "_bands.parquet"), compression="zstd")
        z = refs[refs.block_id.isin(t.block_id)]
        m.update(
            complete_three=t.block_id.nunique(),
            reference_status=z.route_status.value_counts().to_dict(),
        )
        out = {
            "sample": m,
            "calibration": rad,
            "bands": {
                k: summary(v, rad)
                for k, v in [
                    ("all", a),
                    ("discordant", a[a.distinct_pairs.gt(1)]),
                    ("under50", a[a.units.lt(50)]),
                    ("50to199", a[a.units.between(50, 199)]),
                    ("200plus", a[a.units.ge(200)]),
                ]
            },
        }
        q = eligibility(t)
        idx = q[q.size_ok & q.spread_ok & q.unanimous].index
        f = t[t.block_id.isin(idx)]
        central, _ = select(f)
        methods = {
            "census": base.loc[idx],
            "geographic": spatial(f, idx),
            "central": central,
            "distance_tie": tie_break(f, central),
            "medoid": medoid(f),
        }
        require(
            all(
                set(v.index) == set(idx) and v.index.is_unique for v in methods.values()
            ),
            "Different cohorts",
        )
        controls = refs[refs.block_id.isin(idx)]
        test = controls[controls.route_status.eq("both")]
        e = {k: errors(v, test) for k, v in methods.items()}
        common = e["medoid"].index
        pd.concat(e, axis=1).to_parquet(
            root / (name + "_errors.parquet"), compression="zstd"
        )
        diff = (
            (e["medoid"].accredited_s - e["census"].accredited_s)
            .groupby(common.str[:11])
            .mean()
        )
        out["point"] = {
            "eligible": len(idx),
            "checked": len(common),
            "controls": controls.route_status.value_counts().to_dict(),
            "changed_vs_tie": int(
                methods["medoid"]
                .loc[common]
                .way.ne(methods["distance_tie"].loc[common].way)
                .sum()
            ),
            "tracts": len(diff),
            "better": int(diff.lt(0).sum()),
            "worse": int(diff.gt(0).sum()),
            "metrics": {k: v.mean().round(6).to_dict() for k, v in e.items()},
            "medoid_minus": {
                k: contrast(e["medoid"], v) for k, v in e.items() if k != "medoid"
            },
        }
        print(name, out["bands"], len(idx), len(common), flush=True)
        (dest / (name + ".json")).write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
