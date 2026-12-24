"""Private WPRDC property joins, strict paired point audit and geography checks."""

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, require, verify_network
from grid07 import cells, released
from grid08 import compare, total
from inventory09 import collect
from macomb03 import XY, geography, route
from orleans08 import exclusive
from pyproj import Transformer

BOX = (-80.45, 40.10, -79.60, 40.80)


def keep(x):
    return ~x.duplicated(False) & x.str.fullmatch("[0-9]{4}[A-Z][0-9A-Z]{11}", na=False)


def housing(d):
    return (
        d.CLASS.eq("R")
        & d.CLASSDESC.eq("RESIDENTIAL")
        & d.USECODE.map(
            {"010": "SINGLE FAMILY", "060": "TOWNHOUSE", "070": "ROWHOUSE"}
        ).eq(d.USEDESC)
        & d.CARDNUMBER.eq("1")
        & d.PROPERTYSTATE.eq("PA")
        & d.PROPERTYZIP.str.fullmatch("[0-9]{5}", na=False)
        & d.YEARBLT.astype(float).between(1700, 2026)
        & d[["FINISHEDLIVINGAREA", "FAIRMARKETBUILDING", "BEDROOMS", "FULLBATHS"]]
        .astype(float)
        .gt(0)
        .all(axis=1)
    )


def audit(root, z):
    x, y, t, c = [
        pd.read_parquet(root / (n + ".parquet"))
        for n in ("shp", "geo", "assess", "points")
    ]
    r = collect(root)
    require(
        len(x) == len(y) == 587066 and len(t) == 584996 and len(c) == 585387,
        "Snapshot totals",
    )
    require(
        x.GlobalID.is_unique
        and x.GlobalID.equals(y.GlobalID)
        and x.GlobalID.str.fullmatch(r"\{[a-fA-F0-9-]{36}\}").all()
        and x.MUNICODE.eq(y.MUNICODE).all(),
        "Export disagreement",
    )
    require(
        t.ASOFDATE.eq("30-NOV-26").all() and t.TAXYEAR.eq("2026").all(),
        "Assessment epoch",
    )
    z.update(
        downloads=len(x),
        indexed=len(r),
        assessments=len(t),
        historical=len(c),
        shape_without_index=int((~x.PIN.isin(r.pin)).sum()),
        index_without_shape=int((~r.pin.isin(x.PIN)).sum()),
        shape_without_roll=int((~x.PIN.isin(t.PARID)).sum()),
        roll_without_shape=int((~t.PARID.isin(x.PIN)).sum()),
        shape_without_centroid=int((~x.PIN.isin(c.PIN)).sum()),
        shape_repeat=int(x.PIN.duplicated(False).sum()),
        index_repeat=int(r.pin.duplicated(False).sum()),
        roll_repeat=int(t.PARID.duplicated(False).sum()),
        point_repeat=int(c.PIN.duplicated(False).sum()),
        blank_or_different=int((~x.PIN.eq(y.PIN)).sum()),
    )
    geom = sh.from_wkb(x.pop("wkb").to_numpy())
    valid = (
        sh.is_valid(geom) & (sh.area(geom) > 0) & np.isin(sh.get_type_id(geom), [3, 6])
    )
    same = []
    for i in range(0, len(x), 20000):
        v = sh.from_wkb(y.wkb.iloc[i : i + 20000].to_numpy())
        same.append(
            sh.is_valid(v) & sh.equals_exact(geom[i : i + len(v)], v, 0, normalize=True)
        )
    both = np.concatenate(same) & valid
    geom[~valid] = None
    z.update(invalid=int((~valid).sum()), exact_valid=int(both.sum()))
    i = keep(x.PIN) & keep(y.PIN) & x.PIN.eq(y.PIN) & both
    a = x.loc[i].rename(columns={"PIN": "key", "GlobalID": "secondary"})
    del x, y
    d = a.join(r[keep(r.pin)].set_index("pin").municode, on="key").join(
        c[keep(c.PIN)].set_index("PIN")[["LAT", "LONG"]], on="key"
    )
    ok = keep(t.PARID) & housing(t)
    z["improved"] = int(ok.sum())
    d = d.join(
        t[ok].set_index("PARID")[["PROPERTYZIP", "MUNICODE", "USEDESC"]],
        on="key",
        rsuffix="_roll",
    )
    d = d[
        d.MUNICODE.astype(str).eq(d.municode)
        & d.municode.eq(d.MUNICODE_roll)
        & d.LAT.notna()
        & d.LONG.notna()
    ].copy()
    z["joined"] = len(d)
    print(z, flush=True)
    d["x"] = pd.to_numeric(d.LONG, errors="coerce")
    d["y"] = pd.to_numeric(d.LAT, errors="coerce")
    d = d[d.x.between(BOX[0], BOX[2]) & d.y.between(BOX[1], BOX[3])].copy()
    d[XY] = np.rint(d[["x", "y"]] * 1e6).astype("int32")
    d = d[~d.duplicated(XY, keep=False)]
    z["distinct_local"] = len(d)
    # Match at both precisions against all valid parcels, even those excluded by use or ID.
    proj = Transformer.from_crs(2272, 4326, always_xy=True)
    geom = sh.transform(geom, proj.transform, interleaved=False)
    bad = ~sh.is_valid(geom)
    geom[bad] = None
    d = d[exclusive(geom, d, d.index)].copy()
    z["unique_interior"] = len(d)
    print(z, flush=True)
    return d, geom


