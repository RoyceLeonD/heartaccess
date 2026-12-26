"""Separate observed situs evidence from polygon and block ZCTA agreement."""

import json

import duckdb
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, require
from macomb03 import XY, geography
from orleans08 import exclusive


def boundaries(root, work, bounds, d, g, z, state, fips, box, n):
    d = d.copy()
    d[XY] = np.rint(d[["x", "y"]] * 1e6).astype("int32")
    d = d[~d.duplicated(XY, keep=False)]
    d = d[exclusive(g, d, d.index)]
    z["exclusive"] = len(d)
    p = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3, "memory_limit": "900MB"}) as con:
        prior = con.execute(
            "select parcel_id,longitude::double x,latitude::double y from read_parquet(?) where county_fips=?",
            [str(p / f"state={state}/source=*/*.parquet"), fips],
        ).df()
        require(len(prior) == n, "Release mismatch")
        _, j = sh.STRtree(g).query(sh.points(prior.x, prior.y), predicate="intersects")
        old = d.index.isin(j) | d.key.isin(prior.parcel_id)
        z["prior_key_or_lot"] = int(old.sum())
        d["prior"] = old
        con.register("d", d[XY])
        dup = con.execute(
            "select distinct lon_e6,lat_e6 from d join read_parquet(?) on round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6",
            [str(p / f"state={state}/source=*/*.parquet")],
        ).df()
        z["prior_coordinate"] = len(dup)
        d["prior"] |= pd.MultiIndex.from_frame(d[XY]).isin(
            pd.MultiIndex.from_frame(dup)
        )
    a = geography(d, g, work, bounds, z, state, fips, box)
    base = pd.read_parquet(work / f"block/results/{state}.parquet").set_index(
        "block_id"
    )
    b = base[base.index.str.startswith(fips)]
    z.update(
        units=int(b.housing_units.sum()),
        paired_units=int(b[b.route_status.eq("both")].housing_units.sum()),
    )
    if "PROPERTYZIP" in a:
        a["postal"] = a.PROPERTYZIP.eq(a.zcta) & a.zcta.eq(a.block_id.map(base.zcta))
        z["postal_mismatch"] = int((~a.postal).sum())
        match = a.postal
    else:
        a["block_zip"] = a.zcta.eq(a.block_id.map(base.zcta))
        z["block_zcta_mismatch"] = int((~a.block_zip).sum())
        match = a.block_zip
    a["pass_screen"] = match & a.county_ok & a.zip_ok & a.block_ok
    if n:
        a.to_parquet(root / "study.parquet", compression="zstd")
        z["study_prior"] = int((a.pass_screen & a.prior).sum())
    a["pass_screen"] &= ~a.prior
    a.to_parquet(root / "screen.parquet", compression="zstd")
    (root / "screen.json").write_text(json.dumps(z, indent=2) + "\n")
    print(z, flush=True)
