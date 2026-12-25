"""Convert complete LOJIC captures to WGS84 without changing record order."""

import gzip
import json
import sys
from pathlib import Path

import pandas as pd
import pyogrio
import shapely as sh
from blocks import require
from lojic13 import FIELDS, URL, N, check
from pyproj import Transformer
from screen10 import valid


def normalize(root, n):
    d = root / n
    ids = json.loads((root / (n + ".json")).read_text())
    require(
        json.loads((d / "complete.json").read_text())
        == dict(n=N[n], url=URL[n], fields=FIELDS[n])
        and ids == sorted(set(ids))
        and len(ids) == N[n],
        "Incomplete",
    )
    rows = []
    tr = Transformer.from_crs(2246, 4326, always_xy=True).transform
    for off in range(0, N[n], 2000):
        doc = json.loads(gzip.decompress((d / f"{off}.json.gz").read_bytes()))
        chunk = ids[off : off + 2000]
        check(doc, n, chunk)
        doc.pop("exceededTransferLimit", None)
        a = pyogrio.read_dataframe(json.dumps(doc).encode())
        require(a.OBJECTID.tolist() == chunk and a.crs.to_epsg() == 2246, "Decode")
        t = pd.DataFrame(a.drop(columns="geometry"))
        g = a.geometry.to_numpy()
        w = sh.transform(g, tr, interleaved=False)
        if n == "addr":
            t["x"], t["y"] = sh.get_x(w), sh.get_y(w)
        else:
            w[~valid(g) | ~valid(w)] = None
            if n == "ky":
                c = sh.centroid(g)
                t["x"], t["y"] = tr(sh.get_x(c), sh.get_y(c))
            t["wkb"] = sh.to_wkb(w)
        rows.append(t)
    b = pd.concat(rows, ignore_index=True)
    require(len(b) == N[n] and b.OBJECTID.is_unique, "Row total")
    b.to_parquet(root / (n + ".parquet"), compression="zstd", index=False)
    print(n, len(b), flush=True)


if __name__ == "__main__":
    for k in sys.argv[2:]:
        normalize(Path(sys.argv[1]), k)
