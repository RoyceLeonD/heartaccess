"""Screen the complete Santa Clara parcel layer and replay both destinations."""

import gzip
import hashlib
import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import shapely as sh
from blocks import (
    ROOT,
    SNAPSHOT,
    require,
    verify_network,
)
from macomb03 import geography, grid, route
from scc_intake04 import FIELDS, ITEM, URL

XY = ["lon_e6", "lat_e6"]
FIPS = "06085"
BBOX = (-122.30, 36.78, -121.15, 37.56)


def source(raw):
    meta = json.loads((raw / "source.json").read_text())
    require(
        meta == json.loads((raw / "complete.json").read_text())
        and meta["url"] == URL
        and meta["item"] == ITEM,
        "Incomplete acquisition",
    )
    require(
        meta["revision"]["lastEditDate"] == 1797608888843 and meta["count"] == 505060,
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
    ids = np.sort(d.OBJECTID_1.to_numpy(dtype="<i8"))
    require(
        len(ids) == d.OBJECTID_1.nunique() == meta["count"]
        and hashlib.sha256(ids.tobytes()).hexdigest() == meta["oid_sha256_le64"],
        "Inventory mismatch",
    )
    meta["pages"] = len(pages)
    return d, np.concatenate(shapes), meta


def usable_keys(d, stats):
    key = d.APN.astype("string").str.strip()
    dup = key.duplicated(keep=False) & key.notna()
    good = key.str.fullmatch(r"[0-9]{8}", na=False) & key.ne("00000000").fillna(False)
    same = key.eq(
        d.APNdashed.astype("string").str.replace("-", "", regex=False)
    ).fillna(False)
    year = (
        pd.to_numeric(d.Year_Built, errors="coerce").between(1800, 2026).fillna(False)
    )
    stats.update(
        invalid_apn=int((~good).sum()),
        repeated_nonnull_apn=int(dup.sum()),
        dashed_mismatch=int((good & ~same).sum()),
        invalid_year=int((~year).sum()),
    )
    return (good & same & ~dup & year).to_numpy(dtype=bool)


def matches(d, g, ways, stats, validate_keys=usable_keys):
    valid = sh.is_valid(g) & (sh.area(g) > 0) & np.isin(sh.get_type_id(g), [3, 6])
    stats["invalid_geometry"] = int((~valid).sum())
    g[~valid] = None
    valid &= validate_keys(d, stats)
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


def run(cache, work, bounds, dest):
    verify_network(work, "california")
    d, g, stats = source(cache / "sc")
    print(stats, flush=True)
    with np.load(work / "nat/building/california.npz") as a:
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
    cand = geography(
        matches(d, g, ways, stats), g, work, bounds, stats, "CA", FIPS, BBOX
    )
    cand.to_parquet(cache / "screen.parquet", compression="zstd")
    s = cand[cand.county_ok & cand.zip_ok & cand.block_ok].reset_index(drop=True)
    path = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3, "memory_limit": "800MB"}) as c:
        c.register("pending", s[XY])
        p = str(path / "state=CA/source=*/*.parquet")
        old = c.execute(
            "select longitude::double x,latitude::double y,parcel_id from read_parquet(?) where county_fips='06085'",
            [p],
        ).df()
        require(len(old) == 11, "County baseline changed")
        _ix, j = sh.STRtree(g).query(sh.points(old.x, old.y), predicate="intersects")
        reject = set(d.iloc[j].APN) | set(
            old.parcel_id.str.replace("-", "", regex=False)
        )
        stats["prior_point_or_id_overlap"] = int(s.APN.isin(reject).sum())
        s = s[~s.APN.isin(reject)].copy()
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
        s.APN.is_unique
        and s.OBJECTID_1.is_unique
        and s.way.is_unique
        and not s.duplicated(XY).any(),
        "Duplicate",
    )
    print(stats, len(s), flush=True)
    s = route(work, cache, s, stats, "CA")
    s.to_parquet(cache / "scc.parquet", compression="zstd", index=False)
    stats.update(
        records=len(s),
        status=s.status.value_counts().to_dict(),
        zctas=s.zcta.nunique(),
        new_national=len(set(s.zcta) - seen),
        new_with_pairs=len(set(s[s.status == 0].zcta) - seen),
        gap_p50_p95_m=s.road_gap_m.quantile([0.5, 0.95]).tolist(),
        tags=s.tag.value_counts().to_dict(),
    )
    grid(s, dest, stats, "CA", "pacific")
    (dest / "scc.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
