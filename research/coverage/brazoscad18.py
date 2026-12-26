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

import re, subprocess

PREFIX = "2026 CERTIFIED ROLL & TOTALS - ALL ENTITIES/2026-07-30_002293_APPRAISAL_"
FILES = {
    "BrazosCADParcels_20260422.zip": (
        28461960,
        "e915e1cff067a53edd9551e7df540a32e588e1583e70d7f3d6dd40d337237bda",
    ),
    "BrazosCADParcels_20260811.zip": (
        28654013,
        "fa3694e7103c4f85d551e090f3a3682d20947d85adfd3edace495346a0a446f3",
    ),
    "2026-Export-Layout-as-of-7.-2026.zip": (
        1776858,
        "c050c47d95d70b5bb459f7d0b0b8af3a9376033c0870dc2f2b29bc5f301b4846",
    ),
    "2026-CERTIFIED-ROLL-TOTALS-ALL-ENTITIES.zip": (
        351512148,
        "94618060ed6768806dd6674db11dae425e5ccb4318e0467708ce8d0282b8e449",
    ),
}


def roll(z, root, layout_bytes):
    header = z.read(PREFIX + "HEADER.TXT")
    require(
        header[56:64] == b"20260000" and header[174:184].strip() == b"8.0.0.34",
        "Header",
    )
    totals = z.read(PREFIX + "ENTITY_TOTALS.TXT").splitlines()
    advertised = {r[12:17].decode().strip(): int(r[330:342]) for r in totals}
    require(
        len(advertised) == len(totals) == 43
        and all(len(r) == 2383 and r[804:808] == b"2026" for r in totals)
        and advertised["G1"] == 132342
        and advertised["CAD"] == 132377
        and sum(advertised.values()) == 670818,
        "Totals",
    )
    require(
        z.read(PREFIX + "STATE_CODE.TXT").startswith(
            b"A1        RESIDENTIAL-SINGLE FAMILY"
        ),
        "Class",
    )
    book = openpyxl.load_workbook(
        io.BytesIO(layout_bytes),
        read_only=True,
        data_only=True,
    )
    layout = list(book.active.values)
    for row, start, end in [
        (62, 547, 596),
        (86, 1140, 1149),
        (96, 1826, 1840),
        (97, 1841, 1855),
        (156, 2732, 2741),
        (157, 2742, 2751),
        (308, 5883, 5883),
        (556, 54, 63),
        (779, 331, 342),
        (981, 64, 68),
        (1007, 86, 89),
        (1009, 94, 108),
    ]:
        require(layout[row][2:4] == (start, end), "Layout")
    info = dict(export_version=header[174:184].decode().strip(), advertised=advertised)

    # One-based inclusive byte ranges from Brazos's layout. Verify record lengths.
    def read(name, size, expected, fields):
        path = PREFIX + name + ".TXT"
        require(
            z.getinfo(path).file_size == size * expected,
            "Width",
        )
        with z.open(path) as f:
            for idx in range(expected):
                line = f.read(size)
                require(
                    len(line) == size and line[-2:] == b"\r\n",
                    f"Alignment {name} {idx}",
                )
                if b"\n" in line[:-2] or b"\r" in line[:-2]:
                    require(name == "INFO", "Embedded line break")
                    info["excluded_internal_breaks"] = (
                        info.get("excluded_internal_breaks", 0) + 1
                    )
                    continue
                yield tuple(
                    line[i - 1 : j].strip().decode("latin1") for i, j in fields.values()
                )

    def table(k, name, width, n, fields):
        a = pd.DataFrame.from_records(
            read(name, width, n, fields), columns=list(fields)
        )
        require(
            len(a)
            == n - (info.get("excluded_internal_breaks", 0) if name == "INFO" else 0)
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
        96488,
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
        298479,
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
        132377,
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
            omitted=(5883, 5883),
        ),
    )
    table(
        "entity",
        "ENTITY_INFO",
        3007,
        670818,
        dict(pid=(1, 12), year=(13, 17), cd=(54, 63)),
    )
    pdf = z.read(next(n for n in z.namelist() if n.endswith(".pdf")))
    text = subprocess.run(
        ["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True, check=True
    ).stdout.decode()
    pairs = re.findall(
        r"(?m)^([A-Z0-9]+) - [^\n]*\nTotal Property Count:\s+([\d,]+)", text
    )
    require(
        sorted((k, int(v.replace(",", ""))) for k, v in pairs)
        == sorted(list(advertised.items()) * 2),
        "PDF mismatch",
    )
    return info


def main(src, root):
    root.mkdir(exist_ok=True)
    meta = {}
    for n, (size, h) in FILES.items():
        p = src / n
        require(p.stat().st_size == size and digest(p) == h, "Inventory drift")
        with zipfile.ZipFile(p) as z:
            require(
                len(z.filelist) == len(set(z.namelist())) and z.testzip() is None, "CRC"
            )
            meta[n] = dict(size=size, sha256=h, members=len(z.filelist))
            if "Layout" in n:
                layout = z.read(
                    next(k for k in z.namelist() if "Appraisal Export Layout" in k)
                )
            elif "CERTIFIED" in n:
                meta.update(roll(z, root, layout))
            else:
                april = "0422" in n
                expected = 77433 if april else 78017
                base = next(k[:-4] for k in z.namelist() if k.endswith(".shp"))
                with z.open(base + ".dbf") as f:
                    require(int.from_bytes(f.read(8)[4:8], "little") == expected, "DBF")
                require(z.getinfo(base + ".shx").file_size == 100 + 8 * expected, "SHX")
                cols = "PROP_ID prop_id_1 geo_id Imprv_Val state_cd living_are class_cd yr_built yr_blt ImpCnt".split()
                if not april:
                    cols += ["created_da", "last_edi_1"]
                a = pg.read_dataframe(
                    "/vsizip/" + str(p.resolve()) + "/" + base + ".shp",
                    columns=cols,
                    use_arrow=True,
                )
                require(len(a) == expected and a.crs.is_projected, "Reader")
                g = a.geometry.to_numpy()
                tr = Transformer.from_crs(a.crs, 4326, always_xy=True).transform
                c = sh.centroid(g)
                a["x"], a["y"] = tr(sh.get_x(c), sh.get_y(c))
                w = sh.transform(g, tr, interleaved=False)
                w[~valid(g) | ~valid(w)] = None
                a["wkb"] = sh.to_wkb(w)
                meta[n]["crs"] = str(a.crs)
                pd.DataFrame(a.drop(columns="geometry")).to_parquet(
                    root / ("april.parquet" if april else "august.parquet"),
                    index=False,
                    compression="zstd",
                )
            print(n, flush=True)
    (root / "source.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
