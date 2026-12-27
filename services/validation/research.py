"""Verify the research catalog independently of the public site, with optional local files."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from datasets.lookups.repository import ROOT, table, zip_files
from datasets.parcels.schema import KEY as PARCEL_KEY
from datasets.housing.schema import KEY as BLOCK_KEY
from services.validation.files import check, digest


def verify(version, extracted=None, volumes=None):
    check(re.fullmatch(r'20\d\d\.\d\d\.\d\d', version), 'Invalid version')
    folder = ROOT/'releases'/version
    release = json.loads((folder/'manifest.json').read_text())
    data = json.loads((folder/'research.json').read_text())
    check(data['snapshot'] == release['snapshot'] and data['version'] == release['lookup_id'], version)
    expected = {}
    sources = table(ROOT/'datasets/parcels/sources'/version/'validation.csv')
    states = table(ROOT/'datasets/housing/sources'/version/'sources.csv')
    grid = Counter()
    for path in zip_files(version, 'grid'):
        for row in table(path):
            grid[row['state']] += int(row['sample_cells'])
    for row in sources:
        path = f"parcels/state={row['state']}/source={int(row['source_id'])}/part-000.parquet"
        expected[path] = expected['access/'+path] = (int(row['records']), list(PARCEL_KEY))
    for row in states:
        part = f"state={row['state']}/part-000.parquet"
        expected['housing/'+part] = expected['access/housing/'+part] = (int(row['with_housing']), list(BLOCK_KEY))
        expected['access/grid/'+part] = (grid[row['state']], ['state','zcta','cell_x','cell_y'])
    check(len(expected) == len(data['shards']) == 2*release['counts']['parcel_sources']+3*51, 'Shard count')
    check(data['counts'] == dict(parcels=release['counts']['parcels'],
        any_routes=sum(int(r['clinic_routes']) for r in sources),
        paired_routes=sum(int(r['accredited_routes']) for r in sources),
        blocks=sum(int(r['with_housing']) for r in states),
        housing_units=release['counts']['housing_units'], grid=release['counts']['grid_cells']), 'Study totals')
    check(sum(grid.values()) == data['counts']['grid'], 'Grid totals')
    check(sum(int(r['records']) for r in sources) == data['counts']['parcels'], 'Parcel totals')
    check(sum(int(r['housing_units']) for r in states) == data['counts']['housing_units'], 'Housing totals')

    def match(path, entry):
        check(path.is_file() and not path.is_symlink() and path.stat().st_size == entry['bytes']
              and digest(path) == entry['sha256'], path)

    for item in data['shards']:
        name = item['path']
        check(expected.pop(name, None) == (item['rows'],item['key']), name)
        check(item['bytes'] > 0 and re.fullmatch('[a-f0-9]{64}', item['sha256']), name)
        check(1 <= item['volume'] <= len(data['volumes']), name)
        if extracted:
            match(extracted/name, item)
    if extracted:
        check({str(p.relative_to(extracted)) for p in extracted.rglob('*.parquet')} ==
              {i['path'] for i in data['shards']}, 'Unlisted Parquet files')
        check((extracted/'views.sql').read_bytes() == (ROOT/'datasets/access/views.sql').read_bytes(), 'SQL views')
    count = len(data['volumes'])
    start = 1
    if 'base_release' in data:
        base = data['base_release']
        check(re.fullmatch(r'20\d\d\.\d\d\.\d\d', base) and base < version, 'Invalid baseline')
        prior = json.loads((ROOT/'releases'/base/'research.json').read_text())
        start = len(prior['volumes']) + 1
        check(count == start and data['volumes'][:-1] == prior['volumes'], 'Baseline volumes')
        check([s for s in data['shards'] if s['volume'] < start] == prior['shards'], 'Baseline shards')
        check(data['volumes'][-1]['name'] == f'HeartAccess-Research-{version}-delta.zip', 'Delta volume')
    for i, item in enumerate(data['volumes'],1):
        if 'base_release' not in data:
            check(item['name'] == f'HeartAccess-Research-{version}-{i:02d}-of-{count:02d}.zip', item['name'])
        if volumes:
            match(volumes/item['name'], item)
    return len(data['shards'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', default=(ROOT/'releases/active').read_text().strip())
    parser.add_argument('--extracted', type=Path)
    parser.add_argument('--volumes', type=Path)
    a = parser.parse_args()
    print('Verified',verify(a.version, a.extracted, a.volumes),'research catalog entries')
