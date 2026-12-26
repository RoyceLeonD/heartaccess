"""Evaluate reserved counties and retain zero-support outcomes."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import holdout15
import pandas as pd

import support15
from blocks import require

SPEC = {
    "fayette": ("17051", 448, 6210, "IL", "illinois"),
    "ford": ("17053", 449, 4981, "IL", "illinois"),
    "warren": ("17187", 472, 5935, "IL", "illinois"),
    "wayne_il": ("17191", 473, 5201, "IL", "illinois"),
}
TEST = {k: v[3] for k, v in SPEC.items()}


def run(folder, work, bounds, dest, stage):
    root = folder / "p18"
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
            print("Unsupported:", set(TEST) - set(ok), flush=True)
            with patch.object(holdout15, "TEST", ok):
                holdout15.run(path, work, bounds, target, "baseline", list(ok))
                support15.run(path, work, target, "assessor")
        else:
            old = pd.concat(
                [pd.read_parquet(folder / f"p{i}/peer19.parquet") for i in (15, 16, 17)]
            )
            new = pd.read_parquet(root / "peer19.parquet")
            require(
                not set(old.index.str[:5]) & set(new.index.str[:5]),
                "Earlier test county",
            )
            import distribution18

            distribution18.run(path, work, target)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5])
