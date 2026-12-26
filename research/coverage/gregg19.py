"""Gregg preliminary research screen. Do not promote a mismatched appraisal total."""

import json, sys
from pathlib import Path
from unittest.mock import patch
import numpy as np, pandas as pd, shapely as sh
from blocks import require
from county11 import load
from screen10 import run, unique
from screen13 import num
from macomb03 import XY
from orleans08 import exclusive
from spatial16 import boundaries
from brazoria15 import same_footprint
from lubbock16 import summarize

BOX = (-95.15, 32.21, -94.45, 32.76)


def identity(a, g):
    return (
        unique(a, ["key", "prop_id", "geo_id"])
        & a.prop_id.gt(0)
        & a.prop_id.astype(str).eq(a.key)
        & a.geo_id.notna()
        & a.county.eq("GGG")
        & a.imprv_val.gt(0)
        & a.situs_zip.str.fullmatch("75[0-9]{3}", na=False)
        & ~sh.is_missing(g)
    )


def residential(p):
    return (
        unique(p, ["pid", "strap"])
        & p.strap.eq(p.pid.str.zfill(10))
        & p.entity.eq("GREGG COUNTY")
        & p.code.eq("A1")
        & p.desc.eq("REAL - RESIDENTIAL, SINGLE FAMILY")
        & num(p.heat).gt(0)
        & num(p.built).between(1700, 2025)
        & num(p.val).gt(0)
    )


def trial(folder, work, bounds, dest, name="gregg"):
    root = folder / "p19"
    a, g = load(root, "current")
    b, h = load(root, "earlier")
    p, d = [pd.read_parquet(root / (n + ".parquet")) for n in ["nal", "bldsar"]]
    require(
        [len(t) for t in (a, b, p, d)] == [76340, 77840, 63870, 252777]
        and a.EditDate.astype(str).eq("2026-09-08").all(),
        "Inventory",
    )
    stats = dict(
        quarantine=True,
        year=2026,
        gis=len(a),
        earlier=len(b),
        invalid=[int(sh.is_missing(s).sum()) for s in (h, g)],
        pid_repeat=[int(x.prop_id.duplicated(False).sum()) for x in (b, a)],
        identifier_conflict=[
            int(x.prop_id.astype(str).ne(x.key).sum()) for x in (b, a)
        ],
        geo_repeat=[int(x.geo_id.dropna().duplicated(False).sum()) for x in (b, a)],
        no_zip=[
            int((~x.situs_zip.str.fullmatch("[0-9]{5}", na=False)).sum())
            for x in (b, a)
        ],
        roll=len(p),
        roll_repeat=int(p.pid.duplicated(False).sum()),
        all_categories_report=130149,
        category_report_A1=32712,
        roll_A1=int(p.code.eq("A1").sum()),
        distinct_A1=p[p.code.eq("A1")].pid.nunique(),
        areas_detail=len(d),
        orphan_area=int((~d.pid.isin(p.pid)).sum()),
        no_roll=int((~a.key.isin(p.pid)).sum()),
        no_geometry_key=int((~p.pid.isin(a.key)).sum()),
        new=int((~a.key.isin(b.key)).sum()),
        gone=int((~b.key.isin(a.key)).sum()),
    )
    q = p[residential(p)].copy()
    stats["residential"] = len(q)
    multi = d[~d.building.eq("1")].pid
    u = d[d.area_cd.eq("MA")].copy()
    u = u[
        unique(u, ["pid", "strap"])
        & u.strap.eq(u.pid.str.zfill(10))
        & u.label.eq("RESIDENTIAL")
        & ~u.pid.isin(multi)
        & num(u.amount).gt(0)
        & num(u.actual).gt(0)
    ]
    v = q.merge(u, on=["pid", "strap"], validate="1:1")
    v = v[num(v.heat).eq(num(v.actual))].set_index("pid")
    stats["exact_area"] = len(v)
    earlier = (
        b[identity(b, h) & b.statecode.eq("A1") & num(b.livarea).gt(0)]
        .reset_index()
        .set_index("key")
    )
    x = a[identity(a, g) & a.key.isin(earlier.index) & a.key.isin(v.index)].copy()
    stats["identified"] = len(x)
    x = x[
        x.geo_id.eq(x.key.map(earlier.geo_id))
        & x.situs_zip.eq(x.key.map(earlier.situs_zip))
    ]
    stats["stable_geo_situs"] = len(x)
    x = x[x.key.map(num(earlier.livarea)).eq(x.key.map(num(v.heat)))]
    stats["stable_area"] = len(x)
    same = x.imprv_val.eq(x.key.map(num(v.total)))
    stats["certified_value"] = int(same.sum())
    if name == "vintage":
        c = pd.read_parquet(root / "cama.parquet")
        require(len(c) == 63067, "Prior inventory")
        stats["prior_cama"] = len(c)
        stats["prior_repeat"] = int(c.pid.duplicated(False).sum())
        c = c[~c.pid.duplicated(False) & c.kind.eq("R")].set_index("pid")
        old = (
            x.imprv_val.eq(x.key.map(num(c.hs) + num(c.other)))
            & x.situs_zip.eq(x.key.map(c.zip))
            & x.imprv_val.eq(x.key.map(earlier.imprv_val))
        )
        stats["prior_value_zip"] = int(old.sum())
        stats["both_year_values"] = int((old & same).sum())
        x = x[old & ~same].copy()
        root = root / "vintage"
        root.mkdir(exist_ok=True)
    else:
        require(name == "gregg", "Trial")
        x = x[same].copy()
    stats["value_screen"] = len(x)
    print(stats, flush=True)
    j = x.key.map(earlier["index"]).to_numpy(int)
    x[XY] = np.rint(x[["x", "y"]].to_numpy() * 1e6).astype("int32")
    x = x[same_footprint(g[x.index], h[j]) & exclusive(h, x, j)].copy()
    stats["stable_footprint"] = len(x)
    x["secondary"] = x.geo_id
    x["PROPERTYZIP"] = x.situs_zip
    x["USEDESC"] = "A1 RES MA"
    require(len(x) > 0, "No candidates")
    print(len(x), flush=True)
    boundaries(root, work, bounds, x, g, stats, "TX", "48183", BOX, 0)
    with patch("screen10.total", summarize):
        run(root, work, dest, "TX", "texas", name, "48183")


if __name__ == "__main__":
    trial(*map(Path, sys.argv[1:5]), *sys.argv[5:])
