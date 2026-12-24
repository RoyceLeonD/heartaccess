"""Compare spatial support in the released grid even where trial counts exceed it."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, SNAPSHOT, require
from macomb03 import XY
from pyproj import Transformer

CELLS = ["cell_x", "cell_y"]


def cells(frame):
    t = Transformer.from_crs(4326, 6933, always_xy=True)
    u, v = t.transform(*(frame[XY].to_numpy().T / 1e6))
    a = frame.copy()
    a[CELLS] = np.floor(np.column_stack([u, v]) / 1000).astype("int64")
    a["d2"] = (u - a.cell_x * 1000 - 500) ** 2 + (v - a.cell_y * 1000 - 500) ** 2
    return a


def released(work, state):
    path = ROOT / "build/research" / SNAPSHOT / "access/grid" / f"state={state}"
    g = pd.concat([pd.read_parquet(f) for f in sorted(path.glob("*.parquet"))])
    b = pd.read_parquet(work / f"block/results/{state}.parquet")
    f = cells(b[b.zcta.isin(g.zcta)])
    keys = ["zcta", *CELLS]
    y = f.sort_values(["d2", "block_id"]).drop_duplicates(keys)
    require(
        len(y)
        == len(g)
        == len(y.merge(g, on=keys + ["block_id"], validate="one_to_one")),
        "Grid mismatch",
    )
    return y


def support(g, a):
    left = pd.MultiIndex.from_frame(g[CELLS]).unique()
    right = pd.MultiIndex.from_frame(a[CELLS]).unique()
    common = left.intersection(right)
    return {
        "grid_paired": len(left),
        "trial_pairs": len(a),
        "trial_cells": len(right),
        "shared": len(common),
        "unmatched_grid": len(left) - len(common),
        "trial_only_cells": len(right) - len(common),
    }


def run(prev, root, work, dest):
    out = {}
    grids = {s: released(work, s) for s in ["GA", "TX", "SC"]}
    for n, state, p in [
        ("digest", "GA", root / "digest.parquet"),
        ("corroborated", "GA", root / "corroborated.parquet"),
        ("horry", "SC", prev / "foot.parquet"),
        ("dekalb", "GA", prev / "dk_checked.parquet"),
        ("travis", "TX", root / "travis_checked.parquet"),
    ]:
        a = cells(pd.read_parquet(p))
        g = grids[state]
        rows = []
        for z, f in a.groupby("zcta"):
            q = g[g.zcta.eq(z) & g.route_status.eq("both")]
            if not len(q):
                continue
            pair = f[f.status.eq(0)]
            r = support(q, pair)
            r["zcta"] = z
            rows.append(r)
        d = pd.DataFrame(rows).sort_values("zcta")
        require(len(d) > 0, "No grid")
        d.to_csv(dest / (n + "_cells.csv"), index=False)
        out[n] = {
            **d.drop(columns="zcta").sum().astype(int).to_dict(),
            "areas": len(d),
            "reconstructed_state_cells": len(g),
            "fewer_pairs": int(d.trial_pairs.lt(d.grid_paired).sum()),
            "fewer_cells": int(d.trial_cells.lt(d.grid_paired).sum()),
            "areas_missing_any": int(d.unmatched_grid.gt(0).sum()),
            "count_pass_cell_loss": int(
                (
                    d.trial_pairs.ge(d.grid_paired) & d.trial_cells.lt(d.grid_paired)
                ).sum()
            ),
        }
    print(out)
    (dest / "support.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
