"""Tract-disjoint per-band recalibration. Pinal reserved after two failures in midsize blocks."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from local06 import calibration, local_scale
from model07 import ci
from transfer05 import bands


def fit(a, key):
    z = "census_resid" if key == "census" else "range_resid"
    global_q = local_scale(a[z], a[key])
    return global_q, {
        k: local_scale(t[z], t[key]) if len(t) >= 40 else global_q
        for k, t in bands(a).items()
    }


def score(a):
    train = a.index.str[:11].map(calibration)
    c, t = a[train], a[~train]
    require(set(c.index.str[:11]).isdisjoint(t.index.str[:11]), "Overlap")
    out = {}
    pred = pd.DataFrame(index=t.index)
    for key in ["census", "prior", "stratified", "risk"]:
        q, qs = fit(c, key)
        z = "census_resid" if key == "census" else "range_resid"
        r = {}
        for band, part in bands(t).items():
            pred.loc[part.index, key] = np.ceil(qs[band] * part[key].clip(lower=1))
        pooled = np.ceil(q * t[key].clip(lower=1))
        width = 2 * pred[key] + (0 if key == "census" else t.span_s)
        hit = 100.0 * t[z].le(pred[key])
        before = 100.0 * t[z].le(pooled)
        require(pred[key].notna().all(), "Incomplete")
        for band, part in {**bands(t), "all": t}.items():
            if part.empty:
                continue
            i = part.index
            r[band] = {
                "train": len(c) if band == "all" else len(bands(c)[band]),
                "test": len(i),
                "tracts": i.str[:11].nunique(),
                "original_hit": round(before.loc[i].mean(), 4),
                "hit": ci(hit.loc[i]),
                "width_s": ci(width.loc[i]),
                "delta_pp": ci((hit - before).loc[i]),
                "delta_width_s": ci(2 * (pred[key] - pooled).loc[i]),
            }
        out[key] = r
    return out, pred


def run(root, dest, *names):
    res = {}
    for n in names:
        res[n] = {}
        for mode in ["all", "single"]:
            a = pd.read_parquet(root / f"{n}_{mode}.parquet")
            r, y = score(a)
            res[n][mode] = r
            y.to_parquet(root / f"{n}_{mode}_local.parquet", compression="zstd")
    (dest / "bands.json").write_text(json.dumps(res, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
