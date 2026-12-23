"""Create the consistent, nullable parcel schema and validate every routed row."""
from pathlib import Path
import pandas as pd,pyarrow as pa,pyarrow.parquet as pq,numpy as np,duckdb,os,sys,json,time
base=Path('nat/clean');out=Path('nat/out');out.mkdir(exist_ok=True)
cc=pd.read_csv('upload/ACHA-clinics.csv',dtype={'postal_code':str});cs=cc[cc.analysis_eligible]
snaps=pd.read_csv('nat/best/clinics.tsv',sep='\t',header=None,names=['slug','clinic_id','acc','edge','along','clinic_road_gap_m'])
assert len(snaps)==len(cs)==392 and cs.accredited_site.sum()==62 and snaps.clinic_road_gap_m.max()<=500
assert set(snaps.clinic_id)==set(cs.clinic_id) and set(snaps.loc[snaps.acc==1,'clinic_id'])==set(cs.loc[cs.accredited_site,'clinic_id'])
ref=cc[['clinic_id','clinic','site_type','program_id','accredited_site','analysis_eligible','street','city','state','postal_code','address','lat','lon','position_source','position_note','profile_url','snapshot']].merge(snaps[['clinic_id','clinic_road_gap_m']],how='left',on='clinic_id')
ref.clinic_road_gap_m=ref.clinic_road_gap_m.round(1);ref.to_csv('nat/summary/clinics.csv',encoding='utf-8-sig',index=False)
def lookup(field,missing):
 a=np.zeros(65536,dtype='float64')+missing;a[ref.clinic_id]=ref[field].to_numpy();return a
