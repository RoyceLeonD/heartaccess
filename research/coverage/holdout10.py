"""Freeze new test geography and reuse the prior graph and reference protocol."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import baseline09
import holdout09

SPEC = {
    "vermilion": ("17183", 471, 27531, "IL", "illinois"),
    "adams": ("17001", 436, 22817, "IL", "illinois"),
    "bulloch": ("13031", 415, 25575, "GA", "georgia"),
    "henry": ("17073", 452, 18371, "IL", "illinois"),
    "hillsdale": ("26059", 486, 18651, "MI", "michigan"),
    "emmet": ("26047", 516, 17810, "MI", "michigan"),
}
TEST = {n: v[3] for n, v in SPEC.items()}


def run(folder, work, bounds, dest, stage, names):
    if stage in ("paired", "miss"):
        with patch.multiple(holdout09, SPEC=SPEC, TEST=TEST):
            holdout09.run(
                folder / "p10", work, bounds, folder / "p1/cache", dest, stage
            )
    else:
        with tempfile.TemporaryDirectory(dir=folder) as d:
            for i in [5, 6, 7, 9]:
                (Path(d) / f"p{i}").symlink_to(
                    (folder / ("p10" if i == 9 else f"p{i}")).resolve(),
                    target_is_directory=True,
                )
            with patch.object(baseline09, "TEST", TEST):
                baseline09.run(Path(d), work, dest, names)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5], sys.argv[6:])
