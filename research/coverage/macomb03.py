"""Screen the complete Macomb assessor layer and replay both destinations."""

import gzip
import hashlib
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
    require,
    validate_routes,
    verify_network,
)
from macomb_intake import FIELDS, ITEM, URL
from parcels import check_geometry

XY = ["lon_e6", "lat_e6"]
FIPS = "26099"
BBOX = (-83.25, 42.37, -82.37, 43.01)


def source(raw):
    meta = json.loads((raw / "source.json").read_text())
    require(
        meta == json.loads((raw / "complete.json").read_text())
        and meta["url"] == URL
        and meta["item"] == ITEM,
        "Incomplete acquisition",
    )
    require(
        meta["revision"]["lastEditDate"] == 1795890980115 and meta["count"] == 333069,
        "Wrong date or inventory",
    )
    records = []
    shapes = []
    pages = sorted(raw.glob("*.json.gz"))
    for p in pages:
        data = json.loads(gzip.decompress(p.read_bytes()))
        fs = data["features"]
        require(
            not data.get("exceededTransferLimit")
            and all(set(f["properties"]) == set(FIELDS) for f in fs),
            "Bad page",
        )
        records.extend(f["properties"] for f in fs)
        shapes.append(
            sh.from_geojson(
                [json.dumps(f["geometry"]) if f.get("geometry") else None for f in fs],
                on_invalid="ignore",
            )
        )
    d = pd.DataFrame(records)
    ids = np.sort(d.OBJECTID.to_numpy(dtype="<i8"))
    require(
        len(ids) == d.OBJECTID.nunique() == meta["count"]
        and hashlib.sha256(ids.tobytes()).hexdigest() == meta["oid_sha256_le64"],
        "Inventory mismatch",
    )
    meta["pages"] = len(pages)
    return d, np.concatenate(shapes), meta


def matches(d, g, ways, stats):
    valid = sh.is_valid(g) & (sh.area(g) > 0) & np.isin(sh.get_type_id(g), [3, 6])
    stats["invalid_geometry"] = int((~valid).sum())
    g[~valid] = None
    for k, regex in [
        ("GlobalID", r"[A-F0-9]{8}-(?:[A-F0-9]{4}-){3}[A-F0-9]{12}"),
        ("TAX_ID", r"\d{2}-\d{2}-\d{3}-\d{3}"),
    ]:
        key = d[k].astype("string").str.strip().str.upper()
        dup = key.duplicated(keep=False)
        ok = key.str.fullmatch(regex, na=False) & key.str.replace(
            "-", "", regex=False
        ).str.strip("0").ne("").fillna(False)
        stats[k + "_invalid"] = int((~ok).sum())
        stats[k + "_duplicate_rows"] = int(dup.sum())
        valid &= (ok & ~dup).to_numpy(dtype=bool)
    tree = sh.STRtree(g)
    # Test against all valid shapes including those with a bad key.
    pts = sh.points(ways.lon_e6 / 1e6, ways.lat_e6 / 1e6)
    i, j = tree.query(pts, predicate="intersects")
    unique = np.bincount(i, minlength=len(pts))[i] == 1
    stats["ambiguous_hits"] = int(np.unique(i[~unique]).size)
    inside = (
        unique
        & sh.contains(g[j], pts[i])
        & sh.contains_xy(g[j], ways.x.to_numpy()[i], ways.y.to_numpy()[i])
    )
    stats["unique_interior_ways"] = int(inside.sum())
    ix = inside & valid[j]
    cand = ways.iloc[i[ix]].copy()
    cand["row"] = j[ix]
    cand = cand.sort_values("way").drop_duplicates("row").set_index("row")
    stats["lots_with_building_and_key"] = len(cand)
    cand = cand[~cand.duplicated(XY, keep=False) & ~cand.way.duplicated(keep=False)]
    return cand.join(d, validate="one_to_one").sort_index()


