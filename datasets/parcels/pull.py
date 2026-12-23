from probe import rows
import sys,concurrent.futures as cf, requests, time,json,os,threading,random
from pathlib import Path
import pyarrow as pa,pyarrow.parquet as pq
spec={
30:'Parcel_ID Town_Name State_Use State_Use_Description Living_Area',33:'PARCEL_ID CO_NO DOR_UC NO_RES_UNT',64:'state_parcel_id county_fips dlgf_prop_class_code',77:'LOC_ID CITY USE_CODE USE_DESC BLDG_VAL',105:'PAMS_PIN COUNTY PROP_CLASS',112:'SWIS_SBL_ID COUNTY_NAME PROP_CLASS',163:'SPAN TNAME CAT RESCODE',164:'PARCEL_ID_NR COUNTY_NM LANDUSE_CD VALUE_BLDG',165:'STATEID CONAME PROPCLASS IMPVALUE',
29:'parcel_id countyName landUseDsc landUseCde',103:'State_PID County_ID Property_Parcel_Type Improvements_Value Classification_Code',56:'PARCEL_ID FP_ID HOME_EXMPT',
27:'APN UseCodeType UseCodeDescription ImprovedValue',9:'PARCELID USEDSCRP BLDGAREA',45:'PARCELID USEDSCRP BLDGAREA',58:'PIN REA017_PROP_CLASS REA017_FCV_LAND',80:'PARCELNUM PROPCLASS',85:'PARCEL PropertyClass',125:'PIN CLASS VALUBLDG',133:'PARCEL CLASS LIV_UNITS LAND_USE',135:'brt_id bldg_desc',144:'ParcelID LandUseDesc ImprovedStatus',150:'PROP_ID propCategoryCode',115:'ParcelID LandUseCode ImprovedStatus',111:'APN LAND_USE',46:'ParcelID ClassCode LivUnits',132:'PIN LANDUSECD',61:'PIN PropertyClass',117:'ParcelNo UseCode PropertyGroup PropertyType YearBuilt',118:'TLID COUNTY STATECLASS LANDUSE BLDGVAL',74:'ASSESSMENT_ID PRIMARY_USE BLD_TYPE LAND_USE_DESC',
}
if Path('nat/src/more.json').exists():spec.update({int(k):v for k,v in json.load(open('nat/src/more.json')).items()})
for _queue in Path("nat/queue").glob("*.json"):spec[int(_queue.stem)]=json.loads(_queue.read_text())["fields"]
cache={}
def setup(i):
 d=json.load(open('nat/meta/%03d.json'%i)); names={f['name'].lower():f['name'] for f in d['fields']};oid=next(f['name'] for f in d['fields'] if f['type']=='esriFieldTypeOID')
 fields=[oid]+[names[k.lower()] for k in spec[i].split()];a,b=json.load(open('nat/meta/%03d.sample'%i))
 b={k.lower():v for k,v in b['features'][0]['attributes'].items()};start=int(b["omin"]);end=int(b["omax"])
 step=d.get('standardMaxRecordCountNoGeometry') or d['maxRecordCount']
 mode='centroid'
 if d['geometryType']=='esriGeometryPoint' or not a['features'][0].get('centroid'):
  if d['geometryType']=='esriGeometryPoint':mode='point';step=d.get('standardMaxRecordCount',d['maxRecordCount'])
  elif i==14:mode='xy';fields+=['CENTER_LON','CENTER_LAT']
  elif i in [6,7,120]:mode='xy';fields+= [names['longitude'],names['latitude']]
  else:mode="polygon";step=min(5000,d["maxRecordCount"])
 cache[i]=(fields,mode)
 out=Path('nat/raw')/str(i);out.mkdir(exist_ok=True)
 if Path(f"nat/meta/{i}.ranges").exists():return [(i,n,m,out/f"{n:010}.parquet") for n,m in json.load(open(f"nat/meta/{i}.ranges"))]
 return [(i,n,min(end,n+step-1),out/f'{n:010}.parquet') for n in range(start,end+1,step)]
def fetch(i,lo,hi,fields,mode):
 p={'f':'json','where':f'{fields[0]} BETWEEN {lo} AND {hi}','outFields':','.join(fields),'returnGeometry':'false','outSR':4326,'geometryPrecision':6}
 if i in (6,14) and Path(f'nat/meta/{i}.selected').exists():p['where']+=' AND '+json.load(open(f'nat/meta/{i}.selected'))['where']
 if mode=='centroid':p.update(returnCentroid='true',resultType='standard')
 elif mode=='xy':p.update(resultType='standard')
 elif mode=='point':p.update(returnGeometry='true',resultType='standard')
 else:p.update(returnGeometry='true',f='geojson')
 resp=requests.get(rows[i]['url']+'/query',params=p,timeout=(18,132))
 resp.raise_for_status();d=resp.json()
 if 'features' not in d:raise ValueError(str(d)[:130])
 fs=d['features']
 if d.get('exceededTransferLimit') and len(fs)<hi-lo+1:
  mid=lo+(hi-lo)//2
  return pa.concat_tables([fetch(i,a,b,fields,mode) for a,b in [(lo,mid),(mid+1,hi)]])
 def strval(v):
  return str(v).strip() if v!=None else ''
 if mode=='polygon':
  import shapely
  pts=shapely.point_on_surface(shapely.from_geojson([json.dumps(f.get('geometry')) if f.get('geometry') else None for f in fs],on_invalid='ignore'))
  pts[shapely.is_empty(pts)]=None; x,y=shapely.get_x(pts),shapely.get_y(pts); attrs=[f['properties'] for f in fs]
 else:
  attrs=[f['attributes'] for f in fs]
  if mode=='xy':x=[float(a[fields[-2]] or 'nan') for a in attrs];y=[float(a[fields[-1]] or 'nan') for a in attrs]
  else:
   coords=[f.get('centroid' if mode=='centroid' else 'geometry') or {} for f in fs]
   x=[float(c.get('x') or 'nan') for c in coords];y=[float(c.get('y') or 'nan') for c in coords]
 output={'oid':pa.array([a[fields[0]] for a in attrs],pa.int64())}
 for j,field in enumerate(fields[1:]):output['p'+str(j)]=pa.array([strval(a.get(field)) for a in attrs],pa.string())
 output.update(lon=pa.array(x,pa.float64()),lat=pa.array(y,pa.float64()))
 return pa.table(output)
def job(args):
 i,lo,hi,out=args;fields,mode=cache[i]
 if out.exists():return
 start=time.time()
 for attempt in range(3):
  try:
   table=fetch(i,lo,hi,fields,mode);tmp=out.with_suffix('.tmp')
   pq.write_table(table,tmp,compression='zstd',compression_level=2);tmp.replace(out)
   print(i,lo,len(table),table['lon'].null_count,round(time.time()-start),flush=True);return
  except Exception as e:print('fail',i,lo,attempt,str(e)[:135],flush=True);time.sleep(2**attempt)
if __name__=='__main__':
 pairs=[]
 for i in map(int,sys.argv[1:]):
  try:
   items=setup(i)
   for j,item in enumerate(items):pairs.append((j,item))
  except Exception as e:print("SKIP",i,str(e),flush=True)
 print('pages',len(pairs),flush=True)
 # Interleave downloads across independent services.
 limits={i:threading.Semaphore(int(os.environ.get('PER','3'))) for i in cache}
 def task(item):
  with limits[item[0]]:job(item)
 with cf.ThreadPoolExecutor(int(os.environ.get('SLOTS','13'))) as exe:list(exe.map(task,[v for j,v in sorted(pairs,key=lambda x:x[0])]))
