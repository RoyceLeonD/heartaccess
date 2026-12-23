"""A separate screen for boundary layers without residential codes. Retain an actual government parcel only if an explicitly residential OSM building point falls inside it."""
from probe import rows
import osmium,shapely as sh,numpy as np,pyarrow as pa,pyarrow.parquet as pq
from pathlib import Path
import json,time,concurrent.futures as cf,requests,sys,hashlib
sets={167:('wyoming','parcelnb','jurisdicti'),79:('maine','STATE_ID','TOWN'),32:('delaware','PIN','COUNTY'),147:('tennessee','PARCELID','COUNTY_NAME'),166:('west-virginia','GISPID','COUNTY'),162:('virginia','VGIN_QPID','LOCALITY'),161:('utah','PARCEL_ID','County'),102:('north-dakota','UniqueGISID','CountyName')}
for _q in Path('nat/queue').glob('*.json'):
 v=json.load(open(_q))
 if v.get('kind')=='building' and 'slug' in v:sets[int(_q.stem)]=(v['slug'],v['fields'],'county FIPS')
class Homes(osmium.SimpleHandler):
 def __init__(self):super().__init__();self.houses=[];self.kind=[];self.ids=[]
 def way(self,w):
  tag=w.tags.get('building','')
  if (tag not in ('house','apartments','detached','semidetached_house','residential','terrace','bungalow','cabin','dormitory','static_caravan') or len(w.nodes)<4 or not w.is_closed() or w.tags.get('abandoned')=='yes' or w.tags.get('demolished')=='yes'):return
  try:poly=sh.Polygon([(n.lon,n.lat) for n in w.nodes])
  except Exception:return
  if not poly.is_valid or poly.is_empty:return
  self.houses.append(poly.representative_point());self.kind.append(tag);self.ids.append(w.id)
def points(i):
 st=sets[i][0];cache=Path('nat/building')/f'{st}.npz'
 if not cache.exists():
  source=Path('nat/building')/f'{st}.osm.pbf'
  expected=Path('nat/pbf/'+st+'.file').read_text().strip().split(',')[-1]
  if hashlib.md5(source.read_bytes()).hexdigest()!=expected:raise RuntimeError('different road snapshot')
  h=Homes();h.apply_file(str(source),locations=True,idx='sparse_mem_array')
  # A cancelled pass must never leave a half-written cache that looks complete.
  pending=cache.with_suffix('.npz.part')
  with pending.open('wb') as fp:
   np.savez_compressed(fp,x=sh.get_x(h.houses),y=sh.get_y(h.houses),kind=np.array(h.kind),ids=np.asarray(h.ids))
  pending.replace(cache)
 a=np.load(cache);return sh.points(a['x'],a['y']),a['kind'],a['ids']
def run(i):
 st,pin,area=sets[i];d=json.load(open('nat/meta/%03d.json'%i))
 oid=next(v['name'] for v in d['fields'] if v['type']=='esriFieldTypeOID')
 step=d.get('tileMaxRecordCount') if i in [147,161,102] else d.get('standardMaxRecordCount',d['maxRecordCount']);stats=json.load(open('nat/meta/%03d.sample'%i))[1]['features'][0]['attributes']
 stats={k.lower():int(v) for k,v in stats.items()};lo=stats['omin'];hi=stats['omax']
 pts,kinds,osm=points(i);print('OSM',i,len(pts),flush=True)
 tree=sh.STRtree(pts)
 out=Path(f'nat/home/{i}');out.mkdir(parents=True,exist_ok=True)
 def pull(a,b):
  u=rows[i]['url']+'/query'
  p={'f':'geojson','where':f'{oid} BETWEEN {a} AND {b}','outFields':','.join([oid,pin,area]),'outSR':4326,'geometryPrecision':6,'returnGeometry':'true'}
  if d.get('standardMaxRecordCount'):p['resultType']='tile' if i in [147,161,102] else 'standard'
  res=requests.get(u,params=p,timeout=(16,80));res.raise_for_status();dat=res.json()
  if 'features' not in dat:raise ValueError(str(dat)[:145])
  fs=dat['features']
  if dat.get('exceededTransferLimit') and len(fs)<b-a+1:
   m=(a+b)//2;return pull(a,m)+pull(m+1,b)
  return fs
 def job(ab):
  a,b=ab;dest=out/f'{a:010d}.parquet'
  if dest.is_file():return
  for att in range(3):
   try:
    fs=pull(a,b);attrs=[f['properties'] for f in fs]
    polys=sh.from_geojson([json.dumps(f['geometry']) if f['geometry'] else None for f in fs],on_invalid='ignore')
    poly,point=tree.query(polys,predicate='contains')
    ix=np.lexsort((osm[point],poly));poly,point=poly[ix],point[ix];idx,off=np.unique(poly,return_index=True);point=point[off]
    codes=np.full(len(fs),'',object);lng=np.full(len(fs),np.nan);lat=np.full(len(fs),np.nan);codes[idx]=kinds[point];lng[idx]=sh.get_x(pts[point]);lat[idx]=sh.get_y(pts[point])
    output={'oid':pa.array([int(q[oid]) for q in attrs],pa.int64()),'p0':pa.array([str(q.get(pin) or '').strip() for q in attrs],pa.string()),'p1':pa.array([str(q.get(area) or '').strip() for q in attrs],pa.string()),'p2':pa.array(codes,pa.string()),'lon':pa.array(lng),'lat':pa.array(lat)}
    table=pa.table(output);tmp=dest.with_suffix('.tmp');pq.write_table(table,tmp,compression='zstd');tmp.replace(dest)
    print(i,a,len(fs),len(idx),flush=True);return
   except Exception as e:print('fail',i,a,att,str(e)[:112],flush=True);time.sleep(2+att)
 pairs=[(n,min(hi,n+step-1)) for n in range(lo,hi+1,step)]
 if Path(f'nat/meta/{i}.ranges').exists():pairs=json.loads(Path(f'nat/meta/{i}.ranges').read_text())
 (out/'pages.json').write_text(json.dumps(pairs))
 with cf.ThreadPoolExecutor(5 if i in (162,147,166,161) else 3) as pool:list(pool.map(job,pairs))
if __name__=='__main__':
 for i in map(int,sys.argv[1:]):run(i)
