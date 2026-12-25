"""Estimate relative displacement to a competing snap using a local point bisector.
Projection points stay fixed. This is a review feature only, never a drive.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blocks import require
from pyproj import Transformer
from reviews12 import rank


def ratio(a, g):
    coords, i = sh.get_coordinates(g, return_index=True)
    lon = a.lon_e6.to_numpy() / 1e6
    lat = a.lat_e6.to_numpy() / 1e6
    x = (coords[:, 0] - lon[i]) * 111320 * np.cos(np.radians(lat[i]))
    y = (coords[:, 1] - lat[i]) * 111160
    dx = (a.x2 - a.x1).to_numpy(float)
    dy = (a.y2 - a.y1).to_numpy(float)
    # Ratio of bisector displacement to maximum extent towards the competitor.
    twice = np.zeros(len(a))
    np.maximum.at(twice, i, 2 * (x * dx[i] + y * dy[i]))
    delta = (a.d2.astype(float) ** 2 - a.d1.astype(float) ** 2).clip(lower=0)
    v = delta / np.maximum(1e-6, twice)
    good = (
        a.d2.ge(0)
        & (twice > 1e-6)
        & (a.alt_status.ne(0) | a.dest_diff | a.diff_s.ge(60))
    )
    return v.where(good, np.inf)


def order(a, b):
    lock = a.warn & (a.dest_diff | a.alt_status.ne(0))
    best = np.minimum(a.ratio, b.ratio)
    priority = pd.DataFrame(dict(lock=lock, score=best, previous=a.warn, key=a.key))
    return priority.sort_values(
        ["lock", "score", "previous", "key"], ascending=[False, True, False, True]
    ).index


def compare(a, b):
    common = a.status.eq(0) & a.ref_status.eq(0)
    a, b = a[common], b[common]
    n = int(a.warn.sum())
    event = a.error_s.ge(60)
    z = dict(
        common=len(a),
        budget=n,
        events=int(event.sum()),
        wrong=int(a.wrong.sum()),
        tracts=a.block_id.str[:11].nunique(),
        methods={},
    )
    if not n:
        return z
    fixed = a.warn & (a.dest_diff | a.alt_status.ne(0))
    z["locked"] = int(fixed.sum())
    picks = dict(
        gap=a.sort_values(["d1", "key"], ascending=[False, True]).index,
        previous=a.index[a.warn],
        vote=rank(a, b),
        direction=order(a, b),
    )
    hit = {}
    for k, ids in picks.items():
        s = a.index.isin(ids[:n])
        if k == "direction":
            require(not (fixed & ~s).any(), "Destination lock")
        hit[k] = s & event
        z["methods"][k] = dict(
            captured=int(hit[k].sum()),
            wrong=int((s & a.wrong).sum()),
            near50=int((s & a.road_gap_m.le(50)).sum()),
            precision=float(hit[k].sum() / n),
            recall=float(hit[k].sum() / event.sum()) if event.any() else None,
        )
    for k, v in hit.items():
        x = (
            pd.DataFrame(dict(d=hit["direction"].astype(int) - v.astype(int), n=event))
            .groupby(a.block_id.str[:11])
            .sum()
        )
        sample = x.to_numpy()[
            np.random.default_rng(2513).integers(len(x), size=(5000, len(x)))
        ].sum(axis=1)
        sample = sample[sample[:, 1] > 0]
        z["methods"][k].update(
            direction_better=int(x.d.gt(0).sum()),
            direction_worse=int(x.d.lt(0).sum()),
            valid_samples=len(sample),
            direction_minus_pp=(
                np.quantile(100 * sample[:, 0] / sample[:, 1], [0.025, 0.975])
                .round(4)
                .tolist()
                if len(sample)
                else None
            ),
        )
    return z


def run(folder, dest, n):
    root = folder / "p13"
    a, b = [
        pd.read_parquet(root / f"{n}_{s}.parquet") for s in ["shadow", "independent"]
    ]
    tx = n == "nueces"
    ky = n == "louisville"
    loc = root / "ky" if ky else root if tx else folder / "p12"
    for c in ["key", "status", "d1", "error_s", "block_id", "wrong"]:
        require(a[c].equals(b[c]), "Mismatch")
    if not tx and not ky:
        for s, t in [("shadow", a), ("independent", b)]:
            old = pd.read_parquet(loc / f"{n}_{s}.parquet")
            require(t[old.columns].equals(old), "Prior diagnostic mismatch")
    src = pd.read_parquet(
        loc / ("ky.parquet" if ky else "gis08.parquet" if tx else "inventory.parquet")
    ).set_index("PARCELID" if ky else "TAXID" if tx else "ParcelID")
    src = src[~src.index.duplicated(False)]
    g = sh.from_wkb(src.loc[a.key, "wkb"].to_numpy())
    if tx:
        g = sh.transform(
            g,
            Transformer.from_crs(2279, 4326, always_xy=True).transform,
            interleaved=False,
        )
    require(sh.contains_xy(g, a.lon_e6 / 1e6, a.lat_e6 / 1e6).all(), "Outside lot")
    a["ratio"] = ratio(a, g)
    b["ratio"] = ratio(b, g)
    ways = pd.read_parquet(loc / "ways.parquet")
    require(ways.key.equals(a.key), "Lot order")
    if ky:
        # Address identifiers use another namespace. Exclude all earlier blocks.
        mask = ~ways.block_id.isin(
            pd.read_parquet(folder / "p1/cache/KY.residential.parquet").block_id
        )
    else:
        prev = pd.read_parquet(
            folder
            / "p1/cache"
            / ("TX.residential.parquet" if tx else "MI.residential.parquet")
        )
        mask = ~ways.way.isin(prev.way) & ~ways.block_id.isin(prev.block_id)
    z = dict(
        all=compare(a, b), fresh=compare(a[mask], b[mask]), removed=int((~mask).sum())
    )
    pd.DataFrame(
        dict(key=a.key, primary_search=a.ratio, independent=b.ratio, fresh=mask)
    ).to_parquet(root / f"{n}_scores.parquet", compression="zstd", index=False)
    (dest / f"{n}_extent.json").write_text(
        json.dumps(z, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    for n in sys.argv[3:]:
        run(Path(sys.argv[1]), Path(sys.argv[2]), n)
