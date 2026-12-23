"""Road-gap penalty, a fixed candidate compared with pass 01 on common support."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from geography import spatial
from validate import DRIVES, select, split


def choices(train):
    old, first = select(train)
    geo = spatial(train, old.index)
    x = train[train.block_id.isin(old.index)].copy()
    x["extra_seconds"] = x.accredited_seconds.astype(float) - x.clinic_seconds
    middle = x.groupby("block_id")[DRIVES].transform("median")
    x["loss"] = (x[DRIVES] - middle).abs().sum(axis=1) + x.road_gap_m / 5
    near = (
        x.sort_values(["loss", "way"]).drop_duplicates("block_id").set_index("block_id")
    )
    return {"first": first, "geographic": geo, "central": old, "gap": near}


def errors(pred, test):
    p = pred.loc[test.block_id].reset_index()
    t = test.reset_index(drop=True)
    require(
        p.block_id.equals(t.block_id) and p.accredited_id.gt(0).all(), "Invalid pairs"
    )
    d = pd.DataFrame({"block_id": t.block_id})
    for k in ["clinic", "accredited"]:
        delta = p[k + "_seconds"].astype(float) - 60 * t[k]
        d[k + "_bias_s"] = delta
        d[k + "_s"] = delta.abs()
        d[k + "_mi"] = (p[k + "_meters"] / 1609.344 - t[k + "_miles"]).abs()
        d[k + "_wrong_pct"] = 100 * p[k + "_id"].ne(t[k + "_id"]).astype(float)
    d["extra_s"] = (
        p.accredited_seconds.astype(float) - p.clinic_seconds - 60 * t.extra
    ).abs()
    d["hour_flip_pct"] = 100 * (p.accredited_seconds.gt(3600) != t.accredited.gt(60))
    d["gap_m"] = p.road_gap_m
    d["gap_difference_m"] = (p.road_gap_m.astype(float) - t.road_gap_m).abs()
    d["within50_pct"] = 100 * p.road_gap_m.le(50)
    require(d.notna().all().all(), "Incomplete comparison")
    return d.groupby("block_id").mean()


def interval(d, width):
    groups = d.groupby(d.index.str[:width]).agg(["size", "sum"])
    rng = np.random.default_rng(2026122302)
    ix = rng.integers(len(groups), size=(5000, len(groups)))
    ratio = groups["sum"].values[ix].sum(axis=1) / groups["size"].values[ix].sum(axis=1)
    return {
        "clusters": len(groups),
        "delta_s": round(d.mean(), 4),
        "ci95_s": np.quantile(ratio, [0.025, 0.975]).round(4).tolist(),
    }


def evaluate(methods, test, width, dest, name):
    e = {k: errors(v, test) for k, v in methods.items()}
    summary = {}
    for k, v in e.items():
        summary[k] = v.mean().round(5).to_dict()
        summary[k]["p90_block_accredited_s"] = round(v.accredited_s.quantile(0.9), 4)
        for ref in ["geographic", "central", "census"]:
            if ref in e and k != ref:
                summary[k]["vs_" + ref] = interval(
                    v.accredited_s - e[ref].accredited_s, width
                )
    region = pd.concat({k: v.accredited_s for k, v in e.items()}, axis=1)
    group = region.groupby(region.index.str[: 2 if width == 5 else 11])
    z = group.mean()
    z["blocks"] = group.size()
    z.rename_axis("region_fips").round(4).to_csv(dest / (name + "_regions.csv"))
    return summary, e


def historical(p1, cache, dest):
    frame = pd.concat(
        [pd.read_parquet(f) for f in sorted(p1.glob("*.residential.parquet"))],
        ignore_index=True,
    )
    m = choices(frame)
    refs = pd.concat(
        [pd.read_parquet(f) for f in sorted((cache / "assessor").glob("*.parquet"))],
        ignore_index=True,
    )
    test = refs.loc[refs.status.eq("both")].rename(
        columns={"accredited_mi": "accredited_miles"}
    )
    require(
        (len(refs), len(test), test.block_id.nunique()) == (25724, 24398, 870),
        "Incomplete assessor controls",
    )
    result, e = evaluate(m, test, 5, dest, "assessor")
    old = pd.read_parquet(p1 / "assessor-errors.parquet")
    for k in ["central", "first"]:
        require(
            np.allclose(
                old[k + "_accredited_minutes"] * 60, e[k].loc[old.index].accredited_s
            ),
            "Pass 01 mismatch",
        )
    d = e["central"].accredited_s - e["first"].accredited_s
    require((d > 1e-7).sum() == 143, "Tolerance-adjusted regression cohort")
    g = frame.groupby("block_id")
    detail = pd.DataFrame(
        {
            "central_minus_first_s": d,
            "central_minus_geo_s": e["central"].accredited_s
            - e["geographic"].accredited_s,
            "gap_minus_central_s": e["gap"].accredited_s - e["central"].accredited_s,
        }
    )
    detail["worse"] = d > 1e-7
    detail["road"] = pd.cut(m["central"].road_gap_m, [-1, 25, 50, 100, 300])
    detail["spread"] = pd.cut(
        g.accredited_seconds.max() - g.accredited_seconds.min(), [-1, 30, 90, 180, 300]
    )
    detail["density"] = pd.cut(
        test.groupby("block_id").units_per_km2.first(), [0, 10, 100, 1000, np.inf]
    )
    parts = []
    for k in ["road", "spread", "density"]:
        z = detail.groupby(k, observed=True)
        part = z[
            ["central_minus_first_s", "central_minus_geo_s", "gap_minus_central_s"]
        ].mean()
        part["blocks"], part["worse_blocks"], part["factor"] = (
            z.size(),
            z.worse.sum(),
            k,
        )
        parts.append(part)
    pd.concat(parts).round(4).to_csv(dest / "strata.csv", index_label="band")
    return {
        "records": len(refs),
        "statuses": refs.status.value_counts().to_dict(),
        "blocks": len(d),
        "covered": refs.block_id.nunique(),
        "baseline": "no_road_300m",
        "metrics": result,
    }


def fresh(work, cache, dest, strict=True):
    s = pd.read_parquet(cache / "sf.parquet").dropna(subset=["block_id"]).copy()
    flags = pd.read_parquet(cache / "flags.parquet").set_index("mapblklot")
    if strict:
        s = s.loc[flags.loc[s.mapblklot, "strict"].to_numpy()].copy()
    s["way"] = s.mapblklot
    train, ref = split(s)
    m = choices(train)
    require(not train.way.isin(ref.way).any(), "Leakage")
    census = (
        pd.read_parquet(work / "block/results/CA.parquet")
        .set_index("block_id")
        .loc[m["central"].index]
    )
    ref = ref.loc[census.index].copy()
    # Avoid scoring an exact coordinate match to the Census comparator.
    same = (ref.lon_e6 == census.lon_e6) & (ref.lat_e6 == census.lat_e6)
    use = ref.status.eq(0) & census.route_status.eq("both") & ~same
    m["census"] = census
    t = ref.loc[use].reset_index()
    for k in ["clinic", "accredited"]:
        t[k] = t[k + "_seconds"] / 60
        t[k + "_miles"] = t[k + "_meters"] / 1609.344
    t["extra"] = t.accredited - t.clinic
    result, _ = evaluate(m, t, 11, dest, "sf" if strict else "sensitivity")
    return {
        "blocks_with_origins": s.block_id.nunique(),
        "at_least_four": int((s.groupby("block_id").size() >= 4).sum()),
        "eligible": len(ref),
        "baseline": census.route_status.value_counts().to_dict(),
        "heldout": ref.status.value_counts().to_dict(),
        "same_point": int(same.sum()),
        "common": len(t),
        "metrics": result,
    }


if __name__ == "__main__":
    p1, cache, work, dest = map(Path, sys.argv[1:])
    for k, f in [
        ("assessor", lambda: historical(p1, cache, dest)),
        ("fresh", lambda: fresh(work, cache, dest)),
        ("inclusive_sensitivity", lambda: fresh(work, cache, dest, False)),
    ]:
        (dest / (k + ".json")).write_text(json.dumps(f(), indent=2) + "\n")
