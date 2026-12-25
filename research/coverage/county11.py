"""Kent County, Michigan. Reconcile the monthly GDB with the public tax layer."""

import gzip
import json
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pyogrio as pg
import shapely as sh
from blocks import digest, require
from kent11 import FIELDS, URL
from macomb03 import XY
from orleans08 import exclusive
from pyproj import Transformer
from screen10 import boundaries, run, valid

BOX = (-85.83, 42.745, -85.29, 43.32)
ID = "ce7d5df4608846deaef15c16bb155362"


def bulk(root):
    q = root / "kent.zip"
    meta = json.loads((root / "leads/kmeta.json").read_text())
    require(
        meta["id"] == ID
        and q.stat().st_size == meta["size"] == 40252649
        and digest(q)
        == "1f234f82db030c532f12d3bbbb619580dd6327d437287a10f25e6cd1c5f354d8",
        "Unexpected monthly file",
    )
    with zipfile.ZipFile(q) as z, tempfile.TemporaryDirectory(dir=root) as tmp:
        require(
            len(z.namelist()) == len(set(z.namelist())) == 50 and z.testzip() is None,
            "CRC or inventory",
        )
        z.extractall(tmp)
        db = Path(tmp) / "KentParcels.gdb"
        layer = "KentParcels_Dec18_26"
        a = pg.read_dataframe(
            db, layer=layer, columns=FIELDS.split(",")[1:], fid_as_index=True
        )
        require(
            pg.read_info(db, layer=layer)["features"] == len(a) == 273292
            and a.index.is_unique,
            "GDB total",
        )
        print(a.crs.name, len(a), flush=True)
        g = a.geometry.to_numpy()
        ok = valid(g)
        g[~ok] = None
        pts = sh.centroid(g)
        t = Transformer.from_crs(a.crs, 4326, always_xy=True).transform
        a["x"], a["y"] = t(sh.get_x(pts), sh.get_y(pts))
        a["wkb"] = sh.to_wkb(sh.transform(g, t, interleaved=False))
        pd.DataFrame(a.drop(columns="geometry")).reset_index(drop=True).to_parquet(
            root / "dec.parquet", compression="zstd", index=False
        )


def service(root):
    p = root / "kent"
    rev, ids = json.loads((p / "ids.json").read_text())
    r = json.loads((p / "complete.json").read_text())
    require(
        r["url"] == URL
        and r["revision"] == rev
        and r["fields"] == FIELDS
        and r["n"] == len(set(ids)) == len(ids) == 232441,
        "Incomplete service",
    )
    rows = []
    for off in range(0, len(ids), 2000):
        v = json.loads(gzip.decompress((p / f"{off}.json.gz").read_bytes()))["features"]
        require(
            [f["properties"]["OBJECTID"] for f in v] == ids[off : off + 2000],
            "Page gap",
        )
        geom = sh.from_geojson(
            [json.dumps(f["geometry"]) if f["geometry"] else None for f in v]
        )
        d = pd.DataFrame([f["properties"] for f in v])
        d["wkb"] = sh.to_wkb(geom)
        rows.append(d)
    a = pd.concat(rows, ignore_index=True)
    a.to_parquet(root / "service.parquet", index=False, compression="zstd")


def normalize(root, wait=False):
    import time

    from pyproj import CRS

    meta = json.loads((root / "leads/k0.json").read_text())
    crs = CRS.from_wkt(meta["sourceSpatialReference"]["wkt"])
    p = root / "native"
    ids = json.loads((root / "kent/ids.json").read_text())[1]
    pages = []
    for off in range(0, len(ids), 2000):
        file = p / f"{off}.json.gz"
        if wait:
            for i in range(240):
                if file.exists():
                    break
                time.sleep(1)
        doc = json.loads(gzip.decompress(file.read_bytes()))
        old = json.loads(gzip.decompress((root / "kent" / file.name).read_bytes()))[
            "features"
        ]
        require(
            [v["attributes"] for v in doc["features"]]
            == [f["properties"] for f in old],
            "Mismatched attributes",
        )
        doc.pop("exceededTransferLimit", None)
        a = pg.read_dataframe(json.dumps(doc).encode(), columns=FIELDS.split(","))
        require(
            crs.equals(a.crs) and a.OBJECTID.tolist() == ids[off : off + 2000],
            "CRS or order",
        )
        a["wkb"] = sh.to_wkb(a.to_crs(4326).geometry.to_numpy())
        pages.append(pd.DataFrame(a.drop(columns="geometry")))
        if off % 20000 == 0:
            print(off, flush=True)
    if wait:
        for i in range(100):
            if (p / "complete.json").exists():
                break
            time.sleep(1)
    require(
        json.loads((p / "complete.json").read_text())["count"] == len(ids),
        "Unconfirmed service",
    )
    pd.concat(pages, ignore_index=True).to_parquet(
        root / "common.parquet", index=False, compression="zstd"
    )


def load(root, k):
    d = pd.read_parquet(root / (k + ".parquet"))
    g = sh.from_wkb(d.pop("wkb").to_numpy())
    g[~valid(g)] = None
    return d, g


def keys(d):
    return (
        d.PPN_TEXT.str.fullmatch("41[0-9]{10}", na=False)
        & d.PNUM.str.replace("-", "", regex=False).eq(d.PPN_TEXT)
        & pd.to_numeric(d.PPN, errors="coerce").eq(
            pd.to_numeric(d.PPN_TEXT, errors="coerce")
        )
    )


