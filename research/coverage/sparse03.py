"""Identify represented counties with sparse samples, never impute missing dwellings."""

import sys
from pathlib import Path

import duckdb
import pandas as pd
from blocks import ROOT, SNAPSHOT, SOURCES, require


def run(work, dest):
    state = pd.read_csv(SOURCES)
    st = state[
        state.slug.map(lambda slug: (work / f"nat/best/{slug}.best.zst").exists())
    ]
    require(len(st) == 18, "Road inventory changed")
    cov = pd.read_csv(
        ROOT / "datasets/parcels/coverage" / SNAPSHOT / "county_coverage.csv",
        dtype={"county_fips": str},
    )
    with duckdb.connect(config={"threads": 3}) as c:
        homes = c.execute(
            """select left(block_id,5) county_fips,sum(housing_units)::bigint as units,
        sum(case when route_status='both' then housing_units else 0 end)::bigint as paired_units
        from read_parquet(?) group by 1""",
            [[str(work / f"block/results/{s}.parquet") for s in st.state]],
        ).df()
    require(homes.units.sum() == st.housing_units.sum(), "Bad unit totals")
    a = homes.merge(cov, how="left", on="county_fips", validate="1:1")
    require(a.state.notna().all(), "Unmatched geography")
    a = a[
        (a.parcel_records > 0)
        & (a.parcel_records * 20 < a.units)
        & (a.paired_units > 0)
    ].copy()
    a["parcels_per_1000_units"] = (a.parcel_records * 1000 / a.units).round(3)
    a.sort_values(["units", "county_fips"], ascending=[False, True])[
        [
            "county_fips",
            "state",
            "county",
            "units",
            "paired_units",
            "parcel_records",
            "accredited_routes",
            "parcels_per_1000_units",
        ]
    ].to_csv(dest / "sparse.csv", index=False)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
