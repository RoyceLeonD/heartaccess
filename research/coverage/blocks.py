"""Check in-block residential origins without changing the released Census estimator.

Run with a restored study checkpoint and a freshly compiled assign binary.
Only the aggregate reporting script writes anything intended for Git.
"""

import argparse
import csv
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pyogrio
import shapely as sh

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = "2026.12.23"
SOURCES = ROOT / "datasets" / "housing" / "sources" / SNAPSHOT / "sources.csv"
CLINICS = ROOT / "datasets" / "clinics" / "sources" / SNAPSHOT / "clinics.csv"
# Building cache packed with ACHA-Expansion, separate from its road-label volume.
EXTRA = {
    "texas": "e85cd9d0d6b42d1755784860855544a95ccc5ecbc73b9f31e08988acb02752bf",
    "rhode-island": "5f974170642e245d950861f79e368a6b3307ce8c5db46f32f51e870f82a3480e",
    "california": "07bea57d03476503c681111a0a3e118f7131b16af267f7b029e82dfbe0c2c228",
}
ROUTE_DTYPE = np.dtype(
    [
        ("clinic_id", "<u2"),
        ("accredited_id", "<u2"),
        ("road_gap_m", "<u2"),
        ("status", "<u2"),
        ("clinic_meters", "<u4"),
        ("accredited_meters", "<u4"),
        ("clinic_seconds", "<u4"),
        ("accredited_seconds", "<u4"),
    ]
)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_network(work, slug):
    hashes = json.loads((work / "nat/label_index.json").read_text())[slug]["checksums"]
    for name in [
        f"nat/road/{slug}.road.zst",
        f"nat/best/{slug}.best.zst",
        f"nat/building/{slug}.npz",
        "nat/best/clinics.tsv",
    ]:
        expected = hashes.get(name)
        if name.endswith(".npz"):
            expected = expected or EXTRA.get(slug)
        if name.endswith(".tsv"):
            expected = "4204359f9efdb2c8d4fd93cc2f9a62e1ad17865abb6393b0df654d007343be42"
        require(expected and digest(work / name) == expected, f"Unexpected {name}")


def polygons(archive, missing):
    """Decode only the missing blocks. TIGER NAD83 is transformed to WGS84."""
    import geopandas as gp

    ids, arrays = [], []
    with pyogrio.open_arrow(archive, columns=["GEOID20", "HOUSING20"], batch_size=8192, use_pyarrow=True) as (
        meta,
        batches,
    ):
        crs = meta["crs"]
        for batch in batches:
            sel = batch["GEOID20"].to_pandas().isin(missing.index).values
            if not sel.any():
                continue
            part = batch.filter(sel)
            keys = part["GEOID20"].to_pylist()
            require(
                np.array_equal(part["HOUSING20"].to_numpy(), missing.loc[keys, "housing_units"].to_numpy()),
                "Block count mismatch",
            )
            ids.extend(keys)
            arrays.append(
                sh.from_wkb(part[meta["geometry_name"] or "wkb_geometry"].to_numpy(zero_copy_only=False))
            )
    require(len(ids) == len(missing) == len(set(ids)), "Incomplete boundary join")
    geom = gp.GeoSeries(np.concatenate(arrays), crs=crs).to_crs(4326).to_numpy()
    return np.asarray(ids), geom


def residential_points(ids, geom, path):
    """Use every unique interior location. Discard ambiguous or boundary matches."""
    valid = sh.is_valid(geom) & ~sh.is_empty(geom)
    tree = sh.STRtree(geom[valid])
    keep = []
    with np.load(path, allow_pickle=False) as data:
        lon, lat, ways = data["x"], data["y"], data["ids"]
        for offset in range(0, len(lon), 100000):
            sl = slice(offset, offset + 100000)
            x = np.rint(lon[sl] * 1e6).astype("<i4")
            y = np.rint(lat[sl] * 1e6).astype("<i4")
            # The membership test uses the exact coordinates used by the router.
            points = sh.points(x / 1e6, y / 1e6)
            ix, block = tree.query(points, predicate="within")
            keep.append(
                pd.DataFrame(
                    {"block_id": ids[valid][block], "way": ways[sl][ix], "lon_e6": x[ix], "lat_e6": y[ix]}
                )
            )
    frame = pd.concat(keep, ignore_index=True)
    frame = frame[~frame.way.duplicated(keep=False)]
    return frame.sort_values(["block_id", "way"]).drop_duplicates(["lon_e6", "lat_e6"]).reset_index(drop=True)


