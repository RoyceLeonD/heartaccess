"""Append 2020 ZIP Code Tabulation Areas from the 2025 full-resolution US TIGER/Line file."""
from pathlib import Path
import os,sys,time,zipfile,concurrent.futures as cf,gc,json
import numpy as np,pyogrio,shapely as sh,geopandas as gp,pyarrow as pa,pyarrow.parquet as pq,pyarrow.compute as pc
dest=Path('nat/zout');dest.mkdir(exist_ok=True)
shp=Path('nat/tmp/zcta/tl_2025_us_zcta520.shp')
if not shp.exists():
 with zipfile.ZipFile('nat/raw/tl_2025_us_zcta520.zip') as f:f.extractall(shp.parent)
ids,bbs=pyogrio.read_bounds(shp)
ctys=gp.read_file('nat/raw/counties.zip').to_crs(4326)
def planes(st):
 x,y,u,v=ctys[ctys.STUSPS==st].total_bounds
 ff=ids[(bbs[0]<=u+.04)&(bbs[1]<=v+.04)&(bbs[2]>=x-.04)&(bbs[3]>=y-.04)]
 if st=='AK':ff=ids[bbs[3]>50]
 frame=pyogrio.read_dataframe(shp,fids=ff,columns=['ZCTA5CE20']).to_crs(4326).sort_values('ZCTA5CE20')
 codes=np.r_[frame.ZCTA5CE20.to_numpy(),np.asarray([None],dtype=object)]
 polys=frame.geometry.to_numpy();sh.prepare(polys)
 # Materialize indexes once before querying them in worker threads.
 centers=sh.point_on_surface(polys);sh.intersects_xy(polys,sh.get_x(centers),sh.get_y(centers))
 return codes,polys,sh.STRtree(polys)
def convert(f,data):
 codes,polys,tree=data
 def one(batch):
  x=pc.cast(batch.column('longitude'),pa.float64()).to_numpy(zero_copy_only=False);y=pc.cast(batch.column('latitude'),pa.float64()).to_numpy(zero_copy_only=False)
  origin=sh.points(x,y,handle_nan='skip')
  sel,ix=tree.query(origin);match=sh.intersects_xy(polys[ix],x[sel],y[sel])
  code=np.full(len(x),len(polys),dtype='int32')
  np.minimum.at(code,sel[match],ix[match])
  a=pa.Table.from_batches([batch]);return a.append_column('zcta',pa.array(codes[code],type=pa.string()))
 p=dest/f.name;tmp=p.with_suffix('.stage')
 writer=None;n=0;missing=0

 for b in pq.ParquetFile(f).iter_batches(batch_size=120000):
  tb=one(b)
  if writer is None:
   writer=pq.ParquetWriter(tmp,tb.schema,compression='zstd',compression_level=4,store_decimal_as_integer=True,use_dictionary=['state','county_fips','locality','use_class','evidence','clinic_id','accredited_id','route_status','zcta'],column_encoding={k:'DELTA_BINARY_PACKED' for k in ['feature_id','longitude','latitude','clinic_miles','clinic_minutes','accredited_miles','accredited_minutes','extra_minutes']})
  writer.write_table(tb);n+=len(tb);missing+=tb['zcta'].null_count
 writer.close();assert n==pq.ParquetFile(f).metadata.num_rows==pq.ParquetFile(tmp).metadata.num_rows;tmp.replace(p)
 print(f.name,n,missing,round(time.time()-started),flush=True)
def run():
 global started
 started=time.time()
 for st in sorted(set(f.name[:2] for f in Path('nat/out').glob('*.parquet'))):
  files=[f for f in Path('nat/out').glob(st+'-*.parquet') if not (dest/f.name).exists() or (dest/f.name).stat().st_mtime < f.stat().st_mtime]
  if files and (len(sys.argv)==1 or st in sys.argv):
   data=planes(st)
   for f in files:convert(f,data)
   del data;gc.collect()
if __name__=='__main__':run()
