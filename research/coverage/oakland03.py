"""Test a distance tie-break against disjoint assessor locations in Oakland County."""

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
    SOURCES,
    digest,
    polygons,
    require,
    residential_points,
    verify_network,
)
from macomb03 import XY, route
from model02 import choices, evaluate, interval
from scipy.spatial import cKDTree
from validate import DRIVES, MILES


def tie_break(train, central):
    f = train[train.block_id.isin(central.index)].copy()
    f["extra_seconds"] = f.accredited_seconds - f.clinic_seconds
    mid = f.groupby("block_id")[DRIVES + MILES].transform("median")
    f["time_loss"] = (f[DRIVES] - mid[DRIVES]).abs().sum(axis=1)
    f["dist_loss"] = (f[MILES] - mid[MILES]).abs().sum(axis=1)
    pred = (
        f.sort_values(["time_loss", "dist_loss", "way"])
        .drop_duplicates("block_id")
        .set_index("block_id")
        .loc[central.index]
    )
    require(pred.time_loss.eq(central.score).all(), "Primary criterion changed")
    return pred


def controls(work, train, ids, geom, stats):
    folder = ROOT / "build/research" / SNAPSHOT
    with duckdb.connect(config={"threads": 3}) as c:
        df = c.execute(
            """select p.feature_id,p.parcel_id,round(p.longitude*1e6)::integer lon_e6,round(p.latitude*1e6)::integer lat_e6,
        p.zcta,t.clinic_id,t.accredited_id,t.route_status,t.clinic_minutes::double as clinic,t.accredited_minutes::double as accredited,
        t.clinic_miles::double clinic_miles,t.accredited_miles::double accredited_miles,t.extra_minutes::double as extra,t.road_gap_m
        from read_parquet(?) p inner join read_parquet(?) t using(state,source_id,feature_id)
        where p.county_fips='26125' and p.evidence='use' and p.parcel_id is not null and trim(p.parcel_id)<>''
        order by p.feature_id""",
            [
                str(folder / "parcels/state=MI/source=84/*.parquet"),
                str(folder / "access/parcels/state=MI/source=84/*.parquet"),
            ],
        ).df()
    require(
        len(df) == 431930 and df.feature_id.is_unique and df.parcel_id.is_unique,
        "Unexpected Oakland cohort",
    )
    dup = df.duplicated(XY, keep=False)
    stats["repeated_coordinate_records"] = int(dup.sum())
    df = df[~dup].reset_index(drop=True)
    points = sh.points(df.lon_e6 / 1e6, df.lat_e6 / 1e6)
    i, j = sh.STRtree(geom).query(points, predicate="within")
    good = (np.bincount(i, minlength=len(df))[i] == 1) & sh.is_valid(geom[j])
    df = df.iloc[i[good]].copy()
    df["block_id"] = ids[j[good]]
    base = pd.read_parquet(work / "block/results/MI.parquet").set_index("block_id")
    df = df[df.zcta.eq(df.block_id.map(base.zcta))]
    stats["matched_unique_zip"] = len(df)
    # Conservative angular exclusion. 0.08 m per microdegree is below both axis scales here.
    distance, _ = cKDTree(train[XY]).query(df[XY].to_numpy())
    c = base.loc[df.block_id, XY].to_numpy()
    sep = np.linalg.norm(df[XY].to_numpy(dtype=float) - c, axis=1)
    keep = (distance > 63) & (sep > 63)
    stats["near_overlap_exclusions"] = int((~keep).sum())
    return df[keep].drop(columns=["parcel_id"])


def prepare(cache, work, bounds, previous):
    st = {}
    verify_network(work, "michigan")
    path = bounds / "MI.zip"
    require(
        digest(path) == pd.read_csv(SOURCES).set_index("state").loc["MI", "sha256"],
        "Block archive",
    )
    base = pd.read_parquet(work / "block/results/MI.parquet").set_index("block_id")
    prior = pd.read_parquet(previous / "MI.residential.parquet")
    base = base[
        base.index.str.startswith("26125")
        & base.route_status.eq("both")
        & ~base.index.isin(prior.block_id)
    ]
    st["eligible_census_universe"] = len(base)
    ids, geom = polygons(path, base)
    train = residential_points(ids, geom, work / "nat/building/michigan.npz")
    require(not train.way.isin(prior.way).any(), "Previously used building")
    train = train.join(base[["housing_units", "zcta"]], on="block_id")
    st["training_origins"] = len(train)
    st["training_blocks"] = train.block_id.nunique()
    train = route(work, cache, train, st)
    st["training_status"] = train.status.value_counts().to_dict()
    refs = controls(work, train, ids, geom, st)
    refs.to_parquet(cache / "oakland_controls.parquet", index=False, compression="zstd")
    train.to_parquet(cache / "oakland_train.parquet", index=False, compression="zstd")
    (cache / "oakland.json").write_text(json.dumps(st, indent=2) + "\n")
    print(st, flush=True)


def assess(cache, work, dest):
    st = json.loads((cache / "oakland.json").read_text())
    f = pd.read_parquet(cache / "oakland_train.parquet")
    train = f[f.groupby("block_id").status.transform("max").eq(0)].copy()
    for k in ["clinic", "accredited"]:
        for suffix in ["_seconds", "_meters", "_id"]:
            train[k + suffix] = train[k + suffix].astype("int64")
    m = choices(train)
    central = m["central"]
    m = {
        "central": central,
        "geographic": m["geographic"],
        "distance_tie": tie_break(train, central),
    }
    m["census"] = (
        pd.read_parquet(work / "block/results/MI.parquet")
        .set_index("block_id")
        .loc[central.index]
    )
    refs = pd.read_parquet(cache / "oakland_controls.parquet")
    refs = refs[refs.block_id.isin(central.index)]
    test = refs[refs.route_status.eq("both")]
    require(len(test) > 0, "No common sample")
    stats, e = evaluate(m, test, 11, dest, "oakland")
    ix = e["central"].index
    changed = m["distance_tie"].loc[ix].way.ne(central.loc[ix].way)
    deltas = {}
    for k in [
        "accredited_s",
        "clinic_s",
        "extra_s",
        "clinic_mi",
        "accredited_mi",
        "hour_flip_pct",
    ]:
        v = interval(e["distance_tie"][k] - e["central"][k], 11)
        deltas[k] = {"delta": v["delta_s"], "ci95": v["ci95_s"]}
    st.update(
        eligible=len(central),
        covered=refs.block_id.nunique(),
        checked=len(ix),
        changed=int(changed.sum()),
        reference_status=refs.route_status.value_counts().to_dict(),
        metrics=stats,
        tie_minus_central=deltas,
    )
    (dest / "oakland.json").write_text(json.dumps(st, indent=2) + "\n")


if __name__ == "__main__":
    cache, work, bounds, previous, dest = map(Path, sys.argv[1:])
    prepare(cache, work, bounds, previous)
    assess(cache, work, dest)
