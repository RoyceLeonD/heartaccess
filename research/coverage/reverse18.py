"""Texas transfer. Withhold separate lot controls across tracts unused in pass 01."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import json
from interval05 import load
from destination04 import eligibility
import cross10
import range08
import holdout15
import pandas as pd
import distribution18
import support12
from blocks import require


def run(folder, work, dest, place):
    src = folder / "p18"
    n = place + "_other"
    require(place == "brazos", "Region")
    prev = pd.read_parquet(folder / "p1/cache/TX.residential.parquet")
    old = set(prev.block_id.str[:11])
    t = pd.read_parquet(src / "ways.parquet")
    t = t[~t.block_id.str[:11].isin(old) & ~t.way.isin(prev.way)]
    q = pd.read_parquet(src / "validation.parquet")
    q = q[q.key.isin(pd.read_parquet(src / "brazos.parquet").key) | q.key.isin(t.key)]
    q = q[~q.block_id.str[:11].isin(old)]

    require(t.key.isin(q.key).all(), "Unlinked")
    print(len(t), len(q), flush=True)
    root = src / "transfer"
    dest = dest / place
    for p in [root, dest]:
        p.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as td:
        path = Path(td)
        for k in [5, 6, 7, 9, 10, 11]:
            (path / f"p{k}").symlink_to(
                (folder / f"p{k}").resolve(), target_is_directory=True
            )
        for k in [12, 15]:
            (path / f"p{k}").symlink_to(root.resolve(), target_is_directory=True)
        t.to_parquet(path / "ways.parquet", index=False)
        q.to_parquet(path / "union.parquet", index=False)
        cross10.prepare(root, path, work, "TX", n, "union")
        train, refs, meta = load(root, n)
        gates = eligibility(train)
        idx = gates.index[gates.size_ok & gates.spread_ok & gates.unanimous]
        subset = refs[refs.block_id.isin(idx)]
        if not subset.route_status.eq("both").any():
            base = pd.read_parquet(work / "block/results/TX.parquet").set_index(
                "block_id"
            )
            result = dict(
                inputs=meta,
                eligible=len(idx),
                eligible_units=int(base.loc[idx].housing_units.sum()),
                control_status=refs.route_status.value_counts().to_dict(),
                on_support=subset.route_status.value_counts().to_dict(),
                blocks=0,
            )
            (dest / (n + ".json")).write_text(json.dumps(result, indent=2) + "\n")
            # The strict subset can be empty even when three-way comparisons exist.
            require(
                refs.loc[refs.block_id.isin(train.block_id), "route_status"]
                .eq("both")
                .any(),
                "No broader support",
            )
            (path / "p8").symlink_to(root.resolve(), target_is_directory=True)
            with patch.object(range08, "TEST", {n: "TX"}):
                range08.run(path, work, dest, [n])
        else:
            with patch.object(holdout15, "TEST", {n: "TX"}):
                holdout15.run(path, work, None, dest, "baseline", [n])
        with patch.object(support12, "REGIONS", {20: {n: "TX"}}):
            support12.frames(path, work)
        distribution18.run(path, work, dest, 20)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4])
