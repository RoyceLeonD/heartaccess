"""Test a short-trip bias guard and an uncertainty floor away from dense map support."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from holdout09 import TEST
from interval05 import load, medoid
from local06 import local_scale
from model02 import errors
from model07 import ci
from recalibrate08 import split
from validate import DRIVES, MILES


def select(f, base, threshold):
    p = medoid(f)
    # Equivalent to the 60th percentile pinball cost on both trip times,
    # retaining the symmetric contribution of extra time. Never blend trips.
    mask = (
        base.loc[p.index, "accredited_seconds"].le(threshold)
        if threshold
        else pd.Series(True, index=p.index)
    )
    t = f[f.block_id.isin(p.index[mask])].copy()
    if t.empty:
        return p
    t["extra_seconds"] = t.accredited_seconds - t.clinic_seconds
    x = medoid(t)
    costs = []
    for _, a in t.groupby("block_id"):
        z = a[DRIVES].to_numpy(dtype="int64")
        delta = z[:, None] - z[None, :]
        loss = 5 * np.abs(delta).sum(axis=(1, 2))
        if threshold:
            loss -= delta[:, :, :2].sum(axis=(1, 2))
        # For the second cohort only, break exact time ties on road-gap loss.
        gap = a.road_gap_m.to_numpy(dtype="int64")
        gap_loss = (
            np.abs(gap[:, None] - gap[None, :]).sum(axis=1) if not threshold else 0
        )
        dist = a[MILES].to_numpy(dtype="int64")
        tie = np.abs(dist[:, None] - dist[None, :]).sum(axis=(1, 2))
        costs.append(a.assign(loss=loss, tie=tie, gap_loss=gap_loss))
    best = (
        pd.concat(costs)
        .sort_values(["loss", "gap_loss", "tie", "way"])
        .drop_duplicates("block_id")
        .set_index("block_id")
    )
    require(set(x.index) == set(best.index), "Choice support")
    out = pd.concat([p[~mask], best]).loc[p.index]
    return out


def point(root, work, n, threshold):
    old = pd.read_parquet(root / f"{n}_points.parquet")
    t, refs, _ = load(root, n)
    f = t[t.block_id.isin(old.index)]
    b = pd.read_parquet(work / f"block/results/{TEST[n]}.parquet").set_index("block_id")
    y = refs[refs.block_id.isin(old.index) & refs.route_status.eq("both")]
    p = select(f, b, threshold)
    a = errors(p, y)
    require(
        a.index.equals(old.index) and errors(medoid(f), y).equals(old.medoid),
        "Baseline",
    )
    old["short", "flag"] = b.loc[a.index, "accredited_seconds"].le(threshold)
    old["short", "changed"] = medoid(f).way.ne(p.way)
    tab = pd.concat([old, pd.concat({"guard": a}, axis=1)], axis=1)
    tab.to_parquet(root / f"{n}_guard.parquet", compression="zstd")
    return tab


def point_stats(a):
    q = a.short.flag
    if not len(a):
        return {}
    v = a.guard
    r = dict(
        n=len(a),
        short=int(q.sum()),
        changed=int(a.short.changed.sum()),
        means=v.mean().round(6).to_dict(),
        versus={},
    )
    for k in ["census", "medoid", "geographic", "balanced"]:
        diff = v - a[k]
        by = diff.accredited_s.groupby(diff.index.str[:11]).mean()
        r["versus"][k] = dict(
            delta={c: ci(diff[c]) for c in v},
            lower_higher=[int(by.lt(0).sum()), int(by.gt(0).sum())],
        )
        if q.any():
            r["versus"][k]["short_delta"] = {
                c: ci(diff.loc[q, c])
                for c in ["clinic_s", "accredited_s", "accredited_bias_s"]
            }
    return r


def floor(t, rule):
    m = t.spatial.copy()
    sparse = t.tract_support.lt(0.25)
    if rule == "sparse":
        flag = sparse
    elif rule == "all":
        flag = pd.Series(True, index=t.index)
    elif rule == "low":
        flag = sparse | t.span_s.lt(15)
    else:
        raise ValueError(rule)
    return m.where(~flag, np.maximum(t.spatial, t.prior))


METHODS = ["census", "prior", "stratified", "risk", "spatial", "guard"]


def measures(t, cal=None):
    x = t.copy()
    for k in METHODS:
        y = "census_resid" if k == "census" else "range_resid"
        m = x[k].clip(lower=1)
        if cal is not None:
            m = np.ceil(m * local_scale(cal[y], cal[k]))
        x[k + "_hit"] = 100.0 * x[y].le(m)
        x[k + "_width"] = 2 * m + (0 if k == "census" else x.span_s)
        x[k + "_miss"] = (x[y] - m).clip(lower=0)
    return x


def summarize(t):
    v = dict(
        n=len(t),
        tracts=t.index.str[:11].nunique(),
        raised=int(t.guard.gt(t.spatial).sum()),
        methods={},
    )
    for k in METHODS:
        u = {}
        v["methods"][k] = u
        for h in ["hit", "width", "miss"]:
            u[h] = ci(t[k + "_" + h])
            u["guard_minus_" + h] = ci(t["guard_" + h] - t[k + "_" + h])
        for label, mask in [
            ("thin", t.tract_support.lt(0.25)),
            ("mid", t.units.between(50, 199)),
            ("far", t.gap_m.gt(50)),
        ]:
            if mask.any():
                u[label] = [int(mask.sum()), *ci(t.loc[mask, k + "_hit"])]
        if len(t) > 10:
            y = t["census_resid" if k == "census" else "range_resid"]
            q = local_scale(y, t[k])
            u["retrospective_raw_width_s"] = round(
                (
                    2 * q * t[k].clip(lower=1) + (0 if k == "census" else t.span_s)
                ).mean(),
                4,
            )
    return v


def run(root, work, dest, rule, threshold, names):
    out = {
        "point_rule": "short asymmetric" if threshold else "symmetric median gap tie",
        "rule": rule,
        "short_limit": threshold,
        "point": {},
    }
    points = []
    for n in names:
        if not (root / f"{n}_points.parquet").exists():
            continue
        tab = point(root, work, n, threshold)
        points.append(tab)
        out["point"][n] = point_stats(tab)
    out["point"]["pool"] = point_stats(pd.concat(points, verify_integrity=True))
    for mode in ["all", "single"]:
        out[mode] = {}
        full = []
        local = []
        for n in names:
            t = pd.read_parquet(root / f"{n}_{mode}.parquet")
            t["guard"] = floor(t, rule)
            z = measures(t)
            full.append(z)
            v = out[mode][n] = summarize(z)
            c, h = split(t)
            v["split"] = [len(c), len(h)]
            if (
                min(len(c), len(h)) >= 40
                and min(c.index.str[:11].nunique(), h.index.str[:11].nunique()) >= 5
            ):
                held = measures(h, c)
                local.append(held)
                v["local"] = summarize(held)
                held.to_parquet(root / f"{n}_{mode}_held.parquet", compression="zstd")
            z.to_parquet(root / f"{n}_{mode}_guard.parquet", compression="zstd")
        out[mode]["pool"] = summarize(pd.concat(full, verify_integrity=True))
        if local:
            out[mode]["local"] = summarize(pd.concat(local, verify_integrity=True))
    (dest / f"guard_{names[0]}.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4], int(sys.argv[5]), sys.argv[6:])
