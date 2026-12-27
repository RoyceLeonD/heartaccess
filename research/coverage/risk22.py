"""Use only centroid-side edge disagreement to rank review. No drive substitution."""

from pathlib import Path
import tempfile, sys, json
import pandas as pd, numpy as np
import direction15
from macomb03 import XY
from blocks import require
from check19 import metrics
from abstain11 import ci


def eligible(p, t, ways, prior):
    require(
        t.key.equals(p.key) and t.block_id.equals(p.block_id) and t.key.is_unique,
        "Misalignment",
    )
    return (
        ~p.block_id.isin(ways.block_id)
        & ~p.block_id.str[:11].isin(prior.block_id.str[:11])
        & (np.linalg.norm(t[XY].to_numpy(float) - p[XY].to_numpy(float), axis=1) > 63)
    )


def rank(t):
    # Freeze the review budget at the number warned, with deterministic ordering.
    n = int(t.warn.sum())
    return t.index.isin(
        t[t.status.eq(0)]
        .sort_values(["d1", "key"], ascending=[False, True])
        .head(n)
        .index
    )


def run(root, work, dest):
    s = root / "coe"
    p = pd.read_parquet(s / "postal.parquet")
    t = pd.read_parquet(s / "coe.parquet").set_index("key").loc[p.key].reset_index()
    m = eligible(
        p,
        t,
        pd.read_parquet(s / "ways.parquet"),
        pd.read_parquet("p1/cache/TX.residential.parquet"),
    )
    p = p[m].reset_index(drop=True)
    t = t[m].reset_index(drop=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        d = Path(tmp) / "p15"
        d.mkdir()
        t.to_parquet(d / "risk.parquet", index=False)
        p.to_parquet(d / "ways.parquet", index=False)
        direction15.build(1)
        direction15.run(d.parent, work, dest, "risk", 1)
        (d / "risk_independent.parquet").replace(root / "risk.parquet")
    x = pd.read_parquet(root / "risk.parquet")
    require(x.key.equals(p.key), "Key order")
    gap = rank(x)
    common = x.status.eq(0) & p.status.eq(0)
    bad = common & (x.error_s.ge(60) | x.wrong)
    value = metrics(
        x[common].set_index("key"),
        p[common].drop(columns="block_id").rename(columns={"key": "block_id"}),
    )
    value.index = x.loc[common, "block_id"]
    out = dict(
        rows=len(x),
        blocks=x.block_id.nunique(),
        tracts=x.block_id.str[:11].nunique(),
        common=int(common.sum()),
        events=int(bad.sum()),
        blocked=int((~common).sum()),
        paired_metrics=value.groupby(level=0).mean().mean().to_dict(),
    )
    for name, mask in [("edge", x.warn), ("gap", gap)]:
        out[name] = dict(
            review=int(mask.sum()),
            events=int((bad & mask).sum()),
            unavailable=int((~common & mask).sum()),
        )
    require(out["edge"]["review"] == out["gap"]["review"], "Unmatched budget")
    out["extra_flags_on_events_per_1000"] = ci(
        pd.Series(
            1000.0
            * bad.to_numpy()
            * (x.warn.to_numpy().astype(float) - gap.astype(float)),
            index=x.block_id,
        )
    )
    (dest / "review.json").write_text(json.dumps(out, indent=1, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
