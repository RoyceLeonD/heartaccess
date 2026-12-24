"""Horry independent county footprint screen. This replaces the OSM trial, never append both."""

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, require, verify_network
from county06 import SETTINGS, load, pin_keys
from macomb03 import XY, geography, grid, route
from persistence06 import valid


def intersect(lots, buildings, good, stats):
    # Count ambiguous matches before filtering attributes. Treat invalid envelopes as blockers.
    lv = valid(lots)
    bv = valid(buildings)
    stats.update(invalid_lots=int((~lv).sum()), invalid_principal=int((~bv).sum()))
    lg = lots.copy()
    bg = buildings.copy()
    lg[~lv] = sh.envelope(lg[~lv])
    bg[~bv] = sh.envelope(bg[~bv])
    i, j = sh.STRtree(lg).query(bg, predicate="intersects")
    u = np.bincount(i)[i] == 1
    v = np.bincount(j)[j] == 1
    stats.update(
        multiple_lots=len(np.unique(i[~u])), multiple_buildings=len(np.unique(j[~v]))
    )
    keep = u & v & lv[j] & bv[i] & good[i]
    i, j = i[keep], j[keep]
    inside = sh.contains_properly(lots[j], buildings[i])
    stats.update(not_strictly_contained=int((~inside).sum()))
    i, j = i[inside], j[inside]
    pts = sh.centroid(buildings[i])
    xy = np.rint(sh.get_coordinates(pts) * 1e6).astype("int32")
    rounded = sh.points(xy / 1e6)
    use = sh.contains(buildings[i], pts) & sh.contains(buildings[i], rounded)
    stats.update(outside_after_centroid=int((~use).sum()))
    return i[use], j[use], xy[use]


def compare(s, osm):
    x = s.merge(osm, on="key", suffixes=("_f", "_o"), validate="one_to_one")
    paired = x[x.status_f.eq(0) & x.status_o.eq(0)]
    r = {
        "overlap_lots": len(x),
        "same_block": int(x.block_id_f.eq(x.block_id_o).sum()),
        "both_paired": len(paired),
        "only_county_paired": int((x.status_f.eq(0) & x.status_o.ne(0)).sum()),
        "only_osm_paired": int((x.status_o.eq(0) & x.status_f.ne(0)).sum()),
    }
    for target in ["clinic", "accredited"]:
        r[target + "_switch"] = int(
            paired[target + "_id_f"].ne(paired[target + "_id_o"]).sum()
        )
        for field in ["seconds", "meters"]:
            a = paired[target + "_" + field + "_f"].astype(float) - paired[
                target + "_" + field + "_o"
            ].astype(float)
            r[target + "_" + field] = {
                "bias": round(a.mean(), 4),
                "absolute_p50_p95_p99": a.abs()
                .quantile([0.5, 0.95, 0.99])
                .round(3)
                .tolist(),
            }
    return r


def run(root, work, bounds, dest):
    state, slug, fips, box, region, _ = SETTINGS["horry"]
    verify_network(work, slug)
    meta = json.loads((root / "leads/hc27.json").read_text())
    for col, key in [("FTR_CODE", 1800), ("RuleID", 5)]:
        domain = next(q["domain"] for q in meta["fields"] if q["name"] == col)
        require(
            {"name": "Residential", "code": key} in domain["codedValues"],
            "Changed classification",
        )
    f, b, layer = load(root, "foot", True)
    r = {
        "layer": layer,
        "codes": f.FTR_CODE.value_counts(dropna=False).to_dict(),
        "source": f.SOURCE.value_counts(dropna=False).to_dict(),
        "invalid_total": int((~valid(b)).sum()),
    }
    # Skip auxiliary structures. Preserve all other footprints as possible conflicts.
    idx = ~f.FTR_CODE.isin([1840, 1850, 1870, 1880, 1890, 1899]).to_numpy()
    f = f[idx].reset_index(drop=True)
    b = b[idx]
    good = (
        f.FTR_CODE.eq(1800) & f.RuleID.eq(5) & f.SOURCE.between(1900, 2026)
    ).to_numpy()
    r["residential_rule_and_year"] = int(good.sum())
    print(r, flush=True)
    d, g, _ = load(root, "horry", True)
    roll, _, _ = load(root, "roll", False)
    post, _, _ = load(root, "zip", False)
    mask = pin_keys(d, roll, post, r).fillna(False)
    d["use"] = d.key.map(roll[~roll.key.duplicated(False)].set_index("key").LandUseCode)
    d["date"] = pd.to_datetime(d.EffectiveDate, unit="ms", errors="coerce", utc=True)
    eligible = (
        mask
        & d.use.eq("101")
        & (d.EffectiveDate.isna() | d.date.lt(pd.Timestamp("2026-12-24", tz="UTC")))
    )
    r["key_and_class"] = int(eligible.sum())
    i, j, xy = intersect(g, b, good, r)
    keep = eligible.to_numpy(dtype=bool)[j]
    a = d.iloc[j[keep]].copy()
    a[XY] = xy[keep]
    a[["building_oid", "source_year"]] = f.iloc[i[keep]][
        ["OBJECTID", "SOURCE"]
    ].to_numpy()
    a = a[~a.duplicated(XY, keep=False)].sort_index()
    r["before_boundaries"] = len(a)
    print(r, flush=True)
    a = geography(a, g, work, bounds, r, state, fips, box)
    base = pd.read_parquet(work / "block/results/SC.parquet").set_index("block_id")
    a["zip_agreement"] = a.zcta.eq(a.source_zip) & a.zcta.eq(a.block_id.map(base.zcta))
    r["zip_disagreement"] = int((~a.zip_agreement).sum())
    a.to_parquet(root / "foot_screen.parquet", compression="zstd")
    s = a[a.zip_agreement & a.block_ok & a.county_ok & a.zip_ok].reset_index(drop=True)
    path = str(
        ROOT / "build/research" / SNAPSHOT / "parcels/state=SC/source=*/*.parquet"
    )
    with duckdb.connect(config={"threads": 3}) as con:
        con.register("pending", s[XY])
        require(
            con.execute(
                "select count(*) from read_parquet(?) where county_fips=?", [path, fips]
            ).fetchone()[0]
            == 0,
            "Existing county",
        )
        require(
            con.execute(
                "select count(*) from pending join read_parquet(?) on round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6",
                [path],
            ).fetchone()[0]
            == 0,
            "Existing point",
        )
    require(
        all(s[k].is_unique for k in ["building_oid", "key", "secondary", "GlobalID"])
        and not s.duplicated(XY).any(),
        "Duplicate",
    )
    v = route(work, root, s, r, state)
    v.to_parquet(root / "foot.parquet", index=False, compression="zstd")
    r.update(
        records=len(v),
        missing_date=int(v.date.isna().sum()),
        source_selected=v.source_year.value_counts().to_dict(),
        status=v.status.value_counts().to_dict(),
        zctas=v.zcta.nunique(),
        gap_p50_p95_m=v.road_gap_m.quantile([0.5, 0.95]).tolist(),
        matched_osm=compare(v, pd.read_parquet(root / "horry.parquet")),
    )
    grid(v, dest, r, state, region, "foot_grid.csv")
    print(r, flush=True)
    (dest / "foot.json").write_text(json.dumps(r, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
