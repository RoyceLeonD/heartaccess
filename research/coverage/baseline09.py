"""Direct recomputation of pass 08 baselines without changing archived inputs."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import model08
import range08
from holdout09 import TEST


def run(folder, work, dest, names):
    with tempfile.TemporaryDirectory(dir=folder) as d:
        tmp = Path(d)
        for p in [5, 6, 7, 8]:
            (tmp / f"p{p}").symlink_to(
                (folder / f"p{9 if p==8 else p}").resolve(), target_is_directory=True
            )
        with patch.object(range08, "TEST", TEST), patch.object(model08, "TEST", TEST):
            model08.run(folder / "p9", work, dest, names)
            range08.run(tmp, work, dest, names)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4:])
