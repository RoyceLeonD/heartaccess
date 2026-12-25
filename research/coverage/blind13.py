"""Rank all paired primaries without access to any control field or route.
Missing controls cost a review. Never replace an unreachable control with a route.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from extent13 import order
from reviews12 import rank

FEATURES = ["warn", "d1", "d2", "ratio", "alt_status", "dest_diff", "key"]


def select(a, b):
    require(
        list(a.columns) == list(b.columns) == FEATURES and a.key.equals(b.key),
        "Feature order",
    )
    n = int(a.warn.sum())
    picks = dict(
        gap=a.sort_values(["d1", "key"], ascending=[False, True]).index,
        previous=a.index[a.warn],
        vote=rank(a, b),
        independent=b.assign(margin=b.d2 - b.d1)
        .sort_values(["warn", "margin", "key"], ascending=[False, True, True])
        .index,
        direction=order(a, b),
    )
    out = pd.DataFrame(
        {k: a.index.isin(ids[:n]) for k, ids in picks.items()}, index=a.index
    )
    locked = a.warn & (a.alt_status.ne(0) | a.dest_diff)
    require((out.sum() == n).all() and out.direction[locked].all(), "Budget or lock")
    return out


def score(a, picks, mask):
    a = a[mask]
    sel = picks.loc[a.index]
    common = a.ref_status.eq(0)
    event = common & a.error_s.ge(60)
    wrong = common & a.wrong
    tr = a.block_id.str[:11]
    z = dict(
        rows=len(a),
        common=int(common.sum()),
        minute=int(event.sum()),
        swaps=int(wrong.sum()),
        tracts=tr.nunique(),
        methods={},
    )
    for name, sel_i in sel.items():
        out = dict(
            reviewed=int(sel_i.sum()),
            unavailable=int((sel_i & ~common).sum()),
            events=int((sel_i & event).sum()),
            swaps=int((sel_i & wrong).sum()),
        )
        for k, flag in [("minute", event), ("swaps", wrong)]:
            delta = (sel.direction.astype(int) - sel_i.astype(int)) * flag
            f = pd.DataFrame(dict(delta=delta, total=flag)).groupby(tr).sum()
            boot = f.to_numpy(dtype=float)[
                np.random.default_rng(251313).integers(len(f), size=(5000, len(f)))
            ].sum(axis=1)
            v = boot[:, 1] > 0
            out[k + "_delta"] = dict(
                tracts_up=int(f.delta.gt(0).sum()),
                tracts_down=int(f.delta.lt(0).sum()),
                max_gain=int(f.delta.max()),
                draws=int(v.sum()),
                ci_pp=(
                    np.quantile(100 * boot[v, 0] / boot[v, 1], [0.025, 0.975])
                    .round(4)
                    .tolist()
                    if v.any()
                    else None
                ),
            )
        z["methods"][name] = out
    return z


def run(folder, dest, n):
    root = folder / "p13"
    state, loc = {
        "louisville": ("KY", root / "ky"),
        "nueces": ("TX", root),
        "genesee": ("MI", folder / "p12"),
    }[n]
    a, b = [
        pd.read_parquet(root / f"{n}_{k}.parquet") for k in ("shadow", "independent")
    ]
    s = pd.read_parquet(root / f"{n}_scores.parquet")
    require(a.key.equals(b.key) and a.key.equals(s.key), "Order")
    a["ratio"] = s.primary_search
    b["ratio"] = s.independent
    old = pd.read_parquet(folder / f"p1/cache/{state}.residential.parquet")
    fresh = s.fresh & a.status.eq(0)
    clean = fresh & ~a.block_id.str[:11].isin(old.block_id.str[:11])
    ways = pd.read_parquet(loc / "ways.parquet")
    require(a.key.equals(ways.key), "Alignment")
    out = {}
    for k, mask in [("block", fresh), ("tract", clean)]:
        if not mask.any():
            continue
        t = a[mask]
        picks = select(t[FEATURES], b.loc[mask, FEATURES])
        far = (
            np.hypot(
                t.lon_e6.astype(float) - ways.lon_e6[mask],
                t.lat_e6.astype(float) - ways.lat_e6[mask],
            )
            > 63
        )
        groups = dict(
            all=t.status.eq(0),
            near=t.road_gap_m.le(50),
            far=t.road_gap_m.gt(50),
            separate=far,
        )
        out[k] = {tag: score(t, picks, m) for tag, m in groups.items() if m.any()}
        picks.assign(key=t.key).to_parquet(
            root / f"{n}_{k}_review.parquet", compression="zstd", index=False
        )
    (dest / f"{n}_blind.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    for n in sys.argv[3:]:
        run(Path(sys.argv[1]), Path(sys.argv[2]), n)
