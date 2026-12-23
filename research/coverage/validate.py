"""Assess proxy routes with one withheld residential location per Census block.

The outcome is a modeled route at another location in the block. This cannot
establish observed travel times or the occupancy of any particular building.
"""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd
from blocks import SNAPSHOT, digest, require

DRIVES = ["clinic_seconds", "accredited_seconds", "extra_seconds"]
MILES = ["clinic_meters", "accredited_meters"]
DEST = ["clinic_id", "accredited_id"]


def split(frame):
    # Choose without consulting destination, distance, access or travel time.
    group = frame.groupby("block_id").way.transform("size")
    large = frame[group >= 4].copy()
    large["fold"] = [hashlib.sha256(("ha-v1/" + str(k)).encode()).digest() for k in large.way]
    ref = large.sort_values(["fold", "way"]).drop_duplicates("block_id")
    return large[~large.way.isin(ref.way)].copy(), ref.set_index("block_id")


def select(frame):
    """Only complete, concordant groups enter the candidate set."""
    frame = frame.copy()
    frame["extra_seconds"] = frame.accredited_seconds.astype("int64") - frame.clinic_seconds
    group = frame.groupby("block_id")
    count = group.size()
    units = group.housing_units.first()
    eligible = (count >= 3) & (count <= units) & (2 * count >= units) & (group.status.max() == 0)
    eligible &= (group[DEST].nunique() == 1).all(axis=1)
    widths = group[DRIVES + MILES].max().astype("int64") - group[DRIVES + MILES].min().astype("int64")
    eligible &= (widths[DRIVES] <= 300).all(axis=1) & (widths[MILES] <= 3 * 1609.344).all(axis=1)
    feasible = frame[frame.block_id.isin(eligible[eligible].index)].copy()
    centers = feasible.groupby("block_id")[DRIVES].transform("median")
    # Keep the two routes from a single real point. Use a deterministic tie-break.
    feasible["score"] = (feasible[DRIVES] - centers).abs().sum(axis=1)
    central = feasible.sort_values(["score", "way"]).drop_duplicates("block_id").set_index("block_id")
    first = feasible.sort_values("way").drop_duplicates("block_id").set_index("block_id")
    return central, first


def compare(proxy, ref):
    require(proxy.index.is_unique and ref.index.is_unique, "Repeated validation block")
    target = ref.loc[proxy.index]
    require(not proxy.way.isin(target.way).any(), "Leaked holdout")
    paired = target.status == 0
    ref = target[paired].copy()
    pred = proxy[paired]
    out = pd.DataFrame(index=ref.index)
    ref["extra_seconds"] = ref.accredited_seconds.astype("int64") - ref.clinic_seconds
    for k in DRIVES + MILES:
        out[k] = pred[k].astype("int64") - ref[k].astype("int64")
    out["same_destinations"] = (pred[DEST] == ref[DEST]).all(axis=1)
    out["hour_mismatch"] = (pred.accredited_seconds > 3600) != (ref.accredited_seconds > 3600)
    return out


def metrics(errors):
    if not len(errors):
        return {}
    metrics = {}

    def stat(key, values):
        metrics[key] = round(float(values), 4)

    stat("both_sites_agree_pct", 100 * errors.same_destinations.mean())
    stat("hour_flip_pct", 100 * errors.hour_mismatch.mean())
    for k in DRIVES + MILES:
        unit = 60 if k in DRIVES else 1609.344
        key = k.replace("seconds", "min").replace("meters", "mi")
        vals = errors[k] / unit
        stat(key + "_mae", vals.abs().mean())
        stat(key + "_p90_abs", vals.abs().quantile(0.90))
        stat(key + "_p99_abs", vals.abs().quantile(0.99))
        stat(key + "_bias", vals.mean())
    return metrics


def analyze(cache, state):
    f = cache / (state + ".residential.parquet")
    check = json.loads((cache / (state + ".check.json")).read_text())
    require(
        check.pop("sha256") == digest(f) and check.pop("study") == SNAPSHOT and check["state"] == state,
        "Stale results",
    )
    data = pd.read_parquet(f)
    require(len(data) == check["interior_way_points"] and data.way.is_unique, "Wrong sample size")
    train, ref = split(data)
    model, first = select(train)
    errors = compare(model, ref)
    baseline = compare(first, ref)
    require(
        errors.index.equals(baseline.index) or set(errors.index) == set(baseline.index), "Unequal samples"
    )
    full, _ = select(data)
    check.update(
        holdout_possible=len(ref),
        holdout_eligible=len(model),
        holdout_paired=len(errors),
        candidate_blocks=len(full),
        candidate_units=int(full.housing_units.sum()),
    )
    full.drop(columns="score").to_parquet(cache / (state + ".trial.parquet"), compression="zstd")
    return check, errors, baseline


def main(cache, dest, states):
    dest.mkdir(exist_ok=True, parents=True)
    require(len(states) == len(set(states)), "Duplicate state")
    summary, errors, base = [], [], []
    for st in sorted(states):
        record, check, control = analyze(cache, st)
        summary.append(record)
        errors.append(check)
        base.append(control)
    totals = pd.DataFrame(summary)
    tests = pd.concat(errors)
    controls = pd.concat(base)
    require(tests.index.is_unique, "Repeated holdout GEOID")
    checks = {r["state"]: metrics(e) for r, e in zip(summary, errors)}
    state_metrics = pd.DataFrame.from_dict(checks, orient="index")
    combined = totals.join(state_metrics, on="state")
    combined.to_csv(dest / "housing.csv", index=False)
    result = dict(
        snapshot=SNAPSHOT,
        states=len(summary),
        counts=totals.sum(numeric_only=True).to_dict(),
        held_out=metrics(tests),
        first_way=metrics(controls),
    )
    (dest / "holdout.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--dest", type=Path, required=True)
    p.add_argument("states", nargs="+")
    args = p.parse_args()
    main(args.cache, args.dest, args.states)
