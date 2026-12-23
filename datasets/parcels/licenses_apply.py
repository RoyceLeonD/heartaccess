from pathlib import Path
from oa_reg import read,rows
import pandas as pd,json,html,re,zipfile
s=Path('nat/summary')
clear={30:'CC0',31:'CC BY 4.0',46:'CC BY-SA (version not shown)',85:'Ottawa County GIS open grant with terms',164:'Washington State Geoportal open reuse grant',216:'CC BY 4.0',247:'ODC PDDL 1.0',275:'CC0'}
review={27:'CC BY-SA 3.0 US (registry)',118:'Oregon Metro RLIS agreement',129:'CC BY-NC-SA (noncommercial)',206:'No sale or reproduction for sale',161:'CC BY 4.0 per OpenAddresses'}
def main():
 catalog=read();sources=pd.read_csv(s/'sources.csv',keep_default_na=False,dtype=str);rights=pd.read_csv(s/'credits.csv',keep_default_na=False,dtype=str)
 lut={r.layer_url.lower().rstrip('/'):r.source_id for r in sources.itertuples()}
 for item in catalog:
  item['matched_source_id']=lut.get(item['data_url'].lower().rstrip('/'),'')
 pd.DataFrame(catalog).to_csv(s/'openaddresses_parcel_catalog.csv',index=False,encoding='utf-8-sig')
 with zipfile.ZipFile('nat/oa/sources.zip') as z:(s/'OpenAddresses-LICENSE.txt').write_bytes(z.read('openaddresses-master/sources/LICENSE'))
 for r in sources.itertuples():
  i=int(r.source_id);p=Path(f'nat/oa/{i:03}.license')
  x=json.load(open(p)) if p.is_file() else {}
  item=json.load(open(f'nat/meta/{i}.item')) if i>=320 else {}
  label=clear.get(i,review.get(i,''))
  if "oa" in item and catalog[item["oa"]]["license_label"]:label=catalog[item['oa']]['license_label']+' per OpenAddresses'
  m=rights['source_id']==str(i)
  if x.get('text') and i<200:
   text=' '.join(html.unescape(re.sub('<[^>]*>',' ',x['text'])).split())
   rights.loc[m,'terms_or_reference']=rights.loc[m,'terms_or_reference']+' | '+text
  if i==85:rights.loc[m,'attribution']='Data provided by Ottawa County, Michigan (Geospatial Insights & Solutions). Retrieved December 19, 2026. Filtered, geocoded and combined with routing estimates. '+str(x.get('credit') or '')
  if i==31:rights.loc[m,'attribution']='Data retrieved from Open Data DC catalog (https://opendata.dc.gov). District of Columbia. Common Ownership Lots, filtered and combined with modeled trips. CC BY 4.0.'
  rights.loc[m,'terms_url']=x.get('link') or r.item_url
  for df in (sources,rights):
   ix=df['source_id']==str(i);df.loc[ix,'publisher_open_grant_flag']='yes' if i in clear else 'not screened in'
   df.loc[ix,'license_note']=label or 'Review original terms before reuse'
 for name,data in [('sources',sources),('credits',rights)]:data.to_csv(s/(name+'.csv'),index=False,encoding='utf-8-sig')
 print('OA sources',len(catalog),'direct matches',sum(bool(v['matched_source_id']) for v in catalog))
 print('flagged',sum(int(r.records) for r in sources.itertuples() if int(r.source_id) in clear))
if __name__=='__main__':main()
