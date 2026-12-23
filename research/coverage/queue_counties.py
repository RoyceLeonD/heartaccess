"""Rank missing counties with housing and ready road labels for the next pass."""

import argparse
import json
from pathlib import Path

import duckdb
import pandas as pd
from blocks import ROOT, SNAPSHOT, require


def run(work, dest):
    coverage = pd.read_csv(
        ROOT / "datasets/parcels/coverage" / SNAPSHOT / "county_coverage.csv", dtype={"county_fips": str}
    )
    prepared = pd.read_csv(dest / "housing.csv").state
    pending = json.loads((dest / "parcels.json").read_text())
    staged = {v["fips"] for v in pending["sources"].values()}
    files = [str(work / "block/results" / (st + ".parquet")) for st in prepared]
    with duckdb.connect(config={"threads": 3, "memory_limit": "450MB"}) as con:
        units = con.execute(
            """SELECT substring(block_id,1,5) AS county_fips,
        sum(housing_units)::BIGINT AS housing_units,
        sum(CASE WHEN route_status='both' THEN housing_units ELSE 0 END)::BIGINT AS housing_paired,
        sum(CASE WHEN route_status='no_road_300m' THEN housing_units ELSE 0 END)::BIGINT AS housing_no_road
        FROM read_parquet(?) GROUP BY 1""",
            [files],
        ).df()
    joined = units.merge(coverage, on="county_fips", how="left", validate="one_to_one")
    require(joined.county.notna().all(), "Unmatched counties")
    require(
        int(joined.housing_units.sum()) == int(pd.read_csv(dest / "housing.csv").total_units.sum()),
        "Wrong denominator",
    )
    missing = joined[joined.parcel_records.eq(0) & ~joined.county_fips.isin(staged)]
    top = missing[missing.coverage.eq("no_queued_source") & missing.housing_paired.gt(0)]
    top = top.sort_values(["housing_units", "county_fips"], ascending=[False, True]).head(25)
    cols = ["state", "county_fips", "county", "housing_units", "housing_paired", "housing_no_road"]
    top[cols].to_csv(dest / "next_counties.csv", index=False)
    print(top[cols].head(5).to_string(index=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--dest", type=Path, required=True)
    args = p.parse_args()
    run(args.work, args.dest)
