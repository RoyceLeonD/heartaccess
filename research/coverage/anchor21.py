"""Retain some Census influence under sparse support. Never construct a synthetic route."""

from pathlib import Path
import sys, json
from bands21 import (
    ST,
    load,
    spatial,
    medoid,
    fit,
    decide,
    pick,
    combine,
    metrics,
    require,
    ci,
)
import pandas as pd, numpy as np
from model08 import locate
from check19 import COLS, DEST, DRIVES, MILES


def anchor(t, b, joint):
    x = locate(t)
    n = x.groupby("block_id").size()
    sparse = n[n * 2 < b.loc[n.index].housing_units].index
    x = x[x.block_id.isin(sparse)].copy()
    x["weight"] = 1 / np.sqrt(x.groupby(["block_id", "u", "v"]).way.transform("size"))
    cols = DRIVES[:2] + MILES
    out = joint[COLS].copy()
    for block, q in x.groupby("block_id"):
        q = q.sort_values("way")
        target = b.loc[block]
        ok = q[DEST].eq(target[DEST], axis=1).all(axis=1).to_numpy()
        if not ok.any():
            continue
        a = q[cols].to_numpy(float) / [1, 1, 15, 15]
        c = target[cols].to_numpy(float) / [1, 1, 15, 15]
        w = q.weight.to_numpy()
        cost = np.abs(a[:, None] - a[None, :]).sum(axis=2) @ w
        cost += 0.25 * w.sum() * np.abs(a - c).sum(axis=1)
        row = np.argmin(np.where(ok, cost, np.inf))
        out.loc[block, COLS] = q.iloc[row][COLS].values
    require(np.array_equal(out[DEST], b.loc[out.index, DEST]), "Destination drift")
    return out


def run(work, dest):
    root = Path("p21/reserve")
    train = pd.concat(
        [pd.read_parquet(f"p11/peer{i}.parquet") for i in [8, 9]], verify_integrity=True
    )
    x = decide(pd.read_parquet(root / "peer21.parquet"), fit(train))
    prev = [
        train,
        pd.read_parquet("p20/contest/cal.parquet"),
        pd.read_parquet("p21/dev.parquet"),
    ] + [
        pd.read_parquet(f"p21/{k}/scores.parquet")
        for k in ["fresh", "orange", "competing"]
    ]
    require(
        all(set(x.index.str[:5]).isdisjoint(z.index.str[:5]) for z in prev), "Overlap"
    )
    rows = []
    for name, u in x.groupby(x["info"].county):
        st = ST[u.index[0][:2]]
        b = (
            pd.read_parquet(work / f"block/results/{st}.parquet")
            .set_index("block_id")
            .loc[u.index]
        )
        f, y, _ = load(root, name)
        t = f[f.block_id.isin(b.index)]
        r = pd.read_parquet(root / f"{st}_control_routes.parquet")
        r = r[r.status.eq(0) & r.region.eq(name) & r.block_id.isin(b.index)]
        require(
            len(r) == u["info"].controls.sum()
            and set(r.feature_id)
            == set(y[y.route_status.eq("both") & y.block_id.isin(b.index)].feature_id),
            "Controls",
        )
        m = medoid(t).loc[b.index]
        p = pick(t, b)[0]
        j = p["joint"].loc[b.index]
        alt = anchor(t, b, j)
        pred = dict(
            census=b,
            learned=combine(b, m, u["info"].learned_use),
            geographic=spatial(t, b.index).loc[b.index],
            medoid=m,
            joint=j,
            prior=p["prior"],
            anchor=alt,
        )
        z = u["info"][["county", "controls", "units", "gap_m", "ratio"]].copy()
        z["changed"] = alt[COLS].ne(j[COLS]).any(axis=1)
        rows.append(
            pd.concat(
                dict(info=z, **{k: metrics(v, r) for k, v in pred.items()}), axis=1
            )
        )
    a = pd.concat(rows, verify_integrity=True)
    require(a.notna().all().all(), "Missing")
    a.to_parquet(root / "anchor.parquet", compression="zstd")
    z = a["info"]
    masks = {
        "all": z.units.gt(0),
        "sparse": z.ratio.lt(0.5),
        "near_sparse": z.ratio.lt(0.5) & z.gap_m.le(50),
        "far_sparse": z.ratio.lt(0.5) & z.gap_m.gt(50),
        "changed": z.changed,
    }
    for n in sorted(z.county.unique()):
        masks[n] = z.county.eq(n) & z.ratio.lt(0.5)
    out = {}
    for name, mask in masks.items():
        v = a[mask]
        if len(v):
            out[name] = dict(
                blocks=len(v),
                tracts=v.index.str[:11].nunique(),
                controls=int(v["info"].controls.sum()),
                methods={
                    k: dict(
                        means=v[k].mean().to_dict(),
                        anchor_minus_loss=ci(v.anchor.loss - v[k].loss),
                    )
                    for k in pred
                },
            )
    (dest / "reserve/anchor.json").write_text(
        json.dumps(out, indent=1, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
