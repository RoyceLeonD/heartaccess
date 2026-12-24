"""Check the exact paired outputs and possible grid losses. Run in an empty private directory."""

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd
from blocks import ROOT, SNAPSHOT, require, verify_network
from macomb03 import XY, route


def run(root, work, temp, report, name):
    state, slug, shard, grid = {
        "ep": ("TX", "texas", "ep", "ep"),
        "foot": ("SC", "south-carolina", "foot", "foot"),
        "horry": ("SC", "south-carolina", "horry", "horry"),
        "travis": ("TX", "texas", "travis_checked", "travis"),
        "dk": ("GA", "georgia", "dk_checked", "dk_native"),
    }[name]
    verify_network(work, slug)
    s = pd.read_parquet(root / (shard + ".parquet"))
    require(
        s.key.is_unique
        and s["building_oid" if name == "foot" else "way"].is_unique
        and not s.duplicated(XY).any()
        and s.county_ok.all()
        and s.zip_ok.all()
        and s.block_ok.all(),
        "Screen",
    )
    if "source_zip" in s:
        require(
            s.source_zip.eq(s.zcta).all() and s.source_zip.notna().all(), "Source ZIP"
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
    r = {"records": len(s)}
    v = route(work, temp, s.drop(columns=cols), r, state)
    require(v[cols].equals(s[cols]), "Route mismatch")
    g = pd.read_csv(report / (grid + "_grid.csv"), dtype={"zcta": str})
    require(
        g["size"].sum() == len(s) and g["count"].sum() == s.status.eq(0).sum(), "Counts"
    )
    path = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3}) as c:
        seen = set(
            c.execute(
                "select distinct zcta from read_parquet(?)",
                [str(path / "state=*/source=*/*.parquet")],
            )
            .df()
            .zcta
        )
    loss = g[g.fewer.eq(True)]
    new = g[~g.zcta.isin(seen)]
    strong = g[(g["count"] >= 30) & (g.accredited_routes >= 30)]
    r.update(
        paired=int(g["count"].sum()),
        zctas=len(g),
        new_areas=int(new["count"].gt(0).sum()),
        pairs_in_new=int(new["count"].sum()),
        denser=len(loss),
        cells=int(loss.accredited_routes.sum()),
        lots=int(loss["count"].sum()),
        strong=len(strong),
        median_abs_delta_minutes=round(strong.delta_min.abs().median(), 4)
        if len(strong)
        else None,
    )
    print(name, r, flush=True)
    (temp / (name + "_replay.json")).write_text(json.dumps(r, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5])
