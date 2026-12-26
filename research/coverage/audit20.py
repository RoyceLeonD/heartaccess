"""Verify distinct keys, geography, calendar sensitivity and preserved grid support."""

import sys, json
from pathlib import Path
from blocks import require
from macomb03 import XY
from grid07 import cells, released, CELLS
from grid08 import total, compare
import pandas as pd, numpy as np


def audit(folder, work, dest):
    root = folder / "p20"
    trial = pd.read_parquet(root / "smith.parquet")
    require(
        all(
            trial[k].is_unique
            for k in ["key", "secondary", "GlobalID", "PARCELID", "OBJECTID"]
        )
        and not trial.duplicated(XY).any(),
        "Repeated IDs",
    )
    require(
        trial[["county_ok", "postal", "block_ok", "zip_ok", "pass_screen"]].all().all()
        and not trial.prior.any()
        and trial.block_id.str.startswith("48423").all(),
        "Geography",
    )
    for n in [
        "p19/gregg",
        "p19/vintage/vintage",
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

    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    missing = trial.block_id.map(base.route_status).ne("both")
    changed = pd.to_datetime(trial.PARCEL_CHG_DATE, unit="ms", utc=True)
    update = pd.to_datetime(trial.LASTUPDATE, unit="ms", utc=True)
    cutoff = pd.Timestamp("2026-08-04", tz="UTC")
    require(
        update.notna().all() and update.max() < pd.Timestamp("2026-12-27", tz="UTC"),
        "GIS date",
    )
    z = {
        "updated_range": [str(update.min()), str(update.max())],
        "change_date_missing": int(changed.isna().sum()),
        "cross_pass_overlap": 0,
    }
    g = released(work, "TX")
    rows = pd.read_csv(dest / "smith_cells.csv", dtype={"zcta": str})
    g = g[g.zcta.isin(rows.zcta) & g.route_status.eq("both")]
    keys = ["zcta", *CELLS]
    idx = pd.MultiIndex.from_frame(g[keys])
    for label, mask in {
        "all": trial.status.notna(),
        "updated_after_export": update.ge(cutoff),
        "changed_after_export": changed.ge(cutoff),
        "dated_by_export": changed.lt(cutoff) & update.lt(cutoff),
        "no_later_date_seen": ~(changed.ge(cutoff) | update.ge(cutoff)),
    }.items():
        data = trial[mask]
        pairs = data[data.status.eq(0)]
        v = cells(pairs[pairs.zcta.isin(g.zcta)])
        union = idx.union(pd.MultiIndex.from_frame(v[keys]).unique())
        check = pd.DataFrame(
            [
                dict(zcta=k, **compare(f, v[v.zcta.eq(k)], {"48423"}))
                for k, f in g.groupby("zcta")
            ]
        )
        if label == "all":
            pd.testing.assert_frame_equal(rows, check)
        z[label] = dict(
            records=len(data),
            paired=len(pairs),
            unpaired=int(data.status.ne(0).sum()),
            census_missing_lots=int(missing[mask].sum()),
            paired_in_missing=int(missing.loc[pairs.index].sum()),
            missing_blocks_with_pair=pairs.loc[
                missing.loc[pairs.index], "block_id"
            ].nunique(),
            grid=total(check),
            union_support=len(union),
        )
    for label in ["edges", "contest"]:
        p = root / label
        t = pd.concat(
            [pd.read_parquet(f) for f in sorted(p.glob("*_control_routes.parquet"))]
        )
        y = pd.read_parquet(p / "model.parquet")
        require(
            y["info"].controls.sum()
            == (t.block_id.isin(y.index) & t.status.eq(0)).sum(),
            "Controls",
        )
        z[label] = {}
        for name, a in t.groupby("region"):
            u = pd.read_parquet(p / (name + "_train.parquet"))
            z[label][name] = dict(
                meta=json.loads((p / (name + ".json")).read_text()),
                control_status=a.status.value_counts().to_dict(),
                train_status=u.status.value_counts().to_dict(),
            )
    (dest / "audit.json").write_text(json.dumps(z, allow_nan=False, indent=1) + "\n")


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
