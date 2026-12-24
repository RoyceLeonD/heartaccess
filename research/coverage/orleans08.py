"""Three municipal inventories. Private experimental building origins, no occupancy claim."""

import gzip
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch

import county06
import duckdb
import monthly08
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, require, verify_network
from intake08 import SOURCES
from macomb03 import XY, geography, grid, route
from pyproj import Transformer
from scc04 import matches
from will05 import overlap

BOX = (-90.25, 29.78, -89.45, 30.25)


def third(root):
    p = root / "monthly"
    m = json.loads((p / "complete.json").read_text())
    frames = []
    gs = []
    for f in sorted(p.glob("*.gz")):
        data = json.load(gzip.open(f))
        monthly08.validate(data, sorted(int(a["objectid"]) for a in data))
        gs.append(
            sh.from_geojson(
                [
                    json.dumps(a.pop("the_geom")) if a.get("the_geom") else None
                    for a in data
                ],
                on_invalid="ignore",
            )
        )
        frames.append(pd.DataFrame(data))
    d = pd.concat(frames, ignore_index=True)
    ids = d.objectid.astype(int).tolist()
    require(
        len(d) == len(set(ids)) == monthly08.TOTAL
        and ids == sorted(ids)
        and m
        == dict(
            url=monthly08.URL,
            total=len(ids),
            rowsUpdatedAt=monthly08.STAMP,
            id_sha256=hashlib.sha256(json.dumps(ids).encode()).hexdigest(),
        ),
        "Crosswalk revision",
    )
    m["pages"] = len(frames)
    return d, np.concatenate(gs), m


def unique(s, pat):
    return (s.str.fullmatch(pat, na=False) & ~s.duplicated(False)).to_numpy(dtype=bool)


def exclusive(g, c, j):
    tree = sh.STRtree(g)
    good = np.ones(len(c), dtype=bool)
    for pts in [sh.points(c.lon_e6 / 1e6, c.lat_e6 / 1e6), sh.points(c.x, c.y)]:
        ix, _ = tree.query(pts, predicate="intersects")
        good &= (np.bincount(ix, minlength=len(c)) == 1) & sh.contains(g[j], pts)
    return good


def screen(root, work, bounds, stats):
    with patch.dict(county06.SPEC, SOURCES):
        a, x, stats["assess"] = county06.load(root, "assess", True)
        b, y, stats["prop"] = county06.load(root, "prop", True)
    c, z, stats["monthly"] = third(root)
    a["key"] = a.GEOPIN.astype(str)
    b["key"] = b.PARCELID
    c["key"] = c.geopin
    for n, d, g in [("assess", a, x), ("prop", b, y), ("monthly", c, z)]:
        valid = sh.is_valid(g) & (sh.area(g) > 0) & np.isin(sh.get_type_id(g), [3, 6])
        g[~valid] = None
        d["ok"] = valid & unique(d.key, "[1-9][0-9]{7}")
        stats[n].update(
            invalid=int((~valid).sum()),
            repeat_rows=int(d.key.duplicated(False).sum()),
            unique_keys=d.key.nunique(),
            not_in_assessor=int((~d.key.isin(a.key)).sum()),
            assessor_without=int((~a.key.isin(d.key)).sum()),
        )
    stats.update(
        null_use=int(b.USECD.isna().sum()),
        tax_id_bad=int((~unique(b.TAXBILLID, "(?!0{9})[0-9A-Z]{9}")).sum()),
        property_parid_repeat=int(b.PARID.duplicated(False).sum()),
        monthly_parid_repeat=int(c.parid.duplicated(False).sum()),
    )
    b["bj"] = b.index
    c["cj"] = c.index
    b = b[
        b.ok & unique(b.TAXBILLID, "(?!0{9})[0-9A-Z]{9}") & unique(b.PARID, r".*\S.*")
    ]
    c = c[c.ok & unique(c.parid, r".*\S.*")]
    a = a.join(b.set_index("key")[["bj", "TAXBILLID", "PARID"]], on="key").join(
        c.set_index("key")[["cj", "parid"]], on="key"
    )
    a["secondary"] = a.TAXBILLID
    ok = a.ok & a.PARID.eq(a.parid) & a.bj.notna() & a.cj.notna()
    i = a.index[ok].to_numpy()
    j = a.loc[i, "bj"].astype(int).to_numpy()
    k = a.loc[i, "cj"].astype(int).to_numpy()
    stats["keys_confirmed"] = len(i)
    print(stats, flush=True)
    t = Transformer.from_crs(4326, 26915, always_xy=True)
    X, Y, Z = [
        sh.transform(g, t.transform, interleaved=False) for g in [x[i], y[j], z[k]]
    ]
    a.loc[i, "iou"] = np.minimum.reduce([overlap(X, Y), overlap(X, Z), overlap(Y, Z)])
    for label, u, v in [("ab", X, Y), ("bc", Y, Z), ("ac", X, Z)]:
        xy = sh.get_coordinates(sh.centroid(v)) - sh.get_coordinates(sh.centroid(u))
        stats[label] = dict(
            median_offset_m=np.median(xy, axis=0).tolist(),
            iou_quantiles=np.quantile(overlap(u, v), [0.05, 0.5, 0.95]).tolist(),
        )
    a.loc[i, "max_edge_m"] = np.maximum.reduce(
        [sh.hausdorff_distance(u, v) for u, v in [(X, Y), (Y, Z), (X, Z)]]
    )
    stats["minimum_pair_iou"] = {
        str(v): int(a.iou.ge(v).sum()) for v in [0.90, 0.95, 0.99, 0.999]
    }
    with np.load(work / "nat/building/louisiana.npz") as npz:
        keep = (
            (npz["x"] > BOX[0])
            & (npz["x"] < BOX[2])
            & (npz["y"] > BOX[1])
            & (npz["y"] < BOX[3])
            & (npz["kind"] != "dormitory")
        )
        ways = pd.DataFrame(
            {
                n: npz[key][keep]
                for n, key in [("x", "x"), ("y", "y"), ("way", "ids"), ("tag", "kind")]
            }
        )
    ways[XY] = np.rint(ways[["x", "y"]] * 1e6).astype("int32")
    print(stats["minimum_pair_iou"], ways.tag.value_counts(), flush=True)
    d = matches(
        a, x, ways, stats, lambda *_: (a.iou.ge(0.90) & a.max_edge_m.le(1.5)).to_numpy()
    )
    j = d.bj.astype(int).to_numpy()
    k = d.cj.astype(int).to_numpy()
    keep = exclusive(x, d, d.index) & exclusive(y, d, j) & exclusive(z, d, k)
    points = sh.transform(
        sh.points(d.lon_e6 / 1e6, d.lat_e6 / 1e6), t.transform, interleaved=False
    )
    d["clearance_m"] = np.minimum.reduce(
        [
            sh.distance(
                points, sh.boundary(sh.transform(g, t.transform, interleaved=False))
            )
            for g in [x[d.index], y[j], z[k]]
        ]
    )
    stats["cross_registry_ambiguous"] = int((~keep).sum())
    unions = sh.union_all(np.stack([x[d.index[keep]], y[j[keep]], z[k[keep]]]), axis=0)
    require(sh.is_valid(unions).all(), "Union")
    d = geography(
        d[keep].reset_index(drop=True), unions, work, bounds, stats, "LA", "22071", BOX
    )
    base = pd.read_parquet(work / "block/results/LA.parquet").set_index("block_id")
    local = base[base.index.str.startswith("22071")]
    stats.update(
        units=int(local.housing_units.sum()),
        paired_units=int(local[local.route_status.eq("both")].housing_units.sum()),
    )
    d["zip_agreement"] = d.zcta.eq(d.block_id.map(base.zcta))
    stats["zip_disagreement"] = int((~d.zip_agreement).sum())
    d.to_parquet(root / "orleans_screen.parquet", compression="zstd")
    return d[d.county_ok & d.zip_ok & d.block_ok & d.zip_agreement].reset_index(
        drop=True
    )


