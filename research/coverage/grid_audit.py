"""Check how new parcel origins would affect the grid fallback in Texas."""

import argparse
import json
from pathlib import Path

import pandas as pd
from blocks import ROOT, SNAPSHOT, require


def audit(cache, dest):
    screen = json.loads((dest / "parcels.json").read_text())
    candidates = pd.read_parquet(cache / "trial-parcels.parquet")
    require(len(candidates) == screen["records"], "Wrong candidate set")
    require(candidates.zcta.notna().all(), "Review unassigned ZIPs first")
    both = candidates.route_status.eq("both")
    require(both.sum() == screen["paired"], "Unexpected route set")
    require(
        (candidates.loc[both, "accredited_seconds"] >= candidates.loc[both, "clinic_seconds"]).all(),
        "Invalid times",
    )
    require((candidates.loc[both, "road_gap_m"] <= 300).all(), "Invalid gap")
    path = ROOT / "datasets/access/grid" / SNAPSHOT / "zip/west-south-central.csv"
    grid = pd.read_csv(path, dtype={"zcta": str}).query("state == 'TX'").set_index("zcta")
    require(grid.index.is_unique and (grid.parcel_records == 0).all(), "Stale grid")
    candidates["extra"] = (candidates.accredited_seconds.astype("float64") - candidates.clinic_seconds) / 60
    require(candidates.extra.notna().equals(both), "Pairs inconsistent")
    by_zip = candidates.groupby("zcta").extra.agg(["size", "count", "median"])
    by_zip["accredited"] = candidates.groupby("zcta").accredited_seconds.median() / 60
    study = by_zip.join(
        grid[["sample_cells", "accredited_routes", "median_extra_minutes", "median_accredited_minutes"]],
        how="inner",
    )
    require(len(study) == screen["additional_TX_zctas"], "Grid replacement count")
    common = study["count"].gt(0) & study.accredited_routes.gt(0)
    flagged = study["count"].lt(5) | (study["count"] * 2 < study["size"])
    comparable = (
        (study["count"] >= 30)
        & (study.accredited_routes >= 30)
        & (2 * study.accredited_routes >= study.sample_cells)
        & ~flagged
    )
    gap = (study["median"] - study.median_extra_minutes).abs()
    require(gap.notna().equals(common.astype(bool)), "Missing pair medians")
    result = dict(
        snapshot=SNAPSHOT,
        grid_zctas=len(study),
        paired_before=int(study.accredited_routes.gt(0).sum()),
        first_pairs=int((study.accredited_routes.eq(0) & study["count"].gt(0)).sum()),
        lost_pairs=int((study.accredited_routes.gt(0) & study["count"].eq(0)).sum()),
        parcels_under_5_pairs=int(study["count"].lt(5).sum()),
        parcels_under_30_pairs=int(study["count"].lt(30).sum()),
        fewer_pairs_than_grid=int((study["count"] < study.accredited_routes).sum()),
        fewer_pairs_and_under_30=int(
            ((study["count"] < study.accredited_routes) & (study["count"] < 30)).sum()
        ),
        comparable_count=int(comparable.sum()),
    )
    if comparable.any():
        delta = gap[comparable]
        drive = (study.accredited - study.median_accredited_minutes).abs()[comparable]
        require(drive.notna().all(), "Missing accredited medians")
        result.update(
            median_abs_accredited_difference_min=round(float(drive.median()), 3),
            p90_abs_accredited_difference_min=round(float(drive.quantile(0.9)), 3),
            accredited_differences_above_five_min=int(drive.gt(5).sum()),
            median_abs_extra_difference_min=round(float(delta.median()), 3),
            p90_abs_extra_difference_min=round(float(delta.quantile(0.9)), 3),
            differences_above_five_min=int(delta.gt(5).sum()),
        )
    (dest / "grid_audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    args = parser.parse_args()
    audit(args.cache, args.dest)
