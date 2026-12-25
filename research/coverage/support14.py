"""Keep pass 12 scoring unchanged, with explicit inputs for this pass."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import cross10
import holdout14
import pandas as pd
import support12
from blocks import require


def run(folder, work, dest, mode):
    root = folder / "p14"
    if mode == "assessor":
        spec = {17: holdout14.TEST}
    elif mode == "reverse":
        n = "tarrant_other"
        spec = {18: {n: "TX"}}
        t = pd.read_parquet(root / "ways.parquet")
        prev = pd.read_parquet(folder / "p1/cache/TX.residential.parquet")
        old = set(prev.block_id.str[:11])
        t = t[~t.block_id.str[:11].isin(old) & ~t.way.isin(prev.way)]
        q = pd.read_parquet(root / "tarrant.parquet")
        q = q[~q.block_id.str[:11].isin(old)]
        require(not q.key.isin(t.key).any(), "Shared keys")
        p = pd.read_parquet(root / "control.parquet")
        with tempfile.TemporaryDirectory(dir=folder) as td:
            path = Path(td)
            t.to_parquet(path / "ways.parquet", index=False)
            pd.concat([q, p[p.key.isin(t.key)]], ignore_index=True).to_parquet(
                path / "union.parquet", index=False
            )
            cross10.prepare(root, path, work, "TX", n, "union")
        with patch.object(holdout14, "TEST", spec[18]):
            holdout14.run(folder, work, None, dest, "baseline", [n])
    else:
        raise ValueError(mode)
    with tempfile.TemporaryDirectory(dir=folder) as t:
        (Path(t) / "p12").symlink_to(root.resolve(), target_is_directory=True)
        with patch.object(support12, "REGIONS", spec):
            support12.frames(Path(t), work)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4])
