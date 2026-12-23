"""Validate all rollups and build static, versioned JSON/CSV data feeds for the interactive map."""
import pandas as pd,sys,os,numpy as np,json,gzip,shutil,csv,hashlib
from pathlib import Path
from collections import defaultdict
src=Path('nat/summary');dist=Path(sys.argv[1]) if len(sys.argv)>1 else Path('build/site')
data=dist/'data';(data/'zip').mkdir(parents=True,exist_ok=True)
def read(stem):
 df=pd.read_csv(src/(stem+'.csv'),dtype={'zcta':str,'county_fips':str,'source_ids':str,'postal_code':str},keep_default_na=False)
 return df
def arr(df):
 ans=df.replace({'':None}).to_dict('records')
 numbers=set(df.columns)-set('state state_name county county_fips zcta place cohort source_ids'.split())
 for r in ans:
  for k in numbers:
   if r[k] is not None:
    v=float(r[k]);r[k]=int(v) if v.is_integer() else v
 return ans
def jsfile(path,records):path.write_text(json.dumps(records,ensure_ascii=False,allow_nan=False,separators=(',',':')))
def write(path,df,api=True):
 if api:jsfile(data/(path+'.json'),arr(df))
 df.to_csv(data/(path+'.csv'),encoding='utf-8-sig',index=False)
ss=read('states');nz=read('national');zips=read('zip_areas');co=read('counties')
metrics='records building_screen clinic_routes accredited_routes clinic_only no_road_300m no_position no_path clinic_over_60 accredited_over_60 clinic_cross_state accredited_cross_state same_destination extra_30_plus'.split()
for cohort in nz.cohort:
 nat=nz[nz.cohort==cohort].iloc[0]
 a=ss[ss.cohort==cohort].set_index('state')[metrics].astype('int64')
 assert (a.sum()==nat[metrics].astype('int64')).all()
 for other in [zips,co]:
  b=other[other.cohort==cohort].groupby('state')[metrics].sum().astype('int64')
  assert (b.reindex(a.index,fill_value=0)==a).all().all()
select=lambda df:df[df.cohort=='all'].copy()
ss=select(ss);nz=select(nz);zips=select(zips);co=select(co)
places=json.loads(gzip.decompress((dist/'shapes/places.bin').read_bytes()))
xy={(a[1],a[0]):a[2] for a in places}
assert all((r.state,r.zcta) in xy for r in zips.itertuples() if r.zcta)
zips['place']=[xy.get((r.state,r.zcta),'') for r in zips.itertuples()]
for k in ['area_count','covered_areas','unassigned_zcta']:
 ss[k]=0
for i in ss.itertuples():
 z=zips[zips.state==i.state].copy()
 assert z.zcta.is_unique
 ss.loc[i.Index,['area_count','covered_areas','unassigned_zcta']]=[sum(a[1]==i.state for a in places),int((z.zcta!='').sum()),int(z[z.zcta==''].records.sum())]
 write('zip/'+i.state,z)
nz['area_count']=len(set(x[0] for x in places));nz['covered_areas']=zips[zips.zcta!=''].zcta.nunique()
nz['unassigned_zcta']=int(zips[zips.zcta==''].records.sum())
for name,frame in [('national',nz),('states',ss),('zip_areas',zips),('counties',co)]:write(name,frame,name not in ('zip_areas','counties'))
for name in ['clinics','sources','credits','selection','validation','openaddresses_parcel_catalog','road_extracts','OpenAddresses-LICENSE']:
 shutil.copy(src/(name+('.txt' if 'LICENSE' in name else '.csv')),data)
clinics=read('clinics');clinics=clinics[clinics.analysis_eligible.astype(str)=='True']
jsfile(data/'clinics.json',clinics[['clinic_id','clinic','city','state','accredited_site','address','profile_url','lat','lon','site_type']].to_dict('records'))
shutil.copy('atlas/registry/Basesheet-LICENSE.txt',data)
manifest=dict(snapshot='2026-12-19',model='Uncongested car travel. Fastest route per destination class.',zcta='2020 ZIP Code Tabulation Areas, Census 2025 TIGER/Line',coverage='Partial U.S. parcel coverage. The unit of observation is a parcel record. Missing values are not zero.',sources=len(read('sources')),sites=len(clinics),accredited=int(clinics.accredited_site.sum()),records=int(nz.records.iloc[0]),states='states.json',national='national.json',clinics='clinics.json',zip_template='zip/{state}.json',csv=['states.csv','zip_areas.csv','counties.csv','clinics.csv','sources.csv','credits.csv','selection.csv','validation.csv'],states_available=ss.state.to_list())
manifest['version']=hashlib.sha256((data/'zip_areas.csv').read_bytes()).hexdigest()[:16]
jsfile(data/'manifest.json',manifest)
print('Validated ZIP and county data for every state and cohort',len(ss),len(zips),int(nz.records.iloc[0]),int(nz.covered_areas.iloc[0]))
