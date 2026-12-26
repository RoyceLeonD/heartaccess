"""Require simultaneous property and geometry evidence across different 2026 district exports."""

import json
import sys
from pathlib import Path

import pandas as pd
import shapely as sh
from blocks import require
from brazoria15 import house
from county11 import load
from macomb03 import XY
from screen10 import run, unique
from screen13 import num
from spatial16 import boundaries

from brazoria15 import same_footprint
from orleans08 import exclusive
import numpy as np

BOX = (-96.63, 30.30, -96.06, 31.00)


def admissible(a, g):
    return (
        unique(a, ["PROP_ID", "geo_id"])
        & a.PROP_ID.eq(a.prop_id_1)
        & a.PROP_ID.gt(0)
        & a.geo_id.str.len().eq(16)
        & a.Imprv_Val.gt(0)
        & a.state_cd.eq("A1")
        & a.living_are.gt(0)
        & num(a.ImpCnt).eq(1)
        & a.yr_blt.between(1700, 2026)
        & num(a.yr_built).eq(a.yr_blt)
        & ~sh.is_missing(g)
    )


def trial(folder, work, bounds, dest, cohort="brazos"):
    root = folder / "p18"
    meta = json.loads((root / "source.json").read_text())
    p, i, d, e = [
        pd.read_parquet(root / (k + ".parquet"))
        for k in ["property", "improvement", "detail", "entity"]
    ]
    a, g = load(root, "august")
    adv = meta["advertised"]
    counts = e.cd.value_counts()
    require(
        set(counts.index) <= set(adv)
        and counts.reindex(adv, fill_value=0).to_dict() == adv,
        "Entity totals",
    )
    b, h = load(root, "april")
    require(
        len(a) == 78017 and len(b) == 77433 and len(p) == 132377 and len(e) == 670818,
        "Count",
    )
    matched = admissible(a, g)
    earlier = admissible(b, h)
    require(str(a.last_edi_1.dropna().max()) == "2026-08-11", "Vintage")
    require(
        not i.duplicated(["pid", "imp"]).any()
        and not d.duplicated(["pid", "imp", "detail"]).any(),
        "Duplicate improvement",
    )
    county = e[e.cd.eq("G1")]
    bad = e[e.duplicated(["pid", "cd"], False)].pid
    z = dict(
        accepted_width=len(p),
        internal_break=meta.get("excluded_internal_breaks", 0),
        pid_repeat=int(p.pid.duplicated(False).sum()),
        distinct=p.pid.nunique(),
        entity_records=len(e),
        entity_repeat=len(bad),
        county_rows=len(county),
        county_keys=county.pid.nunique(),
        unmatched_keys=len(set(e.pid) - set(p.pid)),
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
        gis=len(a),
        invalid=int(sh.is_missing(g).sum()),
        earlier=len(b),
        invalid_earlier=int(sh.is_missing(h).sum()),
        pid_repeat_gis=[int(v.PROP_ID.duplicated(False).sum()) for v in [b, a]],
        geo_repeat_gis=[int(v.geo_id.dropna().duplicated(False).sum()) for v in [b, a]],
        disagreement=[int(v.PROP_ID.ne(v.prop_id_1).sum()) for v in [b, a]],
        gis_without_roll=int((~a.PROP_ID.isin(p.pid)).sum()),
        roll_without_gis=int((~p.pid.isin(a.PROP_ID)).sum()),
        no_situs=int((~p.zip5.str.fullmatch("[0-9]{5}")).sum()),
        missing_edit=int(a.last_edi_1.isna().sum()),
        gis_screen=[int(earlier.sum()), int(matched.sum())],
        gone=int((~b.PROP_ID.isin(a.PROP_ID)).sum()),
        added=int((~a.PROP_ID.isin(b.PROP_ID)).sum()),
    )
    p = p[
        unique(p, ["geo", "pid"])
        & p.omitted.eq("N")
        & p.pid.isin(county.pid)
        & ~p.pid.isin(bad)
        & p.ptype.eq("R")
        & p.improved.eq("A1")
        & p.land.eq("A1")
        & num(p.supp).eq(0)
        & (num(p.hs) + num(p.other)).gt(0)
    ]
    i = i[
        ~i.pid.duplicated(False)
        & i.kind.eq("R")
        & i.description.eq("RESIDENTIAL")
        & i.code.eq("A1")
        & i.omitted.eq("N")
        & num(i.value).gt(0)
    ]
    d = d[d.kind.eq("MA")]
    d = d[~d.pid.duplicated(False) & house(d)]
    t = (
        p.merge(i[["pid", "imp", "value"]], on="pid", validate="1:1")
        .merge(d[["pid", "imp", "built", "area"]], on=["pid", "imp"], validate="1:1")
        .set_index("pid")
    )
    z["roll"] = len(t)
    prior = b[earlier].reset_index().set_index("PROP_ID")
    s = a[matched & a.PROP_ID.isin(t.index) & a.PROP_ID.isin(prior.index)].copy()
    s = s[s.geo_id.eq(s.PROP_ID.map(t.geo)) & s.geo_id.eq(s.PROP_ID.map(prior.geo_id))]
    z["three_ids"] = len(s)
    s = s[
        s.yr_blt.eq(s.PROP_ID.map(num(t.built)))
        & s.yr_blt.eq(s.PROP_ID.map(prior.yr_blt))
        & s.living_are.eq(s.PROP_ID.map(prior.living_are))
    ]
    z["consistent_year_area"] = len(s)
    value = s.PROP_ID.map(num(t.hs) + num(t.other))
    august = s.Imprv_Val.eq(value)
    if cohort == "april_only":
        root = root / "secondary"
        root.mkdir(exist_ok=True)
        apr = s.PROP_ID.map(prior.Imprv_Val).eq(value)
        z["matched_april_not_august"] = int((~august & apr).sum())
        s = s[
            ~august
            & apr
            & s.living_are.eq(s.PROP_ID.map(num(t.area)))
            & value.eq(s.PROP_ID.map(num(t.value)))
        ]
    else:
        require(cohort == "brazos", "Cohort")
        s = s[august]
    z["consistent_value"] = len(s)
    s["PROPERTYZIP"] = s.PROP_ID.map(t.zip5)
    s = s[s.PROPERTYZIP.str.fullmatch("77[0-9]{3}", na=False)].copy()
    z["situs"] = len(s)
    j = s.PROP_ID.map(prior["index"]).to_numpy(int)
    s[XY] = np.rint(s[["x", "y"]] * 1e6).astype("int32")
    s = s[same_footprint(g[s.index], h[j]) & exclusive(h, s, j)].copy()
    z["stable"] = len(s)
    s["key"] = s.PROP_ID.astype(str)
    s["secondary"] = s.geo_id
    s["USEDESC"] = "A1 RES MAIN AREA"
    print(z, flush=True)
    boundaries(root, work, bounds, s, g, z, "TX", "48041", BOX, 4803)
    run(root, work, dest, "TX", "texas", cohort, "48041")


if __name__ == "__main__":
    trial(*map(Path, sys.argv[1:5]), *sys.argv[5:])
