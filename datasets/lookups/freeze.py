"""Import an approved, aggregate-only lookup directory. No raw input directories are copied."""
import argparse
import json
import re
from pathlib import Path
from datasets.lookups.repository import (files, inventory, table, write_csv, ROOT, BASES,
                                        PUBLIC_COLUMNS, check)

# Only the geographic portion of the original publisher account is used when
# a personal email was supplied as the account name. The source URL is retained.
CONTACT = re.compile(r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}')
GROUPS = {
    'new-england':'CT ME MA NH RI VT', 'middle-atlantic':'NJ NY PA',
    'east-north-central':'IL IN MI OH WI','west-north-central':'IA KS MN MO NE ND SD',
    'south-atlantic':'DE DC FL GA MD NC SC VA WV','east-south-central':'AL KY MS TN',
    'west-south-central':'AR LA OK TX','mountain':'AZ CO ID NM MT UT NV WY',
    'pacific':'AK CA HI OR WA'
}


def freeze(dist):
    data = dist/'data'
    meta = json.loads((data/'manifest.json').read_text())
    version = meta['snapshot'].replace('-','.')
    grid = bool(meta.get('estimates'))
    release = ROOT/'releases'/version
    check(not (release/'manifest.json').exists(), 'Choose a new data snapshot. This release exists.')
    for key, target in files(version,grid).items():
        target.parent.mkdir(exist_ok=True, parents=True)
        if key.endswith('.csv'):
            rows = table(data/key)
            if key.endswith(('states.csv','national.csv','counties.csv')):
                check(set(rows[0]) <= PUBLIC_COLUMNS, key)
            for row in rows:
                for k,v in row.items():
                    if k in ('publisher_or_account','attribution') and '@' in v:
                        row[k] = CONTACT.sub('[publisher contact removed]', v)
                        if '@' in row[k] or row[k]=='[publisher contact removed]':
                            row[k]=row.get('source_name') or 'See linked publisher'
                    elif k=='terms_or_reference':
                        row[k]=CONTACT.sub('[contact removed]',v)
                    check(not CONTACT.search(row[k]),(key,k))
            write_csv(target,rows)
        else:
            content=(data/key).read_text(encoding='utf-8-sig')
            check(not CONTACT.search(content),key)
            target.write_text(content)
    for basis, prefix in BASES.items():
        if basis=='grid' and not grid:
            continue
        rows=table(data/prefix/'zip_areas.csv')
        check(set(rows[0]) <= PUBLIC_COLUMNS, basis)
        if basis=='grid':
            for r in rows:
                paired,n=int(r['accredited_routes']),int(r['sample_cells'])
                r['few_paired_routes']=int(0<paired<5)
                r['low_paired_coverage']=int(0<2*paired<n)
        target = ROOT/'datasets/access'/basis/version/'zip'
        written = 0
        for group, states in GROUPS.items():
            part = [row for row in rows if row['state'] in states.split()]
            write_csv(target/(group+'.csv'),part)
            written += len(part)
        check(written == len(rows), 'State assignment mismatch')
    release.mkdir(exist_ok=True,parents=True)
    note=dict(version=version, lookup_id=meta['version'], method='acha-drive-v1',
              snapshot=meta['snapshot'], directory_snapshot='2026-12-19',
              road_extracts=['2026-12-18','2026-12-19'], geography='2020 ZCTA / TIGER 2025',
              publication='aggregate-only', parcel_shards=[], has_grid=grid,
              counts=dict(parcels=meta['records'], parcel_sources=meta['sources'],
                          housing_units=meta['housing']['housing_units'],
                          grid_cells=meta.get('estimates',{}).get('sample_cells',0)),
              units=dict(time='minutes', distance='miles', rates='percent'),
              keys=['state','zcta','cohort'],inputs=inventory(version,grid))
    (release/'manifest.json').write_text(json.dumps(note,indent=2)+'\n')
    print(version, len(note['inputs']), note['counts'])


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('dist', type=Path)
    freeze(arg.parse_args().dist)
