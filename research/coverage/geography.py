"""Check the route-based rule against a spatial comparator on the same held-out points."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import SNAPSHOT, SOURCES, digest, require
from validate import compare, metrics, select, split


def spatial(train, eligible):
    """Select the observed point closest to coordinate medians on a sphere."""
    use = train[train.block_id.isin(eligible)].copy()
    xy = ["lon_e6", "lat_e6"]
    middle = use.groupby("block_id")[xy].transform("median")
    x, y = np.radians(use[xy].to_numpy() / 1e6).T
    cx, cy = np.radians(middle.to_numpy() / 1e6).T
    use["rank_score"] = np.sin((y - cy) / 2) ** 2 + np.cos(y) * np.cos(cy) * np.sin((x - cx) / 2) ** 2
    use["extra_seconds"] = use.accredited_seconds.astype("int64") - use.clinic_seconds
    return use.sort_values(["rank_score", "way"]).drop_duplicates("block_id").set_index("block_id")


def run(cache, dest):
    previous = json.loads((dest / "holdout.json").read_text())
    require(previous["snapshot"] == SNAPSHOT, "Wrong study")
    combined = []
    geo = []
    for state in pd.read_csv(dest / "housing.csv").state:
        places = cache / (state + ".residential.parquet")
        meta = json.loads((cache / (state + ".check.json")).read_text())
        require(meta["sha256"] == digest(places), "Wrong evidence")
        training, ref = split(pd.read_parquet(places))
        test, _ = select(training)
        alternative = spatial(training, test.index)
        require(set(alternative.index) == set(test.index), "Unequal comparison")
        combined.append(compare(test, ref))
        geo.append(compare(alternative, ref))
    model = pd.concat(combined)
    other = pd.concat(geo).reindex(model.index)
    require(model.index.is_unique and other.notna().all().all(), "Invalid holdout")
    require(metrics(model) == previous["held_out"], "Changed holdout")
    difference = model.accredited_seconds.abs() - other.accredited_seconds.abs()
    state_codes = pd.read_csv(dest / "housing.csv").state
    codes = pd.read_csv(SOURCES, dtype=str).set_index("code").state.to_dict()
    grouped = difference.groupby(difference.index.str[:2].map(codes))
    by_state = grouped.mean()
    require(set(by_state.index).issubset(state_codes) and grouped.size().sum() == len(model), "Missing state")
    out = dict(
        snapshot=SNAPSHOT,
        paired_blocks=len(model),
        central=metrics(model),
        geographic=metrics(other),
        lower=int((difference < 0).sum()),
        higher=int((difference > 0).sum()),
        ties=int((difference == 0).sum()),
        states_lower=int((by_state < 0).sum()),
        states_higher=int((by_state > 0).sum()),
        change_seconds_by_state=by_state.round(4).to_dict(),
    )
    (dest / "geographic.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--dest", type=Path, required=True)
    args = p.parse_args()
    run(args.cache, args.dest)
