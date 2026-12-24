"""Cross-vintage key audit. Contains information licensed under the Open Geo-Spatial Data License – Will County."""

import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from blocks import require
from macomb03 import grid
from macomb_intake import query

URL = "https://gis.willcountyillinois.com/hosting/rest/services/Hosted/Map/FeatureServer/5"
N = 282294


def inventory():
    m = query(URL)
    require(
        m["name"] == "WillCounty_Tax_Map_Parcels_LY_02052026"
        and m["editingInfo"]["lastEditDate"] == 1793026185399,
        "Changed layer",
    )
    ids = query(URL + "/query", where="1=1", returnIdsOnly="true")
    n = query(URL + "/query", where="1=1", returnCountOnly="true")["count"]
    require(
        not ids.get("exceededTransferLimit")
        and n == N
        and sorted(ids["objectIds"]) == list(range(1, N + 1)),
        "ID gaps",
    )


def acquire(cache):
    inventory()

    def page(start):
        end = min(start + 1999, N)
        p = cache / f"{start:06d}.json.gz"
        if p.exists():
            data = json.loads(gzip.decompress(p.read_bytes()))
        else:
            data = query(
                URL + "/query",
                where=f"fid BETWEEN {start} AND {end}",
                outFields="fid,pin,globalid,subtype",
                returnGeometry="false",
            )
            time.sleep(0.5)
        a = [x["attributes"] for x in data["features"]]
        require(
            not data.get("exceededTransferLimit")
            and sorted(t["fid"] for t in a) == list(range(start, end + 1))
            and all(set(t) == {"fid", "pin", "globalid", "subtype"} for t in a),
            "Bad page",
        )
        if not p.exists():
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(
                gzip.compress(json.dumps(data, separators=(",", ":")).encode(), mtime=0)
            )
            tmp.replace(p)

    cache.mkdir(exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        for i, _ in enumerate(pool.map(page, range(1, N + 1, 2000)), 1):
            if not i % 10:
                print(i, flush=True)
    inventory()
    (cache / "verified").write_text(URL + "\n")


def compare(cache, dest):
    folder = cache / "will_keys"
    require((folder / "verified").read_text().strip() == URL, "Incomplete")
    a = pd.DataFrame(
        [
            f["attributes"]
            for p in sorted(folder.glob("*.json.gz"))
            for f in json.loads(gzip.decompress(p.read_bytes()))["features"]
        ]
    )
    require(len(a) == N and sorted(a.fid) == list(range(1, N + 1)), "Bad IDs")
    b = pd.read_parquet(
        cache / "will_source.parquet", columns=["PIN", "Globalid", "SUBTYPE"]
    )
    b.columns = b.columns.str.lower()
    s = pd.read_parquet(cache / "will.parquet")
    for t in (a, b):
        t["key"] = t.globalid.str.strip("{}").str.upper()
        t["unique_pin"] = ~t.pin.duplicated(keep=False) & t.pin.notna()
    x = a.merge(b, on="key", validate="1:1", suffixes=("_old", "_new"))
    stable = (
        x.pin_old.eq(x.pin_new)
        & x.unique_pin_old
        & x.unique_pin_new
        & x.subtype_old.eq(x.subtype_new)
    )
    s["stable_key"] = s.Globalid.str.strip("{}").str.upper().isin(x.loc[stable, "key"])
    common = a[a.unique_pin].merge(
        b[b.unique_pin], on="pin", validate="1:1", suffixes=("_old", "_new")
    )
    same = common.subtype_old.eq(common.subtype_new)
    s["repeat_pin"] = s.PIN.isin(common.loc[same, "pin"])
    s[["PIN", "Globalid", "stable_key", "repeat_pin"]].to_parquet(
        cache / "will_flags.parquet", compression="zstd", index=False
    )
    r = {
        "february": len(a),
        "november": len(b),
        "shared_globalid": len(x),
        "globalid_only_february": len(a) - len(x),
        "globalid_only_november": len(b) - len(x),
        "pin_changed": int(x.pin_old.ne(x.pin_new).sum()),
        "shared_pins": len(set(a.pin) & set(b.pin)),
        "same_unique_pin_id_subtype": int(stable.sum()),
        "candidate_stable": int(s.stable_key.sum()),
        "paired_stable": int((s.stable_key & s.status.eq(0)).sum()),
    }
    r.update(
        february_pins=a.pin.nunique(),
        november_pins=b.pin.nunique(),
        unique_both=len(common),
        unique_both_same_subtype=int(same.sum()),
        candidate_repeat_pin=int(s.repeat_pin.sum()),
        paired_repeat_pin=int((s.repeat_pin & s.status.eq(0)).sum()),
    )
    grid(s[s.repeat_pin], dest, r, "IL", "east-north-central", "will_repeat_grid.csv")
    if s.stable_key.any():
        q = s[s.stable_key]
        r["stable_zctas"] = q.zcta.nunique()
        r["stable_status"] = q.status.value_counts().to_dict()
        grid(q, dest, r, "IL", "east-north-central", "will_stable_grid.csv")
    print(r)
    (dest / "will_keys.json").write_text(json.dumps(r, indent=2) + "\n")


if __name__ == "__main__":
    cache, dest = map(Path, sys.argv[1:3])
    if sys.argv[3:] == ["acquire"]:
        acquire(cache / "will_keys")
    compare(cache, dest)
