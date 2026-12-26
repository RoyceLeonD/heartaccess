"""Measure the proposed veto on the Lubbock development set, holding labels fixed."""

import json, sys, tempfile
from pathlib import Path
import pandas as pd
import numpy as np
from blocks import require
from distribution18 import fit, frame, report


def run(folder, work, dest):
    model = fit(
        pd.concat(
            [pd.read_parquet(folder / f"p11/peer{i}.parquet") for i in [8, 9]],
            verify_integrity=True,
        )
    )
    prior = folder / "p16/lub/transfer"
    with tempfile.TemporaryDirectory(dir=folder) as d:
        (Path(d) / "p15").symlink_to(prior.resolve(), target_is_directory=True)
        x = frame(Path(d), work, 20, model)
    y = pd.read_parquet(prior / "rescue20.parquet")
    require(
        x.index.equals(y.index)
        and np.allclose(x.prior.astype(float), y.rescue.astype(float)),
        "Pass 16 replay",
    )
    x.to_parquet(folder / "p18/development.parquet", compression="zstd")
    out = {"all": report(x)}
    sel = x["info"].changed
    if sel.any():
        out["changed"] = report(x[sel])
    (dest / "development.json").write_text(json.dumps(out, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
