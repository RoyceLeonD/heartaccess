"""Frozen sparse switch. Tract bootstrap and interval tails on held-out geography."""

from bands21 import (
    Path,
    sys,
    json,
    pd,
    np,
    load,
    ci,
    fit,
    decide,
    scale,
    band,
    pick,
    combine,
    medoid,
    metrics,
    spatial,
    cKDTree,
    require,
    XY,
    DEST,
    width,
    ST,
    METHODS,
)
from holdout22 import GROUPS

ST = {**ST, "21": "KY"}


def sparse(ways, units):
    return 2 * ways < units


def tails(v, r, base, j, near, sc, constants):
    ix = v.index.get_indexer(r.block_id)
    require((ix >= 0).all(), "Unmatched block")
    out = pd.DataFrame(index=v.index)
    for unit, k in zip(["seconds", "meters"], constants):
        lengths = []
        spans = []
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
            d = np.ceil(k * sc)
            lo = options.min(axis=1) - d
            hi = options.max(axis=1) + d
            lengths.append(width(options, d))
            spans.append(hi - lo)
            miss = np.min(np.abs(truth[:, None] - options[ix]), axis=1) > d[ix]
            for name, z in [
                ("low", truth < lo[ix]),
                ("high", truth > hi[ix]),
                ("miss", miss),
            ]:
                out[name + "_" + col] = (
                    100.0 * pd.Series(z, index=r.block_id).groupby(level=0).any()
                )
            out["bias_" + col] = (
                pd.Series(c[ix] - truth, index=r.block_id).groupby(level=0).mean()
            )
        out["width_" + unit] = np.mean(lengths, axis=0)
        out["envelope_" + unit] = np.mean(spans, axis=0)
    out["hit"] = 100 - out.filter(regex="^miss_").max(axis=1)
    out["envelope"] = 100 - out.filter(regex="^(low|high)_").max(axis=1)
    require(
        out.hit.le(out.envelope).all()
        and out.width_meters.le(out.envelope_meters).all(),
        "Split inconsistency",
    )
    return out


def cohort(folder, work, x, cal):
    rows = []
    fallback = []
    availability = {}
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
        z["sparse"] = sparse(z.ways, z.units)
        full = pd.read_parquet(folder / f"{st}_control_routes.parquet")
        full = full[full.region.eq(name)]
        require(
            full.feature_id.is_unique and len(full) == len(refs), "Control inventory"
        )
        f = metrics(a, full[full.status.eq(0)])
        fallback.append(f)
        availability[name] = dict(
            status=full.status.value_counts().to_dict(),
            assessed=len(f),
            supported=len(b),
            support_controls=len(r),
        )
        for k, v in pred.items():
            data[k] = metrics(v, r).join(
                tails(v, r, a, j, near, scale(u).to_numpy(float), band(cal, k))
            )
        data["switch"] = data["learned"].where(z["sparse"], data["joint"], axis=0)
        require(
            data["switch"].any_wrong_pct.eq(data["census"].any_wrong_pct).all(),
            "Endpoint change",
        )
        rows.append(pd.concat(data, axis=1))
    x = pd.concat(rows, verify_integrity=True)
    f = pd.concat(fallback, verify_integrity=True)
    require(
        x.notna().all().all() and set(x.index) == set(x.index.intersection(f.index)),
        "Missing",
    )
    require(
        np.allclose(f.loc[x.index].astype(float), x.census[f.columns].astype(float)),
        "Replay",
    )
    return x, f, availability


def report(x, target):
    z = x["info"]
    out = dict(
        n=len(x),
        tracts=x.index.str[:11].nunique(),
        controls=int(z.controls.sum()),
        units=int(z.units.sum()),
        methods={},
    )
    for k in METHODS + [target]:
        y = x[k]
        out["methods"][k] = dict(
            means=y.mean().round(6).to_dict(),
            candidate_minus_loss=ci(x[target].loss - y.loss),
            hit_ci=ci(y.hit),
            split_minus=ci(y.hit - y.envelope),
            width_minus=ci(y.width_meters - y.envelope_meters),
        )
    return out


def run(work, dest, stage):
    d = Path("p22") / stage
    train = pd.concat(
        [pd.read_parquet(f"p11/peer{i}.parquet") for i in [8, 9]], verify_integrity=True
    )
    cal = pd.read_parquet("p20/contest/cal.parquet")
    a = decide(pd.read_parquet(d / "peer22.parquet"), fit(train))
    held = set(a.index.str[:5])
    require(held == {v[0] for v in GROUPS[stage].values()}, "Missing county")
    for old in [
        train,
        cal,
        *[
            pd.read_parquet(k + ".parquet")
            for k in [
                "p20/edges/model",
                "p20/contest/model",
                "p21/dev",
                "p21/fresh/scores",
                "p21/competing/scores",
                "p21/orange/scores",
                "p21/reserve/anchor",
            ]
        ],
    ]:
        require(held.isdisjoint(old.index.str[:5]), "Prior geography overlap")
    x, f, avail = cohort(d, work, a, cal)
    z = x["info"]
    masks = {
        "all": z.units.gt(0),
        "ordinary": ~z.competition,
        "competing": z.competition,
        "near": z.gap_m.le(50),
        "far": z.gap_m.gt(50),
        "sparse": z["sparse"],
        "dense": ~z["sparse"],
        "strict": z.strict,
    }
    for n in sorted(z.county.unique()):
        masks[n] = z.county.eq(n)
    out = dict(inventory=avail, assessed=len(f), fallback={}, groups={})
    target = "switch"
    for k in METHODS + [target]:
        y = f.astype(float).copy()
        y.loc[x.index] = x[k][f.columns].astype(float)
        out["fallback"][k] = dict(
            means=y.mean().to_dict(), loss_minus_census=ci(y.loss - f.loss)
        )
    for n, m in masks.items():
        if m.any():
            out["groups"][n] = report(x[m], target)
    x.to_parquet(d / "scores.parquet", compression="zstd")
    (dest / stage / "test.json").write_text(
        json.dumps(out, indent=1, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
