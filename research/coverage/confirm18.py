"""Test stronger roll concordance, overlap and cross-vintage stability without rerouting."""

import sys, json
from pathlib import Path
import pandas as pd
import numpy as np
import shapely as sh
from blocks import ROOT, SNAPSHOT, require
from grid07 import cells, CELLS
from screen13 import num
from county11 import load
from macomb03 import XY


def run(folder, dest):
    root = folder / "p18"
    p, i, d = [
        pd.read_parquet(root / (k + ".parquet"))
        for k in ["property", "improvement", "detail"]
    ]
    d = d[d.kind.eq("MA")]
    a, g = load(root, "april")
    old = pd.read_parquet(
        ROOT
        / "build/research"
        / SNAPSHOT
        / "parcels/state=TX/source=787/part-000.parquet"
    )
    _, hit = sh.STRtree(g).query(
        sh.points(old.longitude.astype(float), old.latitude.astype(float)),
        predicate="intersects",
    )

    def singleton(x, k):
        return x.loc[~x[k].duplicated(False)].set_index(k)

    p, i, d = map(lambda x: singleton(x, "pid"), (p, i, d))
    earlier = singleton(a.reset_index(), "PROP_ID")
    summary = {}
    for tag, path in [("august", "brazos"), ("april", "secondary/april_only")]:
        x = pd.read_parquet(root / (path + ".parquet")).set_index("PROP_ID")
        v = num(p.loc[x.index, "hs"]) + num(p.loc[x.index, "other"])
        va = earlier.loc[x.index, "Imprv_Val"]
        require(v.eq(va if tag == "april" else x.Imprv_Val).all(), "Wrong export")
        main = x.living_are.eq(num(d.loc[x.index, "area"]))
        imp = v.eq(num(i.loc[x.index, "value"]))
        overlap = earlier.loc[x.index, "index"].isin(hit)
        if tag == "april":
            require((imp & main & v.ne(x.Imprv_Val)).all(), "April evidence")
        exact = main & imp & ~overlap
        keep = x[exact & x.status.eq(0)]
        r = old.merge(
            pd.read_parquet(
                ROOT
                / "build/research"
                / SNAPSHOT
                / "access/parcels/state=TX/source=787/part-000.parquet"
            ),
            on="feature_id",
            validate="1:1",
        )
        r = r[r.route_status.eq("both")].copy()
        r[XY] = np.rint(r[["longitude", "latitude"]].to_numpy(float) * 1e6).astype(
            "int32"
        )

        def support(a):
            return pd.MultiIndex.from_frame(cells(a)[["zcta", *CELLS]]).unique()

        released = support(r)

        def metrics(a):
            add = support(a)
            return dict(
                pairs=len(a),
                cells=len(add),
                new_cells=len(add.difference(released)),
                would_lose=len(released.difference(add)),
                near50=int(a.road_gap_m.le(50).sum()),
                overlap_grid=a.zcta[a.zcta.isin(["77859", "77866"])]
                .value_counts()
                .to_dict(),
            )

        strictest = keep[keep.Imprv_Val.eq(va.loc[keep.index])]
        if tag == "august":
            eligible = x[exact & x.Imprv_Val.eq(va)]
            eligible.to_parquet(root / "corroborated.parquet", compression="zstd")
        summary[tag] = dict(
            strong=metrics(keep),
            both_dates=metrics(strictest),
            both_dates_status=x[exact & x.Imprv_Val.eq(va)]
            .status.value_counts()
            .to_dict(),
            records=len(x),
            main_area_agrees=int(main.sum()),
            improvement_agrees=int(imp.sum()),
            both_maps_value=int((v.eq(va) & v.eq(x.Imprv_Val)).sum()),
            earlier_intersection=int(overlap.sum()),
            strict_rows=int(exact.sum()),
            strict_pairs=len(keep),
            strict_cells=len(cells(keep).drop_duplicates(["zcta", *CELLS])),
            strict_near=int(keep.road_gap_m.le(50).sum()),
            missing_edit=int(x.last_edi_1.isna().sum()),
        )
    (dest / "confirm.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
