"""Chatham residential lot candidates from two assessor digests and full county footprints."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import county06
import duckdb
import geopandas as gp
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, require, verify_network
from foot06 import compare, intersect
from intake07 import SOURCE
from macomb03 import XY, geography, grid, route
from persistence06 import valid
from will05 import overlap

BOX = (-81.55, 31.65, -80.7, 32.35)


def key(v):
    return (
        v.astype("string").str.strip().str.upper().str.replace(r"[-\s]", "", regex=True)
    )


def screen(d, year, r):
    d["key"] = key(d.PIN)
    well = d.PIN.str.strip().str.fullmatch(r"[0-9]{5}[ A-Z][0-9]{5}[A-Z]?", na=False)
    dup = d.key.duplicated(False)
    values = d.FMV_Building.gt(0)
    age = d.YearBuilt.between(1700, year) & d.YearBuilt.mod(1).eq(0)
    d["source_zip"] = d.PropAddress_Zip.astype("string").str.strip()
    good = (
        well
        & ~dup
        & d.Property_Use.eq("R3")
        & values
        & age
        & d.source_zip.str.fullmatch(r"[0-9]{5}", na=False)
    )
    r.update(
        malformed=int((~well).sum()),
        repeated_rows=int(dup.sum()),
        residential_lots=int(d.Property_Use.eq("R3").sum()),
        positive_building=int(values.sum()),
        built_year_ok=int(age.sum()),
        eligible=int(good.sum()),
    )
    return good.fillna(False).to_numpy(bool)


def link(d, lots, b, foot, year, stats):
    ok = screen(d, year, stats)
    sel = (
        b.status.isin(["existing", "new", "changed"])
        & b.outline_id.gt(0)
        & ~b.outline_id.duplicated(False)
        & ~b.key.duplicated(False)
    )
    i, j, xy = intersect(lots, foot, sel.to_numpy(), stats)
    right = b.iloc[i]
    left = d.iloc[j]
    same = right.key.to_numpy() == left.key.to_numpy()
    stats["pin_conflict"] = int((~same).sum())
    keep = ok[j] & same
    s = d.iloc[j[keep]].copy()
    s["outline_id"] = b.outline_id.to_numpy()[i[keep]]
    s[XY] = xy[keep]
    s["row"] = s.index
    stats["linked"] = len(s)
    return s.set_index("key")


def audit(v, work, root, stats, dest, name):
    require(
        v.key.is_unique
        and v.outline_id.is_unique
        and not v.duplicated(XY).any()
        and v.source_zip.eq(v.zcta).all()
        and v.source_zip.notna().all(),
        "Identity",
    )
    p = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3}) as c:
        state = str(p / "state=GA/source=*/*.parquet")
        require(
            c.execute(
                "select count(*) from read_parquet(?) where county_fips='13051'",
                [state],
            ).fetchall()[0][0]
            == 0,
            "Baseline changed",
        )
        c.register("trial", v[XY])
        require(
            c.execute(
                "select count(*) from trial join read_parquet(?) on round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6",
                [state],
            ).fetchall()[0][0]
            == 0,
            "Published collision",
        )
        seen = set(
            c.execute(
                "select distinct zcta from read_parquet(?)",
                [str(p / "state=*/source=*/*.parquet")],
            )
            .df()
            .zcta
        )
    out = route(work, root, v, stats, "GA")
    out.to_parquet(root / f"{name}.parquet", index=False, compression="zstd")
    paired = out[out.status.eq(0)]
    stats.update(
        records=len(out),
        status=out.status.value_counts().to_dict(),
        paired=len(paired),
        zctas=out.zcta.nunique(),
        new=len(set(paired.zcta) - seen),
        new_pairs=int((~paired.zcta.isin(seen)).sum()),
        gap=out.road_gap_m.quantile([0.5, 0.95]).tolist(),
        blocks=out.block_id.nunique(),
    )
    grid(out, dest, stats, "GA", "south-atlantic", name + "_grid.csv")
    return out


def run(root, work, bounds, dest):
    verify_network(work, "georgia")
    with patch.dict(county06.SPEC, SOURCE):
        b, f, meta = county06.load(root, "structures", True)
        d, x, latest = county06.load(root, "chatham", True)
        a, y, old = county06.load(root, "cha24", True)
    b["key"] = key(b.PIN).fillna("")
    r = {
        "structures": meta,
        "2025": latest,
        "2024": old,
        "status_counts": b.status.value_counts(dropna=False).to_dict(),
        "repeated_outline": int(b.outline_id.duplicated(False).sum()),
        "repeated_footprint_pin": int(b.key.duplicated(False).sum()),
    }
    t = link(d, x, b, f, 2025, latest)
    u = link(a, y, b, f, 2024, old)
    r.update(
        only_2025=int((~d.key.isin(a.key)).sum()),
        only_2024=int((~a.key.isin(d.key)).sum()),
    )
    print(r, flush=True)
    z = t.join(u, how="inner", rsuffix="_old", validate="one_to_one")
    r["common"] = len(z)
    keep = np.ones(len(z), dtype=bool)
    for k in ["source_zip", "YearBuilt", "outline_id", "Land_Use_1", *XY]:
        eq = z[k].eq(z[k + "_old"]).fillna(False) & z[k].notna()
        keep &= eq.to_numpy(bool)
        r[k + "_mismatch"] = int((~eq).sum())
    p = z[keep].reset_index()
    left = x[p.row]
    right = y[p.row_old]

    def project(g):
        return gp.GeoSeries(g, crs=4326).to_crs(26917).to_numpy()

    l, h = project(left), project(right)
    require(valid(l).all() and valid(h).all(), "Projection")
    p["iou"] = overlap(l, h)
    r.update(
        median_iou=round(float(p.iou.median()), 7),
        below_threshold=int(p.iou.lt(0.999).sum()),
    )
    union = sh.union(left, right)
    mask = (
        valid(union)
        & p.iou.ge(0.999).to_numpy()
        & ~p.duplicated(XY, keep=False).to_numpy()
    )
    p = p[mask].reset_index(drop=True)
    union = union[mask]
    r["before_geography"] = len(p)
    p = geography(p, union, work, bounds, r, "GA", "13051", BOX)
    base = pd.read_parquet(work / "block/results/GA.parquet").set_index("block_id")
    county = base[base.index.str.startswith("13051")]
    r.update(
        units=int(county.housing_units.sum()),
        paired_units=int(
            county.loc[county.route_status.eq("both"), "housing_units"].sum()
        ),
    )
    p["agree"] = p.source_zip.eq(p.zcta) & p.zcta.eq(p.block_id.map(base.zcta))
    r["zip_disagreement"] = int((~p.agree).sum())
    p.to_parquet(root / "screen.parquet", compression="zstd")
    v = p[p.county_ok & p.block_ok & p.zip_ok & p.agree].copy()
    ix = v.index.to_numpy()
    v = v.reset_index(drop=True)
    out = audit(v, work, root, r, dest, "digest")
    # Separate stricter subset with an independent explicitly residential way inside the same footprint.
    with np.load(work / "nat/building/georgia.npz") as g:
        ok = (
            (g["x"] > BOX[0])
            & (g["x"] < BOX[2])
            & (g["y"] > BOX[1])
            & (g["y"] < BOX[3])
            & (g["kind"] != "dormitory")
        )
        ways = pd.DataFrame(
            {
                k: g[q][ok]
                for k, q in [("x", "x"), ("y", "y"), ("way", "ids"), ("tag", "kind")]
            }
        )
    ways[XY] = np.rint(ways[["x", "y"]] * 1e6).astype("int32")
    pt = sh.points(ways[XY].to_numpy() / 1e6)
    pos = pd.Series(b.index, index=b.outline_id)
    idx = pos[~pos.index.duplicated(False)].loc[v.outline_id].to_numpy()
    i, j = sh.STRtree(f).query(pt, predicate="intersects")
    sel = (
        (np.bincount(i)[i] == 1)
        & sh.contains(f[j], pt[i])
        & sh.contains_xy(f[j], ways.x.to_numpy()[i], ways.y.to_numpy()[i])
        & np.isin(j, idx)
    )
    w = ways.iloc[i[sel]].copy()
    w["outline_id"] = b.outline_id.to_numpy()[j[sel]]
    w = w[
        ~w.outline_id.duplicated(False)
        & ~w.way.duplicated(False)
        & ~w.duplicated(XY, keep=False)
    ]
    sub = {"before_geography": len(w)}
    temp = (
        v[["key", "outline_id", "source_zip", "block_id"]]
        .rename(columns={"block_id": "old_block"})
        .merge(w, on="outline_id", validate="one_to_one")
    )
    geo = geography(
        temp,
        union[ix[v.set_index("key").index.get_indexer(temp.key)]],
        work,
        bounds,
        sub,
        "GA",
        "13051",
        BOX,
    )
    s = geo[
        geo.block_ok
        & geo.county_ok
        & geo.zip_ok
        & geo.zcta.eq(geo.source_zip)
        & geo.block_id.eq(geo.old_block)
    ].reset_index(drop=True)
    match = audit(s, work, root, sub, dest, "corroborated")
    sub["comparison"] = compare(out, match)
    sub["tags"] = match.tag.value_counts().to_dict()
    r["corroborated"] = sub
    (dest / "chatham.json").write_text(json.dumps(r, indent=2, allow_nan=False) + "\n")
    print(r, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
