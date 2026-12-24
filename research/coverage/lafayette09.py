"""Inspect excluded component support for pass 08 Lafayette road misses. No snap or route substitution."""

import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, require, verify_network
from destination04 import eligibility
from macomb03 import XY


def run(prev, first, root, work, dest):
    verify_network(work, "louisiana")
    b = pd.read_parquet(work / "block/results/LA.parquet").set_index("block_id")
    b = b[b.index.str.startswith("22055") & b.route_status.ne("both")]
    t = pd.read_parquet(first / "LA.residential.parquet")
    t = t[t.block_id.isin(b.index)]
    ok = t[t.status.eq(0)].copy()
    q = eligibility(ok)
    strict = q.index[q.size_ok & q.spread_ok & q.unanimous].difference(
        t.loc[t.status.ne(0), "block_id"]
    )
    refs = pd.read_parquet(prev / "misses/lafayette_controls.parquet")
    m = refs[refs.route_status.eq("no_road_300m")].copy()
    m["strict"] = m.block_id.isin(strict)
    require(len(strict) == 1 and m.strict.sum() == 3, "Wrong support")
    line = subprocess.run(
        [str(ROOT / "build/bin/components09")],
        cwd=work,
        input=m[XY].to_csv(index=False, sep=" ", header=False),
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    m[["gap", "component", "nodes", "reach"]] = np.loadtxt(io.StringIO(line))
    m.to_parquet(root / "lafayette_missing.parquet", compression="zstd", index=False)
    out = {}
    for k, r in [("all", m), ("strict", m[m.strict])]:
        near = r[r.gap.between(0, 300)]
        out[k] = dict(
            missing=len(r),
            near_excluded=len(near),
            components=near.component.nunique(),
            connected_or_labeled=int(near.reach.ne(0).sum()),
            max_nodes=int(near.nodes.max()) if len(near) else 0,
        )
    (dest / "lafayette.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
