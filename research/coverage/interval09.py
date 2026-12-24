"""Evaluate simultaneous time margins and paired medoid gains under separate geography."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import require
from interval05 import radius
from local06 import calibration
from model07 import ci


def bands(tab):
    # One held-out mapped point per block, so the larger route error is the simultaneous score.
    cal = tab.index.str[:11].map(calibration).to_numpy()
    require(
        set(tab.index[cal].str[:11]).isdisjoint(tab.index[~cal].str[:11]), "Overlap"
    )
    d = dict(
        calibration=int(cal.sum()),
        test=int((~cal).sum()),
        test_tracts=tab.index[~cal].str[:11].nunique(),
        methods={},
    )
    for k in ["census", "geographic", "medoid", "same_lot"]:
        e = tab[k]
        score = e[["clinic_s", "accredited_s"]].max(axis=1).round(7)
        m = radius(score[cal])
        v = score[~cal]
        near = tab.census.loc[v.index].gap_m.le(50)
        hit = v.le(m) * 100.0
        d["methods"][k] = dict(
            width=2 * m,
            hit=ci(hit),
            near=ci(hit[near]),
            far=ci(hit[~near]),
            over_minute=int(v.gt(60).sum()),
            over_five=int(v.gt(300).sum()),
            p95=float(v.quantile(0.95)),
            mean=e.loc[v.index].mean().round(5).to_dict(),
            lot_minus_accredited=ci(
                tab.same_lot.loc[v.index].accredited_s - e.loc[v.index].accredited_s
            ),
        )
    return d


def run(root, dest):
    d = {"parcel": bands(pd.read_parquet(root / "lot_errors.parquet"))}
    for k in ["jefferson", "kendall"]:
        names = json.loads((dest / f"point_{k}.json").read_text())["counties"]
        alltab = pd.concat(
            [pd.read_parquet(root / f"{n}_points.parquet") for n in names],
            verify_integrity=True,
        )
        d[k] = {}
        for name in ["census", "geographic", "balanced"]:
            delta = alltab.medoid - alltab[name]
            d[k][name] = {c: ci(delta[c]) for c in delta}
        d[k]["fallback"] = {}
        for n in names:
            report = json.loads((dest / f"{n}.json").read_text())
            d[k]["fallback"][n] = {
                key: report["methods"][key]["fallback_s"]
                for key in ["medoid", "census", "geographic"]
            }
    (dest / "intervals.json").write_text(
        json.dumps(d, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
