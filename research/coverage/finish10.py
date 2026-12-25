"""Measure deployment dilution on assessed blocks. Compact only this pass's reports."""

import json
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd
from blocks import require
from cross10 import TEST as OTHER
from holdout10 import TEST as MAIN
from model02 import errors
from model07 import ci


def run(root, work, dest):
    @lru_cache(maxsize=1)
    def base(st):
        return pd.read_parquet(work / f"block/results/{st}.parquet").set_index(
            "block_id"
        )

    def read(n):
        return json.loads((dest / (n + ".json")).read_text())

    def report(t):
        return dict(
            assessed_blocks=len(t),
            changed_support=int(t.active.sum()),
            tracts=t.index.str[:11].nunique(),
            methods={
                k: dict(
                    mae=round(t[k].mean(), 6),
                    minus_census=ci(t[k] - t.census),
                    minus_medoid=ci(t[k] - t.medoid),
                )
                for k in t
                if k != "active"
            },
        )

    d = {}
    for tag, group in [
        ("pilot", list(MAIN)[:3]),
        ("reserved", list(MAIN)[3:]),
        ("other_lots", list(OTHER)),
    ]:
        tables = {}
        for n in group:
            spec = read(n)
            refs = pd.read_parquet(root / f"{n}_controls.parquet")
            t = errors(base((MAIN | OTHER)[n]), refs[refs.route_status.eq("both")])
            v = pd.read_parquet(root / f"{n}_choice.parquet")
            require(
                len(t) == spec["fallback_n"]
                and v.census.accredited_s.round(5).equals(
                    t.loc[v.index].accredited_s.round(5)
                ),
                "Reference mismatch",
            )
            x = pd.DataFrame(
                {"census": t.accredited_s, "active": t.index.isin(v.index)}
            )
            for k in ["geographic", "medoid", "balanced", "joint", "worst", "gate"]:
                x[k] = t.accredited_s.copy()
                x.loc[v.index, k] = v[k].accredited_s
                if k in spec["methods"]:
                    require(
                        abs(x[k].mean() - spec["methods"][k]["fallback_s"]) < 0.00001,
                        "Fallback mismatch",
                    )
            tables[n] = x
        d[tag] = dict(
            pooled=report(pd.concat(tables.values(), verify_integrity=True)),
            county={k: report(t) for k, t in tables.items()},
        )
    for name in ["erie", "fortbend"]:
        a = read(name)
        require(sum(a["status"].values()) == a["records"], "Parcel denominator")
        f = pd.read_csv(dest / (name + "_cells.csv"), dtype={"zcta": str})
        require(
            f.zcta.is_unique
            and len(f) == a["new_paired_areas"]
            and f.trial_pairs.sum() == a["new_pairs"]
            and (f.grid_paired == f.shared + f.unmatched_grid).all(),
            "Area totals",
        )
    (dest / "fallback.json").write_text(json.dumps(d, indent=2, allow_nan=False) + "\n")
    for p in dest.glob("*.json"):
        if (
            p.name.startswith(("transfer_", "range_", "point_"))
            or p.stat().st_size > 15000
        ):
            p.write_text(
                json.dumps(
                    json.loads(p.read_text()), allow_nan=False, separators=(",", ":")
                )
                + "\n"
            )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
