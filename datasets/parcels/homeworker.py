"""Pull only parcel identifiers and polygons. Match a residential building inside each parcel. Re-run to retry absent pages."""
from pathlib import Path
import requests,concurrent.futures as cf, os, sys, json, time,collections,threading,gc
from urllib.parse import urlparse
import shapely as sh,numpy as np,pyarrow as pa,pyarrow.parquet as pq
from building import points
from probe import rows
limits=collections.defaultdict(lambda:threading.Semaphore(2))
def work(st,data):
 first=data[0];pts,kinds,osm=points(first['id'])
 if not len(pts):return
 tree=sh.STRtree(pts)
 print('start',st,len(pts),len(data),flush=True)
 def part(v,lo,hi,oid,standard,typ='geojson',depth=0):
  i=v['id'];pin=v['fields']
  p={'where':f'{oid} >= {lo} AND {oid} <= {hi}','outFields':oid+','+pin,'outSR':4326,'returnGeometry':'true','geometryPrecision':6,'f':typ}
  if standard and typ=='geojson':p.update(resultType='standard')
  response=requests.get(rows[i]['url']+'/query',params=p,timeout=(15,80))
  response.raise_for_status()
  a=response.json()
  if 'features' not in a:
   if typ=='geojson':return part(v,lo,hi,oid,standard,'json',depth)
   raise ValueError(str(a.get('error'))[:110])
  fs=a['features']
  if a.get('exceededTransferLimit') and len(fs)<hi-lo+1:
   assert lo<hi and depth<12;mid=(lo+hi)//2
   return pa.concat_tables([part(v,u,t,oid,standard,typ,depth+1) for u,t in ((lo,mid),(mid+1,hi))])
  if typ=='geojson':
   attrs=[f['properties'] for f in fs]
   polys=sh.from_geojson([json.dumps(f['geometry']) if f.get('geometry') else None for f in fs],on_invalid='ignore')
  else:
   attrs=[f['attributes'] for f in fs]
   def poly(f):
    rings=(f.get('geometry') or {}).get('rings') or []
    if len(rings)==1 and len(rings[0])>=4:
     try:return sh.Polygon(rings[0])
     except Exception:return None
    try:
     z=None
     for r in rings:
      if len(r)<4:continue
      y=sh.Polygon(r)
      if not y.is_valid:return None
      z=y if z is None else z.symmetric_difference(y)
     return z
    except Exception:return None
   polys=np.array([poly(f) for f in fs],dtype=object)
  poly,ix=tree.query(polys,predicate='contains')
  order=np.lexsort((osm[ix],poly));ind,where=np.unique(poly[order],return_index=True);sel=ix[order[where]]
  tag=np.full(len(fs),'',object);x=np.full(len(fs),np.nan);y=x.copy()
  tag[ind]=kinds[sel];x[ind]=sh.get_x(pts[sel]);y[ind]=sh.get_y(pts[sel])
  return pa.table(dict(oid=pa.array([r[oid] for r in attrs],pa.int64()),p0=pa.array([str(r[pin]).strip() if r.get(pin)!=None else '' for r in attrs],pa.string()),p1=pa.array([v['fips']]*len(fs),pa.string()),p2=pa.array(tag,pa.string()),lon=pa.array(x),lat=pa.array(y)))
 def smaller(v,a,b,oid,limit,depth=0):
  if time.time()>float(os.getenv('PAUSE_AT','inf')):raise TimeoutError('next pass')
  if b-a+1<=limit:
   try:return part(v,a,b,oid,False,'json')
   except (requests.HTTPError,ValueError) as e:
    if isinstance(e,requests.HTTPError) and e.response.status_code!=500:raise
    if depth>=4 or b-a<250:raise
    time.sleep(1)
  mid=(a+b)//2
  return pa.concat_tables([smaller(v,l,h,oid,limit,depth+1) for l,h in ((a,mid),(mid+1,b))])
 def step(job):
  v,lo,hi,oid,standard,dest=job;i=v['id']
  if dest.exists() or time.time()>float(os.getenv('PAUSE_AT','inf')):return
  with limits[urlparse(rows[i]['url']).hostname]:
   for k in range(2):
    try:
     if time.time()>float(os.getenv('PAUSE_AT','inf')):return
     if i in (698,699,626,713) or (k and hi-lo>=1500):tb=smaller(v,lo,hi,oid,1000 if k==0 else 750)
     else:tb=part(v,lo,hi,oid,standard,'geojson' if k==0 else 'json')
     tmp=dest.with_suffix('.tmp');pq.write_table(tb,tmp,compression='zstd');tmp.replace(dest)
     print('ok',i,lo,len(tb),int(np.isfinite(tb['lon'].to_numpy()).sum()),flush=True);return
    except Exception as e:
     print('failed',i,lo,str(e)[:121],flush=True);time.sleep(2)
     if isinstance(e,requests.HTTPError) and e.response.status_code in (401,403,429):return
 jobs=[]
 for v in data:
  i=v['id'];folder=Path(f'nat/home/{i}');folder.mkdir(exist_ok=True)
  d=json.load(open(f'nat/meta/{i}.json'));oid=next(t['name'] for t in d['fields'] if t['type']=='esriFieldTypeOID')
  pairs=json.load(open(f'nat/meta/{i}.ranges'));(folder/'pages.json').write_text(json.dumps(pairs))
  for j,(lo,hi) in enumerate(pairs):
   dest=folder/f'{lo:010}.parquet'
   if not dest.exists():jobs.append((j,(v,lo,hi,oid,bool(d.get('standardMaxRecordCount')),dest)))
 with cf.ThreadPoolExecutor(int(os.getenv('SLOTS',7))) as pool:list(pool.map(step,[p[1] for p in sorted(jobs,key=lambda x:x[0])]))
if __name__=='__main__':
 groups=collections.defaultdict(list)
 for q in sorted(Path('nat/queue').glob('*.json')):
  v=json.load(open(q))
  if os.getenv('ONLY_IDS') and q.stem not in os.environ['ONLY_IDS'].split():continue
  if Path('nat/out/'+q.stem+'.json').exists() or v['kind']!='building' or not Path('nat/building/'+v['slug']+'.npz').exists():continue
  if len(sys.argv)>1 and v['state'] not in sys.argv[1:]:continue
  groups[v['state']].append(v)
 for st,group in groups.items():
  if time.time()>float(os.getenv('PAUSE_AT','inf')):break
  work(st,group);gc.collect()
