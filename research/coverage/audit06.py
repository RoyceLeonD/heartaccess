"""Attribute-only diagnostics for the two new screens. No source keys exported."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd
from blocks import require


def keys(root, name):
    p = root / name
    m = json.loads((p / "complete.json").read_text())
    rows = Counter()
    for f in sorted(p.glob("*.json.gz")):
        for feat in json.loads(gzip.decompress(f.read_bytes()))["features"]:
            t = feat["properties"]
            rows[(t["PIN"], t["TMS"], t["PARCELTYPE"])] += 1
    require(sum(rows.values()) == m["count"], "Count")
    return rows


def run(root, dest):
    lots = keys(root, "horry")
    roll = keys(root, "roll")
    d = pd.read_parquet(root / "horry.parquet")
    hit = [(x.PIN, x.TMS, x.PARCELTYPE) for x in d.itertuples()]
    require(all(lots[t] == roll[t] == 1 for t in hit), "Mismatch")
    dates = pd.to_datetime(
        d.EffectiveDate.dropna().astype("int64"), unit="ms", utc=True, errors="coerce"
    )
    stats = {
        "lot_minus_roll": sum((lots - roll).values()),
        "roll_minus_lot": sum((roll - lots).values()),
        "common_unique_selected": len(hit),
        "lot_types": d.PARCELTYPE.value_counts().to_dict(),
        "null_date": int(len(d) - dates.notna().sum()),
        "first": str(dates.min()),
        "last": str(dates.max()),
        "post_snapshot": int((dates >= pd.Timestamp("2026-12-24", tz="UTC")).sum()),
    }
    print(stats)
    (dest / "horry_join.json").write_text(json.dumps(stats, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
