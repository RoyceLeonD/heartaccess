"""Contains information licensed under the Open Geo-Spatial Data License – Will County.
Independent snapshot only. Never mix vintages or include staff fields.
"""

import json
import sys
import zipfile
from pathlib import Path

import duckdb
import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, digest, require, verify_network
from macomb03 import geography, grid, route
from scc04 import XY, matches

URL = "https://webapp.willcountyillinois.com/WebsiteDataStore/WillCounty_Tax_Map_Parcels_LY.zip"
SHA = "e736e7da9ac655f99b5318f4cb23f3824eb9487c7dc59c8adb28b711f1d7b842"
BBOX = (-88.4, 41.14, -87.4, 41.83)


def project(archive, cache):
    require(digest(archive) == SHA, "New snapshot needs new inventory")
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None, "CRC failure")
        prefix = "WillCounty_Tax_Map_Parcels_LY_11202026"
        with z.open(prefix + ".dbf") as f:
            dbf = int.from_bytes(f.read(8)[4:], "little")
        require(
            (z.getinfo(prefix + ".shx").file_size - 100) == 8 * dbf and dbf == 284164,
            "Inventory",
        )
        (cache / "WillCountyOpenGISDataLic.pdf").write_bytes(
            z.read("WillCountyOpenGISDataLic.pdf")
        )
    d = gp.read_file(archive, columns=["PIN", "SUBTYPE", "Globalid"])
    require(len(d) == dbf and d.crs.to_epsg() == 3435, "Incomplete snapshot")
    d.to_parquet(cache / "will_source.parquet", compression="zstd")


def keys(d, stats):
    dup = d.PIN.duplicated(keep=False)
    valid = d.PIN.str.fullmatch("[0-9]{16}", na=False) & d.PIN.ne("0" * 16)
    stats.update(
        duplicate_pin_rows=int(dup.sum()),
        invalid_pin=int((~valid).sum()),
        other_subtypes=int(d.SUBTYPE.ne(0).sum()),
    )
    return (valid & ~dup & d.SUBTYPE.eq(0)).to_numpy(dtype=bool)


def run(cache, work, bounds, dest):
    verify_network(work, "illinois")
    d = gp.read_parquet(cache / "will_source.parquet")
    require(
        len(d) == d.Globalid.str.upper().nunique() == 284164
        and d.Globalid.str.fullmatch(r"\{[0-9A-Fa-f-]{36}\}", na=False).all(),
        "Keys",
    )
    stats = {
        "url": URL,
        "sha256": SHA,
        "export": "2026-11-20",
        "rows": len(d),
        "globalids": d.Globalid.nunique(),
        "pins": d.PIN.nunique(),
    }
    valid = sh.is_valid(d.geometry.to_numpy())
    g = d.to_crs(4326).geometry.to_numpy()
    g[~valid] = None
    d = pd.DataFrame(d.drop(columns="geometry"))
    with np.load(work / "nat/building/illinois.npz") as a:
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
        matches(d, g, ways, stats, keys), g, work, bounds, stats, "IL", "17197", BBOX
    )
    cand.to_parquet(cache / "will_screen.parquet", compression="zstd")
    s = cand[cand.county_ok & cand.zip_ok & cand.block_ok].reset_index(drop=True)
    path = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3, "memory_limit": "800MB"}) as c:
        c.register("pending", s[XY])
        p = str(path / "state=IL/source=*/*.parquet")
        require(
            c.execute(
                "select count(*) from read_parquet(?) where county_fips='17197'", [p]
            ).fetchall()[0][0]
            == 0,
            "County baseline changed",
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
        s.PIN.is_unique and s.way.is_unique and not s.duplicated(XY).any(), "Duplicate"
    )
    print(stats, len(s), flush=True)
    s = route(work, cache, s, stats, "IL")
    s.to_parquet(cache / "will.parquet", compression="zstd", index=False)
    stats.update(
        records=len(s),
        status=s.status.value_counts().to_dict(),
        zctas=s.zcta.nunique(),
        new_national=len(set(s.zcta) - seen),
        new_with_pairs=len(set(s[s.status == 0].zcta) - seen),
        gap_p50_p95_m=s.road_gap_m.quantile([0.5, 0.95]).tolist(),
        tags=s.tag.value_counts().to_dict(),
    )
    grid(s, dest, stats, "IL", "east-north-central", "will_grid.csv")
    (dest / "will.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 5:
        project(args.pop(), args[0])
    run(*args)
