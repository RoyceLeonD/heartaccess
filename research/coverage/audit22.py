"""Audit held-out coverage, Census fallbacks, duplicates, and grid displacement."""

from pathlib import Path
import pandas as pd, numpy as np, json, sys
from grid07 import cells, released, CELLS, XY
from grid08 import compare, total
from blocks import require, ROOT, SNAPSHOT
from check19 import metrics
from bands21 import ST, ci, METHODS


def audit(folder, work, dest):
    root = folder / "p22"
    tables = []
    for place in ["coe", "palm"]:
        x = pd.read_parquet(root / place / (place + ".parquet"))
        require(
            x[
                [
                    "pass_screen",
                    "county_ok",
                    "zip_ok",
                    "block_ok",
                    "postal" if place == "coe" else "block_zip",
                ]
            ]
            .all()
            .all()
            and not x.prior.any()
            and x.block_id.str.startswith("48215").all(),
            "Geography",
        )
        require(x.secondary.is_unique, "Secondary key")
        tables.append(x.assign(place=place))
    trial = pd.concat(tables, ignore_index=True)
    require(
        all(
            trial[k].is_unique
            for k in ["objectid_12", "key", "globalid", "prop_id", "geo_id"]
        )
        and not trial.duplicated(XY).any(),
        "Cross-town duplicate",
    )
    for n in [
        "p21/mont",
        "p20/smith",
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

    z = {"prior_intersections": 0}
    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    paired = trial[trial.status.eq(0)]
    missing = paired[paired.block_id.map(base.route_status).ne("both")]
    z.update(paired_in_missing=len(missing), missing_blocks=missing.block_id.nunique())
    g = released(work, "TX")
    pub = pd.read_csv(
        ROOT / f"datasets/access/grid/{SNAPSHOT}/zip/west-south-central.csv",
        dtype={"zcta": str},
    )
    pub = pub[pub.state.eq("TX") & pub.sample_cells.gt(0)].set_index("zcta")
    require(
        g.groupby("zcta").size().eq(pub.sample_cells).all()
        and g.route_status.eq("both")
        .groupby(g.zcta)
        .sum()
        .eq(pub.accredited_routes)
        .all(),
        "Published grid",
    )
    g = g[g.zcta.isin(trial.zcta) & g.route_status.eq("both")]
    v = cells(paired[paired.zcta.isin(g.zcta)])
    keys = ["zcta", *CELLS]
    union = pd.MultiIndex.from_frame(g[keys]).union(
        pd.MultiIndex.from_frame(v[keys]).unique()
    )
    check = pd.DataFrame(
        [
            dict(zcta=k, **compare(f, v[v.zcta.eq(k)], {"48215"}))
            for k, f in g.groupby("zcta")
        ]
    )
    check.to_csv(dest / "union_cells.csv", index=False)
    z.update(grid=total(check), union_support=len(union))
    z["overall"] = dict(
        records=len(trial),
        paired=len(paired),
        near=int(paired.road_gap_m.le(50).sum()),
        blocks=trial.block_id.nunique(),
        areas=trial.zcta.nunique(),
        statuses=trial.status.value_counts().to_dict(),
    )
    z["subsets"] = {}
    for place, x in trial.groupby("place"):
        w = cells(x[x.status.eq(0)])
        q = pd.DataFrame(
            [
                dict(zcta=k, **compare(f, w[w.zcta.eq(k)], {"48215"}))
                for k, f in g[g.zcta.isin(x.zcta)].groupby("zcta")
            ]
        )
        pd.testing.assert_frame_equal(
            pd.read_csv(dest / (place + "_cells.csv"), dtype={"zcta": str}), q
        )
        mis = w[w.block_id.map(base.route_status).ne("both")]
        z["subsets"][place] = dict(
            grid=total(q),
            paired_in_missing=len(mis),
            missing_blocks=mis.block_id.nunique(),
        )
    (dest / "audit.json").write_text(json.dumps(z, indent=1) + "\n")


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
