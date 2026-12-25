"""Audit the nearest excluded and retained road, including missing Census routes."""

import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, require, verify_network
from macomb03 import XY


def summary(d):
    x = d.excluded.ge(0)
    r = d[x]
    return dict(
        n=len(d),
        within300=len(r),
        within50=int(r.excluded.le(50).sum()),
        components=r.component.nunique(),
        max_nodes=int(r.nodes.max()) if len(r) else 0,
        closer=int((x & d.retained.ge(0) & d.excluded.lt(d.retained - 0.5)).sum()),
        closer_by25=int((x & d.excluded.lt(d.retained - 25)).sum()),
        no_labeled_end=int((d.retained.ge(0) & d.labeled.eq(0)).sum()),
        direction_blocked=int(
            (d.retained.ge(0) & d.labeled.gt(0) & d.usable.eq(0)).sum()
        ),
        both_usable=int(d.usable.eq(3).sum()),
    )


def run(root, work, dest):
    z = {}
    for p, slug, st, fips, name in [
        (root, "texas", "TX", "48157", "fortbend"),
        (root / "pa", "pennsylvania", "PA", "42049", "erie"),
    ]:
        verify_network(work, slug)
        base = pd.read_parquet(work / f"block/results/{st}.parquet")
        b = base[base.block_id.str.startswith(fips)].copy()
        b["status"] = b.route_status.map(
            {"both": 0, "no_road_300m": 2, "clinic_only": 8, "no_path": 12}
        )
        s = pd.read_parquet(p / f"{name}.parquet")
        a = pd.read_parquet(p / "ways.parquet")
        cols = XY + ["status", "block_id", "road_gap_m"]
        t = pd.concat(
            [
                f[cols].assign(kind=k)
                for k, f in [("census", b), ("parcel", s), ("way", a)]
            ],
            ignore_index=True,
        )
        line = subprocess.run(
            [str(ROOT / "build/bin/proximity10"), slug],
            input=t[XY].to_csv(index=False, sep=" ", header=False),
            cwd=work,
            check=True,
            text=True,
            capture_output=True,
        ).stdout
        t[
            [
                "retained",
                "excluded",
                "component",
                "nodes",
                "fw",
                "bw",
                "labeled",
                "usable",
            ]
        ] = np.loadtxt(io.StringIO(line))
        require(t.retained.lt(0).eq(t.status.eq(2)).all(), "Mismatch at 300m")
        gaps = t.retained.where(t.retained.ge(0), -1)
        require(
            np.floor(gaps + 0.5).eq(t.road_gap_m.astype(float).fillna(-1)).all(),
            "Rounded distance",
        )
        t.to_parquet(p / "proximity.parquet", index=False, compression="zstd")
        z[name] = {
            k: {str(code): summary(v) for code, v in f.groupby("status")}
            for k, f in t.groupby("kind")
        }
        flags = t[t.kind.eq("parcel")].copy()
        flags["flag"] = flags.excluded.ge(0) & flags.excluded.lt(flags.retained - 0.5)
        s["flag"] = flags.flag.to_numpy()
        w = s.set_index("key").loc[a.key].reset_index()
        require(w.key.equals(a.key), "Mapping")
        z[name]["mapped_pairs"] = {}
        for k, r in w[w.status.eq(0) & a.status.eq(0)].groupby("flag"):
            h = a.loc[r.index]
            z[name]["mapped_pairs"][str(k)] = dict(
                n=len(r),
                mae_seconds=float(
                    (r.accredited_seconds.astype(float) - h.accredited_seconds)
                    .abs()
                    .mean()
                ),
                clinic_change=int(r.clinic_id.ne(h.clinic_id).sum()),
                accredited_change=int(r.accredited_id.ne(h.accredited_id).sum()),
            )
        print(name, z[name]["parcel"], flush=True)
    (dest / "proximity.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
