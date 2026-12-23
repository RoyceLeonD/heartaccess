from rules import *
import warnings
warnings.filterwarnings("ignore",message="Arrow output.*")
from pull import setup,Path,os,sys,json,cache
import time,numpy as np,duckdb,pyarrow as pa,pyarrow.parquet as pq
import shapely as sh,geopandas as gp
import traceback
out=Path('nat/clean');out.mkdir(exist_ok=True)
cty=gp.read_file('nat/raw/counties.zip').to_crs(4326)
slug={v:z.lower().replace(' ','-') for v,z in zip(cty.STUSPS,cty.STATE_NAME)}
trees={}
def county_index(st):
 if st not in trees:
  a=cty.loc[cty.STUSPS==st].sort_values('GEOID')
  shp=a.geometry.to_numpy();sh.prepare(shp)
  trees[st]=(shp,sh.STRtree(shp),np.r_[a.GEOID.to_numpy(),np.array([None],object)])
 return trees[st]
def identify(st,lon,lat):
 polys,tree,codes=county_index(st);valid=np.isfinite(lon)&np.isfinite(lat)&(lat>=17)&(lat<73)&(lon< -62)&(lon>=-180)
 pts=sh.points(np.where(valid,lon,0),np.where(valid,lat,0))
 k,h=tree.query(pts)
 mask=sh.covers(polys[h],pts[k])
 idx=np.full(len(lon),-1,np.int32);idx[k[mask]]=h[mask]
 missing=np.where(valid & (idx==-1))[0];imputed=np.zeros(len(idx),bool)
 if len(missing):
  ix,jx=tree.query_nearest(pts[missing],max_distance=.015,all_matches=False)
  idx[missing[ix]]=jx;imputed[missing[ix]]=True
 return codes[idx],imputed,idx>=0
db=duckdb.connect(config={'memory_limit':'650MB','threads':3,'preserve_insertion_order':False,'temp_directory':'nat/tmp/workdb'})
def inputs(i):
 if i==31:return [],[Path('atlas/dc/DC-parcels.parquet')],137396
 if i in secondary:
  folder=Path(f'nat/home/{i}')
  if not (folder/'pages.json').exists():return [],[],0
  allfiles=[folder/f'{a:010}.parquet' for a,b in json.load(open(folder/'pages.json'))]
 else:
  allpg=setup(i);allfiles=[j[-1] for j in allpg]
 files=[x for x in allfiles if x.is_file()]
 saved=Path('nat/meta/%03d.sample'%i);stats=json.load(open(saved))[1]['features'][0]['attributes'];expected=int(next(v for k,v in stats.items() if k.lower()=='ocount'))
 if i in (6,14):expected=json.load(open(f'nat/meta/{i}.selected'))['count']
 return allfiles,files,expected
