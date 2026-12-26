"""Non-owner projection of the Bell district's three exports."""

import io, sys, re, json, zipfile, tempfile, collections
from pathlib import Path
import pandas as pd, shapely as sh, pyogrio as pg
from pyproj import Transformer
from blocks import digest, require
from screen10 import valid

FILES = {
    "cond.xlsx": (
        244292843,
        "5a850ca5206a32fbc3ee2ffb259f8f6363e4039379fa68c79de43652ff905b50",
    ),
    "2026-Bell-County-Certified-Export-3.zip": (
        159531092,
        "4935a080132d88ef29d2097cc54ccdc3eba322631f74032ccc3acf7847b6bc79",
    ),
    "BellCAD_Shapefiles_20261130.rar": (
        70742902,
        "9a97f36b920021bdbecf1dd9bbfaf6fcde99be3af279b4e3da520715bd7da1d5",
    ),
}


def sheets(z):
    import xml.etree.ElementTree as et

    n = 0
    keys = "A B C E F L M P S T AE AF AG".split()
    for _, e in et.iterparse(z.open("xl/worksheets/sheet1.xml")):
        if e.tag.endswith("}dimension"):
            require(e.attrib["ref"] == "A1:AG195160", "Inventory")
        if not e.tag.endswith("}row"):
            continue
        n += 1
        require(int(e.attrib["r"]) == n, "Gap")
        d = {c.attrib["r"][: -len(str(n))]: (c[0].text or "") for c in e if len(c)}
        v = [d.get(k, "") for k in keys]
        if n == 1:
            require(
                v
                == "id prop_id prop_type_cd state_cd state_cd_desc Situs_Addr living_area yr_blt imprv_hstd_val imprv_non_hstd_val prop_val_yr DataType DataDate".split(),
                "Layout",
            )
        else:
            hit = re.search(r"\bTX[ ,]+(7[0-9]{4})(?:-[0-9]{4})?\s*$", v[5])
            v[5] = hit[1] if hit else ""
            yield v
        e.clear()
    require(n == 195160, "Rows")


def tab(z, name, cols, expected, meta):
    f = z.open(next(x for x in z.namelist() if x.endswith("/external" + name + ".tab")))
    head = f.readline().rstrip(b"\r\n").decode().lower().split("\t")
    ix = [head.index(x) for x in cols.split("|")]
    counts = collections.Counter()
    for raw in f:
        fields = raw.rstrip(b"\r\n").split(b"\t")
        counts[len(fields)] += 1
        if len(fields) == len(head):
            yield tuple(fields[i].decode("latin1").strip() for i in ix)
    require(counts == expected, "Line inventory")
    meta[name] = dict(counts)


def run(src, root):
    import libarchive

    root.mkdir(exist_ok=True, parents=True)
    meta = {}
    for k, (size, h) in FILES.items():
        p = src / k
        require(p.stat().st_size == size and digest(p) == h, "Drift")
        meta[k] = dict(size=size, sha256=h)
        if k.endswith(".rar"):
            with tempfile.TemporaryDirectory(dir=root) as tmp, libarchive.file_reader(
                str(p)
            ) as r:
                names = []
                for x in r:
                    names.append(x.pathname)
                    if x.pathname in [
                        "Parcels" + e for e in [".shp", ".shx", ".dbf", ".prj", ".cpg"]
                    ]:
                        with (Path(tmp) / x.pathname).open("xb") as f:
                            for b in x.get_blocks():
                                f.write(b)
                    else:
                        for b in x.get_blocks():
                            pass
                require(
                    len(set(names)) == len(names)
                    and sum(n.lower().endswith(".shp") for n in names) == 20,
                    "Shape inventory",
                )
                meta["members"] = len(names)
                with (Path(tmp) / "Parcels.dbf").open("rb") as f:
                    require(int.from_bytes(f.read(8)[4:8], "little") == 170881, "DBF")
                require(
                    (Path(tmp) / "Parcels.shx").stat().st_size == 100 + 170881 * 8,
                    "SHX",
                )
                a = pg.read_dataframe(
                    Path(tmp) / "Parcels.shp",
                    columns=["PROP_ID", "GEO_ID", "GlobalID", "DATE_", "ADDITIONAL"],
                    use_arrow=True,
                )
                require(len(a) == 170881 and a.crs.to_epsg() == 2277, "CRS")
                g = a.geometry.to_numpy()
                tr = Transformer.from_crs(a.crs, 4326, always_xy=True).transform
                c = sh.centroid(g)
                a["x"], a["y"] = tr(sh.get_x(c), sh.get_y(c))
                w = sh.transform(g, tr, interleaved=False)
                w[~valid(g) | ~valid(w)] = None
                a["wkb"] = sh.to_wkb(w)
                a["extra"] = a.pop("ADDITIONAL").notna()
                pd.DataFrame(a.drop(columns="geometry")).to_parquet(
                    root / "gis.parquet", compression="zstd", index=False
                )
        else:
            with zipfile.ZipFile(p) as z:
                require(
                    len(z.filelist) == len(set(z.namelist())) and z.testzip() is None,
                    "CRC",
                )
                if k.endswith(".xlsx"):
                    a = pd.DataFrame.from_records(
                        sheets(z),
                        columns="id pid type code desc zip area built hs nh year status date".split(),
                    )
                    a.to_parquet(root / "cond.parquet", compression="zstd", index=False)
                else:
                    for n, fields, cols, widths in [
                        (
                            "nal",
                            "parcel id|strap|parcel use cd|use cd desc|bldg heat area|year_built|building_value",
                            "pid strap code desc area built value",
                            {108: 167065, 3: 7, 106: 7, 109: 5},
                        ),
                        (
                            "bldsar",
                            "parcel_id|strap|ba_cd|cd_dscr|bld_num|act_area|dpr_val",
                            "pid strap kind desc num area value",
                            {9: 736025},
                        ),
                    ]:
                        a = pd.DataFrame.from_records(
                            tab(z, n, fields, widths, meta), columns=cols.split()
                        )
                        a.to_parquet(
                            root / (n + ".parquet"), compression="zstd", index=False
                        )
        print(k, flush=True)
    (root / "source.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
