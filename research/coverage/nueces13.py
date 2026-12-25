"""Project the official rolls in memory. Preserve only non-owner fields."""

import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pandas as pd
import pyogrio as pg
import shapely as sh
from blocks import digest, require

BASE = "https://nuecescad.net/wp-content/uploads/2026/"
INPUTS = {
    "04": (
        "04/Export-Layout-Files-8.0.33.zip",
        2223825,
        "131f528a2c44337004cec1868a2d0c3fc65bc40ab3e634a2f7ed1b38c677f165",
    ),
    "10": (
        "10/Certified-Public-Export-2026.zip",
        174554819,
        "def85dadcee4e4eac83bda8fa4f496fa38625132b8fcaee24d0a2807383fcfff",
    ),
    "gis08": (
        "08/NCAD_Parcels_260727.zip",
        63899141,
        "fee5b33737723faadbfbb22e8518de848db3b7fc0fd50f37e3244b602f042060",
    ),
    "gis10": (
        "10/NCAD_Parcels_261006.zip",
        64082389,
        "fd724fd678f1b0cbb0ab281bdea6a2f65f6b4444925792213030dabd6cb5a9b8",
    ),
}
GIS = [
    "OBJECTID",
    "TAXID",
    "PROP_ID",
    "GlobalID",
    "prop_val_y",
    "prop_type_",
    "geo_id",
    "simple_geo",
    "prop_id_1",
    "state_cd",
    "imprv_type",
    "yr_blt",
    "sup_num",
]
PREFIX = "2026-10-09_001371_APPRAISAL_"


def gis(p, k, root):
    a = pg.read_dataframe(p, columns=GIS, use_arrow=True)
    require(
        a.crs.to_epsg() == 2279
        and a.OBJECTID.is_unique
        and a.GlobalID.is_unique
        and len(a) == pg.read_info(p)["features"],
        "GIS count",
    )
    b = pd.DataFrame(a[GIS])
    b["wkb"] = sh.to_wkb(a.geometry.to_numpy())
    b.to_parquet(root / (k + ".parquet"), index=False, compression="zstd")
    return len(b)


def roll(z, root):
    header = z.read(PREFIX + "HEADER.TXT")
    require(header[56:64] == b"20260000" and b"Certified Public" in header, "Header")
    pdf = z.read("2026 - Transfer Tape Totals.pdf")
    txt = subprocess.run(
        ["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True, check=True
    ).stdout.decode()
    advertised = {
        k: int(n.replace(",", ""))
        for k, n in re.findall(
            r"^(\S+) - [^\n]+\nTotal Property Count:\s+([0-9,]+)", txt, re.M
        )
    }
    require(advertised["GNU"] == 213253 and len(advertised) == 72, "Advertised totals")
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
        149007,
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
        660180,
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
        213286,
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
        1538638,
        dict(pid=(1, 12), year=(13, 17), cd=(54, 63)),
    )
    return info


def run(src, root):
    out = {}
    for k, (url, size, h) in INPUTS.items():
        p = src / (k + ".zip")
        require(p.stat().st_size == size and digest(p) == h, k)
        with zipfile.ZipFile(p) as z:
            require(
                len(set(z.namelist())) == len(z.namelist()) and z.testzip() is None,
                "ZIP",
            )
            out[k] = dict(
                url=BASE + url, size=size, sha256=h, members=len(z.namelist())
            )
            if k.startswith("gis"):
                out[k]["n"] = gis(p, k, root)
            if k == "10":
                out[k].update(roll(z, root))
        print(k, flush=True)
    (root / "source.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