def screen(root, work, bounds):
    z = {}
    d, g = audit(root, z)
    p = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3, "memory_limit": "900MB"}) as con:
        prior = con.execute(
            "select parcel_id,longitude::double x,latitude::double y from read_parquet(?) where county_fips='42003'",
            [str(p / "state=PA/source=*/*.parquet")],
        ).df()
        require(len(prior) == 125, "Release mismatch")
        _, j = sh.STRtree(g).query(sh.points(prior.x, prior.y), predicate="intersects")
        old = d.index.isin(j) | d.key.isin(prior.parcel_id)
        z["prior_key_or_lot"] = int(old.sum())
        d = d[~old].copy()
        con.register("d", d[XY])
        dup = con.execute(
            "select distinct lon_e6,lat_e6 from d join read_parquet(?) on round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6",
            [str(p / "state=PA/source=*/*.parquet")],
        ).df()
        z["prior_coordinate"] = len(dup)
        d = d[~pd.MultiIndex.from_frame(d[XY]).isin(pd.MultiIndex.from_frame(dup))]
    a = geography(d, g, work, bounds, z, "PA", "42003", BOX)
    base = pd.read_parquet(work / "block/results/PA.parquet").set_index("block_id")
    b = base[base.index.str.startswith("42003")]
    z.update(
        units=int(b.housing_units.sum()),
        paired_units=int(b[b.route_status.eq("both")].housing_units.sum()),
    )
    a["postal"] = a.PROPERTYZIP.eq(a.zcta) & a.zcta.eq(a.block_id.map(base.zcta))
    z["postal_mismatch"] = int((~a.postal).sum())
    a["pass_screen"] = a.postal & a.county_ok & a.zip_ok & a.block_ok
    a.to_parquet(root / "screen.parquet", compression="zstd")
    (root / "screen.json").write_text(json.dumps(z, indent=2) + "\n")
    print(z, flush=True)


def run(root, work, dest):
    verify_network(work, "pennsylvania")
    z = json.loads((root / "screen.json").read_text())
    d = pd.read_parquet(root / "screen.parquet")
    a = d[d.pass_screen].reset_index(drop=True)
    require(
        len(a) > 0
        and a.key.is_unique
        and a.secondary.is_unique
        and not a.duplicated(XY).any(),
        "Duplicate or empty",
    )
    s = route(work, root, a.copy(), z, "PA")
    require(s.equals(route(work, root, a.copy(), {}, "PA")), "Replay")
    s.to_parquet(root / "allegheny.parquet", index=False, compression="zstd")
    p = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3, "memory_limit": "900MB"}) as con:
        seen = set(
            con.execute(
                "select distinct zcta from read_parquet(?)",
                [str(p / "state=*/source=*/*.parquet")],
            )
            .df()
            .zcta
        )
    b = s[s.status.eq(0)]
    z.update(
        records=len(s),
        status=s.status.value_counts().to_dict(),
        types=s.USEDESC.value_counts().to_dict(),
        blocks=s.block_id.nunique(),
        areas=s.zcta.nunique(),
        new_paired_areas=len(set(b.zcta) - seen),
        new_pairs=int((~b.zcta.isin(seen)).sum()),
        near50=int(b.road_gap_m.le(50).sum()),
        gap_p50_p95=b.road_gap_m.quantile([0.5, 0.95]).tolist(),
    )
    grid = released(work, "PA")
    z["state_cells"] = len(grid)
    rows = []
    a = cells(b)
    for k, g in grid[grid.route_status.eq("both") & grid.zcta.isin(s.zcta)].groupby(
        "zcta"
    ):
        v = a[a.zcta.eq(k)]
        r = compare(g, v, {"42003"})
        rows.append(dict(zcta=k, **r))
    rows = pd.DataFrame(rows)
    z["grid"] = total(rows)
    rows.to_csv(dest / "allegheny_cells.csv", index=False)
    (dest / "allegheny.json").write_text(json.dumps(z, indent=2) + "\n")
    print(z)


if __name__ == "__main__":
    if sys.argv[1] == "screen":
        screen(*map(Path, sys.argv[2:]))
    else:
        run(*map(Path, sys.argv[2:]))
