"""Assess competing-edge warnings against identical review budgets ranked by gap alone."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require


def compare(t):
    d = t[t.status.eq(0) & t.ref_status.eq(0)].copy()
    d["miss"] = d.error_s.ge(60)
    n = int(d.warn.sum())
    require(n and d.key.is_unique, "Missing comparisons")
    ordered = d.sort_values(["d1", "key"], ascending=[False, True])
    d["gap_only"] = d.index.isin(ordered.head(n).index)
    d["caught"] = d.warn & d.miss
    d["baseline"] = d.gap_only & d.miss
    x = d.groupby(d.block_id.str[:11])[
        ["miss", "caught", "baseline", "warn", "gap_only"]
    ].sum()
    v = x.to_numpy(dtype=float)
    rng = np.random.default_rng(251211)
    ix = rng.integers(len(v), size=(5000, len(v)))
    a = v[ix].sum(axis=1)
    diff = a[:, 1] - a[:, 2]
    ci = lambda t: np.quantile(t, [0.025, 0.975]).round(4).tolist()
    return dict(
        common=len(d),
        budget=n,
        events=int(d.miss.sum()),
        captured=int(d.caught.sum()),
        gap_captured=int(d.baseline.sum()),
        warn_wrong=int((d.warn & d.wrong).sum()),
        gap_wrong=int((d.gap_only & d.wrong).sum()),
        total_wrong=int(d.wrong.sum()),
        overlap=int((d.warn & d.gap_only).sum()),
        tracts=len(x),
        tracts_better=int(x.caught.gt(x.baseline).sum()),
        tracts_worse=int(x.caught.lt(x.baseline).sum()),
        recall_gain_pp=(
            round(float(100 * (d.caught.sum() - d.baseline.sum()) / d.miss.sum()), 4)
            if d.miss.sum()
            else None
        ),
        ci_recall_gain_pp=(
            ci(100 * diff[a[:, 0] > 0] / a[a[:, 0] > 0, 0]) if d.miss.sum() else None
        ),
        draws_without_events=int((a[:, 0] == 0).sum()),
    )


def run(root, dest):
    out = {
        n: compare(pd.read_parquet(root / f"{n}_shadow.parquet"))
        for n in ["erie", "fortbend", "kent", "addresses"]
    }
    (dest / "warnings.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
