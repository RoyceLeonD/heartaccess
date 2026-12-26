"""Verify the prior tax year and project only identity, use, situs ZIP and valuation."""

import sys, zipfile
from pathlib import Path
import pandas as pd, openpyxl
from blocks import require, digest


def run(p, root):
    require(
        p.stat().st_size == 10358748
        and digest(p)
        == "3acc8b93ff1ec3d188aad56c2dacfe9ead72f23b5b07dbd06d4734d1ae539b13",
        "Wrong source",
    )
    with zipfile.ZipFile(p) as z:
        require(z.testzip() is None, "CRC")
    book = openpyxl.load_workbook(p, read_only=True, data_only=True)
    require(
        any(
            str(r[0]).strip() == "where pv.prop_val_yr = 2025"
            for r in book["Query"].values
        ),
        "Tax year",
    )
    t = book["Gregg_CamaData_2025"]
    require((t.max_row, t.max_column) == (63068, 30), "Dimensions")
    data = t.values
    header = next(data)
    ix = [
        header.index(k)
        for k in "prop_type_cd prop_id situs_zip imprv_hstd_val imprv_non_hstd_val".split()
    ]
    a = pd.DataFrame(
        [[str(r[i]).strip() if r[i] != None else "" for i in ix] for r in data],
        columns=["kind", "pid", "zip", "hs", "other"],
    )
    require(len(a) == 63067, "Row count")
    a.to_parquet(root / "cama.parquet", compression="zstd", index=False)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
