from pathlib import Path
from html import escape as e
import csv, re, math
root=Path(__file__).resolve().parent/'data'
def read(f):
 with open(root/(f+'.csv')) as rows:return list(csv.DictReader(rows))
areas={r['zcta']:r for r in read('origins')}
pop={r['area']:r for r in read('population')}
cards=read('maps')
def link(txt,url):
 return '<a href="'+e(url)+'" target="_blank" rel="noopener noreferrer">'+e(txt)+'</a>'
def pick(keys,selected,label,hook):
 return f'<label class="ha-pick">{label}<select data-switch="{hook}">'+''.join(f'<option value="{key}"'+(' selected' if key==selected else '')+'>'+e(value)+'</option>' for key,value in keys)+'</select></label>'
places=sorted([(k,r['place']+' · '+k) for k,r in areas.items()], key=lambda x:x[1])
def tabs(key,opts,selected=0):
 return f'<div class="ha-tabs" role="group" aria-label="Choose a measure">'+''.join(f'<button type="button" data-switch="{key}" value="{v}" aria-pressed="{str(i==selected).lower()}">{l}</button>' for i,(v,l) in enumerate(opts))+'</div>'
def pane(key,v,html,show):
 return '<div data-view="'+key+'" data-value="'+v+'"'+('' if show else ' hidden')+'>'+html+'</div>'
def fhead(num,k,label):
 return f'<div class="ha-tag">{num} &nbsp; / &nbsp; {k}</div><h3>{label}</h3>'
