"""Select one paired origin using both modeled times and distances."""

import json
import sys
from pathlib import Path

import pandas as pd
from blocks import require
from destination04 import contrast, eligibility
from geography import spatial
from interval05 import abs_total, load, medoid
from model02 import errors
from oakland03 import tie_break
from transfer06 import TEST
from validate import DRIVES, MILES, select


def joint(f):
    t = f.copy()
    t["extra_seconds"] = t.accredited_seconds - t.clinic_seconds

    def loss(cols):
        return sum(abs_total(t[["block_id", c]].rename(columns={c: "v"})) for c in cols)

    t["cost"] = 100 * loss(DRIVES) + loss(MILES)
    return (
        t.sort_values(["cost", "way"]).drop_duplicates("block_id").set_index("block_id")
    )


def run(root, work, dest):
    for name, state in TEST.items():
        base = pd.read_parquet(work / f"block/results/{state}.parquet").set_index(
            "block_id"
        )
        t, refs, m = load(root, name)
        out = {"sample": m}
        q = eligibility(t)
        idx = q[q.size_ok & q.spread_ok & q.unanimous].index
        f = t[t.block_id.isin(idx)]
        central, _ = select(f)
        methods = {
            "census": base.loc[idx],
            "geographic": spatial(f, idx),
            "central": central,
            "distance_tie": tie_break(f, central),
            "medoid": medoid(f),
            "joint": joint(f),
        }
        require(
            all(
                set(v.index) == set(idx) and v.index.is_unique for v in methods.values()
            ),
            "Different cohorts",
        )
        controls = refs[refs.block_id.isin(idx)]
        test = controls[controls.route_status.eq("both")]
        e = {k: errors(v, test) for k, v in methods.items()}
        common = e["joint"].index
        pd.concat(e, axis=1).to_parquet(
            root / (name + "_errors.parquet"), compression="zstd"
        )
        diff = (
            (e["joint"].accredited_s - e["census"].accredited_s)
            .groupby(common.str[:11])
            .mean()
        )
        out["point"] = {
            "eligible": len(idx),
            "checked": len(common),
            "controls": controls.route_status.value_counts().to_dict(),
            "changed_vs_tie": int(
                methods["joint"]
                .loc[common]
                .way.ne(methods["distance_tie"].loc[common].way)
                .sum()
            ),
            "tracts": len(diff),
            "better": int(diff.lt(0).sum()),
            "worse": int(diff.gt(0).sum()),
            "metrics": {k: v.mean().round(6).to_dict() for k, v in e.items()},
            "joint_minus": {
                k: contrast(e["joint"], v) for k, v in e.items() if k != "joint"
            },
        }

        # Keep the Census route for all other paired blocks.
        b = errors(base, refs[refs.route_status.eq("both")])
        require(b.loc[common].round(5).equals(e["census"].round(5)), "Support")
        out["fallback"] = {
            "blocks": len(b),
            "status": refs.route_status.value_counts().to_dict(),
            "accredited_s": {
                k: round(
                    (
                        b.accredited_s.sum()
                        + (v.accredited_s - e["census"].accredited_s).sum()
                    )
                    / len(b),
                    5,
                )
                for k, v in e.items()
            },
        }
        out["point"]["near_road"] = {}
        for tag, idx in [
            ("at_most_50", base.loc[common].road_gap_m.le(50)),
            ("over_50", base.loc[common].road_gap_m.gt(50)),
        ]:
            if idx.any():
                out["point"]["near_road"][tag] = {
                    "n": int(idx.sum()),
                    "accredited_s": {
                        k: round(v.loc[idx, "accredited_s"].mean(), 5)
                        for k, v in e.items()
                    },
                }
        print(name, len(common), out["fallback"], flush=True)
        (dest / (name + ".json")).write_text(
            json.dumps(out, indent=2, allow_nan=False) + "\n"
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
