"""Guard a cell-balanced medoid by destination agreement. Assess regional margins."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from abstain11 import METHODS, ci, decide, fit, loss
from blocks import require
from interval05 import radius
from local06 import local_scale
from transfer11 import scale


def guard(t):
    ok = t["info"].support & t["info"].same_dest
    m = t.balanced.astype(float).where(ok, t.census.astype(float), axis=0)
    for k in ("clinic_wrong_pct", "accredited_wrong_pct"):
        require(m[k].eq(t.census[k]).all(), "Changed destination")
    return pd.concat([t, pd.concat(dict(guard=m), axis=1)], axis=1)


def summarize(x):
    info = x["info"]
    r = dict(
        n=len(x),
        units=int(info.units.sum()),
        refs=int(info.controls.sum()),
        tracts=x.index.str[:11].nunique(),
        switches=int(info.safe_use.sum()),
        methods={},
    )
    for k in METHODS + ["guard"]:
        d = x.guard - x[k]
        r["methods"][k] = dict(
            mean=x[k].mean().round(5).to_dict(),
            guard_minus={
                c: ci(d[c])
                for c in [
                    "clinic_s",
                    "accredited_s",
                    "clinic_mi",
                    "accredited_mi",
                    "gap_difference_m",
                ]
            },
            paired_loss=ci(loss(x.guard) - loss(x[k])),
        )
    return r


def uncertainty(c, prior, x):
    # Max county score across independent calibration regions, no fitting on tests.
    m = pd.concat([c, prior], verify_integrity=True)
    regions = {
        n: local_scale(d.guard.max_s, scale(d)) for n, d in m.groupby(m["info"].county)
    }
    pooled = local_scale(c.guard.max_s, scale(c))

    def audit(width):
        h = x.guard.max_s.le(width) * 100.0
        return dict(
            mean_width=2 * float(np.mean(width)),
            coverage=ci(h),
            by_county={
                k: dict(n=len(g), pct=float(h.loc[g.index].mean()))
                for k, g in x.groupby(x["info"].county)
            },
        )

    return dict(
        factors=regions,
        pooled_factor=pooled,
        uniform=audit(radius(c.guard.max_s)),
        scaled=audit(np.ceil(pooled * scale(x))),
        regional=audit(np.ceil(max(regions.values()) * scale(x))),
    )


def run(folder, dest, tag):
    root = folder / "p12"

    def get(i):
        return pd.read_parquet(
            folder / ("p11" if i <= 12 else "p12") / f"peer{i}.parquet"
        )

    train = pd.concat([get(8), get(9)], verify_integrity=True)
    model = fit(train)
    c, prior, x = [guard(decide(get(i), model)) for i in (10, 11, tag)]
    folds = [set(y.index.str[:5]) for y in [train, c, prior, get(12), x]]
    require(sum(map(len, folds)) == len(set.union(*folds)), "County reuse")
    a = pd.concat(
        [
            pd.read_parquet(root / f"{n}_full.parquet")
            for n in x["info"].county.unique()
        ],
        verify_integrity=True,
    )
    require(
        np.allclose(a.loc[x.index].astype(float), x.census[a.columns].astype(float)),
        "Census fallback",
    )
    out = dict(
        all=summarize(x),
        groups={},
        margin=uncertainty(c, prior, x),
        fallback=dict(n=len(a), methods={}),
    )
    q = x["info"]
    for key, mask in [
        ("near", q.gap_m.le(50)),
        ("far", q.gap_m.gt(50)),
        ("switched", q.safe_use),
        *((n, q.county.eq(n)) for n in q.county.unique()),
    ]:
        if mask.any():
            out["groups"][key] = summarize(x[mask])
    for name in METHODS + ["guard"]:
        r = a.copy().astype(float)
        r.loc[x.index] = x[name][a.columns].astype(float)
        out["fallback"]["methods"][name] = dict(
            means=r.mean().round(6).to_dict(),
            vs_census={
                k: ci(r[k] - a[k])
                for k in ["clinic_s", "accredited_s", "clinic_mi", "accredited_mi"]
            },
        )
    x.to_parquet(root / f"guard{tag}.parquet", compression="zstd")
    (dest / f"guard{tag}.json").write_text(
        json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    for tag in sys.argv[3:]:
        run(Path(sys.argv[1]), Path(sys.argv[2]), int(tag))
