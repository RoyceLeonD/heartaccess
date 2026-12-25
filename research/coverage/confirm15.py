"""Independent transfer after the first four counties. Keep earlier controls separate."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import aligned15
import holdout15
import pandas as pd
import support15
from blocks import require

SPEC = {
    "pierce": ("13229", 427, 9800, "GA", "georgia"),
    "randolph": ("17157", 466, 9690, "IL", "illinois"),
    "mcdonough": ("17109", 462, 9044, "IL", "illinois"),
    "worth": ("13321", 435, 9026, "GA", "georgia"),
}
TEST = {k: v[3] for k, v in SPEC.items()}


def run(folder, work, bounds, dest, stage):
    root = folder / "p15/confirm"
    target = dest / "confirm"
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
        if stage == "build":
            for k in ["paired", "miss", "baseline"]:
                holdout15.run(path, work, bounds, target, k, list(TEST))
            support15.run(path, work, target, "assessor")
        else:
            old = pd.read_parquet(folder / "p15/peer19.parquet")
            new = pd.read_parquet(root / "peer19.parquet")
            require(
                not set(old.index.str[:5]) & set(new.index.str[:5]),
                "Earlier test county",
            )
            aligned15.run(path, work, target)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5])
