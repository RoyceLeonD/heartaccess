"""Test the frozen housing models on other lots in Kent, outside mapped lot keys."""

import sys
from pathlib import Path
from unittest.mock import patch

import abstain11
import cross10
import holdout11
import support11
import transfer11


def run(folder, work, dest):
    root = folder / "p11"
    cross10.prepare(root, root, work, "MI", "kent_other", "kent")
    with patch.object(holdout11, "TEST", {"kent_other": "MI"}):
        holdout11.run(folder, work, None, dest, "baseline", ["kent_other"])
    support11.frames(folder, work, True)
    abstain11.run(root, dest, 12)
    transfer11.run(root, dest, 12)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
