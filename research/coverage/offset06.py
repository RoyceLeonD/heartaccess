"""Diagnose spatial reference differences without changing parcel or route coordinates."""

import gzip
import json
import sys
from pathlib import Path

import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from blocks import require
from intake05 import SPEC
from macomb_intake import query
from paired05 import clean
from will05 import overlap


def project(geoms, epsg):
    return gp.GeoSeries(geoms, crs=epsg).to_crs(2240).to_numpy()


def sample(prev, root, name):
    raw = prev / "dk25" if name == "dk25" else root / "dk"
    u, _item, _n, _rev, fields = SPEC[name]
    sr = 2240 if name == "dk25" else 3857
    cols = fields.split(",")[:2]
    rows = []
    cache = root / "native"
    cache.mkdir(exist_ok=True)
    for p in sorted(raw.glob("*.json.gz"))[::12]:
        t = json.loads(gzip.decompress(p.read_bytes()))["features"]
        prop = pd.DataFrame([v["properties"] for v in t]).sort_values("OBJECTID")
        ids = prop.OBJECTID
        out = cache / (name + p.name)
        if not out.exists():
            j = query(
                u + "/query",
                where=f"OBJECTID BETWEEN {ids.min()} AND {ids.max()}",
                outFields=",".join(cols),
                returnGeometry="true",
                outSR=sr,
            )
            require(
                not j.get("exceededTransferLimit") and len(j["features"]) == len(t),
                "Incomplete native",
            )
            out.write_bytes(
                gzip.compress(json.dumps(j, separators=(",", ":")).encode(), mtime=0)
            )
        j = gzip.decompress(out.read_bytes())
        frame = gp.read_file(j, engine="pyogrio").sort_values("OBJECTID")
        require(
            frame.crs.to_epsg() == sr
            and frame[cols]
            .astype("string")
            .reset_index(drop=True)
            .equals(prop[cols].astype("string").reset_index(drop=True)),
            "Native attributes",
        )
        ref = project(
            sh.from_geojson(
                [json.dumps(v["geometry"]) if v.get("geometry") else None for v in t],
                on_invalid="ignore",
            )[prop.index],
            4326,
        )
        rows.append(
            pd.DataFrame(
                {
                    "key": clean(prop[cols[1]]).to_numpy(),
                    "native": frame.to_crs(2240).geometry.to_numpy(),
                    "web": ref,
                }
            )
        )
    result = pd.concat(rows, ignore_index=True)
    return result[~result.key.duplicated(False)]


def run(prev, root, dest):
    older = sample(prev, root, "dk25")
    newer = sample(prev, root, "dk")
    s = pd.read_parquet(prev / "dk25.parquet")
    z = older.merge(newer, on="key", suffixes=("_old", "_new"))
    z = z[z.key.isin(s.key)].copy()
    for c in z.columns[1:]:
        z = z[sh.is_valid(z[c]) & (sh.area(z[c]) > 0)]
    data = z[["key"]].copy()
    report = {"checked": len(z)}
    for name, a, b in [
        ("native", "native_old", "native_new"),
        ("web", "web_old", "web_new"),
        ("old_export", "native_old", "web_old"),
        ("new_export", "native_new", "web_new"),
    ]:
        x = z[a].to_numpy()
        y = z[b].to_numpy()
        cx = sh.centroid(x)
        cy = sh.centroid(y)
        dx = (sh.get_x(cy) - sh.get_x(cx)) * 1200 / 3937
        dy = (sh.get_y(cy) - sh.get_y(cx)) * 1200 / 3937
        dist = np.hypot(dx, dy)
        iou = overlap(x, y)
        data[name + "_distance_m"] = dist
        data[name + "_iou"] = iou
        report[name] = {
            "median_dx_m": round(np.median(dx), 5),
            "median_dy_m": round(np.median(dy), 5),
            "p05_median_p95_m": np.quantile(dist, [0.05, 0.5, 0.95]).round(5).tolist(),
            "median_overlap": round(np.median(iou), 6),
            "pass_999": int((iou >= 0.999).sum()),
        }
    require(len(data) > 0, "No matches")
    data.to_parquet(root / "dk_native.parquet", index=False)
    print(report)
    (dest / "offset.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
