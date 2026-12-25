"""Count shared ZIP areas exactly once across both quarantined county experiments."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import require
from grid07 import CELLS, XY, cells, released
from grid08 import compare, total


def run(folder, work, dest):
    def read(s):
        x = pd.read_parquet(folder / s, columns=["zcta", "block_id", "status", *XY])
        return cells(x[x.status.eq(0)])

    b = read("p15/lot.parquet")
    f = read("p10/fortbend.parquet")
    grid = released(work, "TX")
    g = grid[grid.route_status.eq("both") & grid.zcta.isin(b.zcta)]
    b = b[b.zcta.isin(g.zcta)]
    f = f[f.zcta.isin(g.zcta)]
    t = pd.concat([b, f], ignore_index=True)
    require(
        not t.duplicated(XY).any() and set(t.block_id.str[:5]) == {"48039", "48157"},
        "Trial overlap",
    )
    rows = []
    for k, s in g.groupby("zcta"):
        r = compare(s, t[t.zcta.eq(k)], {"48039", "48157"})
        rows.append(dict(zcta=k, **r))
    d = pd.DataFrame(rows)
    z = total(d)
    keys = ["zcta", *CELLS]
    z.update(
        earlier_areas=f.zcta.nunique(),
        additional_areas=len(set(b.zcta) - set(f.zcta)),
        distinct_area_pairs=int((~b.zcta.isin(f.zcta)).sum()),
        shared_trial_cells=len(
            f[keys].drop_duplicates().merge(b[keys].drop_duplicates(), on=keys)
        ),
        earlier_pairs=len(f),
        current_pairs=len(b),
    )
    require(
        z["trial_pairs"] == len(t) and z["grid_paired"] == len(g), "Cell reconciliation"
    )
    d.to_csv(dest / "union_cells.csv", index=False)
    (dest / "union.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
