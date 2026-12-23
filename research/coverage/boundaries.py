"""Restore only the requested TIGER archives, verified against the study manifest."""

import argparse
import csv
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from blocks import SOURCES, digest, require


def collect(row, cache):
    file = cache / (row["state"] + ".zip")
    source = row["url"]
    require(source.startswith("https://www2.census.gov/geo/tiger/TIGER2025/TABBLOCK20/"), "Unexpected source")
    if file.is_file():
        require(digest(file) == row["sha256"], "Boundary checksum changed, use a fresh directory")
        return
    for attempt in range(3):
        try:
            with tempfile.TemporaryDirectory(dir=cache) as folder:
                temp = Path(folder) / file.name
                with requests.get(source, timeout=(15, 90), stream=True) as resp:
                    resp.raise_for_status()
                    with temp.open("wb") as stream:
                        for block in resp.iter_content(1 << 20):
                            stream.write(block)
                require(digest(temp) == row["sha256"], "Boundary checksum mismatch for " + row["state"])
                temp.replace(file)
                print("Verified", file, file.stat().st_size, flush=True)
                return
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(3 * 2**attempt)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("states", nargs="+")
    args = p.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    with SOURCES.open(encoding="utf-8-sig") as file:
        manifest = {row["state"]: row for row in csv.DictReader(file)}
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda state: collect(manifest[state], args.cache), sorted(set(args.states))))