def geography(cand, g, work, bounds, stats, state="MI", fips=FIPS, box=BBOX):
    x = work / "nat/raw/counties.zip"
    z = bounds / "zcta.zip"
    b = bounds / (state + ".zip")
    require(
        digest(x) == "da4051717caec55c75e3748c3608c2a3dbde8d1ff401bbaf4f952e3c3fb63ef1",
        "County file",
    )
    require(
        digest(z) == "e87129634eefe8719ef06ce4cfdf6588520be2e359360e590aaae90e4afb1911",
        "ZCTA",
    )
    require(
        digest(b) == pd.read_csv(SOURCES).set_index("state").loc[state, "sha256"],
        "Blocks",
    )
    county = gp.read_file(x, where=f"GEOID='{fips}'").to_crs(4326).geometry.item()
    sh.prepare(county)
    pts = sh.points(cand.lon_e6 / 1e6, cand.lat_e6 / 1e6)
    cand["county_ok"] = sh.contains(county, pts) & sh.covers(county, g[cand.index])
    for name, path, field, cols in [
        ("zcta", z, "ZCTA5CE20", []),
        ("block_id", b, "GEOID20", ["HOUSING20"]),
    ]:
        areas = gp.read_file(path, columns=[field] + cols, bbox=box).to_crs(4326)
        geoms = areas.geometry.to_numpy()
        i, j = sh.STRtree(geoms).query(pts, predicate="within")
        unique = (np.bincount(i, minlength=len(cand))[i] == 1) & sh.is_valid(geoms[j])
        i, j = i[unique], j[unique]
        cand.loc[cand.index[i], name] = areas[field].to_numpy()[j]
        if name == "zcta":
            sh.prepare(geoms)
            cand["zip_ok"] = False
            cand.loc[cand.index[i], "zip_ok"] = sh.covers(geoms[j], g[cand.index[i]])
        else:
            cand.loc[cand.index[i], "housing_units"] = areas.HOUSING20.to_numpy()[j]
    cand["block_ok"] = cand.block_id.str.startswith(
        fips, na=False
    ) & cand.housing_units.gt(0)
    for k in ["county_ok", "zip_ok", "block_ok"]:
        stats["failed_" + k] = int((~cand[k]).sum())
    stats["unassigned_zcta"] = int(cand.zcta.isna().sum())
    stats["zero_housing"] = int(cand.housing_units.eq(0).sum())
    return cand


def route(work, cache, s, stats, state="MI"):
    src = pd.read_csv(SOURCES).set_index("state").loc[state]
    base = pd.read_parquet(work / f"block/results/{state}.parquet").set_index(
        "block_id"
    )
    require(
        base.index.is_unique
        and len(base) == int(src.with_housing)
        and base.housing_units.sum() == int(src.housing_units),
        "Baseline",
    )
    require(
        (base.loc[s.block_id].housing_units.values == s.housing_units.values).all(),
        "Block mismatch",
    )
    require(
        (base.loc[s.block_id].zcta.values == s.zcta.values).all(), "Block ZIP mismatch"
    )
    with tempfile.TemporaryDirectory(dir=cache) as td:
        xy = Path(td).resolve() / "test.xy"
        with xy.open("wb") as f:
            for frame in [base, s]:
                frame[XY].to_numpy(dtype="<i4").tofile(f)
        subprocess.run(
            [str(ROOT / "build/bin/assign"), src.slug, str(xy)],
            check=True,
            cwd=work,
            env=dict(os.environ, OMP_NUM_THREADS="4"),
        )
        r = np.fromfile(str(xy) + ".routes", dtype=ROUTE_DTYPE)
    require(len(r) == len(base) + len(s), "Wrong row count")
    clinics = pd.read_csv(CLINICS)
    validate_routes(r, clinics)
    compare_original(base, r[: len(base)])
    r = r[len(base) :]
    check_geometry(s, r, clinics)
    stats["baseline_replayed"] = len(base)
    s = s.join(pd.DataFrame(r))
    for side in ["clinic", "accredited"]:
        miss = s[side + "_id"].eq(0)
        for k in ["_id", "_meters", "_seconds"]:
            s[side + k] = s[side + k].astype("UInt32").mask(miss)
    s["road_gap_m"] = s.road_gap_m.astype("UInt16").mask(s.status.eq(2))
    require(s.accredited_seconds.notna().equals(s.status.eq(0)), "Missing pair")
    return s


