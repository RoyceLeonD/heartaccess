"""One withheld building per block before observing outcomes. No transfer across lots."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, SNAPSHOT, require
from destination04 import eligibility
from geography import spatial
from grid07 import cells, released
from grid08 import compare, total
from interval05 import medoid
from macomb03 import XY
from model02 import errors
from model07 import ci
from validate import DRIVES, MILES


def grid_check(a, work, dest, state, region, fips, parcels):
    g = released(work, state)
    path = ROOT / "datasets/access/grid" / SNAPSHOT / f"zip/{region}.csv"
    rows = pd.read_csv(path, dtype={"zcta": str})
    t = rows[rows.state.eq(state) & rows.sample_cells.gt(0)].set_index("zcta")
    require(
        g.groupby("zcta").size().eq(t.sample_cells).all()
        and g.route_status.eq("both")
        .groupby(g.zcta)
        .sum()
        .eq(t.accredited_routes)
        .all(),
        "Grid mismatch",
    )
    p = cells(a[a.status.eq(0)])
    out = []
    for k, f in g[g.route_status.eq("both") & g.zcta.isin(a.zcta)].groupby("zcta"):
        out.append(dict(zcta=k, **compare(f, p[p.zcta.eq(k)], {fips})))
    results = pd.DataFrame(out)
    results.to_csv(dest / f"{parcels}_building_cells.csv", index=False)
    return total(results)


def sample(a):
    require(a.key.is_unique and a.way.is_unique, "Duplicate")
    x = a.copy()
    x["rank"] = x.key.map(lambda k: hashlib.sha256(("ha09-obs/" + k).encode()).digest())
    return (
        x.sort_values("rank")
        .drop_duplicates("block_id")
        .drop(columns="rank")
        .set_index("block_id")
    )


def stats(e):
    v = e["same_lot"]
    out = dict(blocks=len(v), tracts=v.index.str[:11].nunique(), methods={})
    for k, w in e.items():
        d = v - w
        x = d.accredited_s.groupby(d.index.str[:11]).mean()
        out["methods"][k] = dict(
            mean=w.mean().round(6).to_dict(),
            same_minus={c: ci(d[c]) for c in d},
            lower_higher=[int(x.lt(0).sum()), int(x.gt(0).sum())],
        )
    return out


def run(root, work, dest):
    state, region, fips, parcels = (
        ("PA", "middle-atlantic", "42049", "erie")
        if root.name == "pa"
        else ("TX", "west-south-central", "48157", "fortbend")
    )
    b = pd.read_parquet(work / f"block/results/{state}.parquet").set_index("block_id")
    a = pd.read_parquet(root / "ways.parquet")
    s = pd.read_parquet(root / f"{parcels}.parquet")
    z = {"grid": grid_check(a, work, dest, state, region, fips, parcels)}
    r = sample(a)
    p = s.set_index("key").loc[r.key].reset_index().set_index("block_id")
    require(r.index.equals(p.index), "Support")
    t = s[s.block_id.isin(r.index) & ~s.key.isin(r.key)].copy()
    t["way"] = t.key
    n = t.groupby("block_id").status
    f = t[n.transform("max").eq(0) & n.transform("size").ge(3)].copy()
    for col in DRIVES[:2] + MILES:
        f[col] = f[col].astype("int64")
    q = eligibility(f)
    orig = b.loc[r.index]
    both = r.status.eq(0) & p.status.eq(0) & orig.route_status.eq("both")
    separate = (
        np.linalg.norm(r[XY].to_numpy(dtype=float) - p[XY].to_numpy(), axis=1) > 63
    )
    z.update(
        sample=len(r),
        reference_pairs=int(r.status.eq(0).sum()),
        centroid_pairs=int(p.status.eq(0).sum()),
        base_pairs=int(orig.route_status.eq("both").sum()),
        base_missing=int(orig.route_status.ne("both").sum()),
        missing_reference_paired=int(
            (orig.route_status.ne("both") & r.status.eq(0)).sum()
        ),
        missing_both_proxies=int(
            (orig.route_status.ne("both") & r.status.eq(0) & p.status.eq(0)).sum()
        ),
    )
    idx = q.index.intersection(r.index[both & separate])
    require(len(idx) > 0, "Empty comparison")
    strict = idx.intersection(q.index[q.size_ok & q.spread_ok & q.unanimous])
    test = r.loc[idx].reset_index()
    for k in ["clinic", "accredited"]:
        test[k] = test[k + "_seconds"].astype(float) / 60
        test[k + "_miles"] = test[k + "_meters"].astype(float) / 1609.344
    test["extra"] = test.accredited - test.clinic
    methods = dict(
        census=b.loc[idx],
        geographic=spatial(f, idx),
        medoid=medoid(f[f.block_id.isin(idx)]),
        same_lot=p.loc[idx],
    )
    e = {k: errors(m, test) for k, m in methods.items()}
    pd.concat(e, axis=1).to_parquet(root / "lot_errors.parquet", compression="zstd")
    z["all"] = stats(e)
    for tag, ix in [
        ("strict", strict),
        ("near", idx[b.loc[idx].road_gap_m.le(50)]),
        ("far", idx[b.loc[idx].road_gap_m.gt(50)]),
    ]:
        if len(ix):
            z[tag] = stats({k: m.loc[ix] for k, m in e.items()})
    (dest / f"{parcels}_withheld.json").write_text(
        json.dumps(z, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
