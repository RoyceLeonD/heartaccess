"""Keep the Census pair where near-road or thin support is strongly one-sided."""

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
from validate import DEST, DRIVES, MILES

METHODS = ALL + ["aligned", "hybrid", "prior", "rescue"]


from rescue16 import pick as previous


def veto(t, base):
    u = base.loc[t.block_id]
    x = (t.lon_e6.to_numpy(float) - u.lon_e6.to_numpy(float)) * np.cos(
        np.deg2rad(u.lat_e6.to_numpy(float) / 1e6)
    )
    y = t.lat_e6.to_numpy(float) - u.lat_e6.to_numpy(float)
    r = np.maximum(np.hypot(x, y), 1e-9)
    g = pd.DataFrame(dict(x=x / r, y=y / r), index=t.block_id).groupby(level=0)
    d = g.mean().reindex(base.index)
    n = g.size().reindex(base.index, fill_value=0)
    return (
        n.ge(3)
        & np.hypot(d.x, d.y).ge(0.8)
        & (base.road_gap_m.le(50) | (2 * n < base.housing_units))
    )


def pick(f, base):
    out, use = previous(f, base)
    keep = veto(f, base)
    out["prior"] = out["rescue"].copy()
    cols = DEST + DRIVES[:2] + MILES + ["road_gap_m"]
    out["rescue"].loc[keep, cols] = base.loc[keep, cols].to_numpy()
    return out, use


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
    x["info", "changed"] = x.rescue.ne(x.prior).any(axis=1)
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
        strict=info.strict,
        broader=~info.strict,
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
    stem = f"distribution{tag}"
    x.to_parquet(root / (stem + ".parquet"), compression="zstd")
    (dest / (stem + ".json")).write_text(
        json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), *map(int, sys.argv[4:]))
