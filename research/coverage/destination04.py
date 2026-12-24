"""External replication of distance tie-break and separate nonunanimous boundary stress test."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from geography import spatial
from model02 import errors
from oakland03 import tie_break
from validate import DEST, DRIVES, MILES, select


def eligibility(train):
    t = train.copy()
    t["extra_seconds"] = t.accredited_seconds - t.clinic_seconds
    g = t.groupby("block_id")
    n = g.size()
    units = g.housing_units.first()
    within = (n >= 3) & (n <= units) & (n * 2 >= units)
    widths = g[DRIVES + MILES].max() - g[DRIVES + MILES].min()
    spread = (widths[DRIVES] <= 300).all(axis=1) & (widths[MILES] <= 3 * 1609.344).all(
        axis=1
    )
    modal = t.groupby(["block_id", *DEST]).size().groupby(level=0).max()
    return pd.DataFrame(
        {
            "size_ok": within,
            "spread_ok": spread,
            "unanimous": modal.eq(n),
            "strong": modal * 10 >= n * 9,
        }
    )


def vote(train):
    # Apply only to the new 90% cohort. Retain both routes of one observed point.
    f = train.copy()
    f["extra_seconds"] = f.accredited_seconds - f.clinic_seconds
    central = f.groupby("block_id")[DRIVES + MILES].transform("median")
    f["loss"] = (f[DRIVES] - central[DRIVES]).abs().sum(axis=1)
    f["dist"] = (f[MILES] - central[MILES]).abs().sum(axis=1)
    counts = f.groupby(["block_id", *DEST]).way.transform("size")
    winners = f[counts * 10 >= 9 * f.groupby("block_id").way.transform("size")]
    return (
        winners.sort_values(["loss", "dist", "way"])
        .drop_duplicates("block_id")
        .set_index("block_id")
    )


def contrast(e, ref):
    metrics = [
        "clinic_s",
        "accredited_s",
        "extra_s",
        "clinic_mi",
        "accredited_mi",
        "clinic_wrong_pct",
        "accredited_wrong_pct",
        "hour_flip_pct",
    ]
    require(e.index.equals(ref.index), "Different heldout blocks")
    d = e[metrics] - ref[metrics]
    g = d.groupby(d.index.str[:11])
    totals, n = g.sum().to_numpy(dtype=float), g.size().to_numpy(dtype=float)
    rng = np.random.default_rng(2026122304)
    batches = []
    for _ in range(50):
        ix = rng.integers(0, len(n), size=(100, len(n)))
        batches.append(totals[ix].sum(axis=1) / n[ix].sum(axis=1)[:, None])
    bounds = np.quantile(np.concatenate(batches), [0.025, 0.975], axis=0)
    return {
        k: {
            "mean": round(float(d[k].mean()), 6),
            "ci95": bounds[:, i].round(6).tolist(),
        }
        for i, k in enumerate(metrics)
    }


def evaluate(methods, refs, dest, name):
    ids = methods["census"].index
    require(
        all(set(m.index) == set(ids) and m.index.is_unique for m in methods.values()),
        "Unequal prediction sets",
    )
    controls = refs[refs.block_id.isin(ids)]
    test = controls[controls.route_status.eq("both")]
    require(len(test) > 0, "No pairs")
    e = {key: errors(m, test) for key, m in methods.items()}
    summary = {k: v.mean().round(6).to_dict() for k, v in e.items()}
    for k, v in e.items():
        summary[k]["p90_block_accredited_s"] = round(
            float(v.accredited_s.quantile(0.9)), 5
        )
    key = "distance_tie" if name == "strict" else "vote90"
    changes = {k: contrast(e[key], v) for k, v in e.items() if k != key}
    region = pd.concat({k: v.accredited_s for k, v in e.items()}, axis=1)
    r = region.groupby(region.index.str[:11])
    a = r.mean()
    a["blocks"] = r.size()
    # No individual error rows in the public results.
    if name == "strict":
        a.loc[a.blocks >= 5].round(4).rename_axis("tract").to_csv(dest / "tracts.csv")
    idx = e[key].index
    near = methods["census"].loc[idx, "road_gap_m"].gt(50)
    bands = {}
    for tag, mask in [("through50", ~near), ("above50", near)]:
        if mask.any():
            bands[tag] = {
                "n": int(mask.sum()),
                "accredited_s": {
                    k: round(float(v.loc[mask, "accredited_s"].mean()), 4)
                    for k, v in e.items()
                },
            }
    out = {
        "predicted": len(ids),
        "covered": controls.block_id.nunique(),
        "status": controls.route_status.value_counts().to_dict(),
        "common_blocks": len(idx),
        "tracts": len(a),
        "tracts_better_than_census": int((a[key] < a.census).sum()),
        "tracts_worse_than_census": int((a[key] > a.census).sum()),
        "metrics": summary,
        "challenger_minus": changes,
        "census_gap": bands,
    }
    if name == "strict":
        out["changed_choices"] = int(
            methods[key].loc[idx].way.ne(methods["central"].loc[idx].way).sum()
        )
    return out, pd.concat(e, axis=1)


def run(cache, work, dest):
    stats = json.loads((cache / "la.json").read_text())
    x = pd.read_parquet(cache / "la_train.parquet")
    refs = pd.read_parquet(cache / "la_controls.parquet")
    require(
        len(x) == stats["training_origins"]
        and len(refs) == stats["controls"]
        and x.way.is_unique
        and refs.feature_id.is_unique,
        "Checkpoint",
    )
    f = x[x.groupby("block_id").status.transform("max").eq(0)].copy()
    del x
    for k in DEST + MILES + DRIVES[:2]:
        f[k] = f[k].astype("int64")
    q = eligibility(f)
    pre = q[q.size_ok & q.spread_ok]
    discord = pre[~pre.unanimous]
    stats.update(
        complete=len(q),
        size_ok=int(q.size_ok.sum()),
        pre_consensus=len(pre),
        discordant=len(discord),
        discordant_units=int(
            f.groupby("block_id").housing_units.first().loc[discord.index].sum()
        ),
    )
    base = pd.read_parquet(work / "block/results/CA.parquet").set_index("block_id")
    controls = refs[refs.block_id.isin(discord.index) & refs.route_status.eq("both")]
    stats["discordant_checked_blocks"] = controls.block_id.nunique()
    stats["discordant_census_errors"] = errors(base, controls).mean().round(6).to_dict()
    trials = {}
    for name, idx in [
        ("strict", pre.index[pre.unanimous]),
        ("stress", discord.index[discord.strong]),
    ]:
        frame = f[f.block_id.isin(idx)].copy()
        if not len(frame):
            continue
        methods = {"census": base.loc[idx], "geographic": spatial(frame, idx)}
        if name == "strict":
            central, _ = select(frame)
            methods.update(central=central, distance_tie=tie_break(frame, central))
        else:
            methods.update(vote90=vote(frame))
        out, e = evaluate(methods, refs, dest, name)
        trials[name] = out
        e.to_parquet(cache / (name + "_errors.parquet"), compression="zstd")
        print(name, out["common_blocks"], flush=True)
    (dest / "la.json").write_text(
        json.dumps({"sample": stats, **trials}, indent=2) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
