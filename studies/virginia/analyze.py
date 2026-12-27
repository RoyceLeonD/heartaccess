"""Rebuild all aggregate tables using the authorized HeartAccess housing shards.
Run python analyze.py origins.parquet routes.parquet south-atlantic.csv.
The released package contains only ten-area summaries. No geocodes are exported below ZCTA.
"""
from pathlib import Path
import sys,hashlib
import pandas as pd
import numpy as np
root=Path(__file__).parent/'data'
source,results,atlantic=map(Path,sys.argv[1:])
for p,h in [(source,'15ee829d1ae5a29b1ed9729b14814158465c3044124c44e324e4109901a59676'),
            (results,'534fb6cd23c33996ba8781e64724c4db1c9af359d0efdce1817496b43e85af09')]:
    assert hashlib.sha256(p.read_bytes()).hexdigest()==h
a=pd.read_parquet(source).merge(pd.read_parquet(results),on=['state','block_id'],validate='1:1')
h=pd.read_csv(root/'census_h2.csv',dtype={'zcta':str}).set_index('zcta')
assert len(a)==118166 and a.housing_units.sum()==3618247
a=a[a.zcta.isin(h.index)].copy()
assert len(a)==1850 and a.block_id.is_unique
assert ((h>0).sum(axis=1)==1).all()
assert a.groupby('zcta').housing_units.sum().eq(h.sum(axis=1)).all()
a['type']=a.zcta.map(h.idxmax(axis=1))
a['extra_seconds']=a.accredited_seconds-a.clinic_seconds
for col in ['clinic_seconds','accredited_seconds']:
    assert a[col].notna().eq(a.route_status.eq('both')).all()
ref=pd.read_csv(atlantic,dtype={'zcta':str})
ref=ref[(ref.state=='VA')&ref.zcta.isin(h.index)].set_index('zcta')
def stats(f):
    ok=f[f.route_status=='both']
    n=int(f.housing_units.sum())
    v=int(ok.housing_units.sum())
    r=dict(blocks_with_housing=len(f),housing_units=n,paired_blocks=len(ok),paired_units=v,
           missing_blocks=len(f)-len(ok),missing_units=n-v,
           pct_blocks_missing=100*(1-len(ok)/len(f)),pct_units_missing=100*(1-v/n),
           paired_pct=100*v/n,all_share_pct=100*n/a.housing_units.sum(),
           paired_share_pct=100*v/a.loc[a.route_status=='both','housing_units'].sum())
    r['representation_ratio']=r['paired_share_pct']/r['all_share_pct']
    for status in ['no_road_300m','no_path']:
        r[status]=int(f.loc[f.route_status==status,'housing_units'].sum())
    assert r['no_road_300m']+r['no_path']==r['missing_units']
    for m in ['clinic','accredited','extra']:
        col=m+'_seconds'
        val=np.repeat(ok[col].to_numpy(),ok.housing_units.to_numpy())
        r['median_'+m+'_minutes']=np.median(val)/60
        if m=='extra':continue
        r[m+'_over_60']=int(sum(val>3600))
        for endpoint,value in [('lower',0),('upper',np.inf)]:
            vals=np.repeat(f[col].fillna(value).to_numpy(),f.housing_units.to_numpy())
            # Median of an even-sized array uses the average of its two middle values.
            vals.sort()
            r[m+'_'+endpoint+'_minutes']=(vals[(n-1)//2]+vals[n//2])/120
    return r
def save(rows,name):
    pd.DataFrame(rows).to_csv(root/(name+'.csv'),index=False,float_format='%.8f')
areas=[]
for z,f in a.groupby('zcta'):
    r=stats(f)
    for col in set(r).intersection(ref.columns):
        assert abs(float(ref.at[z,col])-r[col])<=.00501, (z,col)
    assert ref.at[z,'clinic_routes']==ref.at[z,'accredited_routes']==r['paired_units']
    areas.append(dict(zcta=z,place=ref.at[z,'place'],group=f.type.iloc[0],**r,
                      census='https://data.census.gov/table/DECENNIALDHC2020.H2?g=860XX00US'+z,
                      profile='https://heartaccess.org/states/VA/'+z,
                      missing_map='https://heartaccess.org/?basis=housing&destination=clinic&metric=missing#VA/'+z))
save(areas,'areas')
small={r['zcta'] for r in areas if r['paired_pct']<50}
groups=[];omit=[]
for g,f in a.groupby('type'):
    groups.append(dict(group=g,**stats(f)))
    for z in sorted(set(f.zcta)):
        omit.append(dict(group=g,exclude=z,**stats(f[f.zcta!=z])))
    if g=='Rural':
        omit.append(dict(group=g,exclude=' + '.join(sorted(small)),**stats(f[~f.zcta.isin(small)])))
save(groups,'groups');save(omit,'sensitivity')
r=next(row for row in groups if row['group']=='Rural')
save([dict(ratio=k/100,assumed_total=1000,illustrative_missing_per_thousand=1000*(k*r['missing_units'])/(k*r['missing_units']+100*r['paired_units'])) for k in range(0,301)],'scenarios')
print('Checked',len(areas),'areas against release. Rural units outside matched routes:',r['missing_units'])
