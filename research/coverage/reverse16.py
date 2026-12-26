"""Texas transfer. Withhold separate lot controls across tracts unused in pass 01."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import cross10
import holdout15
import pandas as pd
import rescue16
import support12
from blocks import require


def run(folder, work, dest, place):
    src = folder / "p16"
    n = place + "_other"
    if place == "lubbock":
        src = src / "lub"
    prev = pd.read_parquet(folder / "p1/cache/TX.residential.parquet")
    old = set(prev.block_id.str[:11])
    t = pd.read_parquet(src / "ways.parquet")
    t = t[~t.block_id.str[:11].isin(old) & ~t.way.isin(prev.way)]
    q = pd.read_parquet(
        src / ("validation.parquet" if place == "lubbock" else "cameron.parquet")
    )
    q = q[~q.block_id.str[:11].isin(old)]
    if place == "lubbock":
        q = q[~q.prior | q.key.isin(t.key)]
    require(t.key.isin(q.key).all(), "Unlinked")
    print(len(t), len(q), flush=True)
    root = src / "transfer"
    dest = dest / place
    for p in [root, dest]:
        p.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as td:
        path = Path(td)
        for k in [5, 6, 7, 9, 10, 11]:
            (path / f"p{k}").symlink_to(
                (folder / f"p{k}").resolve(), target_is_directory=True
            )
        for k in [12, 15]:
            (path / f"p{k}").symlink_to(root.resolve(), target_is_directory=True)
        t.to_parquet(path / "ways.parquet", index=False)
        q.to_parquet(path / "union.parquet", index=False)
        cross10.prepare(root, path, work, "TX", n, "union")
        with patch.object(holdout15, "TEST", {n: "TX"}):
            holdout15.run(path, work, None, dest, "baseline", [n])
        with patch.object(support12, "REGIONS", {20: {n: "TX"}}):
            support12.frames(path, work)
        rescue16.run(path, work, dest, 20)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4])
