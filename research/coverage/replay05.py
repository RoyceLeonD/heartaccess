"""Independently replay the candidate shards and check earlier trial overlap."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import require, verify_network
from macomb03 import XY, route


def run(p1, root, work, dest, report):
    old = pd.read_parquet(p1 / "cache/parcel/trial-parcels.parquet")
    result = {}
    for name, state, slug in [
        ("tcad", "TX", "texas"),
        ("dk25", "GA", "georgia"),
        ("will", "IL", "illinois"),
    ]:
        verify_network(work, slug)
        s = pd.read_parquet(
            root / (("will_checked" if name == "will" else name) + ".parquet")
        )
        cols = [
            "clinic_id",
            "clinic_meters",
            "clinic_seconds",
            "accredited_id",
            "accredited_meters",
            "accredited_seconds",
            "status",
            "road_gap_m",
        ]
        r = {}
        v = route(work, dest, s.drop(columns=cols), r, state)
        require(v[cols].equals(s[cols]), "Different route")
        require(
            s.county_ok.all()
            and s.block_ok.all()
            and s.zip_ok.all()
            and s.way.is_unique
            and not s.duplicated(XY).any(),
            "Invalid origin",
        )
        g = pd.read_csv(report / (name + "_grid.csv"), dtype={"zcta": str})
        require(
            g["size"].sum() == len(s) and g["count"].sum() == s.status.eq(0).sum(),
            "Totals",
        )
        loss = g[g.fewer.eq(True)]
        shared = g[g.accredited_routes.notna()]
        strong = shared[(shared["count"] >= 30) & (shared.accredited_routes >= 30)]
        r.update(
            checked=len(v),
            on_grid=int(shared["count"].sum()),
            lost_cells=int(loss.accredited_routes.sum()),
            replacing_pairs=int(loss["count"].sum()),
            both_at_least_30=len(strong),
            median_abs_minutes=round(strong.delta_min.abs().median(), 4),
            max_abs_minutes=strong.delta_min.abs().max(),
        )
        if state == "TX":
            r["pass01_matching_positions"] = len(s.merge(old, on=XY))
            r["pass01_shared_grid_zctas"] = len(set(old.zcta) & set(shared.zcta))
        result[name] = r
        print(name, r, flush=True)
    (dest / "replay.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
