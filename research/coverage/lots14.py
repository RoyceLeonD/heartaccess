"""Tarrant county strict join. Existing released building locations are controls only."""

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, require, verify_network
from county11 import load
from macomb03 import XY, geography
from orleans08 import exclusive
from screen10 import unique

BOX = (-97.58, 32.52, -97.00, 33.02)
FIPS = "48439"


def concordance(a):
    # Exact GIS_Link remains the join key. Never join on a stripped key.
    token = a.GIS_Link.str.replace("-", "", regex=False)
    return (
        a.GIS_Link.str.fullmatch("[0-9A-Z]+-[0-9A-Z]+-[0-9A-Z]+")
        & token.eq(a.PIDN.str.replace("-", "", regex=False))
        & ~token.duplicated(False)
    )


def residential(a, dual=False):
    good = concordance(a) if dual else a.GIS_Link.str.fullmatch("[0-9]+-[0-9]+-[0-9]+")
    return (
        a.Property_Class.eq("A")
        & a.State_Use_Code.eq("A")
        & a.RP.eq("R")
        & a.Appraisal_Year.eq("2026")
        & a.County.eq("300042")
        & a.Account_Num.str.fullmatch("[1-9][0-9]*")
        & a.PIDN.ne("")
        & good
        & pd.to_numeric(a.Living_Area, errors="coerce").gt(0)
        & pd.to_numeric(a.Improvement_Value, errors="coerce").gt(0)
        & pd.to_numeric(a.Year_Built, errors="coerce").between(1700, 2026)
    )


def screen(root, work, bounds):
    verify_network(work, "texas")
    dual = root.name == "dual"
    z = json.loads((root / "source.json").read_text())
    with duckdb.connect(config={"threads": 3}) as c:
        c.execute(
            "create view f as select * from read_parquet('"
            + str(root / "full.parquet")
            + "')"
        )
        c.execute(
            "create view r as select * from read_parquet('"
            + str(root / "res.parquet")
            + "')"
        )
        require(
            c.execute("select count(*) from f").fetchone()[0] == 2295426
            and c.execute("select count(*) from r").fetchone()[0] == 670591
            and c.execute("select count(*) from f where RP='R'").fetchone()[0] == 670591
            and c.execute(
                "select count(*) from (select * from f where RP='R' except all select * from r)"
            ).fetchone()[0]
            == 0,
            "Unmatched roll",
        )
        a = c.execute(
            """select r.*,f.cnt from r join (select GIS_Link,count(*) cnt from f group by 1) f using (GIS_Link)"""
        ).df()
        p = ROOT / "build/research" / SNAPSHOT / "parcels/state=TX"
        prior = c.execute(
            "select parcel_id,longitude::double x,latitude::double y,zcta from read_parquet(?) where county_fips='48439'",
            [str(p / "source=*/*.parquet")],
        ).df()
        require(len(prior) == 439065, "Release")
    z.update(
        dual=dual,
        duplicate_accounts=int(a.Account_Num.duplicated(False).sum()),
        duplicate_pidn=int(a.PIDN.duplicated(False).sum()),
        duplicate_links=int(a.cnt.gt(1).sum()),
        residential=int(residential(a, dual).sum()),
    )
    a = a[
        residential(a, dual)
        & a.cnt.eq(1)
        & unique(a, ["PIDN", "Account_Num", "GIS_Link"])
    ].set_index("GIS_Link")
    d, g = load(root, "parcels")
    z.update(
        invalid=int(sh.is_missing(g).sum()),
        missing_pin=int(d.TAXPIN.isna().sum()),
        repeated_pin=int(d.TAXPIN.duplicated(False).sum()),
        no_polygon=int((~a.index.isin(d.TAXPIN)).sum()),
        strict_roll=len(a),
    )
    d = d[
        ~sh.is_missing(g)
        & d.TAXPIN.isin(a.index)
        & ~d.TAXPIN.duplicated(False)
        & d.PARCELTYPE.eq(1)
    ].copy()
    d["key"] = d.TAXPIN
    d["secondary"] = d.key.map(a.Account_Num)
    d["USEDESC"] = "Residential A improved"
    d[XY] = np.rint(d[["x", "y"]] * 1e6).astype("int32")
    d = d[~d.duplicated(XY, keep=False)]
    z["unique"] = len(d)
    print(z, flush=True)
    d = d[exclusive(g, d, d.index)].copy()
    z["exclusive"] = len(d)
    i, j = sh.STRtree(g).query(sh.points(prior.x, prior.y), predicate="intersects")
    old = d.key.isin(prior.parcel_id) | d.index.isin(j)
    d["prior"] = old
    ok = (np.bincount(i)[i] == 1) & (np.bincount(j)[j] == 1)
    q = prior.iloc[i[ok]].copy()
    q.index = j[ok]
    q = q[q.index.isin(d.index)]
    q = q[q.parcel_id.eq(d.loc[q.index, "key"]) & ~q.parcel_id.duplicated(False)]
    q[XY] = np.rint(q[["x", "y"]] * 1e6).astype("int32")
    q = q[~q.duplicated(XY, keep=False)]
    q = q[exclusive(g, q, q.index)]
    z.update(old=int(old.sum()), controls=len(q))
    q.to_parquet(root / "controls_xy.parquet", compression="zstd")
    d = d[~old | d.index.isin(q.index)].copy()
    with duckdb.connect(config={"threads": 3}) as c:
        c.register("d", d[XY])
        dup = c.execute(
            "select distinct lon_e6,lat_e6 from d join read_parquet(?) on round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6",
            [str(p / "source=*/*.parquet")],
        ).df()
    keep = ~pd.MultiIndex.from_frame(d[XY]).isin(pd.MultiIndex.from_frame(dup))
    z["prior_coordinate"] = int((~keep & ~d.prior).sum())
    print(z, flush=True)
    s = geography(d[keep | d.prior].copy(), g, work, bounds, z, "TX", FIPS, BOX)
    b = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    t = b[b.index.str.startswith(FIPS)]
    z.update(
        units=int(t.housing_units.sum()),
        paired_units=int(t[t.route_status.eq("both")].housing_units.sum()),
    )
    s["pass_screen"] = (
        s.county_ok & s.zip_ok & s.block_ok & s.zcta.eq(s.block_id.map(b.zcta))
    )
    z.update(
        new=int((s.pass_screen & ~s.prior).sum()),
        old_valid=int((s.pass_screen & s.prior).sum()),
    )
    s.to_parquet(root / "all.parquet", compression="zstd")
    (root / "screen.json").write_text(json.dumps(z, indent=2) + "\n")
    print(z, flush=True)


if __name__ == "__main__":
    screen(*map(Path, sys.argv[1:]))
