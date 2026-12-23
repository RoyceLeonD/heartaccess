"""Join two distinct datasets to the map without mixing their denominators. Validate all delivered feeds."""
from pathlib import Path
import shutil,json,gzip,sys,csv,pandas as pd,hashlib,datetime
from zoneinfo import ZoneInfo
from release import read
def load(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False))
def patch(d):
 for name in ['states','national','zip_areas']+['zip/'+p.stem for p in (d/'zip').glob('*.csv')]:
  df=pd.read_csv(d/(name+'.csv'),dtype={'source_ids':str,'zcta':str,'county_fips':str},keep_default_na=False)
  keys=['clinic_missing_pct','accredited_missing_pct','paired_pct']
  if name in ('states','national'):
   keys.append('zip_coverage_pct')
   df['zip_coverage_pct']=(100*df.covered_areas/df.area_count).round(2)
  df['paired_pct']=(100*df.accredited_routes/df.records).round(2)
  for k in ('clinic','accredited'):df[k+'_missing_pct']=(100*(df.records-df[k+'_routes'])/df.records).round(2)
  df.to_csv(d/(name+'.csv'),index=False,encoding='utf-8-sig')
  if name!='zip_areas':
   path=d/(name+'.json');a=load(path);assert len(a)==len(df)
   for x,y in zip(a,df[keys].to_dict('records')):x.update(y)
   save(path,a)
def areas(p):
 cc=read(p);return {x['state']:sum(y['cohort']=='all' and bool(y['county_fips']) and int(y['records'])>0 and y['state']==x['state'] for y in cc) for x in {g['state']:g for g in cc}.values()}
def go(dist):
 dist=Path(dist);data=dist/'data';hh=data/'housing'
 shutil.copytree('block/data',hh,dirs_exist_ok=True);patch(hh);patch(data)
 old=Path('nat/original');oc=areas(old/'counties.csv');nc=areas(data/'counties.csv')
 op={x['state']:x for x in read(old/'states.csv') if x['cohort']=='all'}
 oz=read(old/'zip_areas.csv');nz=read(data/'zip_areas.csv')
 lookup=load(data/'manifest.json')
 a=load(data/'national.json')[0];b=load(hh/'national.json')[0]
 assert a['records']>=59907123 and b['records']==140498736
 prev={s:{r['zcta'] for r in oz if r['state']==s and r['zcta'] and r['cohort']=='all'} for s in op}
 u={r['state']:r for r in load(hh/'states.json')};p={r['state']:r for r in load(data/'states.json')};assert set(p)==set(u)==set(op) and len(p)==51
 changes=[]
 for s,t in p.items():
  before=op[s]
  assert int(before['records'])<=t['records'] and len(prev[s])<=t['covered_areas']
  changes.append(dict(state=s,state_name=t['state_name'],parcel_records_before=int(before['records']),parcel_records_now=t['records'],parcels_added=t['records']-int(before['records']),any_routes_added=t['clinic_routes']-int(before['clinic_routes']),paired_routes_added=t['accredited_routes']-int(before['accredited_routes']),counties_before=oc[s],counties_now=nc[s],zip_areas_before=len(prev[s]),zip_areas_now=t['covered_areas'],geographic_zip_areas=t['area_count'],parcel_zip_reach_pct=t['zip_coverage_pct'],parcel_zip_gaps=t['area_count']-t['covered_areas'],census_zip_areas=u[s]['covered_areas'],census_housing_units=u[s]['records']))
  for label,table in [('parcel',t),('census',u[s])]:
   for k in ('clinic_routes','accredited_routes','paired_pct','median_clinic_minutes','median_accredited_minutes','median_clinic_miles','median_accredited_miles','median_extra_minutes','clinic_pct_over_60','accredited_pct_over_60'):
    changes[-1][label+'_'+k]=table[k]
 pd.DataFrame(changes).to_csv(data/'changes.csv',index=False,encoding='utf-8-sig')
 lookup.update(snapshot=datetime.datetime.now(ZoneInfo('America/New_York')).date().isoformat(),building_screen=a['building_screen'],counties_with_records=sum(nc.values()),counties_available=len({r['county_fips'] for r in read(data/'counties.csv') if r['county_fips']}),changes='changes.csv',housing=dict(basis='2020 Census housing units including vacant units. Each block internal point is weighted by its housing count. Calculated independently from parcels.',states='housing/states.json',national='housing/national.json',zip_template='housing/zip/{state}.json',csv=['housing/states.csv','housing/zip_areas.csv','housing/sources.csv'],housing_units=b['records'],blocks=b['blocks_with_housing'],zip_areas=b['covered_areas']))
 lookup['version']=hashlib.sha256((data/'zip_areas.csv').read_bytes()+(hh/'zip_areas.csv').read_bytes()).hexdigest()[:16]
 save(data/'manifest.json',lookup)
 allz={(r[1],r[0]) for r in json.load(gzip.open(dist/'shapes/places.bin'))}
 for d,n,states in [(data,a,p),(hh,b,u)]:
  zs=set()
  keys='records clinic_routes accredited_routes clinic_only no_path no_road_300m extra_30_plus'.split()
  assert all(sum(r[k] for r in states.values())==n[k] for k in keys)
  for st,r in states.items():
   ziprows=load(d/'zip'/(st+'.json'))
   assert len({x.get('zcta') for x in ziprows})==len(ziprows)
   assert all(sum(x[k] for x in ziprows)==r[k] for k in keys),(d,st)
   assert len(ziprows)==len(read(d/'zip'/(st+'.csv')))
   assert r['clinic_routes']>=r['accredited_routes'] and r['clinic_routes']>0
   if st in ['AK','HI']:assert not r['accredited_routes'] and r['median_accredited_minutes'] is None
   else:assert r['accredited_routes'] and r['median_accredited_minutes']>=r['median_clinic_minutes']
   for z in ziprows:
    if z['zcta']:
     assert (st,z['zcta']) in allz and len(z['zcta'])==5
     zs.add(z['zcta'])
    assert z['accredited_routes']<=z['clinic_routes']<=z['records']
    assert (z['median_clinic_minutes'] is None)==(z['clinic_routes']==0)
    assert (z['median_accredited_minutes'] is None)==(z['accredited_routes']==0)
  assert len(zs)==n['covered_areas']
  print('Feeds verified',d.name,len(zs),len(states),n['records'],n['clinic_routes'],n['accredited_routes'],flush=True)
 print('Net gain',a['records']-59907123,'records',a['covered_areas']-17293,'ZIP areas',sum(nc.values())-sum(oc.values()),'county equivalents',sum(x['parcels_added']>0 for x in changes),'states')
if __name__=='__main__':go(sys.argv[1])
