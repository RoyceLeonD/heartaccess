"""Blind test of a remote-block medoid rule and joint distance/time bands."""

import sys, json
from pathlib import Path
import numpy as np, pandas as pd
from blocks import require
from abstain11 import ci, fit, decide
from interval05 import load, medoid
from geography import spatial
from local06 import local_scale
from transfer11 import scale
from contest19 import contest
from check19 import combine, metrics
from gate19 import consensus, pick
from validate import DEST

METHODS = [
    "census",
    "learned",
    "geographic",
    "medoid",
    "vote",
    "remote",
    "joint",
    "prior",
]


def remote(info, m, g):
    # Allow a medoid with at least four mapped ways in a far block,
    # only if it and the geographic origin agree on both destinations.
    return info.learned_use | (
        info.gap_m.gt(50) & info.ways.ge(4) & m[DEST].eq(g[DEST]).all(axis=1)
    )


def collect(folder, work, x, test):
    rows = []
    for name, u in x.groupby(x["info"].county):
        info = u["info"]
        st = {"48": "TX", "26": "MI", "17": "IL", "13": "GA"}[u.index[0][:2]]
        base = pd.read_parquet(work / f"block/results/{st}.parquet").set_index(
            "block_id"
        )
        b = base.loc[u.index]
        t, r, _ = load(folder, name)
        f = t[t.block_id.isin(b.index)]
        y = r[r.block_id.isin(b.index) & r.route_status.eq("both")].copy()
        if test:
            exact = pd.read_parquet(folder / f"{st}_control_routes.parquet")
            exact = exact[
                exact.region.eq(name)
                & exact.block_id.isin(b.index)
                & exact.status.eq(0)
            ]
            require(
                len(exact) == info.controls.sum()
                and set(y.feature_id) == set(exact.feature_id),
                "Exact",
            )
            require(
                np.array_equal(f.groupby("block_id").size().loc[info.index], info.ways),
                "Way count",
            )
        m = medoid(f).loc[b.index]
        g = spatial(f, b.index).loc[b.index]
        learned = combine(b, m, info.learned_use)
        sw = consensus(f, b, m, g)
        use = remote(info, m, g)
        preds = dict(
            census=b,
            learned=learned,
            medoid=m,
            geographic=g,
            vote=combine(learned, m, sw),
            remote=combine(b, m, use),
        )
        previous, _ = pick(f, b)
        for k in ["joint", "prior"]:
            preds[k] = previous[k].loc[b.index]
        z = pd.DataFrame(
            dict(
                county=name,
                scale=scale(u),
                far=info.gap_m.gt(50),
                controls=info.controls,
                units=info.units,
                changed=use.ne(info.learned_use),
                dense=info.cell_share.lt(0.5),
                strict=info.strict,
            )
        )
        if test:
            z["competition"] = z.index.isin(contest(base))
        out = {"info": z}
        for k, v in preds.items():
            p = v.loc[y.block_id]
            e = metrics(v, exact) if test else pd.DataFrame(index=u.index)
            for kind, den, unit in [
                ("seconds", 60, ""),
                ("meters", 1609.344, "_miles"),
            ]:
                residual = []
                for side in ["clinic", "accredited"]:
                    col = side + "_" + kind
                    diff = p[col].to_numpy(float) - y[side + unit].astype(float) * den
                    residual.append(diff.abs().groupby(y.block_id).max())
                    if test:
                        signed = v.loc[exact.block_id, col].to_numpy(float) - exact[
                            col
                        ].astype(float)
                        e[col + "_bias"] = signed.groupby(exact.block_id).mean()
                e[kind + "_max"] = pd.concat(residual, axis=1).max(axis=1)
            if test and k in ["joint", "prior"]:
                require(
                    np.allclose(
                        e.clinic_wrong_pct.astype(float),
                        u[k].loc[e.index, "clinic_wrong_pct"].astype(float),
                    )
                    and np.allclose(
                        e.accredited_wrong_pct.astype(float),
                        u[k].loc[e.index, "accredited_wrong_pct"].astype(float),
                    ),
                    "Previous destinations",
                )
                require(
                    np.allclose(
                        e.seconds_max,
                        u[k].loc[e.index, "max_s"].astype(float),
                        atol=1e-5,
                    ),
                    "Previous times",
                )
            out[k] = e
        rows.append(pd.concat(out, axis=1))
    a = pd.concat(rows, verify_integrity=True)
    require(not a.isna().any().any(), "Missing")
    return a


