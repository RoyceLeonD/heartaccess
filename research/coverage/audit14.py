"""Audit cross-pass reuse, join failures, cell support and candidate overlap."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROUTE_DTYPE, require
from macomb03 import XY


def check(folder, dest, work):
    root = folder / "p14"

    def get(k):
        return pd.read_parquet(root / (k + ".parquet"))

    a, b, t = [get(k) for k in ["tarrant", "dual/tarrant", "jc/jefferson_tx"]]
    v = a.set_index("key")
    u = b.set_index("key")
    ix = v.index.intersection(u.index)
    f = XY + list(ROUTE_DTYPE.names) + ["secondary", "zcta", "block_id"]
    require(len(ix) > 0 and v.loc[ix, f].equals(u.loc[ix, f]), "Changed pair")
    z = dict(
        shared=len(ix),
        shared_paired=int(v.loc[ix].status.eq(0).sum()),
        numeric_only=len(v) - len(ix),
        dual_only=len(u) - len(ix),
    )
    for k, x in [("numeric", a), ("dual", b), ("jefferson", t)]:
        z[k] = {}
        for tag, d in x.groupby(
            x.block_id.map(
                pd.read_parquet(work / "block/results/TX.parquet")
                .set_index("block_id")
                .route_status
            )
        ):
            z[k][tag] = dict(
                rows=len(d),
                blocks=d.block_id.nunique(),
                paired=int(d.status.eq(0).sum()),
                within50=int((d.status.eq(0) & d.road_gap_m.le(50)).sum()),
            )
    z["overlap"] = {}
    r = pd.concat([b, t], ignore_index=True)
    require(
        not r.duplicated(XY).any() and not t.zcta.isin(b.zcta).any(),
        "Cross-county duplication",
    )
    for k in ["p5/tcad", "p6/ep", "p7/travis_union", "p10/fortbend", "p13/nueces"]:
        d = pd.read_parquet(
            folder / (k + ".parquet"), columns=XY + ["block_id", "zcta"]
        )
        z["overlap"][k] = dict(
            blocks=int(r.block_id.isin(d.block_id).sum()),
            coordinates=len(r.merge(d, on=XY)),
            areas=len(set(r.zcta) & set(d.zcta)),
        )
        require(
            not z["overlap"][k]["coordinates"] and not z["overlap"][k]["blocks"],
            "Reused location",
        )
    for k in sorted((folder / "p1/cache/parcel").iterdir()):
        files = sorted(k.glob("*.parquet"))
        if files:
            d = pd.concat(
                [pd.read_parquet(f, columns=["x", "y"]) for f in files]
            ).dropna()
            xy = pd.DataFrame(np.rint(d.to_numpy() * 1e6).astype("int64"), columns=XY)
            require(not len(r.merge(xy, on=XY)), "Earlier coordinates")
            z["overlap"][k.name] = dict(rows=len(d), coordinates=0)
    i, p, d = get("jc/improvement"), get("jc/property"), get("jc/parcels")
    o = i[~i.pid.isin(p.pid)]
    require(not o.pid.isin(t.secondary).any(), "Orphan")
    z.update(
        orphan_keys=o.pid.nunique(),
        orphan_a1=int(o.code.eq("A1").sum()),
        orphan_polygon=int(o.pid.isin(d.Prop_ID).sum()),
        zero_value_gis_a1=int((d.state_code.eq("A1") & d.imprv_val.eq(0)).sum()),
        parcel_number_conflicts=int(
            (
                d.Prop_ID.isin(t.secondary)
                & d.Parcel_No.notna()
                & pd.to_numeric(d.Parcel_No, errors="coerce").ne(d.Prop_ID)
            ).sum()
        ),
    )
    (dest / "audit.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
