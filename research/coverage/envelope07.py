"""Fresh geography after Pinal. Can conservative pooled and split margins protect sparse counties?"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from model07 import ci


def test(x):
    m = np.maximum(x.prior, x.stratified)
    hit = 100.0 * x.range_resid.le(m)
    width = x.span_s + 2 * m
    out = {}
    for k, a in [
        ("all", x),
        ("mid", x[x.units.between(50, 199)]),
        ("dense", x[x.dense]),
        ("sparse", x[~x.dense]),
    ]:
        if a.empty:
            continue
        i = a.index
        out[k] = {
            "n": len(i),
            "tracts": i.str[:11].nunique(),
            "pct": ci(hit.loc[i]),
            "width": ci(width.loc[i]),
        }
        for ref in ["stratified", "prior", "census"]:
            out[k][ref] = {
                "delta_pp": ci(hit.loc[i] - a[ref + "_hit"]),
                "delta_s": ci(width.loc[i] - a[ref + "_width"]),
            }
    return out


def run(root, dest):
    report = {
        name: {
            mode: test(pd.read_parquet(root / f"{name}_{mode}.parquet"))
            for mode in ["all", "single"]
        }
        for name in ["stclair", "richmond"]
    }
    (dest / "envelope.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
