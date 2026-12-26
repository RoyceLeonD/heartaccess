"""Require simultaneous property and geometry evidence across unmatched tax vintages."""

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

BOX = (-97.91, 25.80, -97.10, 26.45)


def trial(folder, work, bounds, dest):
    root = folder / "p16"
    meta = json.loads((root / "source.json").read_text())
    p, i, d, e = [
        pd.read_parquet(root / (k + ".parquet"))
        for k in ["property", "improvement", "detail", "entity"]
    ]
    a, g = load(root, "parcels_public")
    adv = meta["advertised"]
    counts = e.cd.value_counts()
    require(
        set(counts.index) <= set(adv)
        and counts.reindex(adv, fill_value=0).to_dict() == adv,
        "Entity totals",
    )
    require(
        len(a) == 187904
        and a.parcelsDt.eq("2026-11-20").all()
        and a.exportDt.eq("2026-11-22").all(),
        "Snapshot",
    )
    require(
        not i.duplicated(["pid", "imp"]).any()
        and not d.duplicated(["pid", "imp", "detail"]).any(),
        "Duplicate improvement",
    )
    county = e[e.cd.eq("GCC")]
    bad = e[e.duplicated(["pid", "cd"], False)].pid
    z = dict(
        accepted_width=len(p),
        bad_width=len(meta["nonstandard_widths"]),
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
        years=a.pYear.value_counts().to_dict(),
        no_situs=int(a.sitZip.isna().sum()),
        no_polygon=int((~p.pid.isin(a.PROP_ID)).sum()),
        no_roll=int((~a.PROP_ID.isin(p.pid)).sum()),
        geo_disagree=int((~a.GEO_ID.eq(a.geoID)).sum()),
        repeated_pid=int(a.PROP_ID.duplicated(False).sum()),
    )
    p = p[
        unique(p, ["geo", "pid"])
        & p.pid.isin(county.pid)
        & ~p.pid.isin(bad)
        & p.ptype.eq("R")
        & p.improved.eq("A")
        & p.land.eq("A")
        & num(p.supp).eq(0)
        & (num(p.hs) + num(p.other)).gt(0)
    ]
    i = i[
        ~i.pid.duplicated(False)
        & i.kind.eq("R")
        & i.description.eq("Residential")
        & i.code.eq("A")
        & i.omitted.eq("N")
        & num(i.value).gt(0)
    ]
    d = d[d.kind.eq("MA")]
    d = d[~d.pid.duplicated(False) & house(d)]
    t = (
        p.merge(i[["pid", "imp"]], on="pid", validate="1:1")
        .merge(d[["pid", "imp", "built"]], on=["pid", "imp"], validate="1:1")
        .set_index("pid")
    )
    z["roll"] = len(t)
    s = a[
        unique(a, ["GEO_ID", "PROP_ID", "geoID", "pID"])
        & a.GEO_ID.eq(a.geoID)
        & a.PROP_ID.eq(a.pID)
        & a.PROP_ID.isin(t.index)
        & a.pRollCorr.eq(0)
        & a.pYear.isin([2026, 2027])
        & a.propType.eq("R")
        & a.stateCd.eq("A")
        & a.lvgArea.gt(0)
        & (a.impHS + a.impNHS).gt(0)
        & ~sh.is_missing(g)
    ].copy()
    s = s[s.GEO_ID.eq(s.PROP_ID.map(t.geo))]
    z["dual"] = len(s)
    s = s[s.yrBuilt.eq(num(s.PROP_ID.map(t.built)))]
    z["year_match"] = len(s)
    s = s[
        s.sitZip.str.fullmatch("78[0-9]{3}", na=False)
        & s.sitZip.eq(s.PROP_ID.map(t.zip5))
    ].copy()
    z["double_zip"] = len(s)
    s["key"] = s.PROP_ID.astype(str)
    s["secondary"] = s.GEO_ID
    s["PROPERTYZIP"] = s.sitZip
    s["USEDESC"] = "A Residential MA"
    print(z, flush=True)
    boundaries(root, work, bounds, s, g, z, "TX", "48061", BOX, 0)
    run(root, work, dest, "TX", "texas", "cameron", "48061")
    v = pd.read_parquet(root / "cameron.parquet")
    old = pd.read_parquet(folder / "p1/cache/parcel/trial-parcels.parquet")
    old = old[old.county_fips.eq("48061")]
    require(len(old) == 107631, "Earlier trial")
    hits = v.key.isin(old.parcel_id)
    _, j = sh.STRtree(g).query(
        sh.points(old.lon_e6 / 1e6, old.lat_e6 / 1e6), predicate="intersects"
    )
    prior = (
        hits
        | v.PROP_ID.isin(a.iloc[j].PROP_ID)
        | pd.MultiIndex.from_frame(v[XY]).isin(pd.MultiIndex.from_frame(old[XY]))
    )
    z = dict(
        shared_ids=int(hits.sum()),
        overlap=int(prior.sum()),
        new=int((~prior).sum()),
        new_pairs=int((~prior & v.status.eq(0)).sum()),
        working_year=v.pYear.value_counts().to_dict(),
    )
    v[~prior].to_parquet(root / "cameron_new.parquet", compression="zstd", index=False)
    (dest / "earlier.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    trial(*map(Path, sys.argv[1:]))
