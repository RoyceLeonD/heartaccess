"""Verify paired parcel sources, screen building evidence, retain all routing failures."""

import gzip
import hashlib
import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, require, verify_network
from intake05 import SPEC
from macomb03 import geography, grid, route
from scc04 import XY, matches

SETTINGS = {
    "tcad": (
        "travis",
        "TX",
        "texas",
        "48453",
        (-98.3, 30, -97.3, 30.7),
        "west-south-central",
        48,
    ),
    "dk25": (
        "dk",
        "GA",
        "georgia",
        "13089",
        (-84.4, 33.6, -84, 34.05),
        "south-atlantic",
        1,
    ),
}


def load(folder, name, geometry):
    p = folder / name
    m = json.loads((p / "complete.json").read_text())
    require(
        m == json.loads((p / "source.json").read_text())
        and tuple(m[k] for k in ("url", "item", "count", "revision", "fields"))
        == SPEC[name],
        "Incomplete",
    )
    fields = m["fields"].split(",")
    rows = []
    shapes = []
    for path in sorted(p.glob("*.json.gz")):
        data = json.loads(gzip.decompress(path.read_bytes()))
        fs = data["features"]
        require(
            not data.get("exceededTransferLimit")
            and all(set(f["properties"]) == set(fields) for f in fs),
            "Page",
        )
        rows.append(pd.DataFrame([f["properties"] for f in fs]))
        if geometry:
            shapes.append(
                sh.from_geojson(
                    [
                        json.dumps(f["geometry"]) if f.get("geometry") else None
                        for f in fs
                    ],
                    on_invalid="ignore",
                )
            )
    d = pd.concat(rows, ignore_index=True)
    ids = np.sort(d[fields[0]].to_numpy(dtype="<i8"))
    require(
        len(d) == d[fields[0]].nunique() == m["count"]
        and hashlib.sha256(ids.tobytes()).hexdigest() == m["id_sha256"],
        "ID mismatch",
    )
    m["pages"] = len(rows)
    return d, np.concatenate(shapes) if geometry else None, m


def clean(v):
    return v.astype("string").str.replace(r"[\s-]", "", regex=True)


def reconcile(name, d, b, stats):
    tx = name == "tcad"
    d["key"] = clean(d.PROP_ID if tx else d.ParcelID)
    b["key"] = clean(b.PROP_ID if tx else b.PARCELID)
    d["secondary"] = clean(d.PID_10) if tx else d.key
    good = d.key.str.fullmatch(
        "[1-9][0-9]*" if tx else "[0-9]{10}", na=False
    ) & ~d.key.str.fullmatch("0+", na=False)
    for field in ["key", "secondary"]:
        good &= ~d[field].duplicated(False)
    b_ok = ~b.key.duplicated(False) & b.key.notna()
    if tx:
        b["other"] = clean(b.geo_id)
        b_ok &= ~b.other.duplicated(False)
        good &= d.secondary.str.fullmatch("[0-9]{10}", na=False) & d.secondary.ne(
            "0000000000"
        )
    stats.update(
        primary_duplicate_rows=int(d.key.duplicated(False).sum()),
        secondary_duplicate_rows=int(b.key.duplicated(False).sum()),
        bad_or_repeated=int((~good).sum()),
        primary_only=int((~d.key.isin(b.key)).sum()),
        other_only=int((~b.key.isin(d.key)).sum()),
    )
    ref = b[b_ok].set_index("key").reindex(d.key).reset_index()
    good &= ref.key.isin(b[b_ok].key)
    stats["unique_crosswalk"] = int(good.sum())
    if tx:
        good &= d.secondary.eq(ref.other).fillna(False)
    else:
        good &= (
            d.PROPERTY_CLASS.eq("R3")
            & ref.CLASSDSCRP.eq("R3")
            & d.TAXYR.astype(str).eq("2025")
            & d.BLDG_VALUE.gt(0)
            & d.STATUS.astype(str).eq("7")
            & ref.STATUS.astype(str).eq("7")
        )
        d["source_zip"] = ref.ZIP.astype("string")
    stats["screen_keys"] = int(good.sum())
    return good.fillna(False).to_numpy(dtype=bool)


