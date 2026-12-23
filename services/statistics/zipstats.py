"""ZIP area tables. Keys are state AND ZCTA. Preserve missing-ZCTA rows in a separate bucket."""
from rollup import *
import zipfile,csv
dest=Path('nat/zout')
assert len(list(dest.glob('*.parquet')))==len(list(root.glob('*.parquet')))
totals=[];geo={}
for x in csv.reader((v.decode('utf8') for v in zipfile.ZipFile('nat/raw/towns.zip').open('US.txt')),delimiter='\t'):
 if len(x)>=5:geo.setdefault(x[1],x[2])
for st in sorted(states):
 paths=sorted(dest.glob(st+'-*.parquet'))
 if not paths:continue
 sql="""SELECT coalesce(try_cast(zcta AS integer),0) AS cf, coalesce(clinic_id,0)::int AS id, coalesce(accredited_id,0)::int AS aid,source_id::int AS src,
  (evidence='building')::int AS supp,CASE route_status WHEN 'both' THEN 0 WHEN 'clinic_only' THEN 1 WHEN 'no_road_300m' THEN 2 WHEN 'no_position' THEN 3 WHEN 'no_path' THEN 4 ELSE 9 END AS stat,
 """+', '.join([f'coalesce(({m}*100)::int,-1) AS {m}' for m in metrics])+' FROM inputdata'
 db.read_parquet([str(p) for p in paths]).create_view('inputdata',replace=True)
 a=db.sql(sql).fetchnumpy();x=np.empty(len(a['id']),dtype=type1)
 for k,v in zip(x.dtype.names,a.values()):x[k]=v
 del a,v
 x=x[np.argsort(x['cf'],kind='stable')]
 codes,start,counts=np.unique(x['cf'],return_index=True,return_counts=True)
 for key,l,n in zip(codes,start,counts):
  q=x[l:l+n];k=f'{int(key):05d}' if key else ''
  def mk(t,g):
   row=roll(t,g,st,int(key),len(t),None,None);del row['county_fips'],row['county']
   return dict(zcta=k,place=geo.get(k,''),**row)
  base=mk(q,groups[0]);totals.append(base)
  if not base['building_screen']:totals.append(dict(base,cohort=groups[1]))
  else:
   if base['building_screen']<n:totals.append(mk(q[q['supp']==0],groups[1]))
   totals.append(dict(base,cohort=groups[2]) if base['building_screen']==n else mk(q[q['supp']==1],groups[2]))
 print(st,len(x),len(codes),flush=True)
 del q,x
t=pd.DataFrame(totals)
for name in N:
 t['top_'+name+'_id']=t['top_'+name+'_id'].astype('Int64')
 for n in [60,120]:t[f'{name}_pct_over_{n}']=(t[f'{name}_over_{n}']*100/t[f'{name}_routes']).round(2)
t['delta_30_pct']=(100*t['extra_30_plus']/t['accredited_routes']).round(2)
t.to_csv(summ/'zip_areas.csv',encoding='utf-8-sig',index=False)
print(t.groupby('cohort').records.sum())
