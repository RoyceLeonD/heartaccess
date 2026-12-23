"""Reconcile certified page sets and run the two unchanged searches on candidate parcels."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

import duckdb
import geopandas as gp
import numpy as np
import pandas as pd
import pyogrio
import shapely as sh
from blocks import (
    CLINICS,
    ROOT,
    ROUTE_DTYPE,
    SNAPSHOT,
    digest,
    require,
    validate_routes,
    verify_network,
)
from intake import LAYERS


def read_pages(folder, county):
    meta = json.loads((folder / "source.json").read_text())
    index = json.loads((folder / "pages.json").read_text())
    fips, item, url, pid = LAYERS[county]
    require(
        (meta["county"], meta["fips"], meta["item"], meta["url"], meta["pid"])
        == (county, fips, item, url, pid),
        "Source identity changed",
    )
    tables = []
    for name, checksum in index.items():
        require(
            Path(name).name == name and name.endswith(".parquet") and digest(folder / name) == checksum,
            "Bad page",
        )
        tables.append(pd.read_parquet(folder / name))
    frame = pd.concat(tables, ignore_index=True)
    ids = np.sort(frame.feature_id.to_numpy(dtype="<i8"))
    require(len(ids) == meta["count"] and frame.feature_id.is_unique, "Census of source features failed")
    require(hashlib.sha256(ids.tobytes()).hexdigest() == meta["id_hash"], "Feature IDs changed")
    return frame, dict(meta, pages=len(index))


def screen(raw, county, polygon):
    if county == "Cameron":
        # Use assessor codes with affirmative improvements, living area and occupancy-era construction.
        mask = (
            raw.pYear.eq(2025)
            & raw.stateCd.isin(["A", "B"])
            & raw.lvgArea.gt(0)
            & (raw.impHS.gt(0) | raw.impNHS.gt(0))
            & raw.yrBuilt.between(1800, 2025)
        )
        kind = "class"
    else:
        mask = raw.valid_geometry & raw.way.gt(0)
        kind = "building"
    valid = raw.parcel_id.notna() & ~raw.parcel_id.fillna("").str.upper().isin(
        ["", "0", "NULL", "N/A", "NONE", "UNKNOWN"]
    )
    single = ~raw.parcel_id.duplicated(keep=False)
    stats = {
        "evidence": kind,
        "positive_screen": int(mask.sum()),
        "missing_id": int((mask & ~valid).sum()),
        "repeated_id": int((mask & valid & ~single).sum()),
    }
    keep = mask & valid & single
    if kind == "building":
        stats["invalid_polygons"] = int((~raw.valid_geometry).sum())
        overlap = raw.way.duplicated(keep=False)
        stats["shared_building"] = int((keep & overlap).sum())
        keep &= ~overlap
    frame = raw[keep].copy()
    frame["lon_e6"] = np.rint(frame.x * 1e6).astype("Int32")
    frame["lat_e6"] = np.rint(frame.y * 1e6).astype("Int32")
    x = frame.lon_e6.to_numpy(dtype=float, na_value=np.nan) / 1e6
    y = frame.lat_e6.to_numpy(dtype=float, na_value=np.nan) / 1e6
    sh.prepare(polygon)
    inside = np.isfinite(x) & np.isfinite(y) & sh.contains_xy(polygon, x, y)
    stats["missing_or_outside"] = int((~inside).sum())
    frame = frame[inside].copy()
    frame["use_class"] = frame.stateCd if kind == "class" else frame.kind
    frame["evidence"] = kind
    frame["county"] = county
    frame["county_fips"] = LAYERS[county][0]
    return frame[
        ["county", "county_fips", "feature_id", "parcel_id", "lon_e6", "lat_e6", "use_class", "evidence"]
    ], stats


def remove_collisions(frame, research):
    test = frame.reset_index(drop=True)
    con = duckdb.connect(config={"threads": 3, "memory_limit": "500MB"})
    con.register("pending", test)
    path = str(research / "parcels/state=TX/source=*/*.parquet")
    sql = """SELECT DISTINCT p.lon_e6,p.lat_e6 FROM read_parquet(?) b INNER JOIN pending p
        ON round(b.longitude*1000000)::INT=p.lon_e6 AND round(b.latitude*1000000)::INT=p.lat_e6"""
    existing = con.execute(sql, [path]).df()
    con.close()
    duplicate = test.duplicated(["lon_e6", "lat_e6"], keep=False)
    conflicts = pd.MultiIndex.from_frame(existing)
    ix = pd.MultiIndex.from_frame(test[["lon_e6", "lat_e6"]])
    return test.loc[~(duplicate | ix.isin(conflicts))].reset_index(drop=True)


def zipcodes(frame, work):
    shape = work / "nat/raw/tl_2025_us_zcta520.zip"
    require(
        digest(shape) == "e87129634eefe8719ef06ce4cfdf6588520be2e359360e590aaae90e4afb1911",
        "Wrong ZCTA boundaries",
    )
    x = frame.lon_e6.to_numpy(dtype=float) / 1e6
    y = frame.lat_e6.to_numpy(dtype=float) / 1e6
    regions = pyogrio.read_dataframe(
        shape, columns=["ZCTA5CE20"], bbox=(x.min() - 0.01, y.min() - 0.01, x.max() + 0.01, y.max() + 0.01)
    )
    regions = regions.to_crs(4326).sort_values("ZCTA5CE20")
    codes = np.append(regions.ZCTA5CE20.to_numpy(), None)
    i, j = sh.STRtree(regions.geometry.to_numpy()).query(sh.points(x, y), predicate="intersects")
    idx = np.full(len(frame), len(regions), dtype=np.int32)
    np.minimum.at(idx, i, j)
    return codes[idx]


def check_geometry(frame, r, clinics):
    coord = clinics.set_index("clinic_id")
    for name in ("clinic", "accredited"):
        hit = r[name + "_id"] > 0
        selected = coord.loc[r[name + "_id"][hit]]
        lon, lat = np.radians(frame.loc[hit, ["lon_e6", "lat_e6"]].to_numpy(dtype=float) / 1e6).T
        endx, endy = np.radians(selected[["lon", "lat"]].to_numpy()).T
        a = np.sin((endy - lat) / 2) ** 2 + np.cos(lat) * np.cos(endy) * np.sin((endx - lon) / 2) ** 2
        direct = 12742000 * np.arcsin(np.sqrt(a))
        slack = r["road_gap_m"][hit] + selected.clinic_road_gap_m.to_numpy() + 3
        require(
            np.all(0.995 * direct <= r[name + "_meters"][hit] + slack),
            "Drive shorter than endpoint separation",
        )
    same = r["clinic_id"] == r["accredited_id"]
    for key in ("seconds", "meters"):
        require(
            (r["clinic_" + key][same] == r["accredited_" + key][same]).all(), "Same site, inconsistent travel"
        )


def run(work, cache, dest, states):
    verify_network(work, "texas")
    coverage = pd.read_csv(ROOT / "datasets/parcels/coverage" / SNAPSHOT / "county_coverage.csv", dtype=str)
    cty = work / "nat/raw/counties.zip"
    require(
        digest(cty) == "da4051717caec55c75e3748c3608c2a3dbde8d1ff401bbaf4f952e3c3fb63ef1",
        "Wrong county boundaries",
    )
    counties = gp.read_file(cty).set_index("GEOID").to_crs(4326)
    results = {}
    batches = []
    for name in states:
        fips = LAYERS[name][0]
        require(
            coverage.loc[coverage.county_fips == fips, "parcel_records"].tolist() == ["0"],
            "Previously covered",
        )
        raw, meta = read_pages(cache / name, name)
        frame, stats = screen(raw, name, counties.loc[fips, "geometry"])
        results[name] = dict(meta, **stats, before_collision=len(frame))
        batches.append(frame)
        print("screen", name, len(raw), len(frame), flush=True)
    out = remove_collisions(pd.concat(batches), ROOT / "build/research" / SNAPSHOT)
    out["zcta"] = zipcodes(out, work)
    require(not out.duplicated(["county_fips", "parcel_id"]).any(), "Duplicate parcels")
    require(not out.duplicated(["county_fips", "feature_id"]).any(), "Duplicate features")
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        xy = Path(temp) / "candidate.xy"
        out[["lon_e6", "lat_e6"]].to_numpy(dtype="<i4").tofile(xy)
        subprocess.run(
            [str(ROOT / "build/bin/assign"), "texas", str(xy)],
            cwd=work,
            check=True,
            env=dict(os.environ, OMP_NUM_THREADS="4"),
        )
        r = np.fromfile(str(xy) + ".routes", dtype=ROUTE_DTYPE)
    require(len(r) == len(out), "Parcel routing count")
    clinics = pd.read_csv(CLINICS)
    validate_routes(r, clinics)
    check_geometry(out, r, clinics)
    for field in ROUTE_DTYPE.names:
        if field == "status":
            continue
        mask = r["status"] == 2 if field == "road_gap_m" else r[field.split("_")[0] + "_id"] == 0
        out[field] = pd.array(r[field], dtype="UInt32")
        out.loc[mask, field] = pd.NA
    out["route_status"] = pd.Series(r["status"]).map(
        {0: "both", 2: "no_road_300m", 8: "clinic_only", 12: "no_path"}
    )
    for k, group in out.groupby("county"):
        results[k]["collisions"] = results[k].pop("before_collision") - len(group)
        results[k].update(
            records=len(group),
            both=int(group.route_status.eq("both").sum()),
            any_site=int(group.clinic_id.count()),
            unassigned_zip=int(group.zcta.isna().sum()),
            no_road_300m=int(group.route_status.eq("no_road_300m").sum()),
            no_path=int(group.route_status.eq("no_path").sum()),
            zctas=group.zcta.nunique(),
        )
    require(all(v.get("records", 0) > 0 for v in results.values()), "Empty candidate")
    previous = pd.concat(
        [
            pd.read_csv(p, dtype=str, usecols=["state", "zcta", "records"])
            for p in (ROOT / "datasets/access/parcels" / SNAPSHOT / "zip").glob("*.csv")
        ]
    )
    previous = previous[previous.records.astype(int) > 0]
    zctas = set(out.zcta.dropna())
    delta = zctas - set(previous.zcta)
    summary = dict(
        snapshot=SNAPSHOT,
        features=sum(v["count"] for v in results.values()),
        records=len(out),
        paired=int(out.accredited_id.count()),
        additional_distinct_zctas=len(delta),
        additional_distinct_zctas_with_pairs=len(delta & set(out[out.accredited_id.notna()].zcta)),
        additional_TX_zctas=len(zctas - set(previous[previous.state == "TX"].zcta)),
        sources=results,
    )
    out.to_parquet(cache / "trial-parcels.parquet", index=False, compression="zstd")
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "parcels.json").write_text(json.dumps(summary, indent=2) + "\n")
    print({k: v for k, v in summary.items() if k != "sources"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("counties", nargs="+", choices=sorted(LAYERS))
    args = parser.parse_args()
    run(args.work.resolve(), args.cache.resolve(), args.dest, args.counties)
