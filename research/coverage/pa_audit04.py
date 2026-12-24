"""Reconcile pass 03 with WPRDC's parallel exports. Raw owner data is never exported."""

import json
import sys
from pathlib import Path

import duckdb
import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from allegheny03 import residential
from blocks import ROOT, SNAPSHOT, digest, require
from scipy.spatial import cKDTree


def roll_check(p3, path, cache):
    meta = json.loads((p3 / "leads/allegheny.json").read_text())["resources"][0]
    require(path.stat().st_size == meta["size"], "File size changed")
    report = {
        "bulk_sha256": digest(path),
        "catalog_hash": meta["hash"],
        "bytes": path.stat().st_size,
    }
    use = [
        "PARID",
        "CLASSDESC",
        "USEDESC",
        "YEARBLT",
        "FINISHEDLIVINGAREA",
        "PROPERTYHOUSENUM",
    ]
    a = pd.read_csv(
        path, usecols=use, encoding="latin1", dtype=str, keep_default_na=False
    )
    a["has_number"] = pd.to_numeric(a.pop("PROPERTYHOUSENUM"), errors="coerce").gt(0)
    api = pd.concat(
        [pd.read_parquet(p) for p in sorted((p3 / "allegheny").glob("*.parquet"))],
        ignore_index=True,
    )
    report.update(
        api=len(api),
        bulk=len(a),
        bulk_ids=a.PARID.nunique(),
        api_only=int((~api.PARID.isin(a.PARID)).sum()),
        bulk_only=int((~a.PARID.isin(api.PARID)).sum()),
    )
    require(a.PARID.is_unique and api.PARID.is_unique, "Nonunique roll")
    a = a.set_index("PARID").sort_index()
    api = api.set_index("PARID").sort_index()
    ref = api.loc[api.index.intersection(a.index)]
    a = a.loc[ref.index]
    flags = {}
    for k in a:
        if k in ["YEARBLT", "FINISHEDLIVINGAREA"]:
            a[k] = pd.to_numeric(a[k], errors="coerce")
            flags[k] = ~(a[k].eq(ref[k]) | (a[k].isna() & ref[k].isna()))
        elif k == "has_number":
            flags[k] = a[k].ne(ref[k])
        else:
            flags[k] = a[k].fillna("").str.strip().ne(ref[k].fillna("").str.strip())
    diffs = pd.DataFrame(flags)
    report.update(
        different_fields=diffs.sum().to_dict(),
        different_rows=int(diffs.any(axis=1).sum()),
        screen_disagreements=int(residential(a).ne(residential(ref)).sum()),
    )
    s = pd.read_parquet(p3 / "pa_trial.parquet")
    report["trial_unconfirmed"] = int(
        (~s.PIN.isin(a.index[~diffs.any(axis=1) & residential(a)])).sum()
    )
    a.to_parquet(cache / "assessment_projection.parquet", compression="zstd")
    print(report, flush=True)
    return report


def boundary_check(p3, path, cache):
    require(
        digest(path)
        == "28447d3ef1a7af821aabd58ce77881841445a71774f4b0bba95bd1cac18cacdc",
        "Different December export",
    )
    fields = ["PIN", "GlobalID"]
    z = gp.read_file(p3 / "allegheny/boundaries.zip", columns=fields, use_arrow=True)
    a = gp.read_file(path, columns=fields, use_arrow=True)
    require(a.crs == z.crs and a.crs.to_epsg() == 2272, "Wrong CRS")
    for t in [z, a]:
        t["key"] = t.GlobalID.str.upper().str.strip("{}")
        require(
            t.key.is_unique and t.key.notna().all(), "Duplicate or missing global key"
        )
        t.set_index("key", inplace=True)
    ids = z.index.intersection(a.index)
    report = {
        "geojson_sha256": digest(path),
        "shapes": len(z),
        "geojson": len(a),
        "shared_globalid": len(ids),
        "export_only": len(a) - len(ids),
        "shape_only": len(z) - len(ids),
    }
    aa = a.loc[ids]
    zz = z.loc[ids]
    valid = aa.is_valid & zz.is_valid
    report["pin_raw_difference"] = int(aa.PIN.fillna("").ne(zz.PIN.fillna("")).sum())
    same = aa.PIN.fillna("").str.strip().eq(zz.PIN.fillna("").str.strip())
    equal = np.zeros(len(ids), bool)
    for offset in range(0, len(ids), 20000):
        sl = slice(offset, offset + 20000)
        x = aa.geometry.values[sl]
        y = zz.geometry.values[sl]
        equal[sl] = sh.equals_exact(x, y, 1e-5, normalize=True)
    report.update(
        pin_difference=int((~same).sum()),
        invalid_either=int((~valid).sum()),
        valid_nonidentical=int((valid & ~equal).sum()),
        nonidentical_shapes=int((~equal).sum()),
    )
    verified = same & valid & equal
    trial = pd.read_parquet(p3 / "pa_trial.parquet")
    keys = trial.GlobalID.str.upper().str.strip("{}")
    report["trial_unconfirmed"] = int((~keys.isin(ids[verified])).sum())
    out = pd.DataFrame(
        {"PIN": aa.PIN, "same_pin": same, "valid_both": valid, "equal": equal}
    )
    out.to_parquet(cache / "boundary_checks.parquet", compression="zstd")
    p = str(ROOT / "build/research" / SNAPSHOT / "parcels/state=PA/source=*/*.parquet")
    rows = duckdb.sql(
        f"""select parcel_id, source_id, longitude::double x, latitude::double y from read_parquet('{p}') where county_fips='42003'"""
    ).df()
    require(len(rows) == 125, "Changed spillover")
    pts = gp.GeoSeries(sh.points(rows.x, rows.y), crs=4326).to_crs(2272)
    tree = sh.STRtree(z.loc[verified[verified].index].geometry.values)
    i, j = tree.query(pts.to_numpy(), predicate="intersects")
    q = z.loc[verified[verified].index].index[j]
    close = gp.GeoSeries(
        sh.points(trial.lon_e6 / 1e6, trial.lat_e6 / 1e6), crs=4326
    ).to_crs(2272)
    dist, _ = cKDTree(np.c_[close.x, close.y]).query(np.c_[pts.x, pts.y])
    report["released_cross_checks"] = {
        "rows": len(rows),
        "inside_verified_shapes": len(set(i)),
        "intersecting_trial_lots": len(set(q) & set(keys)),
        "within_25m": int((dist * 0.30480061 <= 25).sum()),
    }
    out2 = trial[["GlobalID", "PIN"]].copy()
    out2["shape_confirmed"] = keys.isin(ids[verified])
    out2["published_in_lot"] = keys.isin(q)
    out2.to_parquet(cache / "pa_flags.parquet", index=False, compression="zstd")
    print(report, flush=True)
    return report


if __name__ == "__main__":
    p3, roll, geo, cache, dest = map(Path, sys.argv[1:])
    r = roll_check(p3, roll, cache)
    b = boundary_check(p3, geo, cache)
    (dest / "pa_audit.json").write_text(
        json.dumps({"roll": r, "geometry": b}, indent=2) + "\n"
    )
