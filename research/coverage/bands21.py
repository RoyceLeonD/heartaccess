"""Evaluate joint interval coverage and exact paired route loss on new counties."""

from pathlib import Path
import sys, json
import numpy as np, pandas as pd
from scipy.spatial import cKDTree
from macomb03 import XY
from compare20 import (
    band,
    load,
    medoid,
    scale,
    ci,
    pick,
    spatial,
    combine,
    require,
    metrics,
    fit,
    decide,
)
from gate19 import consensus
from validate import DEST

METHODS = ["census", "geographic", "learned", "medoid", "joint", "prior"]
ST = {
    "06": "CA",
    "04": "AZ",
    "42": "PA",
    "17": "IL",
    "13": "GA",
    "48": "TX",
    "26": "MI",
}


def width(c, r):
    # Union length of equal-radius intervals, counting overlaps only once.
    return 2 * r + np.minimum(np.diff(np.sort(c, axis=1), axis=1), 2 * r[:, None]).sum(
        axis=1
    )


def score(v, r, base, j, near, sc, constants, shrink):
    ix = v.index.get_indexer(r.block_id)
    require((ix >= 0).all(), "Wrong controls")
    any_hit = {
        k: np.ones(len(r), bool)
        for k in [
            "base",
            "envelope",
            "split",
            "short",
            "centered",
            "narrow",
            "cap",
            "cap_centered",
        ]
    }
    out = pd.DataFrame(index=v.index)
    needs = np.zeros(len(r))
    for unit, k in zip(["seconds", "meters"], constants):
        widths = {n: [] for n in any_hit}
        for side in ["clinic", "accredited"]:
            col = side + "_" + unit
            c = v[col].to_numpy(float)
            truth = r[col].to_numpy(float)
            alt = (near < 1600) & (
                base[side + "_id"].to_numpy(int)[j]
                != v[side + "_id"].to_numpy(int)[:, None]
            )
            options = np.column_stack(
                [c, np.where(alt, base[col].to_numpy(float)[j], c[:, None])]
            )
            delta = np.min(np.abs(truth[:, None] - options[ix]), axis=1)
            radius = k * sc
            needs = np.maximum(needs, delta / radius[ix])
            lo = options.min(axis=1)
            hi = options.max(axis=1)
            for name in any_hit:
                d = np.ceil(
                    radius
                    * (
                        shrink
                        if name
                        in ["short", "centered", "narrow", "cap", "cap_centered"]
                        else 1.0
                    )
                )
                if name in ["cap", "cap_centered"] and unit == "meters":
                    d = np.minimum(d, np.ceil(25 * constants[0] * sc))
                if name in ["split", "short", "centered", "cap", "cap_centered"]:
                    w = width(options, d)
                    hit = (
                        delta <= d[ix]
                        if not name.endswith("centered")
                        else np.abs(truth - c[ix]) <= w[ix] / 2
                    )
                else:
                    l, h = (c, c) if name == "base" else (lo, hi)
                    w = h - l + 2 * d
                    hit = (truth >= l[ix] - d[ix]) & (truth <= h[ix] + d[ix])
                widths[name].append(w)
                any_hit[name] &= hit
                if name in ["short", "envelope", "cap"]:
                    out[name + "_" + col + "_miss"] = 100.0 * (
                        ~pd.Series(hit, index=r.block_id).groupby(level=0).all()
                    )
        for n, w in widths.items():
            out[n + "_" + unit] = np.mean(w, axis=0)
    for n, hit in any_hit.items():
        out[n] = 100.0 * pd.Series(hit, index=r.block_id).groupby(level=0).all()
    out["needed"] = pd.Series(needs, index=r.block_id).groupby(level=0).max()
    require(
        out.split.le(out.envelope).all()
        and out.short.le(out.narrow).all()
        and out.notna().all().all(),
        "Interval consistency",
    )
    return out


