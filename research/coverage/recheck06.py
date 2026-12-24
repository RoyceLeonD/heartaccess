"""Recheck existing origins against both native inventories, with no point shifts."""

import gzip
import json
import sys
from pathlib import Path

import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from blocks import require, verify_network
from intake05 import SPEC
from macomb03 import geography, grid, route
from paired05 import clean
from persistence06 import valid
from will05 import overlap


def native(root, prev, s, name):
    raw = prev / "dk25" if name == "dk25" else root / "dk"
    folder = root / "native"
    n = SPEC[name][2]
    require(int((folder / (name + ".verified")).read_text()) == n, "Incomplete")
    frames = []
    for p in sorted(raw.glob("*.json.gz")):
        data = gzip.decompress((folder / (name + p.name)).read_bytes())
        frames.append(gp.read_file(data, engine="pyogrio"))
    frame = pd.concat(frames, ignore_index=True)
    require(len(frame) == n == frame.OBJECTID.nunique(), "Native membership")
    frame["key"] = clean(frame.ParcelID if name == "dk25" else frame.PARCELID)
    ix = pd.Series(frame.index, index=frame.key)
    idx = ix[~ix.index.duplicated(False)].loc[s.key].to_numpy()
    shapes = frame.to_crs(2240).geometry.to_numpy()
    active = valid(shapes)
    pts = (
        gp.GeoSeries(sh.points(s.lon_e6 / 1e6, s.lat_e6 / 1e6), crs=4326)
        .to_crs(2240)
        .to_numpy()
    )
    exact = gp.GeoSeries(sh.points(s.x, s.y), crs=4326).to_crs(2240).to_numpy()
    i, _ = sh.STRtree(shapes[active]).query(pts, predicate="intersects")
    unique = np.bincount(i, minlength=len(s)) == 1
    x = shapes[idx]
    return x, active[idx] & unique & sh.contains(x, pts) & sh.contains(x, exact)


def run(prev, root, work, bounds, dest):
    verify_network(work, "georgia")
    s = pd.read_parquet(prev / "dk25.parquet")
    x, okx = native(root, prev, s, "dk25")
    y, oky = native(root, prev, s, "dk")
    good = valid(x) & valid(y)
    iou = np.full(len(x), np.nan)
    iou[good] = overlap(x[good], y[good])
    select = okx & oky & (iou >= 0.999)
    r = {
        "tested": len(s),
        "valid_both": int(good.sum()),
        "inside_unique_both": int((okx & oky).sum()),
        "overlap_pass": int((iou >= 0.999).sum()),
        "median_iou": round(float(np.nanmedian(iou)), 7),
    }
    print(r, flush=True)
    # Require coverage of both lots by the same county and ZCTA polygons.
    idx = np.flatnonzero(select)
    a = gp.GeoSeries(sh.union(x[idx], y[idx]), crs=2240).to_crs(4326).to_numpy()
    c = geography(
        s.iloc[idx][["lon_e6", "lat_e6"]].reset_index(drop=True),
        a,
        work,
        bounds,
        r,
        "GA",
        "13089",
        (-84.4, 33.6, -84, 34.05),
    )
    accepted = (
        c.county_ok
        & c.zip_ok
        & c.block_ok
        & c.block_id.eq(s.block_id.iloc[idx].to_numpy())
        & c.zcta.eq(s.zcta.iloc[idx].to_numpy())
    )
    select[idx] = accepted.to_numpy()
    s[["key"]].assign(iou=iou, older=okx, newer=oky, keep=select).to_parquet(
        root / "native_flags.parquet", index=False
    )
    q = s[select].reset_index(drop=True)
    cols = [
        "clinic_id",
        "clinic_meters",
        "clinic_seconds",
        "accredited_id",
        "accredited_meters",
        "accredited_seconds",
        "status",
        "road_gap_m",
    ]
    v = route(work, root, q.drop(columns=cols), r, "GA")
    require(v[cols].equals(q[cols]), "Route changed")
    v.to_parquet(root / "dk_checked.parquet", index=False, compression="zstd")
    r.update(
        retained=len(v),
        status=v.status.value_counts().to_dict(),
        zctas=v.zcta.nunique(),
    )
    grid(v, dest, r, "GA", "south-atlantic", "dk_native_grid.csv")
    (dest / "dk_native.json").write_text(json.dumps(r, indent=2) + "\n")
    print(r)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
