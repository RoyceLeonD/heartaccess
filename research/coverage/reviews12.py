"""Compare independent-edge diagnostics at the same number of reviews per region."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from ambiguity11 import flag
from blocks import require


def rank(a, b):
    # Prefer warnings from both searches, then smaller gap margins. Never use outcomes.
    margin = pd.concat([(d.d2 - d.d1).where(d.warn) for d in (a, b)], axis=1).min(
        axis=1
    )
    order = pd.DataFrame(
        dict(votes=a.warn.astype(int) + b.warn.astype(int), margin=margin, key=a.key)
    )
    return order.sort_values(
        ["votes", "margin", "key"], ascending=[False, True, True]
    ).index


def compare(a, b):
    for c in ["key", "status", "block_id", "ref_status", "d1", "error_s", "wrong"]:
        require(a[c].equals(b[c]), "Different primary or reference")
    require((b.d2.lt(0) | b.d2.ge(a.d2 - 0.01)).all(), "Distance order")
    for d in (a, b):
        require(d.warn.equals(flag(d)), "Flag drift")
    mask = a.status.eq(0) & a.ref_status.eq(0)
    out = dict(
        records=len(a),
        common=int(mask.sum()),
        available_only_primary=int((a.status.eq(0) & ~mask).sum()),
        available_only_ref=int((a.ref_status.eq(0) & ~mask).sum()),
    )
    a, b = a[mask], b[mask]
    n = int(a.warn.sum())
    require(n and a.key.is_unique, "Invalid budget")
    warning = a.index.isin(rank(a, b)[:n])
    gap = a.index.isin(
        a.sort_values(["d1", "key"], ascending=[False, True]).head(n).index
    )
    event = a.error_s.ge(60)
    out.update(
        events=int(event.sum()),
        wrong=int(a.wrong.sum()),
        budget=n,
        tracts=a.block_id.str[:11].nunique(),
    )
    for name, sel in [
        ("gap", gap),
        ("previous", a.warn),
        ("independent_unbudgeted", b.warn),
        ("vote", warning),
    ]:
        count = int(sel.sum())
        caught = int((sel & event).sum())
        z = out[name] = dict(
            n=count,
            captured=caught,
            wrong=int((sel & a.wrong).sum()),
            precision=caught / count if count else None,
            recall=caught / out["events"] if out["events"] else None,
            near50=int((sel & a.road_gap_m.le(50)).sum()),
        )
        for key, base in [("previous", a.warn), ("gap", gap)]:
            diff = (sel & event).astype(int) - (base & event).astype(int)
            v = (
                pd.DataFrame(dict(delta=diff, events=event))
                .groupby(a.block_id.str[:11])
                .sum()
            )
            s = v.to_numpy()[
                np.random.default_rng(1212).integers(len(v), size=(5000, len(v)))
            ].sum(axis=1)
            s = s[s[:, 1] > 0]
            z[key + "_contrast"] = dict(
                better=int(v.delta.gt(0).sum()),
                worse=int(v.delta.lt(0).sum()),
                change=int(diff.sum()),
                tract_ci_pp=(
                    np.quantile(100 * s[:, 0] / s[:, 1], [0.025, 0.975])
                    .round(4)
                    .tolist()
                    if len(s)
                    else None
                ),
                valid_draws=len(s),
            )
    return out


def run(folder, dest, names):
    out = {}
    for name in names:
        old = folder / ("p12" if name in ("genesee", "allegheny") else "p11")
        out[name] = compare(
            pd.read_parquet(old / f"{name}_shadow.parquet"),
            pd.read_parquet(folder / f"p12/{name}_independent.parquet"),
        )
    (dest / "reviews.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
