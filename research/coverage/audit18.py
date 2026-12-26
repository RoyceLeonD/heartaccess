"""Verify Brazos's release match, baseline availability and cross-pass separation."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, SNAPSHOT, require
from grid07 import CELLS, XY, cells, released


def run(folder, work, dest):
    root = folder / "p18"
    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    grid = released(work, "TX")
    frame = pd.read_parquet(root / "brazos.parquet")
    secondary = pd.read_parquet(root / "secondary/april_only.parquet")
    grid = grid[grid.route_status.eq("both")]
    data = ROOT / "build/research" / SNAPSHOT
    fn = "parcels/state=TX/source=787/part-000.parquet"
    original = pd.read_parquet(data / fn)
    access = pd.read_parquet(data / "access" / fn)
    r = original.merge(access, on="feature_id", validate="1:1")
    require(
        len(r) == 4803
        and r.route_status.eq("both").sum() == 4791
        and not pd.concat([frame, secondary]).key.isin(r.parcel_id).any(),
        "Release",
    )
    r[XY] = np.rint(r[["longitude", "latitude"]].to_numpy(float) * 1e6).astype("int32")
    a = pd.read_parquet(root / "ways.parquet")
    a = pd.concat(
        [a, pd.read_parquet(root / "secondary/ways.parquet")], ignore_index=True
    )
    v = a.merge(
        r.assign(key=r.parcel_id).loc[~r.duplicated(XY, False)],
        on=XY,
        suffixes=("", "_r"),
        validate="1:1",
    )
    require(len(v) == len(a), "Control identity")
    for h in ["clinic", "accredited"]:
        require(v[h + "_id"].eq(v[h + "_id_r"]).all(), "Destination")
        for kind, unit, den in [
            ("meters", "miles", 1609.344),
            ("seconds", "minutes", 60),
        ]:
            require(
                (
                    v[h + "_" + kind].astype(float) / den
                    - v[h + "_" + unit].astype(float)
                )
                .abs()
                .le(0.00501)
                .all(),
                "Rounding",
            )
    require(v.road_gap_m.eq(v.road_gap_m_r).all(), "Match")

    def support(f):
        return pd.MultiIndex.from_frame(cells(f)[["zcta", *CELLS]]).unique()

    old = support(r[r.route_status.eq("both")])
    add = support(frame.loc[frame.status.eq(0)])
    z = dict(
        published=len(r),
        missing_key=int(v.parcel_id.isna().sum()),
        key_conflict=int((v.parcel_id.notna() & v.key.ne(v.parcel_id)).sum()),
        zcta_conflict=int(v.zcta.ne(v.zcta_r).sum()),
        repeated_release_xy=int(r.duplicated(XY, False).sum()),
        replayed=len(v),
        old_cells=len(old),
        added_cells=len(add.difference(old)),
        union_cells=len(old.union(add)),
        overlap_cells=len(old.intersection(add)),
        old_would_lose=len(old.difference(add)),
    )
    trial = pd.concat([frame, secondary], ignore_index=True)
    require(not trial.duplicated(XY).any(), "Duplicate trial")
    for n in [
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
    for k, x in [
        ("august", frame),
        ("april_only", secondary),
        ("combined_sensitivity", trial),
    ]:
        pairs = x[x.status.eq(0)]
        add = support(pairs)
        z[k] = dict(
            old_would_lose=len(old.difference(add)),
            overlap_cells=len(old.intersection(add)),
            added_cells=len(add.difference(old)),
            union_cells=len(old.union(add)),
            pairs=len(pairs),
            grid={},
        )
        from grid08 import compare

        for area, g in grid[grid.zcta.isin(x.zcta)].groupby("zcta"):
            z[k]["grid"][area] = compare(
                g, cells(pairs[pairs.zcta.eq(area)]), {"48041"}
            )
        for tag, d in x.groupby(x.block_id.map(base.route_status)):
            z[k][tag] = dict(
                rows=len(d),
                pairs=int(d.status.eq(0).sum()),
                blocks=d.block_id.nunique(),
            )
    require(
        trial.key.is_unique
        and trial.secondary.is_unique
        and not trial.prior.any()
        and trial[["pass_screen", "postal", "zip_ok", "block_ok", "county_ok"]]
        .all()
        .all(),
        "Conflict",
    )
    for h in ["clinic", "accredited"]:
        b = trial[trial.status.eq(0)]
        require(
            b[h + "_id"].gt(0).all()
            and b[h + "_meters"].ge(0).all()
            and b[h + "_seconds"].ge(0).all(),
            "Invalid pair",
        )
    for n in ["brazos_building_cells", "april_only_cells"]:
        p = dest / (n + ".csv")
        if p.exists() and not p.read_text().strip():
            p.write_text((dest / "brazos_cells.csv").read_text().splitlines()[0] + "\n")
    (dest / "audit.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
