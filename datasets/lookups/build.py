"""Build an aggregate-only static atlas from a pinned version using Python 3.11+."""
import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path

from datasets.access.service import check_row, check_grid_coverage, convert, reconcile
from datasets.clinics.service import eligible
from datasets.lookups.publication import ARCHIVE, publish
from datasets.lookups.repository import ROOT, SHAPES, SITE, BASES, files, inventory, table, write_csv, zip_files
from datasets.parcels.service import register
from datasets.zip.service import build as map_files
from services.validation.files import check, digest


def dump(path, rows):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(rows,ensure_ascii=False,allow_nan=False,separators=(',',':')))


def assemble(version, root):
    check(re.fullmatch(r'20\d\d\.\d\d\.\d\d',version), 'Invalid snapshot')
    release=ROOT/'releases'/version/'manifest.json'
    manifest=json.loads(release.read_text())
    grid=manifest['has_grid']
    check(manifest['publication']=='aggregate-only' and not manifest['parcel_shards'], 'Unexpected scope')
    check(manifest['version']==version and manifest['inputs']==inventory(version,grid), 'Snapshot hashes changed')
    dest = root/'data'
    for filename in SITE:
        source=ROOT/'site'/filename
        check(source.is_file() and not source.is_symlink(),filename)
        shutil.copyfile(source, root/filename)
    for filename, path in files(version,grid).items():
        output = dest/filename
        output.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,output)
    meta=json.loads((dest/'manifest.json').read_text())
    check(meta['snapshot']==manifest['snapshot'] and meta['version']==manifest['lookup_id'],version)
    check(grid==bool(meta.get('estimates')), 'Incorrect estimate layer')
    locations = map_files(SHAPES, root/'shapes')
    states = set(meta['states_available'])
    check(len(states)==51 and states=={st for st,_ in locations},'Missing geographic partitions')
    refs=register(table(dest/'sources.csv'),table(dest/'selection.csv'),table(dest/'validation.csv'),meta)
    if meta.get('references'):
        dump(dest/'references.json',refs)
    clinics = eligible(table(dest/'clinics.csv'),meta)
    dump(dest/'clinics.json',clinics)
    clinic_ids = {r['clinic_id']:r for r in clinics}
    parcel_counts={}
    for basis,prefix in BASES.items():
        if basis=='grid' and not grid:
            continue
        data=dest/prefix
        by_state={st:[] for st in states}
        seen=set()
        records = [convert(r) for path in zip_files(version,basis) for r in table(path)]
        for row in records:
            st,z = check_row(row,basis,refs,clinic_ids)
            check((st,z) not in seen and (z is None or (st,z) in locations), (basis,st,z))
            seen.add((st,z))
            by_state[st].append(row)
        if basis=='parcels':
            parcel_counts = {(r['state'],r['zcta']):r['records'] for r in records if r['zcta'] and r['records']}
        if basis=='grid':
            fallback = check_grid_coverage(locations,parcel_counts,records)
            estimates = meta['estimates']
            check(len(fallback)==estimates['state_zip_gaps'], 'Grid gap count mismatch')
            check(len(seen)-len(fallback)==estimates.get('retained_overlap_state_zip_areas',0),
                  'Retained grid count mismatch')
            check(sum(r['sample_cells'] for r in records)==manifest['counts']['grid_cells']==estimates['sample_cells'],
                  'Grid sample mismatch')
            dump(data/'index.json',{st:{r['zcta']:r['estimate_status'] for r in rows if (st,r['zcta']) in fallback}
                                    for st,rows in sorted(by_state.items())})
        else:
            national, = [convert(r) for r in table(data/'national.csv')]
            regions=[convert(r) for r in table(data/'states.csv')]
            check({r['state'] for r in regions}==states and len(regions)==51,'State mismatch')
            for r in [national, *regions]:
                check_row(r,basis,refs,clinic_ids)
            reconcile(national,regions)
            check(national['records']==manifest['counts']['parcels' if basis=='parcels' else 'housing_units'],basis)
            for r in regions:
                reconcile(r,by_state[r['state']])
            dump(data/'national.json',[national])
            dump(data/'states.json',regions)
        ordered=[]
        for st,rows in sorted(by_state.items()):
            rows.sort(key=lambda r:r['zcta'] or '')
            dump(data/'zip'/(st+'.json'),rows)
            if basis!='grid':
                write_csv(data/'zip'/(st+'.csv'),rows)
            ordered.extend(rows)
        write_csv(data/'zip_areas.csv',ordered)
        print(basis, len(records), 'state/ZIP rows')
    from datasets.lookups.discovery import discover
    from datasets.lookups.geography import generate
    publish(root, meta, version)
    generate(root, meta, locations)
    from studies.virginia.publish import publish as publish_virginia
    article = publish_virginia(root)
    discover(root, meta, locations, article)
    for name in ('_worker.js', '_routes.json', 'admin-tools.js', 'dx-review.js'):
        shutil.copyfile(ROOT/'site'/name, root/name)
    outputs = [p for p in root.rglob('*') if p.is_file()]
    check(len(outputs)<=20000,'Pages file count exceeded')
    check(all(p.stat().st_size < 25*1024*1024 for p in outputs),'Oversized web file')
    check(all(p in (root/ARCHIVE, root/"blog/virginia-heart-care/study.zip") or p == root/"_headers" or p.suffix in ('.md','.png','.svg','.xml','.json','.csv','.bin','.txt','.js','.css','.html') for p in outputs),'Unexpected output')
    print('Verified',version,meta['version'],len(outputs),'static files')


def build(version):
    work=ROOT/'build'
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as temp:
        stage=Path(temp)/'site'
        stage.mkdir()
        assemble(version,stage)
        target=work/'site'
        if target.exists():
            shutil.rmtree(target)
        stage.rename(target)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',default=(ROOT/'releases/active').read_text().strip())
    build(parser.parse_args().version)
