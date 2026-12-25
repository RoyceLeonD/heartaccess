"""Transfer the frozen pass 13 rankers. No site labels are used to rank lots."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blind13 import FEATURES, score, select
from blocks import require
from extent13 import ratio


def destination(a, b):
    require(
        list(a.columns) == list(b.columns) == FEATURES and a.key.equals(b.key), "Labels"
    )
    locked = a.warn & (a.dest_diff | a.alt_status.ne(0))
    swap = (a.dest_diff & a.alt_status.eq(0) & a.ratio.le(0.25)) | (
        b.dest_diff & b.alt_status.eq(0) & b.ratio.le(0.25)
    )
    ranked = pd.DataFrame(
        dict(
            locked=locked,
            swap=swap,
            score=np.minimum(a.ratio, b.ratio),
            warn=a.warn,
            key=a.key,
        )
    )
    idx = ranked.sort_values(
        ["locked", "swap", "score", "warn", "key"],
        ascending=[False, False, True, False, True],
    ).index[: int(a.warn.sum())]
    v = pd.Series(a.index.isin(idx), index=a.index)
    require(v[locked].all(), "Lost lock")
    return v


def run(folder, dest, n):
    root = folder / "p14"
    loc, col = {
        "alpha": (root / "dual", "TAXPIN"),
        "control": (root, "TAXPIN"),
        "jefferson_tx": (root / "jc", "geo_id"),
    }[n]
    a, b = [
        pd.read_parquet(root / f"{n}_{k}.parquet") for k in ("shadow", "independent")
    ]
    lot = pd.read_parquet(loc / "parcels.parquet", columns=[col, "wkb"]).set_index(col)
    lot = lot[~lot.index.duplicated(False)]
    g = sh.from_wkb(lot.loc[a.key, "wkb"].to_numpy())
    require(sh.contains_xy(g, a.lon_e6 / 1e6, a.lat_e6 / 1e6).all(), "Outside lot")
    del lot
    for k in ["key", "status", "block_id", "d1", "ref_status", "error_s", "wrong"]:
        require(a[k].equals(b[k]), "Changed primary")
    a["ratio"] = ratio(a, g)
    b["ratio"] = ratio(b, g)
    del g
    old = pd.read_parquet(folder / "p1/cache/TX.residential.parquet")
    ways = pd.read_parquet(loc / "ways.parquet")
    fresh = ~ways.way.isin(old.way) & ~a.block_id.isin(old.block_id) & a.status.eq(0)
    clean = fresh & ~a.block_id.str[:11].isin(old.block_id.str[:11])
    pd.DataFrame(
        dict(
            key=a.key,
            primary_search=a.ratio,
            independent=b.ratio,
            fresh=fresh,
            clean=clean,
        )
    ).to_parquet(root / f"{n}_scores.parquet", compression="zstd", index=False)
    require(a.key.equals(ways.key), "Alignment")
    out = {}
    masks = [("block", fresh), ("tract", clean)]
    if n == "alpha":
        prior = pd.read_parquet(
            root / "ways.parquet", columns=["key", "block_id", "way"]
        )
        require(
            not ways.key.isin(prior.key).any() and not ways.way.isin(prior.way).any(),
            "Reused lot",
        )
        masks.append(("disjoint", clean & ~a.block_id.isin(prior.block_id)))
    for k, mask in masks:
        if not mask.any():
            continue
        t = a[mask]
        picks = select(t[FEATURES], b.loc[mask, FEATURES])
        if n == "alpha":
            picks["destination"] = destination(t[FEATURES], b.loc[mask, FEATURES])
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
        if n == "alpha":
            reranked = picks.rename(
                columns={"direction": "original", "destination": "direction"}
            )
            out[k + "_destination"] = {
                tag: score(t, reranked, m) for tag, m in groups.items() if m.any()
            }
        picks.assign(key=t.key).to_parquet(
            root / f"{n}_{k}_review.parquet", compression="zstd", index=False
        )
    (dest / f"{n}_blind.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    for n in sys.argv[3:]:
        run(Path(sys.argv[1]), Path(sys.argv[2]), n)
