"""Exact county, state and national statistics, including unmatched rows and denominator checks."""
import duckdb,numpy as np,pandas as pd,geopandas as gp,sys,time,os,json
from pathlib import Path
from collections import defaultdict
root=Path('nat/out');summ=Path('nat/summary');summ.mkdir(exist_ok=True)
db=duckdb.connect(config={'threads':3,'memory_limit':'570MB','preserve_insertion_order':False})
counties=gp.read_file('nat/raw/counties.zip',ignore_geometry=True)
counties=counties[counties.STATEFP.astype(int)<=56]
labels=dict(zip(counties.GEOID.astype(int),counties.NAMELSAD))
cst=dict(zip(counties.GEOID.astype(int),counties.STUSPS))
states=dict(zip(counties.STUSPS,counties.STATE_NAME))
clinics=pd.read_csv(summ/'clinics.csv',encoding='utf-8-sig')
cstate=np.zeros(65536,np.int32)
sn={s:i+1 for i,s in enumerate(sorted(states))}
cstate[clinics.clinic_id]=clinics.state.map(sn)
accr=np.zeros(65536,bool);accr[clinics.clinic_id]=clinics.accredited_site
groups=['all','without_building_screen','building_screen']
N=['clinic','accredited']
metrics=['clinic_minutes','accredited_minutes','extra_minutes','clinic_miles','accredited_miles']
type1=np.dtype([('cf','i4'),('id','i4'),('aid','i4'),('source','i4'),('supp','i4'),('status','i4')]+[(m,'i4') for m in metrics])
def fetch(paths):
 query="""SELECT coalesce(try_cast(county_fips AS integer),0) AS cf, coalesce(clinic_id,0)::int AS id,coalesce(accredited_id,0)::int AS aid,source_id::int AS src,
  (evidence='building')::int AS supp,CASE route_status WHEN 'both' THEN 0 WHEN 'clinic_only' THEN 1 WHEN 'no_road_300m' THEN 2 WHEN 'no_position' THEN 3 WHEN 'no_path' THEN 4 ELSE 9 END AS stat,
 """+', '.join([f'coalesce(({m}*100)::int,-1) AS {m}' for m in metrics])+' FROM inputdata'
 db.read_parquet([str(p) for p in paths]).create_view('inputdata',replace=True)
 a=db.sql(query).fetchnumpy()
 x=np.empty(len(a['id']),dtype=type1)
 for k,v in zip(x.dtype.names,a.values()):x[k]=v
 return x
def perc(h,q):
 total=int(h.sum())
 if total==0:return None
 which=(total-1)*q;ix=int(which);frac=which-ix
 a,b=np.searchsorted(h.cumsum(),[ix+1,int(np.ceil(which))+1])
 return round((a*(1-frac)+b*frac)/100,3)
def hist(v):return np.bincount(v[v>=0])
def pctl(x,q):
 if len(x)==0:return None
 return round(float(np.quantile(x,q))/100,3)
def empty():
 return dict(records=0,building_screen=0,clinic_routes=0,accredited_routes=0,clinic_only=0,no_road_300m=0,no_position=0,no_path=0,clinic_over_60=0,accredited_over_60=0,clinic_over_120=0,accredited_over_120=0,clinic_cross_state=0,accredited_cross_state=0,same_destination=0,extra_30_plus=0,accredited_only_over_60=0)
def roll(d,group,st,key,num,histograms,allstats):
 cnt=empty()
 if len(d):
  dist=np.bincount(d['status'],minlength=5);assert len(dist)==5
  both,one,far,no,miss=map(int,dist)
  cnt.update(records=len(d),building_screen=int(d['supp'].sum()),clinic_routes=both+one,accredited_routes=both,clinic_only=one,no_road_300m=far,no_position=no,no_path=miss)
  for prefix,idkey,m in [('clinic','id','clinic_minutes'),('accredited','aid','accredited_minutes')]:
   cnt[prefix+'_over_60']=int((d[m]>6000).sum());cnt[prefix+'_over_120']=int((d[m]>12000).sum())
   cnt[prefix+'_cross_state']=int(((d[idkey]>0)&(cstate[d[idkey]]!=sn[st])).sum())
  cnt['same_destination']=int(((d['id']==d['aid'])&(d['id']>0)).sum())
  cnt['extra_30_plus']=int((d['extra_minutes']>=3000).sum())
  cnt['accredited_only_over_60']=int(((d['accredited_minutes']>6000)&(d['clinic_minutes']<=6000)).sum())
 if key==-1:
  for k,v in cnt.items():allstats[group][k]+=v
 dest={}
 for m in metrics:
  v=d[m];valid=v[v>=0]
  if key==-1:
   h=hist(v);histograms[group][m][:len(h)]+=h
  dest['median_'+m]=pctl(valid,.5)
  if m.endswith('minutes'):dest['p90_'+m]=pctl(valid,.9)
 for label,code in [('clinic','id'),('accredited','aid')]:
  bc=np.bincount(d[code],minlength=1);bc[0]=0
  if key==-1:histograms[group][label][:len(bc)]+=bc
  x=int(bc.argmax());dest['top_'+label+'_id']=x or None;dest['top_'+label+'_parcels']=int(bc[x])
 return dict(cohort=group,state=st,state_name=states[st],county_fips=str(key).zfill(5) if key>0 else '',county=labels.get(key,'Unassigned' if key==0 else ''),source_ids=' '.join(str(n) for n in np.unique(d['source'])),**cnt,**dest)
