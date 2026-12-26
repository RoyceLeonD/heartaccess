"""Run county probes while keeping reference locations out of the primary search."""

import sys
import tempfile
from pathlib import Path

import direction15
import pandas as pd
from blocks import ROUTE_DTYPE, require
from macomb03 import XY


def run(folder, work, dest, place):
    root = folder / "p17"
    require(place in ("bell", "galveston"), "Region")
    if place == "bell":
        root = root / "bell"
        dest = dest / "bell"
        dest.mkdir(exist_ok=True)
    ways = []
    lots = []
    cols = ["key", "block_id", *XY, *ROUTE_DTYPE.names]
    for p, name in [(root, place)]:
        a = pd.read_parquet(p / "ways.parquet")
        t = (
            pd.read_parquet(p / (name + ".parquet"))
            .set_index("key")
            .loc[a.key]
            .reset_index()
        )
        require(t.key.equals(a.key), "Alignment")
        for v in [a, t]:
            v["key"] = name + "/" + v.key.astype(str)
        ways.append(a[cols + ["way"]])
        lots.append(t[cols])
    with tempfile.TemporaryDirectory(dir=folder) as td:
        f = Path(td)
        pd.concat(ways, ignore_index=True).to_parquet(
            root / "pooled_ways.parquet", compression="zstd", index=False
        )
        pd.concat(lots, ignore_index=True).to_parquet(
            root / "probe.parquet", compression="zstd", index=False
        )
        # Build only in a disposable workspace with aliases for the pass 15 runner.
        (f / "p15").mkdir()
        for file, src in [("ways", "pooled_ways"), ("probe", "probe")]:
            (f / "p15" / (file + ".parquet")).symlink_to(
                (root / (src + ".parquet")).resolve()
            )
        for m, tag in enumerate(["shadow", "independent", "third"]):
            direction15.build(m)
            direction15.run(f, work, dest, "probe", m)
            name = f"probe_{tag}.parquet"
            (f / "p15" / name).replace(root / name)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4])
