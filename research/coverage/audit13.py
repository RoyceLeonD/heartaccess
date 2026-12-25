"""Attribute rejects and quantify geographic and inventory overlap."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from destination04 import eligibility
from interval05 import load
from macomb03 import XY


def run(folder, dest):
    root = folder / "p13"
    get = lambda n: pd.read_parquet(root / (n + ".parquet"))
    t = get("nueces")
    p = get("property")
    i = get("improvement")
    orphan = i[~i.pid.isin(p.pid)]
    require(not orphan.pid.isin(t.secondary).any(), "Orphan admitted")
    info = dict(
        orphan_ids=orphan.pid.nunique(), orphan_a1=int(orphan.code.eq("A1").sum())
    )
    for k in ["gis08", "gis10"]:
        d = get(k)
        info[k] = dict(
            orphan_rows_with_polygon_id=int(orphan.pid.isin(d.PROP_ID).sum()),
            a1_polygon_rows_without_property=int(
                (d.state_cd.eq("A1") & ~d.PROP_ID.isin(p.pid)).sum()
            ),
        )
    z = dict(roll=info, overlap={}, gates={})
    prev = pd.read_parquet(folder / "p1/cache/TX.residential.parquet")
    require(
        not get("lot_errors").index.isin(prev.block_id).any()
        and not get("peer16").index.isin(prev.block_id).any(),
        "Reused block",
    )
    for k in ["p5/tcad", "p6/ep", "p7/travis_union", "p10/fortbend"]:
        a = pd.read_parquet(
            folder / (k + ".parquet"), columns=["block_id", "zcta"] + XY
        )
        require(
            not t.block_id.isin(a.block_id).any() and not len(t.merge(a, on=XY)),
            "Location overlap",
        )
        z["overlap"][k] = dict(
            coordinates=0, blocks=0, zctas=len(set(t.zcta) & set(a.zcta))
        )
    for k in sorted((folder / "p1/cache/parcel").iterdir()):
        if not k.is_dir():
            continue
        files = sorted(k.glob("*.parquet"))
        if not files:
            continue
        a = pd.concat([pd.read_parquet(f, columns=["x", "y"]) for f in files]).dropna()
        coords = pd.DataFrame(np.rint(a.to_numpy() * 1e6).astype("int64"), columns=XY)
        count = len(t.merge(coords, on=XY))
        require(not count, "Pass one overlap")
        z["overlap"][k.name] = dict(rows=len(a), coordinates=count)
    for tag in [14, 15, 16]:
        x = get("choice" + str(tag))
        prior = folder / "p12" if tag == 14 else root
        v = x["info"]
        a = v[~v.safe_use]
        b = pd.concat(
            [eligibility(load(prior, n)[0]) for n in v.county.unique()],
            verify_integrity=True,
        ).loc[a.index]
        z["gates"][str(tag)] = dict(
            kept=len(a),
            above_units=int(a.ratio.gt(1).sum()),
            spread=int((~b.spread_ok).sum()),
            nonunanimous=int((~b.unanimous).sum()),
            different=int((~a.same_dest).sum()),
            now_selected=int(a.selected.sum()),
        )
    (dest / "audit.json").write_text(json.dumps(z, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
