"""Constrain the selected pair, not all its neighbors. Do not fill missing blocks."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from abstain11 import METHODS, ci, decide, fit, loss
from blocks import require
from guard12 import guard
from interval05 import load, radius
from local06 import local_scale
from model02 import errors
from model08 import locate
from transfer11 import scale
from validate import DEST, DRIVES, MILES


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
    for k in ["time", "joint"]:
        chosen = (
            t[t.match]
            .sort_values([k, "dist", "way"])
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
    return out, base.index.isin(chosen.index)


def evaluate(folder, work, tag, model):
    parent = folder / ("p11" if tag < 12 else "p12" if tag == 14 else "p13")
    x = guard(decide(pd.read_parquet(parent / f"peer{tag}.parquet"), model))
    p = folder / f"p{tag}" if tag < 12 else parent
    frames = []
    for name, d in x.groupby(x["info"].county):
        t, r, _ = load(p, name)
        state = {"17": "IL", "13": "GA", "26": "MI", "48": "TX"}[d.index[0][:2]]
        base = (
            pd.read_parquet(work / f"block/results/{state}.parquet")
            .set_index("block_id")
            .loc[d.index]
        )
        y = r[r.block_id.isin(d.index) & r.route_status.eq("both")]
        pred, used = pick(t[t.block_id.isin(d.index)], base)
        d = d.copy()
        d["info", "selected"] = used
        for k, v in pred.items():
            e = errors(v, y).loc[d.index]
            for c in ["clinic", "accredited"]:
                e[c + "_max"] = (
                    (v.loc[y.block_id, c + "_seconds"].to_numpy(float) - y[c] * 60)
                    .abs()
                    .groupby(y.block_id)
                    .max()
                )
            e["max_s"] = e[["clinic_max", "accredited_max"]].max(axis=1).round(6)
            require(np.isfinite(e.to_numpy(float)).all(), "Incomplete pair")
            d = pd.concat([d, pd.concat({k: e}, axis=1)], axis=1)
        same = d["info"].safe_use
        require(
            np.allclose(d.time[same].astype(float), d.guard[same].astype(float)),
            "Changed pass 12 choices",
        )
        frames.append(d)
    return pd.concat(frames, verify_integrity=True)


ALL = METHODS + ["guard", "time", "joint"]


def report(x):
    q = x["info"]
    methods = {}
    for k in ALL:
        v = x[k]
        methods[k] = dict(
            means=v.mean().round(6).to_dict(),
            paired_loss=float(loss(v).mean()),
            contrasts={
                j: dict(
                    **{
                        c: ci(x[j][c] - v[c])
                        for c in [
                            "clinic_s",
                            "accredited_s",
                            "clinic_mi",
                            "accredited_mi",
                        ]
                    },
                    loss=ci(loss(x[j]) - loss(v)),
                )
                for j in ["time", "joint"]
            },
        )
    return dict(
        n=len(x),
        tracts=x.index.str[:11].nunique(),
        refs=int(q.controls.sum()),
        units=int(q.units.sum()),
        eligible=int(q.selected.sum()),
        prior=int(q.safe_use.sum()),
        methods=methods,
    )


def bands(cal, x, k):
    # Margins cover both route times for all paired controls per block.
    pooled = local_scale(cal[k].max_s, scale(cal))
    factors = [
        local_scale(v[k].max_s, scale(v)) for _, v in cal.groupby(cal["info"].county)
    ]

    def audit(m):
        hit = 100.0 * x[k].max_s.le(m)
        regions = hit.groupby(x["info"].county).mean()
        return dict(
            coverage=ci(hit),
            width=float(2 * np.mean(m)),
            county=regions.to_dict(),
            minimum=float(regions.min()),
        )

    return dict(
        uniform=audit(radius(cal[k].max_s)),
        scaled=audit(np.ceil(pooled * scale(x))),
        regional=audit(np.ceil(max(factors) * scale(x))),
    )


def run(folder, work, dest, tags):
    train = pd.concat(
        [pd.read_parquet(folder / f"p11/peer{i}.parquet") for i in (8, 9)],
        verify_integrity=True,
    )
    model = fit(train)
    get = lambda i: evaluate(folder, work, i, model)
    cal = pd.concat([get(10), get(11)], verify_integrity=True)
    seen = set(train.index.str[:5]) | set(cal.index.str[:5])
    for tag in tags:
        x = get(tag)
        require(not seen.intersection(x.index.str[:5]), "Leakage")
        seen.update(x.index.str[:5])
        info = x["info"]
        out = dict(
            all=report(x),
            groups={},
            bands={
                k: bands(cal, x, k)
                for k in ["census", "balanced", "guard", "time", "joint"]
            },
            fallback={},
        )
        masks = {
            "near": info.gap_m.le(50),
            "far": info.gap_m.gt(50),
            "formerly_kept": ~info.safe_use,
            "added": info.selected & ~info.safe_use,
            "no_match": ~info.selected,
        }
        masks.update({n: info.county.eq(n) for n in info.county.unique()})
        for n, m in masks.items():
            if m.any():
                out["groups"][n] = report(x[m])
        root = folder / ("p12" if tag == 14 else "p13")
        a = pd.concat(
            [pd.read_parquet(root / f"{n}_full.parquet") for n in info.county.unique()],
            verify_integrity=True,
        )
        require(
            np.allclose(
                a.loc[x.index].astype(float), x.census[a.columns].astype(float)
            ),
            "Fallback",
        )
        out["assessed"] = len(a)
        for name in ALL:
            r = a.astype(float).copy()
            r.loc[x.index] = x[name][a.columns].astype(float)
            out["fallback"][name] = dict(
                mean=r.mean().round(6).to_dict(),
                change={
                    k: ci(r[k] - a[k])
                    for k in ["clinic_s", "accredited_s", "clinic_mi", "accredited_mi"]
                },
            )
        x.to_parquet(folder / f"p13/choice{tag}.parquet", compression="zstd")
        (dest / f"choice{tag}.json").write_text(
            json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n"
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), list(map(int, sys.argv[4:])))
