import zipfile
from pathlib import Path
if not Path('nat/tmp/zcta/tl_2025_us_zcta520.shp').exists():
 with zipfile.ZipFile('nat/raw/tl_2025_us_zcta520.zip') as z: z.extractall('nat/tmp/zcta')
from pathlib import Path
import subprocess,sys,os,concurrent.futures as cf
states=sorted(set(f.name[:2] for f in Path('nat/out').glob('*.parquet')))
batches=[([],0) for i in range(4)]
for st in sorted(states,key=lambda k:-sum(f.stat().st_size for f in Path('nat/out').glob(k+'-*.parquet'))):
 size=sum(f.stat().st_size for f in Path('nat/out').glob(st+'-*.parquet'))
 keys,v=batches.pop(0);batches.append((keys+[st],v+size));batches.sort(key=lambda v:v[1])
def go(q):subprocess.run([sys.executable,'nat/src/zcta.py']+q[0],check=True,env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'))
with cf.ThreadPoolExecutor(4) as tx:list(tx.map(go,batches))
