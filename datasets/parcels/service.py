"""Resolve selection rules by source ID, once per snapshot."""
from services.validation.files import check


def register(sources, filters, checks, meta):
    by_id = {r['source_id']: r for r in sources}
    check(len(by_id)==len(sources)==meta['sources'], 'Unexpected source count')
    check(sum(int(r['records']) for r in sources)==meta['records'], 'Source total mismatch')
    for table in (filters, checks):
        check(len(by_id)==len(table) and by_id.keys()=={r['source_id'] for r in table}, 'Register mismatch')
    refs = {}
    for item in filters:
        key = item['source_id']
        src = by_id[key]
        check(src['state']==item['state'], key)
        refs[key]={k:src[k] for k in ('source_name','publisher_or_account','item_url',
                     'location_or_description','origin','evidence','item_modified_utc')}
        refs[key].update({k:item[k] for k in ('fields','eligible_sql','query_filter')})
    for row in checks:
        key = row['source_id']
        for k in ('records','state','clinic_routes','accredited_routes'):
            check(row[k]==by_id[key][k], (key,k))
        check(row['expected_features']==row['fetched_features'] and
              row['expected_pages']==row['fetched_pages'], key)
    return refs
