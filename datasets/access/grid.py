"""Independent equal-area ZIP fallback. Never modify parcel or housing metrics."""
import csv, gzip, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from pyproj import Transformer

cache = Path('nat/grid')
project = Transformer.from_crs(4326,6933,always_xy=True)
def load(p): return json.loads(p.read_text())
def encoded(x): return json.dumps(x,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def read(p):
    with p.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def pct(num,den): return round(100*num/den,2) if den else None
def value(x,divisor): return round(float(np.median(x))/divisor,2) if len(x) else None

def summarize(df, st, name, z, place, candidates):
    n=len(df)
    r=dict(cohort='zip_grid_1km',state=st,state_name=name,zcta=z,place=place or None,
           parcel_records=0,source_blocks=int(candidates),sample_cells=n)
    for dest in ['clinic','accredited']:
        have=df[dest+'_id'].notna()
        count=int(have.sum())
        ids=df[dest+'_id'][have].values
        trip=df[dest+'_seconds'][have].values
        road=df[dest+'_meters'][have].values
        r[dest+'_routes']=count
        r[dest+'_missing_pct']=pct(n-count,n)
        r['median_'+dest+'_minutes']=value(trip,60)
        r['median_'+dest+'_miles']=value(road,1609.344)
        r[dest+'_pct_over_60']=pct(int((trip>3600).sum()),count)
        if count:
            key,freq=np.unique(ids,return_counts=True)
            r['top_'+dest+'_id']=int(key[freq.argmax()])
            r['top_'+dest+'_cells']=int(freq.max())
        else:
            r['top_'+dest+'_id']=None
            r['top_'+dest+'_cells']=0
    paired=r['accredited_routes']
    delta=(df.accredited_seconds.astype(float)-df.clinic_seconds.astype(float)).dropna().values
    assert len(delta)==paired and (delta>=0).all()
    r.update(paired_pct=pct(paired,n),median_extra_minutes=value(delta,60),
             delta_30_pct=pct(int((delta>=1800).sum()),paired),
             clinic_only=r['clinic_routes']-paired,
             no_road_300m=int((df.route_status=='no_road_300m').sum()),
             no_path=int((df.route_status=='no_path').sum()),
             estimate_status='both' if paired else 'clinic_only' if r['clinic_routes'] else 'no_path_or_road' if n else 'no_sample')
    assert n==r['no_road_300m']+r['no_path']+r['clinic_routes']
    return r

def calculate(st,name,gaps,names,clinics):
    # Select strictly by geometry, before considering any trip outcomes.
    x=pq.read_table('block/results/'+st+'.parquet').to_pandas()
    assert x.state.eq(st).all() and (x.housing_units>0).all() and x.block_id.is_unique
    x=x.loc[x.zcta.isin(gaps)].copy()
    counts=x.zcta.value_counts()
    u,v=project.transform(x.lon_e6.to_numpy()/1e6,x.lat_e6.to_numpy()/1e6)
    assert np.isfinite(u).all() and np.isfinite(v).all()
    x['gx']=np.floor(u/1000).astype(int)
    x['gy']=np.floor(v/1000).astype(int)
    x['d2']=(u-x.gx*1000-500)**2+(v-x.gy*1000-500)**2
    keys=['zcta','gx','gy']
    picks=x.sort_values(['d2','block_id']).drop_duplicates(keys).copy()
    assert len(picks)==x.groupby(keys).ngroups
    assert (picks.d2==x.groupby(keys).d2.transform('min').loc[picks.index]).all()
    for k in ['clinic','accredited']:
        valid=set(c['clinic_id'] for c in clinics if k=='clinic' or c['accredited_site'])
        has=picks[k+'_id'].notna()
        assert picks[k+'_id'][has].isin(valid).all()
        for unit in ['_seconds','_meters']:
            assert has.equals(picks[k+unit].notna()) and (picks[k+unit][has]>=0).all()
    assert (picks.accredited_id.isna()|picks.clinic_id.notna()).all()
    groups=dict(tuple(picks.groupby('zcta')))
    blank=picks.iloc[0:0]
    rows=[summarize(groups.get(z,blank),st,name,z,names[z],counts.get(z,0)) for z in sorted(gaps)]
    assert sum(r['sample_cells'] for r in rows)==len(picks)
    # Reproduce both sets of medians and the paired difference by independent grouped reductions.
    picks['extra_seconds']=picks.accredited_seconds.astype(float)-picks.clinic_seconds.astype(float)
    for k in ['clinic_seconds','clinic_meters','accredited_seconds','accredited_meters','extra_seconds']:
        column='median_'+k.replace('seconds','minutes').replace('meters','miles')
        stats=picks.groupby('zcta')[k].median().dropna().to_dict()
        div=60 if k.endswith('seconds') else 1609.344
        for r in rows:
            z=r['zcta']
            assert r[column]==(round(float(stats[z])/div,2) if z in stats else None)
    return rows

def build(dist,rebuild=False):
    cache.mkdir(exist_ok=True)
    data=Path(dist)/'data'
    out=data/'estimates'
    (out/'zip').mkdir(exist_ok=True,parents=True)
    places=json.load(gzip.open(Path(dist)/'shapes/places.bin'))
    clinics=load(data/'clinics.json')
    assert len(clinics)==392 and sum(c['accredited_site'] for c in clinics)==62
    refs={x['source_id']:{k:x[k] for k in ['source_name','publisher_or_account','item_url','location_or_description','origin','evidence','item_modified_utc']} for x in read(data/'sources.csv')}
    for f in read(data/'selection.csv'):
        refs[f['source_id']].update({k:f[k] for k in ['fields','eligible_sql','query_filter']})
    (data/'references.json').write_bytes(encoded(refs))
    aggregates=[]; used=set(); bystate={}; index={}
    for state in load(data/'states.json'):
        st=state['state']
        names={z:n for z,s,n,*_ in places if s==st}
        parcels=load(data/'zip'/f'{st}.json')
        covered={r['zcta'] for r in parcels if r['zcta'] and r['records']}
        assert all(set(r['source_ids'].split())<=refs.keys() for r in parcels if r.get('source_ids'))
        assert len(covered)==state['covered_areas'] and len(names)==state['area_count'] and covered<=names.keys()
        gaps=names.keys()-covered
        stage=cache/(st+'.json.gz')
        if rebuild or not stage.exists():
            rows=calculate(st,state['state_name'],gaps,names,clinics)
            stage.write_bytes(gzip.compress(encoded(rows),mtime=0))
        else:
            rows=[r for r in json.load(gzip.open(stage)) if r['zcta'] in gaps]
        assert len(rows)==len(gaps) and {r['zcta'] for r in rows}==gaps
        assert all(r['state']==st and r['parcel_records']==0 and r['cohort']=='zip_grid_1km' for r in rows)
        if st in ('AK','HI'): assert all(not r['accredited_routes'] for r in rows)
        (out/'zip'/(st+'.json')).write_bytes(encoded(rows))
        aggregates.extend(rows);used.update(covered)
        bystate[st]=dict(missing_parcels=len(gaps),with_drive=sum(r['clinic_routes']>0 for r in rows),
                         with_both=sum(r['accredited_routes']>0 for r in rows))
        index[st]={r['zcta']:r['estimate_status'] for r in rows}
        print(st,bystate[st],flush=True)
    assert len(bystate)==51 and len(places)==len(aggregates)+sum(s['covered_areas'] for s in load(data/'states.json'))
    assert len(used)==load(data/'national.json')[0]['covered_areas']
    with (out/'zip_areas.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(aggregates[0]))
        w.writeheader();w.writerows(aggregates)
    (out/'index.json').write_bytes(encoded(index))
    new={r['zcta'] for r in aggregates if r['clinic_routes']}-used
    both={r['zcta'] for r in aggregates if r['accredited_routes']}-used
    m=load(data/'manifest.json')
    summary=dict(cohort='zip_grid_1km',snapshot=m['snapshot'],state_zip_gaps=len(aggregates),
        state_zip_estimates=sum(v['with_drive'] for v in bystate.values()),
        state_zip_both=sum(v['with_both'] for v in bystate.values()),
        no_sample=sum(not r['sample_cells'] for r in aggregates),
        national_zctas_without_parcels=len({z for z,s,*_ in places}-used),
        additional_distinct_zctas_with_drive=len(new),additional_distinct_zctas_with_both=len(both),
        sample_cells=sum(r['sample_cells'] for r in aggregates),
        clinic_routes=sum(r['clinic_routes'] for r in aggregates),
        accredited_routes=sum(r['accredited_routes'] for r in aggregates))
    print(summary)
    doc=dict(**summary,by_state=bystate,unit='One selected block point per occupied equal-area grid cell within each state and 2020 ZCTA with zero qualifying parcels.',
        grid='EPSG:6933, 1000 m projected grid spacing. Cell indices are floor(x/1000), floor(y/1000). Choose the 2020 housing block internal point nearest its cell center, tie by Census block ID. Select before checking routes. All selected cells count once.',
        routing='Saved December 2026 OSM network and fixed ACHA destinations. Fastest trips to any eligible site and to accredited centers independently. Distance follows that route. Report median of paired time differences. No traffic, ferries or international roads.',
        interpretation='Cell counts are neither parcel nor housing counts. Medians and over-hour shares omit unavailable routes. Missing shares use all selected cells. No substitution into parcel or housing aggregates. A ZIP can have several state portions. Null values are unavailable.',
        sources=['../housing/sources.csv','../road_extracts.csv','../clinics.csv','https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_tabblock20_natl.txt','https://www.census.gov/programs-surveys/geography/guidance/geo-areas/zctas.html'])
    (out/'method.json').write_bytes(encoded(doc))
    m['estimates']=dict(**summary,zip_template='estimates/zip/{state}.json',csv='estimates/zip_areas.csv',method='estimates/method.json',index='estimates/index.json',by_state=bystate)
    m['references']='references.json'
    m['version']=hashlib.sha256(b''.join((data/p).read_bytes() for p in ('zip_areas.csv','housing/zip_areas.csv','county_coverage.csv','estimates/zip_areas.csv','references.json'))).hexdigest()[:16]
    (data/'manifest.json').write_bytes(encoded(m))

if __name__=='__main__':build(sys.argv[1],'--rebuild' in sys.argv)
