"""Test whether a local tract split repairs transferred uncertainty at lower width."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from local06 import calibration, local_scale
from model07 import ci

METHODS = ["census", "prior", "stratified", "risk", "size", "spatial"]


def split(x):
    mask = x.index.str[:11].map(calibration)
    c = x[mask]
    t = x[~mask].copy()
    require(set(t.index.str[:11]).isdisjoint(c.index.str[:11]), "Tract overlap")
    return c, t


def stats(t):
    out = dict(blocks=len(t), tracts=t.index.str[:11].nunique(), methods={})
    for k in METHODS:
        v = {}
        for h in ["hit", "width"]:
            v[h] = ci(t[k + "_test_" + h])
            v["spatial_minus_" + h] = ci(t["spatial_test_" + h] - t[k + "_test_" + h])
            v["original_" + h] = ci(t[k + "_" + h])
        v["change"] = ci(t[k + "_test_hit"] - t[k + "_hit"])
        for tag, m in [
            ("mid", t.units.between(50, 199)),
            ("far", t.gap_m.gt(50)),
            ("discordant", t.distinct_pairs.gt(1)),
        ]:
            if m.any():
                v[tag] = [int(m.sum()), *ci(t.loc[m, k + "_test_hit"])]
        out["methods"][k] = v
    return out


def run(root, dest, names):
    out = {}
    for mode in ["all", "single"]:
        results = []
        regions = {}
        for name in names:
            x = pd.read_parquet(root / f"{name}_{mode}.parquet")
            c, t = split(x)
            info = dict(
                n_cal=len(c), n_test=len(t), cal_tracts=c.index.str[:11].nunique()
            )
            regions[name] = info
            if (
                len(c) < 40
                or len(t) < 40
                or info["cal_tracts"] < 5
                or t.index.str[:11].nunique() < 5
            ):
                info["flag"] = "insufficient"
                continue
            info["q"] = {}
            for k in METHODS:
                y = "census_resid" if k == "census" else "range_resid"
                q = local_scale(c[y], c[k])
                margin = np.ceil(t[k].clip(lower=1) * q)
                info["q"][k] = q
                t[k + "_test_hit"] = 100.0 * t[y].le(margin)
                t[k + "_test_width"] = 2 * margin + (0 if k == "census" else t.span_s)
            info.update(stats(t))
            t.to_parquet(root / f"{name}_{mode}_local.parquet", compression="zstd")
            results.append(t)
        out[mode] = dict(
            regions=regions, pooled=stats(pd.concat(results, verify_integrity=True))
        )
    (dest / "local.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]), sys.argv[3:])
