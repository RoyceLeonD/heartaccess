"""Replay San Francisco's two official extracts and unchanged California graph."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb
import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from blocks import (
    CLINICS,
    ROOT,
    ROUTE_DTYPE,
    SNAPSHOT,
    SOURCES,
    compare_original,
    digest,
    polygons,
    require,
    validate_routes,
    verify_network,
)
from parcels import check_geometry, zipcodes


def load(folder, dataset, prefix, pages, keys, total):
    def meta(name):
        j = json.loads((folder / name).read_text())
        return j["id"], j["rowsUpdatedAt"], j["license"]["name"]

    require(
        meta(dataset + ".json") == meta("after.json")
        and meta("after.json")[0] == dataset,
        "Revision",
    )
    df = pd.concat(
        [pd.read_csv(folder / f"{prefix}{i}.csv", dtype=str) for i in range(pages)],
        ignore_index=True,
    )
    ids = pd.read_csv(folder / "keys.csv", dtype=str)
    require(len(df) == total and df[keys].equals(ids), "Page gap")
    for k in keys:
        require(
            df[k].is_unique and df[k].notna().all(), "Missing or repeated identifier"
        )
    return df


def screen(cache, work, report):
    sf, roll = cache / "sf", cache / "roll"
    for n in ["c5ge-t6pj.count", "after.count"]:
        require(
            int(json.loads((sf / n).read_text())[0]["count"]) == 154742,
            "Planning count",
        )
    require(
        pd.read_csv(roll / "roll-1.csv").iloc[0].tolist() == [211547] * 3, "Roll count"
    )
    s = load(sf, "c5ge-t6pj", "page", 4, ["ludb_id", "mapblklot"], 154742)
    r = load(roll, "wv5m-vpq2", "roll", 5, ["row_id", "parcel_number"], 211547)
    require(
        s.data_as_of.str.startswith("2026-12-09").all()
        and r.closed_roll_year.eq("2025").all()
        and (r.row_id == "2025" + r.parcel_number).all(),
        "Dates",
    )
    report.update(planning_rows=len(s), roll_2025_rows=len(r))

    def keep(data, mask, key):
        report[key] = int(len(data) - mask.sum())
        return data.loc[mask].copy()

    s = keep(
        s,
        s.geography_type.eq("parcel") & s.mapblklot.str.fullmatch("[A-Z0-9]{7,9}"),
        "not_single_or_bad_key",
    )
    s = keep(
        s,
        s.residentia.eq("dwelling") & s.resunits.astype(float).gt(0),
        "not_positive_dwelling",
    )
    s = s.merge(
        r,
        how="left",
        left_on="mapblklot",
        right_on="parcel_number",
        validate="one_to_one",
    )
    s = keep(s, s.row_id.notna(), "no_roll_key")
    s = keep(
        s,
        s.use_definition.isin(["Single Family Residential", "Multi-Family Residential"])
        & s.number_of_units.astype(float).gt(0)
        & s.property_area.astype(float).gt(0)
        & pd.to_numeric(s.year_property_built, errors="coerce").between(1800, 2025),
        "weak_roll_evidence",
    )
    s["lon_e6"] = (s.centroid_1.astype(float) * 1e6).round().astype("int32")
    s["lat_e6"] = (s.centroid_l.astype(float) * 1e6).round().astype("int32")
    geom = sh.from_wkt(s.the_geom.values)
    cty = work / "nat/raw/counties.zip"
    require(
        digest(cty)
        == "da4051717caec55c75e3748c3608c2a3dbde8d1ff401bbaf4f952e3c3fb63ef1",
        "County",
    )
    county = gp.read_file(cty, where="GEOID='06075'").to_crs(4326).geometry.item()
    sh.prepare(county)
    pts = sh.points(s.lon_e6 / 1e6, s.lat_e6 / 1e6)
    valid = sh.is_valid(geom) & (sh.area(geom) > 0)
    report["invalid_in_screen"] = int((~valid).sum())
    s = keep(
        s,
        valid & sh.contains(geom, pts) & sh.contains(county, pts),
        "geometry_or_county",
    )
    xy = ["lon_e6", "lat_e6"]
    s = keep(s, ~s.duplicated(xy, keep=False), "shared_point")
    path = str(
        ROOT / "build/research" / SNAPSHOT / "parcels/state=CA/source=*/*.parquet"
    )
    with duckdb.connect(config={"threads": 3}) as con:
        con.register("cand", s[xy])
        n = con.execute(
            "select count(*) from read_parquet(?) where county_fips='06075'", [path]
        ).fetchone()[0]
        require(n == 0, "County represented")
        dup = con.execute(
            """select * from cand join read_parquet(?) on
            round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6""",
            [path],
        ).df()
        require(dup.empty, "Published duplicate")
    s = s.reset_index(drop=True)
    s["zcta"] = zipcodes(s, work)
    s = keep(s, s.zcta.notna(), "no_zcta")
    return s[
        [
            "ludb_id",
            "mapblklot",
            "row_id",
            "use_definition",
            "resunits",
            "number_of_units",
            *xy,
            "zcta",
        ]
    ].reset_index(drop=True)


def run(cache, work, bounds, dest):
    verify_network(work, "california")
    report = {"snapshot": SNAPSHOT, "county": "06075"}
    s = screen(cache, work, report)
    print(report, len(s), flush=True)
    base = pd.read_parquet(work / "block/results/CA.parquet").set_index("block_id")
    require(
        len(base) == 377384
        and base.index.is_unique
        and base.housing_units.sum() == 14392140,
        "Baseline",
    )
    with tempfile.TemporaryDirectory(dir=cache) as td:
        xy = Path(td).resolve() / "sf.xy"
        with xy.open("wb") as out:
            for frame in [base, s]:
                frame[["lon_e6", "lat_e6"]].to_numpy(dtype="<i4").tofile(out)
        subprocess.run(
            [str(ROOT / "build/bin/assign"), "california", str(xy)],
            cwd=work,
            env=dict(os.environ, OMP_NUM_THREADS="4"),
            check=True,
        )
        routes = np.fromfile(str(xy) + ".routes", dtype=ROUTE_DTYPE)
    clinics = pd.read_csv(CLINICS)
    require(len(routes) == len(base) + len(s), "Route count")
    validate_routes(routes, clinics)
    compare_original(base, routes[: len(base)])
    result = routes[len(base) :]
    check_geometry(s, result, clinics)
    s = s.join(pd.DataFrame(result))
    archive = bounds / "CA.zip"
    require(
        digest(archive) == pd.read_csv(SOURCES).set_index("state").loc["CA", "sha256"],
        "Blocks",
    )
    county = base[base.index.str.startswith("06075")]
    ids, geom = polygons(archive, county)
    i, j = sh.STRtree(geom).query(
        sh.points(s.lon_e6 / 1e6, s.lat_e6 / 1e6), predicate="within"
    )
    require(len(set(i)) == len(i), "Ambiguous block")
    s.loc[i, "block_id"] = ids[j]
    s["housing_units"] = s.block_id.map(county.housing_units)
    report.update(
        records=len(s),
        status=s.status.value_counts().to_dict(),
        zctas=s.zcta.nunique(),
        no_positive_housing_block=int(s.block_id.isna().sum()),
        different_block_zcta=int(
            (s.block_id.notna() & s.zcta.ne(s.block_id.map(county.zcta))).sum()
        ),
        gap_p50_p95_m=s.loc[s.status != 2, "road_gap_m"].quantile([0.5, 0.95]).tolist(),
        replay_blocks=len(base),
    )
    s.to_parquet(cache / "sf.parquet", compression="zstd", index=False)
    grid = pd.read_csv(
        ROOT / "datasets/access/grid" / SNAPSHOT / "zip/pacific.csv",
        dtype={"zcta": str},
    )
    grid = grid.query("state=='CA'").set_index("zcta")
    s["minutes"] = s.accredited_seconds.where(s.status.eq(0)) / 60
    stats = s.groupby("zcta").minutes.agg(["size", "count", "median"])
    stats = stats.join(
        grid[
            [
                "sample_cells",
                "accredited_routes",
                "median_accredited_minutes",
                "parcel_records",
            ]
        ]
    )
    stats["delta_min"] = stats["median"] - stats.median_accredited_minutes
    stats.round(4).to_csv(dest / "sf_grid.csv")
    report.update(
        grid_overlap=int(stats.sample_cells.notna().sum()),
        fewer_pairs=int((stats["count"] < stats.accredited_routes).sum()),
    )
    (dest / "sf.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
