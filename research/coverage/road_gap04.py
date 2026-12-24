"""Measure failures without relaxing the 300 m rule or manufacturing routes."""

import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, require, verify_network
from macomb03 import XY


def run(cache, work, dest):
    verify_network(work, "california")
    parcels = pd.read_parquet(cache / "scc.parquet")
    blocks = pd.read_parquet(work / "block/results/CA.parquet")
    blocks = blocks[blocks.block_id.str.startswith("06085")]
    sample = parcels[parcels.status.eq(2)]
    check = parcels[parcels.status.eq(0)].sort_values("APN").iloc[::100]
    missing = blocks[blocks.route_status.eq("no_road_300m")]
    q = pd.concat([sample[XY], missing[XY], check[XY]], ignore_index=True)
    result = subprocess.run(
        [str(ROOT / "build/bin/road_gap04")],
        cwd=work,
        check=True,
        text=True,
        capture_output=True,
        input=q.to_csv(index=False, header=False, sep=" "),
    )
    raw, indexed = np.loadtxt(io.StringIO(result.stdout)).T
    n = len(sample) + len(missing)
    require(len(raw) == len(q) and (raw <= indexed).all(), "Gap ordering")
    require((indexed[:n] > 300).all(), "Closer indexed road")
    require(
        np.array_equal(np.floor(indexed[n:] + 0.5), check.road_gap_m.values),
        "Gap mismatch",
    )

    def summarize(start, end):
        bins = [0, 300, 400, 600, 1000, 2000, np.inf]
        return {
            "count": end - start,
            "all_with_shape": np.histogram(raw[start:end], bins=bins)[0].tolist(),
            "indexed": np.histogram(indexed[start:end], bins=bins)[0].tolist(),
            "excluded_nearby": int((raw[start:end] <= 300).sum()),
        }

    report = {
        "controls_reproduced": len(check),
        "parcels": summarize(0, len(sample)),
        "blocks": summarize(len(sample), n),
        "units_in_failed_blocks": int(missing.housing_units.sum()),
        "failures_by_zcta": sample.zcta.value_counts().to_dict(),
    }
    q["all_m"] = raw
    q["indexed_m"] = indexed
    q.to_parquet(cache / "gaps.parquet", index=False)
    (dest / "gaps.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
