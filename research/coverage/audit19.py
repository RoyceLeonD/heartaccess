"""Audit the union for displacement only. Retain disjoint vintage classes."""

import sys, json
from pathlib import Path
from grid07 import cells, released, XY
from grid08 import compare, total
from blocks import require
import pandas as pd


def run(folder, work, dest):
    root = folder / "p19"
    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    frame = pd.read_parquet(root / "gregg.parquet")
    secondary = pd.read_parquet(root / "vintage/vintage.parquet")
    trial = pd.concat(
        [frame.assign(matched="current"), secondary.assign(matched="prior")],
        ignore_index=True,
    )
    require(
        trial.key.is_unique
        and trial.secondary.is_unique
        and not trial.duplicated(XY).any(),
        "Duplicate",
    )
    require(
        trial[["pass_screen", "county_ok", "zip_ok", "block_ok", "postal"]].all().all()
        and trial.block_id.str.startswith("48183").all()
        and not trial.prior.any(),
        "Boundary",
    )
    for endpoint in ["clinic", "accredited"]:
        x = trial[trial.status.eq(0)]
        require(
            x[endpoint + "_id"].gt(0).all()
            and x[endpoint + "_seconds"].ge(0).all()
            and x[endpoint + "_meters"].ge(0).all(),
            "Route",
        )
    for n in [
        "p18/brazos",
        "p18/secondary/april_only",
        "p1/cache/parcel/trial-parcels",
        "p5/tcad",
        "p6/ep",
        "p7/travis_union",
        "p10/fortbend",
        "p13/nueces",
        "p14/dual/tarrant",
        "p14/jc/jefferson_tx",
        "p15/expanded/brazoria",
        "p16/lub/lubbock",
        "p16/cameron",
        "p17/additional",
        "p17/bell/additional",
    ]:
        earlier = pd.read_parquet(folder / (n + ".parquet"), columns=XY)
        require(not len(trial.merge(earlier, on=XY)), "Repeated coordinates")

    trial.to_parquet(root / "validation.parquet", compression="zstd", index=False)
    grid = released(work, "TX")
    grid = grid[grid.route_status.eq("both") & grid.zcta.isin(trial.zcta)]
    a = cells(trial[trial.status.eq(0)])
    rows = pd.DataFrame(
        [
            dict(zcta=k, **compare(g, a[a.zcta.eq(k)], {"48183"}))
            for k, g in grid.groupby("zcta")
        ]
    )
    rows.to_csv(dest / "union_cells.csv", index=False)
    z = dict(grid=total(rows), groups={})
    for n, t in trial.groupby("matched"):
        z["groups"][n] = {}
        for status, q in t.groupby(t.block_id.map(base.route_status)):
            z["groups"][n][status] = dict(
                records=len(q),
                pairs=int(q.status.eq(0).sum()),
                blocks=q.block_id.nunique(),
            )
    (dest / "audit.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
