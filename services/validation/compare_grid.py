"""Audit private route records against the rebuilt aggregate projections and grid."""
import pathlib,csv,json,gzip
from decimal import Decimal
import duckdb,pyproj,pyarrow as pa
from collections import Counter
P=pathlib.Path
import sys
source=P(sys.argv[1]).resolve()
dist=P(sys.argv[2]).resolve()
data=dist/'data'
def get(f):return json.loads((data/f).read_text())
db=duckdb.connect(config={'threads':3,'memory_limit':'1450MB','temp_directory':'./tmp'})
clinic=get('clinics.json')
eligible={x['clinic_id'] for x in clinic}
accredited={x['clinic_id'] for x in clinic if x['accredited_site']}
assert len(eligible)==392 and len(accredited)==62 and accredited<=eligible
db.register('centers',pa.table({'id':sorted(eligible),'accr':[i in accredited for i in sorted(eligible)]}))
for name,src,sec,mi in [('parcels',str(source/'nat/zout/*.parquet'),'minutes','miles'),('housing',str(source/'block/results/*.parquet'),'seconds','meters')]:
 db.sql(f"create view {name} as select * from read_parquet('{src}')")
 findings=db.sql(f"""select count(*) n,
 count_if((clinic_id is not null and clinic_id not in (select id from centers)) or (accredited_id is not null and accredited_id not in (select id from centers where accr))) bad_ids,
 count_if((clinic_id is null) != (clinic_{sec} is null) or (clinic_id is null) != (clinic_{mi} is null)
   or (accredited_id is null) != (accredited_{sec} is null) or (accredited_id is null) != (accredited_{mi} is null)) bad_missing,
 count_if((accredited_id is not null and (clinic_id is null or accredited_{sec}<clinic_{sec})) or clinic_{sec}<0 or clinic_{mi}<0 or accredited_{mi}<0) bad_times,
 count_if((route_status='both') != (accredited_id is not null) or (route_status='clinic_only') != (clinic_id is not null and accredited_id is null) or
   (route_status in ('no_path','no_position','no_road_300m')) != (clinic_id is null)) bad_codes,
 count_if((clinic_id is not null and (road_gap_m is null or road_gap_m>300))) bad_roads
 from {name}""").fetchall()[0]
 print(name,findings,flush=True)
 assert not any(findings[1:])
def summary_lookup(arm):
 tbl={}
 for st in get(arm+'states.json'):
  for r in get(arm+'zip/'+st['state']+'.json'):
   key=(st['state'],r['zcta'])
   assert key not in tbl
   tbl[key]=(r['records'],r['clinic_routes'],r['accredited_routes'])
  assert tuple(sum(row[i] for (s,z),row in tbl.items() if s==st['state']) for i in range(3))==tuple(st[k] for k in ('records','clinic_routes','accredited_routes'))
 n=get(arm+'national.json')[0]
 assert tuple(sum(row[i] for row in tbl.values()) for i in range(3))==tuple(n[k] for k in ('records','clinic_routes','accredited_routes'))
 return tbl
p=summary_lookup('')
h=summary_lookup('housing/')
assert p=={(s,z):(n,k,l) for s,z,n,k,l in db.sql("select state,zcta,count(*),count(clinic_id),count(accredited_id) from parcels group by all").fetchall()}
assert h=={(s,z):(n,k,l) for s,z,n,k,l in db.sql("select state,zcta,sum(housing_units),coalesce(sum(housing_units) filter (clinic_id is not null),0),coalesce(sum(housing_units) filter (accredited_id is not null),0) from housing group by all").fetchall()}
print('Recomputed parcel and Census route counts from unaggregated records for', len(p),len(h),'state/ZIP keys, including rows with null ZCTA',flush=True)
locations={(st,z) for z,st,*rest in json.load(gzip.open(dist/'shapes/places.bin'))}
gaps=locations-p.keys()
proj=pyproj.Transformer.from_crs('EPSG:4326','EPSG:6933',always_xy=True)
index=get('estimates/index.json')
manifest=get('manifest.json')['estimates']
with open(data/'estimates/zip_areas.csv',encoding='utf-8-sig') as f:
 rows=list(csv.DictReader(f))
csvmap={(r['state'],r['zcta']):r for r in rows}
assert set(csvmap)==gaps and len(rows)==len(gaps)
tot=Counter()
zctas={z for s,z in p if z}
new_any=set()
new_both=set()
def pct(n,d):
 return round(100*n/d,2) if d else None
