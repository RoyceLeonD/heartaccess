"""Bundle a private pass in a new file. Only include specific verified caches."""

import argparse
import csv
import hashlib
import json
import zipfile
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from blocks import EXTRA, SNAPSHOT, digest, require
from parcels import read_pages

NOTES = """HeartAccess private coverage research, pass 01, December 23, 2026

These experimental observations must stay separate from published results.
Only the public research log contains the aggregate tables and source references.
See research/coverage/README.md on the research/coverage branch of
https://github.com/RoyceLeonD/heartaccess for the methods and reproduction steps.

Extract in a fresh folder. Run sha256sum -c SHA256SUMS there before using the files.
Use cache/ as --cache for housing analysis and cache/parcel/ for Texas.
The Rhode Island building cache under nat/ belongs in the private work directory
with the original ACHA analysis, road, housing and expansion archives.
The public Census boundary ZIPs can be restored with boundaries.py.
The 2026.12.23 study, routing engine and normalized source tables are separate.

Each state has an input checksum record, candidate building points including
failed routes, and a separate set of selected estimates. The assessor error
table contains aggregate errors per checked block, with one row per block.
The Texas directories hold filtered fields per source feature, page hashes
and revision metadata. Only the trial-parcels table has screened routes.
Parcel IDs and coordinates are research inputs. No owner fields are included.
Do not add parcel counts to housing units or to grid cell counts.
Road and building data © OpenStreetMap contributors, ODbL.
https://www.openstreetmap.org/copyright
"""


def generate(work, cache, dest, out):
    parcels = json.loads((dest / "parcels.json").read_text())
    housing = json.loads((dest / "holdout.json").read_text())
    check = json.loads((dest / "assessor.json").read_text())
    require(all(info["snapshot"] == SNAPSHOT for info in [parcels, housing, check]), "Mixed versions")
    files = {}

    def add(path):
        require(path.is_file() and not path.is_symlink(), "Expected a regular input")
        files["cache/" + path.relative_to(cache).as_posix()] = path

    rows = list(csv.DictReader((dest / "housing.csv").open()))
    require(len(rows) == housing["states"], "Missing state")
    for row in rows:
        state = row["state"]
        require(len(state) == 2 and state.isalpha() and state.isupper(), "State code")
        meta = cache / (state + ".check.json")
        evidence = cache / (state + ".residential.parquet")
        trials = cache / (state + ".trial.parquet")
        record = json.loads(meta.read_text())
        require(
            record["sha256"] == digest(evidence) and record["study"] == SNAPSHOT and record["state"] == state,
            "Bad cache",
        )
        require(
            pq.ParquetFile(evidence).metadata.num_rows == int(row["interior_way_points"]), "Missing evidence"
        )
        require(
            pq.ParquetFile(trials).metadata.num_rows == int(row["candidate_blocks"]), "Incomplete block set"
        )
        for path in [meta, evidence, trials]:
            add(path)
    results = cache / "assessor-errors.parquet"
    errors = pd.read_parquet(results)
    require(
        errors.index.is_unique and len(errors) == check["counts"]["checked_blocks"], "Block sample changed"
    )
    require(
        (errors.central_accredited_minutes > errors.first_accredited_minutes).sum()
        == check["accredited_sensitivity"]["blocks_higher"],
        "Changed error counts",
    )
    add(results)
    for name, source in parcels["sources"].items():
        folder = cache / "parcel" / name
        data, metadata = read_pages(folder, name)
        require(all(source[k] == v for k, v in metadata.items()), "Source metadata changed")
        allowed = {"parcel_id", "feature_id", "x", "y"}
        allowed.update(
            {"pYear", "stateCd", "lvgArea", "yrBuilt", "impHS", "impNHS"}
            if name == "Cameron"
            else {"valid_geometry", "way", "kind"}
        )
        require(set(data.columns) == allowed, "Review unexpected source fields")
        for key in ["source.json", "pages.json", *json.loads((folder / "pages.json").read_text())]:
            add(folder / key)
    routes = cache / "parcel/trial-parcels.parquet"
    require(pq.ParquetFile(routes).metadata.num_rows == parcels["records"], "Wrong parcel count")
    add(routes)
    ri = "nat/building/rhode-island.npz"
    require(digest(work / ri) == EXTRA["rhode-island"], "Rhode Island cache changed")
    files[ri] = work / ri
    sums = {"README.txt": hashlib.sha256(NOTES.encode()).hexdigest()}
    with zipfile.ZipFile(out, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        z.writestr("README.txt", NOTES)
        for name, path in sorted(files.items()):
            sums[name] = digest(path)
            z.write(path, name)
        z.writestr("SHA256SUMS", "".join(f"{h}  {name}\n" for name, h in sums.items()))
    with zipfile.ZipFile(out) as z:
        require(len(z.namelist()) == len(sums) + 1 and z.testzip() is None, "Corrupt archive")
        for item, sha in sums.items():
            require(hashlib.sha256(z.read(item)).hexdigest() == sha, "Bad archive member")
    print(len(sums), "verified files", out.stat().st_size, "bytes", digest(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ["work", "cache", "dest", "out"]:
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    generate(args.work, args.cache, args.dest, args.out)