def housing(d):
    return (
        d.PROPERTYCLASS.str.strip().eq("401")
        & d.PROPADDRESSSTATE_ZIPCODE.str.strip().str.fullmatch("MI[0-9]{5}", na=False)
        & d[
            [
                "INROW_FLAG",
                "CONDO_FLAG",
                "HYDRO_FLAG",
                "RAILRDROW_FLAG",
                "COMMONELEMENT_FLAG",
            ]
        ]
        .eq("No")
        .all(axis=1)
        & d.TAXPARCEL_FLAG.eq("Yes")
    )


def qualify(d, g, z):
    t = d[d.TAXPARCEL_FLAG.eq("Yes")].copy()
    ok = keys(t)
    rep = t.PPN_TEXT.duplicated(False)
    v = valid(g[t.index])
    z.update(
        rows=len(d),
        invalid=int(sh.is_missing(g).sum()),
        tax=len(t),
        tax_invalid=int((~v).sum()),
        bad_key=int((~ok).sum()),
        repeated_tax_rows=int(rep.sum()),
        unique_tax_keys=t.PPN_TEXT.nunique(),
        classes=t.PROPERTYCLASS.str.strip().value_counts().to_dict(),
    )
    return t[ok & ~rep & v].copy()


def screen(root, work, bounds):
    d, g = load(root, "dec")
    t, h = load(root, "common")
    z = dict(monthly={}, service={})
    a = qualify(d, g, z["monthly"])
    b = qualify(t, h, z["service"])
    z.update(
        service_id_holes=int(t.OBJECTID.max() - t.OBJECTID.min() + 1 - len(t)),
        only_monthly=int((~a.PPN_TEXT.isin(b.PPN_TEXT)).sum()),
        only_service=int((~b.PPN_TEXT.isin(a.PPN_TEXT)).sum()),
    )
    a = a[housing(a)].copy()
    b = b[housing(b)].copy()
    b["j"] = b.index
    z.update(monthly_qualified=len(a), service_qualified=len(b))
    u = a.join(
        b.set_index("PPN_TEXT")[["j", "PROPADDRESSSTATE_ZIPCODE"]],
        on="PPN_TEXT",
        how="inner",
        rsuffix="_new",
        validate="1:1",
    )
    z["match"] = len(u)
    u = u[
        u.PROPADDRESSSTATE_ZIPCODE.str.strip().eq(
            u.PROPADDRESSSTATE_ZIPCODE_new.str.strip()
        )
    ].copy()
    f = g[u.index]
    l = h[u.j.to_numpy()]
    z["same_postal"] = len(u)
    common = sh.area(sh.intersection(f, l))
    iou = common / (sh.area(f) + sh.area(l) - common)
    _, old = load(root, "service")
    old = old[u.j.to_numpy()]
    ok = valid(old)
    inter = sh.area(sh.intersection(f[ok], old[ok]))
    iold = inter / (sh.area(f[ok]) + sh.area(old[ok]) - inter)
    z["server_iou_p01_p50"] = np.quantile(iold, [0.01, 0.5]).tolist()
    z["server_agree"] = int(
        ((iold >= 0.995) & (sh.hausdorff_distance(f[ok], old[ok]) <= 0.000005)).sum()
    )
    z["server_invalid"] = int((~ok).sum())
    z["iou_p01_p50"] = np.quantile(iou, [0.01, 0.5]).tolist()
    agree = (iou >= 0.995) & (sh.hausdorff_distance(f, l) <= 0.000005)
    u = u[agree].copy()
    z["geometry_agreement"] = len(u)
    print(z, flush=True)
    require(len(u) > 0, "Geometry conflict")
    u[XY] = np.rint(u[["x", "y"]] * 1e6).astype("int32")
    u = u[~u.duplicated(XY, keep=False)]
    z["unique_coords"] = len(u)
    u = u[exclusive(g, u, u.index) & exclusive(h, u, u.j.to_numpy())].copy()
    z["exclusive"] = len(u)
    g[u.index] = sh.union(g[u.index], h[u.j.to_numpy()])
    u = u[valid(g[u.index])].copy()
    u["PROPERTYZIP"] = u.PROPADDRESSSTATE_ZIPCODE.str.strip().str[2:]
    u["USEDESC"] = "401"
    u = u.rename(columns={"PPN_TEXT": "key", "PNUM": "secondary"})
    boundaries(
        root,
        work,
        bounds,
        u[["key", "secondary", "PROPERTYZIP", "USEDESC", "x", "y", "j", *XY]].copy(),
        g,
        z,
        "MI",
        "26081",
        BOX,
        0,
    )
    a = pd.read_parquet(root / "screen.parquet")
    a["pass_screen"] &= a.PROPERTYZIP.eq(a.zcta)
    z = json.loads((root / "screen.json").read_text())
    z["postal_mismatch"] = int(a.PROPERTYZIP.ne(a.zcta).sum())
    a.to_parquet(root / "screen.parquet", compression="zstd")
    (root / "screen.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    op = sys.argv[1]
    if op == "route":
        run(*map(Path, sys.argv[2:]), "MI", "michigan", "kent", "26081")
    else:
        {"bulk": bulk, "service": service, "normalize": normalize, "screen": screen}[
            op
        ](*map(Path, sys.argv[2:]))
