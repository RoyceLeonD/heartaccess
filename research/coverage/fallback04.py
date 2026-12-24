"""Estimate impact among all independently checkable paired blocks, including abstentions."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import require
from destination04 import contrast
from model02 import errors


def fallback(baseline, selected):
    require(
        selected.index.is_unique
        and selected.index.isin(baseline.index).all()
        and selected.notna().all().all(),
        "Invalid support",
    )
    out = baseline.copy()
    out.loc[selected.index] = selected.astype(float)
    return out


def run(cache, work, dest):
    refs = pd.read_parquet(cache / "la_controls.parquet")
    base = pd.read_parquet(work / "block/results/CA.parquet").set_index("block_id")
    base = base[base.index.str.startswith("06037") & base.route_status.eq("both")]
    strict = pd.read_parquet(cache / "strict_errors.parquet")
    e = errors(base, refs[refs.route_status.eq("both")]).astype(float)
    require(
        np.allclose(e.loc[strict.index], strict["census"].astype(float)),
        "Inconsistent reference",
    )
    all_errors = {
        k: fallback(e, strict[k])
        for k in ["census", "geographic", "central", "distance_tie"]
    }
    t = all_errors["distance_tie"]
    r = {
        "controls": refs.route_status.value_counts().to_dict(),
        "blocks_with_controls": refs.block_id.nunique(),
        "paired_blocks": len(e),
        "changed_origin_blocks": len(strict),
        "tested_tracts": e.index.str[:11].nunique(),
        "tested_units": int(base.loc[e.index].housing_units.sum()),
        "selected_units": int(base.loc[strict.index].housing_units.sum()),
        "paired_baseline_units": int(base.housing_units.sum()),
        "metrics": {k: v.mean().round(6).to_dict() for k, v in all_errors.items()},
        "challenger_minus": {
            k: contrast(t, v) for k, v in all_errors.items() if k != "distance_tie"
        },
    }
    # Density proxy only. Each block receives one vote regardless of unit count.
    units = base.loc[e.index].housing_units
    rows = []
    for band, ix in [
        ("1-9", units.lt(10)),
        ("10-49", units.between(10, 49)),
        ("50-199", units.between(50, 199)),
        ("200+", units.ge(200)),
    ]:
        rows.append(
            {
                "units": band,
                "blocks": int(ix.sum()),
                "selected": int(e[ix].index.isin(strict.index).sum()),
                "baseline_mae_s": e.loc[ix, "accredited_s"].mean(),
                "trial_mae_s": t.loc[ix, "accredited_s"].mean(),
                "trial_bias_s": t.loc[ix, "accredited_bias_s"].mean(),
                "trial_mismatch_pct": t.loc[ix, "accredited_wrong_pct"].mean(),
            }
        )
    r["unit_bands"] = pd.DataFrame(rows).round(5).to_dict("records")
    (dest / "fallback.json").write_text(json.dumps(r, indent=2) + "\n")
    print(r["unit_bands"])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
