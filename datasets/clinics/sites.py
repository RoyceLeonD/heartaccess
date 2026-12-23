import geopandas as gp,pandas as pd
from pathlib import Path
geo=gp.read_file('nat/raw/counties.zip')
slug=dict(zip(geo.STUSPS,geo.STATE_NAME.str.lower().str.replace(' ','-')))
states=sorted(s for s in slug.values() if Path('nat/road/'+s+'.road.zst').exists())
Path('nat/states.txt').write_text('\n'.join(states)+'\n')
c=pd.read_csv('upload/ACHA-clinics.csv');c=c[c.analysis_eligible]
with open('nat/sites.tsv','w') as o:
 for r in c.itertuples():
  print(slug[r.state],r.clinic_id,int(r.accredited_site),round(r.lon*1e6),round(r.lat*1e6),file=o)
print(len(states),'states;',len(c),'sites;',c.accredited_site.sum(),'accredited')
