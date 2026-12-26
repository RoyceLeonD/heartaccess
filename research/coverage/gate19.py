"""Compare road-gap and one-sidedness interaction with the frozen learned gate."""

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

METHODS = ALL + ["aligned", "hybrid", "prior", "directional", "vote", "rescue"]


from distribution18 import pick
from interval05 import load, medoid
from geography import spatial


def concentration(t, base):
    u = base.loc[t.block_id]
    x = (t.lon_e6.to_numpy(float) - u.lon_e6.to_numpy(float)) * np.cos(
        np.deg2rad(u.lat_e6.to_numpy(float) / 1e6)
    )
    y = t.lat_e6.to_numpy(float) - u.lat_e6.to_numpy(float)
    r = np.maximum(np.hypot(x, y), 1e-9)
    g = pd.DataFrame(dict(x=x / r, y=y / r), index=t.block_id).groupby(level=0)
    d = g.mean().reindex(base.index)
    n = g.size().reindex(base.index, fill_value=0)
    return np.hypot(d.x, d.y).fillna(0.0)


def decide(v, score):
    # Near the road, require stronger predicted benefit for one-sided support.
    # Far away, allow modest benefit only with distributed support.
    near = v.gap_m.le(50)
    margin = np.where(
        near & score.ge(0.8), 5.0, np.where(~near & score.le(0.5), 0.0, 1.0)
    )
    return v.support & v.same_dest & v.gain.gt(margin)


def consensus(t, b, m, g):
    # Whole pairs only. Compare the two independent selection rules to Census.
    aligned = (t[DEST].to_numpy() == m.loc[t.block_id, DEST].to_numpy()).all(axis=1)
    by = pd.Series(aligned, index=t.block_id).groupby(level=0)
    agree = m[DEST].eq(g[DEST]).all(axis=1)
    differs = m[DEST].ne(b[DEST]).any(axis=1)
    return (by.size().ge(4) & by.mean().ge(0.8) & agree & differs).reindex(b.index)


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
    p = folder / ("p15" if k >= 19 else f"p{k}")
    for name, d in x.groupby(x["info"].county):
        t, _, _ = load(p, name)
        state = {"17": "IL", "13": "GA", "26": "MI", "48": "TX"}[d.index[0][:2]]
        b = (
            pd.read_parquet(work / f"block/results/{state}.parquet")
            .set_index("block_id")
            .loc[d.index]
        )
        f = t[t.block_id.isin(b.index)]
        x.loc[d.index, ("info", "direction")] = concentration(f, b)
        x.loc[d.index, ("info", "switch")] = consensus(
            f, b, medoid(f), spatial(f, b.index)
        ).astype(int)
    v = x["info"]
    require(v.direction.notna().all(), "Missing geometry")
    use = decide(v, v.direction)
    x["info", "use"] = use
    x["info", "changed"] = use.ne(v.learned_use)
    x = pd.concat([x, pd.concat({"directional": x.rescue.copy()}, axis=1)], axis=1)
    x = pd.concat(
        [
            x,
            pd.concat(
                {
                    "vote": x.medoid.astype(float).where(
                        v.switch.eq(1), x.learned.astype(float), axis=0
                    )
                },
                axis=1,
            ),
        ],
        axis=1,
    )
    x["rescue"] = x.medoid.astype(float).where(use, x.census.astype(float), axis=0)
    require(
        np.allclose(
            x.rescue.loc[~v.learned_use.ne(use)].astype(float),
            x.learned.loc[~v.learned_use.ne(use)].astype(float),
        ),
        "Unchanged gate",
    )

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
        switch=int(v.switch.sum()),
        gate=int(v.learned_use.sum()),
        used=int(v.use.sum()),
        methods={},
    )
    for k in METHODS:
        y = x[k]
        out["methods"][k] = dict(
            mean=y.mean().round(6).to_dict(),
            loss=float(loss(y).mean()),
            county_equal_loss=float(loss(y).groupby(v.county).mean().mean()),
            vote_difference={
                c: ci(x.vote[c] - y[c])
                for c in ["clinic_wrong_pct", "accredited_wrong_pct"]
            }
            | {"loss": ci(loss(x.vote) - loss(y))},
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
        switch=info.switch.eq(1),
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
    stem = f"gate{tag}"
    x.to_parquet(root / (stem + ".parquet"), compression="zstd")
    (dest / (stem + ".json")).write_text(
        json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), *map(int, sys.argv[4:]))
