"""If Census increments are isolated, retain the joint route instead of reverting to Census."""

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import choice13
import numpy as np
import pandas as pd
from abstain11 import ci, fit, loss
from blocks import require
from choice13 import ALL, bands, evaluate
from model08 import locate
from validate import DEST, DRIVES, MILES

METHODS = ALL + ["aligned", "hybrid", "rescue"]


def compatible(t, base):
    """Preserve the accredited minus eligible increments as a proxy for shared access."""
    ok = np.ones(len(t), dtype=bool)
    for (a, b), tol in [(DRIVES[:2], 30), (MILES, 300)]:
        delta = t[b].astype(float) - t[a].astype(float)
        base_delta = base[b].astype(float) - base[a].astype(float)
        ok &= (delta - base_delta.loc[t.block_id].to_numpy()).abs().le(tol).to_numpy()
    return ok


def pick(f, base):
    t = locate(f)
    t["extra_seconds"] = t.accredited_seconds - t.clinic_seconds
    t["w"] = 1 / np.sqrt(t.groupby(["block_id", "u", "v"]).way.transform("size"))
    ok = (t[DEST].to_numpy() == base.loc[t.block_id, DEST].to_numpy()).all(axis=1)
    t["match"] = ok
    for _, v in t.groupby("block_id"):

        def cost(cols):
            a = v[cols].to_numpy(float)
            return np.abs(a[:, None] - a[None, :]).sum(axis=2) @ v.w.to_numpy()

        t.loc[v.index, "time"] = cost(DRIVES).round(8)
        t.loc[v.index, "joint"] = (cost(DRIVES[:2]) + cost(MILES) / 15).round(8)
        a = v[MILES].to_numpy(float)
        t.loc[v.index, "dist"] = np.abs(a[:, None] - a[None, :]).sum(axis=(1, 2))
    out = {}
    t["parallel"] = compatible(t, base)

    for k in ["time", "joint", "aligned"]:
        chosen = (
            t[t.match & (t.parallel | (k != "aligned"))]
            .sort_values(["joint" if k == "aligned" else k, "dist", "way"])
            .drop_duplicates("block_id")
            .set_index("block_id")
        )
        result = base.copy()
        cols = DEST + DRIVES[:2] + MILES + ["road_gap_m"]
        result.loc[chosen.index, cols] = chosen[cols].to_numpy()
        require(
            np.array_equal(result[DEST].to_numpy(), base[DEST].to_numpy()),
            "Destination change",
        )
        out[k] = result
    # All matching choices have the published destinations.
    isolated = ~base.index.isin(t.loc[t.match & t.parallel, "block_id"])
    v = out["aligned"].copy()
    v.loc[isolated, cols] = out["joint"].loc[isolated, cols].to_numpy()
    out["rescue"] = v
    return out, base.index.isin(t.loc[t.match, "block_id"])


def frame(folder, work, k, model):
    with tempfile.TemporaryDirectory(dir=folder) as d, patch.object(
        choice13, "pick", pick
    ):
        f = Path(d)
        if k >= 19:
            (f / "p13").symlink_to((folder / "p15").resolve(), target_is_directory=True)
        x = evaluate(f if k >= 19 else folder, work, k, model)
    for c in ["clinic_wrong_pct", "accredited_wrong_pct"]:
        require(np.allclose(x.aligned[c], x.census[c]), "Destinations")
    x["info", "changed"] = x.rescue.ne(x.aligned).any(axis=1)
    h = x.aligned.where(x["info"].learned_use, x.census, axis=0)
    return pd.concat([x, pd.concat({"hybrid": h}, axis=1)], axis=1)


def report(x):
    v = x["info"]
    out = dict(
        n=len(x),
        tracts=x.index.str[:11].nunique(),
        refs=int(v.controls.sum()),
        units=int(v.units.sum()),
        eligible=int(v.selected.sum()),
        changed=int(v.changed.sum()),
        gate=int(v.learned_use.sum()),
        methods={},
    )
    for k in METHODS:
        y = x[k]
        out["methods"][k] = dict(
            mean=y.mean().round(6).to_dict(),
            loss=float(loss(y).mean()),
            county_equal_loss=float(loss(y).groupby(v.county).mean().mean()),
            rescue_minus_loss=ci(loss(x.rescue) - loss(y)),
            rescue_minus={
                c: ci(x.rescue[c] - y[c])
                for c in ["clinic_s", "accredited_s", "clinic_mi", "accredited_mi"]
            }
            | {"loss": ci(loss(x.rescue) - loss(y))},
        )
    return out


def run(folder, work, dest, tag=19):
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
        changed=info.changed,
    )
    masks.update({k: info.county.eq(k) for k in info.county.unique()})
    out = dict(
        all=report(x),
        groups={k: report(x[m]) for k, m in masks.items() if m.any()},
        bands={k: bands(cal, x, k) for k in METHODS},
        fallback={},
    )
    root = folder / "p15"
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
    stem = f"rescue{tag}"
    x.to_parquet(root / (stem + ".parquet"), compression="zstd")
    (dest / (stem + ".json")).write_text(
        json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), *map(int, sys.argv[4:]))
