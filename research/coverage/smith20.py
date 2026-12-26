"""Quarantine Smith CAD A00 roll linked to county polygons. No owner fields."""

import sys, json, zipfile, gzip, csv, io
from pathlib import Path
from unittest.mock import patch
import numpy as np, pandas as pd, shapely as sh
from blocks import require, digest
from screen10 import run, unique
from spatial16 import boundaries
from lubbock16 import summarize
from fetch20 import SOURCES

BOX = (-95.66, 32.09, -94.91, 32.74)


def ingest(root):
    files = ["smith.zip", "all.zip"]
    for p, h in zip(
        files,
        [
            "44f9db07cd7a842563e2d7813ade7532eb1354cf165cf2411ca23b1d4a85fb91",
            "84cc8198b24cfbf2a269d2b31062944c4b9513a1696de58d2587ea2c489698ee",
        ],
    ):
        require(digest(Path(p)) == h, "Roll digest")
    with zipfile.ZipFile(files[0]) as f, zipfile.ZipFile(files[1]) as b:
        require(f.testzip() is None and b.testzip() is None, "CRC")
        for n in f.namelist():
            require(f.read(n) == b.read(n), "Export mismatch")
            with io.TextIOWrapper(f.open(n), encoding="latin1", newline="") as fp:
                reader = csv.reader(fp)
                cols = len(next(reader))
                counts = {}
                for row in reader:
                    counts[len(row)] = counts.get(len(row), 0) + 1
                print(n, cols, counts)
                require(list(counts) == [cols], "Ragged")
            if n.endswith("1.csv"):
                a = pd.read_csv(
                    f.open(n),
                    dtype=str,
                    encoding="latin1",
                    usecols=[0, 1, 2, 19, 40, 48, 49, 50, 51],
                    keep_default_na=False,
                )
                require(len(a) == counts[cols] == 144373, "Roll length")
                a.columns = [
                    "PIN",
                    "ACCOUNT",
                    "gis",
                    "code",
                    "val",
                    "use",
                    "heated",
                    "total",
                    "year",
                ]
                a.to_parquet(root / "roll.parquet", index=False, compression="zstd")
            else:
                (root / "exemption_count.json").write_text(json.dumps(counts[cols]))


def read(root, i):
    name, n, step, _ = SOURCES[i]
    d = root / name
    v = json.loads((d / "verified.json").read_text())
    require(v["count"] == len(set(v["ids"])) == n, "Total")
    rows = []
    geoms = []
    for off in range(0, n, step):
        p = d / f"{off:06d}.json.gz"
        require(digest(p) == v["hashes"][p.name], "Page hash")
        page = json.loads(gzip.decompress(p.read_bytes()))["features"]
        rows.extend(r["properties"] for r in page)
        geoms.extend(json.dumps(r["geometry"]) if r["geometry"] else None for r in page)
    a = pd.DataFrame(rows)
    require(a.OBJECTID.tolist() == v["ids"] and len(a) == n, "Full ID replay")
    g = sh.from_geojson(np.array(geoms, dtype=object), on_invalid="ignore")
    valid = (
        sh.is_valid(g)
        & ~sh.is_empty(g)
        & np.isin(sh.get_type_id(g), [0] if i else [3, 6])
    )
    g[~valid] = None
    return a, g


def homes(p):
    return (
        unique(p, ["PIN", "ACCOUNT", "gis"])
        & p.PIN.str.fullmatch("R[0-9]+", na=False)
        & p.ACCOUNT.str.fullmatch("[0-9]{18}", na=False)
        & p.ACCOUNT.eq(p.gis)
        & p.code.eq("A00")
        & p.use.eq("RESIDENCE")
        & pd.to_numeric(p.heated, errors="coerce").gt(0)
        & pd.to_numeric(p.total, errors="coerce").ge(
            pd.to_numeric(p.heated, errors="coerce")
        )
        & pd.to_numeric(p.year, errors="coerce").between(1700, 2025)
        & pd.to_numeric(p.val, errors="coerce").gt(0)
    )


def trial(root, work, bounds, dest):
    p = pd.read_parquet(root / "roll.parquet")
    a, g = read(root, 0)
    i, h = read(root, 1)
    ids = ["PIN", "ACCOUNT"]
    q = p[homes(p)]
    dup = lambda x: {k: int(x[k].duplicated(False).sum()) for k in ids}
    z = dict(
        quarantine=True,
        roll=len(p),
        roll_duplicates=dup(p),
        roll_disagree=int(p.ACCOUNT.ne(p.gis).sum()),
        exemption_rows=json.loads((root / "exemption_count.json").read_text()),
        residential=len(q),
        gis=len(a),
        invalid=int(sh.is_missing(g).sum()),
        gis_duplicates=dup(a),
        parcelid_repeated=int(a.PARCELID.duplicated(False).sum()),
        globalid_repeated=int(a.GlobalID.duplicated(False).sum()),
        no_zip=int(a.ZIPCODE.isna().sum()),
        roll_no_pin=int((~p.PIN.isin(a.PIN)).sum()),
        gis_no_pin=int((~a.PIN.isin(p.PIN)).sum()),
        improvements=len(i),
        point_duplicates=dup(i),
        invalid_points=int(sh.is_missing(h).sum()),
        points_also_in_polygons=int(i.PIN.isin(a.PIN).sum()),
        point_residence_matches=len(
            i[i.Type.eq("Residential") & i.TAXYR.eq(2026)].merge(q, on=ids)
        ),
    )
    valid = (
        unique(a, ids + ["PARCELID", "GlobalID"])
        & a.Type.eq("Residential")
        & a.PARCELID.notna()
        & a.GlobalID.notna()
        & a.ZIPCODE.between(75000, 75999)
        & ~sh.is_missing(g)
    )
    b = a[valid].reset_index().merge(q, on=ids, validate="1:1").set_index("index")
    z["joined"] = len(b)
    # Omit ambiguous interests including parent parcels of distinct improvements.
    b = b[
        ~b.ACCOUNT.isin(i.MOTHER) & ~b.PIN.isin(i.PIN) & ~b.ACCOUNT.isin(i.ACCOUNT)
    ].copy()
    z["no_split"] = len(b)
    b["key"] = b.PIN
    b["secondary"] = b.ACCOUNT
    b["PROPERTYZIP"] = b.ZIPCODE.astype(int).astype(str)
    b["USEDESC"] = "A00 RESIDENCE"
    cent = sh.centroid(g[b.index])
    b["x"] = sh.get_x(cent)
    b["y"] = sh.get_y(cent)
    print(z, flush=True)
    boundaries(root, work, bounds, b, g, z, "TX", "48423", BOX, 0)
    with patch("screen10.total", summarize):
        run(root, work, dest, "TX", "texas", "smith", "48423")


if __name__ == "__main__":
    if sys.argv[1] == "ingest":
        ingest(Path(sys.argv[2]))
    else:
        trial(*map(Path, sys.argv[1:]))
