"""Can uncertainty scale with predicted dispersion when a uniform band undercovers?"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from abstain11 import ci, decide, fit
from blocks import require
from interval05 import radius
from local06 import local_scale


def scale(a):
    # Use the predicted width of the earlier spatial range as a scale only.
    return (a["info"].spatial_width / 2).clip(lower=1)


def run(p, dest, tag):
    get = lambda i: pd.read_parquet(p / f"peer{i}.parquet")
    model = fit(pd.concat([get(8), get(9)], verify_integrity=True))
    cal = decide(get(10), model)
    x = decide(get(tag), model)
    require(not set(cal.index.str[:5]) & set(x.index.str[:5]), "Overlap")
    report = {}
    for k in ["census", "geographic", "medoid", "balanced", "worst", "learned", "safe"]:
        y = cal[k].max_s
        q = local_scale(y, scale(cal))
        a = x[k].max_s
        m = np.ceil(q * scale(x))
        r = radius(y)
        hit = a.le(m) * 100.0
        pooled = a.le(r) * 100.0
        near = x.census.gap_m.le(50)
        report[k] = dict(
            n=len(x),
            multiplier=q,
            old_width=2 * r,
            width=ci(2 * m),
            pooled=ci(pooled),
            scaled=ci(hit),
            change=ci(hit - pooled),
            near=ci(hit[near]) if near.any() else None,
            far=ci(hit[~near]) if (~near).any() else None,
            by_region={
                name: ci(hit.loc[t.index]) for name, t in x.groupby(x["info"].county)
            },
        )
    (dest / f"width_{tag}.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
