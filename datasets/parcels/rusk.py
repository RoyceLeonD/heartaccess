"""Verify every account row, then collapse the one-to-many join to distinct parcel polygon identifiers."""
from pathlib import Path
import json,requests,subprocess,os,sys,collections,shutil
import pyarrow as pa,pyarrow.parquet as pq,numpy as np
P=Path
def main():
 q=P('nat/queue/792.json');v=json.load(open(q));url=json.load(open('nat/meta/792.item'))['url']
 assert not P('nat/out/792.json').exists()
 r=requests.get(url+'/query',params=dict(f='json',where='1=1',returnIdsOnly='true'),timeout=60);r.raise_for_status()
 ids=collections.Counter(r.json()['objectIds'])
 n=sum(ids.values())
 assert n==v.get('account_rows',v['expected'])
 pages=[];size=0;lo=None
 for i in sorted(ids):
  if size+ids[i]>1600:
   pages.append([lo,previous]);size=0;lo=None
  if lo is None:lo=i
  size+=ids[i];previous=i
 pages.append([lo,previous]);assert max(ids.values())<=1600
 f=P('nat/meta/792.ranges');home=P('nat/home/792');backup=P('nat/tmp/rusk-original')
 if not backup.exists():
  shutil.move(home,backup);shutil.copy(f,backup/'ranges.orig')
  for c in P('nat/clean').glob('792.*'):shutil.move(c,backup/c.name)
 f.write_text(json.dumps(pages))
 subprocess.run([sys.executable,'nat/src/homeworker.py','TX'],check=True,env=dict(os.environ,SLOTS='2',ONLY_IDS='792',OPENBLAS_NUM_THREADS='1'))
 out=P('nat/tmp/rusk-parcels');out.mkdir(exist_ok=True)
 actual=collections.Counter();amb=0;written=0
 for a,b in pages:
  file=home/f'{a:010}.parquet';t=pq.read_table(file)
  by=collections.defaultdict(list)
  for j,k in enumerate(t['oid'].to_pylist()):by[k].append(j)
  keep=[];ref=t['p0'].to_pylist()
  for k,ix in by.items():
   assert a<=k<=b and ids[k]==len(ix)
   actual[k]+=len(ix)
   if len(ix)>1:
    for col in ['lon','lat','p2']:
     assert len(set(str(t[col][j].as_py()) for j in ix))==1
    values={ref[j] for j in ix if ref[j]}
    if len(values)!=1:
     for j in ix:ref[j]=''
     amb+=1
    else:ref[ix[0]]=next(iter(values))
   keep.append(ix[0])
  t=t.set_column(t.schema.get_field_index('p0'),'p0',pa.array(ref,pa.string())).take(pa.array(keep))
  pq.write_table(t,out/file.name,compression='zstd');written+=len(t)
 assert actual==ids and written==len(ids)
 (out/'pages.json').write_text(json.dumps(pages))
 v.update(expected=written,account_rows=n,ambiguous_references=amb,rule="p2<>'' AND trim(p0)<>''")
 shutil.move(home,P('nat/tmp/rusk-accounts'));out.rename(home)
 sample=P('nat/meta/792.sample');s=json.loads(sample.read_text());s[1]['features'][0]['attributes']['ocount']=written;sample.write_text(json.dumps(s))
 q.write_text(json.dumps(v))
 print('Verified',n,'joined rows,',written,'distinct parcel geometries,',amb,'ambiguous references excluded')
if __name__=='__main__':main()