def run(root, work, bounds, dest):
    verify_network(work, "louisiana")
    stats = {}
    s = screen(root, work, bounds, stats)
    print(stats, flush=True)
    path = ROOT / "build/research" / SNAPSHOT / "parcels"
    with duckdb.connect(config={"threads": 3, "memory_limit": "900MB"}) as db:
        p = str(path / "state=LA/source=*/*.parquet")
        require(
            db.execute(
                "select count(*) from read_parquet(?) where county_fips='22071'", [p]
            ).fetchall()
            == [(0,)],
            "Prior parcels",
        )
        db.register("pending", s[XY])
        dup = db.execute(
            "select distinct lon_e6,lat_e6 from pending join read_parquet(?) on round(longitude*1e6)=lon_e6 and round(latitude*1e6)=lat_e6",
            [p],
        ).df()
        seen = set(
            db.execute(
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
        len(s)
        and s.key.is_unique
        and s.secondary.is_unique
        and s.way.is_unique
        and not s.duplicated(XY).any(),
        "Duplicate or empty",
    )
    a = route(work, root, s.copy(), stats, "LA")
    b = route(work, root, s.copy(), {}, "LA")
    require(a.equals(b), "Repeat mismatch")
    a.to_parquet(root / "orleans_wide.parquet", compression="zstd", index=False)
    stats["original"] = {str(v): int(a.iou.ge(v).sum()) for v in [0.99, 0.999]}
    for name, s in [("wide", a), ("strict", a[a.clearance_m.ge(2) & a.iou.ge(0.95)])]:
        stats[name] = dict(
            records=len(s),
            status=s.status.value_counts().to_dict(),
            zctas=s.zcta.nunique(),
            new_national=len(set(s.zcta) - seen),
            new_paired=len(set(s[s.status == 0].zcta) - seen),
            gaps_m=(
                s.road_gap_m.quantile([0.5, 0.95]).tolist()
                if s.road_gap_m.notna().any()
                else []
            ),
            within50=int((s.status.eq(0) & s.road_gap_m.le(50)).sum()),
            tags=s.tag.value_counts().to_dict(),
            blocks=s.block_id.nunique(),
        )
        grid(
            s, dest, stats[name], "LA", "west-south-central", "orleans_" + name + ".csv"
        )
    s.to_parquet(root / "orleans.parquet", compression="zstd", index=False)
    (dest / "orleans.json").write_text(
        json.dumps(stats, indent=2, allow_nan=False) + "\n"
    )
    print(stats)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
