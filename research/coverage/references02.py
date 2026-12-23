"""Reconstruct the independent pass 01 controls, retaining both distances and road gap."""

import json
import sys
from pathlib import Path

import geopandas as gp
import pandas as pd
from blocks import ROOT, SNAPSHOT, SOURCES, digest, polygons, require
from crosscheck import independent_origins
from validate import select


def run(cache, bounds, dest, state):
    src = pd.read_csv(SOURCES).set_index("state").loc[state]
    archive = bounds / (state + ".zip")
    locs = cache / (state + ".residential.parquet")
    require(digest(archive) == src.sha256, "Wrong boundaries")
    require(
        digest(locs)
        == json.loads((cache / (state + ".check.json")).read_text())["sha256"],
        "Wrong locations",
    )
    frame = pd.read_parquet(locs)
    model, _ = select(frame)
    if model.empty:
        return
    ids, geom = polygons(archive, model)
    matched = independent_origins(
        state, frame, ids, geom, ROOT / "build/research" / SNAPSHOT
    )
    if not matched.empty:
        area = pd.Series(
            gp.GeoSeries(geom, crs=4326).to_crs(6933).area.values, index=ids
        )
        matched["units_per_km2"] = matched.block_id.map(
            model.housing_units * 1e6 / area
        )
        matched.to_parquet(dest / (state + ".parquet"), index=False, compression="zstd")
    print(state, len(matched), flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4])
