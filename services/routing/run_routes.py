from pathlib import Path
import os,subprocess,json,collections,sys,time
assert Path('nat/tmp/routed').exists()
group=collections.defaultdict(list)
for marker in Path('nat/clean').glob('*.json'):
 meta=json.loads(marker.read_text());i=meta['source_id']
 if len(sys.argv)>1 and str(i) not in sys.argv[1:]:continue
 f=marker.with_suffix('.xy');dest=marker.with_suffix('.xy.routes')
 if dest.exists() and dest.stat().st_size==meta['records']*24 and dest.stat().st_mtime>Path('nat/tmp/routed').stat().st_mtime:continue
 group[meta['slug']].append(str(f))
for state in sorted(group,key=lambda s:Path(f'nat/road/{s}.road.zst').stat().st_size):
 started=time.time()
 subprocess.run(['nat/tmp/assign',state]+group[state],check=True,env=dict(os.environ,OMP_NUM_THREADS='5'))
 print(state,'elapsed',round(time.time()-started),flush=True)
