"""Re-run all withheld controls on the pinned graph, audit published rounding and missingness."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import SOURCES, require, verify_network
from macomb03 import XY, route
from transfer06 import TEST


def run(root, work, dest):
    result = {}
    for state in sorted(set(TEST.values())):
        verify_network(work, pd.read_csv(SOURCES).set_index("state").loc[state, "slug"])
        units = (
            pd.read_parquet(work / f"block/results/{state}.parquet")
            .set_index("block_id")
            .housing_units
        )
        refs = pd.concat(
            [
                pd.read_parquet(root / (n + "_controls.parquet")).assign(region=n)
                for n, s in TEST.items()
                if s == state
            ],
            ignore_index=True,
        )
        origins = refs[XY + ["block_id", "zcta"]].copy()
        origins["housing_units"] = origins.block_id.map(units)
        r = route(work, root, origins, {}, state)
        for n, a in refs.groupby("region"):
            b = r.loc[a.index]
            z = {"records": len(a)}
            z["status_disagreement"] = int(
                b.status.map({0: "both", 2: "no_road_300m", 12: "no_path"})
                .ne(a.route_status)
                .sum()
            )
            z["gap_disagreement"] = int(
                b.road_gap_m.astype(float).fillna(-1).ne(a.road_gap_m.fillna(-1)).sum()
            )
            for k in ["clinic", "accredited"]:
                z[k + "_disagreement"] = int(
                    b[k + "_id"]
                    .astype(float)
                    .fillna(-1)
                    .ne(a[k + "_id"].fillna(-1))
                    .sum()
                )
                for unit, den, field in [
                    ("meters", 1609.344, k + "_miles"),
                    ("seconds", 60, k),
                ]:
                    diff = (b[k + "_" + unit].astype(float) / den - a[field]).abs()
                    z[k + "_" + unit + "_outside_rounding"] = int(
                        (
                            diff.gt(0.00501)
                            | b[k + "_" + unit].isna().ne(a[field].isna())
                        ).sum()
                    )
            diff = (
                (b.accredited_seconds.astype(float) - b.clinic_seconds.astype(float))
                / 60
                - a.extra
            ).abs()
            z["extra_outside_rounding"] = int(
                (
                    diff.gt(0.00501) | a.extra.isna().ne(b.accredited_seconds.isna())
                ).sum()
            )
            print(n, z, flush=True)
            result[n] = z
        r.join(refs[["feature_id", "region"]]).to_parquet(
            root / (state + "_control_routes.parquet"), compression="zstd", index=False
        )
    (dest / "controls.json").write_text(json.dumps(result, indent=2) + "\n")
    require(
        not any(v for x in result.values() for k, v in x.items() if k != "records"),
        "Inspect control replay",
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
