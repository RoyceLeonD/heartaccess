"""Predict paired time margin from mapped support, no reference count as a feature."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from holdout07 import TEST as CAL
from holdout08 import TEST
from interval05 import load
from local06 import local_scale
from model07 import ci, scale
from model08 import locate
from sklearn.ensemble import HistGradientBoostingRegressor
from transfer05 import bands
from transfer06 import TEST as FIT
from transfer06 import cohort, train

BASIC = ["units", "ways", "ratio"]
FULL = BASIC + [
    "tract_ratio",
    "tract_support",
    "cell_share",
    "dispersion",
    "nearest",
    "gap_mean",
    "gap_sd",
    "gap_m",
    "span_s",
    "distinct_pairs",
]


def features(t, base):
    x = locate(t)
    g = x.groupby("block_id")
    a = g.way.size().to_frame("ways")
    a["units"] = base.loc[a.index].housing_units.astype(float)
    a["ratio"] = a.ways / a.units
    tract = a.index.str[:11]
    by = base.groupby(base.index.str[:11]).housing_units.sum()
    a["tract_ratio"] = a.ways.groupby(tract).transform("sum") / tract.map(by)
    a["tract_support"] = a.units.groupby(tract).transform("sum") / tract.map(by)
    a["cell_share"] = (
        x.drop_duplicates(["block_id", "u", "v"]).groupby("block_id").size() / a.ways
    )
    a["dispersion"] = np.sqrt(g.east.var() + g.north.var())
    b = locate(base.loc[a.index])
    x["dist"] = np.hypot(
        x.east - x.block_id.map(b.east), x.north - x.block_id.map(b.north)
    )
    a["nearest"] = x.groupby("block_id").dist.min()
    a["gap_mean"] = g.road_gap_m.mean()
    a["gap_sd"] = g.road_gap_m.std()
    a["gap_m"] = b.road_gap_m
    return a


def frame(p, n, b):
    t, _, _ = load(p, n)
    return features(t, b)


def combine(a, f):
    require(f.ways.reindex(a.index).eq(a.ways).all(), "Different training support")
    x = a.join(
        f.drop(
            columns=["units", "ways", "gap_m"] if "gap_m" in a else ["units", "ways"]
        )
    )
    require(np.isfinite(x[FULL].to_numpy(dtype=float)).all(), "Incomplete features")
    return x


def fit_model(a, c, cols):
    m = HistGradientBoostingRegressor(
        loss="quantile",
        quantile=0.9,
        max_iter=50,
        max_leaf_nodes=8,
        min_samples_leaf=35,
        early_stopping=False,
        random_state=812,
    )
    m.fit(a[cols], a.range_resid)

    def raw(x):
        return pd.Series(m.predict(x[cols]), index=x.index).clip(lower=1)

    r = raw(c)
    q = local_scale(c.range_resid, r)
    return q, lambda x: np.ceil(q * raw(x))


def old(x, params):
    y = pd.DataFrame(index=x.index)
    for k, f in bands(x).items():
        m = params[k]
        y.loc[f.index, "prior"] = m["range"]
        y.loc[f.index, "census"] = m["census"]
        y.loc[f.index, "stratified"] = np.where(f.dense, m["high"], m["low"])
    return y


def summarize(x):
    report = dict(
        blocks=len(x),
        tracts=x.index.str[:11].nunique(),
        controls=int(x.controls.sum()),
        methods={},
    )
    for k in ["census", "prior", "stratified", "risk", "size", "spatial"]:
        resid = x.census_resid if k == "census" else x.range_resid
        span = 0 * x.span_s if k == "census" else x.span_s
        margin = x[k].clip(lower=1)
        x[k + "_hit"] = 100.0 * resid.le(margin)
        x[k + "_width"] = span + 2 * margin
        v = dict(coverage=ci(x[k + "_hit"]), width_s=ci(x[k + "_width"]))
        if len(x) >= 10:
            factor = local_scale(resid, margin)
            v.update(
                retrospective_width_s=round((span + 2 * margin * factor).mean(), 3),
                retrospective_pct=round(
                    100 * resid.le(margin * factor + 1e-9).mean(), 3
                ),
            )
        for key, ix in [
            ("mid", x.units.between(50, 199)),
            ("far", x.gap_m.gt(50)),
            ("discordant", x.distinct_pairs.gt(1)),
            ("thin_tract", x.tract_support.lt(0.25)),
            ("scarce_refs", x.refs_per_unit.lt(0.5)),
            ("other_refs", x.refs_per_unit.ge(0.5)),
        ]:
            if ix.any():
                v[key] = [int(ix.sum()), *ci(x.loc[ix, k + "_hit"])]
        report["methods"][k] = v
    for k, v in report["methods"].items():
        v["spatial_minus"] = {
            col: ci(x["spatial_" + col] - x[k + "_" + col]) for col in ["hit", "width"]
        }
    return report


def run(folder, work, dest, names):
    def base(st):
        return pd.read_parquet(work / f"block/results/{st}.parquet").set_index(
            "block_id"
        )

    def pool(p, spec):
        rows = {"all": [], "single": []}
        for name, st in spec.items():
            f = frame(p, name, base(st))
            for mode, ls in rows.items():
                ls.append(combine(pd.read_parquet(p / f"{name}_{mode}.parquet"), f))
        return {k: pd.concat(l, verify_integrity=True) for k, l in rows.items()}

    a = pool(folder / "p6", FIT)
    c = pool(folder / "p7", CAL)
    ca = base("CA")
    prev = [cohort(folder / "p5", n, ca) for n in ["sb", "alameda"]]
    out = {}
    for mode in ["all", "single"]:
        x = a[mode]
        y = c[mode]
        fit = set(x.index.str[:5])
        cal = set(y.index.str[:5])
        require(
            len(fit) == len(FIT) and len(cal) == len(CAL) and not fit & cal,
            "Calibration leakage",
        )
        saved = [p[mode][0] for p in prev]
        prior = train(saved)
        q = max(
            local_scale(v.range_resid, old(v, prior).stratified * scale(v, ca))
            for v in saved
        )
        models = {
            k: fit_model(x, y, cols) for k, cols in [("size", BASIC), ("spatial", FULL)]
        }
        report = dict(
            fit=len(x),
            calibration=len(y),
            multipliers={k: v[0] for k, v in models.items()},
            risk_scale=q,
            regions={},
        )
        results = []
        for n in names:
            b = base(TEST[n])
            root = folder / "p8"
            data = cohort(root, n, b)
            v, status = data[mode]
            require(
                not set(v.index.str[:5]) & (fit | cal | {"06001", "06071"}),
                "Test leakage",
            )
            t = combine(v, frame(root, n, b)).join(old(v, prior))
            # Audit strata only. Never pass these counts to a predictor.
            all_refs = data["all"][0]
            refs = all_refs.groupby(all_refs.index.str[:11])[
                ["controls", "units"]
            ].sum()
            t["refs_per_unit"] = t.index.str[:11].map(refs.controls / refs.units)
            t["risk"] = np.ceil(t.stratified.clip(lower=1) * scale(t, b) * q)
            for k, (_, predict) in models.items():
                t[k] = predict(t)
            report["regions"][n] = dict(status=status, **summarize(t))
            t.to_parquet(root / f"{n}_{mode}.parquet", compression="zstd")
            results.append(t)
        report["pooled"] = summarize(pd.concat(results, verify_integrity=True))
        out[mode] = report
        print(
            mode,
            [
                (k, v["coverage"][0], v["width_s"][0])
                for k, v in report["pooled"]["methods"].items()
            ],
            flush=True,
        )
    (dest / f"range_{names[0]}.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4:])
