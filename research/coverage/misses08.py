"""Measure unsupported offers against independent assessor controls in actual missing blocks."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import controls06
import pandas as pd
from blocks import SOURCES, digest, polygons, require, verify_network
from destination04 import eligibility
from geography import spatial
from holdout06 import controls
from holdout08 import SPEC, TEST
from interval05 import medoid
from model02 import errors
from model07 import ci
from validate import DRIVES, MILES


def score(t, b, r):
    ok = t[t.status.eq(0)].copy()
    n = t.groupby("block_id").size()
    m = ok.groupby("block_id").size().reindex(n.index, fill_value=0)
    for k in DRIVES[:2] + MILES:
        ok[k] = ok[k].astype("int64")
    z = dict(
        blocks=len(b),
        units=int(b.housing_units.sum()),
        published=b.route_status.value_counts().to_dict(),
        controls=r.route_status.value_counts().to_dict(),
        ways=len(t),
        offered={},
    )
    if not len(ok):
        return z
    q = eligibility(ok)
    sets = {
        "any": n.index[m.gt(0)],
        "complete": n.index[m.eq(n) & m.ge(3)],
        "strict": q.index[q.size_ok & q.spread_ok & q.unanimous].intersection(
            n.index[m.eq(n)]
        ),
    }
    for k, i in sets.items():
        a = r[r.block_id.isin(i)]
        both = a[a.route_status.eq("both")]
        share = a.route_status.eq("both").groupby(a.block_id).mean()
        v = dict(
            blocks=len(i),
            units=int(b.loc[i].housing_units.sum()),
            assessed=len(share),
            status=a.route_status.value_counts().to_dict(),
            all_missing=int(share.eq(0).sum()),
            mixed=int(share.between(0, 1, inclusive="neither").sum()),
        )
        if len(share):
            v["block_mean_pct"] = ci(share * 100)
        if len(both):
            f = ok[ok.block_id.isin(i)]
            for name, p in [("geographic", spatial(f, i)), ("medoid", medoid(f))]:
                e = errors(p, both)
                v[name] = e.mean().round(6).to_dict()
        z["offered"][k] = v
    return z


def run(root, work, bounds, prev, dest):
    folder = root / "misses"
    folder.mkdir(exist_ok=True)
    result = {}
    for name, (county, source, total, st, slug) in SPEC.items():
        verify_network(work, slug)
        path = bounds / (st + ".zip")
        require(
            digest(path) == pd.read_csv(SOURCES).set_index("state").loc[st, "sha256"],
            "Boundary digest",
        )
        b = pd.read_parquet(work / f"block/results/{st}.parquet").set_index("block_id")
        b = b[b.index.str.startswith(county) & b.route_status.ne("both")]
        ids, g = polygons(path, b)
        t = pd.read_parquet(prev / f"{st}.residential.parquet")
        t = t[t.block_id.isin(b.index)].copy()
        require(
            t.way.is_unique
            and t.housing_units.eq(t.block_id.map(b.housing_units)).all(),
            "Invalid prior",
        )
        audit = {}
        r = controls(b, t, ids, g, audit, county, source, total, st)
        require(
            not r.feature_id.isin(
                pd.read_parquet(
                    root / f"{name}_controls.parquet", columns=["feature_id"]
                ).feature_id
            ).any(),
            "Control overlap",
        )
        r.to_parquet(
            folder / f"{name}_controls.parquet", compression="zstd", index=False
        )
        result[name] = dict(screen=audit, **score(t, b, r))
        print(name, len(r), flush=True)
    with patch.object(
        controls06,
        "TEST",
        {n: s for n, s in TEST.items() if result[n]["screen"]["controls"]},
    ):
        controls06.run(folder, work, folder)
    replay = json.loads((folder / "controls.json").read_text())
    (dest / "misses.json").write_text(
        json.dumps(dict(regions=result, replay=replay), indent=2, allow_nan=False)
        + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
