import {mountJourney,gridCautions} from './journey.js'
import {addHelp,help,setupTours,showTrace} from './guide.js'
const options=new URLSearchParams(location.search)
const housing=options.get('basis')==='housing'
const unit=housing?'housing units':'parcels'
const endpoint=housing?'./data/housing/':'./data/'
function selectBasis(toHousing){
 if(toHousing===housing)return
 const u=new URL(location.href)
 u.searchParams.set('basis',toHousing?'housing':'parcels')
 u.searchParams.set('destination',active)
 u.searchParams.set('metric',$('metric').value)
 location.assign(u.href)
}
const $=id=>document.getElementById(id)
const clean=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;')
const fmt=x=>x==null?'—':Number(x).toLocaleString('en-US',{maximumFractionDigits:1})
const display=(v,unit='')=>v==null?'—':fmt(v)+unit
const asID=(st,zip)=>st+'-'+zip
const clamp=(x,m,M)=>Math.min(M,Math.max(m,x))
const content=(id,html)=>{$(id).innerHTML=html}
function message(msg=''){$('status').hidden=!msg;$('status').textContent=msg}
async function get(url,binary=false){
 const response=await fetch(url,{cache:'no-cache'})
 if(!response.ok)throw Error(url)
 if(!binary)return response.json()
 return new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).json()
}
const bin=k=>get('./shapes/'+k+'.bin',true)
const parts=['#d0f1dd','#67ccaf','#149b93','#206981','#35295b'].map(x=>x.substring(1).match(/../g).map(p=>parseInt(p,16)))
let meta,us,states,polys,borders,labels,clinics,places=[],gaz={},ST='US',Z='',source=[],layer={},data={},zipIndex={},active='accredited',sort='records',desc=true,page=0,tbl=[],run=0,zoom=1,ux=500,uy=303,pin=null,shapeMap={},focusList=[],focusIdx=-1,filter='',siteCache={},placesReady
let streetRecord='',countyStats={}
let gapIndex={},gridRows={},showGaps=!housing&&options.get('gaps')!=='off'
const isGrid=r=>r?.cohort==='zip_grid_1km'
const count=r=>isGrid(r)?r.sample_cells:r?.records||0
const units=r=>isGrid(r)?'sampled cells':unit
const current=()=>Z?data[Z]:ST==='US'?us:states[ST]
const keys={missing:['Without an estimated route','%',100],minutes:['Median drive time',' min',120],miles:['Median driving distance',' mi',100],pct:['Drives over one hour','%',100],extra:['Median additional time',' min',60]}
function measure(){
 const m=$('metric').value,[caption,unit,cap]=keys[m]
 const key={missing:active+'_missing_pct',minutes:'median_'+active+'_minutes',miles:'median_'+active+'_miles',pct:active+'_pct_over_60',extra:'median_extra_minutes'}[m]
 return {caption,unit,cap,key,m}
}
function fill(row){
 if(!count(row))return '#e1e7eb'
 let {key,cap}=measure(),n=row[key];if(n==null)return 'url(#unrouted)'
 let t=clamp(n/cap,0,1)*4,k=Math.min(3,Math.floor(t)),a=t-k
 return 'rgb('+parts[k].map((v,j)=>Math.round(v*(1-a)+parts[k+1][j]*a)).join(',')+')'
}
function mode(){
 const m=measure()
 $('any').setAttribute('aria-pressed',active==='clinic');$('acc').setAttribute('aria-pressed',active==='accredited')
 $('any').disabled=$('acc').disabled=m.m==='extra'
 $('legendName').textContent=m.caption+({minutes:' (minutes)',miles:' (miles)',extra:' (minutes)',pct:' (%)',missing:' (%)'}[m.m])
 content('ticks',[0,.25,.5,.75,1].map(f=>'<span>'+fmt(f*m.cap)+(f===1&&m.m!=='pct'&&m.m!=='missing'?'+':'')+'</span>').join(''))
 for(let [key,v] of Object.entries(shapeMap)){
  v.setAttribute('fill',fill(data[key]))
  let text=$('l'+key)
  if(text){const light=data[key]?.[m.key]!=null&&data[key][m.key]>m.cap*.54
   text.setAttribute('fill',light?'white':'#163746');text.setAttribute('stroke',light?'#18364a40':'#fff4')}
 }
 const dotted=ST!=='US'&&showGaps?Object.keys(gridRows).filter(z=>shapeMap[z]&&data[z]?.[m.key]!=null):[]
 $('gridKey').hidden=!dotted.length
 content('patterned',dotted.length?'<path fill="url(#dots)" transform="scale(.1)" d="'+dotted.map(z=>layer[z][0]).join(' ')+'"/>':'')
 const more=meta.estimates?.by_state?.[ST]?.with_drive
 $('hint').textContent=(ST==='US'?'Select a state to see its ZIP areas. '+(showGaps?'State results use parcels only.':''):dotted.length?'Dots mark ZIP estimates. '+fmt(more)+' ZIP areas have an estimated drive to an ACHA site. ':'Select a ZIP area to compare drives. ')+(m.m==='missing'?'Darker colors mean more missing routes.':ST!=='US'?'Zoom in to see ZIP labels.':'')+($('showclinics').checked&&ST!=='US'?' Orange marks other ACHA sites. Pink marks accredited centers.':'')
 renderTable()
}
let paint=0
function scheduleLabels(){
 cancelAnimationFrame(paint)
 if(ST==='US')return
 paint=requestAnimationFrame(()=>{
  if(ST==='US')return
  let list=[],boxes=[],t='',mag=zoom,small=window.innerWidth<620
  if(mag<1.25&&!Z){content('labels','');return}
  const dim=small?25:15
  for(let k in layer){
   let [_,x,y]=layer[k],u=(x-ux)*mag,v=(y-uy)*mag
   if(Math.abs(u)>455||Math.abs(v)>270)continue
   list.push([k,x,y,u,v,k===Z?1e15:count(data[k])])
  }
  list.sort((a,b)=>b[5]-a[5])
  let width=small?121:76,height=small?67:43
  for(let [k,x,y,u,v,score] of list){
   if(boxes.length>42||!shapeMap[k])break
   if(boxes.some(([a,b])=>Math.abs(u-a)<width&&Math.abs(v-b)<height))continue
   let el=shapeMap[k].getBBox()
   if(k!==Z&&(el.width*mag/10<width*.55||el.height*mag/10<height*.5))continue
   let name=gaz[asID(ST,k)]?.[2]||''
   if(pin&&Math.hypot(x-pin[0],y-pin[1])*mag<35)y-=33/mag
   boxes.push([u,v])
   t+='<g transform="translate('+x+' '+y+') scale('+(1/mag)+')" pointer-events="none"><text style="font-size:'+dim+'px;stroke:white;stroke-width:3px;stroke-linejoin:round;fill:#173446">'+k+'</text>'
   if(k===Z&&name&&name.length<24)t+='<text y="'+(dim+3)+'" style="font-size:'+(dim-1)+'px;stroke:white;stroke-width:3px;stroke-linejoin:round;fill:#173446">'+clean(name)+'</text>'
   t+='</g>'
  }
  content('labels',t)
 })
}

