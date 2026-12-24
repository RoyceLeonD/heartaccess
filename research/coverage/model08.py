"""Freeze inverse-root cell weights. Keep a real observed time-distance-destination pair."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from destination04 import eligibility
from geography import spatial
from holdout08 import TEST
from interval05 import abs_total, load, medoid
from model02 import errors
from model07 import ci, gap_choice
from oakland03 import tie_break
from point06 import joint
from pyproj import Transformer
from validate import DRIVES, MILES, select


def locate(t):
    x = t.copy()
    p = Transformer.from_crs(4326, 6933, always_xy=True)
    x["east"], x["north"] = p.transform(x.lon_e6 / 1e6, x.lat_e6 / 1e6)
    x[["u", "v"]] = np.floor(x[["east", "north"]] / 100).astype("int64")
    return x


def balanced(t):
    x = locate(t)
    x["extra_seconds"] = x.accredited_seconds - x.clinic_seconds
    x["weight"] = 1 / np.sqrt(x.groupby(["block_id", "u", "v"]).way.transform("size"))

    def loss(f):
        a = f[DRIVES].to_numpy(dtype=float)
        return np.abs(a[:, None] - a[None, :]).sum(axis=2) @ f.weight.to_numpy()

    for _, f in x.groupby("block_id"):
        x.loc[f.index, "loss"] = loss(f)
    x["loss"] = x.loss.round(8)
    x["distance"] = sum(
        abs_total(x[["block_id", k]].rename(columns={k: "v"})) for k in MILES
    )
    return (
        x.sort_values(["loss", "distance", "way"])
        .drop_duplicates("block_id")
        .set_index("block_id")
    )


def describe(e):
    return {
        k: {
            "means": v.mean().round(6).to_dict(),
            "balanced_minus": {col: ci(e["balanced"][col] - v[col]) for col in v},
        }
        for k, v in e.items()
    }


def run(root, work, dest, names):
    combined = []
    for name in names:
        base = pd.read_parquet(work / f"block/results/{TEST[name]}.parquet").set_index(
            "block_id"
        )
        t, refs, m = load(root, name)
        q = eligibility(t)
        idx = q.index[q.size_ok & q.spread_ok & q.unanimous]
        f = t[t.block_id.isin(idx)]
        r = refs[refs.block_id.isin(idx)]
        both = r[r.route_status.eq("both")]
        z = dict(
            inputs=m,
            eligible=len(idx),
            eligible_units=int(base.loc[idx].housing_units.sum()),
            control_status=refs.route_status.value_counts().to_dict(),
            on_support=r.route_status.value_counts().to_dict(),
            blocks=both.block_id.nunique(),
        )
        if len(both):
            center, _ = select(f)
            methods = dict(
                census=base.loc[idx],
                geographic=spatial(f, idx),
                central=center,
                tie=tie_break(f, center),
                medoid=medoid(f),
                joint=joint(f),
                gap=gap_choice(f),
                balanced=balanced(f),
            )
            require(
                all(
                    p.index.is_unique and set(p.index) == set(idx)
                    for p in methods.values()
                ),
                "Support",
            )
            e = {k: errors(p, both) for k, p in methods.items()}
            allerr = errors(base, refs[refs.route_status.eq("both")])
            a = e["balanced"]
            require(
                allerr.loc[a.index].round(5).equals(e["census"].round(5)),
                "Census mismatch",
            )
            z.update(
                tracts=a.index.str[:11].nunique(),
                units=int(base.loc[a.index].housing_units.sum()),
                fallback_n=len(allerr),
                methods=describe(e),
            )
            for k, v in e.items():
                diff = a.accredited_s - v.accredited_s
                by = diff.groupby(diff.index.str[:11]).mean()
                m = z["methods"][k]
                m.update(
                    tracts_lower_higher=[int(by.lt(0).sum()), int(by.gt(0).sum())],
                    fallback_s=round(
                        (
                            allerr.accredited_s.sum()
                            + (v.accredited_s - e["census"].accredited_s).sum()
                        )
                        / len(allerr),
                        5,
                    ),
                )
                for label, mask in [
                    ("near", base.loc[a.index].road_gap_m.le(50)),
                    ("far", base.loc[a.index].road_gap_m.gt(50)),
                ]:
                    if mask.any():
                        m[label] = [
                            int(mask.sum()),
                            round(v[mask].accredited_s.mean(), 5),
                            *ci(diff[mask]),
                        ]
            tab = pd.concat(e, axis=1)
            tab.to_parquet(root / (name + "_points.parquet"), compression="zstd")
            combined.append(tab)
        (dest / (name + ".json")).write_text(
            json.dumps(z, indent=2, allow_nan=False) + "\n"
        )
        print(name, len(both), z["blocks"], flush=True)
    tab = pd.concat(combined, verify_integrity=True)
    out = dict(
        counties=names,
        blocks=len(tab),
        tracts=tab.index.str[:11].nunique(),
        methods=describe({k: tab[k] for k in tab.columns.levels[0]}),
    )
    (dest / ("point_" + names[0] + ".json")).write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4:])
