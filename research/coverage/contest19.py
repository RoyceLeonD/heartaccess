"""Withhold distinct assessor locations in regions with competing baseline destinations."""

import sys, json, tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np, pandas as pd, shapely as sh, duckdb
from scipy.spatial import cKDTree
from blocks import (
    ROOT,
    SNAPSHOT,
    SOURCES,
    polygons,
    verify_network,
    require,
    digest,
    residential_points,
)
from macomb03 import XY, route
import controls06, holdout15, support12

SPEC = {
    "cook_il": ("17031", 57, 1570671, "IL", "illinois"),
    "harris": ("48201", 203, 1182042, "TX", "texas"),
}
TEST = {n: v[3] for n, v in SPEC.items()}


def contest(base):
    a = base[base.route_status.eq("both")]
    xy = a[XY].to_numpy(float) * [0.085, 0.111]
    gap, j = cKDTree(xy).query(xy, k=10)
    v = a[["clinic_id", "accredited_id"]].to_numpy(int)
    return a.index[(((v[j] != v[:, None]).any(axis=2)) & (gap < 1600)).any(axis=1)]


def controls(base, train, ids, geom, stats, county, source, total, state):
    folder = ROOT / "build/research" / SNAPSHOT
    tree = sh.STRtree(geom)
    ways = cKDTree(train[XY])
    paths = [
        str(folder / f"{prefix}parcels/state={state}/source={source}/*.parquet")
        for prefix in ["", "access/"]
    ]
    result = []
    with duckdb.connect(config={"threads": 3, "memory_limit": "1300MB"}) as c:
        c.execute(
            """create temp table candidates as select p.feature_id,p.parcel_id,
          round(p.longitude*1e6)::integer lon_e6,round(p.latitude*1e6)::integer lat_e6,p.zcta
          from read_parquet(?) p where county_fips=? and evidence='use'""",
            [paths[0], county],
        )
        n, unique = c.execute(
            "select count(*),count(distinct feature_id) from candidates"
        ).fetchall()[0]
        require(n == unique == total, "Wrong assessor source")
        stats["assessor_rows"] = n
        stats["unique_keys_and_locations"] = 0
        stats["matched_block_zip"] = 0
        reader = c.sql(
            """with distinct_rows as (select * from candidates qualify
        count(*) over(partition by parcel_id)=1 and count(*) over(partition by lon_e6,lat_e6)=1)
        select p.feature_id,p.lon_e6,p.lat_e6,p.zcta,t.clinic_id,t.accredited_id,t.route_status,t.clinic_minutes::double as clinic,
        t.accredited_minutes::double as accredited,t.clinic_miles::double as clinic_miles,t.accredited_miles::double as accredited_miles,
        t.extra_minutes::double as extra,t.road_gap_m from distinct_rows p join read_parquet(?) t using(feature_id)
        where trim(p.parcel_id)<>'' and p.lon_e6 is not null and p.lat_e6 is not null order by p.feature_id""",
            params=paths[1:],
        ).to_arrow_reader(120000)
        for batch in reader:
            a = batch.to_pandas()
            stats["unique_keys_and_locations"] += len(a)
            i, j = tree.query(
                sh.points(a.lon_e6 / 1e6, a.lat_e6 / 1e6), predicate="within"
            )
            valid = (np.bincount(i, minlength=len(a))[i] == 1) & sh.is_valid(geom[j])
            a = a.iloc[i[valid]].copy()
            a["block_id"] = ids[j[valid]]
            a = a[a.zcta.eq(a.block_id.map(base.zcta))]
            stats["matched_block_zip"] += len(a)
            gap, _ = ways.query(a[XY].to_numpy())
            sep = np.linalg.norm(
                a[XY].to_numpy(float) - base.loc[a.block_id, XY].to_numpy(), axis=1
            )
            result.append(a[(gap > 63) & (sep > 63)])
    out = pd.concat(result, ignore_index=True)
    require(out.feature_id.is_unique, "Repeated reference")
    stats["controls"] = len(out)
    return out


def build(cache, work, bounds, previous, name):
    county, source, total, state, slug = SPEC[name]
    verify_network(work, slug)
    path = bounds / (state + ".zip")
    require(
        digest(path) == pd.read_csv(SOURCES).set_index("state").loc[state, "sha256"],
        "Boundary digest",
    )
    base = pd.read_parquet(work / f"block/results/{state}.parquet").set_index(
        "block_id"
    )
    prior = pd.read_parquet(previous / f"{state}.residential.parquet")
    near = contest(base)
    base = base[
        base.index.str.startswith(county)
        & base.route_status.eq("both")
        & ~base.index.str[:11].isin(prior.block_id.str[:11])
        & base.index.isin(near)
    ]
    stats = {"baseline_paired_blocks": len(base)}
    ids, geom = polygons(path, base)
    train = residential_points(ids, geom, work / f"nat/building/{slug}.npz")
    require(not train.way.isin(prior.way).any(), "Previously used building")
    train = train.join(base[["housing_units", "zcta"]], on="block_id")
    stats.update(training_origins=len(train), training_blocks=train.block_id.nunique())
    print(stats, flush=True)
    train = route(work, cache, train, stats, state)
    stats["training_status"] = train.status.value_counts().to_dict()
    train.to_parquet(cache / f"{name}_train.parquet", compression="zstd", index=False)
    print(stats, flush=True)
    refs = controls(base, train, ids, geom, stats, county, source, total, state)
    refs.to_parquet(cache / f"{name}_controls.parquet", compression="zstd", index=False)
    (cache / f"{name}.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats)


def run(folder, work, bounds, dest, stage, region="contest"):
    require(region in ("contest", "fresh"), "Region")
    group = 22 if region == "fresh" else 21
    root = folder / "p19" / region
    dest = dest / region
    for p in (root, dest):
        p.mkdir(exist_ok=True)
    if stage in SPEC:
        build(root, work, bounds, folder / "p1/cache", stage)
        return
    if stage == "replay":
        with patch.object(controls06, "TEST", TEST):
            controls06.run(root, work, dest)
        checks = json.loads((dest / "controls.json").read_text())
        require(
            all(
                v == 0 for a in checks.values() for k, v in a.items() if k != "records"
            ),
            "Replay mismatch",
        )
        return
    with tempfile.TemporaryDirectory(dir=folder) as td:
        path = Path(td)
        for k in [5, 6, 7, 9, 10, 11]:
            (path / f"p{k}").symlink_to(
                (folder / f"p{k}").resolve(), target_is_directory=True
            )
        for k in [12, 15]:
            (path / f"p{k}").symlink_to(root.resolve(), target_is_directory=True)
        if stage == "baseline":
            with patch.object(holdout15, "TEST", TEST):
                holdout15.run(path, work, None, dest, "baseline", list(TEST))
            with patch.object(support12, "REGIONS", {group: TEST}):
                support12.frames(path, work)
        elif stage == "score":
            import gate19

            gate19.run(path, work, dest, group)
        else:
            raise ValueError(stage)


if __name__ == "__main__":
    if sys.argv[-1] == "fresh":
        SPEC = {
            "lake_il": ("17097", 60, 222574, "IL", "illinois"),
            "ingham": ("26065", 80, 82679, "MI", "michigan"),
        }
        TEST = {n: v[3] for n, v in SPEC.items()}
    run(*map(Path, sys.argv[1:5]), *sys.argv[5:])
