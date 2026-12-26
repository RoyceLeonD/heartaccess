"""Project the official rolls in memory. Preserve only non-owner fields."""

import io
import json
import tempfile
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

PREFIX = "2026-07-20_003459_APPRAISAL_"
FILES = {
    "gal.zip": (
        137906111,
        "4eb3a166cf820f3cc1ee33c179a70c5e118896cb74ec1027adfedec06b16d25f",
    ),
    "parcels.zip": (
        46661881,
        "757bdc29fce196320f1fa338b87de64ef8ae44f5d627236f4b043b533249c37a",
    ),
    "parcel_data.dbf_.zip": (
        27469539,
        "524ae2759ee020954f76a0b322b64ec6ba3ac7fafed8155ce9b2bf93c121d857",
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
        len(advertised) == len(totals) == 100
        and all(len(r) == 2383 and r[804:808] == b"2026" for r in totals)
        and advertised["GGA"] == 201740
        and sum(advertised.values()) == 1094179,
        "Totals",
    )
    require(
        z.read(PREFIX + "STATE_CODE.TXT").startswith(
            b"A1        REAL, RESIDENTIAL, SINGLE-FAMILY"
        ),
        "Class",
    )
    book = openpyxl.load_workbook(
        io.BytesIO(z.read("Appraisal Export Layout - 8.0.34.xlsx")),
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

    # One-based inclusive byte ranges from Galveston's layout. Verify record lengths.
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
        199742,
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
        686244,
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
        202065,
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
        1094179,
        dict(pid=(1, 12), year=(13, 17), cd=(54, 63)),
    )
    return info


def main(src, root):
    root.mkdir(exist_ok=True)
    meta = {}
    cols = "GEOID PID LANDUSE VAL26IMP VAL26LAND VAL26TOT SECURE".split()
    for k, (size, h) in FILES.items():
        p = src / k
        require(p.stat().st_size == size and digest(p) == h, "Archive drift")
        with zipfile.ZipFile(p) as z, tempfile.TemporaryDirectory(dir=root) as t:
            require(
                len(set(z.namelist())) == len(z.filelist) and z.testzip() is None, "CRC"
            )
            meta[k] = dict(size=size, sha256=h, entries=len(z.filelist))
            if k == "gal.zip":
                meta.update(roll(z, root))
                continue
            z.extractall(t)
            path = next(Path(t).glob("*.dbf"))
            with path.open("rb") as f:
                require(int.from_bytes(f.read(8)[4:8], "little") == 190324, "DBF")
            if k == "parcels.zip":
                require(
                    (path.with_suffix(".shx").stat().st_size - 100) == 190324 * 8, "SHX"
                )
                a = pg.read_dataframe(
                    path.with_suffix(".shp"), columns=cols, use_arrow=True
                )
                require(len(a) == 190324 and a.crs.is_projected, "CRS or shape count")
                meta["crs"] = str(a.crs)
                g = a.geometry.to_numpy()
                tr = Transformer.from_crs(a.crs, 4326, always_xy=True).transform
                c = sh.centroid(g)
                a["x"], a["y"] = tr(sh.get_x(c), sh.get_y(c))
                w = sh.transform(g, tr, interleaved=False)
                w[~valid(g) | ~valid(w)] = None
                a["wkb"] = sh.to_wkb(w)
                pd.DataFrame(a.drop(columns="geometry")).to_parquet(
                    root / "gis.parquet", index=False, compression="zstd"
                )
            else:
                a = pg.read_dataframe(
                    path, columns=cols, use_arrow=True, read_geometry=False
                )
                require(len(a) == 190324, "Companion")
                a.to_parquet(root / "cross.parquet", index=False, compression="zstd")
            print(k, len(a), flush=True)
    (root / "source.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
