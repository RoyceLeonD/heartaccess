"""Freeze new test geography and reuse the prior graph and reference protocol."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import baseline09
import holdout09

SPEC = {
    "baldwin": ("13009", 413, 17684, "GA", "georgia"),
    "ware": ("13299", 434, 16313, "GA", "georgia"),
    "coffee": ("13069", 416, 15456, "GA", "georgia"),
    "arenac": ("26011", 485, 10431, "MI", "michigan"),
}
TEST = {n: v[3] for n, v in SPEC.items()}


def run(folder, work, bounds, dest, stage, names):
    if stage in ("paired", "miss"):
        with patch.multiple(holdout09, SPEC=SPEC, TEST=TEST):
            holdout09.run(
                folder / "p12", work, bounds, folder / "p1/cache", dest, stage
            )
    else:
        with tempfile.TemporaryDirectory(dir=folder) as d:
            for i in [5, 6, 7, 9]:
                (Path(d) / f"p{i}").symlink_to(
                    (folder / ("p12" if i == 9 else f"p{i}")).resolve(),
                    target_is_directory=True,
                )
            with patch.object(baseline09, "TEST", TEST):
                baseline09.run(Path(d), work, dest, names)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5], sys.argv[6:])
