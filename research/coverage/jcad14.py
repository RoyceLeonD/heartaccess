"""Project the official rolls in memory. Preserve only non-owner fields."""

import io
import json
import re
import subprocess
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

PREFIX = "CERTIFIED-2026_0_PUBLIC/2026-07-21_002178_APPRAISAL_"
SITE = "https://jcad.org/data-download/"
FILES = {
    "CERTIFIED-2026_0_PUBLIC.zip": (
        110687004,
        "b27c322cbef55f3b1108739d3205b541035faee1b99c78d67c171c930d254648",
    ),
    "JCAD-GIS.zip": (
        118658706,
        "b59510abf07a3b01f0d632814c6305d184b8f700061875d0daa6f5d5650d9b1c",
    ),
}


def roll(z, root):
    header = z.read(PREFIX + "HEADER.TXT")
    require(
        header[56:64] == b"20260000" and header[174:184].strip() == b"8.0.0.34",
        "Header",
    )
    pdf = z.read("CERTIFIED-2026_0_PUBLIC/EXP2026_0_PUBLIC.pdf")
    txt = subprocess.run(
        ["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True, check=True
    ).stdout.decode()
    advertised = {
        k: int(n.replace(",", ""))
        for k, n in re.findall(
            r"^(\S+) - [^\n]+\nTotal Property Count:\s+([0-9,]+)", txt, re.M
        )
    }
    require(
        advertised["901"] == 152687
        and len(advertised) == 77
        and sum(advertised.values()) == 1244315,
        "Advertised totals",
    )
    info = dict(export_version=header[174:184].decode().strip(), advertised=advertised)

    # One-based inclusive byte ranges from NCAD's layout. Verify record lengths.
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
        99033,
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
        381605,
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
        154028,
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
        1244315,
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
            if k.startswith("C"):
                raw = z.read(
                    "CERTIFIED-2026_0_PUBLIC/Appraisal Export Layout - 8.0.34.xlsx"
                )
                rows = list(
                    openpyxl.load_workbook(
                        io.BytesIO(raw), read_only=True, data_only=True
                    ).active.values
                )
                fields = {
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
                with z.open("JCAD GIS/Tax_Parcels.dbf") as f:
                    n = int.from_bytes(f.read(8)[4:8], "little")
                path = "/vsizip/" + str(p.resolve()) + "/JCAD GIS/Tax_Parcels.shp"
                cols = "GlobalID Parcel_No Prop_ID prop_id_1 geo_id state_code YrBlt situs_zip county imprv_val main_class last_edi_1 IsSeed RetiredByR".split()
                a = pg.read_dataframe(path, columns=cols, use_arrow=True)
                require(
                    len(a) == pg.read_info(path)["features"] == n == 122488
                    and z.getinfo("JCAD GIS/Tax_Parcels.shx").file_size == 100 + n * 8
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
                    root / "parcels.parquet", compression="zstd", index=False
                )
                out["gis"] = len(a)
        (root / "source.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
