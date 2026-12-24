"""Independent assessor controls on previously reserved geography."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import (
    SOURCES,
    digest,
    polygons,
    require,
    residential_points,
    verify_network,
)
from holdout06 import controls
from macomb03 import route

SPEC = {
    "mchenry": ("17111", 61, 110648, "IL", "illinois"),
    "williamson": ("48491", 160, 238731, "TX", "texas"),
    "pinal": ("04021", 9, 187026, "AZ", "arizona"),
}
SPEC["stclair"] = ("17163", 63, 85572, "IL", "illinois")
SPEC["richmond"] = ("13245", 50, 73721, "GA", "georgia")
TEST = {n: x[3] for n, x in SPEC.items()}


def run(cache, work, bounds, previous, name):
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
    base = base[
        base.index.str.startswith(county)
        & base.route_status.eq("both")
        & ~base.index.isin(prior.block_id)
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


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5])