function setView(x,y,k){
 zoom=clamp(k,1,120);ux=clamp(x,500/zoom,1000-500/zoom);uy=clamp(y,303/zoom,606-303/zoom)
 $('map').setAttribute('viewBox',[ux-500/zoom,uy-303/zoom,1000/zoom,606/zoom].join(' '))
 $('dots').setAttribute('patternTransform','scale('+((1000/Math.max(300,$('map').getBoundingClientRect().width))/zoom)+')')
 $('map').style.touchAction=zoom===1?'pan-y':'none';$('zoomout').disabled=$('fit').disabled=zoom<=1
 $('zoomin').disabled=zoom>=120
 $('labels').style.display=ST==='US'&&zoom>2.8?'none':'';scheduleLabels()
 for(let el of $('sites').children)el.setAttribute('r',(el.dataset.ac==='1'?6:4.5)/zoom)
 if(pin)content('marker','<circle cx="'+pin[0]+'" cy="'+pin[1]+'" r="'+8/zoom+'" stroke="white" stroke-width="'+2/zoom+'" fill="#cd5d25" pointer-events="none"/>')
 else content('marker','')
}
const redraw=()=>setView(500,303,1)
function project(st,lat,lon){
 let [kx,ky,tx,ty]=borders[st][1]
 if(st==='AK'&&lon>0)lon-=360
 return [lon*kx+tx,ty-lat*ky]
}
function pins(){
 let show=$('showclinics').checked&&ST!=='US'
 content('sites',show?Object.values(clinics).map(c=>{
 let [x,y]=project(ST,c.lat,c.lon);if(c.state!==ST||x<0||x>1000||y<0||y>606)return ''
 return '<circle data-cl="'+c.clinic_id+'" data-ac="'+(+c.accredited_site)+'" class="'+(c.accredited_site?'ac':'')+'" cx="'+x+'" cy="'+y+'" r="'+(c.accredited_site?6:4.5)/zoom+'"/>'
 }).join(''):'')
}
function drawMap(){
 const sub=ST!=='US',path=sub?borders[ST][2]:''
 $('map').classList.toggle('zip',sub)
 for(let v of ['outline','clip']){$(v).setAttribute('d',path);$(v).setAttribute('transform','scale(0.1)')}
 if(sub)$('regions').setAttribute('clip-path','url(#border)');else $('regions').removeAttribute('clip-path')
 let all=sub?layer:polys;const markup=[]
 for(let [k,r] of Object.entries(all)){
  let name=sub?k:states[k].state_name
  markup.push('<path '+(sub?'transform="scale(.1)"':'tabindex="0" role="button" aria-label="'+clean(name)+'"')+' data-id="'+k+'" d="'+(sub?r[0]:r[1])+'" fill="'+fill(data[k])+'"/>')
 }
 content('regions',markup.join(''));shapeMap=Object.fromEntries(Array.from($('regions').children).map(o=>[o.dataset.id,o]))
 const call={VT:[849,91],NH:[873,69],MA:[958,137],RI:[956,169],CT:[945,199],NJ:[919,227],DE:[908,255],MD:[891,285],DC:[877,316]}
 let txt=''
 if(!sub)for(let [st,[x,y]] of Object.entries(labels)){
  if(call[st]){
   let [px,py]=call[st];txt+='<g role="button" data-id="'+st+'" style="cursor:pointer"><path d="M'+x+' '+y+' L'+px+' '+py+'" stroke="#748897" stroke-width=".8" fill="none" pointer-events="none"/><rect data-id="'+st+'" x="'+(px-17)+'" y="'+(py-12)+'" width="34" height="25" rx="4" fill="white" stroke="#bfced4"/><text fill="#15364a" x="'+px+'" y="'+(py+5)+'">'+st+'</text></g>'
  }else txt+='<text x="'+x+'" y="'+(y+5)+'" id="l'+st+'">'+st+'</text>'
 }
 content('labels',txt);content('focused','');$('siteopt').hidden=!sub
 pins();redraw();mode()
}
function focusZip(k){
 let o=shapeMap[k];if(!o)return
 let bb=o.getBBox(),x=(bb.x+bb.width/2)/10,y=(bb.y+bb.height/2)/10
 setView(x,y,clamp(Math.min(5600/Math.max(1,bb.width),3350/Math.max(1,bb.height)),1.3,85))
 content('focused','<path d="'+layer[k][0]+'" transform="scale(.1)" fill="none" stroke="#e57231" stroke-width="3"/>')
}
function getState(st){
 if(!siteCache[st])siteCache[st]=Promise.all([bin(st),get(endpoint+'zip/'+st+'.json'),!housing&&meta.estimates?get('./data/estimates/zip/'+st+'.json').catch(()=>null):[]]).catch(e=>{delete siteCache[st];throw e})
 return siteCache[st]
}
function profile(){
 const a=Z?data[Z]:ST==='US'?us:states[ST],sub=ST!=='US',nm=sub?states[ST].state_name:'United States'
 const grid=isGrid(a),rec=count(a),paired=a?.accredited_routes||0,zPlace=Z?(gaz[asID(ST,Z)]?.[2]||a?.place||''):''
 content('trail',sub?'<button data-st="US">United States</button><b>/</b>'+(Z?'<button data-st="'+ST+'">'+clean(nm)+'</button><b>/</b> ZIP area':'ZIP areas'):'<strong>Adult congenital heart care</strong>')
 $('title').textContent=Z?Z+(zPlace?' · '+zPlace:'')+', '+ST:nm
 $('lead').textContent=Z?(fmt(rec)+' '+(housing?'housing units':'covered parcel records')+' in this ZIP area. '+(streetRecord||'Estimates summarize the area.')):fmt(rec)+(housing?' housing units across ':' residential parcel records across ')+fmt(a.covered_areas)+' ZIP areas'+(sub?'.': ' in 50 states and D.C.')
 const pct=a?.area_count?fmt(100*a.covered_areas/a.area_count)+'%':''
 if(grid)$('lead').textContent='ZIP estimate · No parcel records here. '+fmt(rec)+' equal-area cells sampled across this ZIP area.'
 const coverage=pct?'<strong>'+pct+' of ZIP areas represented.</strong> ':''
 content('basisHelp',coverage+(housing?'Each Census block’s drive is weighted by its 2020 housing count. Compare states on the same basis.': 'Each covered parcel counts once. County coverage varies. Use Census housing units for statewide comparisons.'))
 if(!housing&&!Z&&countyStats[ST]){
  const c=countyStats[ST]
  content('basisHelp',coverage+fmt(c.represented)+' of '+fmt(c.counties)+' counties have records. <button class="jump" id="showCoverage">View coverage</button>')
  $('showCoverage').onclick=coveragePanel
 }
 if(grid)content('basisHelp','<strong>ZIP estimate.</strong> Each sampled cell counts once. State and national totals stay parcel-only. <button class="jump" data-trace>How this works</button>')
 if(!rec){
 const canEstimate=!housing&&gridRows[Z]?.sample_cells
 content('basisHelp',housing?'No housing units were assigned to this ZIP area in the 2020 Census.':canEstimate?'No parcel data. <button class="jump" id="switchGap">Show ZIP estimate</button>':'No qualifying parcels in this area. <button class="jump" id="switchGap">Check Census housing units</button>')
 if(!housing)$('switchGap').onclick=()=>canEstimate?toggleGaps(true):selectBasis(true)
 content('details','<div class="eyebrow">Coverage</div><h2>Data unavailable</h2><div class="emptydetail"><p>No qualifying records in this layer. No drive time was calculated.</p></div><button class="outline" data-st="'+ST+'">View state</button>');return}
 let html='<div class="detailHead"><div class="eyebrow'+(grid?' badge':'')+'">'+(grid?'ZIP estimate':(Z?'ZIP area':sub?'State':'National')+' summary')+'</div><button class="trace" data-trace>Trace the data</button></div>'
 if(grid)html+='<div class="sampleNote"><strong>'+fmt(rec)+' sampled cells</strong> from '+fmt(a.source_blocks)+' residential block points. '+(gridCautions(a).join(' ')||'Every sampled cell has the same weight.')+'</div>'
 html+='<h2>Median drive '+help('median')+'</h2><p>'+fmt(paired)+' of '+fmt(rec)+' '+units(a)+' with both routes · '+fmt(paired*100/rec)+'%</p>'
 const maxT=Math.max(a.median_clinic_minutes||0,a.median_accredited_minutes||0,1)
 function block(name,key){
  let t=a['median_'+key+'_minutes'],mi=a['median_'+key+'_miles']
  return '<div class="stat '+(key==='clinic'?'':'center')+'"><div class="label">'+name+'<small>'+display(mi,' mi')+'</small></div><div class="value">'+(t==null?'<span>No connected route</span>':fmt(t)+' <span>min</span>')+'</div><div class="track"><i style="width:'+((t||0)/maxT*100)+'%"></i></div></div>'
 }
 html+='<div class="stats">'+block('Any ACHA site '+help('sites'),'clinic')+block('Accredited center '+help('accredited'),'accredited')+'</div>'
 html+=paired?'<div class="extra"><strong>+'+fmt(a.median_extra_minutes)+' min</strong><p>Median extra time for an accredited center. '+fmt(a.delta_30_pct)+'% of paired trips add 30 minutes or more.</p></div>':'<div class="extra"><strong>No paired routes</strong><p>'+(a.clinic_only?'No listed accredited site is reachable on the connected U.S. roads in this model.':'No record had both drives available.')+'</p></div>'
 const pair=(n,v)=>'<div class="pair"><span>'+n+'</span><b>'+v+'</b></div>'
 html+='<h3>More than an hour away '+help('hour')+'</h3>'+pair('Any ACHA site',display(a.clinic_pct_over_60,'%'))+pair('Accredited center',display(a.accredited_pct_over_60,'%'))
 if(Z&&a.clinic_routes){
  html+='<div class="line"><h3>Most frequent destinations</h3>'
  for(let type of ['clinic','accredited']){
   const c=clinics[a['top_'+type+'_id']];if(!c)continue
   html+='<div class="dest"><small>'+(type==='clinic'?'Any site':'Accredited')+' · '+fmt(a['top_'+type+(grid?'_cells':housing?'_units':'_parcels')])+' '+units(a)+'</small><a href="'+clean(c.profile_url)+'" target="_blank" rel="noopener">'+clean(c.clinic)+'</a><p>'+clean(c.city+', '+c.state)+'</p></div>'
  }
  html+='</div>'
 }
 html+='<div class="line coverage"><h3>'+(grid?'Sample coverage':housing?'Housing coverage':'Parcel coverage')+' '+help('coverage')+'</h3>'+pair('Any-site route',fmt(a.clinic_routes))+pair('Accredited route',fmt(paired))+pair('Neither route',fmt(rec-a.clinic_routes))
 if(grid)html+=pair('Beyond 300 m of road',fmt(a.no_road_300m))+pair('No connected path',fmt(a.no_path))
 if(!Z)html+=pair('ZIP areas with data',fmt(a.covered_areas)+' of '+fmt(a.area_count))
 if(a.blocks_with_housing)html+=pair('Blocks with housing',fmt(a.blocks_with_housing))
 if(a.building_screen)html+=pair('Building matches',fmt(a.building_screen))
 if(a.unassigned_zcta)html+=pair('Outside a ZIP area',fmt(a.unassigned_zcta))
 html+='</div>';content('details',html)
 $('details').querySelector('.extra strong').insertAdjacentHTML('afterend',' '+help('extra'))
}
function toggleGaps(on){
 showGaps=!!meta.estimates&&on&&!housing;$('gaps').checked=showGaps
 const u=new URL(location.href)
 if(showGaps)u.searchParams.delete('gaps');else u.searchParams.set('gaps','off')
 history.replaceState({},'',u)
 return navigate(ST,Z,false,pin,streetRecord)
}
async function navigate(st='US',z='',push=true,where=null,phrase=''){
 if(st!=='US'&&!states[st])return message('Choose a state or a ZIP area in the United States.')
 const seq=++run;hideMatches();$('tip').hidden=true;message();$('loading').hidden=false
 try{
  let prev=ST,vals,geos,extra
  if(st!=='US'){await placesReady;[geos,vals,extra]=await getState(st)}
  if(seq!==run)return
  if($('dialog').open)$('dialog').close()
  ST=st;Z=z;pin=where;streetRecord=phrase;currentStep=0
  gridRows={}
  if(ST==='US'){data=states;layer={};source=Object.values(states)}
  else{
   layer=geos;data=Object.fromEntries(vals.filter(v=>v.zcta).map(v=>[v.zcta,v]))
   if(!extra&&showGaps){message('ZIP estimates did not load. Showing confirmed records only.');delete siteCache[st]}
   for(const r of extra||[])if(r.state===st&&layer[r.zcta]&&!data[r.zcta]){
    gridRows[r.zcta]=r
    if(showGaps&&r.sample_cells)data[r.zcta]=r
   }
   const blanks=Object.keys(layer).filter(k=>!data[k]).map(k=>({zcta:k,place:gaz[asID(st,k)]?.[2]||'',state:st,state_name:states[st].state_name,records:0}))
   source=[...Object.values(data),...blanks]
   if(Z&&!layer[Z]){Z='';message('The requested postal code has no Census ZIP area in this state. Showing the state.')}
  }
  $('filter').value=filter='';page=0;$('query').value=''
  $('emptyopt').hidden=ST==='US'
  if(prev!==ST||!Object.keys(shapeMap).length)drawMap()
  else{if(!Z){redraw();content('focused','')}mode()}
  if(Z)focusZip(Z)
  profile();if(push)history.pushState({},'','#'+ST+(Z?'/'+Z:''))
 }catch(e){message('This region did not finish loading. Check the connection and choose it again.');console.error(e)}
 finally{if(seq===run)$('loading').hidden=true}
}
function tableKey(r){return ST==='US'?r.state:r.zcta}
function renderTable(){
 let sub=ST!=='US'
 let fields=[['area',sub?'ZIP area':'State'],['records',housing?'Units':'Parcels'],['accredited_routes','Both routes'],['median_clinic_minutes','Any · min'],['median_accredited_minutes','Accred. · min'],['median_extra_minutes','Extra · min'],['median_clinic_miles','Any · mi'],['median_accredited_miles','Accred. · mi'],['delta_30_pct','+30 min · %']]
 if(!sub)fields.splice(2,0,['zip_coverage_pct','ZIP reach · %'])
 fields.splice(sub?3:4,0,['paired_pct','Both · %'])
 if(sub&&showGaps)fields.splice(2,0,['sample_cells','Est. cells'])
 if(sort==='sample_cells'&&(!sub||!showGaps)){sort='records';desc=true}
 if(sub&&sort==='zip_coverage_pct'){sort='records';desc=true}
 $('tableTitle').textContent=sub?'ZIP areas in '+states[ST].state_name:'State comparison'
 $('tableNote').textContent='Select a row to explore. '+(sub?'':'ZIP coverage counts areas with at least one record. ')+(housing?'Medians are weighted by housing units.':sub&&showGaps?'Estimated rows use equal-weight cells. Each other row uses parcels.':'Medians use covered parcels with a route.')
 $('filter').placeholder=sub?'Filter ZIP areas':'Filter states'
 let val=r=>sort==='area'?(sub?r.zcta:r.state_name):r[sort]
 tbl=source.filter(r=>(count(r)||$('empty').checked)&&(!filter||[r.state_name,r.state,r.zcta,r.place,isGrid(r)?'estimate':r.records?unit:'uncovered',gaz[asID(r.state,r.zcta)]?.[3]].join(' ').toLowerCase().includes(filter)))
 tbl.sort((a,b)=>{let x=val(a),y=val(b);if(x==null||y==null)return (x==null)-(y==null);return (desc?-1:1)*(typeof x==='string'?x.localeCompare(y):x-y)||tableKey(a).localeCompare(tableKey(b))})
 content('thead','<tr>'+fields.map(([k,n])=>'<th scope="col" aria-sort="'+(k===sort?(desc?'descending':'ascending'):'none')+'"><button data-sort="'+k+'">'+n+(k===sort?'<i class="'+(desc?'':'asc')+'"></i>':'')+'</button></th>').join('')+'</tr>')
 const first=page*10,last=Math.min(tbl.length,first+10)
 content('tbody',tbl.slice(first,last).map(r=>'<tr data-area="'+tableKey(r)+'" class="'+(sub&&Z===r.zcta?'selected':'')+'"><td><i style="background:'+(fill(r).startsWith('url')?'#bdc7d1':fill(r))+'"></i><button>'+clean(sub?r.zcta:r.state_name)+'</button>'+(isGrid(r)?'<span class="badge">Estimate</span>'+gridCautions(r).map(note=>'<small class="sample-warning">'+note+'</small>').join(''):'')+(sub?'<small>'+clean(r.place)+'</small>':'')+'</td>'+fields.slice(1).map(([k])=>'<td>'+display(r[k],k.endsWith('_pct')?'%':'')+'</td>').join('')+'</tr>').join('')||'<tr><td colspan="'+fields.length+'">No areas match this filter.</td></tr>')
 $('previous').disabled=first===0;$('next').disabled=last>=tbl.length
 $('showing').textContent=tbl.length?fmt(first+1)+'–'+fmt(last)+' of '+fmt(tbl.length):'0 results'
}
function hideMatches(){
 $('matches').hidden=true;$('query').setAttribute('aria-expanded','false');$('query').removeAttribute('aria-activedescendant');focusList=[];focusIdx=-1
}
const strip=s=>String(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^\da-z]+/g,' ').trim()
function suggest(){
 const query=$('query').value.trim(),q=strip(query),matches=[]
 const coords=query.match(/^\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*$/)
 if(coords&&Math.abs(+coords[1])<91&&Math.abs(+coords[2])<=180)matches.push(['Locate these coordinates','ZIP area',[+coords[1],+coords[2]],'point'])
 const add=(title,sub,st,z='')=>matches.push([title,sub,st,z])
 if(q){
  const zip=query.match(/(?:^|\s)(\d{5})(?:-\d{4})?$/)?.[1]
  if(!zip){
   const ss=Object.values(states).filter(r=>strip(r.state_name).startsWith(q)||r.state.toLowerCase()===q)
   for(let r of ss.sort((a,b)=>(b.state.toLowerCase()===q)-(a.state.toLowerCase()===q)).slice(0,4))add(r.state_name,r.state,r.state)
  }
  let hit=[],counties=[]
  for(const t of places){
   if(zip?t[0]===zip:(t[0].startsWith(q)||t[6].startsWith(q)))hit.push(t)
   else if(!zip&&q.length>2&&t[7].startsWith(q))counties.push(t)
  }
  hit.sort((a,b)=>(b[1]===ST)-(a[1]===ST)||a[0].localeCompare(b[0]))
  for(let [k,st,name,county] of [...hit.slice(0,9),...counties.slice(0,7)].slice(0,9)){
   const gap=gapIndex[st]?.[k]
   const note=gap?(!showGaps?'No parcels':gap==='no_sample'?'No sample':gap==='no_path_or_road'?'No route':'ZIP estimate'):county&&name!==county?county:'ZIP area'
   add(k+' · '+(name||county)+', '+st,note,st,k)
  }
  if(!zip&&query.length>7&&/^\d+\s+[a-zA-Z]/.test(query))matches.push(['Find this address with U.S. Census','Send address',query,'address'])
 }else{add('United States','National overview','US');if(ST!=='US')add(states[ST].state_name,'State overview',ST)}
 focusList=matches;focusIdx=-1
 content('matches',matches.map(([n,why],i)=>'<button type="button" id="opt'+i+'" role="option" data-n="'+i+'">'+clean(n)+'<span>'+clean(why)+'</span></button>').join('')+
 (!matches.length?'<p>'+(!places.length?'Loading postal areas…':'No match. Try a city with state, ZIP, or latitude and longitude.')+'</p>':'')+
 (!q?'<p>Search a city, county, state, Census ZIP area or coordinates. Addresses ending in a ZIP use that area.</p>':''))
 $('matches').hidden=false;$('query').setAttribute('aria-expanded','true')
}
async function chooseMatch(i){
 let m=focusList[i];if(!m)return;hideMatches();$('query').blur()
 if(m[3]==='point')return locate(...m[2])
 if(m[3]==='address')return address(m[2])
 await navigate(m[2],m[3]);window.scrollTo({top:0,behavior:'smooth'})
}
function address(query){
 message('Looking for an address match from the U.S. Census Bureau…')
 let callback='censusMatch'+Date.now(),script=document.createElement('script')
 let clear=()=>{clearTimeout(timer);script.remove();delete window[callback]}
 const fail=()=>{clear();message('The Census address search could not match this address. Search by ZIP area, city or coordinates instead.')}
 const timer=setTimeout(fail,12000)
 window[callback]=obj=>{
  const p=obj?.result?.addressMatches||[]
  if(p.length!==1){fail();return}
  const m=p[0];clear()
  locate(m.coordinates.y,m.coordinates.x)
 }
 script.onerror=fail
 script.src='https://geocoding.geo.census.gov/geocoder/locations/onelineaddress?'+new URLSearchParams({address:query,benchmark:'Public_AR_Current',format:'jsonp',callback})
 document.head.append(script)
}
async function locate(lat,lon){
 try{
  await placesReady;hideMatches()
  let ctx=document.createElement('canvas').getContext('2d')
  for(let st in borders){
   let [x,y]=project(st,lat,lon);if(x<0||x>1000||y<0||y>606)continue
   if(!ctx.isPointInPath(new Path2D(borders[st][2]),x*10,y*10,'evenodd'))continue
   let [geo]=await getState(st)
   for(let [k,v] of Object.entries(geo)){
    if(ctx.isPointInPath(new Path2D(v[0]),x*10,y*10,'evenodd')){
     await navigate(st,k,true,[x,y],'Location matched to an approximate ZIP area.');return
    }
   }
   await navigate(st,'',true,[x,y]);message('This point falls outside the displayed ZIP areas. Showing the state instead.');return
  }
  message('This point is outside the mapped U.S. state boundaries. Try a city or ZIP.')
 }catch{message('Unable to load local boundaries. Choose your state in the map or table.')}
}
let examples, currentStep=0
const sections = {
 journey:()=>explain(currentStep), sources:feeds, methods, examples:()=>examples(), files:exportOptions
}
function openDialog(title,html,section=''){
 const dialog=$('dialog')
 $('dialogTitle').textContent=title
 $('dialogNav').hidden=!section
 for(const btn of $('dialogNav').children){
  if(btn.dataset.section===section)btn.setAttribute('aria-current','page')
  else btn.removeAttribute('aria-current')
 }
 content('dialogContent',html)
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
 $('dialogTitle').focus({preventScroll:true})
}
const anchor=(path,name,download=false)=>'<a href="'+clean(path)+'" '+(download?'download':'target="_blank" rel="noopener"')+'>'+clean(name)+'</a>'
const areaLabel=()=>$('title').textContent
function explain(step=0,topic){
 currentStep=step
 openDialog(topic?.title||'How this result works',
  (topic?'<p class="topic">'+clean(topic.text)+'</p>':'')+'<div id="journey"></div>','journey')
 const a=current()
 mountJourney($('journey'),{
  row:a,basis:isGrid(a)?'grid':housing?'housing':'parcel',
  label:areaLabel(),meta,step,metric:topic?.metric||$('metric').value,destination:active,
  onExplore:()=>$('dialog').close(),onStep:i=>{
   currentStep=i
   if(topic){
    document.querySelector('.topic')?.remove()
    $('dialogTitle').textContent='How this result works'
   }
  }
 })
}
function feeds(){
 showTrace({a:current(),st:ST,z:Z,label:areaLabel(),meta,housing,openDialog,anchor,fmt,clean,get})
}
function coveragePanel(){
 const x=countyStats[ST],territory=ST==='US'?'United States':states[ST].state_name
 const stat=(s,n)=>row(s,'<strong>'+fmt(n)+'</strong>')
 openDialog('Parcel coverage · '+territory,
 '<p>One qualifying parcel counts as coverage for a county or county equivalent. A covered county can still have large gaps.</p>'+
 stat('With parcel records',x.represented)+stat('Awaiting download or checks',x.pending)+stat('Held for review',x.review)+stat('Without a source in this queue',x.no_queued_source)+
 '<p>Compare states using Census housing units when parcel coverage varies.</p>'+
 '<h3>Explore the gaps</h3>'+row('All counties and their status',anchor('./data/county_coverage.csv','CSV',true))+row('Coverage changes by state',anchor('./data/changes.csv','CSV',true))+row('Summary by state',anchor('./data/coverage.json','JSON')),'sources')
}
function methods(){
 const item=(heading,text,open=false)=>`<details class="method-item"${open?' open':''}><summary>${heading}</summary>${text}</details>`
 openDialog('Methods',
  `<p>HeartAccess compares modeled driving access to adult congenital heart care. It cannot tell you which clinic to choose, whether appointments are available or how long an actual trip will take.</p>`+
  item('What does the map show?',`<p>Choose a state, then a ZIP area. Darker colors indicate higher values for the selected measure. Gray means no qualifying records. Hatching means the model has no route for this measure.${meta.estimates?' Dots identify a separate ZIP estimate.':''}</p><p>ZIP areas follow the Census Bureau’s 2020 ZIP Code Tabulation Areas. They approximate postal ZIPs and may cross states. We show each state’s portion separately. ${anchor('https://www.census.gov/programs-surveys/geography/guidance/geo-areas/zctas.html','Census ZIP definitions')}</p>`,true)+
  item('Where does each drive start?',`<p><b>Residential parcels.</b> We check identifiers, remove duplicate records and apply local rules for residential use. Some boundary-only sources require a mapped residential building inside a parcel. Each qualifying record counts once. The study uses ${fmt(meta.sources)} parcel sources with varying dates and coverage.</p><p><b>Census housing.</b> A 2020 block’s internal point represents every housing unit in that block, including vacant units. Some homes can be far from this point. ${anchor('https://www2.census.gov/geo/tiger/TIGER2025/TABBLOCK20/','Census block data')}</p><p>Read each layer separately. Combining their counts would double-count places.</p>`)+
  (meta.estimates?item('How are ZIP gaps estimated?',`<p>Only state and ZIP combinations with zero qualifying parcels are eligible. We place 2020 Census blocks with housing into a 1 km² equal-area grid. For each occupied cell we choose the block point nearest its center, breaking ties by block ID, before checking routes. Each cell counts once.</p><p>Turn off <b>Estimate ZIP gaps</b> to see parcels alone. Grid estimates stay out of parcel totals and never replace missing parcel routes. Check both the number of successful pairs and the share of sampled cells with both routes. ${anchor('./data/estimates/method.json','Calculation and counts')}</p>`):'')+
  item('How are destinations and roads chosen?',`<p>The saved Adult Congenital Heart Association directory has ${fmt(meta.sites)} eligible locations, including ${fmt(meta.accredited)} individually accredited sites. An affiliated location does not automatically share accreditation.</p><p>Each starting point needs an eligible road within 300 meters. Each clinic needs one within 500 meters. We search for the fastest connected route to each group across U.S. state lines. Mileage follows that route. The model accounts for road class, speed and direction. It excludes traffic, turn restrictions, parking, ferries and foreign roads.</p>`)+
  item('What goes into a median or percentage?',`<p>Drive-time and distance medians include only successful routes for the selected destination. The over-an-hour share uses that same group. Missing-route percentages include all starting points in the denominator. Both-route coverage includes every eligible record or unit in that layer.</p><p>Subtract each any-site drive from the corresponding accredited drive, then take the median of those differences. We calculate larger regions from their underlying observations. Adding ZIP medians would distort the answer.</p><p><button class="jump" data-comparison>See the paired calculation for this area</button></p>`)+
  item('How does location search work?',`<p>ZIP, city and coordinate searches run in this tab. An address ending in a ZIP uses that area. If you explicitly select the Census address search, the address goes to the U.S. Census Bureau. A matched ZIP provides an area summary only.</p>`)+
  '<p class="traceFoot"><button class="jump" data-section="sources">Inspect sources for '+clean(areaLabel())+'</button></p>','methods')
}
function row(title,right){return '<div class="linkrow"><span>'+title+'</span>'+right+'</div>'}
function exportOptions(){
 const sub=ST!=='US',choice=current(),basis=housing?'Census housing units':'Residential parcels'
 const grids=tbl.filter(isGrid).length
 const feed=(name,key,base=endpoint)=>row(name,anchor(base+key+'.csv','CSV',true)+anchor(base+key+'.json','JSON')+'<button data-copy="'+base+key+'.json">Copy URL</button>')
 const st=sub?ST:'VA',gridState=sub?ST:'TX'
 openDialog('Export data',
  `<p><strong>${clean(areaLabel())}</strong> · ${isGrid(choice)?'ZIP estimate':basis} · ${clean(meta.snapshot)}</p>`+
  (choice?row('Selected area','<button data-file="one">CSV</button><button data-file="json">JSON</button>'):'<p>No summary is available for this area in the current layer.</p>')+
  (tbl.length>grids?row('Filtered '+(housing?'housing':'parcel')+' table · '+fmt(tbl.length-grids)+' rows','<button data-file="table">CSV</button>'):'')+
  (grids?row('Filtered ZIP estimates · '+fmt(grids)+' rows','<button data-file="grid">CSV</button>'):'')+
  '<p class="traceFoot">Table exports include all pages in the current sort order. Import ZIP codes as text to keep leading zeros. Blank measurements are unavailable.</p>'+
  '<h3>Data feeds</h3><p>These URLs follow the snapshot served by this site and its access permissions.</p>'+
  feed(basis+' · United States','national')+feed('State summaries','states')+feed(clean(states[st].state_name)+' ZIP areas'+(sub?'':' · example'),'zip/'+st)+
  row('All ZIP areas',anchor(endpoint+'zip_areas.csv','CSV',true))+
  (meta.estimates?'<h3>ZIP estimates</h3><p>Grid results count sampled cells. Keep these files separate from parcel and Census summaries.</p>'+
   row('All parcel gaps',anchor('./data/estimates/zip_areas.csv','CSV',true)+anchor('./data/estimates/method.json','Method'))+
   row(clean(states[gridState].state_name)+' estimates',anchor('./data/estimates/zip/'+gridState+'.json','JSON')+'<button data-copy="./data/estimates/zip/'+gridState+'.json">Copy URL</button>'):'')+
  '<details class="method-item"><summary>Other layers, sources and checks</summary>'+
  feed(housing?'Parcels by state':'Housing units by state','states',housing?'./data/':'./data/housing/')+feed('ACHA locations','clinics','./data/')+
  row('County coverage',anchor('./data/county_coverage.csv','CSV',true)+anchor('./data/coverage.json','JSON'))+
  row('County parcel summaries',anchor('./data/counties.csv','CSV',true))+row('Census sources by state',anchor('./data/housing/sources.csv','CSV',true))+
  row('Parcel source register',anchor('./data/sources.csv','CSV',true))+row('Credits and license terms',anchor('./data/credits.csv','CSV',true))+
  row('Candidate parcel catalog',anchor('./data/openaddresses_parcel_catalog.csv','CSV',true))+row('Parcel checks',anchor('./data/validation.csv','CSV',true))+
  '<p>Publisher terms vary. The catalog includes candidate sources outside the study.</p></details>'+
  row('Snapshot and file index',anchor('./data/manifest.json','JSON')+'<button data-copy="./data/manifest.json">Copy URL</button>')+
  '<p id="copied" role="status"></p>','files')
}