def clean(i,force=False,partial=False):
 allfiles,files,expected=inputs(i)
 if not files or (i!=31 and len(files)<len(allfiles) and not partial):return
 start=time.time();st=state(i);rule,expr,evidence=rules[i]
 marker=out/f'{i}.json'
 if not force and marker.exists() and json.loads(marker.read_text())['fetched_pages']==len(files):return
 (out/f'{i}.empty').unlink(missing_ok=True)
 if i==31:
  scope="SELECT feature_id AS oid,parcel_id AS p0,longitude AS lon,latitude AS lat,usecode FROM read_parquet('atlas/dc/DC-parcels.parquet')"
 else:
  db.read_parquet(list(map(str,files))).create_view("source",replace=True);scope='select * from source'
  if i==240:scope="""select a.* exclude(p0),b.tmk as p0,b.taxratecode from source a left join read_parquet('nat/tax/hi.parquet') b on a.oid=b.objectid"""
 db.execute(f'create or replace temp view rawview as {scope}')
 total=int(db.execute('select count(*) from rawview').fetchone()[0])
 area='p1' if i in secondary or i in [301,303,4,29,30,77,103,104,105,112,113,118,163,164,165,200,201,202,205,237,270,272] else "''"
 sql=f"""SELECT oid::INTEGER feature_id,coalesce(trim(p0),'') AS parcel_id, {area} AS locality, left(trim(({expr})::VARCHAR),115) AS use_class,
      lon::double AS x, lat::double AS y FROM rawview WHERE ({rule})"""
 rows=db.execute(sql).to_arrow_reader(125000)
 count=0;missing=0;approx=0;blank=0
 written=out/f'{i}.tmp';xy=out/f'{i}.xytmp'
 writer=None
 with xy.open('wb') as dest:
  for batch in rows:
   table=pa.Table.from_batches([batch]);lon=table['x'].to_numpy();lat=table['y'].to_numpy()
   codes,imputed,valid=identify(st,lon,lat)
   coords=np.rint(np.where(valid[:,None],np.stack((lon,lat),axis=1),0.)*1e6).astype('<i4')
   coords.tofile(dest)
   table=table.drop(['x','y']).append_column('lon_e6',pa.array(coords[:,0],mask=~valid)).append_column('lat_e6',pa.array(coords[:,1],mask=~valid))
   table=table.append_column('county_fips',pa.array(codes,pa.string())).append_column('county_nearest',pa.array(imputed))
   if writer is None:writer=pq.ParquetWriter(written,table.schema,compression='zstd',compression_level=3)
   writer.write_table(table)
   count+=len(lon);missing+=int((~valid).sum());approx+=int(imputed.sum());blank+=int(pa.compute.sum(pa.compute.equal(table['parcel_id'],'')).as_py())
 if writer:writer.close()
 if not count:
  (out/f'{i}.empty').write_text(str(total))
  print('EMPTY',i,flush=True);return
 # Remove exact duplicate parcel observations with a usable assessor identifier and position.
 rawcount=count
 db.execute(f"create or replace temp view eligible as select * from read_parquet('{written}')")
 dedup="""select * from eligible qualify row_number() over(partition by county_fips,locality,parcel_id,lon_e6,lat_e6,CASE WHEN parcel_id='' or lon_e6 is null THEN feature_id ELSE 0 END order by feature_id)=1"""
 if i!=31:
  try:
   db.execute(f"copy ({dedup}) to '{out}/{i}.stage' (format parquet,compression zstd,compression_level 3)")
   stage=out/f'{i}.stage'
   count=pq.ParquetFile(stage).metadata.num_rows
   if rawcount!=count:
    stage.replace(written)
    with xy.open('wb') as dest:
     for b in pq.ParquetFile(written).iter_batches(columns=['lon_e6','lat_e6']):
      np.stack([v.fill_null(0).to_numpy() for v in b.columns],axis=1).astype('<i4').tofile(dest)
   else:stage.unlink()
  except duckdb.OutOfMemoryException:
   print('RETRY DEDUP IN CHUNKS',i,flush=True)
   writer=None;count=0
   with xy.open('wb') as dest:
    for b in range(12):
     for batch in db.execute(dedup.replace('from eligible qualify',f'from eligible where hash(parcel_id)%12={b} qualify')).to_arrow_reader(120000):
      if writer is None:writer=pq.ParquetWriter(out/f'{i}.stage',batch.schema,compression='zstd')
      writer.write_batch(batch);count+=batch.num_rows
      np.stack([batch.column(col).fill_null(0).to_numpy() for col in ('lon_e6','lat_e6')],axis=1).astype('<i4').tofile(dest)
   writer.close();(out/f'{i}.stage').replace(written)
 assert xy.stat().st_size==8*count
 xy.replace(out/f'{i}.xy');written.replace(out/f'{i}.parquet')
 (out/f'{i}.xy.routes').unlink(missing_ok=True)
 stats=dict(source_id=i,state=st,slug=slug[st],expected_features=expected,fetched_features=total,expected_pages=max(1,len(allfiles)),fetched_pages=len(files),before_dedup=rawcount,records=count,no_position=missing,nearest_county=approx,no_local_id=blank,kind=evidence)
 marker.write_text(json.dumps(stats))
 print(i,st,total,count,'no coordinates',missing,'no ID',blank,'duplicate',rawcount-count,'elapsed',round(time.time()-start),flush=True)
if __name__=='__main__':
 for i in sorted([int(t) for t in sys.argv[1:] if t.isnumeric()] or list(rules)):
  try:clean(i,'--force' in sys.argv,'--partial' in sys.argv)
  except Exception as e:print('ERROR',i,repr(e)[:185],flush=True);traceback.print_exc()
