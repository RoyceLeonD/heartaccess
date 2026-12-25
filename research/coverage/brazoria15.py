"""Brazoria. Require three agreeing footprints and certified residential records."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blocks import require
from county11 import load
from macomb03 import XY
from orleans08 import exclusive
from screen10 import boundaries, run
from screen13 import num, reconcile

BOX = (-95.95, 28.77, -94.98, 29.65)


def house(d):
    return (
        d.kind.eq("MA")
        & d.description.eq("MAIN AREA")
        & num(d.area).gt(0)
        & num(d.value).gt(0)
        & num(d.built).between(1700, 2026)
    )


def same_footprint(g, h):
    # The dissolved product rounds vertices. 1 mm cap with relative area guard.
    offset = sh.hausdorff_distance(g, h) * 111320
    relative = sh.area(sh.symmetric_difference(g, h)) / sh.area(g)
    return (offset <= 0.001) & (relative <= 0.0001)


def one(a):
    return a.PID.gt(0) & a.PID.mod(1).eq(0) & ~a.PID.duplicated(False)


def stable(a):
    return one(a) & a.GlobalID.notna() & ~a.GlobalID.duplicated(False)


def residential(i, with_misc):
    if with_misc:
        misc = (
            i.kind.eq("I")
            & i.description.eq("Misc Imp")
            & i.code.eq("A1")
            & i.omitted.eq("N")
        )
        i = i[~misc]
    return i[
        ~i.pid.duplicated(False)
        & i.kind.eq("R")
        & i.description.eq("Residential")
        & i.code.eq("A1")
        & i.omitted.eq("N")
        & num(i.value).gt(0)
    ]


def screen(root, work, bounds, dest, with_misc=False):
    meta = json.loads((root / "source.json").read_text())
    p, e, i, d = [
        pd.read_parquet(root / (k + ".parquet"))
        for k in ["property", "entity", "improvement", "detail"]
    ]
    a, g = load(root, "sept")
    require(
        [len(p), len(e), len(i), len(d), len(a)]
        == [252098, 1930865, 260921, 775727, 280818]
        and p.pid.is_unique
        and set(e.pid) == set(p.pid),
        "Inventory",
    )
    reconcile(e, meta["advertised"])
    county = e[e.cd.eq("GBC")].pid
    cad = e[e.cd.eq("CAD")].pid
    z = dict(
        properties=len(p),
        entities=len(meta["advertised"]),
        zero_entities=sum(v == 0 for v in meta["advertised"].values()),
        entity_rows=len(e),
        county=len(county),
        outside_cad=int((~p.pid.isin(cad)).sum()),
        outside_cad_a1=int((~p.pid.isin(cad) & p.improved.eq("A1")).sum()),
        improvements=len(i),
        details=len(d),
        orphan_improvements=int((~i.pid.isin(p.pid)).sum()),
        orphan_details=int(
            (
                ~pd.MultiIndex.from_frame(d[["pid", "imp"]]).isin(
                    pd.MultiIndex.from_frame(i[["pid", "imp"]])
                )
            ).sum()
        ),
        duplicate_geo=int(p.geo.duplicated(False).sum()),
        repeat_improvement=int(i.pid.duplicated(False).sum()),
        polygons=len(a),
        invalid=int(sh.is_missing(g).sum()),
        duplicate_ids=int(a.PID.duplicated(False).sum()),
        global_missing=int(a.GlobalID.isna().sum()),
        global_repeat_nonnull=int(a.GlobalID.dropna().duplicated(False).sum()),
        nonpositive=int(a.PID.le(0).sum()),
        date_missing=int(a.DATE_MOD.isna().sum()),
        date_max=str(a.DATE_MOD.dropna().max()),
        no_roll=int((~a.PID.isin(p.pid)).sum()),
        no_polygon=int((~p.pid.isin(a.PID)).sum()),
    )
    p = p[
        p.pid.isin(county)
        & p.pid.isin(cad)
        & ~p.geo.duplicated(False)
        & p.geo.str.len().gt(0)
        & p.ptype.eq("R")
        & num(p.supp).eq(0)
        & p.improved.eq("A1")
        & p.land.eq("A1")
        & p.zip5.str.fullmatch("77[0-9]{3}")
        & (num(p.hs) + num(p.other)).gt(0)
    ]
    i = residential(i, with_misc)
    d = d[d.kind.eq("MA")]
    z["repeat_house"] = int(d.pid.duplicated(False).sum())
    d = d[~d.pid.duplicated(False) & house(d)]
    t = (
        p.merge(i[["pid", "imp"]], on="pid", validate="1:1")
        .merge(d[["pid", "imp", "built"]], on=["pid", "imp"], validate="1:1")
        .set_index("pid")
    )
    z["qualified_roll"] = len(t)
    s = a[stable(a) & a.PID.isin(t.index) & ~sh.is_missing(g)].copy()
    z["sept_unique"] = len(s)
    for k, n in [("june", 280274), ("diss", 177257)]:
        v, h = load(root, k)
        v = v.rename(columns={"PARCELS_PI": "PID"})
        require(len(v) == n, "Vintage")
        z[k] = dict(
            n=n,
            invalid=int(sh.is_missing(h).sum()),
            pid_repeat=int(v.PID.duplicated(False).sum()),
            no_current=int((~v.PID.isin(a.PID)).sum()),
            absent=int((~a.PID.isin(v.PID)).sum()),
        )
        good = stable(v) if k == "june" else one(v)
        w = v[good & ~sh.is_missing(h)]
        s = s[s.PID.isin(w.PID)]
        r = w.set_index("PID", drop=False)
        ix = s.PID.map(pd.Series(w.index, index=w.PID)).to_numpy()
        z[k]["common"] = len(s)
        match = sh.equals(g[s.index], h[ix])
        z[k]["equals"] = int(match.sum())
        if k == "june":
            same = s.GlobalID.eq(s.PID.map(r.GlobalID)).to_numpy()
            z[k]["same_global"] = int(same.sum())
            match &= same
        else:
            match = same_footprint(g[s.index], h[ix])
            z[k]["within_tolerance"] = int(match.sum())
        s = s[match]
        del h, w, v, r
    z["stable"] = len(s)
    s[XY] = np.rint(s[["x", "y"]] * 1e6).astype("int32")
    s = s[~s.duplicated(XY, keep=False)]
    s = s[exclusive(g, s, s.index)]
    z["exclusive"] = len(s)
    print(z, flush=True)
    s["key"] = s.PID.astype("int64")
    s["secondary"] = s.PID.map(t.geo)
    s["PROPERTYZIP"] = s.PID.map(t.zip5)
    s["USEDESC"] = "A1 Residential MA"
    if with_misc:
        root = root / "expanded"
        dest = dest / "expanded"
        root.mkdir(exist_ok=True)
        dest.mkdir(exist_ok=True)
    boundaries(root, work, bounds, s, g, z, "TX", "48039", BOX, 0)
    run(root, work, dest, "TX", "texas", "brazoria", "48039")


if __name__ == "__main__":
    screen(*map(Path, sys.argv[1:5]), with_misc=sys.argv[5:] == ["expanded"])
