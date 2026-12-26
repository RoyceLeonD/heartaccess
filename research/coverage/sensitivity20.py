"""Stress the destination envelope against equal-width, centered alternatives."""

from pathlib import Path
import sys, json
import numpy as np, pandas as pd
from envelope20 import edges, XY, cKDTree, require
from compare20 import band, load, medoid, scale, ci, pick, spatial, combine


def stress(work, root, name, st, part, cal):
    b = pd.read_parquet(work / f"block/results/{st}.parquet").set_index("block_id")
    a = b[b.route_status.eq("both")]
    ix = a.index.get_indexer(part.index)
    require((ix >= 0).all(), "Unsupported")
    xy = a[XY].astype(float).to_numpy() * [0.085, 0.111]
    near, j = cKDTree(xy).query(xy[ix], k=10)
    b = b.loc[part.index]
    loc = load(root, name)[0]
    f = loc[loc.block_id.isin(part.index)]
    m = medoid(f).loc[part.index]
    other = pick(f, b)[0]
    r = pd.read_parquet(root / f"{st}_control_routes.parquet")
    r = r[r.status.eq(0) & r.block_id.isin(m.index) & r.region.eq(name)]
    require(len(r) == part["info"].controls.sum(), "Support")
    rx = m.index.get_indexer(r.block_id)
    preds = dict(
        medoid=m,
        joint=other["joint"].loc[m.index],
        census=b,
        learned=combine(b, m, part["info"].learned_use),
        geographic=spatial(f, m.index).loc[m.index],
    )
    tables = {}
    for spec, v in preds.items():
        tm, ds = band(cal, spec)
        hits = {
            k: np.ones(len(r), bool) for k in ["base", "wide", "envelope", "centered"]
        }
        y = pd.DataFrame(index=m.index)
        for unit, k in [("seconds", tm), ("meters", ds)]:
            widths = {key: [] for key in hits}
            for end in ["clinic", "accredited"]:
                key = end + "_" + unit
                diff = (
                    a[end + "_id"].to_numpy(int)[j]
                    != v[end + "_id"].to_numpy(int)[:, None]
                )
                c = v[key].to_numpy(float)
                rad = scale(part).to_numpy() * k
                left, right = edges(
                    c, a[key].to_numpy(float)[j], (near < 1600) & diff, np.ceil(rad)
                )
                actual = r[key].to_numpy(float)
                hw = (right - left) / 2
                for label, (lo, hi) in dict(
                    base=(c - np.ceil(rad), c + np.ceil(rad)),
                    wide=(c - np.ceil(1.26 * rad), c + np.ceil(1.26 * rad)),
                    envelope=(left, right),
                    centered=(c - hw, c + hw),
                ).items():
                    hits[label] &= (actual >= lo[rx]) & (actual <= hi[rx])
                    widths[label].append(hi - lo)
            for label, w in widths.items():
                y[label + "_" + unit] = np.mean(w, axis=0)
            require(
                y["centered_" + unit].equals(y["envelope_" + unit]), "Width mismatch"
            )
        for label, hit in hits.items():
            y[label] = 100.0 * pd.Series(hit, index=r.block_id).groupby(level=0).all()
        require(y.notna().all().all(), "Missing")
        tables[spec] = y
    return pd.concat(tables, axis=1)


def run(folder, work, dest):
    p = folder / "p20"
    cal = pd.read_parquet(p / "contest/cal.parquet")
    out = {}
    for label, root, tag in [
        ("transfer", p / "edges", 21),
        ("development", p / "contest", 21),
        ("first", folder / "p19/contest", 21),
        ("second", folder / "p19/fresh", 22),
    ]:
        x = pd.read_parquet(root / f"gate{tag}.parquet")
        if label == "development":
            mask = pd.read_parquet(root / "model.parquet")["info"].competition
            x = x.loc[mask[mask].index]
        frames = []
        for name, u in x.groupby(x["info"].county):
            st = {"48": "TX", "26": "MI", "17": "IL"}[u.index[0][:2]]
            frames.append(stress(work, root, name, st, u, cal))
        y = pd.concat(frames, verify_integrity=True)
        require(set(y.index) == set(x.index), "Index")
        y.to_parquet(p / (label + "_sensitivity.parquet"), compression="zstd")
        out[label] = {}
        for k in y.columns.levels[0]:
            g = y[k]
            if label == "transfer" and k == "medoid":
                saved = pd.read_parquet(root / "envelope.parquet")
                require(np.allclose(g.loc[saved.index, saved.columns], saved), "Replay")
            delta = g.envelope - g.centered
            out[label][k] = dict(
                blocks=len(y),
                means=g.mean().to_dict(),
                versus_centered=ci(delta),
                versus_wide=ci(g.envelope - g.wide),
                gain=int(delta.gt(0).sum()),
                loss=int(delta.lt(0).sum()),
                by_county=g.groupby(x["info"].county)[
                    ["base", "wide", "centered", "envelope"]
                ]
                .mean()
                .to_dict(),
            )
    (dest / "sensitivity.json").write_text(
        json.dumps(out, indent=1, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
