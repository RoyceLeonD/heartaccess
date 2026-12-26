"""Extract non-owner fields from Gregg CAD originals. Verify full export inventory."""

import json, sys, zipfile, subprocess, re
from pathlib import Path
from blocks import require, digest
from screen10 import valid
import pyogrio as pg, shapely as sh, pandas as pd
from pyproj import Transformer

FILES = {
    "2025-Parcel-Shapefiles_web.zip": [
        59430419,
        "45e7cbb7d625f8de7b8b58b8a454c0bc5375cc134bb777f276c1b51653c7ae5f",
    ],
    "2026-Certified-Real-Appraisal-Data.zip": [
        30086414,
        "28f43c7e4a97b2a6b81c6891a8f1400867cd20ea8213e4e1c4e8b57c2770b5b1",
    ],
    "2026-Parcel-Shape-Files.zip": [
        21030745,
        "7d6b4a97d97614a56523024c85d72e685e7c3776d7c7e8caf4f710e8224fc1e4",
    ],
    "APPRAISAL-ROLL-SUMMARY-3.pdf": [
        1481253,
        "e130a2cfc7d0ff40838ce3dcad66182728ff5c20b49c69c40c3816964a11710e",
    ],
}


def table(z, name, fields, expected, width):
    with z.open("external" + name + ".tab") as f:
        head = f.readline().decode().lower().strip().split("\t")
        require(len(head) == width, "Header")
        ids = [head.index(k) for k in fields.split("|")]
        rows = []
        for line in f:
            v = line.rstrip(b"\r\n").split(b"\t")
            require(len(v) == width, "Misaligned")
            rows.append([v[i].decode("latin1").strip() for i in ids])
        require(len(rows) == expected, "Count")
        return rows


def run(src, root):
    meta = {}
    root.mkdir(exist_ok=True)
    for k, (size, h) in FILES.items():
        p = src / k
        require(p.stat().st_size == size and digest(p) == h, "Source drift")
        meta[k] = dict(size=size, sha256=h)
        if k.endswith("pdf"):
            s = subprocess.run(
                ["pdftotext", "-layout", str(p), "-"], capture_output=True, check=True
            ).stdout.decode()
            pages = [
                t
                for t in s.split("\f")
                if "GGG - GREGG COUNTY" in t and "Grand Totals" in t
            ]
            require(
                any("Property Count: 130,149" in t for t in pages)
                and any(
                    re.search(r"A1\s+REAL - RESIDENTIAL, SINGLE FAMILY\s+32,712", t)
                    for t in pages
                ),
                "Printed totals",
            )
            meta.update(advertised_all=130149, advertised_A1=32712)
            continue
        with zipfile.ZipFile(p) as z:
            require(
                z.testzip() is None and len(set(z.namelist())) == len(z.namelist()),
                "CRC",
            )
            meta[k]["members"] = len(z.filelist)
            if "Data" in k:
                for name, fields, cols, n, width in [
                    (
                        "nal",
                        "parcel id|strap|parcel use cd|use cd desc|bldg heat area|year_built|building_value|total building value|t1 dscr",
                        "pid strap code desc heat built val total entity",
                        63870,
                        84,
                    ),
                    (
                        "bldsar",
                        "parcel_id|strap|ba_cd|cd_dscr|bld_num|act_area|eff_area|dpr_val",
                        "pid strap area_cd label building actual effective amount",
                        252777,
                        9,
                    ),
                ]:
                    t = pd.DataFrame(
                        table(z, name, fields, n, width), columns=cols.split()
                    )
                    meta[name] = len(t)
                    t.to_parquet(
                        root / (name + ".parquet"), compression="zstd", index=False
                    )
                continue
            old = k.startswith("2025")
            name = "earlier" if old else "current"
            shp = next(
                v
                for v in z.namelist()
                if v.endswith("Ownership.shp" if old else "_20260908.shp")
            )
            n = 77840 if old else 76340
            with z.open(shp[:-3] + "dbf") as f:
                require(int.from_bytes(f.read(8)[4:8], "little") == n, "DBF")
            require(z.getinfo(shp[:-3] + "shx").file_size == 100 + n * 8, "SHX")
            cols = "prop_id geo_id situs_zip imprv_val".split() + (
                "propidtxt County statecode livarea".split()
                if old
                else "county prop_id_te EditDate".split()
            )
            a = pg.read_dataframe(
                "/vsizip/" + str(p.resolve()) + "/" + shp, columns=cols, use_arrow=True
            )
            require(a.crs.to_epsg() == 2276 and len(a) == n, "Projection")
            meta[name] = len(a)
            g = a.geometry.to_numpy()
            tr = Transformer.from_crs(2276, 4326, always_xy=True).transform
            c = sh.centroid(g)
            a["x"], a["y"] = tr(sh.get_x(c), sh.get_y(c))
            w = sh.transform(g, tr, interleaved=False)
            w[~valid(g) | ~valid(w)] = None
            a["wkb"] = sh.to_wkb(w)
            pd.DataFrame(a.drop(columns="geometry")).rename(
                columns={"County": "county", "prop_id_te": "key", "propidtxt": "key"}
            ).to_parquet(root / (name + ".parquet"), compression="zstd", index=False)
    (root / "source.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
