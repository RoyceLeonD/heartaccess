"""Use predicted paired benefit to decide when to keep Census on already paired blocks."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from interval05 import radius
from model07 import ci as interval


def ci(x):
    return interval(x.astype(float))


from sklearn.ensemble import HistGradientBoostingRegressor
from support11 import BASE, C


def loss(m):
    return (m.clinic_s + m.accredited_s) / 2 + (
        m.clinic_mi + m.accredited_mi
    ) * 1609.344 / 30


def fit(a):
    v = a["info"]
    model = HistGradientBoostingRegressor(
        loss="absolute_error",
        max_iter=40,
        max_leaf_nodes=5,
        min_samples_leaf=80,
        learning_rate=0.07,
        random_state=11,
        early_stopping=False,
    )
    model.fit(v[C], loss(a.census) - loss(a.medoid))
    return model


def decide(t, model):
    v = t["info"]
    gain = pd.Series(model.predict(v[C]), index=v.index)
    ok = v.support & v.same_dest
    for k, m in [("learned", ok & gain.gt(1)), ("strict", v.strict), ("safe", ok)]:
        t = pd.concat(
            [
                t,
                pd.concat(
                    {
                        k: t.medoid.astype(float).where(
                            m, t.census.astype(float), axis=0
                        )
                    },
                    axis=1,
                ),
            ],
            axis=1,
        )
        t["info", k + "_use"] = m
    t["info", "gain"] = gain
    return t


METHODS = BASE + ["strict", "safe", "learned"]


def report(d):
    q = d["info"]
    res = dict(
        n=len(q),
        tracts=q.index.str[:11].nunique(),
        units=int(q.units.sum()),
        controls=int(q.controls.sum()),
        used={k: int(q[k + "_use"].sum()) for k in ["strict", "safe", "learned"]},
        methods={},
    )
    for k in METHODS:
        m = d[k]
        delta = d.learned - m
        res["methods"][k] = dict(
            means=m.mean().round(5).to_dict(),
            learned_minus={c: ci(delta[c]) for c in delta},
            paired_loss=ci(loss(d.learned) - loss(m)),
        )
    return res


def fallback(root, t):
    a = pd.concat(
        [
            pd.read_parquet(root / (n + "_full.parquet"))
            for n in t["info"].county.unique()
        ],
        verify_integrity=True,
    )
    require(
        np.allclose(
            a.loc[t.index].accredited_s.to_numpy(float),
            t.census.accredited_s.to_numpy(float),
        ),
        "Fallback support",
    )
    v = {}
    for k in METHODS:
        m = a.accredited_s.copy()
        m.loc[t.index] = t[k].accredited_s.astype(float)
        v[k] = m
    return dict(
        n=len(a),
        methods={
            k: dict(mae=float(w.mean()), learned_minus=ci(v["learned"] - w))
            for k, w in v.items()
        },
    )


def bands(cal, d):
    z = {}
    for k in METHODS:
        q = radius(cal[k].max_s)
        hit = 100.0 * d[k].max_s.le(q)
        near = d.census.gap_m.le(50)
        z[k] = dict(width_s=2 * q, hit=ci(hit), near=ci(hit[near]), far=ci(hit[~near]))
    z["previous_spatial_range"] = dict(
        width_s=float(d["info"].spatial_width.mean()), hit=ci(d["info"].spatial_hit)
    )
    return z


def run(root, dest, tag=11):
    def read(i):
        return pd.read_parquet(root / f"peer{i}.parquet")

    a = pd.concat([read(8), read(9)], verify_integrity=True)
    model = fit(a)
    c = decide(read(10), model)
    x = decide(read(tag), model)
    folds = [set(y.index.str[:5]) for y in [a, c, x]]
    require(sum(map(len, folds)) == len(set.union(*folds)), "Held county reused")
    z = dict(
        development=len(a),
        calibration=report(c),
        all=report(x),
        fallback=fallback(root, x),
        bands=bands(c, x),
        groups={},
    )
    q = x["info"]
    groups = {
        "strict": q.strict,
        "near": q.gap_m.le(50),
        "far": q.gap_m.gt(50),
        "used": q.learned_use,
        "kept": ~q.learned_use,
    }
    groups.update({n: q.county.eq(n) for n in q.county.unique()})
    for k, mask in groups.items():
        if mask.any():
            z["groups"][k] = report(x[mask])
    x.to_parquet(root / f"decision{tag}.parquet", compression="zstd")
    (dest / f"decision{tag}.json").write_text(
        json.dumps(z, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
