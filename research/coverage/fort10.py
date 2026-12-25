"""Read only the needed columns from Fort Bend CAD certified GIS and December exports."""

import io
import json
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import pyogrio as pg
import shapely as sh
from blocks import digest, require

FILES = {
    "cert": ("07/FBCAD2026CertifiedGISData-ParcelsShapefiles.zip", 434376405),
    "res": ("12/12-1WebsiteResidentialSegs.zip", 66469650),
    "props": ("12/December-2026-Property-Data-Export.zip", 161870329),
}
BASE = "https://www.fbcad.org/wp-content/uploads/2026/"
GIS = {
    "CamaSummary": (
        "CamaSummary.gdb",
        "UID CAD_Reference_Number Property_Number Improvement_Value Year_Built Total_Living_Area_SqFT Land_State_Code Building_SPTB_Code Building_Class",
    ),
    "Tier1Lot": (
        "ParcelFramework.gdb",
        "XREFOFLOT PARCELTYPE OWNERSHIPTYPE SITUS_STATE SITUS_ZIP RNUMBER",
    ),
}
FIELDS = {
    "Property": "RecordType PropertyID QuickRefID PropertyNumber CurrImprovmentValue SquareFootage SitusState SitusZip",
    "Improvement": "RecordType PropertyID QuickRefID PropertyNumber InstanceID Type Description StateCode Sequence ImpValue",
    "res": "vwPropertyGeneral_AdHocTaxYear PropertyStatusCode QuickRefID PropertyNumber PropertyTypeCode PropertyID InstanceID cama_TSGRSeg_AdHocTaxYear NodeID fActYear fArea fBedrooms fPercentComplete fSegClass fSegType",
}


def single(z, ending):
    paths = [n for n in z.namelist() if n.endswith(ending)]
    require(len(paths) == 1, "Expected one member")
    return paths[0]


def export(z, kind, root):
    name = single(z, ".csv" if kind == "res" else ".txt")
    with z.open(name) as f:
        a = pd.read_csv(
            f,
            dtype=str,
            usecols=FIELDS[kind].split(),
            encoding="utf-8-sig" if kind == "res" else "latin1",
            keep_default_na=False,
            skip_blank_lines=False,
        )
    print(kind, len(a), flush=True)
    a.to_parquet(root / (kind + ".parquet"), index=False, compression="zstd")
    return len(a)


def run(root):
    meta = {}
    for name, (url, n) in FILES.items():
        p = root / (name + ".zip")
        require(p.stat().st_size == n, "Short file")
        meta[name] = dict(url=BASE + url, bytes=n, sha256=digest(p))
        with zipfile.ZipFile(p) as z:
            require(
                z.testzip() is None and len(z.namelist()) == len(set(z.namelist())),
                "Zip error",
            )
            meta[name]["members"] = len(z.namelist())
            if name == "cert":
                for layer, (gdb, cols) in GIS.items():
                    with tempfile.TemporaryDirectory(dir=root) as d:
                        out = Path(d) / gdb
                        out.mkdir()
                        for f in z.namelist():
                            if "/" + gdb + "/" in f and not f.endswith("/"):
                                (out / Path(f).name).write_bytes(z.read(f))
                        info = pg.read_info(out, layer=layer)
                        a = pg.read_dataframe(
                            out,
                            layer=layer,
                            columns=cols.split(),
                            use_arrow=False,
                            fid_as_index=True,
                        )
                        count = struct.unpack(
                            "<I", z.open(single(z, "/" + layer + ".dbf")).read(8)[4:]
                        )[0]
                        shp = (
                            z.getinfo(single(z, "/" + layer + ".shx")).file_size - 100
                        ) // 8
                        print(layer, len(a), info["features"], count, shp, flush=True)
                        require(
                            a.index.is_unique
                            and a.crs.to_epsg() == 2278
                            and len(a) == info["features"] == count == shp,
                            "GIS totals",
                        )
                        meta[name][layer] = dict(rows=len(a), dbf=count, shx=shp)
                        a["wkb"] = sh.to_wkb(a.geometry.to_numpy())
                        pd.DataFrame(a.drop(columns="geometry")).to_parquet(
                            root / (layer + ".parquet"), compression="zstd"
                        )
                        del a
            elif name == "res":
                meta[name]["rows"] = export(z, name, root)
            else:
                for k in ["Property", "Improvement"]:
                    with zipfile.ZipFile(
                        io.BytesIO(z.read(single(z, " - " + k + ".zip")))
                    ) as nested:
                        meta[name][k] = export(nested, k, root)
    (root / "sources.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
