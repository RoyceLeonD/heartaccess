"""Macomb holdout. Freeze the 30-second threshold from the pass 02 ledger."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import require
from model02 import choices, evaluate, interval
from validate import split


def switch(central, other, spread):
    """Use central only above a 30s accredited range in the training sample."""
    select = spread.loc[central.index].gt(30)
    require(
        select.notna().all() and set(other.index) == set(central.index),
        "Unmatched alternatives",
    )
    return pd.concat([central.loc[select], other.loc[select.index[~select]]]).loc[
        central.index
    ]


def by_band(e, band):
    result = {}
    for k in sorted(band.unique()):
        ix = band.index[band.eq(k)]
        result[str(k)] = {
            "blocks": len(ix),
            "mae_s": {
                key: round(float(v.loc[ix].accredited_s.mean()), 4)
                for key, v in e.items()
            },
            "central_vs_census": interval(
                (e["central"].accredited_s - e["census"].accredited_s).loc[ix], 11
            ),
        }
    return result


def run(cache, work, previous, dest):
    s = pd.read_parquet(cache / "macomb.parquet")
    old = pd.read_parquet(previous / "MI.residential.parquet")
    seen = s.block_id.isin(old.block_id)
    report = {
        "excluded_prior_blocks": s.loc[seen, "block_id"].nunique(),
        "excluded_prior_points": int(seen.sum()),
    }
    s = s.loc[~seen].copy()
    require(
        s.way.is_unique and s.TAX_ID.is_unique and not s.way.isin(old.way).any(),
        "Overlap",
    )
    train, ref = split(s)
    require(not train.way.isin(ref.way).any(), "Target leakage")
    # No partial groups or missing seconds enter selection.
    complete = train.groupby("block_id").status.transform("max").eq(0)
    report.update(
        fresh_blocks=s.block_id.nunique(),
        four_plus=len(ref),
        failed_training_blocks=train.loc[~complete, "block_id"].nunique(),
        all_withheld_status=ref.status.value_counts().to_dict(),
    )
    train = train[complete].copy()
    for k in ["clinic", "accredited"]:
        for suf in ["_seconds", "_meters", "_id"]:
            train[k + suf] = train[k + suf].astype("int64")
    m = choices(train)
    m = {k: m[k] for k in ["geographic", "central"]}
    ids = m["central"].index
    ref = ref.loc[ids]
    census = (
        pd.read_parquet(work / "block/results/MI.parquet")
        .set_index("block_id")
        .loc[ids]
    )
    same = (ref.lon_e6 == census.lon_e6) & (ref.lat_e6 == census.lat_e6)
    use = ref.status.eq(0) & census.route_status.eq("both") & ~same
    report.update(
        eligible=len(ref),
        baseline=census.route_status.value_counts().to_dict(),
        heldout=ref.status.value_counts().to_dict(),
        overlap=int(same.sum()),
        common=int(use.sum()),
    )
    m["census"] = census
    g = train.groupby("block_id").accredited_seconds
    spread = (g.max() - g.min()).loc[ids]
    for method in ["geographic", "census"]:
        m[method + "_below"] = switch(m["central"], m[method], spread)
    t = ref.loc[use].reset_index()
    for k in ["clinic", "accredited"]:
        t[k] = t[k + "_seconds"].astype(float) / 60
        t[k + "_miles"] = t[k + "_meters"].astype(float) / 1609.344
    t["extra"] = t.accredited - t.clinic
    result, e = evaluate(m, t, 11, dest, "macomb")
    region = pd.read_csv(dest / "macomb_regions.csv")
    report["tracts"] = len(region)
    report["tracts_better"] = int((region.central < region.census).sum())
    report["tracts_worse"] = int((region.central > region.census).sum())
    report["metrics"] = result
    report["spread"] = by_band(
        e, spread[use].gt(30).map({True: "above30", False: "through30"})
    )
    report["census_gap"] = by_band(
        e,
        census.loc[use, "road_gap_m"]
        .gt(50)
        .map({True: "above50m", False: "through50m"}),
    )
    # Keep error at individual withheld records private.
    errors = pd.concat({k: v for k, v in e.items()}, axis=1)
    errors.to_parquet(cache / "errors.parquet", compression="zstd")
    (dest / "model.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Matched comparison", len(t))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
