"""Require simultaneous time and distance coverage across both destinations and all controls."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from abstain11 import ci, fit
from blocks import require
from geography import spatial
from interval05 import load, medoid
from local06 import local_scale
from gate19 import frame, pick
from transfer11 import scale


def measure(src, work, x):
    rows = []
    for n, u in x.groupby(x["info"].county):
        t, r, _ = load(src, n)
        f = t[t.block_id.isin(u.index)]
        y = r[r.block_id.isin(u.index) & r.route_status.eq("both")]
        st = {"48": "TX", "26": "MI", "13": "GA", "17": "IL"}[u.index[0][:2]]
        b = (
            pd.read_parquet(work / f"block/results/{st}.parquet")
            .set_index("block_id")
            .loc[u.index]
        )
        preds, _ = pick(f, b)
        m = medoid(f)
        use = u["info"].learned_use
        learned = b.copy()
        for col in [
            "clinic_seconds",
            "clinic_meters",
            "accredited_seconds",
            "accredited_meters",
        ]:
            learned[col] = np.where(
                use, m.loc[u.index, col].to_numpy(float), b[col].to_numpy(float)
            )
        methods = dict(
            census=b,
            geographic=spatial(f, u.index),
            learned=learned,
            prior=preds["prior"],
            joint=preds["joint"],
            vote=learned.copy(),
            rescue=b.copy(),
        )
        for col in [
            "clinic_seconds",
            "clinic_meters",
            "accredited_seconds",
            "accredited_meters",
        ]:
            methods["vote"][col] = np.where(
                u["info"].switch.eq(1),
                m.loc[u.index, col].to_numpy(float),
                learned[col].to_numpy(float),
            )
            methods["rescue"][col] = np.where(
                u["info"].use,
                m.loc[u.index, col].to_numpy(float),
                b[col].to_numpy(float),
            )
        out = pd.DataFrame(dict(county=n, scale=scale(u), near=u["info"].gap_m.le(50)))
        for k, v in methods.items():
            time = []
            distance = []
            for h in ["clinic", "accredited"]:
                z = v.loc[y.block_id]
                tdiff = (z[h + "_seconds"].to_numpy(float) - y[h] * 60).abs()
                ddiff = (
                    z[h + "_meters"].to_numpy(float)
                    - y[h + "_miles"].astype(float) * 1609.344
                ).abs()
                time.append(tdiff.groupby(y.block_id).max())
                distance.append(ddiff.groupby(y.block_id).max())
                require(
                    np.allclose(
                        ddiff.groupby(y.block_id).mean().loc[u.index] / 1609.344,
                        u[k][h + "_mi"].astype(float),
                    ),
                    f"Distance replay {n} {k} {h}",
                )
            out[k + "_time"] = pd.concat(time, axis=1).max(axis=1).round(6)
            out[k + "_distance"] = pd.concat(distance, axis=1).max(axis=1).round(6)
            require(
                np.allclose(out[k + "_time"], u[k].max_s.astype(float)), "Time replay"
            )
        require(not out.isna().any().any(), "Missing")
        rows.append(out)
    return pd.concat(rows, verify_integrity=True)


def run(folder, work, dest):
    root = folder / "p19"
    model = fit(
        pd.concat(
            [pd.read_parquet(folder / f"p11/peer{i}.parquet") for i in [8, 9]],
            verify_integrity=True,
        )
    )
    cal = pd.concat(
        [
            measure(folder / f"p{k}", work, frame(folder, work, k, model))
            for k in (10, 11)
        ],
        verify_integrity=True,
    )
    out = {}
    for label, p, i in [
        ("assessor", root, 19),
        ("gregg", root / "transfer", 20),
        ("contest", root / "contest", 21),
        ("fresh", root / "fresh", 22),
    ]:
        x = measure(p, work, pd.read_parquet(p / f"gate{i}.parquet"))
        require(
            not set(x.index.str[:5]) & set(cal.index.str[:5]), "Calibration overlap"
        )
        x.to_parquet(p / "band_residuals.parquet", compression="zstd")
        out[label] = {}
        for k in [
            "census",
            "geographic",
            "learned",
            "joint",
            "prior",
            "vote",
            "rescue",
        ]:

            def factor(v):
                return max(
                    local_scale(v.loc[g.index], g.scale)
                    for _, g in cal.groupby("county")
                )

            a = factor(cal[k + "_time"])
            b = factor(cal[k + "_distance"])
            # Preserve the ratio of the two marginal scales, only widen.
            joint = max(
                1.0, factor(np.maximum(cal[k + "_time"] / a, cal[k + "_distance"] / b))
            )

            def evaluate(r):
                tm = np.ceil(a * r * x.scale)
                dm = np.ceil(b * r * x.scale)
                ok = 100.0 * (x[k + "_time"].le(tm) & x[k + "_distance"].le(dm))
                return dict(
                    coverage=ci(ok),
                    by_county=ok.groupby(x.county).mean().to_dict(),
                    by_gap=ok.groupby(x.near.map({True: "near", False: "far"}))
                    .mean()
                    .to_dict(),
                    width_s=2 * tm.mean(),
                    width_m=2 * dm.mean(),
                )

            out[label][k] = dict(
                marginal=evaluate(1.0), joint=evaluate(joint), multiplier=joint
            )
            if label == "fresh":
                c = pd.read_parquet(root / "contest/band_residuals.parquet")
                require(
                    set(c.index.str[:5]).isdisjoint(x.index.str[:5]), "Reused geography"
                )
                require(set(c.county) == {"cook_il", "harris"}, "Calibration")
                widened = max(
                    [joint]
                    + [
                        local_scale(
                            np.maximum(g[k + "_time"] / a, g[k + "_distance"] / b),
                            g.scale,
                        )
                        for _, g in c.groupby("county")
                    ]
                )
                out[label][k].update(
                    competitive=evaluate(widened), relative_width=widened / joint
                )
    (dest / "bands.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
