"""City parcel inventory. Evidence is a class and improvement, with no postal field."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, digest, require
from county11 import load
from grid08 import total
from pyproj import Transformer
from screen10 import run, unique, valid
from spatial16 import boundaries

BOX = (-102.15, 33.35, -101.50, 33.88)
SITE = "https://pubgis.ci.lubbock.tx.us/server/rest/services/Egov_CSS_PrettyMap/MapServer/1"


def summarize(rows):
    return total(rows) if len(rows) else dict(areas=0, grid_paired=0, unmatched_grid=0)


def ingest(src, root):
    ids = sorted(json.loads((src / "ids.json").read_text())["objectIds"])
    require(
        ids == sorted(json.loads((src / "oldids.json").read_text())["objectIds"])
        and len(set(ids))
        == len(ids)
        == json.loads((src / "count").read_text())["count"]
        == 108608,
        "Inventory",
    )
    frames = []
    files = ["lub", "count", "ids.json", "oldids.json", "service", "check.json"]
    for i in range(0, len(ids), 2000):
        name = f"geo{i}.json" if i else "first.json"
        files.append(name)
        rows = json.loads((src / name).read_text())["features"]
        t = pd.DataFrame([r["properties"] for r in rows])
        require(t.OBJECTID.tolist() == ids[i : i + 2000], "Gap or duplicate")
        if not i:
            require(
                [
                    r["attributes"]
                    for r in json.loads((src / "check.json").read_text())["features"]
                ]
                == [r["properties"] for r in rows],
                "Independent page",
            )
        g = sh.from_geojson(
            [json.dumps(r["geometry"]) if r["geometry"] else None for r in rows],
            on_invalid="ignore",
        )
        m = sh.transform(
            g,
            Transformer.from_crs(4326, 2276, always_xy=True).transform,
            interleaved=False,
        )
        ok = valid(g) & valid(m)
        g[~ok] = None
        m[~ok] = None
        c = sh.centroid(m)
        c[sh.is_empty(c)] = None
        t["x"], t["y"] = Transformer.from_crs(2276, 4326, always_xy=True).transform(
            sh.get_x(c), sh.get_y(c)
        )
        t["wkb"] = sh.to_wkb(g)
        frames.append(t)
    a = pd.concat(frames, ignore_index=True)
    a.to_parquet(root / "city.parquet", index=False, compression="zstd")
    (root / "source.json").write_text(
        json.dumps(
            dict(
                url=SITE,
                fields=list(a.columns[:-3]),
                inventory=len(ids),
                sha256={f: digest(src / f) for f in files},
            ),
            indent=2,
        )
        + "\n"
    )


def eligible(a):
    ids = ["PIN", "APN", "LCADID", "GlobalID"]
    ok = unique(a, ids) & a.PIN.str.fullmatch("[1-9][0-9]*", na=False)
    for k in ids:
        ok &= a[k].str.strip().str.len().gt(0)
    return (
        ok
        & a.SPTB_CODE.eq("A1")
        & a.IMPVALUE.gt(0)
        & pd.to_datetime(a.last_edited_date, unit="ms", utc=True).between(
            "2000-01-01", "2026-12-26"
        )
    )


def trial(root, work, bounds, dest):
    a, g = load(root, "city")
    prior = pd.read_parquet(
        ROOT
        / "build/research"
        / SNAPSHOT
        / "parcels/state=TX/source=791/part-000.parquet"
    )
    w = prior.merge(a, left_on="feature_id", right_on="OBJECTID", validate="1:1")
    require(len(w) == len(prior) == 13385, "Missing previous records")
    z = dict(
        n=len(a),
        invalid=int(sh.is_missing(g).sum()),
        missing_date=int(a.last_edited_date.isna().sum()),
        last=str(pd.to_datetime(a.last_edited_date, unit="ms", utc=True).max()),
        pin_changes=int(w.PIN.ne(w.parcel_id).sum()),
        class_count=int(a.SPTB_CODE.eq("A1").sum()),
        repeated={
            k: int(a[k].duplicated(False).sum())
            for k in ["PIN", "APN", "LCADID", "GlobalID"]
        },
    )
    require(not z["pin_changes"], "Changed PIN")
    v = a[eligible(a) & ~sh.is_missing(g)].copy()
    v["key"] = v.PIN
    v["secondary"] = v.LCADID
    v["USEDESC"] = "A1 with positive improvement"
    z["qualified"] = len(v)
    print(z, flush=True)
    boundaries(root, work, bounds, v, g, z, "TX", "48303", BOX, 13385)
    with patch("screen10.total", summarize):
        run(root, work, dest, "TX", "texas", "lubbock", "48303")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(exist_ok=True)
    if len(sys.argv) == 6:
        ingest(Path(sys.argv[5]), root)
    trial(*map(Path, sys.argv[1:5]))
