"""Tarrant Appraisal District. Retain only selected roll columns and projected parcel fields."""

import json
import sys
import zipfile
from pathlib import Path

import pandas as pd
import pyogrio as pg
import shapely as sh
from blocks import digest, require
from pyproj import Transformer
from screen10 import valid

SITE = "https://www.tad.org/resources/data-downloads"
FILES = {
    "Parcels.zip": (
        111242488,
        "8da0b468cf23a8038a55f50d3d5880cda0dde4ef2599e1f21952ae10813358a8",
    ),
    "PropertyData(Delimited).ZIP": (
        103934890,
        "bdd1e22703f7a0ad7f8297427e5bcd215f86fbff3c2ed8efcd3c607c68209a8b",
    ),
    "PropertyData(Delimited)_R.ZIP": (
        51564111,
        "a97c6e0751f132781eb977a5376a83548c80b319f5021f2f042a1d706b5216b9",
    ),
}
COLS = "RP Appraisal_Year Account_Num PIDN Property_Class State_Use_Code County Improvement_Value Year_Built Living_Area GIS_Link".split()


def roll(p, d, name):
    chunks = []
    with zipfile.ZipFile(p) as z, z.open(z.namelist()[0]) as f:
        header = f.readline().rstrip().decode().split("|")
        require(len(header) == 58 and len(set(header)) == 58, "schema")
        idx = [header.index(k) for k in COLS]
        batch = []
        bad = 0
        for line in f:
            t = line.rstrip(b"\r\n").split(b"|")
            if len(t) != 58:
                require(
                    name == "full" and len(t) == 59 and t[0] == b"P",
                    "Unexpected malformed row",
                )
                bad += 1
                continue
            batch.append(tuple(t[i].decode("latin1").strip() for i in idx))
            if len(batch) == 60000:
                chunks.append(pd.DataFrame(batch, columns=COLS))
                batch = []
        chunks.append(pd.DataFrame(batch, columns=COLS))
    a = pd.concat(chunks, ignore_index=True)
    require(
        (len(a), bad) == ((2295426, 1) if name == "full" else (670591, 0)),
        "Row inventory",
    )
    print(name, len(a), bad, a.RP.value_counts().to_dict(), flush=True)
    a.to_parquet(d / (name + ".parquet"), index=False, compression="zstd")
    return dict(records=len(a), bad=bad, types=a.RP.value_counts().to_dict())


def run(src, d):
    meta = {}
    for k, (size, h) in FILES.items():
        p = src / k
        require(p.stat().st_size == size and digest(p) == h, "wrong source")
        with zipfile.ZipFile(p) as z:
            require(
                len(set(z.namelist())) == len(z.namelist()) and z.testzip() is None,
                "CRC",
            )
            meta[k] = dict(size=size, sha256=h, members=len(z.namelist()))
        if k.endswith("ZIP"):
            meta[k].update(roll(p, d, "res" if "_R" in k else "full"))
    p = src / "Parcels.zip"
    a = pg.read_dataframe(
        p, columns=["TAXPIN", "PARCELTYPE", "last_edite"], use_arrow=True
    )
    with zipfile.ZipFile(p) as z, z.open("parcels_20260730.dbf") as f:
        n = int.from_bytes(f.read(8)[4:8], "little")
        require(
            n == 696473 == len(a) == pg.read_info(p)["features"]
            and a.crs.to_epsg() == 2276
            and z.getinfo("parcels_20260730.shx").file_size == 100 + 8 * n,
            "GIS totals",
        )
    g = a.geometry.to_numpy()
    c = sh.centroid(g)
    tr = Transformer.from_crs(2276, 4326, always_xy=True).transform
    a["x"], a["y"] = tr(sh.get_x(c), sh.get_y(c))
    w = sh.transform(g, tr, interleaved=False)
    w[~valid(g) | ~valid(w)] = None
    a["wkb"] = sh.to_wkb(w)
    pd.DataFrame(a.drop(columns="geometry")).to_parquet(
        d / "parcels.parquet", index=False, compression="zstd"
    )
    meta["Parcels.zip"]["records"] = n
    (d / "source.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