def run(root, work, bounds, dest, name):
    second, state, slug, fips, box, region, expected = SETTINGS[name]
    verify_network(work, slug)
    d, g, meta = load(root, name, True)
    b, _, other = load(root, second, False)
    stats = {"layer": meta, "comparison": other}
    ok = reconcile(name, d, b, stats)
    print(stats, flush=True)
    require(ok.any(), "No confirmed IDs")
    with np.load(work / f"nat/building/{slug}.npz") as a:
        keep = (
            (a["x"] > box[0])
            & (a["x"] < box[2])
            & (a["y"] > box[1])
            & (a["y"] < box[3])
            & (a["kind"] != "dormitory")
        )
        ways = pd.DataFrame(
            {
                k: a[v][keep]
                for k, v in [("x", "x"), ("y", "y"), ("way", "ids"), ("tag", "kind")]
            }
        )
    ways[XY] = np.rint(ways[["x", "y"]] * 1e6).astype("int32")
    cand = geography(
        matches(d, g, ways, stats, lambda *_: ok),
        g,
        work,
        bounds,
        stats,
        state,
        fips,
        box,
    )
    base = pd.read_parquet(work / f"block/results/{state}.parquet").set_index(
        "block_id"
    )
    local = base[base.index.str.startswith(fips)]
    stats.update(
        units=int(local.housing_units.sum()),
        paired_units=int(local[local.route_status.eq("both")].housing_units.sum()),
    )
    cand["zip_agreement"] = cand.zcta.eq(cand.block_id.map(base.zcta))
    if "source_zip" in cand:
        cand["zip_agreement"] &= cand.zcta.eq(cand.source_zip).fillna(False)
    stats["zip_disagreement"] = int((~cand.zip_agreement).sum())
    cand.to_parquet(root / (name + "_screen.parquet"), compression="zstd")
    s = cand[
        cand.county_ok & cand.zip_ok & cand.block_ok & cand.zip_agreement
    ].reset_index(drop=True)
    path = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3, "memory_limit": "900MB"}) as c:
        p = str(path / f"state={state}/source=*/*.parquet")
        old = c.execute(
            "select parcel_id,longitude::double x,latitude::double y from read_parquet(?) where county_fips=?",
            [p, fips],
        ).df()
        require(len(old) == expected, "County baseline")
        _, j = sh.STRtree(g).query(sh.points(old.x, old.y), predicate="intersects")
        common = (
            s.key.isin(d.iloc[j].key)
            | s.key.isin(clean(old.parcel_id))
            | s.secondary.isin(clean(old.parcel_id))
        )
        stats["prior_key_or_lot"] = int(common.sum())
        s = s[~common].copy()
        c.register("pending", s[XY])
        dup = c.execute(
            "select distinct lon_e6,lat_e6 from pending join read_parquet(?) on round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6",
            [p],
        ).df()
        seen = set(
            c.execute(
                "select distinct zcta from read_parquet(?)",
                [str(path / "state=*/source=*/*.parquet")],
            )
            .df()
            .zcta
        )
    stats["published_collisions"] = len(dup)
    s = s[
        ~pd.MultiIndex.from_frame(s[XY]).isin(pd.MultiIndex.from_frame(dup))
    ].reset_index(drop=True)
    require(
        len(s) > 0
        and s.key.is_unique
        and s.secondary.is_unique
        and s.way.is_unique
        and not s.duplicated(XY).any(),
        "Duplicate",
    )
    s = route(work, root, s, stats, state)
    s.to_parquet(root / (name + ".parquet"), compression="zstd", index=False)
    stats.update(
        records=len(s),
        status=s.status.value_counts().to_dict(),
        zctas=s.zcta.nunique(),
        new_national=len(set(s.zcta) - seen),
        new_with_pairs=len(set(s[s.status == 0].zcta) - seen),
        gap_p50_p95_m=s.road_gap_m.quantile([0.5, 0.95]).tolist(),
        tags=s.tag.value_counts().to_dict(),
    )
    grid(s, dest, stats, state, region, name + "_grid.csv")
    (dest / (name + ".json")).write_text(json.dumps(stats, indent=2) + "\n")
    print(stats)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5])
