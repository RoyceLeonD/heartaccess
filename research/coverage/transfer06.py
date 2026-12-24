"""Out-of-state test of density strata for simultaneous two-route time ranges."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from interval05 import load, radius, scores
from model02 import interval
from transfer05 import bands

TEST = {
    "dupage": "IL",
    "chester": "PA",
    "pima": "AZ",
    "berks": "PA",
    "cobb": "GA",
    "bexar": "TX",
    "butler": "PA",
}


def sample(refs):
    x = refs.copy()
    x["order"] = [hashlib.sha256(f"ha06/{v}".encode()).digest() for v in x.feature_id]
    return x.sort_values("order").drop_duplicates("block_id")


def cohort(folder, name, base):
    t, refs, _ = load(folder, name)
    n = t.groupby("block_id").size()
    refs = refs[refs.block_id.isin(n.index)]
    parts = {}
    for k, r in [("all", refs), ("single", sample(refs))]:
        a = scores(t, r, base)
        a["ways"] = n
        a["dense"] = a.ways * 2 >= a.units
        parts[k] = (a, r.route_status.value_counts().to_dict())
    return parts


def train(tables):
    gs = [bands(a) for a in tables]
    r = {}
    for band in gs[0]:
        groups = [g[band] for g in gs]
        p = {
            k: max(radius(x[k + "_resid"]) for x in groups) for k in ["range", "census"]
        }
        for label, flag in [("low", False), ("high", True)]:
            pools = [v[v.dense.eq(flag)] for v in groups]
            p[label] = (
                max(radius(x.range_resid) for x in pools)
                if min(map(len, pools)) >= 40
                else p["range"]
            )
            p[label + "_n"] = list(map(len, pools))
        r[band] = p
    return r


def evaluate(a, cal):
    result = {}
    out = pd.DataFrame(index=a.index)
    for band, x in bands(a).items():
        p = cal[band]
        out.loc[x.index, "prior"] = p["range"]
        out.loc[x.index, "stratified"] = np.where(x.dense, p["high"], p["low"])
        out.loc[x.index, "census"] = p["census"]
    for key in ["census", "prior", "stratified"]:
        margin = out[key]
        resid = a.census_resid if key == "census" else a.range_resid
        span = 0 if key == "census" else a.span_s
        width = 2 * margin + span
        hit = resid.le(margin) * 100.0
        out[key + "_hit"] = hit
        out[key + "_width"] = width
        # Retrospective diagnostic only. Never use test residuals to form predictions.
        ratio = resid / margin.clip(lower=1)
        factor = np.quantile(ratio, 0.9, method="higher")
        result[key] = {
            "joint_pct": round(hit.mean(), 4),
            "ci95": interval(hit, 11)["ci95_s"],
            "width_s": round(width.mean(), 4),
            "diagnostic_width90_s": round(
                (2 * factor * margin.clip(lower=1) + span).mean(), 4
            ),
            "diagnostic_hit_pct": round(100 * ratio.le(factor).mean(), 4),
        }
    for k in ["width", "hit"]:
        delta = out["stratified_" + k] - out["prior_" + k]
        result[k + "_change"] = {
            "mean": round(delta.mean(), 5),
            "ci95": interval(delta, 11)["ci95_s"],
        }
    result["by_band"] = {}
    for label, q in {**bands(a), "discordant": a[a.distinct_pairs.gt(1)]}.items():
        if len(q):
            result["by_band"][label] = {
                "blocks": len(q),
                "tracts": q.index.str[:11].nunique(),
                "miss_set_pct": round(100 * q.miss_set.mean(), 4),
                "miss_census_pct": round(100 * q.miss_census.mean(), 4),
                **out.loc[q.index]
                .filter(regex="_hit$|_width$")
                .mean()
                .round(4)
                .to_dict(),
            }
    require(not out.isna().any().any(), "Incomplete reporting")
    return result, out


def run(prev, root, work, dest):
    def base(state):
        return pd.read_parquet(work / f"block/results/{state}.parquet").set_index(
            "block_id"
        )

    ca = base("CA")
    sets = [cohort(prev, n, ca) for n in ["sb", "alameda"]]
    cal = {mode: train([s[mode][0] for s in sets]) for mode in ["all", "single"]}
    print(cal, flush=True)
    report = {"calibration": cal}
    for name, st in TEST.items():
        report[name] = {}
        for mode, (a, status) in cohort(root, name, base(st)).items():
            require(not a.index.str.startswith("06").any(), "Leaked calibration")
            r, out = evaluate(a, cal[mode])
            r.update(blocks=len(a), tracts=a.index.str[:11].nunique(), status=status)
            report[name][mode] = r
            a.join(out).to_parquet(root / f"{name}_{mode}.parquet", compression="zstd")
            print(name, mode, len(a), r["prior"], r["stratified"], flush=True)
    (dest / "transfer.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
