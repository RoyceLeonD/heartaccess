"""Can county-balanced differences in route loss improve on a fixed density cutoff?"""

import numpy as np, pandas as pd, json, sys
from pathlib import Path
from sklearn.ensemble import HistGradientBoostingRegressor
from switch22 import ci, require, report, METHODS, GROUPS


def features(z):
    return pd.DataFrame(
        dict(
            ways=z.ways,
            units=z.units,
            ratio=z.ways / z.units,
            gap=z.gap_m,
            strict=z.strict.astype(float),
            competition=z.competition.astype(float),
        ),
        index=z.index,
    )


def develop():
    data = []
    for k in ["p21/fresh", "p21/competing", "p21/orange", "p22/first", "p22/second"]:
        t = pd.read_parquet(k + "/scores.parquet")
        z = features(t["info"])
        z["benefit"] = (t.joint.loss - t.learned.loss).clip(-60, 60)
        data.append(z)
    a = pd.concat(data, verify_integrity=True)
    require(
        set(a.index.str[:5]).isdisjoint(v[0] for v in GROUPS["reserve"].values()),
        "Overlap",
    )
    return a


def fit(a):
    w = 1 / a.groupby(a.index.str[:5]).benefit.transform("size")
    return HistGradientBoostingRegressor(
        max_iter=30,
        learning_rate=0.06,
        max_leaf_nodes=4,
        min_samples_leaf=100,
        random_state=22,
        early_stopping=False,
    ).fit(a.drop(columns="benefit"), a.benefit, sample_weight=w / w.mean())


def run(dest):
    a = develop()
    d = Path("p22/reserve")
    t = pd.read_parquet(d / "scores.parquet")
    z = t["info"].copy()
    require(set(a.index.str[:5]).isdisjoint(z.index.str[:5]), "Overlap")
    z["use"] = fit(a).predict(features(z)) > 0
    y = t.learned.where(z.use, t.joint, axis=0)
    require(y.any_wrong_pct.eq(t.census.any_wrong_pct).all(), "Destination change")
    x = pd.concat([t, pd.concat({"adaptive": y}, axis=1)], axis=1)
    x["info", "use"] = z.use
    x.to_parquet(d / "adaptive.parquet", compression="zstd")
    out = dict(
        development=len(a),
        counties=a.index.str[:5].nunique(),
        selected=int(z.use.sum()),
        groups={},
    )
    masks = {
        "all": z.units.gt(0),
        "near": z.gap_m.le(50),
        "far": z.gap_m.gt(50),
        "competing": z.competition,
        "sparse": z["sparse"],
        "dense": ~z["sparse"],
    }
    for n in sorted(z.county.unique()):
        masks[n] = z.county.eq(n)
    for n, m in masks.items():
        if not m.any():
            continue
        b = report(x[m], "adaptive")
        b["methods"]["switch"] = dict(
            means=t["switch"][m].mean().to_dict(),
            candidate_minus_loss=ci(y.loss[m] - t["switch"].loss[m]),
        )
        out["groups"][n] = b
    (dest / "reserve/alternative.json").write_text(
        json.dumps(out, indent=1, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
