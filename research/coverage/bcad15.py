"""Project the official rolls in memory. Preserve only non-owner fields."""

import io
import json
import sys
import zipfile
from pathlib import Path

import openpyxl
import pandas as pd
import pyogrio as pg
import shapely as sh
from blocks import digest, require
from pyproj import Transformer
from screen10 import valid

PREFIX = "2026-07-23_003457_APPRAISAL_"
SITE = "https://brazoriacad.org/public-gis-and-property-data-downloads/"
FILES = {
    "cert.zip": (
        200129942,
        "bf43b1d6bc8daea2d562d7d4e09c751d38657a7ffd22a8ca6a22c5c47cf7fe30",
    ),
    "sept.zip": (
        107151700,
        "fd8d234983bf4207a9337b396b04996ea7e932696a0bbbdd316bc8af063f3db4",
    ),
    "june.zip": (
        107114577,
        "4dda6c1b589dbee799e9bebb44071b63dd3b936aa37e63ee10f79dfec481b682",
    ),
    "diss.zip": (
        63977949,
        "4634a643880300b458e9a716dee4f952aadd4d2f80b914ac7fdee3c560c2f4b4",
    ),
}


def roll(z, root):
    header = z.read(PREFIX + "HEADER.TXT")
    require(
        header[56:64] == b"20260000" and header[174:184].strip() == b"8.0.0.34",
        "Header",
    )
    totals = z.read(PREFIX + "ENTITY_TOTALS.TXT").splitlines()
    advertised = {r[12:17].decode().strip(): int(r[330:342]) for r in totals}
    require(
        len(advertised) == len(totals) == 157
        and all(len(r) == 2383 and r[804:808] == b"2026" for r in totals)
        and advertised["GBC"] == 251835
        and sum(advertised.values()) == 1930865,
        "Totals",
    )
    info = dict(export_version=header[174:184].decode().strip(), advertised=advertised)

    # One-based inclusive byte ranges from BCAD's layout. Verify record lengths.
    def read(name, size, expected, fields):
        path = PREFIX + name + ".TXT"
        require(z.getinfo(path).file_size == size * expected, "Width")
        with z.open(path) as f:
            for line in f:
                require(len(line) == size and line.endswith(b"\r\n"), "Truncation")
                yield tuple(
                    line[i - 1 : j].strip().decode("latin1") for i, j in fields.values()
                )

    def table(k, name, width, n, fields):
        a = pd.DataFrame.from_records(
            read(name, width, n, fields), columns=list(fields)
        )
        require(
            len(a) == n
            and a.pid.str.isdigit().all()
            and a.year.astype(int).eq(2026).all(),
            "Roll inventory",
        )
        a["pid"] = a.pid.astype("int64")
        print(k, len(a), flush=True)
        info[k] = len(a)
        a.to_parquet(root / (k + ".parquet"), compression="zstd", index=False)

    table(
        "improvement",
        "IMPROVEMENT_INFO",
        116,
        260921,
        dict(
            pid=(1, 12),
            year=(13, 16),
            imp=(17, 28),
            kind=(29, 38),
            description=(39, 63),
            code=(64, 68),
            value=(70, 83),
            omitted=(99, 99),
        ),
    )
    table(
        "detail",
        "IMPROVEMENT_DETAIL",
        624,
        775727,
        dict(
            pid=(1, 12),
            year=(13, 16),
            imp=(17, 28),
            detail=(29, 40),
            kind=(41, 50),
            description=(51, 75),
            built=(86, 89),
            area=(94, 108),
            value=(109, 122),
        ),
    )
    table(
        "property",
        "INFO",
        9716,
        252098,
        dict(
            pid=(1, 12),
            ptype=(13, 17),
            year=(18, 22),
            supp=(23, 34),
            geo=(547, 596),
            zip5=(1140, 1149),
            hs=(1826, 1840),
            other=(1841, 1855),
            improved=(2732, 2741),
            land=(2742, 2751),
        ),
    )
    table(
        "entity",
        "ENTITY_INFO",
        3007,
        1930865,
        dict(pid=(1, 12), year=(13, 17), cd=(54, 63)),
    )
    return info


def run(src, root):
    out = {}
    for k, (size, h) in FILES.items():
        p = src / k
        require(p.stat().st_size == size and digest(p) == h, k)
        with zipfile.ZipFile(p) as z:
            require(
                z.testzip() is None and len(set(z.namelist())) == len(z.namelist()),
                "CRC",
            )
            out[k] = dict(size=size, sha256=h, members=len(z.namelist()))
            if k.startswith("c"):
                raw = z.read("Appraisal Export Layout - 8.0.34.xlsx")
                rows = list(
                    openpyxl.load_workbook(
                        io.BytesIO(raw), read_only=True, data_only=True
                    ).active.values
                )
                fields = {
                    780: (331, 342),
                    63: (547, 596),
                    87: (1140, 1149),
                    157: (2732, 2741),
                    158: (2742, 2751),
                    980: (29, 38),
                    981: (39, 63),
                    982: (64, 68),
                    984: (70, 83),
                    986: (99, 99),
                    1005: (41, 50),
                    1006: (51, 75),
                    1008: (86, 89),
                    1010: (94, 108),
                    1011: (109, 122),
                }
                require(
                    all(rows[i - 1][2:4] == v for i, v in fields.items()),
                    "Dictionary drift",
                )
                out.update(roll(z, root))
            else:
                stem = "PARCELS_DISSOLVE" if k == "diss.zip" else "PARCELS"
                with z.open(stem + ".dbf") as f:
                    n = int.from_bytes(f.read(8)[4:8], "little")
                path = "/vsizip/" + str(p.resolve()) + "/" + stem + ".shp"
                cols = (
                    ["PARCELS_PI", "OBJECTID"]
                    if k == "diss.zip"
                    else "PID GlobalID OBJECTID_1 LEGALTYPE SUBTYPECOD DATE_MOD".split()
                )
                a = pg.read_dataframe(path, columns=cols, use_arrow=True)
                require(
                    len(a)
                    == pg.read_info(path)["features"]
                    == n
                    == {"june.zip": 280274, "sept.zip": 280818, "diss.zip": 177257}[k]
                    and z.getinfo(stem + ".shx").file_size == 100 + n * 8
                    and a.crs.to_epsg() == 2278,
                    "GIS",
                )
                g = a.geometry.to_numpy()
                c = sh.centroid(g)
                tr = Transformer.from_crs(2278, 4326, always_xy=True).transform
                a["x"], a["y"] = tr(sh.get_x(c), sh.get_y(c))
                w = sh.transform(g, tr, interleaved=False)
                w[~valid(g) | ~valid(w)] = None
                a["wkb"] = sh.to_wkb(w)
                pd.DataFrame(a.drop(columns="geometry")).to_parquet(
                    root / (p.stem + ".parquet"), compression="zstd", index=False
                )
                out[p.stem] = len(a)
        (root / "source.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