ACC=lookup('accredited_site',0);ok=lookup('analysis_eligible',0);lon=lookup('lon',np.nan);lat=lookup('lat',np.nan);gap=lookup('clinic_road_gap_m',np.nan)
db=duckdb.connect(config={'memory_limit':'775MB','threads':'3','preserve_insertion_order':'false','temp_directory':'nat/tmp/exportdb'})
types='u2,u2,u2,u2,u4,u4,u4,u4'
def convert(i):
 path=base/f'{i}.xy.routes';info=base/f'{i}.json';meta=json.loads(info.read_text());st=meta['state'];dest=out/f'{st}-{i:03d}.parquet'
 if dest.exists() and dest.stat().st_mtime>max(path.stat().st_mtime,info.stat().st_mtime) and (out/f'{i}.json').is_file():return
 n=meta['records'];r=np.memmap(path,dtype=types,mode='r');assert len(r)==n
 c,a,g,s,m0,m1,t0,t1=[r[f'f{k}'] for k in range(8)]
 assert np.isin(s,[0,1,2,4,8,12]).all()
 assert np.array_equal(s==0,(c>0)&(a>0))
 assert np.all((a==0)|(ACC[a]==1)) and np.all((c==0)|(ok[c]==1)) and not np.any((a>0)&(c==0))
 assert np.all((a==0)|(t0<=t1)) and not np.any((a>0)&(ACC[c]==1)&(t0!=t1))
 assert np.all((a!=c)|(m0==m1)) and g.max()<=300
 xy=np.memmap(base/f'{i}.xy',dtype='<i4',mode='r').reshape(-1,2)
 assert np.array_equal(xy[:,0]==0,s==1)
 # Distances cannot fall short of endpoint separation apart from road snapping, spherical approximation and rounding.
 low=[0,0];worst=[0.,0.]
 for u in range(0,n,180000):
  z=slice(u,u+180000);x,y=xy[z].T/1e6
  for cl,(ids,m,t) in enumerate([(c,m0,t0),(a,m1,t1)]):
   dests=ids[z];ex,ey=lon[dests],lat[dests]
   assert np.all(m[z]<=((t[z].astype(float)+1)*130/3.6+1))
   rad=np.pi/180;direct=12742000*np.arcsin(np.sqrt(np.sin((ey-y)*rad/2)**2+np.cos(ey*rad)*np.cos(y*rad)*np.sin((ex-x)*rad/2)**2))
   diff=direct*.995 - m[z] - g[z] - gap[dests]-3
   low[cl]+=int(np.count_nonzero(diff>0));worst[cl]=max(worst[cl],float(np.max(np.where(diff>0,diff,0))))
 assert low==[0,0],(i,low,worst)
 q=pq.ParquetFile(base/f'{i}.parquet')
 tmp=out/f'{i}.stage'
 writer=None;pos=0
 for batch in q.iter_batches(batch_size=125000):
  nd=len(batch);z=slice(pos,pos+nd)
  b=pa.Table.from_batches([batch])
  assert np.array_equal(b['lon_e6'].fill_null(0).to_numpy(),xy[z,0]) and np.array_equal(b['lat_e6'].fill_null(0).to_numpy(),xy[z,1])
  for name,val in zip(['cid','aid','gap','status','cm','am','ct','atime'],[c,a,g,s,m0,m1,t0,t1]):b=b.append_column(name,pa.array(val[z]))
  db.register('x',b)
  tb=db.sql(f"""SELECT '{st}' AS state,county_fips,{i}::usmallint AS source_id,feature_id,nullif(parcel_id,'') AS parcel_id,nullif(locality,'') AS locality,use_class,
   '{meta['kind']}' AS evidence, (lon_e6/1000000)::DECIMAL(9,6) AS longitude,(lat_e6/1000000)::DECIMAL(9,6) AS latitude,county_nearest,
   CASE WHEN status NOT IN (1,2) THEN gap END AS road_gap_m,
   nullif(cid,0) AS clinic_id,CASE WHEN cid>0 THEN (cm/1609.344)::DECIMAL(8,2) END AS clinic_miles,CASE WHEN cid>0 THEN (ct/60.)::DECIMAL(8,2) END AS clinic_minutes,
   nullif(aid,0) AS accredited_id,CASE WHEN aid>0 THEN (am/1609.344)::DECIMAL(8,2) END AS accredited_miles,CASE WHEN aid>0 THEN (atime/60.)::DECIMAL(8,2) END AS accredited_minutes,
   CASE WHEN aid>0 THEN ((atime-ct)/60.)::DECIMAL(8,2) END AS extra_minutes,
   CASE status WHEN 0 THEN 'both' WHEN 1 THEN 'no_position' WHEN 2 THEN 'no_road_300m' WHEN 8 THEN 'clinic_only' WHEN 12 THEN 'no_path' ELSE 'check' END AS route_status
   FROM x ORDER BY county_fips, (lat_e6//4000),lon_e6""").to_arrow_table()
  if writer is None:
   writer=pq.ParquetWriter(tmp,tb.schema,compression='zstd',compression_level=6,store_decimal_as_integer=True,use_dictionary=['state','county_fips','locality','use_class','evidence','clinic_id','accredited_id','route_status'],column_encoding={k:'DELTA_BINARY_PACKED' for k in ['feature_id','longitude','latitude','clinic_miles','clinic_minutes','accredited_miles','accredited_minutes','extra_minutes']})
  writer.write_table(tb);pos+=nd;db.unregister('x')
 if writer:writer.close()
 assert pos==n and pq.ParquetFile(tmp).metadata.num_rows==n
 tmp.replace(dest)
 qa=dict(meta,clinic_routes=int(np.count_nonzero(c)),accredited_routes=int(np.count_nonzero(a)),clinic_only=int(np.count_nonzero(s==8)),unlocated=int(np.count_nonzero(s==1)),no_road=int(np.count_nonzero(s==2)),no_path=int(np.count_nonzero(s==12)),bad_lower_bound=low,non_monotone=int(np.sum((t0>t1)&(a>0))),size_bytes=dest.stat().st_size)
 (out/f'{i}.json').write_text(json.dumps(qa))
 print(st,i,n,qa['clinic_routes'],qa['accredited_routes'],round(dest.stat().st_size/n,1),'bytes/row',flush=True)
if __name__=='__main__':
 for i in (list(map(int,sys.argv[1:])) or sorted(int(f.name.split('.')[0]) for f in base.glob('*.xy.routes'))):
  try:convert(i)
  except Exception as e:
   import traceback;print('ERROR',i,repr(e)[:160],flush=True);traceback.print_exc()
   if sum(1 for _ in out.glob('*.json'))==0:break
