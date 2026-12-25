"""Freeze a 50 m gate and both central distance intervals before test scoring."""

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from abstain11 import ci, fit, loss
from blocks import require
from choice13 import ALL, bands, evaluate
from interval05 import load
from validate import MILES

METHODS = ALL + ["core", "central"]


def inside(t, base):
    ok = pd.Series(True, index=base.index)
    for c in MILES:
        s = t.groupby("block_id")[c]
        ok &= base[c].between(
            s.quantile(0.25).loc[base.index], s.quantile(0.75).loc[base.index]
        )
    return ok


def frame(folder, work, k, model):
    p = folder / f"p{k}" if k <= 11 else folder / "p14"
    with tempfile.TemporaryDirectory(dir=folder) as d:
        f = Path(d)
        if k >= 17:
            (f / "p13").symlink_to(p.resolve(), target_is_directory=True)
        x = evaluate(f if k >= 17 else folder, work, k, model)
    central = pd.Series(False, index=x.index)
    for n, u in x.groupby(x["info"].county):
        t, _, _ = load(p, n)
        st = {"17": "IL", "13": "GA", "48": "TX", "26": "MI"}[u.index[0][:2]]
        b = (
            pd.read_parquet(work / f"block/results/{st}.parquet")
            .set_index("block_id")
            .loc[u.index]
        )
        central.loc[u.index] = inside(t, b)
    narrow = central & x["info"].gap_m.le(50)
    x["info", "core"] = narrow
    x["info", "central"] = central
    for lab, keep in [("core", narrow), ("central", central)]:
        q = x.joint.where(~keep, x.census, axis=0)
        for c in ["clinic_wrong_pct", "accredited_wrong_pct"]:
            require(np.allclose(q[c], x.census[c]), "Changed destination")
        x = pd.concat([x, pd.concat({lab: q}, axis=1)], axis=1)
    return x


def report(x):
    v = x["info"]
    out = dict(
        n=len(x),
        tracts=x.index.str[:11].nunique(),
        refs=int(v.controls.sum()),
        units=int(v.units.sum()),
        eligible=int(v.selected.sum()),
        core=int(v.core.sum()),
        central=int(v.central.sum()),
        methods={},
    )
    for k in METHODS:
        y = x[k]
        out["methods"][k] = dict(
            mean=y.mean().round(6).to_dict(),
            loss=float(loss(y).mean()),
            core_minus={
                c: ci(x.core[c] - y[c])
                for c in ["clinic_s", "accredited_s", "clinic_mi", "accredited_mi"]
            }
            | {"loss": ci(loss(x.core) - loss(y))},
        )
    return out


def run(folder, work, dest, tag=17):
    train = pd.concat(
        [pd.read_parquet(folder / f"p11/peer{i}.parquet") for i in [8, 9]],
        verify_integrity=True,
    )
    model = fit(train)
    cal = pd.concat(
        [frame(folder, work, k, model) for k in [10, 11]], verify_integrity=True
    )
    x = frame(folder, work, tag, model)
    require(
        not (set(cal.index.str[:5]) | set(train.index.str[:5])) & set(x.index.str[:5]),
        "Overlap",
    )
    info = x["info"]
    masks = dict(
        near=info.gap_m.le(50),
        far=info.gap_m.gt(50),
        core=info.core,
        central=info.central,
    )
    masks.update({k: info.county.eq(k) for k in info.county.unique()})
    out = dict(
        all=report(x),
        groups={k: report(x[m]) for k, m in masks.items() if m.any()},
        bands={k: bands(cal, x, k) for k in METHODS},
        fallback={},
    )
    root = folder / "p14"
    a = pd.concat(
        [pd.read_parquet(root / f"{n}_full.parquet") for n in info.county.unique()],
        verify_integrity=True,
    )
    require(
        np.allclose(a.loc[x.index].astype(float), x.census[a.columns].astype(float)),
        "Census",
    )
    out["assessed"] = len(a)
    for k in METHODS:
        v = a.astype(float).copy()
        v.loc[x.index] = x[k][a.columns].astype(float)
        out["fallback"][k] = dict(
            mean=v.mean().round(6).to_dict(),
            change={
                c: ci(v[c] - a[c])
                for c in ["clinic_s", "accredited_s", "clinic_mi", "accredited_mi"]
            },
        )
    stem = "core" if tag == 17 else "reverse"
    x.to_parquet(root / (stem + ".parquet"), compression="zstd")
    (dest / (stem + ".json")).write_text(
        json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), *map(int, sys.argv[4:]))
