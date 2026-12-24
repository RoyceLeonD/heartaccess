"""Frozen before scoring Butler, Cobb and Bexar. Scale unit-band margins by land per unit."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyogrio
from blocks import SOURCES, digest, require
from model02 import interval
from transfer05 import bands
from transfer06 import TEST, cohort

FRESH = ("butler", "cobb", "bexar")


def size_factor(land, units):
    require(
        land.notna().all() and land.ge(0).all() and units.gt(0).all(), "Land or housing"
    )
    return (land / units / 1000).pow(0.25).clip(0.5, 3.0)


def calibrate(tables):
    import math

    def quantile(x):
        k = math.ceil(0.9 * (len(x) + 1))
        require(k <= len(x), "Small calibration group")
        return float(np.sort(x.range_resid / x.factor)[k - 1])

    return {
        band: max(quantile(bands(t)[band]) for t in tables) for band in bands(tables[0])
    }


def evaluate(t, params):
    out = pd.DataFrame(index=t.index)
    for label, q in bands(t).items():
        out.loc[q.index, "margin"] = np.ceil(q.factor * params[label])
    out["hit"] = 100.0 * t.range_resid.le(out.margin)
    out["width"] = t.span_s + 2 * out.margin
    for k in ["hit", "width"]:
        for ref in ["prior", "stratified", "census"]:
            out[k + "_vs_" + ref] = out[k] - t[ref + "_" + k]
    require(not out.isna().any().any(), "Incomplete")
    report = {}
    for label, ix in {
        "all": t,
        **bands(t),
        "large_lots_proxy": t[t.factor.gt(1)],
    }.items():
        if ix.empty:
            continue
        a = out.loc[ix.index]
        r = {
            "blocks": len(a),
            "tracts": a.index.str[:11].nunique(),
            "mean": a.mean().round(4).to_dict(),
            "ci95": {
                c: interval(a[c], 11)["ci95_s"]
                for c in [
                    "hit",
                    "hit_vs_prior",
                    "width_vs_prior",
                    "hit_vs_stratified",
                    "width_vs_stratified",
                ]
            },
        }
        report[label] = r
    return report, out


def run(previous, root, work, bounds, dest):
    hashes = pd.read_csv(SOURCES).set_index("state").sha256

    def areas(state):
        p = bounds / (state + ".zip")
        require(digest(p) == hashes[state], "Wrong geography")
        df = pyogrio.read_dataframe(
            p, columns=["GEOID20", "ALAND20"], read_geometry=False
        )
        require(df.GEOID20.is_unique, "Repeated block")
        return df.set_index("GEOID20").ALAND20

    def attach(a, land):
        a["factor"] = size_factor(land.reindex(a.index), a.units)
        return a

    land = areas("CA")
    base = pd.read_parquet(work / "block/results/CA.parquet").set_index("block_id")
    ca = [cohort(previous, n, base) for n in ["sb", "alameda"]]
    report = {
        "calibration": {
            mode: calibrate([attach(x[mode][0], land) for x in ca])
            for mode in ["all", "single"]
        }
    }
    for name in FRESH:
        land = areas(TEST[name])
        report[name] = {}
        for mode, params in report["calibration"].items():
            d = attach(pd.read_parquet(root / f"{name}_{mode}.parquet"), land)
            require(not d.index.str.startswith("06").any(), "Calibration overlap")
            r, out = evaluate(d, params)
            d[["factor"]].join(out).to_parquet(
                root / f"{name}_{mode}_area.parquet", compression="zstd"
            )
            report[name][mode] = r
            print(name, mode, r["all"]["mean"], flush=True)
    (dest / "area.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
