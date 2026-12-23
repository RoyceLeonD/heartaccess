"""Separate a strict geographic subset from county-screened research candidates."""

import json
import sys
from pathlib import Path

import duckdb
import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, digest, require


def run(cache, work, bounds, dest):
    s = pd.read_parquet(cache / "sf.parquet")
    t = pd.concat(
        [
            pd.read_csv(f, dtype=str, usecols=["mapblklot", "the_geom"])
            for f in sorted((cache / "sf").glob("page*.csv"))
        ]
    )
    g = sh.from_wkt(t.set_index("mapblklot").loc[s.mapblklot].the_geom.values)
    xy = sh.points(s.lon_e6 / 1e6, s.lat_e6 / 1e6)
    b = (-122.56, 37.68, -122.30, 37.87)
    z = work / "nat/raw/tl_2025_us_zcta520.zip"
    require(
        digest(z) == "e87129634eefe8719ef06ce4cfdf6588520be2e359360e590aaae90e4afb1911",
        "ZCTA",
    )
    areas = gp.read_file(z, bbox=b, columns=["ZCTA5CE20"]).to_crs(4326)
    i, j = sh.STRtree(areas.geometry.values).query(xy, predicate="within")
    require(
        len(i) == len(s) == len(np.unique(i))
        and (areas.ZCTA5CE20.values[j] == s.zcta.values[i]).all(),
        "ZCTA disagreement",
    )
    county = (
        gp.read_file(work / "nat/raw/counties.zip", where="GEOID='06075'")
        .to_crs(4326)
        .geometry.item()
    )
    sh.prepare(county)
    s["county_contained"] = sh.covers(county, g)
    s["zip_contained"] = False
    sh.prepare(areas.geometry.values)
    for k, region in enumerate(areas.geometry.values):
        ix = i[j == k]
        s.loc[ix, "zip_contained"] = sh.covers(region, g[ix])
    blocks = gp.read_file(
        bounds / "CA.zip", bbox=b, columns=["GEOID20", "HOUSING20"]
    ).to_crs(4326)
    i, j = sh.STRtree(blocks.geometry.values).query(xy, predicate="within")
    require(len(i) == len(s) == len(np.unique(i)), "Missing or multiple blocks")
    s.loc[i, "all_block"] = blocks.GEOID20.values[j]
    s["county_agrees"] = s.all_block.str.startswith("06075")
    require(
        (s.block_id.isna() | s.block_id.eq(s.all_block)).all(), "Block disagreement"
    )
    s["positive"] = s.all_block.map(blocks.set_index("GEOID20").HOUSING20).gt(0)
    require(
        (s.positive & s.county_agrees).equals(s.block_id.notna()), "Housing discrepancy"
    )
    s["strict"] = s.positive & s.county_agrees & s.county_contained & s.zip_contained
    s[
        [
            "mapblklot",
            "strict",
            "county_contained",
            "zip_contained",
            "positive",
            "county_agrees",
            "all_block",
        ]
    ].to_parquet(cache / "flags.parquet", index=False)
    with duckdb.connect(config={"threads": 3}) as c:
        seen = set(
            c.execute(
                "select distinct zcta from read_parquet(?)",
                [
                    str(
                        ROOT
                        / "build/research"
                        / SNAPSHOT
                        / "parcels/state=*/source=*/*.parquet"
                    )
                ],
            )
            .df()
            .zcta
        )
    a = s[s.strict]
    pairs = a.status.eq(0)
    grid = pd.read_csv(dest / "sf_grid.csv", dtype={"zcta": str}).set_index("zcta")
    grid["strict_pairs"] = (
        a[pairs].groupby("zcta").size().reindex(grid.index, fill_value=0)
    )
    grid["strict_median"] = a[pairs].groupby("zcta").accredited_seconds.median() / 60
    grid.loc[grid["count"] < 5, ["median", "delta_min"]] = np.nan
    grid.loc[grid.strict_pairs < 5, "strict_median"] = np.nan
    export = a.copy()
    for side in ["clinic", "accredited"]:
        missing = export[side + "_id"].eq(0)
        for suffix in ["_id", "_seconds", "_meters"]:
            k = side + suffix
            export[k] = export[k].astype("UInt32").mask(missing)
    export["road_gap_m"] = export.road_gap_m.astype("UInt16").mask(export.status.eq(2))
    require(export.accredited_seconds.notna().equals(pairs), "Missing routes")
    export.to_parquet(cache / "strict.parquet", index=False, compression="zstd")
    grid.round(4).to_csv(dest / "sf_grid.csv")
    result = {
        "county_disagreement": int((~s.county_agrees).sum()),
        "unique_interior_zcta": len(s),
        "cross_county": int((~s.county_contained).sum()),
        "cross_zcta": int((~s.zip_contained).sum()),
        "zero_housing": int((~s.positive).sum()),
        "strict": len(a),
        "strict_paired": int(pairs.sum()),
        "strict_zctas": a.zcta.nunique(),
        "net_new_zctas": len(set(a.zcta) - seen),
        "strict_fewer": grid.index[grid.strict_pairs < grid.accredited_routes].tolist(),
    }
    (dest / "boundary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
