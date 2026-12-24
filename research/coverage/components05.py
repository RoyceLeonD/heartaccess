"""Audit pass 04 exclusions without changing the graph or assigning drives."""

import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, require, verify_network


def run(prev, root, work, dest):
    verify_network(work, "california")
    p = pd.read_parquet(prev / "scc.parquet")
    b = pd.read_parquet(work / "block/results/CA.parquet")
    p = p[p.status.eq(2)]
    b = b[b.block_id.str.startswith("06085") & b.route_status.eq("no_road_300m")]
    a = pd.concat([p.assign(kind="parcel"), b.assign(kind="block")], ignore_index=True)
    xy = ["lon_e6", "lat_e6"]
    old = pd.read_parquet(prev / "gaps.parquet").iloc[: len(a)]
    require(np.array_equal(a[xy], old[xy]), "Cohort")
    a = a.loc[old.all_m.le(300), xy + ["kind", "zcta", "housing_units"]].copy()
    a.loc[a.kind.eq("parcel"), "housing_units"] = np.nan
    r = subprocess.run(
        [str(ROOT / "build/bin/components05")],
        input=a[xy].to_csv(index=False, header=False, sep=" "),
        cwd=work,
        text=True,
        capture_output=True,
        check=True,
    )
    a[["gap", "component", "nodes", "reach"]] = np.loadtxt(io.StringIO(r.stdout))
    require(
        len(a) == 584 and np.allclose(a.gap, old.loc[a.index, "all_m"], atol=0.0001),
        "Proximity",
    )
    a.to_parquet(root / "components.parquet", index=False)
    summary = {}
    for k, v in a.groupby("kind"):
        summary[k] = {
            "count": len(v),
            "components": v.component.nunique(),
            "max_nodes": int(v.nodes.max()),
            "largest_exposure": int(v.component.value_counts().max()),
            "flags": v.reach.astype(int).value_counts().to_dict(),
        }
        if k == "block":
            summary[k]["units"] = int(v.housing_units.sum())
    print(summary)
    (dest / "components.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
