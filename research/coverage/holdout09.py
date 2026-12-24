"""Reuse the frozen matched-reference and independent replay protocol."""

import sys
from pathlib import Path
from unittest.mock import patch

import holdout08
import misses08

SPEC = {
    "jefferson": ("29099", 90, 82408, "MO", "missouri"),
    "marquette": ("26103", 481, 36405, "MI", "michigan"),
    "eaton": ("26045", 515, 33699, "MI", "michigan"),
    "kendall": ("17093", 457, 45791, "IL", "illinois"),
    "kankakee": ("17091", 456, 33387, "IL", "illinois"),
    "lowndes": ("13185", 421, 42906, "GA", "georgia"),
}
TEST = {n: v[3] for n, v in SPEC.items()}


def run(root, work, bounds, prev, dest, stage):
    module = {"paired": holdout08, "miss": misses08}[stage]
    with patch.multiple(module, SPEC=SPEC, TEST=TEST):
        module.run(root, work, bounds, prev, dest)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:6]), sys.argv[6])
