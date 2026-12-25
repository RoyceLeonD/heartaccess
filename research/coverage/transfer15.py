"""Compare a third disjoint edge with pass 13 and 14 rankers using masked inputs."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blind13 import FEATURES, score, select
from blocks import require
from extent13 import ratio
from transfer14 import destination


def compare(a, b, c):
    require(
        a.key.equals(b.key) and a.key.equals(c.key) and list(c) == FEATURES, "Ordering"
    )
    picks = select(a, b).rename(columns={"direction": "direction13"})
    picks["destination14"] = destination(a, b)
    combined = b.copy()
    combined["ratio"] = np.minimum(b.ratio, c.ratio)
    picks["direction"] = select(a, combined).direction
    require(picks.sum().eq(int(a.warn.sum())).all(), "Budget")
    return picks


def run(folder, dest, n):
    root = folder / "p15"
    src = folder / "p14" if n in ("control", "alpha") else root
    loc = src / "dual" if n == "alpha" else src
    col = "PID" if src == root else "TAXPIN"
    a, b, c = [
        pd.read_parquet((root if k == "third" else src) / f"{n}_{k}.parquet")
        for k in ("shadow", "independent", "third")
    ]
    lot = pd.read_parquet(
        src / ("sept.parquet" if src == root else "parcels.parquet"),
        columns=[col, "wkb"],
    ).set_index(col)
    lot = lot[~lot.index.duplicated(False)]
    g = sh.from_wkb(lot.loc[a.key, "wkb"].to_numpy())
    require(sh.contains_xy(g, a.lon_e6 / 1e6, a.lat_e6 / 1e6).all(), "Outside lot")
    del lot
    for k in ["key", "status", "block_id", "d1", "ref_status", "error_s", "wrong"]:
        require(a[k].equals(b[k]) and a[k].equals(c[k]), "Changed primary")
    a["ratio"] = ratio(a, g)
    b["ratio"] = ratio(b, g)
    c["ratio"] = ratio(c, g)
    require(
        (c.d2.lt(0) | (b.d2.ge(0) & c.d2.ge(b.d2 - 0.01))).all(), "Reversed third match"
    )
    del g
    old = pd.read_parquet(folder / "p1/cache/TX.residential.parquet")
    ways = pd.read_parquet(loc / "ways.parquet")
    fresh = ~ways.way.isin(old.way) & ~a.block_id.isin(old.block_id) & a.status.eq(0)
    clean = fresh & ~a.block_id.str[:11].isin(old.block_id.str[:11])
    if n == "alpha":
        other = pd.read_parquet(src / "ways.parquet")
        clean &= ~a.block_id.isin(other.block_id)
    pd.DataFrame(
        dict(
            key=a.key,
            primary_search=a.ratio,
            independent=b.ratio,
            third=c.ratio,
            fresh=fresh,
            clean=clean,
        )
    ).to_parquet(root / f"{n}_scores.parquet", compression="zstd", index=False)
    require(a.key.equals(ways.key), "Alignment")
    out = {}
    masks = [("block", fresh), ("tract", clean)]
    for k, mask in masks:
        if not mask.any():
            continue
        t = a[mask]
        picks = compare(t[FEATURES], b.loc[mask, FEATURES], c.loc[mask, FEATURES])
        far = (
            np.hypot(
                t.lon_e6.astype(float) - ways.lon_e6[mask],
                t.lat_e6.astype(float) - ways.lat_e6[mask],
            )
            > 63
        )
        groups = dict(
            all=t.status.eq(0),
            near=t.road_gap_m.le(50),
            far=t.road_gap_m.gt(50),
            separate=far,
        )
        out[k] = {tag: score(t, picks, m) for tag, m in groups.items() if m.any()}
        picks.assign(key=t.key).to_parquet(
            root / f"{n}_{k}_review.parquet", compression="zstd", index=False
        )
    (dest / f"{n}_blind.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    for n in sys.argv[3:]:
        run(Path(sys.argv[1]), Path(sys.argv[2]), n)
