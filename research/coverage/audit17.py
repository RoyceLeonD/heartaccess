"""Compare grid support across overlapping private parcel trials. Never replace grid rows."""

import json, sys
from pathlib import Path
import pandas as pd
from blocks import require
from macomb03 import XY
from grid07 import cells, released
from grid08 import compare, total


def audit(folder, work, dest):
    root = folder / "p17"
    old = pd.read_parquet(folder / "p1/cache/parcel/trial-parcels.parquet")
    grids = released(work, "TX")
    grids = grids[grids.route_status.eq("both")]
    prior = pd.read_parquet(folder / "p15/lot.parquet")
    require(len(prior) == 40242, "Brazoria")

    def pts(a):
        return a.loc[a.status.eq(0), ["zcta", *XY]]

    observed = old[XY]
    report = {}
    for place, p, fips in [
        ("galveston", root, "48167"),
        ("bell", root / "bell", "48027"),
    ]:
        v = pd.read_parquet(p / "additional.parquet")
        q = pd.read_parquet(p / (place + ".parquet"))
        require(
            v.key.is_unique
            and v.secondary.is_unique
            and v.block_id.str.startswith(fips).all()
            and not v.duplicated(XY).any(),
            "Keys",
        )
        require(
            v[XY].merge(observed, on=XY).empty and v[XY].merge(prior[XY], on=XY).empty,
            "Overlap",
        )
        observed = pd.concat([observed, v[XY]])
        earlier = old[old.county_fips.eq(fips) & old.route_status.eq("both")][
            ["zcta", *XY]
        ]
        grid = grids[grids.zcta.isin(q.zcta)]
        out = dict(
            incremental_status=v.status.value_counts().to_dict(),
            pairs_in_grid_zctas=int(pts(v).zcta.isin(grid.zcta).sum()),
        )
        require(
            v[["pass_screen", "county_ok", "zip_ok", "block_ok", "postal"]].all().all()
            and not v.prior.any(),
            "Exclusion drift",
        )
        require(
            q.set_index("key").loc[v.key].equals(v.set_index("key")),
            "Changed origin or route",
        )
        require(
            not v.key.isin(old[old.county_fips.eq(fips)].parcel_id).any(),
            "Prior identifier",
        )
        pairs = v.status.eq(0)
        for name in ["clinic", "accredited"]:
            require(
                v.loc[pairs, name + "_id"].gt(0).all()
                and v.loc[pairs, name + "_seconds"].ge(0).all()
                and v.loc[pairs, name + "_meters"].ge(0).all(),
                "Missing pair",
            )
        out["near50"] = int((pairs & v.road_gap_m.le(50)).sum())
        out["gap_m"] = v.loc[pairs, "road_gap_m"].quantile([0.5, 0.95]).tolist()
        if place == "bell":
            out["missing_geo_pairs"] = int((pairs & v.GEO_ID.isna()).sum())
            out["exact_area_with_geo_pairs"] = int(
                (pairs & v.equal_area & v.GEO_ID.notna()).sum()
            )
        for k, items in [
            ("increment", [pts(v)]),
            ("supplement", [pts(v), earlier]),
            ("cross_county", [pts(v), earlier, pts(prior)]),
        ]:
            a = cells(pd.concat(items, ignore_index=True))
            rows = pd.DataFrame(
                [
                    dict(zcta=z, **compare(g, a[a.zcta.eq(z)], {fips}))
                    for z, g in grid.groupby("zcta")
                ]
            )
            out[k] = total(rows)
            rows.to_csv(dest / f"{place}_{k}.csv", index=False)
        report[place] = out
    (dest / "union.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
