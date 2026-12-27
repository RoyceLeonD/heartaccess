"""Cross-county validation. Evaluate the frozen switch separately from reserve tuning."""

import json, sys
import pandas as pd, numpy as np
from pathlib import Path
from switch22 import ci, report, require, METHODS


def run(root, dest):
    tests = []
    counts = {}
    fallback = {}
    seen = set()
    for k in ["first", "second", "reserve"]:
        x = pd.read_parquet(root / k / "scores.parquet")
        m = json.loads((dest / k / "test.json").read_text())
        a = json.loads((dest / k / "controls.json").read_text())
        require(
            all(v == 0 for d in a.values() for key, v in d.items() if key != "records"),
            "Replay error",
        )
        for n, d in m["inventory"].items():
            require(
                n not in seen and sum(d["status"].values()) == a[n]["records"],
                "Overlap",
            )
            seen.add(n)
            for key, v in d["status"].items():
                counts[key] = counts.get(key, 0) + v
        for name, d in m["fallback"].items():
            fallback.setdefault(name, []).append((m["assessed"], d["means"]["loss"]))
        tests.append(x)
    y = pd.concat(tests, verify_integrity=True)
    z = y["info"]
    require(
        z.county.nunique() == len(seen) == 6 and y.index.str[:5].nunique() == 6,
        "Geography",
    )
    masks = dict(
        all=z.units.gt(0),
        competing=z.competition,
        ordinary=~z.competition,
        near=z.gap_m.le(50),
        far=z.gap_m.gt(50),
        sparse=z["sparse"],
        dense=~z["sparse"],
    )
    out = dict(
        status=counts,
        assessed=sum(n for n, _ in fallback["census"]),
        fallback={
            k: sum(n * v for n, v in a) / sum(n for n, _ in a)
            for k, a in fallback.items()
        },
        groups={},
    )
    for key, mask in masks.items():
        x = y[mask]
        r = report(x, "switch")
        for k in METHODS + ["switch"]:
            t = x[k]
            diff = t.loss - x.census.loss
            r["methods"][k].update(
                equal_county_loss=float(t.loss.groupby(x["info"].county).mean().mean()),
                minus_census=ci(diff),
                minus_geographic=ci(t.loss - x.geographic.loss),
                minus_joint=ci(t.loss - x.joint.loss),
                minus_prior=ci(t.loss - x.prior.loss),
                p90_loss=float(t.loss.quantile(0.9)),
                gap_only_failures=int((t.hit < t.envelope).sum()),
            )
        out["groups"][key] = r
    (dest / "summary.json").write_text(
        json.dumps(out, indent=1, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