def grid(s, dest, stats, state="MI", region="east-north-central", filename="grid.csv"):
    base = pd.read_csv(
        ROOT / "datasets/access/grid" / SNAPSHOT / f"zip/{region}.csv",
        dtype={"zcta": str},
    )
    grid = base[base.state.eq(state)].set_index("zcta")
    a = s.groupby("zcta").accredited_seconds.agg(["size", "count", "median"])
    a["median"] = a["median"] / 60
    a = a.join(grid[["sample_cells", "accredited_routes", "median_accredited_minutes"]])
    a["fewer"] = a["count"] < a.accredited_routes
    a["delta_min"] = a["median"] - a.median_accredited_minutes
    a.loc[a["count"] < 5, ["median", "delta_min"]] = np.nan
    stats.update(
        grid_overlap=int(a.sample_cells.notna().sum()),
        fewer_pairs=int(a.fewer.sum()),
        thin_grid_replacements=int((a["count"].lt(30) & a.sample_cells.notna()).sum()),
    )
    a.round(4).to_csv(dest / filename)


def run(cache, work, bounds, dest):
    verify_network(work, "michigan")
    d, g, stats = source(cache / "raw")
    print(stats, flush=True)
    with np.load(work / "nat/building/michigan.npz") as a:
        keep = (
            (a["x"] > BBOX[0])
            & (a["x"] < BBOX[2])
            & (a["y"] > BBOX[1])
            & (a["y"] < BBOX[3])
            & (a["kind"] != "dormitory")
        )
        ways = pd.DataFrame(
            {
                k: a[v][keep]
                for k, v in [("x", "x"), ("y", "y"), ("way", "ids"), ("tag", "kind")]
            }
        )
    ways[XY] = np.rint(ways[["x", "y"]] * 1e6).astype("int32")
    cand = geography(matches(d, g, ways, stats), g, work, bounds, stats)
    cand.to_parquet(cache / "screen.parquet", compression="zstd")
    s = cand[cand.county_ok & cand.zip_ok & cand.block_ok].reset_index(drop=True)
    path = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3, "memory_limit": "800MB"}) as c:
        c.register("pending", s[XY])
        p = str(path / "state=MI/source=*/*.parquet")
        require(
            c.execute(
                "select count(*) from read_parquet(?) where county_fips='26099'", [p]
            ).fetchone()[0]
            == 0,
            "Already present",
        )
        dup = c.execute(
            "select distinct lon_e6,lat_e6 from pending join read_parquet(?) on round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6",
            [p],
        ).df()
        seen = set(
            c.execute(
                "select distinct zcta from read_parquet(?)",
                [str(path / "state=*/source=*/*.parquet")],
            )
            .df()
            .zcta
        )
    stats["published_collisions"] = len(dup)
    s = s[
        ~pd.MultiIndex.from_frame(s[XY]).isin(pd.MultiIndex.from_frame(dup))
    ].reset_index(drop=True)
    require(
        s.TAX_ID.is_unique
        and s.GlobalID.is_unique
        and s.way.is_unique
        and not s.duplicated(XY).any(),
        "Duplicate",
    )
    print(stats, len(s), flush=True)
    s = route(work, cache, s, stats)
    s.to_parquet(cache / "macomb.parquet", compression="zstd", index=False)
    stats.update(
        records=len(s),
        status=s.status.value_counts().to_dict(),
        zctas=s.zcta.nunique(),
        new_national=len(set(s.zcta) - seen),
        new_with_pairs=len(set(s[s.status == 0].zcta) - seen),
        gap_p50_p95_m=s.road_gap_m.quantile([0.5, 0.95]).tolist(),
        tags=s.tag.value_counts().to_dict(),
    )
    grid(s, dest, stats)
    (dest / "macomb.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
