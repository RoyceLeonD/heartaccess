"""Resumable Texas parcel intake for a private study checkpoint. No owner fields."""

import argparse
import concurrent.futures
import hashlib
import json
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import shapely as sh
from blocks import digest, require, verify_network

# County, FIPS, ArcGIS item, service layer, parcel ID field.
LAYERS = {
    "Bell": (
        "48027",
        "6edf878a32924eb098c8dc1c0f53ce6c",
        "https://services7.arcgis.com/EHW2HuuyZNO7DZct/arcgis/rest/services/BellCADWebService/FeatureServer/0",
        "prop_id",
    ),
    "Caldwell": (
        "48055",
        "71dce23f254f48afaa039a6b296dc5ce",
        "https://services.arcgis.com/rVxY74DxxIDrDbc0/arcgis/rest/services/Caldwell_CAD_Parcel_Map/FeatureServer/1",
        "Prop_ID",
    ),
    "Cameron": (
        "48061",
        "612ad658bd8047fbb4f413eda78da901",
        "https://services2.arcgis.com/6oaLMZEZlktbQpyi/arcgis/rest/services/City_of_Brownsville_Properties_Jan_2025_view/FeatureServer/3",
        "PROP_ID",
    ),
    "Galveston": (
        "48167",
        "13f8018c633a4e74a4f8d5d74be31288",
        "https://services2.arcgis.com/uGo7PKALPg93ZiO2/arcgis/rest/services/Galveston_County_Appraisal_District_Parcels_and_Lot_Lines/FeatureServer/2",
        "GEOID",
    ),
}
SESSION = threading.local()


