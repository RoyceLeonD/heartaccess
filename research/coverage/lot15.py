"""Conservative subset of the expansion, using only explicitly typed and dated lots."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import ROUTE_DTYPE, require, verify_network
from county11 import load
from macomb03 import route
from orleans08 import exclusive
from paired10 import grid_check


def typed(a):
    return (
        a.LEGALTYPE.eq("LOT")
        & a.SUBTYPECOD.eq(0)
        & pd.to_datetime(a.DATE_MOD).between("1900-01-01", "2026-06-09")
    )


def run(root, work, dest):
    verify_network(work, "texas")
    a = pd.read_parquet(root / "expanded/brazoria.parquet")
    s = a[typed(a)]
    first = pd.read_parquet(root / "brazoria.parquet")
    z = dict(start=len(a), september=len(s))
    for n in ("june", "diss"):
        d, g = load(root, n)
        d = d.rename(columns={"PARCELS_PI": "PID"})
        if n == "june":
            d = d[typed(d)]
            s = s[s.key.isin(d.PID)]
            t = d.set_index("PID").loc[s.key]
            require(s.GlobalID.tolist() == t.GlobalID.tolist(), "Global ID")
            s = s[s.DATE_MOD.eq(t.DATE_MOD.to_numpy())]
            z["dated_both"] = len(s)
        ids = s.key.map(
            pd.Series(d.index, index=d.PID)[lambda v: ~v.index.duplicated(False)]
        )
        require(ids.notna().all(), "Duplicate")
        s = s[exclusive(g, s, ids.to_numpy(dtype=int))]
        z[n + "_exclusive"] = len(s)
        del d, g
    s = s.reset_index(drop=True)
    fields = list(ROUTE_DTYPE.names)
    v = route(work, root, s.drop(columns=fields), z, "TX")
    require(v[fields].equals(s[fields]), "Changed primary")
    v.to_parquet(root / "lot.parquet", compression="zstd", index=False)
    p = v[v.status.eq(0)]
    z.update(
        rows=len(v),
        status=v.status.value_counts().to_dict(),
        near=int(p.road_gap_m.le(50).sum()),
        gap=p.road_gap_m.quantile([0.5, 0.95]).tolist(),
        blocks=v.block_id.nunique(),
        areas=v.zcta.nunique(),
        strict_pairs=int(p.key.isin(first.key).sum()),
        added_pairs=int((~p.key.isin(first.key)).sum()),
    )
    z["grid"] = grid_check(v, work, dest, "TX", "west-south-central", "48039", "lot")
    (dest / "lot_building_cells.csv").rename(dest / "lot_cells.csv")
    z["ways"] = int(pd.read_parquet(root / "ways.parquet").key.isin(v.key).sum())
    (dest / "lot.json").write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
