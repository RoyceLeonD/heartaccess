"""Verify Lubbock's release match, baseline availability and cross-pass separation."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, SNAPSHOT, require
from grid07 import CELLS, XY, cells, released


def run(folder, work, dest):
    root = folder / "p16"
    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    grid = released(work, "TX")
    frame = pd.read_parquet(root / "lub/lubbock.parquet")
    cam = pd.read_parquet(root / "cameron_new.parquet")
    require(not set(frame.zcta) & set(grid.zcta), "Grid overlap")
    data = ROOT / "build/research" / SNAPSHOT
    fn = "parcels/state=TX/source=791/part-000.parquet"
    original = pd.read_parquet(data / fn)
    access = pd.read_parquet(data / "access" / fn)
    r = original.merge(access, on="feature_id", validate="1:1")
    require(
        len(r) == 13385
        and r.route_status.eq("both").all()
        and not frame.key.isin(r.parcel_id).any(),
        "Release",
    )
    r[XY] = np.rint(r[["longitude", "latitude"]].to_numpy(float) * 1e6).astype("int32")
    a = pd.read_parquet(root / "lub/ways.parquet")
    v = a.merge(
        r.assign(key=r.parcel_id),
        on=["key"] + XY + ["zcta"],
        suffixes=("", "_r"),
        validate="1:1",
    )
    require(len(v) == len(a) and v.key.eq(v.parcel_id).all(), "Control identity")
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

    old = support(r)
    add = support(frame.loc[frame.status.eq(0)])
    z = dict(
        published=len(r),
        repeated_release_xy=int(r.duplicated(XY, False).sum()),
        replayed=len(v),
        old_cells=len(old),
        added_cells=len(add.difference(old)),
        union_cells=len(old.union(add)),
        overlap_cells=len(old.intersection(add)),
        old_would_lose=len(old.difference(add)),
    )
    trial = pd.concat([frame, cam], ignore_index=True)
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
    ]:
        earlier = pd.read_parquet(folder / (n + ".parquet"), columns=XY)
        require(not len(trial.merge(earlier, on=XY)), "Repeated coordinates")
    for k, x in [("lubbock", frame), ("cameron_new", cam)]:
        z[k] = {}
        for tag, d in x.groupby(x.block_id.map(base.route_status)):
            z[k][tag] = dict(
                rows=len(d),
                pairs=int(d.status.eq(0).sum()),
                blocks=d.block_id.nunique(),
            )
    z["added_pairs"] = int(trial.status.eq(0).sum())
    for fname in ["lubbock_cells.csv", "lubbock_building_cells.csv"]:
        p = dest / fname
        if not p.read_text().strip():
            p.write_text(
                (dest / "cameron_cells.csv").read_text().splitlines()[0] + "\n"
            )
    (dest / "audit.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
