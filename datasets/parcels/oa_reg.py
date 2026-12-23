from pathlib import Path
import zipfile,collections,json,os,re,csv
import requests,concurrent.futures as cf
from rules import rules,rows
def read():
 z=zipfile.ZipFile('nat/oa/sources.zip')
 commit=z.comment.decode().strip()
 files=[n for n in z.namelist() if '/sources/us/' in n and n.endswith('.json')]
 data=[]
 for path in files:
  d=json.loads(z.read(path));loc=d.get("coverage",{});us=loc.get('US Census') or {}
  for layer in d.get('layers',{}).get('parcels',[]):
   f=path.split('/',1)[1];lic=layer.get('license');l=lic if isinstance(lic,dict) else {}
   link=layer['data'];url=link if isinstance(link,str) else json.dumps(link)
   data.append(dict(state=f.split('/')[2].upper(),scope=layer.get('name'),area=us.get('name',loc.get('county') or loc.get('city') or Path(f).stem),census_geoid=us.get('geoid',''),file=f,protocol=layer.get('protocol'),publisher_url=layer.get('website',''),data_url=url,parcel_id_rule=layer.get('conform',{}).get('pid',''),license_label=l.get('text','') or (lic if isinstance(lic,str) else ''),license_url=l.get('url',''),license_metadata=json.dumps(lic,ensure_ascii=False) if lic else '',source_definition='https://github.com/openaddresses/openaddresses/blob/'+commit+'/'+f))
 manual=Path('nat/oa/manual.json')
 if manual.exists():
  for item in json.loads(manual.read_text()):
   item.setdefault('source_definition',item.get('publisher_url',''))
   item.setdefault('license_label','');item.setdefault('license_url','');item.setdefault('license_metadata','')
   data.append(item)
 return data
def test(x):
 u=x['data_url'].rstrip('/')
 if x['protocol']!='ESRI' or not u.startswith('https://'):return
 try:
  t=requests.get(u,params={'f':'json'},timeout=22);t.raise_for_status();d=t.json()
  if 'fields' in d:
   Path('nat/oa/'+x['state']+'.json').write_text(json.dumps(d))
   print(x['state'],d.get('maxRecordCount'),d.get('standardMaxRecordCountNoGeometry'),str([t['name'] for t in d['fields'] if re.search('class|land|use|resid|code|bldg|homest|build|area|dwell|impr|exemp',t['name'],re.I)])[:169],flush=True)
  else: print(x['state'],str(d.get('error'))[:80],flush=True)
 except Exception as e:print(x['state'],str(e)[:86],flush=True)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(5) as pool:list(pool.map(test,[v for v in read() if v['file'].endswith('statewide.json') and v['state'] in ('TX','OR','UT','AZ','ID','VA','WV','IN')]))
