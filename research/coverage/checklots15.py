"""Validate newly admitted lots against mapped points, separately from ranking tests."""

import json
import sys
import tempfile
from pathlib import Path

import corroborate15
import pandas as pd
from blocks import ROUTE_DTYPE, require


def run(root, work, bounds, dest):
    s = pd.read_parquet(root / "expanded/screen.parquet")
    a = pd.read_parquet(root / "lot.parquet")
    s["pass_screen"] &= s.key.isin(a.key)
    require(s.pass_screen.sum() == len(a), "Lost key")
    with tempfile.TemporaryDirectory(dir=root) as d:
        p = Path(d)
        (p / "sept.parquet").symlink_to((root / "sept.parquet").resolve())
        (p / "brazoria.parquet").symlink_to((root / "lot.parquet").resolve())
        s.to_parquet(p / "screen.parquet")
        corroborate15.run(p, work, bounds, p)
        z = json.loads((p / "brazoria_ways.json").read_text())
        v = pd.read_parquet(p / "ways.parquet")
    prior = pd.read_parquet(root / "ways.parquet").set_index("key")
    v.to_parquet(root / "typed_ways.parquet", compression="zstd", index=False)
    v = v.set_index("key")
    shared = prior.index.intersection(a.key)
    cols = ["way", "block_id"] + list(ROUTE_DTYPE.names)
    require(v.loc[shared, cols].equals(prior.loc[shared, cols]), "Changed proxy")
    new = v[~v.index.isin(shared)]
    require(
        not new.index.isin(pd.read_parquet(root / "brazoria.parquet").key).any(),
        "Old lot",
    )
    z["added"] = dict(
        n=len(new),
        tracts=new.block_id.str[:11].nunique(),
        blocks=new.block_id.nunique(),
    )
    for k, x in [("original", v.loc[shared]), ("added", new)]:
        t = a.set_index("key").loc[x.index]
        ok = x.status.eq(0) & t.status.eq(0)
        u, y = x[ok], t[ok]
        w = dict(rows=len(x), common=len(u), near=int(y.road_gap_m.le(50).sum()))
        for k2 in ["clinic", "accredited"]:
            w[k2 + "_swaps"] = int(u[k2 + "_id"].ne(y[k2 + "_id"]).sum())
            for field in ["_seconds", "_meters"]:
                col = k2 + field
                g = (u[col].astype(float) - y[col].astype(float)).abs()
                w[col] = [float(g.mean()), float(g.quantile(0.95)), int(g.max())]
        z[k + "_validation"] = w
    (dest / "typed_ways.json").write_text(
        json.dumps(z, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
