"""Compare both Tarrant mapped point cohorts to the unchanged published parcel series."""

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd
from blocks import ROOT, SNAPSHOT, require
from macomb03 import XY


def run(root, dest):
    base = ROOT / "build/research" / SNAPSHOT
    with duckdb.connect(config={"threads": 3}) as c:
        ref = c.execute(
            """select p.parcel_id,round(p.longitude*1e6)::integer lon_e6,round(p.latitude*1e6)::integer lat_e6,p.zcta,t.route_status,t.road_gap_m,t.clinic_id,t.accredited_id,t.clinic_minutes::double,t.accredited_minutes::double,t.clinic_miles::double,t.accredited_miles::double,t.extra_minutes::double
        from read_parquet(?) p join read_parquet(?) t using(feature_id)
        where p.county_fips='48439' and p.evidence='building'""",
            [
                str(base / (s + "parcels/state=TX/source=793/*.parquet"))
                for s in ["", "access/"]
            ],
        ).df()
    ref.columns = [
        "parcel_id",
        *XY,
        "zcta",
        "route_status",
        "road_gap_m",
        "clinic_id",
        "accredited_id",
        "clinic_minutes",
        "accredited_minutes",
        "clinic_miles",
        "accredited_miles",
        "extra_minutes",
    ]
    require(len(ref) == 439065, "Release totals")
    out = {}
    for n, path in [("numeric", root), ("alpha", root / "dual")]:
        a = pd.read_parquet(path / "ways.parquet")
        t = a.merge(
            ref, on=["parcel_id", *XY, "zcta"], validate="1:1", suffixes=("", "_old")
        )
        require(len(t) == len(a), "Missing control")
        z = {
            "records": len(t),
            "status": int(
                t.status.map({0: "both", 2: "no_road_300m", 12: "no_path"})
                .ne(t.route_status)
                .sum()
            ),
        }
        for k in ["road_gap_m", "clinic_id", "accredited_id"]:
            z[k] = int(
                t[k]
                .astype(float)
                .fillna(-1)
                .ne(t[k + "_old"].astype(float).fillna(-1))
                .sum()
            )
        for k in ["clinic", "accredited", "extra"]:
            for unit, den, old in [
                ("seconds", 60, "minutes"),
                ("meters", 1609.344, "miles"),
            ]:
                if k == "extra" and unit == "meters":
                    continue
                v = (
                    t[k + "_" + unit].astype(float)
                    if k != "extra"
                    else t.accredited_seconds.astype(float)
                    - t.clinic_seconds.astype(float)
                )
                y = t[k + "_" + old]
                z[k + "_" + old] = int(
                    (((v / den - y).abs() > 0.00501) | v.isna().ne(y.isna())).sum()
                )
        out[n] = z
    (dest / "tarrant_replay.json").write_text(json.dumps(out, indent=2) + "\n")
    require(
        not any(v for r in out.values() for k, v in r.items() if k != "records"),
        "Replay drift",
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
