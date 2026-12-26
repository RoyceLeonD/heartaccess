"""Reconstruct route choices on the withheld destination test and score exact router units."""

import json, sys
from pathlib import Path
import pandas as pd, numpy as np
from interval05 import load, medoid
from geography import spatial
from contest19 import SPEC
from validate import DEST, DRIVES, MILES
from blocks import require
from abstain11 import ci
from gate19 import consensus

COLS = DEST + DRIVES[:2] + MILES + ["road_gap_m"]


def combine(a, b, flag):
    v = a[COLS].copy()
    v.loc[flag, COLS] = b.loc[flag, COLS].to_numpy()
    return v


def metrics(a, r):
    z = a.loc[r.block_id].reset_index(drop=True)
    r = r.reset_index(drop=True)
    e = pd.DataFrame()
    for side in ["clinic", "accredited"]:
        for name in ["seconds", "meters"]:
            k = side + "_" + name
            e[k] = (z[k].astype(float) - r[k].astype(float)).abs()
        k = side + "_id"
        e[side + "_wrong_pct"] = 100.0 * z[k].ne(r[k])
    e["loss"] = (e.clinic_seconds + e.accredited_seconds) / 2 + (
        e.clinic_meters + e.accredited_meters
    ) / 30
    e["any_wrong_pct"] = e[["clinic_wrong_pct", "accredited_wrong_pct"]].max(axis=1)
    e["gap50_pct"] = z.road_gap_m.le(50) * 100.0
    return e.groupby(r.block_id).mean()


def report(x):
    d = dict(
        blocks=len(x),
        tracts=x.index.str[:11].nunique(),
        changed=int(x["info"].switch.sum()),
        methods={},
    )
    for k in ["census", "geographic", "medoid", "learned", "vote", "rescue"]:
        y = x[k]
        change = x.vote - y
        far = change.where(x["info"].gap_m.gt(50), 0.0, axis=0)
        d["methods"][k] = dict(
            means=y.mean().to_dict(),
            far_vote_minus_learned=(
                {c: ci(far[c]) for c in y.columns} if k == "learned" else {}
            ),
            vote_minus={c: ci(change[c]) for c in y.columns},
            worse=int(change.loss.gt(1e-8).sum()),
            better=int(change.loss.lt(-1e-8).sum()),
            wrong_higher=int(change.any_wrong_pct.gt(0).sum()),
            wrong_lower=int(change.any_wrong_pct.lt(0).sum()),
        )
    return d


def run(folder, work, dest, region="contest"):
    require(region in ("contest", "fresh"), "Region")
    spec = (
        SPEC
        if region == "contest"
        else {
            "lake_il": ("17097", 60, 222574, "IL", "illinois"),
            "ingham": ("26065", 80, 82679, "MI", "michigan"),
        }
    )
    root = folder / "p19" / region
    y = pd.read_parquet(
        root / ("gate21.parquet" if region == "contest" else "gate22.parquet")
    )
    out = []
    for k, (fips, source, n, st, slug) in spec.items():
        t, r, _ = load(root, k)
        u = y["info"][y["info"].county.eq(k)]
        old = pd.read_parquet(folder / f"p1/cache/{st}.residential.parquet")
        require(
            not u.index.str[:11].isin(old.block_id.str[:11]).any()
            and not t.way.isin(old.way).any(),
            "Earlier geography",
        )
        a = pd.read_parquet(root / f"{st}_control_routes.parquet")
        a = a[a.block_id.isin(u.index) & a.status.eq(0)]
        require(
            a.feature_id.is_unique
            and set(a.feature_id)
            == set(r[r.route_status.eq("both") & r.block_id.isin(u.index)].feature_id)
            and len(a) == u.controls.sum(),
            "Control linkage",
        )
        t = t[t.block_id.isin(u.index)]
        base = (
            pd.read_parquet(work / f"block/results/{st}.parquet")
            .set_index("block_id")
            .loc[u.index]
        )
        m = medoid(t).loc[u.index]
        g = spatial(t, u.index).loc[u.index]
        v = consensus(t, base, m, g)
        require(v.eq(u.switch).all(), "Switch mismatch")
        learned = combine(base, m, u.learned_use)
        require(
            learned[DEST].equals(base[DEST])
            or np.array_equal(learned[DEST], base[DEST]),
            "Learned destinations",
        )
        pred = dict(
            census=base,
            geographic=g,
            medoid=m,
            learned=learned,
            rescue=combine(base, m, u.use),
            vote=combine(learned, m, v),
        )
        data = {k: metrics(p, a) for k, p in pred.items()}
        for method, e in data.items():
            for c in ["clinic_wrong_pct", "accredited_wrong_pct"]:
                require(
                    np.allclose(e[c], y[method].loc[e.index, c]), "Destination mismatch"
                )
        data["info"] = u[["county", "switch", "gap_m"]]
        out.append(pd.concat(data, axis=1))
    x = pd.concat(out, verify_integrity=True)
    require(set(x.index) == set(y.index), "Missing block")
    x.to_parquet(root / "exact.parquet", compression="zstd")
    groups = {
        "all": x,
        "changed": x[x["info"].switch.eq(1)],
        "near": x[x["info"].gap_m.le(50)],
        "far": x[x["info"].gap_m.gt(50)],
    }
    groups.update(dict(list(x.groupby(x["info"].county))))
    (dest / region / "exact.json").write_text(
        json.dumps(
            {k: report(v) for k, v in groups.items() if len(v)},
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), *sys.argv[4:])
