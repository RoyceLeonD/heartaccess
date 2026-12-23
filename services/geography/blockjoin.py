from blockfetch import *
import duckdb,shutil
db=duckdb.connect(config={'threads':3,'memory_limit':'1350MB','temp_directory':'block/temp','preserve_insertion_order':False})
cache=root/'zctarel.parquet'
if not cache.exists():
 db.execute("""copy (select GEOID_TABBLOCK_20::bigint as geoid,GEOID_ZCTA5_20::int zcta from read_csv('block/rel.txt',delim='|',header=true,all_varchar=true) where GEOID_TABBLOCK_20 is not null) to 'block/xz.parquet' (format parquet,compression zstd)""")
 print(db.sql("select count(*),count(distinct geoid),count(zcta) from 'block/xz.parquet'").fetchall(),flush=True)
 (root/'xz.parquet').replace(cache)
if len(list(root.glob('??.json'))) != 51: raise RuntimeError('Run blockfetch.py for all states first')
q="""select b.*,a.zcta from read_parquet('block/??.parquet') b left join 'block/zctarel.parquet' a on (b.block_id::bigint=a.geoid)"""
s=pd.DataFrame([json.load(open(i)) for i in sorted(root.glob('??.json'))]);print(s[['blocks','with_housing','housing_units']].sum(),flush=True)
assert s.housing_units.sum()==140498736 and len(s)==51
db.execute(f"""copy ({q}) to 'block/inputs' (format parquet,compression zstd,partition_by(state),overwrite_or_ignore)""")
out=Path('block/lookup');out.mkdir(exist_ok=True)
for r in s.itertuples():
 a=pd.read_parquet(f'block/inputs/state={r.state}/').sort_values('block_id').reset_index(drop=True)
 assert len(a)==r.with_housing and a.units.sum()==r.housing_units and a.block_id.is_unique
 xy=np.fromfile(root/(r.state+'.xy'),dtype='<i4').reshape(-1,2)
 assert np.array_equal(a[['lon_e6','lat_e6']].to_numpy(),xy)
 a.zcta=a.zcta.fillna(0).astype('int32')
 a.to_parquet(out/(r.state+'.parquet'),compression='zstd',index=False)
 print(r.state,len(a),a.zcta.nunique(),a.units[a.zcta==0].sum(),flush=True)
s.to_csv('block/inputs.csv',index=False)
