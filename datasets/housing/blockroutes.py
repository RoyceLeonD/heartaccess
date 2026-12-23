"""Run the same two shortest-time paths from each 2020 block with at least one housing unit."""
from pathlib import Path
import os,sys,subprocess,time,json,csv
import numpy as np,pandas as pd
def build(st,slug,ref,marker):
 p=Path(f'block/{st}.xy');o=Path(str(p)+'.routes');s=Path('block/results');s.mkdir(exist_ok=True);dest=s/(st+'.parquet')
 if not p.exists():
  q=pd.read_parquet(f'block/lookup/{st}.parquet')
  q[['lon_e6','lat_e6']].to_numpy(dtype='<i4').tofile(p)
 n=p.stat().st_size//8
 def current(f):return f.exists() and f.stat().st_mtime>marker.stat().st_mtime
 if not current(o) or o.stat().st_size!=n*24:
  subprocess.run(['nat/tmp/assign',slug,str(p)],check=True,env=dict(os.environ,OMP_NUM_THREADS='5'))
 if current(dest) and dest.stat().st_mtime>o.stat().st_mtime:return
 a=pd.read_parquet(f'block/lookup/{st}.parquet');assert n==len(a)
 r=np.fromfile(o,dtype='u2,u2,u2,u2,u4,u4,u4,u4')
 c,d,g,k,m0,m1,t0,t1=[r[f'f{i}'] for i in range(8)]
 assert len(r)==n and np.isin(k,[0,2,8,12]).all()
 assert (g<=300).all() and ((c>0)==np.isin(k,[0,8])).all() and ((d>0)==(k==0)).all()
 assert np.isin(c[c>0],ref.clinic_id[ref.analysis_eligible]).all()
 assert np.isin(d[d>0],ref.clinic_id[ref.analysis_eligible & ref.accredited_site]).all()
 assert np.all(t0[d>0]<=t1[d>0]) and np.all(m0[c==d]==m1[c==d])
 assert ((t0==t1)|(~np.isin(c,ref.clinic_id[ref.accredited_site]))).all()
 for ids,meters,seconds in [(c,m0,t0),(d,m1,t1)]:
  sel=ids>0;v=ref.set_index('clinic_id').loc[ids[sel]]
  assert np.all(meters<=((seconds.astype(float)+1)*130/3.6+1))
  x,y=a.lon_e6.to_numpy()[sel]/1e6,a.lat_e6.to_numpy()[sel]/1e6
  rad=np.pi/180;dlon=v.lon.to_numpy()-x;dlat=v.lat.to_numpy()-y
  sep=12742000*np.arcsin(np.sqrt(np.sin(dlat*rad/2)**2+np.cos(y*rad)*np.cos(v.lat.to_numpy()*rad)*np.sin(dlon*rad/2)**2))
  assert np.all(sep*.995-meters[sel]-g[sel]-v.clinic_road_gap_m.to_numpy()-3<=0)
 a['state']=st;a['zcta']=a.zcta.astype(str).str.zfill(5).replace('00000',None)
 a['route_status']=np.select([k==0,k==8,k==2],['both','clinic_only','no_road_300m'],'no_path')
 a['road_gap_m']=pd.array(g,dtype='UInt16');a.loc[k==2,'road_gap_m']=pd.NA
 for name,ids,dist,sec in [('clinic',c,m0,t0),('accredited',d,m1,t1)]:
  for field,val in [('id',ids),('meters',dist),('seconds',sec)]:
   col=name+'_'+field
   a[col]=pd.array(val,dtype='UInt32');a.loc[ids==0,col]=pd.NA
 a=a.rename(columns={'units':'housing_units'});a.to_parquet(dest.with_suffix('.temp'),index=False,compression='zstd',compression_level=5)
 dest.with_suffix('.temp').replace(dest)
 print(st,n,int(a.housing_units.sum()),int(a.housing_units[c>0].sum()),int(a.housing_units[d>0].sum()),flush=True)
if __name__=='__main__':
 marker=Path('nat/tmp/routed');assert marker.is_file()
 ref=pd.read_csv('nat/summary/clinics.csv')
 data=list(csv.DictReader(open('block/inputs.csv')))
 assert len(data)==51 and ref.analysis_eligible.sum()==392
 for r in sorted(data,key=lambda r: int(r['with_housing'])):
  if len(sys.argv)==1 or r['state'] in sys.argv[1:]:build(r['state'],r['slug'],ref,marker)
