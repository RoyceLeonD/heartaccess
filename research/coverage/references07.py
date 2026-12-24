"""Run the unmodified 06 control replay on the new county roster."""

import sys
from pathlib import Path
from unittest.mock import patch

import controls06
from holdout07 import TEST

if __name__ == "__main__":
    with patch.object(controls06, "TEST", TEST):
        controls06.run(*map(Path, sys.argv[1:]))
