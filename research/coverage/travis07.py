"""Recheck whole Travis unions using both archived vintages."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blocks import require, verify_network
from macomb03 import XY, geography, grid
from paired05 import SETTINGS, clean, load
from persistence06 import valid
from replay06 import run as replay


def run(p5, p6, root, work, bounds, dest):
    _, state, slug, fips, box, region, _ = SETTINGS["tcad"]
    verify_network(work, slug)
    s = pd.read_parquet(p6 / "travis_checked.parquet")
    stats = {"tested": len(s)}
    a, x, _ = load(p5, "tcad", True)
    i = pd.Series(a.index, index=a.OBJECTID_1).loc[s.OBJECTID_1].to_numpy()
    x = x[i]
    require(np.array_equal(clean(a.PROP_ID.iloc[i]), s.key), "TCAD key")
    del a
    b, y, _ = load(p6, "travis", True)
    key = clean(b.PROP_ID)
    index = pd.Series(b.index, index=key)
    j = index[~index.index.duplicated(False)].loc[s.key].to_numpy()
    require(np.array_equal(clean(b.geo_id.iloc[j]), s.secondary), "Alternate ID")
    y = y[j]
    require(valid(x).all() and valid(y).all(), "Invalid input")
    union = sh.union(x, y)
    require(valid(union).all(), "Invalid union")
    g = geography(s[XY].copy(), union, work, bounds, stats, state, fips, box)
    keep = (
        g.county_ok
        & g.zip_ok
        & g.block_ok
        & g.zcta.eq(s.zcta)
        & g.block_id.eq(s.block_id)
    )
    g.assign(keep=keep, key=s.key).to_parquet(
        root / "travis_union.parquet", index=False, compression="zstd"
    )
    v = s[keep].reset_index(drop=True)
    v.to_parquet(root / "travis_checked.parquet", compression="zstd", index=False)
    stats.update(
        retained=len(v),
        dropped_pairs=int(s.status[~keep].eq(0).sum()),
        status=v.status.value_counts().to_dict(),
    )
    grid(v, dest, stats, state, region, "travis_grid.csv")
    replay(root, work, dest, dest, "travis")
    (dest / "travis.json").write_text(json.dumps(stats, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
