"""Jefferson TX. Two ID columns plus geography ID. Require both rolls and a unique house detail."""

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
from screen10 import boundaries, run, unique
from screen13 import num, reconcile

BOX = (-94.51, 29.52, -93.77, 30.21)


def house(d):
    return (
        d.kind.eq("HSE")
        & d.description.eq("HOUSE")
        & num(d.area).gt(0)
        & num(d.value).gt(0)
        & num(d.built).between(1700, 2026)
    )


def parcel_check(a):
    return (
        a.Parcel_No.notna()
        & ~a.Parcel_No.duplicated(False)
        & num(a.Parcel_No).eq(a.Prop_ID)
    )


def screen(root, work, bounds, dest):
    meta = json.loads((root / "source.json").read_text())
    p, e, i, d = [
        pd.read_parquet(root / (k + ".parquet"))
        for k in ["property", "entity", "improvement", "detail"]
    ]
    a, g = load(root, "parcels")
    require(
        [len(p), len(e), len(i), len(d), len(a)]
        == [154028, 1244315, 99033, 381605, 122488]
        and p.pid.is_unique
        and a.GlobalID.is_unique
        and set(e.pid) == set(p.pid),
        "Inventory",
    )
    reconcile(e, meta["advertised"])
    county = e[e.cd.eq("901")].pid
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
        duplicate_ids=int(a.Prop_ID.duplicated(False).sum()),
        id_disagree=int(a.Prop_ID.ne(a.prop_id_1).sum()),
        no_roll=int((~a.Prop_ID.isin(p.pid)).sum()),
        no_polygon=int((~p.pid.isin(a.Prop_ID)).sum()),
    )
    p = p[
        p.pid.isin(county)
        & p.pid.isin(cad)
        & ~p.geo.duplicated(False)
        & p.geo.str.len().eq(23)
        & p.ptype.eq("R")
        & num(p.supp).eq(0)
        & p.improved.eq("A1")
        & p.land.eq("A1")
        & p.zip5.str.fullmatch("77[0-9]{3}")
        & (num(p.hs) + num(p.other)).gt(0)
    ]
    i = i[
        ~i.pid.duplicated(False)
        & i.kind.eq("R")
        & i.description.eq("Residential")
        & i.code.eq("A1")
        & i.omitted.eq("N")
        & num(i.value).gt(0)
    ]
    d = d[d.kind.eq("HSE")]
    z["repeat_house"] = int(d.pid.duplicated(False).sum())
    d = d[~d.pid.duplicated(False) & house(d)]
    t = (
        p.merge(i[["pid", "imp"]], on="pid", validate="1:1")
        .merge(d[["pid", "imp", "built"]], on=["pid", "imp"], validate="1:1")
        .set_index("pid")
    )
    z["qualified_roll"] = len(t)
    ok = (
        a.Prop_ID.eq(a.prop_id_1)
        & a.Prop_ID.isin(t.index)
        & unique(a, ["Prop_ID", "prop_id_1", "geo_id"])
        & a.county.eq("901")
        & a.state_code.eq("A1")
        & a.IsSeed.eq(0)
        & a.RetiredByR.isna()
        & a.imprv_val.gt(0)
        & ~sh.is_missing(g)
    )
    triple = parcel_check(a)
    z["additional_id_exclusions_before_geo"] = int((ok & ~triple).sum())
    s = a[ok & triple].copy()
    s = s[s.geo_id.eq(s.Prop_ID.map(t.geo))]
    z["dual"] = len(s)
    s = s[num(s.YrBlt).eq(num(s.Prop_ID.map(t.built)))]
    z["years"] = len(s)
    s = s[s.situs_zip.eq(s.Prop_ID.map(t.zip5))]
    z["postal"] = len(s)
    s[XY] = np.rint(s[["x", "y"]] * 1e6).astype("int32")
    s = s[~s.duplicated(XY, keep=False)]
    s = s[exclusive(g, s, s.index)]
    z["exclusive"] = len(s)
    print(z, flush=True)
    s["key"] = s.geo_id
    s["secondary"] = s.Prop_ID
    s["PROPERTYZIP"] = s.situs_zip
    s["USEDESC"] = "A1 with HSE"
    boundaries(root, work, bounds, s, g, z, "TX", "48245", BOX, 0)
    run(root, work, dest, "TX", "texas", "jefferson_tx", "48245")


if __name__ == "__main__":
    screen(*map(Path, sys.argv[1:]))