def band(cal, k):
    def factor(x):
        return max(
            local_scale(x.loc[z.index], z.scale)
            for _, z in cal["info"].groupby("county")
        )

    t = cal[k].seconds_max
    d = cal[k].meters_max
    a, b = factor(t), factor(d)
    j = max(1.0, factor(np.maximum(t / a, d / b)))
    return a * j, b * j


def summary(x):
    z = x["info"]
    out = dict(
        blocks=len(z),
        tracts=z.index.str[:11].nunique(),
        units=int(z.units.sum()),
        controls=int(z.controls.sum()),
        changed=int(z.changed.sum()),
        methods={},
    )
    for k in METHODS:
        e = x[k]
        v = dict(
            means=e.mean().round(6).to_dict(),
            county_equal_loss=e.loss.groupby(z.county).mean().mean(),
            p95_loss=e.loss.quantile(0.95),
        )
        if k in ["medoid", "remote", "geographic", "vote", "joint", "prior"]:
            v["minus"] = {
                r: {j: ci(e[j] - x[r][j]) for j in ["loss", "any_wrong_pct"]}
                for r in ["learned", "geographic", "census", "joint", "prior"]
                if r != k
            }
        out["methods"][k] = v
    return out


def run(folder, work, dest):
    p = folder / "p20/contest"
    train = pd.concat(
        [pd.read_parquet(folder / f"p11/peer{i}.parquet") for i in (8, 9)],
        verify_integrity=True,
    )
    model = fit(train)
    cal = pd.concat(
        [
            collect(
                folder / f"p{i}",
                work,
                decide(pd.read_parquet(folder / f"p11/peer{i}.parquet"), model),
                False,
            )
            for i in [10, 11]
        ],
        verify_integrity=True,
    )
    x = collect(p, work, pd.read_parquet(p / "gate21.parquet"), True)
    old = pd.read_parquet(p / "exact.parquet")
    require(
        set(x.index.str[:5]).isdisjoint(
            set(train.index.str[:5]) | set(cal.index.str[:5])
        ),
        "Reused",
    )
    z = x["info"]
    out = {}
    for k in METHODS:
        if k in old.columns.levels[0]:
            require(
                np.allclose(
                    x[k][old[k].columns].astype(float),
                    old[k].loc[x.index].astype(float),
                ),
                "Replay " + k,
            )
        x = x.copy()
        a, b = band(cal, k)
        for kind, mult in [
            ("joint", 1.0),
            ("wide", 1.26),
            ("selective", np.where(z.competition, 1.26, 1.0)),
        ]:
            ts = np.ceil(a * z.scale * mult)
            ds = np.ceil(b * z.scale * mult)
            x[k, kind + "_coverage"] = 100.0 * (
                x[k].seconds_max.le(ts) & x[k].meters_max.le(ds)
            )
            x[k, kind + "_width_s"] = 2 * ts
            x[k, kind + "_width_m"] = 2 * ds
    x.to_parquet(p / "model.parquet", compression="zstd")
    cal.to_parquet(p / "cal.parquet", compression="zstd")
    masks = {
        "all": z.units.gt(0),
        "competing": z.competition,
        "ordinary": ~z.competition,
        "near": ~z.far,
        "far": z.far,
        "changed": z.changed,
        "concentrated": z.dense,
        "distributed": ~z.dense,
        "strict": z.strict,
    }
    for name in sorted(z.county.unique()):
        masks[name] = z.county.eq(name)
        masks[name + "_competing"] = masks[name] & z.competition
    for name, m in masks.items():
        if m.any():
            out[name] = summary(x[m])
    (dest / "transfer.json").write_text(
        json.dumps(out, allow_nan=False, indent=1) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
