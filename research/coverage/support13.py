"""Keep pass 12 scoring unchanged, with explicit inputs for this pass."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import cross10
import holdout13
import support12


def run(folder, work, dest, mode):
    root = folder / "p13"
    if mode == "assessor":
        spec = {15: holdout13.TEST}
    else:
        spec = {16: {"nueces_other": "TX"}}
        cross10.prepare(root, root, work, "TX", "nueces_other", "nueces")
        with patch.object(holdout13, "TEST", spec[16]):
            holdout13.run(folder, work, None, dest, "baseline", ["nueces_other"])
    with tempfile.TemporaryDirectory(dir=folder) as t:
        (Path(t) / "p12").symlink_to(root.resolve(), target_is_directory=True)
        with patch.object(support12, "REGIONS", spec):
            support12.frames(Path(t), work)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4])
