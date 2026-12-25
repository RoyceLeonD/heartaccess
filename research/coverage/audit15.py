"""Audit cross-pass reuse, join failures, cell support and candidate overlap."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROUTE_DTYPE, require
from macomb03 import XY


def check(folder, dest, work):
    root = folder / "p15"

    def get(k):
        return pd.read_parquet(root / (k + ".parquet"))

    a, b = get("brazoria"), get("expanded/brazoria")
    v = a.set_index("key")
    u = b.set_index("key")
    ix = v.index.intersection(u.index)
    f = XY + list(ROUTE_DTYPE.names) + ["secondary", "zcta", "block_id"]
    require(len(ix) == len(a) and v.loc[ix, f].equals(u.loc[ix, f]), "Changed pair")
    z = dict(
        shared=len(ix),
        added_rows=len(b) - len(ix),
        added_pairs=int(b.status.eq(0).sum() - a.status.eq(0).sum()),
    )
    for k, x in [("expanded", b), ("added", b[~b.key.isin(ix)])]:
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
    r = b
    for k in [
        "p5/tcad",
        "p6/ep",
        "p7/travis_union",
        "p10/fortbend",
        "p13/nueces",
        "p14/dual/tarrant",
        "p14/jc/jefferson_tx",
    ]:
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
    i, p, d = get("improvement"), get("property"), get("sept")
    o = i[~i.pid.isin(p.pid)]
    require(not o.pid.isin(r.key).any(), "Orphan")
    z.update(
        orphan_keys=o.pid.nunique(),
        orphan_a1=int(o.code.eq("A1").sum()),
        orphan_polygon=int(o.pid.isin(d.PID).sum()),
        active_a1_missing_polygon=int((p.improved.eq("A1") & ~p.pid.isin(d.PID)).sum()),
        repeated_imp_keys=int(i.duplicated(["pid", "imp"], False).sum()),
        added_misc_rows=int(i.pid.isin(u.index.difference(ix))[i.kind.eq("I")].sum()),
    )
    det = get("detail")
    z["repeated_detail_keys"] = int(
        det.duplicated(["pid", "imp", "detail"], False).sum()
    )
    y = d[d.PID.isin(b.key)]
    z["trial_dates_missing"] = int(y.DATE_MOD.isna().sum())
    z["trial_latest"] = str(y.DATE_MOD.dropna().max())
    z["non_lot"] = int((~y.LEGALTYPE.eq("LOT")).sum())
    z["trial_dates_after_roll"] = int((pd.to_datetime(y.DATE_MOD) > "2026-07-23").sum())
    t = pd.read_csv(dest / "brazoria_cells.csv", dtype={"zcta": str}).set_index("zcta")
    q = pd.read_csv(
        dest / "expanded/brazoria_cells.csv", dtype={"zcta": str}
    ).set_index("zcta")
    require((q.loc[t.index].shared >= t.shared).all(), "Lost grid support")
    z["grid_recovered_on_common"] = int((q.loc[t.index].shared - t.shared).sum())
    z["new_unmatched"] = int(q[~q.index.isin(t.index)].unmatched_grid.sum())
    (dest / "audit.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