def get(url, **params):
    if not hasattr(SESSION, "http"):
        SESSION.http = requests.Session()
    for attempt in range(3):
        try:
            r = SESSION.http.get(url, params={"f": "json", **params}, timeout=(15, 75))
            if r.status_code in (401, 403, 404):
                raise ValueError("Not publicly accessible")
            r.raise_for_status()
            result = r.json()
            if "error" in result:
                raise ValueError(str(result["error"])[:150])
            return result
        except (requests.RequestException, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(3 * 2**attempt)


def capture(name):
    fips, item, url, pid = LAYERS[name]
    layer = get(url)
    require(layer.get("geometryType") == "esriGeometryPolygon", "Need county polygons")
    require(
        layer.get("serviceItemId", item) == item and pid in {f["name"] for f in layer["fields"]},
        "Source changed",
    )
    ids = sorted(get(url + "/query", where="1=1", returnIdsOnly="true")["objectIds"])
    count = get(url + "/query", where="1=1", returnCountOnly="true")["count"]
    require(count == len(ids) == len(set(ids)) and count > 0, "Incomplete ID inventory")
    meta = dict(
        county=name,
        fips=fips,
        item=item,
        url=url,
        pid=pid,
        oid=layer["objectIdField"],
        count=count,
        revision=layer["editingInfo"]["lastEditDate"],
        id_hash=hashlib.sha256(np.asarray(ids, dtype="<i8").tobytes()).hexdigest(),
    )
    return meta, ids


class Buildings:
    def __init__(self, work):
        verify_network(work, "texas")
        with np.load(work / "nat/building/texas.npz", allow_pickle=False) as data:
            self.points = sh.points(data["x"], data["y"])
            self.tags = data["kind"]
            self.ways = data["ids"]
        self.tree = sh.STRtree(self.points)

    def screen(self, features):
        geometry = [json.dumps(f["geometry"]) if f.get("geometry") else None for f in features]
        polygons = sh.from_geojson(geometry, on_invalid="ignore")
        valid = sh.is_valid(polygons) & ~sh.is_empty(polygons) & np.isin(sh.get_type_id(polygons), [3, 6])
        polygons[~valid] = None
        pi, bi = self.tree.query(polygons, predicate="contains")
        order = np.lexsort((self.ways[bi], pi))
        sel, idx = np.unique(pi[order], return_index=True)
        hit = bi[order[idx]]
        way = np.full(len(features), -1, dtype="int64")
        tag = np.full(len(features), "", dtype=object)
        x = np.full(len(features), np.nan)
        y = np.full(len(features), np.nan)
        way[sel] = self.ways[hit]
        tag[sel] = self.tags[hit]
        x[sel] = sh.get_x(self.points[hit])
        y[sel] = sh.get_y(self.points[hit])
        return dict(valid_geometry=valid, way=way, kind=tag, x=x, y=y)


def page(meta, ids, buildings):
    oid, pid = meta["oid"], meta["pid"]
    class_rule = meta["county"] == "Cameron"
    fields = [oid, pid]
    if class_rule:
        fields.extend(["pYear", "stateCd", "lvgArea", "yrBuilt", "impHS", "impNHS"])
    params = dict(where=f"{oid} BETWEEN {ids[0]} AND {ids[-1]}", outSR=4326, outFields=",".join(fields))
    if class_rule:
        params.update(returnGeometry="false", returnCentroid="true", resultType="standard")
    else:
        params.update(returnGeometry="true", f="geojson")
    data = get(meta["url"] + "/query", **params)
    rows = data["features"]
    if len(rows) != len(ids) or data.get("exceededTransferLimit"):
        require(len(ids) > 1 and len(rows) > 0, "Non-matching page")
        n = len(ids) // 2
        return pd.concat([page(meta, sub, buildings) for sub in (ids[:n], ids[n:])], ignore_index=True)
    frame = pd.DataFrame([(r["attributes"] if class_rule else r["properties"]) for r in rows], columns=fields)
    require(sorted(frame[oid]) == ids, "Wrong feature IDs")
    frame = frame.rename(columns={oid: "feature_id", pid: "parcel_id"})
    frame["parcel_id"] = (
        frame.parcel_id.astype("string").str.strip().str.replace(r"^([0-9]+)\.0$", r"\1", regex=True)
    )
    if class_rule:
        for coordinate in ["x", "y"]:
            frame[coordinate] = [(r.get("centroid") or {}).get(coordinate) for r in rows]
    else:
        for k, v in buildings.screen(rows).items():
            frame[k] = v
    return frame.sort_values("feature_id")


def fetch(name, cache, buildings, workers):
    meta, ids = capture(name)
    out = cache / name
    out.mkdir(exist_ok=True, parents=True)
    marker = out / "source.json"
    if marker.exists():
        require(json.loads(marker.read_text()) == meta, "Open a new checkpoint for changed source " + name)
    else:
        marker.write_text(json.dumps(meta, indent=2) + "\n")
    step = 10000 if name == "Cameron" else 2000
    pages = [ids[i : i + step] for i in range(0, len(ids), step)]
    print(name, "rows", len(ids), "pages", len(pages), flush=True)

    def one(part):
        path = out / (str(part[0]) + ".parquet")
        if not path.is_file():
            frame = page(meta, part, buildings)
            frame.to_parquet(path.with_suffix(".partial"), compression="zstd", index=False)
            path.with_suffix(".partial").replace(path)
            time.sleep(0.35)
        require(pd.read_parquet(path, columns=["feature_id"]).feature_id.tolist() == part, "Stale page")
        return path

    files = [one(pages[0])]
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        for i, f in enumerate(pool.map(one, pages[1:]), 2):
            if i % 15 == 0:
                print(name, i, "of", len(pages), flush=True)
            files.append(f)
    current, _ = capture(name)
    require(meta == current, "Layer changed during acquisition")
    (out / "pages.json").write_text(json.dumps({f.name: digest(f) for f in files}, indent=2) + "\n")
    print("complete", name, len(ids), len(files), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--workers", type=int, default=3, choices=[1, 2, 3, 4])
    p.add_argument("county", nargs="+", choices=sorted(LAYERS))
    args = p.parse_args()
    buildings = Buildings(args.work) if any(k != "Cameron" for k in args.county) else None
    errors = []
    for county in args.county:
        try:
            fetch(county, args.cache, buildings, args.workers)
        except Exception as exc:
            errors.append(county)
            print("Hold", county, type(exc).__name__, str(exc)[:200], flush=True)
    require(not errors, "Incomplete counties " + str(errors))
