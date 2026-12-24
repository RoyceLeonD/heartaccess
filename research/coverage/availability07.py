"""Can interior lot routes safely fill a block miss? Hold one unique parcel out before inspecting status."""

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
from blocks import require
from destination04 import eligibility
from geography import spatial
from interval05 import medoid
from model07 import ci, gap_choice
from validate import DRIVES, MILES, select


def partition(d):
    require(d.key.is_unique and d.outline_id.is_unique, "Repeated lot")
    order = d.key.map(lambda k: hashlib.sha256(("ha07-hold/" + k).encode()).digest())
    mask = ~d.loc[order.sort_values().index].block_id.duplicated()
    test = d.loc[mask[mask].index].set_index("block_id")
    return d.drop(mask[mask].index), test


def summarize(t, test):
    successes = t[t.status.eq(0)].copy()
    n = t.groupby("block_id").size()
    m = successes.groupby("block_id").size().reindex(n.index, fill_value=0)
    q = eligibility(successes)
    strict = q.index[q.size_ok & q.spread_ok & q.unanimous]
    groups = {
        "any": n.index[m.gt(0)],
        "all_three": n.index[m.ge(3) & m.eq(n)],
        "strict": strict.intersection(n.index[m.eq(n)]),
    }
    out = {
        "total_blocks": len(test),
        "paired_references": int(test.status.eq(0).sum()),
        "without_training": len(test) - len(n),
    }
    for k, i in groups.items():
        r = test.loc[i]
        out[k] = {
            "offered": len(r),
            "heldout_status": r.status.value_counts().to_dict(),
            "tracts": r.index.str[:11].nunique(),
        }
        if len(r):
            out[k]["paired_pct"] = ci(100.0 * r.status.eq(0))
    return out


def run(root, work, dest):
    b = pd.read_parquet(work / "block/results/GA.parquet").set_index("block_id")
    report = {}
    for name in ["digest", "corroborated"]:
        a = pd.read_parquet(root / (name + ".parquet"))
        a["base"] = a.block_id.map(b.route_status)
        for k in DRIVES[:2] + MILES:
            a[k] = a[k].astype(float)
        t, test = partition(a)
        r = {}
        for group in ["no_road_300m", "both"]:
            mask = a.base.eq(group)
            train = t[t.base.eq(group)]
            ref = test[test.base.eq(group)]
            z = summarize(train, ref)
            z["all_lot_status"] = a.loc[mask, "status"].value_counts().to_dict()
            z["all_lot_status_31411"] = (
                a.loc[mask & a.zcta.eq("31411"), "status"].value_counts().to_dict()
            )
            r[group] = z
        # Individual point comparisons on the strict paired block cohort.
        g = t.groupby("block_id").status
        f = t[g.transform("max").eq(0) & t.base.eq("both")].copy()
        f["way"] = f.outline_id.astype("int64")
        for k in DRIVES[:2] + MILES:
            f[k] = f[k].astype("int64")
        q = eligibility(f)
        idx = q.index[q.size_ok & q.spread_ok & q.unanimous]
        f = f[f.block_id.isin(idx)]
        targets = test.loc[idx]
        targets = targets[targets.status.eq(0)]
        if len(targets):
            central, _ = select(f)
            r["point_blocks"] = len(targets)
            for method, v in {
                "census": b,
                "geography": spatial(f, idx),
                "medoid": medoid(f),
                "central": central,
                "gap": gap_choice(f),
            }.items():
                p = v.loc[targets.index]
                result = {}
                for col in DRIVES[:2] + MILES + ["road_gap_m"]:
                    result[col] = ci(
                        (p[col].astype(float) - targets[col].astype(float)).abs()
                    )
                for col in ["clinic_id", "accredited_id"]:
                    result[col] = round(100.0 * p[col].ne(targets[col]).mean(), 4)
                r[method] = result
        report[name] = r
    (dest / "availability.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
