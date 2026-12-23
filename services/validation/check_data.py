"""Verify the actual regional packages against the release tables. Run from the extracted analysis root."""
import sys,csv,hashlib,json,zipfile
from pathlib import Path
import pandas as pd,duckdb
root=Path('nat/summary')
d=Path(sys.argv[1] if len(sys.argv)>1 else 'parcels')
v=pd.read_csv(root/'validation.csv');s=pd.read_csv(root/'sources.csv',keep_default_na=False)
files=sorted(d.glob('??-???.parquet'));expected=set(v.filename)
assert set(f.name for f in files)==expected,'Missing or unexpected files'
for r in v.itertuples():
 with (d/r.filename).open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==r.sha256,r.filename
assert (v.expected_features==v.fetched_features).all() and (v.expected_pages==v.fetched_pages).all()
assert (v[['clinic_geometry_flags','accredited_geometry_flags','time_order_flags']].to_numpy()==0).all()
db=duckdb.connect(config={'threads':4,'memory_limit':'1GB','preserve_insertion_order':False})
db.read_parquet([str(p) for p in files]).create_view('parcels')
x=db.sql("""select source_id,count(*) as records,count(clinic_id) clinic_routes,count(accredited_id) accredited_routes,
count_if(route_status='clinic_only') clinic_only, count_if(route_status='no_road_300m') no_road, count_if(route_status='no_position') unlocated,
count_if(route_status='no_path') no_path,count_if(accredited_minutes<clinic_minutes or extra_minutes<0) errors,
count_if(clinic_minutes>60) as over_60,count_if(accredited_minutes>60) as a_over_60,
count_if(extra_minutes>=30) as extra30,count_if(zcta is null) as nz,count_if(clinic_minutes is null and clinic_id is not null) AS mismatch
from parcels group by source_id""").df().set_index('source_id').sort_index().fillna(0)
for k in ['records','clinic_routes','accredited_routes','clinic_only','no_road','unlocated','no_path']:
 assert (x[k]==v.set_index('source_id').sort_index()[k]).all(),k
assert x.errors.sum()==0 and x.mismatch.sum()==0
n=pd.read_csv(root/'national.csv').query('cohort=="all"').iloc[0]
for k,m in [('over_60','clinic_over_60'),('a_over_60','accredited_over_60'),('extra30','extra_30_plus')]:
 assert x[k].sum()==n[m]
sh=pd.read_csv(root/'states.csv');zz=pd.read_csv(root/'zip_areas.csv',dtype={'zcta':str});cc=pd.read_csv(root/'counties.csv',dtype={'county_fips':str})
assert zz[(zz.cohort=='all')&zz.zcta.isna()].records.sum()==x.nz.sum()
for group in pd.read_csv(root/'national.csv').itertuples():
 for table in (sh,zz,cc):
  for k in ('records','clinic_routes','accredited_routes','clinic_only','extra_30_plus','no_road_300m','no_path','no_position'):
   assert table.loc[table.cohort==group.cohort,k].sum()==getattr(group,k),(group.cohort,k)
print(f'Passed checks for {len(files)} files and {int(x.records.sum()):,} records')
print('Covered ZIP areas',zz.loc[zz.cohort=='all','zcta'].nunique(),'and counties',cc.loc[(cc.cohort=='all')&(cc.records>0),'county_fips'].nunique())
print('Matched point in ZCTA',int(x.records.sum()-x.nz.sum()),'Unassigned',int(x.nz.sum()))
