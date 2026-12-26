"""Require simultaneous property and geometry evidence across different 2026 district exports."""

import json
import sys
from pathlib import Path

import pandas as pd
import shapely as sh
from blocks import require

from county11 import load
from macomb03 import XY
from screen10 import run, unique
from screen13 import num
from spatial16 import boundaries

BOX = (-97.96, 30.70, -97.03, 31.44)


def corroborated(t):
    total = num(t.hs.replace("", "0")) + num(t.nh.replace("", "0"))
    return (
        num(t.value).gt(0)
        & total.eq(num(t.value))
        & t.built.eq(t.roll_year)
        & num(t.area).ge(num(t.heat))
    )


def trial(folder, work, bounds, dest):
    root = folder / "p17/bell"
    a, g = load(root, "gis")
    a["DATE_"] = pd.to_datetime(a.DATE_)
    p, b, c = [
        pd.read_parquet(root / (k + ".parquet")) for k in ("nal", "bldsar", "cond")
    ]
    require(
        len(p) == 167065
        and len(b) == 736025
        and len(a) == 170881
        and len(c) == 195159
        and c.date.eq("46363").all()
        and c.year.eq("2026").all()
        and c.status.eq("Certified").all(),
        "Inventory",
    )
    z = dict(
        gis=len(a),
        invalid=int(sh.is_missing(g).sum()),
        missing_date=int(a.DATE_.isna().sum()),
        latest_date=str(a.DATE_.max().date()),
        repeated_pid=int(a.PROP_ID.duplicated(False).sum()),
        repeated_global=int(a.GlobalID.duplicated(False).sum()),
        missing_geo=int(a.GEO_ID.isna().sum()),
        repeated_geo=int(a.GEO_ID.dropna().duplicated(False).sum()),
        roll=len(p),
        roll_repeat=int(p.pid.duplicated(False).sum()),
        area_rows=len(b),
        snapshot=len(c),
        snapshot_repeat=int(c.pid.duplicated(False).sum()),
        no_situs_zip=int(c.zip.eq("").sum()),
        gis_without_roll=int((~a.PROP_ID.astype(str).isin(p.pid)).sum()),
        roll_without_gis=int((~p.pid.isin(a.PROP_ID.astype(str))).sum()),
        orphan_area=int((~b.pid.isin(p.pid)).sum()),
    )

    def residential(t):
        return (
            t.code.eq("A1")
            & t.desc.eq("REAL-RES/SINGLE FAMILY")
            & num(t.area).gt(0)
            & num(t.built).between(1800, 2026)
        )

    p = p[
        unique(p, ["pid", "strap"]) & residential(p) & p.strap.eq(p.pid.str.zfill(10))
    ]
    c = c[
        unique(c, ["pid", "id"])
        & c.pid.eq(c.id)
        & c.type.eq("R")
        & residential(c)
        & c.zip.str.fullmatch("7[0-9]{4}")
    ]
    b = b[b.kind.eq("RES")]
    b = b[
        ~b.pid.duplicated(False)
        & b.num.eq("1")
        & b.desc.eq("RESIDENTIAL")
        & num(b.value).gt(0)
    ]
    t = p.merge(
        b[["pid", "strap", "area"]].rename(columns={"area": "main"}),
        on=["pid", "strap"],
        validate="1:1",
    )
    t = t[t.area.eq(t.main)].rename(columns={"area": "heat", "built": "roll_year"})
    z["main_heat_agree"] = len(t)
    t = c.merge(t[["pid", "heat", "roll_year", "value"]], on="pid", validate="1:1")
    z["two_rolls"] = len(t)
    t = t[corroborated(t)].set_index("pid")
    z["agreed"] = len(t)
    v = a[
        a.PROP_ID.gt(0)
        & unique(a, ["PROP_ID", "GlobalID"])
        & a.GlobalID.notna()
        & ~a.extra
        & ~sh.is_missing(g)
        & a.DATE_.le("2026-11-30")
        & (
            a.GEO_ID.isna()
            | (
                ~a.GEO_ID.duplicated(False)
                & a.GEO_ID.str.fullmatch("[0-9]{10}", na=False)
            )
        )
    ].copy()
    v["key"] = v.PROP_ID.astype(str)
    v = v[v.key.isin(t.index)].copy()
    v["equal_area"] = v.key.map(t.area).eq(v.key.map(t.heat))
    v["secondary"] = v.GlobalID
    v["PROPERTYZIP"] = v.key.map(t.zip)
    v["USEDESC"] = "A1 RES"
    z["dated"] = len(v)
    print(z, flush=True)
    boundaries(root, work, bounds, v, g, z, "TX", "48027", BOX, 0)
    run(root, work, dest, "TX", "texas", "bell", "48027")
    v = pd.read_parquet(root / "bell.parquet")
    old = pd.read_parquet(folder / "p1/cache/parcel/trial-parcels.parquet")
    old = old[old.county_fips.eq("48027")]
    require(len(old) == 5573, "Earlier trial")
    _, j = sh.STRtree(g).query(
        sh.points(old.lon_e6 / 1e6, old.lat_e6 / 1e6), predicate="intersects"
    )
    by_id = v.key.isin(old.parcel_id)
    prior = (
        by_id
        | v.key.isin(a.iloc[j].PROP_ID.astype(str))
        | pd.MultiIndex.from_frame(v[XY]).isin(pd.MultiIndex.from_frame(old[XY]))
    )
    extra = v[~prior]
    extra.to_parquet(root / "additional.parquet", index=False, compression="zstd")
    b = extra[extra.status.eq(0)]
    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    stats = dict(
        exact_area_pairs=int(b.equal_area.sum()),
        previous=len(old),
        by_id=int(by_id.sum()),
        other_overlap=int((prior & ~by_id).sum()),
        new=len(extra),
        new_pairs=len(b),
        new_near=int(b.road_gap_m.le(50).sum()),
        in_unpaired_blocks=int(b.block_id.map(base.route_status).ne("both").sum()),
        areas=b.zcta.nunique(),
    )
    (dest / "bell_additional.json").write_text(json.dumps(stats, indent=2) + "\n")


if __name__ == "__main__":
    trial(*map(Path, sys.argv[1:]))
