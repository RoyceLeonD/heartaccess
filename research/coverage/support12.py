"""Withheld-block experiment. Train only on passes 08–09 and calibrate on 10."""

import sys
from functools import lru_cache
from pathlib import Path

import holdout12
import numpy as np
import pandas as pd
from blocks import require
from destination04 import eligibility
from geography import spatial
from interval05 import load, medoid
from model02 import errors
from model08 import balanced
from risk10 import choose
from validate import DRIVES

C = ["cell_share", "dispersion", "ratio", "ways", "nearest", "span_s"]
BASE = ["census", "geographic", "medoid", "balanced", "worst"]
REGIONS = {13: holdout12.TEST}


def frames(folder, work, reverse=False):
    root = folder / "p12"

    @lru_cache(maxsize=1)
    def base(st):
        return pd.read_parquet(work / f"block/results/{st}.parquet").set_index(
            "block_id"
        )

    for part, spec in ({14: {"genesee_other": "MI"}} if reverse else REGIONS).items():
        p = root
        rows = []
        for name, st in spec.items():
            t, r, _ = load(p, name)
            a = pd.read_parquet(p / f"{name}_all.parquet")
            q = eligibility(t)
            idx = a.index
            f = t[t.block_id.isin(idx)].copy()
            y = r[r.block_id.isin(idx) & r.route_status.eq("both")].copy()
            b = base(st)
            methods = dict(
                census=b.loc[idx],
                geographic=spatial(f, idx),
                medoid=medoid(f),
                balanced=balanced(f),
                worst=choose(f, 15),
            )
            z = a[
                C
                + [
                    "gap_m",
                    "spatial",
                    "spatial_hit",
                    "spatial_width",
                    "controls",
                    "units",
                ]
            ].copy()
            z["county"] = name
            z["strict"] = (q.size_ok & q.spread_ok & q.unanimous).loc[idx]
            z["unanimous"] = q.unanimous.loc[idx]
            z["support"] = z.unanimous & q.spread_ok.loc[idx] & z.ratio.le(1)
            z["same_dest"] = True
            for v in ["clinic_id", "accredited_id"]:
                z["same_dest"] &= methods["balanced"].loc[idx, v].eq(b.loc[idx, v])
            out = {"info": z}
            for k, m in methods.items():
                e = errors(m, y).loc[idx]
                for col in DRIVES[:2]:
                    ref = col.split("_")[0]
                    e[ref + "_max"] = (
                        (m.loc[y.block_id, col].to_numpy(dtype=float) - y[ref] * 60)
                        .abs()
                        .groupby(y.block_id)
                        .max()
                    )
                e["max_s"] = e[["clinic_max", "accredited_max"]].max(axis=1).round(6)
                require(e.notna().all().all(), "missing metric")
                out[k] = e
            v = pd.concat(out, axis=1)
            rows.append(v)
            print(part, name, len(v), flush=True)
            if part >= 11:
                if not (p / f"{name}_points.parquet").exists():
                    require(not v["info"].strict.any(), "Missing strict baseline")
                    old = pd.DataFrame()
                else:
                    old = pd.read_parquet(p / f"{name}_points.parquet")
                require(
                    set(old.index) == set(v.index[v["info"].strict]),
                    "Strict eligibility drift",
                )
                for k in (BASE[:4] if len(old) else []):
                    require(
                        np.allclose(
                            v[k].loc[old.index, old[k].columns].to_numpy(float),
                            old[k].to_numpy(float),
                        ),
                        "Baseline drift",
                    )
                full = errors(b, r[r.route_status.eq("both")])
                full.to_parquet(root / f"{name}_full.parquet", compression="zstd")
        pd.concat(rows, verify_integrity=True).to_parquet(
            root / f"peer{part}.parquet", compression="zstd"
        )


if __name__ == "__main__":
    if len(sys.argv) == 3:
        frames(*map(Path, sys.argv[1:]))
    else:
        from unittest.mock import patch

        import cross10

        folder, work, dest = map(Path, sys.argv[1:])
        root = folder / "p12"
        cross10.prepare(root, root, work, "MI", "genesee_other", "genesee")
        with patch.object(holdout12, "TEST", {"genesee_other": "MI"}):
            holdout12.run(folder, work, None, dest, "baseline", ["genesee_other"])
        frames(folder, work, True)
