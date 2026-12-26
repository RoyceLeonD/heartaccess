"""At fixed cost, prioritize agreement between two nonincident alternative matches."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blind13 import FEATURES, score
from blocks import require
from extent13 import ratio
from transfer15 import compare

EXTRA = [
    "alt_clinic_id",
    "alt_accredited_id",
    "alt_clinic_seconds",
    "alt_accredited_seconds",
    "diff_s",
]


def agreement(b, c):
    require(
        list(b) == list(c) == FEATURES + EXTRA and b.key.equals(c.key),
        "Feature boundary",
    )
    ok = b.alt_status.eq(0) & c.alt_status.eq(0) & b.ratio.le(1) & c.ratio.le(1)
    for k in EXTRA[:2]:
        ok &= b[k].eq(c[k])
    return ok & (b.dest_diff & c.dest_diff)


def rank(a, b, c):
    vote = agreement(b, c)
    old = compare(a, b[FEATURES], c[FEATURES]).rename(columns={"direction": "pass15"})
    lock = a.warn & (a.dest_diff | a.alt_status.ne(0))
    best = np.minimum(a.ratio, np.minimum(b.ratio, c.ratio))
    t = pd.DataFrame(dict(lock=lock, vote=vote, best=best, warn=a.warn, key=a.key))
    idx = t.sort_values(list(t), ascending=[False, False, True, False, True]).index[
        : int(a.warn.sum())
    ]
    old["direction"] = old.index.isin(idx)
    require(
        old.direction[lock].all() and old.sum().eq(a.warn.sum()).all(),
        "Review constraints",
    )
    return old


def run(folder, dest, n):
    root = folder / "p16"
    if n in ("control", "alpha"):
        a, b = [
            pd.read_parquet(folder / f"p14/{n}_{k}.parquet")
            for k in ["shadow", "independent"]
        ]
        c = pd.read_parquet(folder / f"p15/{n}_third.parquet")
        u = pd.read_parquet(folder / f"p15/{n}_scores.parquet")
        require(u.key.equals(a.key), "Scores")
        a["ratio"], b["ratio"], c["ratio"] = u.primary_search, u.independent, u.third
        masks = {"development": u.clean}
    else:
        a, b, c = [
            pd.read_parquet(root / f"probe_{k}.parquet")
            for k in ["shadow", "independent", "third"]
        ]
        ways = pd.read_parquet(root / "pooled_ways.parquet")
        old = pd.read_parquet(folder / "p1/cache/TX.residential.parquet")
        require(a.key.equals(ways.key), "Controls")
        south = n == "cameron"
        fips = "48061" if south else "48303"
        ix = a.block_id.str.startswith(fips) & a.status.eq(0)
        a, b, c = [x[ix].copy() for x in [a, b, c]]
        src, key = (
            (root / "parcels_public.parquet", "PROP_ID")
            if south
            else (root / "lub/city.parquet", "PIN")
        )
        t = pd.read_parquet(src, columns=[key, "wkb"])
        t.index = t[key].astype(str)
        t = t[~t.index.duplicated(False)]
        g = sh.from_wkb(t.loc[a.key.str.split("/").str[-1], "wkb"].values)
        require(sh.contains_xy(g, a.lon_e6 / 1e6, a.lat_e6 / 1e6).all(), "Point")
        for x in [a, b, c]:
            x["ratio"] = ratio(x, g)
        masks = {
            "all": a.status.eq(0),
            "tract": ~a.block_id.str[:11].isin(old.block_id.str[:11])
            & ~ways.loc[a.index, "way"].isin(old.way),
        }
    for k in ["key", "d1", "error_s", "wrong", "status", "block_id"]:
        require(a[k].equals(b[k]) and a[k].equals(c[k]), "Primary replay")
    require((c.d2.lt(0) | (b.d2.ge(0) & c.d2.ge(b.d2 - 0.01))).all(), "Third search")
    out = {}
    for k, mask in masks.items():
        v = a[mask]
        f = b.loc[mask, FEATURES + EXTRA]
        h = c.loc[mask, FEATURES + EXTRA]
        p = rank(v[FEATURES], f, h)
        if n in ("alpha", "control"):
            prev = pd.read_parquet(folder / f"p15/{n}_tract_review.parquet")
            require(
                prev.key.tolist() == v.key.tolist()
                and np.array_equal(p.pass15, prev.direction),
                "Prior replication",
            )
        out[k] = dict(
            votes=int(agreement(f, h).sum()),
            changed=int((p.direction & ~p.pass15).sum()),
            all=score(v, p, v.status.eq(0)),
        )
        if n not in ("control", "alpha"):
            for tag, m in [("near", v.road_gap_m.le(50)), ("far", v.road_gap_m.gt(50))]:
                if m.any():
                    out[k][tag] = score(v, p, m)
        p.assign(key=v.key).to_parquet(
            root / f"{n}_{k}_review.parquet", compression="zstd", index=False
        )
    (dest / f"{n}_consensus.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    for name in sys.argv[3:]:
        run(Path(sys.argv[1]), Path(sys.argv[2]), name)