def do():
 hs={g:{m:np.zeros(1000000 if m in metrics else 65536,dtype='int64') for m in metrics+N} for g in groups}
 overall={g:empty() for g in groups};state_rows=[];county_rows=[]
 by_state=defaultdict(list)
 for path in root.glob('*.parquet'):by_state[path.name[:2]].append(path)
 for st in sorted(states):
  files=by_state[st]
  x=fetch(files) if files else np.empty(0,type1)
  x.sort(order='cf',kind='quicksort') if False else None
  if len(x):x=x[np.argsort(x['cf'],kind='stable')]
  if len(x):assert x['extra_minutes'].min()>=-1 and (x['status']!=9).all()
  for group in groups:
   if group!='all' and not x['supp'].any():
    if group==groups[1]:
     state_rows.append(dict(state_rows[-1],cohort=group))
     last=[dict(r,cohort=group) for r in county_rows if r['state']==st and r['cohort']=='all'];county_rows.extend(last)
     for k in overall[group]:overall[group][k]+=state_rows[-1][k]
     for m in metrics:
      a=hist(x[m]);hs[group][m][:len(a)]+=a
     for label,code in [('clinic','id'),('accredited','aid')]:
      t=np.bincount(x[code],minlength=1);t[0]=0;hs[group][label][:len(t)]+=t
    continue
   v=x if group=='all' else x[x['supp']==(group==groups[2])]
   state_rows.append(roll(v,group,st,-1,len(v),hs,overall))
   keys=[i for i in labels if cst[i]==st]
   if len(v) and v['cf'][0]==0:keys.append(0)
   for key in keys:
    l,r=np.searchsorted(v['cf'],[key,key+1])
    if group==groups[2] and r==l:continue
    county_rows.append(roll(v[l:r],group,st,key,r-l,hs,overall))
   del v
  print(st,len(x),flush=True);del x
 results=[];sites=[]
 for g in groups:
  a=dict(cohort=g,**overall[g])
  for m in metrics:
   h=hs[g][m]
   a['median_'+m]=perc(h,.5)
   if m.endswith('minutes'):a['p90_'+m]=perc(h,.9)
  for label in N:
   h=hs[g][label];a['top_'+label+'_id']=h.argmax();a['top_'+label+'_parcels']=h.max()
  results.append(a)
  for c in clinics.itertuples():
   sites.append(dict(cohort=g,clinic_id=c.clinic_id,clinic=c.clinic,city=c.city,state=c.state,accredited=c.accredited_site,nearest_any=int(hs[g]['clinic'][c.clinic_id]),nearest_accredited=int(hs[g]['accredited'][c.clinic_id])))
 dfs={}
 for kind,table in [('national',results),('states',state_rows),('counties',county_rows),('destinations',sites)]:
  t=pd.DataFrame(table)
  if kind!='destinations':
   for key in N:
    t['top_'+key+'_id']=t['top_'+key+'_id'].astype('Int64')
    for n in [60,120]:
     t[f'{key}_pct_over_{n}']=(t[f'{key}_over_{n}']*100/t[f'{key}_routes']).round(2)
   t['delta_30_pct']=(100*t['extra_30_plus']/t['accredited_routes']).round(2)
  dfs[kind]=t
  t.to_csv(summ/f'{kind}.csv',encoding='utf-8-sig',index=False)
 for g in groups:
  for kind in ['states','counties']:
   u=dfs[kind];a=u[u.cohort==g]
   assert all(a[k].sum()==v for k,v in overall[g].items()),kind
  u=dfs['destinations'];u=u[u.cohort==g]
  assert u.nearest_any.sum()==overall[g]['clinic_routes'] and u.nearest_accredited.sum()==overall[g]['accredited_routes']
 print(results[0])
if __name__=='__main__':do()
