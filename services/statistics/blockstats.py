"""Housing-unit weighted summaries from the 2020 Census. One modeled origin per block."""
from pathlib import Path
import numpy as np, pandas as pd, json,gzip,sys,hashlib,shutil
import duckdb
db=duckdb.connect(config={'threads':3,'memory_limit':'1150MB'})
target=Path('block/data');(target/'zip').mkdir(parents=True,exist_ok=True)
states={r.state:r.state_name for r in pd.read_csv('nat/summary/states.csv').itertuples() if r.cohort=='all'}
sn={k:j+1 for j,k in enumerate(sorted(states))}
clinic=pd.read_csv('nat/summary/clinics.csv')
lookup=np.zeros(65536,np.int32);lookup[clinic.clinic_id]=clinic.state.map(sn)
places=json.load(gzip.open((Path(sys.argv[1]) if len(sys.argv)>1 else Path('site/dist'))/'shapes/places.bin'))
byplace={(st,z):a for z,st,a,*tail in places}
def stats(x,st=None,z=None):
 w=x['units']
 def total(mask):return int(w[mask].sum())
 c=x['cid'];d=x['aid'];ca=c>0;da=d>0
 paired=total(da);anycount=total(ca)
 r={'cohort':'housing_2020','state':st or 'US','state_name':states.get(st,'United States')}
 if z is not None:r.update(zcta=z or None,place=byplace.get((st,z),'') or None)
 r.update(records=int(w.sum()),housing_units=int(w.sum()),blocks_with_housing=len(x),clinic_routes=anycount,accredited_routes=paired,clinic_only=anycount-paired,no_road_300m=total(x['far']==1),no_path=total(x['unreachable']==1),same_destination=total((c==d)&da),extra_30_plus=total((x['asec']-x['csec']>=1800)&da),accredited_only_over_60=total((x['asec']>3600)&(x['csec']<=3600)&da))
 assert r['records']==anycount+r['no_road_300m']+r['no_path']
 r['delta_30_pct']=round(100*r['extra_30_plus']/paired,2) if paired else None
 for label,key,keep,count in [('clinic','c',ca,anycount),('accredited','a',da,paired)]:
  ids=x[key+'id'];sec=x[key+'sec']
  r[label+'_cross_state']=total((lookup[ids]!=x['st'])&keep)
  for cut in [60,120]:
   n=total((sec>cut*60)&keep)
   r[label+'_over_'+str(cut)]=n;r[label+'_pct_over_'+str(cut)]=round(100*n/count,2) if count else None
  if count:
   dest=ids[keep];weights=w[keep]
   if len(dest)>5000:
    h=np.bincount(dest,weights=weights);j=int(h.argmax());v=int(h[j])
   else:
    codes,ix=np.unique(dest,return_inverse=True);h=np.bincount(ix,weights=weights);j=int(codes[h.argmax()]);v=int(h.max())
  else:j=None;v=0
  r['top_'+label+'_id']=j;r['top_'+label+'_units']=v
 for label,mask,val,den in [('clinic_minutes',ca,x['csec'],60),('accredited_minutes',da,x['asec'],60),('extra_minutes',da,x['asec']-x['csec'],60),('clinic_miles',ca,x['cm'],1609.344),('accredited_miles',da,x['am'],1609.344)]:
  v=val[mask];wei=w[mask]
  if len(v):
   if len(v)>15000:
    cs=np.cumsum(np.bincount(v,weights=wei));values=None
   else:
    sort=np.argsort(v);cs=np.cumsum(wei[sort]);values=v[sort]
  def pct(q):
   if not len(v):return None
   pos=(cs[-1]-1)*q;left=int(pos);frac=pos-left
   a,b=np.searchsorted(cs,[left+1,int(np.ceil(pos))+1])
   if values is not None:a,b=values[a],values[b]
   return round((int(a)*(1-frac)+int(b)*frac)/den,2)
  r['median_'+label]=pct(.5)
  if den==60:r['p90_'+label]=pct(.90)
 return r
def write(name,rows,js=True):
 table=pd.DataFrame(rows)
 for k in ('top_clinic_id','top_accredited_id'):table[k]=table[k].astype('Int64')
 table.to_csv(target/(name+'.csv'),index=False,encoding='utf-8-sig')
 if js:(target/(name+'.json')).write_text(json.dumps(rows,allow_nan=False,separators=(',',':'),ensure_ascii=False))
def read(st):
 a=db.sql(f"""select housing_units::int as units,coalesce(zcta::int,0) as z,coalesce(clinic_id,0)::int as cid,coalesce(accredited_id,0)::int as aid,coalesce(clinic_seconds,0)::int as csec,coalesce(accredited_seconds,0)::int as asec,coalesce(clinic_meters,0)::int as cm,coalesce(accredited_meters,0)::int as am,(route_status='no_road_300m')::int as far,(route_status='no_path')::int as unreachable,{sn[st]}::int as st from 'block/results/{st}.parquet' order by z""").fetchnumpy()
 return np.rec.fromarrays(list(a.values()),names=list(a.keys()))
def main():
 allrows=[];ss=[];zz=[];inputs=pd.read_csv('block/inputs.csv',dtype={'code':str})
 assert len(states)==len(inputs)==51
 numbers='records blocks_with_housing clinic_routes accredited_routes clinic_only no_path no_road_300m extra_30_plus clinic_over_60 accredited_over_60'.split()
 for st in sorted(states):
  x=read(st);allrows.append(x);s=stats(x,st)
  assert s['records']==int(inputs.loc[inputs.state==st,'housing_units'].iloc[0])
  if st in ['AK','HI']:assert s['accredited_routes']==0 and s['median_accredited_minutes'] is None
  else:assert s['accredited_routes']>0
  codes,idx,n=np.unique(x.z,return_counts=True,return_index=True);rows=[]
  for code,i,ct in zip(codes,idx,n):
   z=str(code).zfill(5) if code else ''
   if z:assert (st,z) in byplace
   rows.append(stats(x[i:i+ct],st,z))
  assert all(sum(a[k] for a in rows)==s[k] for k in numbers)
  s.update(area_count=sum(a==st for a,b in byplace),covered_areas=int(np.count_nonzero(codes)),unassigned_zcta=sum(r['records'] for r in rows if not r['zcta']))
  write('zip/'+st,rows);ss.append(s);zz.extend(rows)
  print(st,s['records'],s['clinic_routes'],s['accredited_routes'],s['covered_areas'],flush=True)
 x=np.concatenate(allrows);del allrows
 u=stats(x);u.update(area_count=len(set(p[0] for p in places)),covered_areas=len({a['zcta'] for a in zz if a['zcta']}),unassigned_zcta=sum(a['unassigned_zcta'] for a in ss))
 assert all(sum(a[k] for a in ss)==u[k] for k in numbers)
 assert u['records']==140498736 and u['blocks_with_housing']==5879041 and u['covered_areas']>33000
 write('national',[u]);write('states',ss);write('zip_areas',zz,False)
 shutil.copyfile('block/inputs.csv',target/'sources.csv')
 print(u,flush=True)
if __name__=='__main__':main()
