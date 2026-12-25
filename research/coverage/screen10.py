"""Verify certified lots against December property and improvement records."""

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
from macomb03 import XY, geography, route
from orleans08 import exclusive
from pyproj import Transformer

BOX = (-96.25, 29.20, -95.35, 29.97)


def valid(g):
    return sh.is_valid(g) & (sh.area(g) > 0) & np.isin(sh.get_type_id(g), [3, 6])


def unique(a, cols):
    return ~a[cols].apply(lambda v: v.duplicated(False)).any(axis=1)


def home(a):
    return (
        a.Land_State_Code.eq("A1")
        & a.Building_SPTB_Code.eq("A1")
        & a.Building_Class.str.startswith("R", na=False)
        & a.Year_Built.between(1700, 2026)
        & a.Total_Living_Area_SqFT.gt(0)
        & a.Improvement_Value.gt(0)
    )


def number(v):
    return pd.to_numeric(v, errors="coerce")


def audit(root, z):
    ids = ["PropertyID", "QuickRefID", "PropertyNumber"]

    def read(n):
        a = pd.read_parquet(root / (n + ".parquet")).reset_index(drop=True)
        z[n] = len(a)
        return a

    r = read("res")
    require(
        r.InstanceID.is_unique
        and r.vwPropertyGeneral_AdHocTaxYear.eq("2026").all()
        and r.cama_TSGRSeg_AdHocTaxYear.eq("2026").all(),
        "Wrong residential export",
    )
    ma = r[r.fSegType.eq("MA")].copy()
    bad = set(r.loc[~r.fPercentComplete.isin(["", "100"]), "PropertyID"])
    z.update(
        main_segments=len(ma),
        incomplete_properties=len(bad),
        main_repeat_rows=int(ma.PropertyID.duplicated(False).sum()),
    )
    del r
    ma = ma[
        unique(ma, ids)
        & ma.PropertyStatusCode.eq("A")
        & ma.PropertyTypeCode.eq("RR")
        & number(ma.fArea).gt(0)
        & number(ma.fBedrooms).gt(0)
        & ~ma.PropertyID.isin(bad)
    ]
    p = read("Property")
    i = read("Improvement")
    require(
        p.PropertyID.is_unique and p.QuickRefID.is_unique and i.InstanceID.is_unique,
        "Export IDs",
    )
    z.update(
        property_repeat_rows=int(p.PropertyNumber.duplicated(False).sum()),
        multi_improvement_rows=int(i.PropertyID.duplicated(False).sum()),
    )
    p = p[
        unique(p, ids)
        & p.SitusState.eq("TX")
        & p.SitusZip.str.fullmatch("77[0-9]{3}")
        & number(p.CurrImprovmentValue).gt(0)
        & number(p.SquareFootage).gt(0)
    ]
    i = i[
        unique(i, ids)
        & i.Sequence.eq("1")
        & i.StateCode.eq("A1")
        & i.Type.eq("R")
        & i.Description.eq("Residential")
        & number(i.ImpValue).gt(0)
    ]
    x = p.merge(i, on=ids, validate="1:1").merge(ma, on=ids, validate="1:1")
    z.update(
        res_main=len(ma),
        eligible_property=len(p),
        eligible_improvement=len(i),
        triple=len(x),
    )
    del p, i, ma
    a = read("CamaSummary").rename(
        columns=dict(
            UID="PropertyID",
            CAD_Reference_Number="QuickRefID",
            Property_Number="PropertyNumber",
        )
    )
    g = sh.from_wkb(a.pop("wkb").to_numpy())
    ok = valid(g)
    z.update(
        invalid_cama=int((~ok).sum()),
        repeat_cama=int((~unique(a, ids)).sum()),
        missing_current=int((~a.QuickRefID.isin(x.QuickRefID)).sum()),
        missing_cama=int((~x.QuickRefID.isin(a.QuickRefID)).sum()),
    )
    g[~ok] = None
    a = a[
        ok
        & unique(a, ids)
        & home(a)
        & a.QuickRefID.str.fullmatch("R[0-9]{5,6}")
        & a.PropertyNumber.str.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{3}-[0-9]{4}-[0-9]{3}")
    ].copy()
    a["row"] = a.index
    d = a.merge(x, on=ids, validate="1:1").set_index("row")
    z.update(certified_home=len(a), identity_join=len(d))
    d = d[
        d.Year_Built.eq(number(d.fActYear))
        & d.Total_Living_Area_SqFT.eq(number(d.SquareFootage))
        & d.Total_Living_Area_SqFT.ge(number(d.fArea))
        & d.Building_Class.eq(d.fSegClass)
    ]
    z.update(stable=len(d))
    t = read("Tier1Lot")
    h = sh.from_wkb(t.pop("wkb").to_numpy())
    ok = valid(h)
    z.update(
        invalid_lot=int((~ok).sum()),
        repeat_lot=int(t.XREFOFLOT.duplicated(False).sum()),
        missing_lot=int((~d.PropertyNumber.isin(t.XREFOFLOT)).sum()),
    )
    h[~ok] = None
    t["lot"] = t.index
    t = t[ok & ~t.XREFOFLOT.duplicated(False) & t.PARCELTYPE.eq("Parcel")]
    d = d.join(
        t.set_index("XREFOFLOT"), on="PropertyNumber", how="inner", validate="1:1"
    )
    z["matched_lot"] = len(d)
    d = d[
        (d.SITUS_ZIP.fillna("").str.strip().eq("") | d.SITUS_ZIP.eq(d.SitusZip))
        & (d.SITUS_STATE.fillna("").str.strip().str.upper().isin(["", "TX", "TEXAS"]))
        & (d.RNUMBER.fillna("").str.strip().eq("") | d.RNUMBER.eq(d.QuickRefID))
    ]
    z["lot_consistency"] = len(d)
    print(z, flush=True)
    d = d[sh.equals(g[d.index], h[d.lot.to_numpy()])].copy()
    z["equal_geometry"] = len(d)
    require(len(d) > 0, "No identical polygons")
    trans = Transformer.from_crs(2278, 4326, always_xy=True).transform
    pt = sh.centroid(g[d.index])
    d["x"], d["y"] = trans(sh.get_x(pt), sh.get_y(pt))
    d[XY] = np.rint(d[["x", "y"]] * 1e6).astype("int32")
    d = d[~d.duplicated(XY, keep=False)]
    z["unique_xy"] = len(d)

    def transform(w):
        v = sh.transform(w, trans, interleaved=False)
        v[~sh.is_valid(v)] = None
        return v

    g = transform(g)
    h = transform(h)
    d = d[exclusive(g, d, d.index) & exclusive(h, d, d.lot.to_numpy())].copy()
    z["exclusive"] = len(d)
    print(z, flush=True)
    d = d.rename(
        columns=dict(
            QuickRefID="key",
            PropertyNumber="secondary",
            SitusZip="PROPERTYZIP",
            Building_SPTB_Code="USEDESC",
        )
    )
    return (
        d[["key", "secondary", "PropertyID", "PROPERTYZIP", "USEDESC", "x", "y", *XY]],
        g,
    )


