"""Reconcile NCAD transfer totals and both dated GIS inventories before routing."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blocks import require
from macomb03 import XY
from orleans08 import exclusive
from pyproj import Transformer
from screen10 import boundaries, run, unique, valid

BOX = (-98.1, 27.38, -96.93, 28.0)
KEY = ["PROP_ID", "TAXID", "geo_id", "GlobalID"]


def num(a):
    return pd.to_numeric(a, errors="coerce")


def identity(t):
    return (
        t.PROP_ID.gt(0)
        & t.PROP_ID.eq(t.prop_id_1)
        & t.geo_id.str.fullmatch("[0-9]{4}-[0-9]{4}-[0-9]{4}", na=False)
        & t.geo_id.str.replace("-", "", regex=False).eq(t.TAXID)
        & t.simple_geo.eq(t.TAXID)
    ).fillna(False)


def house(t, year):
    return (
        t.prop_val_y.eq(year)
        & t.prop_type_.eq("R")
        & t.state_cd.eq("A1")
        & t.imprv_type.eq("R")
        & t.yr_blt.between(1700, 2026)
        & t.sup_num.eq(0)
    )


def eligible(i):
    return (
        i.kind.eq("R")
        & i.description.eq("RESIDENTIAL")
        & i.code.eq("A1")
        & i.omitted.eq("N")
        & num(i.value).gt(0)
    )


def reconcile(e, advertised):
    counts = e.cd.value_counts()
    require(
        set(counts.index) <= set(advertised)
        and counts.reindex(advertised, fill_value=0).to_dict() == advertised
        and not e.duplicated(["cd", "pid"]).any(),
        "Entity totals",
    )


def screen(root, work, bounds):
    meta = json.loads((root / "source.json").read_text())
    z = {}

    def get(k):
        return pd.read_parquet(root / (k + ".parquet"))

    p, e, i, m = map(get, ["property", "entity", "improvement", "detail"])
    totals = meta["10"]["advertised"]
    reconcile(e, totals)
    require(
        p.pid.is_unique
        and e.pid.isin(p.pid).all()
        and not i.duplicated(["pid", "imp"]).any()
        and not m.duplicated(["pid", "imp", "detail"]).any(),
        "Roll keys",
    )
    county = e.loc[e.cd.eq("GNU"), "pid"]
    z.update(
        properties=len(p),
        entity_rows=len(e),
        entities=len(totals),
        empty_entities=sum(n == 0 for n in totals.values()),
        county=len(county),
        not_county=int((~p.pid.isin(county)).sum()),
        improvements=len(i),
        orphan_improvements=int((~i.pid.isin(p.pid)).sum()),
        detail=len(m),
        orphan_detail=int(
            (
                ~pd.MultiIndex.from_frame(m[["pid", "imp"]]).isin(
                    pd.MultiIndex.from_frame(i[["pid", "imp"]])
                )
            ).sum()
        ),
        repeat_property_geo=int(p.geo.duplicated(False).sum()),
    )
    del e
    p = p[
        p.pid.isin(county)
        & ~p.geo.duplicated(False)
        & p.ptype.eq("R")
        & num(p.supp).eq(0)
        & p.improved.eq("A1")
        & p.land.eq("A1")
        & p.zip5.str.fullmatch("78[0-9]{3}")
        & (num(p.hs) + num(p.other)).gt(0)
    ]
    z["property_filter"] = len(p)
    z["multiple_improvement_rows"] = int(i.pid.duplicated(False).sum())
    i = i[~i.pid.duplicated(False) & eligible(i)]
    m = m[m.kind.eq("MA")]
    z["repeat_main_rows"] = int(m.pid.duplicated(False).sum())
    m = m[
        ~m.pid.duplicated(False)
        & m.description.eq("MAIN AREA")
        & num(m.built).between(1700, 2026)
        & num(m.area).gt(0)
        & num(m.value).gt(0)
    ]
    r = p.merge(i[["pid", "imp"]], on="pid", validate="1:1").merge(
        m[["pid", "imp", "built"]], on=["pid", "imp"], validate="1:1"
    )
    z.update(single_improved=len(i), main_area=len(m), matched_roll=len(r))
    del m, i, p

    def layer(k, y):
        a = get(k)
        require(
            len(a) == meta[k]["n"] and a.GlobalID.is_unique and a.OBJECTID.is_unique,
            "Layer drift",
        )
        g = sh.from_wkb(a.pop("wkb").to_numpy())
        ok = valid(g)
        g[~ok] = None
        good = identity(a)
        u = unique(a, KEY + ["prop_id_1", "simple_geo"])
        keep = u & good & ok & house(a, y)
        z[k] = dict(
            total=len(a),
            year=y,
            year_rows=int(a.prop_val_y.eq(y).sum()),
            object_id_gaps=int(a.OBJECTID.max() - a.OBJECTID.min() + 1 - len(a)),
            invalid=int((~ok).sum()),
            bad_id=int((~good).sum()),
            repeat=int((~u).sum()),
            eligible=int(keep.sum()),
        )
        return a, g, keep

    a, g, ak = layer("gis08", 2026)
    b, h, bk = layer("gis10", 2027)
    z.update(
        july_only_guid=int((~a.GlobalID.isin(b.GlobalID)).sum()),
        oct_only_guid=int((~b.GlobalID.isin(a.GlobalID)).sum()),
        july_without_property=int((~a.PROP_ID.isin(get("property").pid)).sum()),
        roll_missing_july=int((~r.pid.isin(a.PROP_ID)).sum()),
    )
    a["row"] = a.index
    b["j"] = b.index
    d = (
        a[ak]
        .merge(b.loc[bk, KEY + ["j", "yr_blt"]], on=KEY + ["yr_blt"], validate="1:1")
        .set_index("row")
    )
    z["stable"] = len(d)
    d = d.join(
        r.set_index(["pid", "geo"]),
        on=["PROP_ID", "geo_id"],
        how="inner",
        validate="1:1",
    )
    z["roll_gis"] = len(d)
    d = d[d.yr_blt.eq(num(d.built))]
    z["year_match"] = len(d)
    d = d[sh.equals(g[d.index], h[d.j.to_numpy()])].copy()
    z["geometry_match"] = len(d)
    print(z, flush=True)
    require(len(d) > 0, "No matches")
    trans = Transformer.from_crs(2279, 4326, always_xy=True).transform
    pts = sh.centroid(g[d.index])
    d["x"], d["y"] = trans(sh.get_x(pts), sh.get_y(pts))
    d[XY] = np.rint(d[["x", "y"]] * 1e6).astype("int32")
    d = d[~d.duplicated(XY, keep=False)]
    z["unique_xy"] = len(d)
    for k, v, col in [("july", g, None), ("oct", h, "j")]:
        w = sh.transform(v, trans, interleaved=False)
        w[~valid(w)] = None
        d = d[exclusive(w, d, d.index if col is None else d.j.to_numpy())].copy()
        z["exclusive_" + k] = len(d)
        if col is None:
            polys = w
    d["key"] = d.TAXID
    d["secondary"] = d.PROP_ID
    d["USEDESC"] = "A1 single family"
    d["PROPERTYZIP"] = d.zip5
    boundaries(root, work, bounds, d, polys, z, "TX", "48355", BOX, 0)


if __name__ == "__main__":
    root, work, bounds, dest = map(Path, sys.argv[1:])
    screen(root, work, bounds)
    run(root, work, dest, "TX", "texas", "nueces", "48355")
