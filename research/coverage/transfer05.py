"""Freeze worst-county residual margins before testing Sacramento."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import require
from interval05 import radius, summary
from model02 import interval


def bands(a):
    return {
        "under50": a[a.units.lt(50)],
        "50to199": a[a.units.between(50, 199)],
        "200plus": a[a.units.ge(200)],
    }


def train(tables):
    groups = [bands(a) for a in tables]
    return {
        band: {
            k: max(radius(g[band][k + "_resid"]) for g in groups)
            for k in ["range", "census"]
        }
        for band in groups[0]
    }


def run(root, dest):
    training = [
        pd.read_parquet(root / (n + "_bands.parquet")) for n in ["sb", "alameda"]
    ]
    rad = train(training)
    a = pd.read_parquet(root / "sac_bands.parquet")
    require(
        a.index.str.startswith("06067").all()
        and all(not g.index.str.startswith("06067").any() for g in training),
        "Overlap",
    )
    report = {"margins": rad, "by_units": {}}
    parts = []
    for k, v in bands(a).items():
        r = rad[k]
        report["by_units"][k] = summary(v, r)
        x = pd.DataFrame(index=v.index)
        for key in ["range", "census"]:
            x[key + "_hit_pct"] = 100.0 * v[key + "_resid"].le(r[key])
            x[key + "_width_s"] = 2 * r[key] + (v.span_s if key == "range" else 0)
        x["width_change_s"] = x.range_width_s - x.census_width_s
        x["coverage_change_pp"] = x.range_hit_pct - x.census_hit_pct
        parts.append(x)
    t = pd.concat(parts).sort_index()
    require(len(t) == len(a) and t.index.is_unique, "Bands")
    t.to_parquet(root / "sac_transfer.parquet", index=True)
    report["overall"] = {
        k: {"mean": round(float(t[k].mean()), 4), "ci95": interval(t[k], 11)["ci95_s"]}
        for k in t
    }
    (dest / "transfer.json").write_text(json.dumps(report, indent=2) + "\n")
    print(rad, report["overall"])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
