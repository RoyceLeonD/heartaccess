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

BOX = (-95.26, 29.06, -94.34, 29.63)


def agreed(a, b):
    require(a[b.columns].equals(b), "Companion projection changed")
    return (
        unique(a, ["GEOID", "PID"])
        & a.PID.str.fullmatch("[0-9]{6}", na=False)
        & a.GEOID.str.len().eq(18)
        & a.SECURE.eq("F")
        & a.LANDUSE.eq("RL")
        & num(a.VAL26IMP).gt(0)
    )


def trial(folder, work, bounds, dest):
    root = folder / "p17"
    meta = json.loads((root / "source.json").read_text())
    p, i, d, e = [
        pd.read_parquet(root / (k + ".parquet"))
        for k in ["property", "improvement", "detail", "entity"]
    ]
    a, g = load(root, "gis")
    adv = meta["advertised"]
    counts = e.cd.value_counts()
    require(
        set(counts.index) <= set(adv)
        and counts.reindex(adv, fill_value=0).to_dict() == adv,
        "Entity totals",
    )
    companion = pd.read_parquet(root / "cross.parquet")
    require(
        len(a) == 190324
        and len(e) == 1094179
        and len(p) == 202064
        and meta["excluded_internal_breaks"] == 1,
        "Counts",
    )
    matched = agreed(a, companion)
    require(
        not i.duplicated(["pid", "imp"]).any()
        and not d.duplicated(["pid", "imp", "detail"]).any(),
        "Duplicate improvement",
    )
    county = e[e.cd.eq("GGA")]
    bad = e[e.duplicated(["pid", "cd"], False)].pid
    z = dict(
        accepted_width=len(p),
        internal_break=meta["excluded_internal_breaks"],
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
        repeated_gis_pid=int(a.PID.duplicated(False).sum()),
        repeated_geoid=int(a.GEOID.duplicated(False).sum()),
        gis_without_roll=int((~a.PID.isin(p.pid.astype(str))).sum()),
        roll_without_gis=int((~p.pid.astype(str).isin(a.PID)).sum()),
        secure=int(a.SECURE.eq("T").sum()),
        no_situs=int((~p.zip5.str.fullmatch("[0-9]{5}")).sum()),
        companion_matches=len(a),
        gis_screen=int(matched.sum()),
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
        p.merge(i[["pid", "imp"]], on="pid", validate="1:1")
        .merge(d[["pid", "imp", "built"]], on=["pid", "imp"], validate="1:1")
        .set_index("pid")
    )
    z["roll"] = len(t)
    s = a[matched & ~sh.is_missing(g)].copy()
    s["pid"] = s.PID.astype(int)
    s = s[s.GEOID.eq(s.pid.map(t.geo))]
    z["both_ids"] = len(s)
    s = s[num(s.VAL26IMP).eq(s.pid.map(num(t.hs) + num(t.other)))]
    z["equal_improvement"] = len(s)
    s["PROPERTYZIP"] = s.pid.map(t.zip5)
    s = s[s.PROPERTYZIP.str.fullmatch("77[0-9]{3}", na=False)].copy()
    s["key"] = s.GEOID
    s["secondary"] = s.PID
    s["USEDESC"] = "A1 residential MA"
    z["situs"] = len(s)
    print(z, flush=True)
    boundaries(root, work, bounds, s, g, z, "TX", "48167", BOX, 0)
    run(root, work, dest, "TX", "texas", "galveston", "48167")
    v = pd.read_parquet(root / "galveston.parquet")
    old = pd.read_parquet(folder / "p1/cache/parcel/trial-parcels.parquet")
    old = old[old.county_fips.eq("48167")]
    require(len(old) == 16537, "Earlier trial")
    _, j = sh.STRtree(g).query(
        sh.points(old.lon_e6 / 1e6, old.lat_e6 / 1e6), predicate="intersects"
    )
    by_id = v.key.isin(old.parcel_id)
    prior = (
        by_id
        | v.key.isin(a.iloc[j].GEOID)
        | pd.MultiIndex.from_frame(v[XY]).isin(pd.MultiIndex.from_frame(old[XY]))
    )
    extra = v[~prior]
    extra.to_parquet(root / "additional.parquet", index=False, compression="zstd")
    b = extra[extra.status.eq(0)]
    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    stats = dict(
        previous=len(old),
        by_id=int(by_id.sum()),
        other_overlap=int((prior & ~by_id).sum()),
        new=len(extra),
        new_pairs=len(b),
        new_near=int(b.road_gap_m.le(50).sum()),
        in_unpaired_blocks=int(b.block_id.map(base.route_status).ne("both").sum()),
        areas=b.zcta.nunique(),
    )
    (dest / "additional.json").write_text(json.dumps(stats, indent=2) + "\n")


if __name__ == "__main__":
    trial(*map(Path, sys.argv[1:]))
