"""Freeze road-gap and training-spread hypotheses, then test on entirely new counties."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from destination04 import contrast, eligibility
from geography import spatial
from holdout07 import TEST
from interval05 import abs_total, load, medoid
from local06 import calibration, local_scale
from model02 import errors, interval
from oakland03 import tie_break
from point06 import joint
from transfer06 import cohort, evaluate, train
from validate import DRIVES, MILES, select


def gap_choice(t):
    x = t.copy()
    x["extra_seconds"] = x.accredited_seconds - x.clinic_seconds
    x["road_gap_m"] = x.road_gap_m.astype("int64")

    def loss(cols):
        return sum(abs_total(x[["block_id", k]].rename(columns={k: "v"})) for k in cols)

    x["score"] = 5 * loss(DRIVES) + loss(["road_gap_m"])
    x["secondary"] = loss(MILES)
    return (
        x.sort_values(["score", "secondary", "way"])
        .drop_duplicates("block_id")
        .set_index("block_id")
    )


def ci(series):
    d = interval(series, 11)
    return [d["delta_s"], *d["ci95_s"]]


def point(root, name, base):
    t, refs, meta = load(root, name)
    ok = eligibility(t)
    idx = ok.index[ok.size_ok & ok.spread_ok & ok.unanimous]
    f = t[t.block_id.isin(idx)]
    center, _ = select(f)
    choices = {
        "census": base.loc[idx],
        "geographic": spatial(f, idx),
        "central": center,
        "tie": tie_break(f, center),
        "medoid": medoid(f),
        "joint": joint(f),
        "gap": gap_choice(f),
    }
    for pred in choices.values():
        require(pred.index.is_unique and set(pred.index) == set(idx), "Support")
    controls = refs[refs.block_id.isin(idx)]
    both = controls[controls.route_status.eq("both")]
    e = {k: errors(v, both) for k, v in choices.items()}
    a = e["gap"]
    allerr = errors(base, refs[refs.route_status.eq("both")])
    require(allerr.loc[a.index].round(5).equals(e["census"].round(5)), "Support")
    pd.concat(e, axis=1).to_parquet(
        root / (name + "_points.parquet"), compression="zstd"
    )
    report = {
        "input": meta,
        "eligible": len(idx),
        "checked": len(a),
        "checked_units": int(base.loc[a.index].housing_units.sum()),
        "total_control_status": refs.route_status.value_counts().to_dict(),
        "status": controls.route_status.value_counts().to_dict(),
        "fallback_blocks": len(allerr),
        "candidates": {},
    }
    for k, v in e.items():
        z = contrast(a, v)
        for field in ["gap_difference_m", "within50_pct"]:
            z[field] = ci(a[field] - v[field])
        r = {
            "means": v.mean().round(6).to_dict(),
            "gap_minus": z,
            "fallback_accredited_s": round(
                (
                    allerr.accredited_s.sum()
                    + (v.accredited_s - e["census"].accredited_s).sum()
                )
                / len(allerr),
                5,
            ),
        }
        delta = (a.accredited_s - v.accredited_s).groupby(a.index.str[:11]).mean()
        r["tracts"] = [len(delta), int(delta.lt(0).sum()), int(delta.gt(0).sum())]
        for label, ix in [
            ("near", base.loc[a.index].road_gap_m.le(50)),
            ("far", base.loc[a.index].road_gap_m.gt(50)),
        ]:
            if ix.any():
                r[label] = {
                    "n": int(ix.sum()),
                    "mae_s": round(v.loc[ix].accredited_s.mean(), 4),
                    "gap_delta_s": ci(a.loc[ix].accredited_s - v.loc[ix].accredited_s),
                }
        report["candidates"][k] = r
    return report


def scale(a, base):
    gap = base.loc[a.index].road_gap_m.astype(float)
    require(gap.between(0, 300).all(), "Gap")
    return np.sqrt(1 + gap / 50 + a.span_s / 120).clip(upper=3)


def assess(a, split, base, q):
    x = a.join(split)
    x["risk"] = np.ceil(x.stratified.clip(lower=1) * scale(a, base) * q)
    x["gap_m"] = base.loc[x.index].road_gap_m
    cal = x.index.str[:11].map(calibration)
    c = x[cal]
    h = x[~cal]
    require(set(c.index.str[:11]).isdisjoint(h.index.str[:11]), "Tract overlap")
    out = {"local_n": [len(c), len(h)], "methods": {}}
    for key in ["census", "prior", "stratified", "risk"]:
        label = "census_resid" if key == "census" else "range_resid"
        span = x.span_s if key != "census" else x.span_s * 0
        margin = x[key].clip(lower=1)
        hit = 100.0 * x[label].le(margin)
        width = span + 2 * margin
        # Retrospective only for width at matched coverage.
        oracle = local_scale(x[label], margin)
        local = local_scale(c[label], c[key])
        lm = np.ceil(local * margin.loc[h.index])
        lh = 100.0 * h[label].le(lm)
        mid = h.units.between(50, 199)
        d = {
            "pct": ci(hit),
            "width_s": ci(width),
            "matched_width_s": round((span + 2 * margin * oracle).mean(), 4),
            "matched_pct": round(100 * x[label].le(oracle * margin + 1e-9).mean(), 4),
            "local_scale": round(local, 6),
            "local_pct": ci(lh),
            "local_width_s": round((span.loc[h.index] + 2 * lm).mean(), 4),
            "local_mid_n": int(mid.sum()),
            "local_mid_pct": round(lh[mid].mean(), 4) if mid.any() else None,
        }
        for tag, mask in [
            ("mid", x.units.between(50, 199)),
            ("far", x.gap_m.gt(50)),
            ("discordant", x.distinct_pairs.gt(1)),
        ]:
            if mask.any():
                d[tag] = [int(mask.sum()), *ci(hit[mask])]
        out["methods"][key] = d
        x[key + "_width"] = width
        x[key + "_hit"] = hit
        x.loc[h.index, key + "_local"] = lh
    for key in ["prior", "stratified", "census"]:
        out["risk_minus_" + key] = {
            k: ci((x["risk_" + k] - x[key + "_" + k]).dropna())
            for k in ["hit", "width", "local"]
        }
    return out, x


def run(previous, root, work, dest, *names):
    def base(st):
        return pd.read_parquet(work / f"block/results/{st}.parquet").set_index(
            "block_id"
        )

    ca = base("CA")
    cohorts = [cohort(previous, n, ca) for n in ("sb", "alameda")]
    params = {}
    for mode in ["all", "single"]:
        tables = [t[mode][0] for t in cohorts]
        bands = train(tables)
        q = max(
            local_scale(d.range_resid, evaluate(d, bands)[1].stratified * scale(d, ca))
            for d in tables
        )
        params[mode] = (bands, q)
    for n in names:
        b = base(TEST[n])
        report = {"point": point(root, n, b)}
        for mode, (a, status) in cohort(root, n, b).items():
            require(not a.index.str.startswith("06").any(), "Calibration overlap")
            bands, q = params[mode]
            old, pred = evaluate(a, bands)
            results, x = assess(a, pred, b, q)
            results.update(
                blocks=len(a),
                tracts=a.index.str[:11].nunique(),
                status=status,
                scale=q,
                calibration=bands,
                diagnostics=old["by_band"],
            )
            report[mode] = results
            x.to_parquet(root / f"{n}_{mode}.parquet", compression="zstd")
        (dest / f"{n}.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n"
        )
        print(n, "complete", flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), *sys.argv[5:])
