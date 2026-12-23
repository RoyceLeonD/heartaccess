from pathlib import Path
import csv,json,duckdb,numpy as np
from release import read
q=Path('block/data');p=Path('block/results')
db=duckdb.connect(config={'threads':3,'memory_limit':'1000MB'})
a=db.sql("""select state,count(*) as n,count(distinct block_id) as nb, sum(housing_units) as u,sum(case when clinic_id is not null then housing_units else 0 end) as c,sum(case when accredited_id is not null then housing_units else 0 end) as a, count_if(coalesce(accredited_seconds<clinic_seconds,false) or (accredited_id is not null and clinic_id is null)) as invalid from 'block/results/*.parquet' group by state""").fetchall()
s={r['state']:r for r in json.loads((q/'states.json').read_text())}
assert len(s)==len(a)==51
for st,n,nb,u,c,ap,inv in a:
 r=s[st]
 assert n==nb==r['blocks_with_housing'] and u==r['records'] and ap==r['accredited_routes'] and c==r['clinic_routes'] and inv==0
for st in ['SD','KY','AK','HI','DC','GA','PA','ID','LA','AL','IL','CA']:
 x=db.sql(f"select housing_units,clinic_seconds,accredited_seconds,clinic_meters,accredited_meters from 'block/results/{st}.parquet'").fetchnumpy()
 for name in ['clinic','accredited']:
  for measure,tag,den in [('seconds','minutes',60),('meters','miles',1609.344)]:
   v=x[name+'_'+measure];q0=~np.ma.getmaskarray(v)
   if not q0.any():assert s[st]['median_'+name+'_'+tag] is None;continue
   y=np.repeat(np.asarray(v)[q0],x['housing_units'][q0])
   assert round(float(np.median(y))/den,2)==s[st]['median_'+name+'_'+tag]
print('51 summaries match all block and weighted route totals. Independent median checks passed.')
