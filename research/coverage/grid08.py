"""Audit one trial per county, unioned by state and ZCTA. Never impute missing cells."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import ROOT, SNAPSHOT, require
from grid07 import CELLS, XY, cells, released, support

INPUTS = {
    "CA": {"06075": "p2/strict", "06085": "p4/scc"},
    "IL": {"17197": "p5/will_checked"},
    "MI": {"26099": "p3/macomb"},
    "GA": {"13089": "p6/dk_checked", "13051": "p7/digest"},
    "TX": {"48453": "p7/travis_checked"},
    "SC": {"45051": "p6/foot"},
    "LA": {"22071": "p8/orleans"},
}


def compare(q, a, targets):
    r = support(q, a)
    missing = q[
        ~pd.MultiIndex.from_frame(q[CELLS]).isin(pd.MultiIndex.from_frame(a[CELLS]))
    ]
    inside = missing.block_id.str[:5].isin(targets)
    require(len(missing) == r["unmatched_grid"], "Repeated grid cell")
    r.update(unmatched_inside=int(inside.sum()), unmatched_outside=int((~inside).sum()))
    return r


def total(d):
    passed = d.trial_pairs.ge(d.grid_paired)
    loss = d.trial_cells.lt(d.grid_paired)
    return dict(
        areas=len(d),
        fewer_pairs=int((~passed).sum()),
        fewer_cells=int(loss.sum()),
        hidden_loss=int((passed & loss).sum()),
        missing_any=int(d.unmatched_grid.gt(0).sum()),
        hidden_inside=int(d[passed & loss].unmatched_inside.sum()),
        hidden_outside=int(d[passed & loss].unmatched_outside.sum()),
        **d.select_dtypes("number").sum().to_dict()
    )


def run(folder, work, dest):
    out = {}
    rows = []
    tab = pd.concat(
        [
            pd.read_csv(f, dtype={"zcta": str})
            for f in sorted(
                (ROOT / "datasets/access/grid" / SNAPSHOT / "zip").glob("*.csv")
            )
        ]
    )
    for st, paths in INPUTS.items():
        g = released(work, st)
        rows0 = tab[tab.state.eq(st)].set_index("zcta")
        empty = rows0[rows0.sample_cells.eq(0)]
        require(
            empty.accredited_routes.eq(0).all()
            and empty.estimate_status.eq("no_sample").all(),
            "Invalid empty area",
        )
        rows0 = rows0[rows0.sample_cells.gt(0)]
        require(
            rows0.index.is_unique
            and set(g.zcta) == set(rows0.index)
            and g.groupby("zcta").size().eq(rows0.sample_cells).all()
            and g.route_status.eq("both")
            .groupby(g.zcta)
            .sum()
            .eq(rows0.accredited_routes)
            .all(),
            "ZIP display totals differ",
        )
        trials = []
        for fips, p in paths.items():
            a = pd.read_parquet(
                folder / (p + ".parquet"), columns=["zcta", "block_id", "status", *XY]
            )
            require(
                a.block_id.str.startswith(fips).all() and a.zcta.notna().all(),
                "County or ZCTA",
            )
            trials.append(a)
        a = cells(pd.concat(trials, ignore_index=True))
        require(not a.duplicated(XY).any(), "Overlapping trial origins")
        g0 = g[g.route_status.eq("both") & g.zcta.isin(a.zcta)]
        current = []
        for z, q in g0.groupby("zcta"):
            f = a[a.zcta.eq(z)]
            targets = set(f.block_id.str[:5])
            r = compare(q, f[f.status.eq(0)], targets)
            current.append(dict(state=st, zcta=z, **r))
        rows.extend(current)
        out[st] = dict(
            empty_display_rows=len(empty),
            reconstructed=len(g),
            trial_zctas=a.zcta.nunique(),
            trial_pairs=int(a.status.eq(0).sum()),
            **{"overlap": total(pd.DataFrame(current))}
        )
        print(st, out[st], flush=True)
    d = pd.DataFrame(rows)
    require(not d.duplicated(["state", "zcta"]).any(), "Repeated state/ZIP")
    out["pooled"] = total(d)
    d.to_csv(dest / "cells.csv", index=False)
    (dest / "cells.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
