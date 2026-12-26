"""Audit held-out coverage, Census fallbacks, duplicates, and grid displacement."""

from pathlib import Path
import pandas as pd, numpy as np, json, sys
from grid07 import cells, released, CELLS, XY
from grid08 import compare, total
from blocks import require, ROOT, SNAPSHOT
from check19 import metrics
from bands21 import ST, ci, METHODS


def audit(folder, work, dest):
    root = folder / "p21"
    trial = pd.read_parquet(root / "mont.parquet")
    require(
        all(
            trial[k].is_unique
            for k in ["key", "secondary", "PARCEL_ID", "OBJECTID", "old_row"]
        )
        and not trial.duplicated(XY).any(),
        "Duplicate",
    )
    require(
        trial[["county_ok", "zip_ok", "block_ok", "pass_screen", "postal"]].all().all()
        and not trial.prior.any()
        and trial.block_id.str.startswith("48339").all(),
        "Geography",
    )
    for n in [
        "p20/smith",
        "p19/gregg",
        "p19/vintage/vintage",
        "p18/brazos",
        "p18/secondary/april_only",
        "p1/cache/parcel/trial-parcels",
        "p5/tcad",
        "p6/ep",
        "p7/travis_union",
        "p10/fortbend",
        "p13/nueces",
        "p14/dual/tarrant",
        "p14/jc/jefferson_tx",
        "p15/expanded/brazoria",
        "p16/lub/lubbock",
        "p16/cameron",
        "p17/additional",
        "p17/bell/additional",
    ]:
        earlier = pd.read_parquet(folder / (n + ".parquet"), columns=XY)
        require(not len(trial.merge(earlier, on=XY)), "Repeated coordinates")

    z = {"prior_intersections": 0}
    base = pd.read_parquet(work / "block/results/TX.parquet").set_index("block_id")
    paired = trial[trial.status.eq(0)]
    missing = paired[paired.block_id.map(base.route_status).ne("both")]
    z.update(paired_in_missing=len(missing), missing_blocks=missing.block_id.nunique())
    g = released(work, "TX")
    pub = pd.read_csv(
        ROOT / f"datasets/access/grid/{SNAPSHOT}/zip/west-south-central.csv",
        dtype={"zcta": str},
    )
    pub = pub[pub.state.eq("TX") & pub.sample_cells.gt(0)].set_index("zcta")
    require(
        g.groupby("zcta").size().eq(pub.sample_cells).all()
        and g.route_status.eq("both")
        .groupby(g.zcta)
        .sum()
        .eq(pub.accredited_routes)
        .all(),
        "Published grid",
    )
    g = g[g.zcta.isin(trial.zcta) & g.route_status.eq("both")]
    v = cells(paired[paired.zcta.isin(g.zcta)])
    keys = ["zcta", *CELLS]
    union = pd.MultiIndex.from_frame(g[keys]).union(
        pd.MultiIndex.from_frame(v[keys]).unique()
    )
    check = pd.DataFrame(
        [
            dict(zcta=k, **compare(f, v[v.zcta.eq(k)], {"48339"}))
            for k, f in g.groupby("zcta")
        ]
    )
    pd.testing.assert_frame_equal(
        pd.read_csv(dest / "mont_cells.csv", dtype={"zcta": str}), check
    )
    z.update(grid=total(check), union_support=len(union))
    whole = set()
    for label in ["fresh", "competing", "orange", "reserve"]:
        p = root / label
        y = pd.read_parquet(
            p / ("anchor.parquet" if label == "reserve" else "scores.parquet")
        )
        require(whole.isdisjoint(y.index.str[:5]), "Test county overlap")
        whole.update(y.index.str[:5])
        results = {}
        fallback = []
        for name, u in y.groupby(y["info"].county):
            st = ST[u.index[0][:2]]
            t = pd.read_parquet(p / f"{st}_control_routes.parquet")
            t = t[t.region.eq(name)]
            m = json.loads((p / f"{name}.json").read_text())
            r = t[t.status.eq(0)].copy()
            require(
                len(t) == m["controls"]
                and t.feature_id.is_unique
                and u["info"].controls.sum() == r.block_id.isin(u.index).sum(),
                "Linkage",
            )
            b = pd.read_parquet(work / f"block/results/{st}.parquet").set_index(
                "block_id"
            )
            f = metrics(b, r)
            require(
                np.allclose(
                    f.loc[u.index].astype(float), u.census[f.columns].astype(float)
                ),
                "Census replay",
            )
            fallback.append(f)
            results[name] = dict(
                meta=m,
                status=t.status.value_counts().to_dict(),
                assessed=len(f),
                supported=len(u),
            )
        full = pd.concat(fallback, verify_integrity=True)
        z[label] = dict(
            inventory=results, assessed=len(full), supported=len(y), fallback={}
        )
        for k in METHODS + (["anchor"] if label == "reserve" else []):
            f = full.astype(float).copy()
            f.loc[y.index] = y[k][full.columns].astype(float)
            z[label]["fallback"][k] = dict(
                means=f.mean().to_dict(), delta_loss=ci(f.loss - full.loss)
            )
    (dest / "audit.json").write_text(json.dumps(z, indent=1, allow_nan=False) + "\n")


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
