"""Compact vector assets for the access atlas. Use pre-generalized boundary files for display only."""
import json,math,gzip,sys,os,time,csv,zipfile
from pathlib import Path
import shapely as sh,numpy as np,geopandas as gp,pandas as pd
from collections import defaultdict
dest=Path(sys.argv[1]) if len(sys.argv)>1 else Path('build/site')
where=dest/'shapes';where.mkdir(parents=True,exist_ok=True)
def blob(p,obj):
 p.write_bytes(gzip.compress(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode(),6,mtime=0))
def rings(g):
 if g.is_empty:return []
 if g.geom_type=='GeometryCollection':return [r for p in g.geoms for r in rings(p)]
 if g.geom_type not in ('Polygon','MultiPolygon'):return []
 return [np.asarray(r.coords)[:-1] for p in sh.get_parts(g) for r in [p.exterior,*p.interiors] if len(r.coords)>3]
def fmt(n):
 return str(int(n)) if n==int(n) else str(n)
def draw(g,project,tiny=False):
 paths=[]
 for ring in rings(g):
  px=project(ring)
  if len(px)<3:continue
  pts=np.round(px*10).astype('int32')
  if len(paths)>0 and np.ptp(pts[:,0])<3 and np.ptp(pts[:,1])<3:continue
  paths.append('M'+' '.join(str(x)+','+str(y) for x,y in pts.tolist())+'Z')
 return ''.join(paths)
b=json.loads(Path('nat/tmp/map.json').read_text())['b']
s=gp.read_file('data/acha/states.zip').to_crs(4326);s=s[s.STATEFP.astype(int)<=56].set_index('STUSPS')
smap=dict(zip(s.STATEFP,s.index));codes=defaultdict(lambda:defaultdict(list))
with open('data/acha/zrel.txt',encoding='utf-8-sig') as f:
 for row in csv.DictReader(f,delimiter='|'):
  fp=row['GEOID_COUNTY_20'];k=row['GEOID_ZCTA5_20']
  if not k or fp[:2] not in smap:continue
  st=smap[fp[:2]];codes[st][k].append((int(row['AREALAND_PART'] or 0),row['NAMELSAD_COUNTY_20'].split(',')[0]))
z=gp.read_file('nat/raw/cb_2020_us_zcta520_500k.zip').to_crs(4326).set_index('ZCTA5CE20')
if (Path('nat/summary/zip_areas.csv').is_file()):
 for r in pd.read_csv('nat/summary/zip_areas.csv',dtype=str,keep_default_na=False).itertuples():
  if r.cohort=='all' and r.zcta and r.zcta not in codes[r.state] and r.zcta in z.index:codes[r.state][r.zcta]=[]
names=defaultdict(list)
for x in csv.reader((v.decode('utf8') for v in zipfile.ZipFile('nat/raw/towns.zip').open('US.txt')),delimiter='\t'):
 if len(x)>=5 and x[2] not in names[x[1]]:names[x[1]].append(x[2])
search=[];geo={}
for st in sorted(s.index):
 g=s.loc[st].geometry
 if st=='HI':g=g.intersection(sh.box(-161,18.5,-154,23.5))
 def wrap(x):
  if st=='AK':x=np.copy(x);x[x[:,0]>0,0]-=360
  return x
 g=sh.transform(g,wrap)
 x,y,u,v=g.bounds
 mean=(v+y)/2;scx=math.cos(math.radians(mean));ky=min(924/((u-x)*scx),538/(v-y));kx=scx*ky
 tx=500-(x+u)/2*kx;ty=302+(v+y)/2*ky
 def project(xy):
  ar=wrap(xy)
  return ar*np.array([kx,-ky])+np.array([tx,ty])
 geo[st]=[s.loc[st].NAME,[kx,ky,tx,ty],draw(g.simplify(.32/ky),project),[x,y,u,v]]
 keys=[k for k in sorted(codes[st]) if k in z.index]
 gs=z.loc[keys].geometry.to_numpy()
 # Keep neighboring shapes aligned for smooth zooming along shared borders.
 try:sim=sh.coverage_simplify(gs,min(.004,.33/ky))
 except Exception:sim=sh.simplify(gs,min(.003,.165/ky))
 shapes={}
 for k,poly in zip(keys,sim):
  q=poly.representative_point()
  if q.is_empty:continue
  county=max(codes[st][k],default=(0,''))[1];label=names[k][0] if names[k] else county
  xy=project(np.array([[q.x,q.y]]))[0]
  if not (-25<xy[0]<1025 and -25<xy[1]<640) and st=='HI':continue
  shapes[k]=[draw(poly,project),round(xy[0],2),round(xy[1],2)]
  search.append([k,st,label,county,round(q.y,5),round(q.x,5)])
 blob(where/(st+'.bin'),shapes)
 print(st,len(keys),len(shapes),flush=True)
blob(where/'places.bin',search);blob(where/'states.bin',geo)
blob(where/'us.bin',b)
print(len(search),'entries',flush=True)
