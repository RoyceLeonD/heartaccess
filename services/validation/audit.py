"""Gate every imported jurisdiction on count, origin, county, classification and uniqueness checks."""
from pathlib import Path
import os,json,csv,sys,collections
import duckdb,pyarrow.parquet as pq
from pull import setup
from rules import rules
q=Path('nat/queue')
audit=Path('nat/tmp/audit.csv')
base={x['county_fips']:int(x['records']) for x in csv.DictReader(open('nat/original/counties.csv',encoding='utf-8-sig')) if x['cohort']=='all' and x['county_fips']}
db=duckdb.connect(config={'threads':2,'memory_limit':'420MB'})
def row(p,already):
 i=int(p.stem);v=json.loads(p.read_text())
 st=v['state'];code=v['fips'];marker=Path(f'nat/clean/{i}.json')
 basepath=Path('nat/home' if v['kind']=='building' else 'nat/raw')/str(i)
 files=[basepath/f'{l:010}.parquet' for l,h in json.load(open(f'nat/meta/{i}.ranges'))];ready=[f for f in files if f.is_file()]
 n=sum(pq.ParquetFile(f).metadata.num_rows for f in ready)
 r=dict(**v,downloaded=n,pages=len(files),ready=len(ready),records=0,outside=0,missing_id=0,status='pending')
 if base.get(code)!=0 or code in already:r['status']='overlap'
 elif len(ready)!=len(files):r['status']='retry'
 elif n!=v['expected']:r['status']='count'
 elif not marker.exists():r['status']='unscreened'
 else:
  info=json.loads(marker.read_text());assert info['source_id']==i and info['state']==st
  k,unq=db.sql(f"select count(*),count(distinct oid) from read_parquet('{basepath}/*.parquet')").fetchall()[0]
  # El Dorado's public map service returns 114,556 rows for 113,132
  # object IDs. Repeated object IDs are exact row duplicates, including
  # parcel identifier and matched residential point. Keep the publisher
  # row count as the transfer check and require one distinct row per ID.
  duplicate_service_rows=False
  if i==759:
   distinct_rows=db.sql(f"""select count(*) from
    (select distinct oid,p0,p1,p2,lon,lat from read_parquet('{basepath}/*.parquet'))""").fetchall()[0][0]
   duplicate_service_rows=(distinct_rows==unq and k==n and unq==113132)
  total,ids,where,blank=db.sql(f"""select count(*),count(distinct feature_id),count_if(coalesce(county_fips,'')='{code}'),count_if(parcel_id is null or parcel_id='') from 'nat/clean/{i}.parquet'""").fetchall()[0]
  r.update(records=total,outside=total-where,missing_id=blank)
  if k!=n or (k!=unq and not duplicate_service_rows) or total!=ids or total!=info['records'] or info['fetched_features']!=n:r['status']='count'
  elif where<total*.96 or not where:r['status']='geography'
  elif blank>total*.1:r['status']='missing_id'
  elif not total:r['status']='no qualifying records'
  else:r['status']='ready';already.add(code)
 return r
def run():
 used=set();rows=[row(p,used) for p in sorted(q.glob('*.json'))]
 if not rows:return
 with audit.open('w') as f:
  w=csv.DictWriter(f,fieldnames=sorted(set().union(*(r.keys() for r in rows))));w.writeheader();w.writerows(rows)
 print(collections.Counter(x['status'] for x in rows));ok=[r for r in rows if r['status']=='ready']
 print('Ready',len(ok),'counties',len(set(r['state'] for r in ok)),'states',sum(r['records'] for r in ok),'records',sum(r['outside'] for r in ok),'unassigned or out of county')
 print('By state',sorted((k,sum(r['records'] for r in ok if r['state']==k)) for k in set(r['state'] for r in ok)))
 print('Review',[(r['id'],r['area'],r['status'],r['records'],r['outside']) for r in rows if r['status'] not in ('ready','retry')])
if __name__=='__main__':run()
