"""Count cross-pass collisions and decompose missed warnings. No route changes."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from macomb03 import XY
from reviews12 import compare


def audit(folder, dest):
    root = folder / "p12"
    v = {}
    for f, prior in [
        ("genesee", ["p3/macomb", "p11/kent"]),
        ("ga/peachtree", ["p6/dk_checked", "p7/digest", "p7/corroborated"]),
    ]:
        t = pd.read_parquet(root / (f + ".parquet"))
        a = pd.concat(
            [
                pd.read_parquet(
                    folder / (p + ".parquet"), columns=XY + ["block_id", "zcta"]
                )
                for p in prior
            ]
        )
        dup = t.merge(a, on=XY)
        blocks = set(t.block_id) & set(a.block_id)
        require(not len(dup) and not blocks, "Overlapping observations")
        v[f] = dict(
            prior=prior,
            coordinate_collisions=len(dup),
            shared_blocks=len(blocks),
            shared_zctas=len(set(t.zcta) & set(a.zcta)),
        )
    for st, name, sub in [("MI", "genesee", root), ("GA", "peachtree", root / "ga")]:
        prior = pd.read_parquet(folder / f"p1/cache/{st}.residential.parquet")
        refs = pd.read_parquet(sub / "ways.parquet")
        mask = refs.way.isin(prior.way) | refs.block_id.isin(prior.block_id)
        held = pd.read_parquet(sub / "lot_errors.parquet")
        require(not held.index.isin(prior.block_id).any(), "Earlier lot test block")
        v[name + "_prior"] = dict(
            earlier_way_or_block=int(mask.sum()), withheld_overlap=0
        )
        if st == "MI":
            require(
                not pd.read_parquet(root / "peer14.parquet")
                .index.isin(prior.block_id)
                .any(),
                "Earlier housing block",
            )
            a, b = [
                pd.read_parquet(root / f"genesee_{s}.parquet")
                for s in ["shadow", "independent"]
            ]
            require(a.key.equals(refs.key), "Wrong reference")
            v["genesee_fresh"] = compare(a[~mask], b[~mask])
    for n in ["genesee", "allegheny", "erie", "fortbend", "kent", "addresses"]:
        old = root if n in ("genesee", "allegheny") else folder / "p11"
        a = pd.read_parquet(old / (n + "_shadow.parquet"))
        b = pd.read_parquet(root / (n + "_independent.parquet"))
        require(a.key.equals(b.key), "Mixed order")
        mask = a.status.eq(0) & a.ref_status.eq(0) & a.error_s.ge(60)
        m = mask & ~a.warn
        conflict = b.alt_status.ne(0) | b.diff_s.ge(60) | b.dest_diff
        far = b.d2.ge(0) & (b.d2 - b.d1).gt(10)
        categories = dict(
            recovered=b.warn,
            absent=b.d2.lt(0),
            far_conflict=far & conflict,
            no_conflict=b.d2.ge(0) & ~conflict,
        )
        require(
            np.all(sum(x.astype(int) for x in categories.values())[m] == 1),
            "Miss partition",
        )
        v[n + "_events"] = dict(
            events=int(mask.sum()),
            missed=int(m.sum()),
            missed_near50=int((m & a.road_gap_m.le(50)).sum()),
            **{k: int((m & x).sum()) for k, x in categories.items()},
        )
    (dest / "overlap_and_misses.json").write_text(json.dumps(v, indent=2) + "\n")


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
