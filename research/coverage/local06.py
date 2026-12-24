"""Test tract-disjoint local calibration after Pennsylvania undercoverage. Berks is confirmatory."""

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from model02 import interval
from transfer06 import TEST


def calibration(tract):
    return hashlib.sha256(("ha-local-v1/" + tract).encode()).digest()[0] < 128


def local_scale(residual, margin):
    ratios = np.sort(residual / margin.clip(lower=1))
    k = math.ceil(0.9 * (len(ratios) + 1))
    require(0 < k <= len(ratios), "Insufficient calibration")
    return float(ratios[k - 1])


def run(root, dest):
    report = {}
    for name in TEST:
        report[name] = {}
        for mode in ["all", "single"]:
            data = pd.read_parquet(root / f"{name}_{mode}.parquet")
            hold = data.index.str[:11].map(calibration)
            c = data[hold]
            t = data[~hold]
            require(set(c.index.str[:11]).isdisjoint(t.index.str[:11]), "Tract leakage")
            r = {
                "calibration": len(c),
                "heldout": len(t),
                "tracts": t.index.str[:11].nunique(),
            }
            for key in ["census", "prior", "stratified"]:
                target = "census_resid" if key == "census" else "range_resid"
                factor = local_scale(c[target], c[key])
                margin = np.ceil(factor * t[key].clip(lower=1))
                hit = 100.0 * t[target].le(margin)
                delta = hit - t[key + "_hit"]
                mid = t.units.between(50, 199)
                r[key] = {
                    "scale": round(factor, 6),
                    "original_pct": round(t[key + "_hit"].mean(), 4),
                    "pct": round(hit.mean(), 4),
                    "ci95_pct": interval(hit, 11)["ci95_s"],
                    "delta_ci95_pp": interval(delta, 11)["ci95_s"],
                    "original_width_s": round(t[key + "_width"].mean(), 4),
                    "width_s": round(
                        (t[key + "_width"] + 2 * (margin - t[key])).mean(), 4
                    ),
                    "mid_n": int(mid.sum()),
                    "mid_pct": round(hit[mid].mean(), 4) if mid.any() else None,
                }
            report[name][mode] = r
            print(name, mode, r["heldout"], r["stratified"], flush=True)
    (dest / "local.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