function download(mode){
 let records=mode==='table'?tbl.filter(r=>!isGrid(r)):mode==='grid'?tbl.filter(isGrid):[current()]
 if(!records.length||!records[0])return
 records=records.map(r=>({
  ...r,snapshot:meta.snapshot,snapshot_version:meta.version,
  basis:isGrid(r)?'equal_area_grid':housing?'housing_2020':'residential_parcels',
  ...(isGrid(r)?{few_paired_routes:r.accredited_routes>0&&r.accredited_routes<5,low_paired_coverage:r.accredited_routes>0&&r.accredited_routes<r.sample_cells/2}: {})
 }))
 let cols=[...new Set(records.flatMap(Object.keys))],quote=x=>'"'+String(x??'').replaceAll('"','""')+'"',line=r=>r.map(quote).join(',')
 let json=mode==='json',text=json?JSON.stringify(records,null,2):'\ufeff'+[line(cols),...records.map(r=>line(cols.map(k=>r[k])))].join('\r\n')
 let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:json?'application/json':'text/csv'}))
 a.download='HeartAccess-'+(isGrid(records[0])?'ZIP-estimates-':housing?'Housing-':'Parcels-')+ST+(['grid','table'].includes(mode)?'-comparison':Z?'-'+Z:'-summary')+(json?'.json':'.csv')
 a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
