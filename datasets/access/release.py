"""Screen completed sources, route approved records, then build new state and ZIP summaries."""
from pathlib import Path
import csv,os,json,sys,subprocess,shutil,gzip,hashlib,time
def run(*args):subprocess.run(list(args),check=True,env=dict(os.environ,OPENBLAS_NUM_THREADS='1'))
def read(path):
 with open(path,encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def released():return {int(p.stem) for p in Path('nat/out').glob('*.json')}
def approve(reset=False):
 current=released()
 todo=[p.stem for p in Path('nat/queue').glob('*.json') if int(p.stem) not in current]
 if reset and todo:run(sys.executable,'nat/src/clean.py',*todo)
 run(sys.executable,'nat/src/audit.py')
 good=[r for r in read('nat/tmp/audit.csv') if r['status']=='ready' and int(r['id']) not in released()]
 # Keep new county layers strictly disjoint. Drop invalid origin points and border leaks
 # before routing. Preserve original publisher row counts and screening statistics.
 import pyarrow.parquet as pq,pyarrow.compute as pc,numpy as np
 written=[]
 for r in good:
  i=r['id'];src=Path('nat/clean')/i;dest=src.with_suffix('.parquet')
  x=pq.read_table(dest);q=pc.equal(x['county_fips'],r['fips']).fill_null(False)
  x=x.filter(q);assert len(x)==int(r['records'])-int(r['outside'])
  assert len(x)>0 and len(x['county_fips'].unique())==1
  if int(r['outside']):
   t=src.with_suffix('.json');info=json.load(open(t));info.update(records=len(x),no_position=0,nearest_county=int(pc.sum(x['county_nearest']).as_py()),no_local_id=int(pc.sum(pc.equal(x['parcel_id'],'')).as_py()),excluded_outside=int(r['outside']))
   pq.write_table(x,src.with_suffix('.pending'),compression='zstd');src.with_suffix('.pending').replace(dest)
   np.stack([x[k].to_numpy() for k in ['lon_e6','lat_e6']],axis=1).astype('<i4').tofile(src.with_suffix('.xy'))
   src.with_suffix('.xy.routes').unlink(missing_ok=True)
   t.write_text(json.dumps(info))
  written.append(i)
 return written
def integrate(ids):
 if ids:
  assert Path('nat/tmp/routed').exists()
  run(sys.executable,'nat/src/run_routes.py',*ids)
  run(sys.executable,'nat/src/pack.py',*ids)
  assert all(int(k) in released() for k in ids)
 if any(not (Path('nat/zout')/p.name).exists() for p in Path('nat/out').glob('*.parquet')):run(sys.executable,'nat/src/zip_parallel.py')
 assert len(list(Path('nat/zout').glob('*.parquet')))==len(released())
def summary():
 p=subprocess.Popen([sys.executable,'nat/src/rollup.py'])
 try:run(sys.executable,'nat/src/zipstats.py')
 finally:assert p.wait()==0
 run(sys.executable,'nat/src/catalog.py','--preview')
 run(sys.executable,'nat/src/licenses_apply.py')
 run(sys.executable,'nat/src/check_data.py','nat/zout')
def feeds(dist):
 dist=Path(dist)
 keys={(r[1],r[0]) for r in json.load(gzip.open(dist/'shapes/places.bin'))}
 needed={(r['state'],r['zcta']) for r in read('nat/summary/zip_areas.csv') if r['zcta']}
 if needed-keys:
  shapes=Path('nat/raw/cb_2020_us_zcta520_500k.zip')
  if not shapes.is_file():
   part=shapes.with_suffix('.pending')
   run('curl','--fail','--silent','--show-error','--location','--retry','3','https://www2.census.gov/geo/tiger/GENZ2020/shp/'+shapes.name,'-o',str(part))
   with part.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()=='c69a4ede8aebebfc7ed3a98a9075c6aaa1b75d514a129bc5c662fd806d2f3d17'
   part.replace(shapes)
  run(sys.executable,'nat/src/webshape.py',str(dist))
 run(sys.executable,'nat/src/feeds.py',str(dist))
 run(sys.executable,'nat/src/combine.py',str(dist))
if __name__=='__main__':
 if 'approve' in sys.argv:
  ids=approve(True);Path('nat/tmp/approved').write_text(json.dumps(ids))
  print('Approved',len(ids),'new sources',flush=True)
 if 'integrate' in sys.argv:integrate(json.loads(Path('nat/tmp/approved').read_text()))
 if 'summary' in sys.argv:summary()
 if 'feeds' in sys.argv:feeds(sys.argv[-1])
