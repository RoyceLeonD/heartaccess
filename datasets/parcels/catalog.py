"""Create the project-specific source register, exact selection expressions, and routing checks."""
import re,os,csv,json,html,hashlib
from datetime import datetime,timezone
import pandas as pd
from pathlib import Path
from rules import rules,rows,spec,secondary,state
from pull import cache,setup
from building import sets
out=Path('nat/out');summ=Path('nat/summary');summ.mkdir(exist_ok=True)
def plaintext(s):
 return ' '.join(html.unescape(re.sub('<[^>]*>',' ',s or '')).split())
def dump(fname,data):
 assert data
 with (summ/fname).open('w',encoding='utf-8-sig',newline='') as target:
  w=csv.DictWriter(target,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def filehash(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
outcomes=[];checks=[];selection=[];rights=[]
def info(i,d):
 r=rows[i];pk=Path('nat/meta/%03d'%i)
 layer=json.loads(pk.with_suffix('.json').read_text()) if pk.with_suffix('.json').exists() else {}
 item=json.loads(pk.with_suffix('.item').read_text()) if pk.with_suffix('.item').exists() else {}
 title=plaintext(r.get('name') or item.get('title') or layer.get('name'))
 if i==256:title='Martinsburg area • Berkeley County tax parcels (2019 layer)'
 if i==251:title='Kansas City, MO • '+title
 if i==216:title='Sioux Falls, SD • '+title
 online='https://www.arcgis.com/home/item.html?id='+item['id'] if item.get('id') else r['url']
 pub=r.get('publisher') or item.get('owner','')
 terms=plaintext(r.get('terms') or item.get('licenseInfo')) or 'Consult publisher. No general permission for redistribution inferred.'
 credit=plaintext(layer.get('copyrightText')) or plaintext(item.get('accessInformation')) or pub
 if i==27:credit='County of Sonoma | CC BY-SA 3.0 US | https://creativecommons.org/licenses/by-sa/3.0/us/'
 if i==118:credit='Oregon Metro RLIS | https://rlisdiscovery.oregonmetro.gov/pages/open-database-license'
 if i==272:credit='Indiana GIS Data Harvest Program. '+terms
 if i==240:
  extra=json.load(open('nat/meta/277.item'));credit+=' | Honolulu assessment table '+extra['url']
 if i in secondary:credit+=' | © OpenStreetMap contributors, ODbL 1.0'
 rights.append(dict(source_id=i,attribution=credit,terms_or_reference=terms,source=online))
 if i==31:
  mode='DC representative point';mapping='feature_id, parcel_id, usecode'
 elif i in secondary:
  mode='building point inside parcel';mapping='p0='+sets[i][1]+', p1='+sets[i][2]+', p2=OSM building tag'
 else:
  setup(i);names,mode=cache[i]
  mapping=', '.join('p'+str(k)+'='+s for k,s in enumerate(names[1:]))
  mode={'xy':'published coordinate fields','point':'published parcel point','centroid':'service centroid','polygon':'interior point from polygon'}[mode]
  if i==240:mapping+=' | p0 replaced by joined TMK, taxratecode from positive building value file'
 sel=Path('nat/meta/%d.selected'%i)
 where=json.loads(sel.read_text())['where'] if sel.exists() else ''
 rule,show,kind=rules[i]
 if i>=400:
  specrow=json.load(open(f'nat/queue/{i}.json'))
  where=(where+' | ' if where else '')+'Retain origins assigned to county FIPS '+specrow['fips']+' after geographic validation.'
  if i==792 and specrow.get('account_rows'):
   where+=f" Match all {specrow['account_rows']} joined rows to the service ID list, then take a single record for each of {specrow['expected']} distinct TaxParcels.OBJECTID values. Exclude unmatched or ambiguous parcel references."
 selection.append(dict(source_id=i,state=d['state'],evidence=kind,fields=mapping,query_filter=where,eligible_sql=rule,display_sql=show))
 fields=['expected_features','fetched_features','expected_pages','fetched_pages','before_dedup','records','clinic_routes','accredited_routes','clinic_only','no_road','unlocated','no_path','nearest_county','no_local_id']
 name='%s-%03d.parquet'%(d['state'],i)
 f=Path('nat/zout')/name
 itemdate=datetime.fromtimestamp(item['modified']/1000,tz=timezone.utc).date().isoformat() if item.get('modified') else ''
 vintages={237:'2017 statewide layer except Linn',256:'2019 layer',270:'2026 Florida DOR',272:'2024 state compilation',290:'2026 Fairfax County',303:'Layer dated 2026-01-14'}
 vint=r.get('vintage') or vintages.get(i,'See source. Item modification date may differ from assessment year.')
 loc=r.get('county') or r.get('coverage') or plaintext(item.get('snippet'))[:250]
 if i==200:loc='Minnesota counties that opted into the open parcel compilation'
 if i==237:loc='Iowa except Linn County (source 206)'
 if i==240:loc='City and County of Honolulu, Oahu. Class 1 TMKs with positive building value.'
 if i==31:loc='District of Columbia'
 if i==205:loc='New York City only'
 if i==112:loc='Outside New York City'
 if i in secondary and i>=400:loc='OSM residential building inside a parcel in '+specrow['area']+' only.'
 if i in secondary and i<400:loc='Only parcels passing the OSM building screen in eligible localities. See selection.csv.'
 result=dict(source_id=i,state=d['state'],file=name,source_name=title,location_or_description=loc,**{k:d[k] for k in fields},evidence=kind,origin=mode,publisher_or_account=pub,version_notes=vint,item_modified_utc=itemdate,layer_url=r['url'],item_url=online)
 outcomes.append(result)
 checks.append(dict(source_id=i,state=d['state'],filename=name,bytes=f.stat().st_size,sha256=filehash(f),**{k:d[k] for k in fields},clinic_geometry_flags=d['bad_lower_bound'][0],accredited_geometry_flags=d['bad_lower_bound'][1],time_order_flags=d['non_monotone']))
def build(strict=True):
 available={int(p.stem):json.loads(p.read_text()) for p in out.glob('*.json')}
 if strict:assert set(available)==set(rules),('pending or extra',set(available)^set(rules))
 for i in sorted(available,key=lambda k:(state(k),k)):
  d=available[i]
  assert d['records']==d['unlocated']+d['no_road']+d['no_path']+d['clinic_routes']
  assert d['clinic_routes']==d['accredited_routes']+d['clinic_only']
  assert d['kind']==rules[i][2] and d['state']==state(i)
  info(i,d)
 dump('sources.csv',outcomes);dump('selection.csv',selection);dump('validation.csv',checks);dump('credits.csv',rights)
 road=[]
 for path in sorted(Path('nat/pbf').glob('*.file')):
  slug,url,n,md5=path.read_text().strip().split(',')
  road.append(dict(region=slug,url=url,size_bytes=int(n),md5=md5))
 assert len(road)==51
 dump('road_extracts.csv',road)
 print(len(available),'sources,',len(set(d['state'] for d in outcomes)),'states/DC,',sum(d['records'] for d in outcomes),'included rows')
 print('Feature count differences',[(d['source_id'],d['expected_features'],d['fetched_features']) for d in outcomes if d['expected_features']!=d['fetched_features']])
if __name__=='__main__':
 import sys
 build('--preview' not in sys.argv)