def validate_routes(results, clinics):
    any_id, acc_id, status = [results[k] for k in ("clinic_id", "accredited_id", "status")]
    eligible = clinics.loc[clinics.analysis_eligible]
    require(np.isin(status, [0, 2, 8, 12]).all(), "Unknown route failure")
    require(np.array_equal(any_id > 0, np.isin(status, [0, 8])), "Bad any-site status")
    require(np.array_equal(acc_id > 0, status == 0), "Bad accredited status")
    require(np.isin(any_id[any_id > 0], eligible.clinic_id).all(), "Ineligible destination")
    require(
        np.isin(acc_id[acc_id > 0], eligible.loc[eligible.accredited_site, "clinic_id"]).all(),
        "Unaccredited destination",
    )
    paired = status == 0
    require(
        (results["clinic_seconds"][paired] <= results["accredited_seconds"][paired]).all(),
        "Restricted search was faster",
    )
    require((results["road_gap_m"] <= 300).all(), "Origin outside road limit")
    for name in ["clinic", "accredited"]:
        d, t = results[name + "_meters"], results[name + "_seconds"]
        require(np.all(d <= (t.astype(float) + 1) * 130 / 3.6 + 1), "Road speed check failed")


def compare_original(base, routed):
    statuses = base.route_status.map({"both": 0, "no_road_300m": 2, "clinic_only": 8, "no_path": 12})
    require(np.array_equal(statuses.to_numpy(), routed["status"]), "Baseline route status changed")
    for name in ROUTE_DTYPE.names:
        if name != "status":
            require(
                np.array_equal(routed[name], base[name].fillna(0).to_numpy()), "Baseline changed for " + name
            )


def run(work, cache, source, binary):
    st, slug = source["state"], source["slug"]
    archive = cache / (st + ".zip")
    require(digest(archive) == source["sha256"], "Boundary hash mismatch")
    verify_network(work, slug)
    base = pd.read_parquet(work / "block/results" / (st + ".parquet")).set_index("block_id")
    require(base.index.is_unique and base.state.eq(st).all(), "Unexpected blocks")
    require(
        len(base) == int(source["with_housing"]) and base.housing_units.sum() == int(source["housing_units"]),
        "Study population changed",
    )
    missing = base[base.route_status == "no_road_300m"]
    ids, geom = polygons(archive, missing)
    points = residential_points(ids, geom, work / f"nat/building/{slug}.npz")
    print(st, "unmatched blocks", len(missing), "building points", len(points), flush=True)
    with tempfile.TemporaryDirectory(dir=cache) as scratch:
        xy = Path(scratch) / "locations.xy"
        with xy.open("wb") as out:
            for rows in [base, points]:
                rows[["lon_e6", "lat_e6"]].to_numpy(dtype="<i4").tofile(out)
        subprocess.run(
            [str(binary), slug, str(xy)], cwd=work, check=True, env=dict(os.environ, OMP_NUM_THREADS="4")
        )
        r = np.fromfile(str(xy) + ".routes", dtype=ROUTE_DTYPE)
    require(len(r) == len(base) + len(points), "Router row count")
    validate_routes(r, pd.read_csv(CLINICS))
    compare_original(base, r[: len(base)])
    for name in ROUTE_DTYPE.names:
        points[name] = r[name][len(base) :]
    points = points.join(missing[["housing_units", "zcta"]], on="block_id", validate="many_to_one")
    out = cache / (st + ".residential.parquet")
    tmp = out.with_suffix(".tmp")
    points.to_parquet(tmp, index=False, compression="zstd")
    tmp.replace(out)
    result = dict(
        state=st,
        baseline_blocks=len(base),
        total_units=int(base.housing_units.sum()),
        baseline_paired=int(base.loc[base.route_status == "both", "housing_units"].sum()),
        missing_blocks=len(missing),
        missing_units=int(missing.housing_units.sum()),
        interior_way_points=len(points),
        matched_blocks=points.block_id.nunique(),
        study=SNAPSHOT,
        sha256=digest(out),
    )
    (cache / (st + ".check.json")).write_text(json.dumps(result, indent=2) + "\n")
    print("validated", st, result, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--binary", type=Path, default=ROOT / "build/bin/assign")
    parser.add_argument("states", nargs="+")
    args = parser.parse_args()
    with SOURCES.open(encoding="utf-8-sig") as inp:
        sources = {r["state"]: r for r in csv.DictReader(inp)}
    for state in args.states:
        run(args.work.resolve(), args.cache.resolve(), sources[state], args.binary.resolve())
