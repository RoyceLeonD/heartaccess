"""Verify every migrated column against the original checkpoint, in bounded batches."""
import argparse
import json
from pathlib import Path

import pyarrow.parquet as pq

from services.validation.files import digest, check


def verify(source, out):
    manifest = json.loads((out/'manifest.json').read_text())
    total, checks = 0, 0
    for rec in manifest['shards']:
        name = rec['path']
        file = out/name
        check(digest(file) == rec['sha256'] and file.stat().st_size == rec['bytes'], name)
        if name.startswith('access/'):
            continue
        parts = Path(name).parts
        state = parts[1].split('=')[1]
        if parts[0] == 'parcels':
            sid = int(parts[2].split('=')[1])
            original = source/'nat/zout'/f'{state}-{sid:03d}.parquet'
        else:
            original = source/'block/results'/f'{state}.parquet'
        tables = [pq.ParquetFile(p) for p in (original, file, out/'access'/name)]
        check(all(t.metadata.num_rows == rec['rows'] for t in tables), name)
        streams = [t.iter_batches(batch_size=65536) for t in tables]
        for before, obs, routes in zip(*streams, strict=True):
            for piece in (obs, routes):
                check(before.select(piece.schema.names).equals(piece), name)
            check(set(obs.schema.names) | set(routes.schema.names) == set(before.schema.names), name)
            check(set(obs.schema.names) & set(routes.schema.names) == set(rec['key']), name)
            total += len(before)
        checks += 1
        if checks % 100 == 0:
            print('Compared', checks, 'files,', total, 'rows', flush=True)
    check(total == manifest['counts']['parcels'] + manifest['counts']['blocks'], 'Incomplete check')
    print('All columns match', checks, 'source files and', total, 'observations')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('out', type=Path)
    a = p.parse_args()
    verify(a.source, a.out)
