"""Publish a county-by-county status feed with no individual identifiers."""
import sys,csv,json,hashlib,collections
from pathlib import Path
from release import read
def emit(dist):
 data=Path(dist)/'data'
 q={r['fips']:r for r in read('nat/summary/backfill.csv')}
 changes=read(data/'changes.csv')
 before={r['county_fips']:int(r['records']) for r in read('nat/original/counties.csv') if r['cohort']=='all' and r['county_fips']}
 detail=[]
 for r in read(data/'counties.csv'):
  fp=r['county_fips']
  if not fp:continue
  n=int(r['records']);assert n>=before[fp]
  v=q.get(fp,{})
  if n:flag='represented'
  elif v.get('status') in ('unscreened','ready','retry','count'):flag='pending'
  elif v:flag='review'
  else:flag='no_queued_source'
  detail.append(dict(state=r['state'],county_fips=fp,county=r['county'],coverage=flag,parcel_records=n,parcels_added=n-before[fp],any_clinic_routes=int(r['clinic_routes']),accredited_routes=int(r['accredited_routes']),source_check=v.get('status','')))
 assert len(detail)==len({r['county_fips'] for r in detail})==len(before)==3144
 assert set(q).issubset(before)
 records={}
 for x in changes:
  st=x['state'];rows=[r for r in detail if r['state']==st];counts=collections.Counter(r['coverage'] for r in rows)
  assert counts['represented']==int(x['counties_now'])
  assert sum(r['parcels_added'] for r in rows)==int(x['parcels_added'])
  obj=dict(counties=len(rows),represented=counts['represented'],pending=counts['pending'],review=counts['review'],no_queued_source=counts['no_queued_source'],added_counties=int(x['counties_now'])-int(x['counties_before']),added_parcels=int(x['parcels_added']))
  x.update(counties_total=len(rows),counties_pending=obj['pending'],counties_for_review=obj['review'],counties_without_queued_source=obj['no_queued_source'])
  records[st]=obj
 assert len(records)==51
 records['US']={k:sum(v[k] for v in records.values()) for k in next(iter(records.values()))}
 assert records['US']['represented']==sum(int(r['records'])>0 for r in read(data/'counties.csv') if r['county_fips'])
 assert records['US']['added_counties']==sum(r['status']=='included' for r in q.values())
 for name,table in [('changes',changes),('county_coverage',detail)]:
  with (data/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
 def dump(name,x):(data/name).write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False))
 dump('coverage.json',records)
 m=json.load(open(data/'manifest.json'))
 m.update(coverage_summary='coverage.json',county_coverage='county_coverage.csv')
 m['version']=hashlib.sha256(b''.join((data/x).read_bytes() for x in ('zip_areas.csv','housing/zip_areas.csv','county_coverage.csv'))).hexdigest()[:16]
 dump('manifest.json',m)
 print('All county statuses verified',records['US'])
 # Rebuild only the ZIP fallback. Confirmed parcel areas always take precedence.
 if Path('nat/grid').is_dir() or m.get('estimates') or (data/'estimates').exists():
  from grid import build
  build(dist)
if __name__=='__main__':emit(sys.argv[1])
