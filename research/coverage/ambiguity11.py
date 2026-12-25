"""Shadow nearest different edge for match uncertainty. Never replace a primary route."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from blocks import ROOT, ROUTE_DTYPE, digest, require, verify_network
from macomb03 import XY
from model07 import ci


def build():
    path = ROOT / "services/routing/assign.cpp"
    require(
        digest(path)
        == "99db8ddb0a2ec1bd8b331c86384b163162c758a7a854c58f1795a4e8f55692c5",
        "Wrong router",
    )
    code = (
        path.read_text()
        .replace(
            "auto decide=[&](XY point){",
            "auto decide=[&](XY point,U skip,U& found,float& dist){",
        )
        .replace(
            "consider(point,sg,match,kx);", "if(sg.e!=skip)consider(point,sg,match,kx);"
        )
        .replace("row.gap=lround", "found=match.edge;dist=match.gap;row.gap=lround")
    )
    code = (
        code.replace(
            "vector<Result> result",
            "struct Pair {Result first,alt;float d1,d2;}; vector<Pair> result",
        )
        .replace(
            "result[i]=decide(xy[i]);",
            """{
 U first=NA,second=NA;
 Pair p{}; p.d1=p.d2=-1;
 p.first=decide(xy[i],NA,first,p.d1);
 p.alt=decide(xy[i],first,second,p.d2);
 result[i]=p;
 }""",
        )
        .replace("sizeof(Result),count", "sizeof(Pair),count")
    )
    subprocess.run(
        [
            "g++",
            "-O3",
            "-std=c++17",
            "-fopenmp",
            "-I" + str(path.parent),
            "-x",
            "c++",
            "-",
            "-o",
            str(ROOT / "build/bin/ambiguity11"),
        ],
        input=code,
        text=True,
        check=True,
    )


def flag(t):
    return (
        t.status.eq(0)
        & t.d2.ge(0)
        & (t.d2 - t.d1).le(10)
        & (t.alt_status.ne(0) | t.diff_s.ge(60) | t.dest_diff)
    )


def evaluate(t):
    z = dict(
        n=len(t),
        both=int(t.status.eq(0).sum()),
        reference=int(t.ref_status.eq(0).sum()),
        warn=int(t.warn.sum()),
        missing_alt_only_diagnostic=int((t.status.ne(0) & t.alt_status.eq(0)).sum()),
    )
    v = t[t.status.eq(0) & t.ref_status.eq(0)]
    e = v[v.error_s.ge(60)]
    z.update(common=len(v), over_minute=len(e), caught=int(e.warn.sum()))
    for k, g in [("all", v), ("flagged", v[v.warn]), ("other", v[~v.warn])]:
        if not len(g):
            continue
        z[k] = dict(
            rows=len(g),
            tracts=g.block_id.str[:11].nunique(),
            mae_s=float(g.error_s.mean()),
            over_minute=int(g.error_s.ge(60).sum()),
            wrong=int(g.wrong.sum()),
            mean_road_gap=float(g.d1.mean()),
        )
        if g.block_id.str[:11].nunique() > 1:
            z[k]["minute_pct"] = ci(100.0 * g.set_index("block_id").error_s.ge(60))
    return z


def run(folder, work, dest, n):
    root = folder / "p11"
    p, slug = {
        "erie": (folder / "p10/pa", "pennsylvania"),
        "fortbend": (folder / "p10", "texas"),
        "kent": (root, "michigan"),
        "addresses": (root / "addresses", "michigan"),
    }[n]
    verify_network(work, slug)
    a = pd.read_parquet(p / "ways.parquet")
    t = (
        pd.read_parquet(p / (("kent" if n == "addresses" else n) + ".parquet"))
        .set_index("key")
        .loc[a.key]
        .reset_index()
    )
    require(t.key.equals(a.key) and t.block_id.equals(a.block_id), "Lot order")
    with tempfile.TemporaryDirectory(dir=root) as d:
        f = Path(d).resolve() / "probe.xy"
        t[XY].to_numpy("<i4").tofile(f)
        subprocess.run(
            [str(ROOT / "build/bin/ambiguity11"), slug, str(f)],
            cwd=work,
            env=dict(os.environ, OMP_NUM_THREADS="3"),
            check=True,
        )
        r = np.fromfile(
            str(f) + ".routes",
            dtype=np.dtype(
                [
                    ("first", ROUTE_DTYPE),
                    ("alt", ROUTE_DTYPE),
                    ("d1", "<f4"),
                    ("d2", "<f4"),
                ]
            ),
        )
    require(len(r) == len(t), "Replay count")
    for c in ROUTE_DTYPE.names:
        require(np.array_equal(t[c].fillna(0).to_numpy(), r["first"][c]), c)
        t["alt_" + c] = r["alt"][c]
    t["d1"], t["d2"] = r["d1"], r["d2"]
    require((t.d2.lt(0) | t.d2.ge(t.d1 - 0.01)).all(), "Reversed match order")
    t["ref_status"] = a.status
    for field, b in [
        ("diff_s", t.filter(regex="^alt_").rename(columns=lambda c: c[4:])),
        ("error_s", a),
    ]:
        t[field] = pd.concat(
            [
                (
                    t[c + "_seconds"].astype(float) - b[c + "_seconds"].astype(float)
                ).abs()
                for c in ["clinic", "accredited"]
            ],
            axis=1,
        ).max(axis=1)
    t["dest_diff"] = (
        t.clinic_id.ne(t.alt_clinic_id) | t.accredited_id.ne(t.alt_accredited_id)
    ).fillna(False)
    t["wrong"] = (
        t.clinic_id.ne(a.clinic_id) | t.accredited_id.ne(a.accredited_id)
    ).fillna(False)
    t["warn"] = flag(t)
    t.loc[t.alt_status.ne(0), "diff_s"] = np.nan
    t.to_parquet(root / (n + "_shadow.parquet"), compression="zstd", index=False)
    z = evaluate(t)
    print(n, z, flush=True)
    (dest / (n + "_shadow.json")).write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    build()
    for name in sys.argv[4:]:
        run(*map(Path, sys.argv[1:4]), name)
