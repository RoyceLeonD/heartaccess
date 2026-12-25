"""Shadow nearest different edge for match uncertainty. Never replace a primary route."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from ambiguity11 import evaluate, flag
from blocks import ROOT, ROUTE_DTYPE, require, verify_network
from direction13 import build
from macomb03 import XY


def run(folder, work, dest, n, independent):
    root = folder / "p14"
    suffix = "_independent" if independent else "_shadow"
    p, slug = {
        "alpha": (root / "dual", "texas"),
        "control": (root, "texas"),
        "jefferson_tx": (root / "jc", "texas"),
    }[n]
    verify_network(work, slug)
    a = pd.read_parquet(p / "ways.parquet")
    t = pd.read_parquet(p / (n + ".parquet")).set_index("key").loc[a.key].reset_index()
    require(t.key.equals(a.key) and t.block_id.equals(a.block_id), "Lot order")
    with tempfile.TemporaryDirectory(dir=root) as d:
        f = Path(d).resolve() / "probe.xy"
        t[XY].to_numpy("<i4").tofile(f)
        subprocess.run(
            [str(ROOT / "build/bin/direction13"), slug, str(f)],
            cwd=work,
            env=dict(os.environ, OMP_NUM_THREADS="3"),
            check=True,
        )
        r = np.fromfile(
            str(f) + ".routes",
            dtype=np.dtype(
                [
                    ("first", ROUTE_DTYPE),
                    ("alt", ROUTE_DTYPE),
                    ("d1", "<f4"),
                    ("d2", "<f4"),
                    *((c, "<f4") for c in ("x1", "y1", "x2", "y2")),
                ]
            ),
        )
    require(len(r) == len(t), "Replay count")
    for c in ROUTE_DTYPE.names:
        require(np.array_equal(t[c].fillna(0).to_numpy(), r["first"][c]), c)
        t["alt_" + c] = r["alt"][c]
    t["d1"], t["d2"] = r["d1"], r["d2"]
    require((t.d2.lt(0) | t.d2.ge(t.d1 - 0.01)).all(), "Reversed match order")
    for i in ["1", "2"]:
        for c in ("x", "y"):
            t[c + i] = r[c + i]
        ok = t["d" + i].ge(0)
        require(
            np.allclose(
                np.hypot(t["x" + i][ok], t["y" + i][ok]), t["d" + i][ok], atol=0.001
            ),
            "Projection gap",
        )
    t["ref_status"] = a.status
    for field, b in [
        ("diff_s", t.filter(regex="^alt_").rename(columns=lambda c: c[4:])),
        ("error_s", a),
    ]:
        t[field] = pd.concat(
            [
                (
                    t[c + "_seconds"].astype(float) - b[c + "_seconds"].astype(float)
                ).abs()
                for c in ["clinic", "accredited"]
            ],
            axis=1,
        ).max(axis=1)
    t["dest_diff"] = (
        t.clinic_id.ne(t.alt_clinic_id) | t.accredited_id.ne(t.alt_accredited_id)
    ).fillna(False)
    t["wrong"] = (
        t.clinic_id.ne(a.clinic_id) | t.accredited_id.ne(a.accredited_id)
    ).fillna(False)
    t["warn"] = flag(t)
    t.loc[t.alt_status.ne(0), "diff_s"] = np.nan
    t.to_parquet(root / (n + suffix + ".parquet"), compression="zstd", index=False)
    z = evaluate(t)
    print(n, z, flush=True)
    (dest / (n + suffix + ".json")).write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    for independent in (False, True):
        build(independent)
        for name in sys.argv[4:]:
            run(*map(Path, sys.argv[1:4]), name, independent)
