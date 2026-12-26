"""Evaluate reserved counties and retain zero-support outcomes."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import holdout15
import pandas as pd
import rescue16
import support15
from blocks import require

SPEC = {
    "benhill": ("13017", 414, 8690, "GA", "georgia"),
    "cook_ga": ("13075", 417, 7458, "GA", "georgia"),
    "hancock": ("17067", 451, 7132, "IL", "illinois"),
    "shelby": ("17173", 468, 6992, "IL", "illinois"),
}
TEST = {k: v[3] for k, v in SPEC.items()}


def run(folder, work, bounds, dest, stage):
    root = folder / "p16"
    target = dest
    for k in [root, target]:
        k.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as td, patch.multiple(
        holdout15, SPEC=SPEC, TEST=TEST
    ):
        path = Path(td)
        for k in [1, 5, 6, 7, 9, 10, 11, 15]:
            (path / f"p{k}").symlink_to(
                (root if k == 15 else folder / f"p{k}").resolve(),
                target_is_directory=True,
            )
        if stage in ("build", "resume"):
            if stage == "build":
                for k in ["paired", "miss"]:
                    holdout15.run(path, work, bounds, target, k, list(TEST))
            import model08

            with patch.object(model08, "TEST", TEST):
                model08.run(root, work, target, list(TEST))
            ok = {
                k: v
                for k, v in TEST.items()
                if pd.read_parquet(root / f"{k}_train.parquet")
                .groupby("block_id")
                .size()
                .ge(3)
                .any()
            }
            require(set(TEST) - set(ok) == {"benhill"}, "Support drift")
            with patch.object(holdout15, "TEST", ok):
                holdout15.run(path, work, bounds, target, "baseline", list(ok))
                support15.run(path, work, target, "assessor")
        else:
            old = pd.read_parquet(folder / "p15/peer19.parquet")
            new = pd.read_parquet(root / "peer19.parquet")
            require(
                not set(old.index.str[:5]) & set(new.index.str[:5]),
                "Earlier test county",
            )
            rescue16.run(path, work, target)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5])
