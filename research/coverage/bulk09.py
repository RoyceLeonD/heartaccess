"""Rebuild the private selected columns and geometry cache from official bulk files."""

import json
import sys
from pathlib import Path

import pandas as pd
import pyogrio as pg
import requests
import shapely as sh
from blocks import digest, require

FIELDS = "PARID PROPERTYZIP PROPERTYSTATE MUNICODE CLASS CLASSDESC USECODE USEDESC YEARBLT CARDNUMBER ASOFDATE TAXYEAR FINISHEDLIVINGAREA FAIRMARKETBUILDING BEDROOMS FULLBATHS".split()
FILES = {
    "assess.csv": (
        "2b3df818-601e-4f06-b150-643557229491",
        "9a1c60bd-f9f7-4aba-aeb7-af8c3aaa44e5",
        "assessments.csv",
        435386690,
    ),
    "points.csv": (
        "2536e5e2-253b-4c58-969d-687828bb94c6",
        "3fab7152-3f11-4788-8372-4c33f86ea813",
        "parcel_centroids_2025_march.csv",
        111769627,
    ),
    "shape.geojson": (
        "709e4e52-6f82-4cd0-a848-f3e2b3f5d22b",
        "3f50d47a-ab54-4da2-9f03-8519006e9fc9",
        "alleghenycounty_parcels202612.geojson",
        444389459,
    ),
    "shapes.zip": (
        "709e4e52-6f82-4cd0-a848-f3e2b3f5d22b",
        "be216088-d51c-41ce-aa4a-2c315c2c7725",
        "alleghenycounty_parcels202612.zip",
        115396265,
    ),
}


def build(root):
    meta = {}
    for f, (ds, res, name, n) in FILES.items():
        p = root / f
        u = f"https://data.wprdc.org/dataset/{ds}/resource/{res}/download/{name}"
        if not p.exists():
            t = p.with_suffix(".part")
            with requests.get(u, stream=True, timeout=180) as r, t.open("wb") as out:
                r.raise_for_status()
                for chunk in r.iter_content(1 << 20):
                    out.write(chunk)
            require(t.stat().st_size == n, "Changed download")
            t.rename(p)
        require(p.stat().st_size == n, "Short download")
        meta[f] = dict(url=u, bytes=n, sha256=digest(p))
        if f.endswith(".csv"):
            a = pd.read_csv(
                p,
                dtype=str,
                usecols=FIELDS if f == "assess.csv" else ["LAT", "LONG", "PIN"],
                encoding="latin1",
            )
            a.to_parquet(p.with_suffix(".parquet"), compression="zstd", index=False)
        else:
            out = root / ("shp.parquet" if f == "shapes.zip" else "geo.parquet")
            if not out.exists():
                a = pg.read_dataframe(
                    p, columns=["PIN", "GlobalID", "MUNICODE"], use_arrow=True
                )
                require(a.crs.to_epsg() == 2272, "Projection")
                a["wkb"] = sh.to_wkb(a.geometry.to_numpy())
                pd.DataFrame(a.drop(columns="geometry")).to_parquet(
                    out, compression="zstd", index=False
                )
    (root / "downloads.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
