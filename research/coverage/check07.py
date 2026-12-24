"""Repeat both Chatham trials and probe nearby excluded components without returning a drive."""

import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, require, verify_network
from macomb03 import XY, route


def run(root, work, dest):
    verify_network(work, "georgia")
    report = {}
    cols = [
        k + "_" + v
        for k in ["clinic", "accredited"]
        for v in ["id", "meters", "seconds"]
    ] + ["status", "road_gap_m"]
    for name in ["corroborated", "digest"]:
        s = pd.read_parquet(root / f"{name}.parquet")
        require(
            s.key.is_unique and s.outline_id.is_unique and not s.duplicated(XY).any(),
            "Keys",
        )
        r = {"records": len(s)}
        replay = route(work, root, s.drop(columns=cols), r, "GA")
        require(replay[cols].equals(s[cols]), "Replay mismatch")
        r["paired"] = int(s.status.eq(0).sum())
        report[name] = r
    b = pd.read_parquet(work / "block/results/GA.parquet")
    b = b[b.block_id.str.startswith("13051")]
    m = b[b.route_status.eq("no_road_300m")]
    p = s[s.status.eq(2)]
    a = pd.concat(
        [
            p[XY + ["zcta"]].assign(source="lots"),
            m[XY + ["zcta", "housing_units"]].assign(source="blocks"),
        ],
        ignore_index=True,
    )
    data = subprocess.run(
        [str(ROOT / "build/bin/components07")],
        cwd=work,
        input=a[XY].to_csv(index=False, header=False, sep=" "),
        text=True,
        capture_output=True,
        check=True,
    )
    a[["excluded_gap", "component", "nodes", "reach"]] = np.loadtxt(
        io.StringIO(data.stdout)
    )
    a.to_parquet(root / "excluded.parquet", compression="zstd", index=False)
    for name, t in a.groupby("source"):
        within = t[t.excluded_gap.between(0, 300)]
        report[name] = {
            "no_road": len(t),
            "within300": len(within),
            "components": within.component.nunique(),
            "max_nodes": int(within.nodes.max()) if len(within) else 0,
            "connected_or_labeled": int(within.reach.ne(0).sum()),
            "in_31411": int(t.zcta.eq("31411").sum()),
            "within300_in_31411": int(within.zcta.eq("31411").sum()),
        }
        if name == "blocks":
            report[name].update(
                units=int(t.housing_units.sum()),
                within300_units=int(within.housing_units.sum()),
            )
    report["31411"] = {
        "parcel_status": s[s.zcta.eq("31411")].status.value_counts().to_dict(),
        "housing_units": b[b.zcta.eq("31411")]
        .groupby("route_status")
        .housing_units.sum()
        .to_dict(),
    }
    report["year_after_2021"] = int(s.YearBuilt.gt(2021).sum())
    (dest / "check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
