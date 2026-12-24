"""Verify whole county inventories, screen building evidence, retain all routing failures."""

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
from intake06 import SPEC
from macomb03 import geography, grid, route
from scc04 import XY, matches

SETTINGS = {
    "ep": (
        "TX",
        "texas",
        "48141",
        (-106.7, 31.35, -105.90, 32.05),
        "west-south-central",
        0,
    ),
    "horry": (
        "SC",
        "south-carolina",
        "45051",
        (-79.4, 33.5, -78.5, 34.4),
        "south-atlantic",
        0,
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


def ep_keys(d, stats):
    d["key"] = d.prop_id.astype("Int64").astype("string")
    d["secondary"] = d.geo_id.astype("string").str.strip()
    dup = d.key.duplicated(False) | d.secondary.duplicated(False)
    same = d.key.eq(d.prop_id_text.astype("string")).fillna(False)
    good = (
        ~dup
        & same
        & d.key.str.fullmatch("[1-9][0-9]*", na=False)
        & d.secondary.str.fullmatch("[0-9A-Za-z]{15}", na=False)
        & d.secondary.ne("0" * 15)
    )
    d["source_zip"] = d.situs_zip.astype("string").str.strip()
    stats.update(
        duplicate_rows=int(dup.sum()),
        key_disagreement=int((~same).sum()),
        tax_years=d.owner_tax_yr.astype(str).value_counts().to_dict(),
        bad_keys=int((~good).sum()),
        no_improvement=int((~d.imprv_val.gt(0)).sum()),
    )
    return good & d.imprv_val.gt(0) & d.owner_tax_yr.astype(str).eq("2027")


def pin_keys(d, roll, zipcodes, stats):
    for source, x in zip(["lots", "roll", "zip"], [d, roll, zipcodes], strict=True):
        numeric = pd.to_numeric(x.PIN, errors="coerce")
        valid = numeric.mod(1).eq(0) & numeric.between(10**10, 10**11 - 1)
        stats[source + "_invalid_pin"] = int((~valid).sum())
        x["key"] = numeric.where(valid).astype("Int64").astype("string")
        x["secondary"] = x.TMS.astype("string").str.strip()

    def unique(x):
        return (
            ~x.key.duplicated(False)
            & ~x.secondary.duplicated(False)
            & x.key.str.fullmatch("[1-9][0-9]{10}", na=False)
            & x.secondary.str.fullmatch("[0-9]{10}", na=False)
            & x.secondary.ne("0" * 10)
        )

    good = (
        unique(d)
        & ~d.GlobalID.duplicated(False)
        & d.GlobalID.str.fullmatch(r"\{[a-fA-F0-9-]{36}\}", na=False)
    )
    confirmed = roll[unique(roll)].set_index("key").reindex(d.key).reset_index()
    same = confirmed.secondary.eq(d.secondary).fillna(False) & confirmed.PARCELTYPE.eq(
        d.PARCELTYPE
    )
    stats.update(
        bad_or_repeated=int((~good).sum()),
        duplicate_pins=int(d.key.duplicated(False).sum()),
        repeated_globalid=int(d.GlobalID.duplicated(False).sum()),
        lot_only=int((~d.key.isin(roll.key)).sum()),
        roll_only=int((~roll.key.isin(d.key)).sum()),
        bad_join=int((~same).sum()),
        missing_effective_date=int(d.EffectiveDate.isna().sum()),
    )
    zipcodes["postal"] = zipcodes.ZIPCODE.astype("Int64").astype("string")
    zs = zipcodes.groupby(["key", "secondary"]).postal.agg(
        ["size", "count", "nunique", "first"]
    )
    allowed = zs[zs["size"].eq(zs["count"]) & zs["nunique"].eq(1)]
    d["source_zip"] = (
        allowed["first"]
        .reindex(pd.MultiIndex.from_frame(d[["key", "secondary"]]))
        .to_numpy()
    )
    improved = confirmed.MarketImprv.gt(0)
    stats.update(
        unique_postal_records=len(allowed),
        postal_failures=int(d.source_zip.isna().sum()),
        positive_improvements=int(improved.sum()),
    )
    return good & same & improved & d.source_zip.notna()


def run(root, work, bounds, dest, name):
    state, slug, fips, box, region, expected = SETTINGS[name]
    verify_network(work, slug)
    d, g, meta = load(root, name, True)
    stats = {"layer": meta}
    if name == "ep":
        ok = ep_keys(d, stats)
    else:
        roll, _, stats["roll"] = load(root, "roll", False)
        zipcodes, _, stats["addresses"] = load(root, "zip", False)
        ok = pin_keys(d, roll, zipcodes, stats)
    ok = ok.fillna(False).to_numpy(dtype=bool)
    stats["confirmed_keys"] = int(ok.sum())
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
        cand["zip_agreement"] &= (
            cand.zcta.eq(cand.source_zip).fillna(False) & cand.source_zip.notna()
        )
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