def screen(root, work, bounds):
    z = {}
    d, g = audit(root, z)
    return boundaries(root, work, bounds, d, g, z, "TX", "48157", BOX, 109)


def boundaries(root, work, bounds, d, g, z, state, fips, box, n):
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
        d = d[~old].copy()
        con.register("d", d[XY])
        dup = con.execute(
            "select distinct lon_e6,lat_e6 from d join read_parquet(?) on round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6",
            [str(p / f"state={state}/source=*/*.parquet")],
        ).df()
        z["prior_coordinate"] = len(dup)
        d = d[~pd.MultiIndex.from_frame(d[XY]).isin(pd.MultiIndex.from_frame(dup))]
    a = geography(d, g, work, bounds, z, state, fips, box)
    base = pd.read_parquet(work / f"block/results/{state}.parquet").set_index(
        "block_id"
    )
    b = base[base.index.str.startswith(fips)]
    z.update(
        units=int(b.housing_units.sum()),
        paired_units=int(b[b.route_status.eq("both")].housing_units.sum()),
    )
    if state == "TX":
        a["postal"] = a.PROPERTYZIP.eq(a.zcta) & a.zcta.eq(a.block_id.map(base.zcta))
        z["postal_mismatch"] = int((~a.postal).sum())
        match = a.postal
    else:
        a["block_zip"] = a.zcta.eq(a.block_id.map(base.zcta))
        z["block_zcta_mismatch"] = int((~a.block_zip).sum())
        match = a.block_zip
    a["pass_screen"] = match & a.county_ok & a.zip_ok & a.block_ok
    a.to_parquet(root / "screen.parquet", compression="zstd")
    (root / "screen.json").write_text(json.dumps(z, indent=2) + "\n")
    print(z, flush=True)


def run(root, work, dest, state="TX", slug="texas", name="fortbend", fips="48157"):
    verify_network(work, slug)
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
    s = route(work, root, a.copy(), z, state)
    require(s.equals(route(work, root, a.copy(), {}, state)), "Replay")
    s.to_parquet(root / f"{name}.parquet", index=False, compression="zstd")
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
    grid = released(work, state)
    z["state_cells"] = len(grid)
    rows = []
    a = cells(b)
    for k, g in grid[grid.route_status.eq("both") & grid.zcta.isin(s.zcta)].groupby(
        "zcta"
    ):
        v = a[a.zcta.eq(k)]
        r = compare(g, v, {fips})
        rows.append(dict(zcta=k, **r))
    rows = pd.DataFrame(rows)
    z["grid"] = total(rows)
    rows.to_csv(dest / f"{name}_cells.csv", index=False)
    (dest / f"{name}.json").write_text(json.dumps(z, indent=2) + "\n")
    print(z)


if __name__ == "__main__":
    if sys.argv[1] == "screen":
        screen(*map(Path, sys.argv[2:]))
    else:
        run(*map(Path, sys.argv[2:]))
