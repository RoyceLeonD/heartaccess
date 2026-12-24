"""Contains information licensed under the Open Geo-Spatial Data License – Will County."""

import gzip
import json
import sys
from pathlib import Path

import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from blocks import require, verify_network
from macomb03 import grid, route
from will_keys04 import URL, N


def overlap(a, b):
    inter = sh.area(sh.intersection(a, b))
    return inter / (sh.area(a) + sh.area(b) - inter)


def run(prev, root, work, dest):
    verify_network(work, "illinois")
    folder = root / "will"
    require((folder / "verified").read_text().strip() == URL, "Incomplete")
    parts = []
    for p in sorted(folder.glob("*.json.gz")):
        buf = gzip.decompress(p.read_bytes())
        prior = json.loads(gzip.decompress((prev / "will_keys" / p.name).read_bytes()))
        require(
            sorted((t["attributes"] for t in prior["features"]), key=lambda x: x["fid"])
            == sorted(
                (t["attributes"] for t in json.loads(buf)["features"]),
                key=lambda x: x["fid"],
            ),
            "Changed keys",
        )
        part = gp.read_file(buf, engine="pyogrio")
        require(part.crs.to_epsg() == 3435, "CRS")
        parts.append(part)
    a = pd.concat(parts, ignore_index=True)
    require(
        len(a) == N and np.array_equal(np.sort(a.fid), np.arange(1, N + 1)),
        "Missing ID",
    )
    b = gp.read_parquet(prev / "will_source.parquet")
    require(a.crs == b.crs, "Different CRS")
    s = pd.read_parquet(prev / "will.parquet")
    mask = pd.read_parquet(prev / "will_flags.parquet").set_index("PIN").repeat_pin
    s = s[s.PIN.isin(mask[mask].index)].reset_index(drop=True)
    old = a[~a.pin.duplicated(False)].set_index("pin").loc[s.PIN]
    new = b[~b.PIN.duplicated(False)].set_index("PIN").loc[s.PIN]
    require(
        (old.subtype == 0).all() and np.array_equal(new.Globalid, s.Globalid),
        "Crosswalk",
    )
    x = old.geometry.to_numpy()
    y = new.geometry.to_numpy()
    good = sh.is_valid(x) & (sh.area(x) > 0) & sh.is_valid(y) & (sh.area(y) > 0)
    iou = np.full(len(s), np.nan)
    iou[good] = overlap(x[good], y[good])
    pts = (
        gp.GeoSeries(sh.points(s.lon_e6 / 1e6, s.lat_e6 / 1e6), crs=4326)
        .to_crs(3435)
        .to_numpy()
    )
    ind, _j = sh.STRtree(a.geometry.to_numpy()).query(pts, predicate="intersects")
    unique = np.bincount(ind, minlength=len(s)) == 1
    inside = good & sh.contains(x, pts) & sh.contains(y, pts)
    keep = inside & unique & (iou >= 0.999)
    summary = {
        "rows": len(a),
        "valid_old": int(a.is_valid.sum()),
        "checked": len(s),
        "invalid": int((~good).sum()),
        "inside_both": int(inside.sum()),
        "ambiguous_or_missing": int((~unique).sum()),
        "overlap_under_99pct": int((iou < 0.99).sum()),
        "overlap_under_999permille": int((iou < 0.999).sum()),
        "kept": int(keep.sum()),
    }
    print(summary, flush=True)
    s[["PIN"]].assign(iou=iou, inside=inside, unique=unique, keep=keep).to_parquet(
        root / "will_overlap.parquet", index=False
    )
    q = s[keep].reset_index(drop=True)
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
    r = route(work, root, q.drop(columns=cols), summary, "IL")
    require(r[cols].equals(q[cols]), "Changed route")
    r.to_parquet(root / "will_checked.parquet", compression="zstd", index=False)
    summary.update(status=r.status.value_counts().to_dict(), zctas=r.zcta.nunique())
    grid(r, dest, summary, "IL", "east-north-central", "will_grid.csv")
    (dest / "will.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
