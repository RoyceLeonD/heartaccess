"""Split the checked study checkpoint into versioned observations and route tables.

Run from the repo root with python -m datasets.access.migrate SOURCE DIST OUTPUT.
No network requests. SOURCE holds nat/zout, nat/summary and block/results.
DIST is the matching static site root. OUTPUT is a private research directory.
"""
import argparse
import csv
import json
import shutil
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from datasets.access.schema import BLOCK_ROUTES, PARCEL_ROUTES
from datasets.parcels import schema as parcels
from datasets.housing import schema as housing
from services.geography.grid import sample
from services.validation.files import digest, check


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def migrate(source, dist, out):
    summary, data = source/'nat/summary', dist/'data'
    metadata = json.loads((data/'manifest.json').read_text())
    states = metadata['states_available']
    check(len(set(states)) == 51, 'Incomplete geography')
    out.mkdir(exist_ok=True, parents=True)
    db = duckdb.connect(config={'threads': 3, 'memory_limit': '1050MB'})
    catalog, parcel_keys = [], set()

    def save(table, name, keys):
        target = out/name/'part-000.parquet'
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix('.partial')
        pq.write_table(table.replace_schema_metadata(), temp, compression='zstd',
                       compression_level=4, row_group_size=250000)
        temp.replace(target)
        catalog.append(dict(path=str(target.relative_to(out)), rows=len(table),
                            key=keys, bytes=target.stat().st_size, sha256=digest(target)))

    def split(path, partition, schema, route_cols, category, state):
        table = pq.ParquetFile(path).read()
        check(set(table.column_names) == set(schema.OBSERVATION + route_cols), path)
        db.register('observations', table)
        pk = ','.join(schema.KEY)
        ok = db.execute(f"""SELECT count(*)=count(distinct ({pk})), bool_and(state=?),
          count(accredited_id), count(clinic_id), count(*) FILTER (
          WHERE accredited_id IS NOT NULL AND clinic_id IS NULL),
          count(*) FILTER (WHERE zcta IS NOT NULL AND NOT regexp_full_match(zcta,'[0-9]{{5}}'))
          FROM observations""", [state]).fetchall()[0]
        check(ok[0] and ok[1] and not ok[4] and not ok[5], (path, ok))
        check(all(table[k].null_count == 0 for k in schema.KEY), path)
        save(table.select(schema.OBSERVATION), category+'/'+partition, schema.KEY)
        save(table.select(schema.KEY+route_cols), 'access/'+category+'/'+partition, schema.KEY)
        db.unregister("observations")
        return table, ok

    rows = csv_rows(summary/'validation.csv')
    check(len(rows) == metadata['sources'] == len({r['source_id'] for r in rows}), 'Source count')
    counts = dict(parcels=0, any_routes=0, paired_routes=0, blocks=0, housing_units=0, grid=0)
    for i, rec in enumerate(rows):
        state, sid = rec['state'], int(rec['source_id'])
        path = source/'nat/zout'/f'{state}-{sid:03d}.parquet'
        check(state in states and path.name == rec['filename'] and digest(path) == rec['sha256'], path)
        table, result = split(path, f'state={state}/source={sid}', parcels, PARCEL_ROUTES, 'parcels', state)
        check(table['source_id'].unique().to_pylist() == [sid], path)
        check((len(table),result[3],result[2]) ==
              tuple(int(rec[k]) for k in ['records','clinic_routes','accredited_routes']), path)
        parcel_keys.update((state,z) for z in table['zcta'].unique().to_pylist() if z)
        for key, value in zip(('parcels','any_routes','paired_routes'), (len(table),result[3],result[2])):
            counts[key] += value
        del table
        if i % 50 == 0:
            print('Checked parcel files',i+1,counts['parcels'],flush=True)
    national = json.loads((data/'national.json').read_text())[0]
    for key, field in [('parcels','records'),('any_routes','clinic_routes'),('paired_routes','accredited_routes')]:
        check(counts[key] == national[field], key)
    for st in states:
        path = source/'block/results'/f'{st}.parquet'
        block, _ = split(path, 'state='+st, housing, BLOCK_ROUTES, 'housing', st)
        df = block.select(housing.OBSERVATION).to_pandas()
        check((df.housing_units > 0).all() and df.block_id.str.fullmatch('[0-9]{15}').all(), path)
        counts['blocks'] += len(df)
        counts['housing_units'] += int(df.housing_units.sum())
        pick = sample(df, parcel_keys)
        expected = json.loads((data/'estimates/zip'/f'{st}.json').read_text())
        check(pick.groupby('zcta').size().to_dict() ==
              {r['zcta']:r['sample_cells'] for r in expected if r['sample_cells']}, st)
        save(pa.Table.from_pandas(pick, preserve_index=False), 'access/grid/state='+st,
             ('state','zcta','cell_x','cell_y'))
        counts['grid'] += len(pick)
    check(counts['blocks'] == metadata['housing']['blocks'], counts)
    check(counts['housing_units'] == metadata['housing']['housing_units'], counts)
    check(counts['grid'] == metadata['estimates']['sample_cells'], counts)
    expected_files = {i['path'] for i in catalog}
    check(expected_files == {str(p.relative_to(out)) for p in out.rglob('*.parquet')}, 'Stale shard')
    shutil.copyfile(Path(__file__).with_name('views.sql'), out/'views.sql')
    manifest = dict(snapshot=metadata['snapshot'], version=metadata['version'], distribution='private',
                    counts=counts, shards=catalog)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(counts, len(catalog), 'shards', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'dist', 'out'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    migrate(args.source, args.dist, args.out)