from decimal import Decimal, ROUND_HALF_UP
def mm(val):return str(Decimal(str(val)).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP))
def foot(s):return '<div class="ha-caption">'+s+'</div>'
def n(v):return f'{int(v):,}'
def count():
 s='<div class="ha-tag">03 &nbsp; / &nbsp; Monterey &nbsp; · &nbsp; 24465</div><h3>Coverage of travel estimates in Monterey</h3>'+tabs('count',[('units','Housing units'),('people','Residents'),('blocks','Blocks')])
 for k,label in [('units','housing unit'),('people','resident'),('blocks','block with housing')]:
  tot=int(pop['24465'][k]);miss=int(pop['24465']['miss_'+k]);ok=tot-miss
  cols={'units':50,'people':58,'blocks':19}[k];rows=math.ceil(tot/cols)
  svg=f'<svg class="ha-field" viewBox="0 0 {cols*10} {rows*10}" role="img" aria-label="{ok:,} with drive times, {miss:,} without, out of {tot:,}"><defs>'
  for a,c in [('met','#076d66'),('off','#d3957b')]:
   svg+=f'<pattern id="{a+k}" width="10" height="10" patternUnits="userSpaceOnUse"><circle cx="5" cy="5" r="3.5" fill="{c}"/></pattern>'
  svg+='</defs>'
  for a,i,j in [('met',0,ok),('off',ok,tot)]:
   path=''
   while i<j:
    end=min((i//cols+1)*cols,j)
    path+=f'M{i%cols*10} {i//cols*10}h{(end-i)*10}v10H{i%cols*10}Z'
    i=end
   svg+=f'<path d="{path}" fill="url(#{a+k})"/>'
  svg+='</svg>'
  t=f'<div class="ha-key ha-countkey"><div><b>{ok:,}</b> With drive times</div><div><b>{miss:,}</b> Without drive times</div></div>'+svg+f'<div class="ha-mini">Each dot represents one {label}. The dots are grouped by whether the block has a route.</div>'
  s+=pane('count',k,t,k=='units')
 return s+foot(link('Census H2',areas['24465']['census'])+' &nbsp; · &nbsp; '+link('HeartAccess data',areas['24465']['housing_source']))
def search():
 s=fhead('04','Search results','Google Maps listings by search term and location')+pick(places,'23220','Search area','search')
 for z,a in areas.items():
  t=f'<div class="ha-location">Both searches end with <strong>“near {a["place"]}, VA {z}”</strong>.</div><div class="ha-pair">'
  for phrase in ['cardiologist','adult congenital heart disease clinic']:
   items=[r for r in cards if r['zcta']==z and r['phrase']==phrase]
   t+='<div><div class="ha-query">'+link(phrase.capitalize()+' ↗',items[0]['run_query'])+'</div><ol>'
   for row in items:
    t+='<li>'+link(row['result'],row['map_card'])+'<small>'+e(row['street'])+'</small>'+('<em>Reference address</em>' if row['same_street_as_modal_listed']=='1' else '')+'</li>'
   t+='</ol>'+('<div class="ha-mini">Only two cards recorded.</div>' if len(items)==2 else '')+'</div>'
  t+='</div><div class="ha-note"><b>Our comparison address</b><br>'+link(a['modal_listed_site'],a['modal_profile'])+'<br>'+e(a['modal_street'].replace("Floord","Floor").replace("Suit 306","Suite 306"))+', '+e(a['modal_city'])+f'. Fastest for {n(a["modal_listed_units"])} of {n(a["paired_units"])} housing units with routes.</div>'
  s+=pane('search',z,t,z=='23220')
 return s+foot('One desktop session, December 26–27, 2026. We typed the locations from the same device. Select a phrase to rerun it or a result to open its listing. Ranks may change.')
def travel():
 s=fhead('01','Travel time','Median driving time by clinic designation')+'<div class="ha-sub">Median one-way drive in minutes. Choose a starting point, then select a place to see its source row.</div>'+tabs('travel',[('home','Census housing'),('alt','Parcels or grid')])
 for k in ('home','alt'):
  t='<div class="ha-keys"><span>● Listed clinic</span><span>◆ Accredited location</span></div><div class="ha-scale"><div>Area</div><div><i>0</i><i>60</i><i>120</i><i>180</i><i>240</i></div><div>Minutes</div></div>'
  for group in ['Urban','Rural']:
   t+='<div class="ha-group">'+group+'</div>'
   for z,a in sorted(areas.items(),key=lambda x:float(x[1]['median_clinic_minutes'])):
    if a['group']!=group:continue
    b=('grid' if a['grid_records'] else 'parcel') if k=='alt' else 'housing'
    pref='' if k=='home' else b+'_'
    m=float(a[pref+'median_clinic_minutes']);u=float(a[pref+'median_accredited_minutes'])
    l=100*m/240;r=100*u/240
    cnt=n(a['paired_units'])+' / '+n(a['housing_units']) if k=='home' else n(a[b+'_pairs'])+' / '+n(a[b+'_records'])+(' *' if b=='grid' else '')
    t+='<div class="ha-route"><div>'+link(a['place'],a[b+'_source'])+'<small>'+cnt+'</small></div>'+f'<div class="ha-rail" aria-hidden="true"><div style="left:{l:.4f}%;width:{r-l:.4f}%"></div></div><div class="ha-nums"><span>{mm(m)}</span><span>{mm(u)}</span></div></div>'
  t+=foot(('Below each place, housing units with both routes / all housing units. Each dot and diamond represents a separate median.' if k=='home' else 'Below each place, screened parcel records with routes / all screened records. * Independence uses grid cells instead. Small samples can miss substantial parts of an area.'))
  s+=pane('travel',k,t,k=='home')
 return s
def coverage():
 s=fhead('02','Coverage','Missing travel estimates by urban and rural classification')+'<div class="ha-sub">Percentage of residents, housing units or blocks without both drive times.</div>'+tabs('coverage',[('people','Residents'),('units','Housing units'),('blocks','Blocks')])
 for k in ['people','units','blocks']:
  t=''
  for group in ['Rural','Urban']:
   a=pop[group]
   pct=float(a['pct_missing_'+k])
   label={'people':'people','units':'housing units','blocks':'blocks with housing'}[k]
   t+=f'<div class="ha-band"><div><b>{group}</b><strong>{pct:.2f}%</strong></div><div class="ha-track"><div style="width:{pct:.6f}%"></div></div><small>{n(a["miss_"+k])} of {n(a[k])} {label}</small></div>'
  s+=pane('coverage',k,t,k=='people')
 return s+foot('Six rural and four urban ZIP areas. Each bar runs from 0% to 100%. We counted residents in blocks with at least one housing unit. '+link('See the 2020 Census geography','https://data.census.gov/map/860XX00US22201,22314,22650,23220,23510,24236,24263,24348,24465,24484'))
titles={'count':'Monterey • Housing, residents and blocks behind the estimate','search':'Two Google Maps searches in ten Virginia ZIP areas','travel':'One-way drives by destination and starting point','coverage':'Travel estimates missing by urban and rural classification'}
def figures():
 return {k:f'<figure id="va-{k}" class="ha-chart ha-{k}" aria-label="{titles[k]}">'+func()+'</figure>' for k,func in [('count',count),('search',search),('travel',travel),('coverage',coverage)]}