def med(n,d):
 return round(n/d,2) if n!=None else None
for s in sorted(index):
 expected={z for st,z in gaps if st==s}
 delivered=get(f'estimates/zip/{s}.json')
 assert set(index[s])==expected=={r['zcta'] for r in delivered} and len(delivered)==len(expected)
 if not expected:continue
 db.register('wanted',pa.table({'zcta':sorted(expected)}))
 origin=db.sql(f"""select b.* from read_parquet('{source}/block/results/{s}.parquet') b inner join wanted using (zcta) where housing_units>0""").to_arrow_table()
 x,y=proj.transform(origin['lon_e6'].to_numpy()*1e-6,origin['lat_e6'].to_numpy()*1e-6)
 db.register('block_points',origin.append_column('x',pa.array(x)).append_column('y',pa.array(y)))
 db.sql("""create or replace temp table selected as with grid as (
 select *,floor(x/1000)*1000+500 cx,floor(y/1000)*1000+500 cy,count(*) over(partition by zcta) src
 from block_points) select * from grid qualify row_number() over(partition by zcta, cx, cy order by pow(x-cx,2)+pow(y-cy,2),block_id)=1""")
 summary=db.sql("""select zcta,coalesce(max(src),0),count(block_id),count(clinic_id),count(accredited_id),
 median(clinic_seconds),median(accredited_seconds),median(clinic_meters),median(accredited_meters),median(accredited_seconds::bigint-clinic_seconds::bigint),
 count(*) filter (clinic_seconds>3600),count(*) filter (accredited_seconds>3600),count(*) filter (accredited_seconds>=clinic_seconds+1800),
 count(*) filter (route_status='no_path'),count(*) filter (route_status='no_road_300m')
 from wanted left join selected using(zcta) group by zcta""").fetchall()
 results={}
 for z,b,n,c,a,ct,at,cm,am,extra,overc,overa,d,np,nr in summary:
  results[z]=dict(state=s,source_blocks=b,sample_cells=n,parcel_records=0,clinic_routes=c,accredited_routes=a,clinic_only=c-a,no_path=np,no_road_300m=nr,
     median_clinic_minutes=med(ct,60),median_accredited_minutes=med(at,60),median_clinic_miles=med(cm,1609.344),median_accredited_miles=med(am,1609.344),median_extra_minutes=med(extra,60),
     clinic_missing_pct=pct(n-c,n),accredited_missing_pct=pct(n-a,n),clinic_pct_over_60=pct(overc,c),accredited_pct_over_60=pct(overa,a),paired_pct=pct(a,n),delta_30_pct=pct(d,a),
     estimate_status='both' if a else 'clinic_only' if c else 'no_path_or_road' if n else 'no_sample',cohort='zip_grid_1km')
  tot.update({results[z]['estimate_status']:1,'source_blocks':b,'sample_cells':n,'clinic_routes':c,'accredited_routes':a})
  if z not in zctas and c:new_any.add(z)
  if z not in zctas and a:new_both.add(z)
 for dest in ['clinic','accredited']:
  targets={z:(j,k) for z,j,k in db.sql(f"""with freq as (select zcta,{dest}_id as j,count(*) as k from selected where {dest}_id is not null group by all) select * from freq qualify row_number() over(partition by zcta order by k desc,j)=1""").fetchall()}
  for z in results:
   results[z]['top_'+dest+'_id'],results[z]['top_'+dest+'_cells']=targets.get(z,(None,0))
 for r in delivered:
  z=r['zcta']
  assert index[s][z]==r['estimate_status']
  for k,v in results[z].items():
   assert r[k]==v,(s,z,k,v,r[k])
   raw=csvmap[s,z][k]
   if isinstance(v,(int,float)):
    assert Decimal(str(v))==Decimal(raw),(s,z,k,v,raw)
   else:
    assert ('' if v is None else v)==raw,(s,z,k,v,raw)
 assert manifest['by_state'][s]=={'missing_parcels':len(expected),'with_drive':sum(r['clinic_routes']>0 for r in delivered),'with_both':sum(r['accredited_routes']>0 for r in delivered)}
 print(s,len(delivered),flush=True)
for k in ('sample_cells','clinic_routes','accredited_routes'):assert tot[k]==manifest[k]
assert manifest['additional_distinct_zctas_with_drive']==len(new_any)
assert manifest['additional_distinct_zctas_with_both']==len(new_both)
print('Verified',len(index),len(gaps),len(new_any),len(new_both),tot)
