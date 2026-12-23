import csv,concurrent.futures as cf,time,requests,hashlib,subprocess,re,sys,json
from pathlib import Path
import zipfile,os,pyogrio,numpy as np,pandas as pd
root=Path('block');root.mkdir(exist_ok=True)
states={x['state']:(x['county_fips'][:2],x['state_name'].lower().replace(' ','-')) for x in csv.DictReader(open('nat/summary/counties.csv',encoding='utf-8-sig')) if x['county_fips'] and x['cohort']=='all'}
def get(st):
 code,slug=states[st];filename=f'tl_2025_{code}_tabblock20.zip';url='https://www2.census.gov/geo/tiger/TIGER2025/TABBLOCK20/'+filename
 path=root/filename;dest=root/(st+'.parquet');xy=root/(st+'.xy');stats=root/(st+'.json')
 if dest.exists() and stats.exists() and xy.exists():return
 for attempt in range(5):
  try:
   if not path.is_file():
    tmp=path.with_suffix('.part')
    with requests.get(url,timeout=(20,160),stream=True) as r:
     r.raise_for_status()
     with tmp.open('wb') as f:
      for b in r.iter_content(1024*1024):f.write(b)
    tmp.replace(path)
   with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
   with zipfile.ZipFile(path) as zf:dbf=Path(zf.extract(filename[:-3]+'dbf',root))
   a=pyogrio.read_dataframe(dbf,read_geometry=False,columns=['GEOID20','INTPTLON20','INTPTLAT20','HOUSING20'])
   assert a.GEOID20.str.startswith(code).all() and a.GEOID20.is_unique and a.HOUSING20.notna().all() and min(a.HOUSING20)>=0
   b=a.loc[a.HOUSING20>0].sort_values('GEOID20')
   assert len(b)>0
   coords=np.rint(b[['INTPTLON20','INTPTLAT20']].astype('float64').values*1e6).astype('<i4')
   data=pd.DataFrame(dict(state=st,block_id=b.GEOID20.to_numpy(),units=b.HOUSING20.to_numpy(dtype='int32'),lon_e6=coords[:,0],lat_e6=coords[:,1]))
   data.to_parquet(dest,compression='zstd',index=False);coords.tofile(xy)
   report=dict(state=st,code=code,slug=slug,url=url,sha256=digest,blocks=len(a),with_housing=len(b),housing_units=int(b.HOUSING20.sum()))
   stats.write_text(json.dumps(report));print(st,len(b),report['housing_units'],flush=True)
   dbf.unlink();path.unlink();return
  except Exception as e:
   if isinstance(e,zipfile.BadZipFile):path.unlink(missing_ok=True)
   print(st,'fail',str(e)[:166],flush=True);time.sleep(4+attempt*4)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(4) as p:list(p.map(get,sys.argv[1:] or sorted(states)))
