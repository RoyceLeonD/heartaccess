from pathlib import Path
import csv,json,hashlib,os,zipfile,sys
q=Path('nat/original');z=Path('nat/zout');out=Path('nat/out')
z.mkdir(exist_ok=True,parents=True);out.mkdir(exist_ok=True,parents=True)
if len(sys.argv)>1:
 for file in map(Path,sys.argv[1:]):
  with zipfile.ZipFile(file) as archive:
   for k in archive.namelist():
    if k.startswith('parcels/') and k.endswith('.parquet'):
     target=z/Path(k).name
     if not target.exists():
      with archive.open(k) as rd,target.open('wb') as wr:
       import shutil
       shutil.copyfileobj(rd,wr)
def rows(k):return csv.DictReader(open(q/(k+'.csv'),encoding='utf-8-sig'))
for r in rows('sources'):
 i=int(r['source_id']);name=r['file'];x={k:int(r[k]) for k in ('source_id','expected_features','fetched_features','expected_pages','fetched_pages','before_dedup','records','clinic_routes','accredited_routes','clinic_only','no_road','unlocated','no_path','nearest_county','no_local_id')}
 x.update(state=r['state'],bad_lower_bound=[0,0],non_monotone=0,kind=r['evidence'])
 assert (z/name).exists(),name
 if not (out/name).exists():os.link(z/name,out/name)
 (out/f'{i}.json').write_text(json.dumps(x))
for r in rows('validation'):
 with (z/r['filename']).open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==r['sha256']
print('All base sources verified',flush=True)
