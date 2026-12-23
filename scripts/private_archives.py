"""Create private, independently testable ZIPs of a checked normalized dataset."""
import sys, zipfile, hashlib, json, csv
from pathlib import Path

src, target = map(Path, sys.argv[1:])
target.mkdir(parents=True, exist_ok=True)
version = src.name
manifest = json.loads((src/'manifest.json').read_text())
sizes = {r['path']:r['bytes'] for r in manifest['shards']}
files = []
for path in sorted(sizes):
    if path.startswith(('housing/','parcels/')):
        files.append([path, 'access/'+path])
    if path.startswith('access/grid/'):
        files.append([path])
packs = [[]]
n = 0
for pair in files:
    weight = sum(sizes[p] for p in pair)
    if n+weight > 430_000_000:
        packs.append([])
        n = 0
    packs[-1].extend(pair)
    n += weight
if sorted(sum(packs, [])) != sorted(sizes):
    raise ValueError('Archive plan misses a shard')
index = {path:i for i, paths in enumerate(packs, 1) for path in paths}
for entry in manifest['shards']:
    entry['volume'] = index[entry['path']]
notes = f"""HeartAccess | Private research files | {version}

Extract the {len(packs)} volumes to one directory. Each contains the same manifest and DuckDB views.
Keep the archives private. Individual observations and route outputs have separate source rights.
Every shard has a SHA-256 checksum, row count, key and volume number in manifest.json.
The source registers, credits, selection rules and original input checksums are under provenance/.

Start DuckDB in this directory. Run .read views.sql and then try the following query.

SELECT count(*) AS parcels, count(accredited_id) AS both, median(extra_minutes) AS minutes
FROM parcel_trips WHERE state='VA' AND zcta='22003';

Expected result is 16538 records, 16530 paired and 17.63 minutes.
Use block_trips for 2020 housing-unit weighting. Grid_trips holds one block per selected
cell in a state and ZIP area without parcels. Count each selected cell once, including
failed routes in the denominator. Never add parcel, block or cell counts to one another.
See the study methodology at https://github.com/RoyceLeonD/heartaccess.
"""
for i, paths in enumerate(packs, 1):
    p = target/f'HeartAccess-Research-{version}-{i:02d}-of-{len(packs):02d}.zip'
    with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        z.writestr('README.md', notes)
        z.writestr('manifest.json', json.dumps(manifest, indent=2)+'\n')
        z.write(src/'views.sql','views.sql')
        if i==1:
            for f in sorted((src/'provenance').rglob('*')):
                if f.is_file():
                    z.write(f, str(f.relative_to(src)))
        for f in paths:
            z.write(src/f, f)
    with zipfile.ZipFile(p) as z:
        if z.testzip() is not None:
            raise ValueError(p)
    print(i, len(paths), p.stat().st_size, p.name, flush=True)
