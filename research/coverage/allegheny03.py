"""Quarantined Allegheny sensitivity cohort. Local projected centroids only."""

import json
import sys
from pathlib import Path

import duckdb
import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, digest, require, verify_network
from macomb03 import XY, geography, grid, route


def residential(df):
    return (
        df.CLASSDESC.eq("RESIDENTIAL")
        & df.USEDESC.isin(["SINGLE FAMILY", "TWO FAMILY", "THREE FAMILY", "ROWHOUSE"])
        & df.YEARBLT.between(1800, 2026)
        & df.FINISHEDLIVINGAREA.gt(0)
        & df.has_number
    )


def run(cache, work, bounds, dest):
    verify_network(work, "pennsylvania")
    folder = cache / "allegheny"
    info = json.loads((folder / "inventory.json").read_text())
    api = pd.concat(
        [pd.read_parquet(p) for p in sorted(folder.glob("*.parquet"))],
        ignore_index=True,
    )
    require(
        len(api) == info["rows"] == 584996
        and api._id.is_unique
        and api._id.is_monotonic_increasing,
        "Roll mismatch",
    )
    z = folder / "boundaries.zip"
    require(
        digest(z) == "3c0464bee02ce0eb5c09187706f70815915866b069c78d4ae76a8a0513581c53",
        "Boundary archive",
    )
    parcel = gp.read_file(z, columns=["PIN", "GlobalID"], use_arrow=True)
    n = json.loads((cache / "leads/pasdacsv.json").read_text())["result"]["total"]
    require(
        len(parcel) == n == 587066
        and parcel.crs.to_epsg() == 2272
        and parcel.GlobalID.notna().all()
        and parcel.GlobalID.is_unique,
        "Geometry inventory",
    )
    valid = parcel.geometry.is_valid & ~parcel.is_empty & parcel.area.gt(0)
    good = parcel.PIN.str.fullmatch(r"[A-Z0-9]{16}", na=False) & ~parcel.PIN.duplicated(
        keep=False
    )
    stats = {
        "disposition": "quarantine",
        "shape_count": len(parcel),
        "roll": info,
        "invalid_geometry": int((~valid).sum()),
        "nonunique_or_bad_pin": int((~good).sum()),
    }
    eligible = api[
        api.PARID.notna() & ~api.PARID.duplicated(keep=False) & residential(api)
    ].copy()
    stats["residential_roll"] = len(eligible)
    d = (
        parcel.loc[valid & good]
        .merge(eligible, left_on="PIN", right_on="PARID", validate="1:1")
        .reset_index(drop=True)
    )
    stats["matched"] = len(d)
    stats["unmatched_screened_roll"] = len(eligible) - len(d)
    centers = d.centroid.to_crs(4326)
    d["lon_e6"] = np.rint(centers.x * 1e6).astype("int32")
    d["lat_e6"] = np.rint(centers.y * 1e6).astype("int32")
    pts = gp.GeoSeries(sh.points(d.lon_e6 / 1e6, d.lat_e6 / 1e6), crs=4326).to_crs(2272)
    i, _j = sh.STRtree(parcel.geometry.to_numpy()[valid]).query(
        pts.to_numpy(), predicate="intersects"
    )
    unique = np.bincount(i, minlength=len(d)) == 1
    g = d.geometry.to_crs(4326).to_numpy()
    good = (
        unique
        & sh.contains_xy(g, d.lon_e6 / 1e6, d.lat_e6 / 1e6)
        & sh.is_valid(g)
        & ~d.duplicated(XY, keep=False)
    )
    stats["ambiguous_outside_or_shared"] = int((~good).sum())
    d = pd.DataFrame(d.loc[good, ["PIN", "GlobalID", "_id", "USEDESC", *XY]])
    d = geography(
        d, g, work, bounds, stats, "PA", "42003", (-80.42, 40.1, -79.6, 40.74)
    )
    d.to_parquet(cache / "pa_screen.parquet", compression="zstd")
    s = d[d.county_ok & d.zip_ok & d.block_ok].reset_index(drop=True)
    path = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3, "memory_limit": "800MB"}) as c:
        c.register("pending", s[["PIN", *XY]])
        pa = str(path / "state=PA/source=*/*.parquet")
        collisions = c.execute(
            """select distinct PIN from pending join read_parquet(?) on
            round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6
            union select distinct PIN from pending join read_parquet(?) on
            parcel_id=PIN where county_fips='42003'""",
            [pa, pa],
        ).df()
        seen = set(
            c.execute(
                "select distinct zcta from read_parquet(?)",
                [str(path / "state=*/source=*/*.parquet")],
            )
            .df()
            .zcta
        )
    stats["published_collisions"] = len(collisions)
    s = s[~s.PIN.isin(collisions.PIN)].reset_index(drop=True)
    require(s.PIN.is_unique and not s.duplicated(XY).any(), "Duplicate")
    print(stats, len(s), flush=True)
    s = route(work, cache, s, stats, "PA")
    s.to_parquet(cache / "pa_trial.parquet", index=False, compression="zstd")
    stats.update(
        records=len(s),
        status=s.status.value_counts().to_dict(),
        zctas=s.zcta.nunique(),
        new_national=len(set(s.zcta) - seen),
        new_with_pairs=len(set(s.loc[s.status.eq(0), "zcta"]) - seen),
        gap_p50_p95_m=s.road_gap_m.quantile([0.5, 0.95]).tolist(),
    )
    grid(s, dest, stats, "PA", "middle-atlantic", "pa_grid.csv")
    (dest / "allegheny.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
