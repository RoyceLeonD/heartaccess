"""Use unchanged control separation and graph replay on reserved counties."""

import sys
from pathlib import Path
from unittest.mock import patch

import controls06
import holdout07

SPEC = {
    "hall": ("13139", 47, 73714, "GA", "georgia"),
    "rock": ("17161", 467, 50039, "IL", "illinois"),
    "tazewell": ("17179", 470, 48815, "IL", "illinois"),
    "bibb": ("13021", 34, 58900, "GA", "georgia"),
}
SPEC.update(
    lafayette=("22055", 74, 98553, "LA", "louisiana"),
    macon=("17115", 459, 39580, "IL", "illinois"),
    stlouis=("29510", 93, 95617, "MO", "missouri"),
)
TEST = {n: v[3] for n, v in SPEC.items()}


def run(root, work, bounds, prev, dest):
    with patch.object(holdout07, "SPEC", SPEC):
        for n in SPEC:
            holdout07.run(root, work, bounds, prev, n)
    with patch.object(controls06, "TEST", TEST):
        controls06.run(root, work, dest)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
