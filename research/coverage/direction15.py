"""Replay the primary match and measure alternatives, including a third disjoint edge."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from ambiguity11 import evaluate, flag
from blocks import ROOT, ROUTE_DTYPE, digest, require, verify_network
from macomb03 import XY


def third(code):
    """Exclude edges incident to either of the first two matched edges."""
    i = code.index("if(skip==NA")
    j = code.index("{", i)
    expr = code[i + 3 : j].strip()[:-1]
    code = (
        code[:i]
        + "if(("
        + expr
        + ") && ("
        + expr.replace("skip", "skip2")
        + "))"
        + code[j:]
    )
    code = (
        code.replace("U skip,U& found", "U skip,U skip2,U& found")
        .replace("decide(xy[i],NA,first", "decide(xy[i],NA,NA,first")
        .replace(
            "p.alt=decide(xy[i],first,second,",
            """U third=NA;
        decide(xy[i],first,NA,second,p.d2,p.x2,p.y2);
        p.d2=-1;p.x2=p.y2=0;
        p.alt.status=2; if(second!=NA)p.alt=decide(xy[i],first,second,third,""",
        )
    )
    require("roads[skip2]" in code and "second,third" in code, "Third edge patch")
    return code


def build(independent):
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
    if independent:
        code = (
            code.replace("Label best;", "Id a,b;Label best;")
            .replace("Street st;", "Street st;st.a=a.a;st.b=a.b;")
            .replace(
                "if(sg.e!=skip)",
                """if(skip==NA || (sg.e!=skip
                   && roads[skip].a!=roads[sg.e].a && roads[skip].b!=roads[sg.e].a
                   && roads[skip].a!=roads[sg.e].b && roads[skip].b!=roads[sg.e].b))""",
            )
        )
        require("roads[skip].a" in code and "st.b=a.b" in code, "Endpoint patch")
    code = (
        code.replace("float& dist){", "float& dist,float& ox,float& oy){")
        .replace("float d1,d2;", "float d1,d2,x1,y1,x2,y2;")
        .replace("first,p.d1);", "first,p.d1,p.x1,p.y1);")
        .replace("second,p.d2);", "second,p.d2,p.x2,p.y2);")
        .replace(
            "consider(point,sg,match,kx);",
            """{
            double x=(point.x-sg.a.x)*kx,y=(point.y-sg.a.y)*.11116;
            double vx=(sg.b.x-sg.a.x)*kx,vy=(sg.b.y-sg.a.y)*.11116;
            double t=clamp((x*vx+y*vy)/max(1e-10,vx*vx+vy*vy),0.,1.);
            double d2=(x-t*vx)*(x-t*vx)+(y-t*vy)*(y-t*vy);
            if(d2<match.gap*match.gap){ox=t*vx-x;oy=t*vy-y;}
            consider(point,sg,match,kx);
        }""",
        )
    )
    if independent == 2:
        code = third(code)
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
            str(ROOT / "build/bin/direction15"),
        ],
        input=code,
        text=True,
        check=True,
    )


def run(folder, work, dest, n, independent):
    root = folder / "p15"
    suffix = (
        "_third" if independent == 2 else "_independent" if independent else "_shadow"
    )
    p, slug = root, "texas"
    if n in ("control", "alpha"):
        if independent != 2:
            return  # use pass 14 outputs
        p = folder / "p14"
        if n == "alpha":
            p = p / "dual"
    verify_network(work, slug)
    a = pd.read_parquet(p / "ways.parquet")
    t = pd.read_parquet(p / (n + ".parquet")).set_index("key").loc[a.key].reset_index()
    require(t.key.equals(a.key) and t.block_id.equals(a.block_id), "Lot order")
    with tempfile.TemporaryDirectory(dir=root) as d:
        f = Path(d).resolve() / "probe.xy"
        t[XY].to_numpy("<i4").tofile(f)
        subprocess.run(
            [str(ROOT / "build/bin/direction15"), slug, str(f)],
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
                    *((c, "<f4") for c in ("x1", "y1", "x2", "y2")),
                ]
            ),
        )
    require(len(r) == len(t), "Replay count")
    for c in ROUTE_DTYPE.names:
        require(np.array_equal(t[c].fillna(0).to_numpy(), r["first"][c]), c)
        t["alt_" + c] = r["alt"][c]
    t["d1"], t["d2"] = r["d1"], r["d2"]
    require((t.d2.lt(0) | t.d2.ge(t.d1 - 0.01)).all(), "Reversed match order")
    for i in ["1", "2"]:
        for c in ("x", "y"):
            t[c + i] = r[c + i]
        ok = t["d" + i].ge(0)
        require(
            np.allclose(
                np.hypot(t["x" + i][ok], t["y" + i][ok]), t["d" + i][ok], atol=0.001
            ),
            "Projection gap",
        )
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
    t.to_parquet(root / (n + suffix + ".parquet"), compression="zstd", index=False)
    z = evaluate(t)
    print(n, z, flush=True)
    (dest / (n + suffix + ".json")).write_text(json.dumps(z, indent=2) + "\n")


if __name__ == "__main__":
    for independent in (0, 1, 2):
        build(independent)
        for name in sys.argv[4:]:
            run(*map(Path, sys.argv[1:4]), name, independent)