def cohort(folder, work, x, cal, factors):
    rows = []
    for name, u in x.groupby(x["info"].county):
        st = ST[u.index[0][:2]]
        a = pd.read_parquet(work / f"block/results/{st}.parquet").set_index("block_id")
        a = a[a.route_status.eq("both")]
        b = a.loc[u.index]
        xy = a[XY].to_numpy(float) * [0.085, 0.111]
        near, j = cKDTree(xy).query(xy[a.index.get_indexer(u.index)], k=10)
        competition = (
            (near < 1600)
            & (a[DEST].to_numpy(int)[j] != b[DEST].to_numpy(int)[:, None]).any(axis=2)
        ).any(axis=1)
        t, refs, _ = load(folder, name)
        t = t[t.block_id.isin(u.index)]
        old = pd.read_parquet(Path("p1/cache") / f"{st}.residential.parquet")
        require(
            not t.way.isin(old.way).any()
            and not u.index.str[:11].isin(old.block_id.str[:11]).any(),
            "Pass 01 overlap",
        )
        r = pd.read_parquet(folder / f"{st}_control_routes.parquet")
        r = r[r.status.eq(0) & r.region.eq(name) & r.block_id.isin(b.index)]
        require(
            len(r) == u["info"].controls.sum()
            and r.feature_id.is_unique
            and set(r.feature_id)
            == set(
                refs[
                    refs.route_status.eq("both") & refs.block_id.isin(b.index)
                ].feature_id
            ),
            "Support",
        )
        m = medoid(t).loc[b.index]
        g = spatial(t, b.index).loc[b.index]
        prev = pick(t, b)[0]
        pred = dict(
            census=b,
            learned=combine(b, m, u["info"].learned_use),
            medoid=m,
            geographic=g,
            joint=prev["joint"].loc[b.index],
            prior=prev["prior"].loc[b.index],
        )
        z = u["info"][["county", "units", "ways", "controls", "gap_m", "strict"]].copy()
        z["competition"] = competition
        data = {"info": z}
        for k, v in pred.items():
            e = metrics(v, r)
            for side in ["clinic", "accredited"]:
                diff = v.loc[r.block_id, side + "_seconds"].to_numpy(float) - r[
                    side + "_seconds"
                ].to_numpy(float)
                e[side + "_bias_s"] = (
                    pd.Series(diff, index=r.block_id).groupby(level=0).mean()
                )
            adj = factors.get(k, 1.0)
            data[k] = e.join(
                score(v, r, a, j, near, scale(u).to_numpy(float), band(cal, k), adj)
            )
        rows.append(pd.concat(data, axis=1))
    y = pd.concat(rows, verify_integrity=True)
    require(y.notna().all().all() and set(y.index) == set(x.index), "Missing")
    return y


def factor(s):
    # One order statistic from each development county. No adjustment on test data.
    n = len(s)
    k = int(np.ceil(0.9 * (n + 1)))
    require(k <= n, "Insufficient support")
    return float(np.sort(s)[k - 1])


def report(x):
    z = x["info"]
    out = dict(
        blocks=len(z),
        tracts=x.index.str[:11].nunique(),
        controls=int(z.controls.sum()),
        units=int(z.units.sum()),
        methods={},
    )
    for k in METHODS:
        v = x[k]
        out["methods"][k] = dict(
            means=v.mean().round(6).to_dict(),
            coverage=ci(v.short),
            cap_coverage=ci(v.cap),
            cap_minus={
                j: ci(v.cap - v[j]) for j in ["cap_centered", "envelope", "split"]
            },
            short_minus={
                j: ci(v.short - v[j])
                for j in ["centered", "envelope", "split", "narrow"]
            },
            loss_minus={
                j: ci(v.loss - x[j].loss)
                for j in ["census", "geographic", "joint", "learned", "prior", "medoid"]
                if k != j
            },
            wrong_minus_census=ci(v.any_wrong_pct - x.census.any_wrong_pct),
        )
    return out


def run(work, dest, stage):
    root = Path("p21")
    cal = pd.read_parquet("p20/contest/cal.parquet")
    train = pd.concat(
        [pd.read_parquet(f"p11/peer{i}.parquet") for i in [8, 9]], verify_integrity=True
    )
    if stage == "fit":
        old = pd.concat(
            [
                cohort(
                    Path("p19") / n,
                    work,
                    pd.read_parquet(f"p19/{n}/gate{i}.parquet"),
                    cal,
                    {},
                )
                for n, i in [("contest", 21), ("fresh", 22)]
            ],
            verify_integrity=True,
        )
        old.to_parquet(root / "dev.parquet", compression="zstd")
        pars = {
            k: {n: factor(s.needed) for n, s in old[k].groupby(old["info"].county)}
            for k in METHODS
        }
        print(pars)
        (dest / "fit.json").write_text(json.dumps(pars, indent=1) + "\n")
        return
    params = json.loads((dest / "fit.json").read_text())
    factors = {k: min(1.0, max(v.values())) for k, v in params.items()}
    d = root / stage
    a = decide(pd.read_parquet(d / "peer21.parquet"), fit(train))
    held = set(a.index.str[:5])
    for data in [
        train,
        cal,
        pd.read_parquet(root / "dev.parquet"),
        pd.read_parquet("p20/edges/model.parquet"),
        pd.read_parquet("p20/contest/model.parquet"),
    ]:
        require(held.isdisjoint(data.index.str[:5]), "Geography overlap")
    x = cohort(d, work, a, cal, factors)
    x.to_parquet(d / "scores.parquet", compression="zstd")
    z = x["info"]
    if stage in ["competing", "orange"]:
        require(z.competition.all(), "Competition")
    masks = {
        "all": z.units.gt(0),
        "near": z.gap_m.le(50),
        "far": z.gap_m.gt(50),
        "ordinary": ~z.competition,
        "competing": z.competition,
        "strict": z.strict,
    }
    for n in sorted(z.county.unique()):
        masks[n] = z.county.eq(n)
    out = {k: report(x[m]) for k, m in masks.items() if m.any()}
    (dest / stage / "scores.json").write_text(
        json.dumps(out, allow_nan=False, indent=1) + "\n"
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
