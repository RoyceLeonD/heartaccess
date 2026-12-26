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

PREFIX = "2026-07-23_2026_APPRAISAL_"
SITE = "https://www.cameroncad.org/Pages/Data"
FILES = {
    "cameron-2026-certified-appraisal-export-20260723.zip": (
        200873408,
        "2ec31d46e01cb54fa80c2993bf804900b06e9799490c7aeeabaf094e101e1b07",
    ),
    "parcels_public.zip": (
        66451562,
        "3a012350efd25c4c66c7239ea40431ab6a16c0814ef1d51cfc0d40aa0ed67f6d",
    ),
}


def roll(z, root):
    header = z.read(PREFIX + "HEADER.TXT")
    require(
        header[56:64] == b"20260000" and header[174:184].strip() == b"8.0.0.33",
        "Header",
    )
    totals = z.read(PREFIX + "ENTITY_TOTALS.TXT").splitlines()
    advertised = {r[12:17].decode().strip(): int(r[330:342]) for r in totals}
    require(
        len(advertised) == len(totals) == 46
        and all(len(r) == 2491 and r[804:808] == b"2026" for r in totals)
        and advertised["GCC"] == 224136
        and sum(advertised.values()) == 1359127,
        "Totals",
    )
    pdf = z.read(next(k for k in z.namelist() if k.endswith("exportTotals.pdf")))
    txt = subprocess.run(
        ["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True, check=True
    ).stdout.decode()
    v = re.findall(
        r"Taxing Unit:[^\n]*\(([^()]+)\)\s+As of Roll Corr:\s+0\s+Property Count:\s+([\d,]+)",
        txt,
    )
    require(
        {(k, int(n.replace(",", ""))) for k, n in v} == set(advertised.items()), "PDF"
    )
    info = dict(export_version=header[174:184].decode().strip(), advertised=advertised)

    # One-based inclusive byte ranges from Cameron's layout. Verify record lengths.
    def read(name, size, expected, fields):
        path = PREFIX + name + ".TXT"
        require(
            z.getinfo(path).file_size == size * expected + (2 if name == "INFO" else 0),
            "Width",
        )
        with z.open(path) as f:
            for line in f:
                if name == "INFO" and len(line) != size:
                    info.setdefault("nonstandard_widths", []).append(len(line))
                    if line == b"\r\n":
                        continue
                    require(
                        len(line) == size + 1 and line.endswith(b"\r\n"),
                        "Truncated property",
                    )
                    continue
                require(len(line) == size and line.endswith(b"\r\n"), "Truncation")
                yield tuple(
                    line[i - 1 : j].strip().decode("latin1") for i, j in fields.values()
                )

    def table(k, name, width, n, fields):
        a = pd.DataFrame.from_records(
            read(name, width, n, fields), columns=list(fields)
        )
        require(
            len(a)
            == n
            - (
                sum(x != 2 for x in info.get("nonstandard_widths", []))
                if name == "INFO"
                else 0
            )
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
        176852,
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
        961790,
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
        9924,
        224139,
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
        3143,
        1359127,
        dict(pid=(1, 12), year=(13, 17), cd=(54, 63)),
    )
    require(info.get("nonstandard_widths") == [9925, 9925], "Width drift")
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
                book = openpyxl.load_workbook(
                    io.BytesIO(z.read("Legacy8.0.33-AppraisalExportLayout.xlsx")),
                    read_only=True,
                    data_only=True,
                )
                for sheet, fields in {
                    "Property": {
                        23: (547, 596),
                        47: (1140, 1149),
                        57: (1826, 1840),
                        58: (1841, 1855),
                        117: (2732, 2741),
                        118: (2742, 2751),
                    },
                    "Improvement": {
                        13: (29, 38),
                        14: (39, 63),
                        15: (64, 68),
                        17: (70, 83),
                        19: (99, 99),
                    },
                    "ImprovementDetail": {
                        15: (41, 50),
                        16: (51, 75),
                        18: (86, 89),
                        20: (94, 108),
                        21: (109, 122),
                    },
                    "PropertyEntity": {19: (54, 63)},
                    "EntityTotals": {25: (331, 342)},
                }.items():
                    rows = list(book[sheet].values)
                    require(
                        all(rows[i - 1][2:4] == v for i, v in fields.items()), "Layout"
                    )
                require(
                    z.read(PREFIX + "STATE_CODE.TXT").startswith(
                        b"A         SINGLE FAMILY RESIDENCE"
                    ),
                    "Class",
                )
                out.update(roll(z, root))
            else:
                with z.open("parcels_public.dbf") as f:
                    n = int.from_bytes(f.read(8)[4:8], "little")
                path = "/vsizip/" + str(p.resolve()) + "/parcels_public.shp"
                cols = "GEO_ID PROP_ID pID geoID last_edi_1 pRollCorr pYear stateCd propType lvgArea class yrBuilt impHS impNHS sitZip parcelsDt exportDt".split()
                a = pg.read_dataframe(path, columns=cols, use_arrow=True)
                require(
                    len(a) == n == 187904 == pg.read_info(path)["features"]
                    and z.getinfo("parcels_public.shx").file_size == 100 + n * 8
                    and a.crs.to_epsg() == 2279,
                    "GIS",
                )
                g = a.geometry.to_numpy()
                c = sh.centroid(g)
                tr = Transformer.from_crs(2279, 4326, always_xy=True).transform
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
