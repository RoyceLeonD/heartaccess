"""Hold out all unused paired tracts, including ordinary blocks, for pass 20."""

import sys, tempfile
from pathlib import Path
from unittest.mock import patch
import contest19, check19

SPEC = {
    "collin": ("48085", 150, 371169, "TX", "texas"),
    "ottawa": ("26139", 85, 94001, "MI", "michigan"),
    "kalamazoo": ("26077", 81, 80353, "MI", "michigan"),
}


def run(folder, work, bounds, dest, stage):
    # Reuse pass 19 without exposing any parent files to writes.
    with tempfile.TemporaryDirectory(dir=folder) as td:
        tmp = Path(td)
        for k in [1, 5, 6, 7, 9, 10, 11, 19]:
            (tmp / f"p{k}").symlink_to(
                (folder / f"p{20 if k==19 else k}").resolve(), target_is_directory=True
            )
        with patch.multiple(
            contest19,
            SPEC=SPEC,
            TEST={k: v[3] for k, v in SPEC.items()},
            contest=lambda base: base.index,
        ):
            if stage == "exact":
                with patch.object(check19, "SPEC", SPEC):
                    check19.run(tmp, work, dest)
            else:
                contest19.run(tmp, work, bounds, dest, stage)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5])
