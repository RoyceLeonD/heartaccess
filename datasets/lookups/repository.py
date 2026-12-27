"""Catalog of public study inputs. Only named files can enter the web build."""
import csv
import json
import re
from pathlib import Path
from services.validation.files import check, digest

ROOT = Path(__file__).resolve().parents[2]
SHAPES = ROOT/'datasets/zip/boundaries/2025'
SITE = ('index.html','app.js','style.css','header.css','feed.js','guide.js','guide.css','journey.js','journey.css','reader.css','references.js','resources.js')
BASES = {'parcels':'','housing':'housing/','grid':'estimates/'}
# path relative to the site's data directory -> owning dataset and directory
OWNERS = {
    'clinics.csv':'clinics/sources', 'road_extracts.csv':'roads/sources',
    'housing/sources.csv':'housing/sources',
    'county_coverage.csv':'parcels/coverage', 'changes.csv':'parcels/coverage',
    'coverage.json':'parcels/coverage','estimates/method.json':'access/grid',
    'counties.csv':'access/parcels', 'manifest.json':'lookups/snapshots',
    **{f:'parcels/sources' for f in ('sources.csv','credits.csv','validation.csv',
        'selection.csv','openaddresses_parcel_catalog.csv','Basesheet-LICENSE.txt',
        'OpenAddresses-LICENSE.txt')},
    **{prefix+f:'access/'+key for key,prefix in BASES.items() if key!='grid'
       for f in ('national.csv','states.csv')}
}
PUBLIC_COLUMNS = set('''state state_name county county_fips zcta place cohort source_ids records
    housing_units blocks_with_housing building_screen clinic_only no_road_300m no_position no_path
    same_destination extra_30_plus accredited_only_over_60 median_extra_minutes p90_extra_minutes
    delta_30_pct area_count covered_areas unassigned_zcta zip_coverage_pct paired_pct
    parcel_records source_blocks sample_cells estimate_status few_paired_routes low_paired_coverage'''.split())
for dest in ('clinic','accredited'):
    PUBLIC_COLUMNS.update(f'{dest}_{suffix}' for suffix in ('over_60','over_120','cross_state',
        'routes','pct_over_60','pct_over_120','missing_pct'))
    PUBLIC_COLUMNS.update(f'top_{dest}_{suffix}' for suffix in ('id','parcels','cells','units'))
    PUBLIC_COLUMNS.update((f'median_{dest}_minutes', f'p90_{dest}_minutes', f'median_{dest}_miles'))


def table(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def files(version, grid):
    check(re.fullmatch(r'20\d\d\.\d\d\.\d\d',version), version)
    return {key:ROOT/'datasets'/folder/version/Path(key).name for key,folder in OWNERS.items()
            if grid or not key.startswith('estimates/')}


def zip_files(version, basis):
    return sorted((ROOT/'datasets/access'/basis/version/'zip').glob('*.csv'))


def inventory(version, grid):
    items = list(files(version, grid).values()) + list(SHAPES.glob('*.tsv')) + [SHAPES/'states.json']
    for name in BASES:
        if grid or name != 'grid':
            items.extend(zip_files(version,name))
    result = {}
    for p in sorted(items):
        check(p.resolve() == p and p.is_file(), str(p))
        result[str(p.relative_to(ROOT))] = dict(bytes=p.stat().st_size,sha256=digest(p))
    return result
