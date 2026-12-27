"""Validate rows, area membership, route coverage and weighting in each cohort."""
import re
from services.validation.files import check
from datasets.lookups.repository import PUBLIC_COLUMNS

TEXT_FIELDS = {'zcta','state','state_name','county','county_fips','place','cohort','source_ids','estimate_status'}


def convert(row):
    check(row and set(row) <= PUBLIC_COLUMNS, 'Unknown summary columns')
    def cast(k,v):
        if v == '':
            return None
        if k in TEXT_FIELDS:
            return v
        v=float(v)
        return int(v) if v.is_integer() else v
    return {key:cast(key,val) for key,val in row.items()}


def check_row(row, basis, refs, clinics):
    check(row['cohort']=={'parcels':'all','housing':'housing_2020','grid':'zip_grid_1km'}[basis], 'Mixed cohorts')
    key = (row.get('state'),row.get('zcta'))
    if row.get('zcta') is not None:
        check(re.fullmatch('[0-9]{5}',row['zcta']), key)
    if row.get('source_ids'):
        check(set(row['source_ids'].split()) <= refs.keys(), key)
    n = row['sample_cells' if basis=='grid' else 'records']
    a,b = row['clinic_routes'],row['accredited_routes']
    check(0<=b<=a<=n and a-b==row['clinic_only'],key)
    check(n == a + row.get('no_position',0) + row['no_road_300m'] + row['no_path'],key)
    if basis=='housing':
        check(n==row['housing_units'] and 0<row['blocks_with_housing']<=n, key)
    if basis=='grid':
        check(isinstance(row['parcel_records'],int) and row['parcel_records']>=0 and n<=row['source_blocks'],key)
        check(row['few_paired_routes']==int(0<b<5) and row['low_paired_coverage']==int(0<2*b<n), key)
    for name,count in [('clinic',a),('accredited',b)]:
        cid = row['top_'+name+'_id']
        check((cid is not None)==bool(count), (key,name,'destination'))
        if cid is not None:
            check(cid in clinics and (name=='clinic' or clinics[cid]['accredited_site']), key)
        for unit in ('minutes','miles'):
            value = row['median_'+name+'_'+unit]
            check((value is not None and value>=0) if count else value is None, (key,name,unit))
        pct = row[name+'_missing_pct']
        check(abs(pct - 100*(n-count)/n)<0.011 if n else pct is None, (key,name,pct))
    extra=row['median_extra_minutes']
    check((extra is not None and extra>=0) if b else extra is None, (key,extra))
    return key


def check_grid_coverage(locations, parcels, rows):
    """Return the fallback index after reconciling overlaps with the parcel layer."""
    seen = set()
    for row in rows:
        key = (row['state'],row['zcta'])
        check(key in locations and key not in seen, (key,'duplicate or invalid grid geography'))
        check(row['parcel_records']==parcels.get(key,0), (key,'grid parcel count mismatch'))
        seen.add(key)
    fallback = set(locations) - parcels.keys()
    check(fallback <= seen, 'A ZIP estimate is missing')
    return fallback


def reconcile(total, parts):
    for field in ('records','clinic_routes','accredited_routes','no_path','no_road_300m','clinic_only'):
        check(total[field]==sum(item[field] for item in parts),(total.get('state','US'),field))