function hover(e){
 const k=e.target.dataset.id,id=e.target.dataset.cl,t=$('tip')
 if(!k&&!id){t.hidden=true;return}
 if(id){
  const c=clinics[id];content('tip','<b>'+clean(c.clinic)+'</b>'+clean(c.city+', '+c.state)+' · '+(c.accredited_site?'Accredited center':'Other ACHA site'))
 }else{
  let a=data[k],m=measure(),n=ST==='US'?states[k].state_name:k+' · '+(gaz[asID(ST,k)]?.[2]||ST)
  content('tip','<b>'+clean(n)+'</b>'+(!count(a)?'No eligible records':(isGrid(a)?'ZIP estimate · ':'')+(a[m.key]==null?'No connected route':display(a[m.key],m.unit))+' · '+fmt(count(a))+' '+units(a)+(ST==='US'?' · '+fmt(a.zip_coverage_pct)+'% of ZIP areas':isGrid(a)?'<br>'+fmt(a.accredited_routes)+' with both drives':'')))
 }
 t.hidden=false;t.style.left=clamp(e.clientX+14,7,innerWidth-t.offsetWidth-7)+'px';t.style.top=clamp(e.clientY+16,7,innerHeight-t.offsetHeight-7)+'px'
}
function openSite(id){
 let r=clinics[id];openDialog('ACHA location','<h3>'+clean(r.clinic)+'</h3><p>'+clean(r.address)+'</p><p>'+(r.accredited_site?'Individually accredited center':r.site_type==='satellite'?'Satellite location':'Main program')+'</p>'+anchor(r.profile_url,'View ACHA listing'))
}
function init(){
 showGaps=!!meta.estimates&&showGaps
 $('gapOption').hidden=housing||!meta.estimates
 $('gaps').checked=showGaps
 $('gaps').onchange=()=>toggleGaps($('gaps').checked)
 if(!housing&&meta.estimates)get('./data/estimates/index.json').then(v=>{gapIndex=v;if(document.activeElement===$('query'))suggest()}).catch(()=>{})
 if(!housing&&meta.estimates)document.querySelector('.fine').textContent='Each parcel counts once. Dotted ZIP areas have no qualifying parcels and use equally weighted grid cells. These estimates stay separate from state and national totals. ZIP areas approximate postal ZIP codes. Results describe modeled access, not individual trips.'
 addHelp(explain)
 $('metricHelp').onclick=()=>explain(3)
 document.addEventListener('click',e=>{
  const target=e.target.closest('[data-section],[data-trace],[data-comparison]')
  if(!target)return
  if(target.hasAttribute('data-trace'))return explain()
  if(target.hasAttribute('data-comparison'))return explain(2)
  if(Object.hasOwn(sections,target.dataset.section))sections[target.dataset.section]()
 })
 examples=setupTours({housing,openDialog,feeds,exportOptions,getState,fmt,states,meta,
  position:()=>({st:ST,z:Z,active,metric:$('metric').value,gaps:showGaps,pin,streetRecord,
   saved:{filter: $('filter').value,sort,desc,page,empty:$('empty').checked,zoom,ux,uy}}),
  go:async step=>{
   active=step.active||'accredited';$('metric').value=step.metric||'minutes'
   showGaps=!!meta.estimates&&!housing&&step.gaps!==false;$('gaps').checked=showGaps
   await navigate(step.st,step.z||'',false,step.pin||null,step.streetRecord||'')
   if(ST!==step.st||Z!==(step.z||''))throw Error('Example unavailable')
   if(step.saved){
    const saved=step.saved
    $('filter').value=saved.filter;filter=saved.filter.toLowerCase().trim()
    sort=saved.sort;desc=saved.desc;page=saved.page;$('empty').checked=saved.empty
    renderTable();setView(saved.ux,saved.uy,saved.zoom)
   }
   return current()
  },message})
 $('useHousing').setAttribute('aria-pressed',String(housing))
 $('useParcels').setAttribute('aria-pressed',String(!housing))
 $('useHousing').onclick=()=>selectBasis(true)
 $('useParcels').onclick=()=>selectBasis(false)
 if(options.get('destination')==='clinic')active='clinic'
 if(Object.hasOwn(keys,options.get('metric')))$('metric').value=options.get('metric')
 if(housing)document.querySelector('.fine').textContent='Each 2020 Census housing unit has equal weight. Drives start at a representative point in its Census block. Individual homes may be closer or farther away. ZIP areas approximate postal ZIP codes. Vacant units are included.'
 $('release').textContent=new Date(meta.snapshot+'T12:00:00Z').toLocaleDateString('en-US',{timeZone:'UTC',year:'numeric',month:'long',day:'numeric'})
 $('home').onclick=()=>navigate()
 $('methods').onclick=()=>explain();$('feeds').onclick=feeds;$('export').onclick=exportOptions
 $('close').onclick=()=>$('dialog').close()
 $('dialog').onclick=async e=>{
   if(e.target.dataset.copy){
    let link=new URL(e.target.dataset.copy,document.baseURI).href
    const status=$('copied')
    try{await navigator.clipboard.writeText(link);status.textContent='URL copied.'}catch{status.textContent=link}
    if(status.isConnected)status.scrollIntoView({block:'nearest'})
   }
   if(e.target.dataset.file)download(e.target.dataset.file)
   if(e.target===$('dialog')){
    const b=$('dialog').getBoundingClientRect()
    if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)$('dialog').close()
   }
 }
 $('any').onclick=()=>{active='clinic';mode()};$('acc').onclick=()=>{active='accredited';mode()}
 $('metric').onchange=mode;$('showclinics').onchange=()=>{pins();mode()}
 $('empty').onchange=()=>{page=0;renderTable()}
 $('filter').oninput=e=>{page=0;filter=e.target.value.toLowerCase().trim();renderTable()}
 $('previous').onclick=()=>{if(page>0){page--;renderTable()}};$('next').onclick=()=>{page++;renderTable()}
 $('thead').onclick=e=>{let k=e.target.closest('[data-sort]')?.dataset.sort;if(k){desc=k===sort?!desc:k!=='area';sort=k;page=0;renderTable()}}
 $('tbody').onclick=e=>{let k=e.target.closest('[data-area]')?.dataset.area;if(k){ST==='US'?navigate(k):navigate(ST,k);window.scrollTo({top:0,behavior:'smooth'})}}
 $('query').oninput=suggest;$('query').onfocus=suggest
 $('query').onkeydown=e=>{
  if(e.key==='Escape')hideMatches()
  if(e.key==='Enter'&&focusList.length){e.preventDefault();chooseMatch(Math.max(0,focusIdx))}
  if(!focusList.length||!['ArrowDown','ArrowUp'].includes(e.key))return
  e.preventDefault();focusIdx=(focusIdx+(e.key==='ArrowDown'?1:-1)+focusList.length)%focusList.length
  for(let [j,el] of [...$('matches').children].entries())el.classList.toggle('focused',j===focusIdx)
  $('query').setAttribute('aria-activedescendant','opt'+focusIdx);$('opt'+focusIdx).scrollIntoView({block:'nearest'})
 }
 $('matches').onclick=e=>{let h=e.target.closest('[data-n]');if(h)chooseMatch(+h.dataset.n)}
 document.addEventListener('click',e=>{
  if(!$('lookup').contains(e.target))hideMatches()
  let st=e.target.closest('[data-st]')?.dataset.st;if(st)navigate(st)
 })
 $('locate').onclick=()=>{
  hideMatches()
  if(!navigator.geolocation)return message('Location is unavailable in this browser. You can enter a city or ZIP area.')
  message('Waiting for your browser to locate this device…')
  navigator.geolocation.getCurrentPosition(p=>locate(p.coords.latitude,p.coords.longitude),()=>message('Your browser could not share a location. Enter a city, ZIP or coordinates to search.'),{enableHighAccuracy:false,timeout:10000})
 }
 const map=$('map'),at=e=>new DOMPoint(e.clientX,e.clientY).matrixTransform(map.getScreenCTM().inverse())
 let drag=null,moved=false
 map.onpointerdown=e=>{moved=false;if(zoom>1){drag={x:e.clientX,y:e.clientY,startX:ux,startY:uy}}}
 map.onpointermove=e=>{
  if(drag&&e.buttons){
   if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>4){
    moved=true;map.setPointerCapture(e.pointerId);$('tip').hidden=true
    let px=map.getScreenCTM().a;setView(drag.startX-(e.clientX-drag.x)/px,drag.startY-(e.clientY-drag.y)/px,zoom)
   }
  }else if(e.pointerType!=='touch')hover(e)
 }
 map.onpointerup=map.onpointercancel=()=>{drag=null}
 map.onpointerleave=()=>{$('tip').hidden=true}
 map.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();if(e.target.dataset.id)ST==='US'?navigate(e.target.dataset.id):navigate(ST,e.target.dataset.id)}}
 map.onclick=e=>{
  if(moved)return
  const k=e.target.closest('[data-id]')?.dataset.id,id=e.target.dataset.cl;$('tip').hidden=true
  if(id)openSite(id);else if(k)ST==='US'?navigate(k):navigate(ST,k)
 }
 $('zoomin').onclick=()=>setView(ux,uy,zoom*1.7);$('zoomout').onclick=()=>setView(ux,uy,zoom/1.7);$('fit').onclick=redraw
 map.onwheel=e=>{
  if(!e.ctrlKey&&!e.metaKey)return;e.preventDefault()
  const p=at(e),z=clamp(zoom*(e.deltaY>0?.82:1.2),1,120)
  setView(p.x+(ux-p.x)*zoom/z,p.y+(uy-p.y)*zoom/z,z)
 }
 function route(){const [s,z]=location.hash.slice(1).split('/');return navigate(states[s]?s:'US',/^\d{5}$/.test(z)?z:'',false)}
 window.onpopstate=()=>{showGaps=!!meta.estimates&&!housing&&new URLSearchParams(location.search).get('gaps')!=='off';$('gaps').checked=showGaps;route()}
 route().then(()=>window.dispatchEvent(new Event('atlas-ready')))
 setInterval(async()=>{if(document.hidden)return;try{let n=await get('./data/manifest.json');if(n.version!==meta.version)message('A newer data release is available. Reload to use it.')}catch{}},300000)
}
async function boot(){
 $('loading').hidden=false
 const [m,u,r,geo,l,cl,bs,cov]=await Promise.all([get('./data/manifest.json'),get(endpoint+'national.json'),get(endpoint+'states.json'),bin('us'),get('./shapes/labels.json'),get('./data/clinics.json'),bin('states'),get('./data/coverage.json').catch(()=>({}))])
 meta=m;countyStats=cov;us=u[0];states=Object.fromEntries(r.map(i=>[i.state,i]));polys=geo;labels=l;clinics=Object.fromEntries(cl.map(c=>[c.clinic_id,c]));borders=bs
 $('revision').textContent=meta.sources+' parcel sources'
 placesReady=bin('places').then(a=>{
  places=a;gaz={}
  for(let t of a){gaz[asID(t[1],t[0])]=t;t.push(strip(t[2]+' '+t[1]),strip(t[3]+' '+t[1]))}
  if(document.activeElement===$('query'))suggest()
 })
 init()
}
boot().catch(e=>{message('Data could not load. Reload this page to retry.');$('loading').hidden=true;console.error(e)})
