"""Sensitivity to earlier parcel overlap, excluding every affected control block."""

import json, sys
from pathlib import Path
import pandas as pd
from blocks import require
from shift17 import report


def run(folder, dest):
    out = {}
    for region in ["galveston", "bell"]:
        p = folder / "p17"
        if region == "bell":
            p = p / "bell"
        extra = pd.read_parquet(p / "additional.parquet")
        ways = pd.read_parquet(p / "ways.parquet")
        v = pd.read_parquet(p / f"transfer/{region}_other_controls.parquet")
        prior = ~v.key.isin(extra.key)
        require(not ways.key.isin(extra.key).any(), "Incremental way overlap")
        out[region] = dict(
            ways=len(ways), ways_on_new=0, controls=len(v), on_new=int((~prior).sum())
        )
        if region == "galveston":
            x = pd.read_parquet(p / "transfer/shift20.parquet")
            remove = v.loc[prior, "block_id"]
            y = x[~x.index.isin(remove)]
            require(
                y["info"].controls.sum()
                == (v.block_id.isin(y.index) & v.route_status.eq("both")).sum(),
                "Control support",
            )
            out[region].update(
                on_support_prior=int((prior & v.block_id.isin(x.index)).sum()),
                fresh_blocks=report(y),
            )
            y.to_parquet(p / "fresh.parquet", compression="zstd")
    (dest / "fresh.json").write_text(json.dumps(out, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
