"""Independently compare five exact drive medians to the state and ZIP feeds."""
import duckdb,sys,csv,math,json
from pathlib import Path
data=Path(sys.argv[1])/'data'
cols=['clinic_minutes','accredited_minutes','clinic_miles','accredited_miles','extra_minutes']
st={r['state']:r for r in json.loads((data/'states.json').read_text())}
db=duckdb.connect(config={'memory_limit':'1150MB','threads':2,'preserve_insertion_order':False})
assert len(st)==51
n=0
def verify(got,r):
 assert got[0]==r['records']
 for i,v in enumerate(got[1:]):
  x=r['median_'+cols[i]]
  assert (x is None and v is None) or (x is not None and v is not None and math.isclose(v,x,abs_tol=.00001)),(r.get('state'),r.get('zcta'),cols[i],x,v)
for s,r in sorted(st.items()):
 keys=json.loads((data/'zip'/(s+'.json')).read_text())
 zz={q['zcta'] or '':q for q in keys}
 query='count(*),'+','.join('median('+k+'::DOUBLE)' for k in cols)
 table="'nat/zout/"+s+"-*.parquet'"
 verify(db.sql('select '+query+' from '+table).fetchall()[0],r)
 for row in db.sql("select coalesce(zcta,'') as z,"+query+" from "+table+" group by 1").fetchall():
  verify(row[1:],zz.pop(row[0]));n+=1
 assert not zz
 print(s, len(keys),flush=True)
print('Independent medians verified',len(st),'states including DC,',n,'state/ZIP rows including unassigned buckets')
