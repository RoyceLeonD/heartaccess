const $ = id => document.getElementById(id)

const topics = {
  grid: ['ZIP estimates', 0, 'The grid fills gaps in parcel coverage. When parcels are added, you can still open the original grid separately. State and national summaries exclude these cells.'],
  median: ['Median drive', 1, 'Half of the successful drives are at or below the median and half are at or above it. Miles follow the fastest route.'],
  sites: ['Any ACHA site', 1, 'The fastest drive to an eligible main or satellite location in the saved ACHA directory. This group includes accredited sites.'],
  accredited: ['Accredited center', 1, 'Only individually accredited locations count here. Other locations of the same program may have a different status.'],
  hour: ['Over an hour', 3, 'This share uses successful drives taking more than 60 minutes. Each destination group has its own denominator.'],
  extra: ['Extra time', 2, 'Subtract the two drive times for each starting point first. Then find the median of those differences.'],
  coverage: ['Route coverage', 1, 'A drive needs a starting point, an eligible road within 300 meters and a connected path to a listed site. Missing drives stay blank.']
}

export const help = key => `<button class="ask" data-help="${key}" aria-haspopup="dialog" aria-label="Explain ${topics[key][0].toLowerCase()}">i</button>`

export function addHelp(explain) {
  const tip = $('explain')
  let shown
  function hide() {
    shown?.removeAttribute('aria-describedby')
    shown = null
    tip.hidden = true
  }
  function show(button) {
    if ($('dialog').open || $('tour').open) return
    hide()
    shown = button
    const [name,,text] = topics[button.dataset.help]
    tip.innerHTML = `<b>${name}</b>${text} <span>Open the explanation for this area.</span>`
    tip.hidden = false
    button.setAttribute('aria-describedby','explain')
    const box = button.getBoundingClientRect()
    const above = box.top - 10 - tip.offsetHeight
    tip.style.left = Math.min(innerWidth-tip.offsetWidth-9, Math.max(9, box.left+box.width/2-tip.offsetWidth/2))+'px'
    tip.style.top = (above<8 ? Math.max(6,Math.min(innerHeight-tip.offsetHeight-6,box.bottom+9)) : above)+'px'
  }
  document.addEventListener('pointerover',e=>{if(e.pointerType==='mouse'&&e.target.dataset.help)show(e.target)})
  document.addEventListener('pointerout',e=>{if(e.target===shown)hide()})
  document.addEventListener('focusin',e=>{if(e.target.dataset.help)show(e.target);else hide()})
  document.addEventListener('focusout',e=>{if(e.target===shown)hide()})
  document.addEventListener('click', event => {
    const button = event.target.closest('[data-help]')
    if (!button) return
    hide()
    const key = button.dataset.help
    const [title,step,text] = topics[key]
    explain(step,{title,text,metric:key==='hour'?'pct':undefined})
  })
  document.addEventListener('keydown',e=>{if(e.key==='Escape')hide()})
  window.addEventListener('scroll',hide,{passive:true})
  window.addEventListener('resize',hide)
  $('dialog').addEventListener('close',hide)
}

// Source registers contain quoted commas, doubled quotes, line breaks and an optional BOM.
export function parseRegister(text) {
  const rows = []
  let row=[], field='', quoted=false
  for (let i=0; i<text.length; i++) {
    const ch = text[i]
    if (ch==='"') {
      if (quoted && text[i+1]==='"') {field+='"'; i++}
      else quoted=!quoted
    } else if (!quoted && (ch===',' || ch==='\n')) {
      row.push(field)
      field=''
      if (ch==='\n') {rows.push(row); row=[]}
    } else if (quoted || ch!=='\r') field+=ch
  }
  if (row.length || field) rows.push([...row,field])
  const columns = rows.shift()
  if (quoted || !columns || columns[0].replace(/^\uFEFF/,'')!=='source_id') throw Error('Invalid source register')
  columns[0]='source_id'
  return new Map(rows.filter(fields=>fields[0]).map(fields=>[
    fields[0], Object.fromEntries(columns.map((key,i)=>[key,fields[i]||'']))
  ]))
}

let register
export async function publishers(meta, get, load=fetch) {
  if (meta.references) {
    try {
      const refs = await get('./data/references.json')
      if (refs && typeof refs==='object' && !Array.isArray(refs)) return new Map(Object.entries(refs))
    } catch { /* Older bundles have only tabular source registers. */ }
  }
  const [sources, rules] = await Promise.all(['sources.csv','selection.csv'].map(async filename => {
    const res = await load('./data/'+filename)
    if (!res.ok) throw Error(filename)
    return parseRegister(await res.text())
  }))
  for (const [id, info] of sources) Object.assign(info,rules.get(id))
  return sources
}

export async function showTrace({a,st,z,meta,housing,openDialog,anchor,fmt,clean,get,label}) {
  const grid = a?.cohort==='zip_grid_1km'
  const list = (file,name)=>anchor('./data/'+file,name,true)
  const ids = !grid && !housing ? String(a?.source_ids||'').split(/\s+/).filter(id=>/^\d+$/.test(id)) : []
  const total = (grid ? a.sample_cells : a?.records) ?? 0
  const cen = list('housing/sources.csv','Census block files')+' · '+anchor('https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_tabblock20_natl.txt','Block to ZIP crosswalk')
  const origin = grid
    ? `${a.parcel_records?'The original grid remains available alongside parcel results.':'This ZIP area has no qualifying parcel records in '+clean(st)+'.'} We selected ${fmt(total)} equally weighted cells from ${fmt(a.source_blocks)} Census blocks with housing. ${cen} · ${anchor('./data/estimates/method.json','Grid calculation')}`
    : housing
      ? `${fmt(total)} housing units across ${fmt(a?.blocks_with_housing??0)} blocks with housing. The count includes vacant units. ${cen}`
      : `${fmt(total)} parcels passed the residential filters. ${a?.building_screen ? fmt(a.building_screen)+' qualified through mapped residential buildings. ' : ''}${st==='US' ? 'Select a state or ZIP area to inspect its publishers. ' : ''}${list('sources.csv','Publisher register')} · ${list('selection.csv','Exact filters')}`
  const name = grid ? 'Grid estimate' : housing ? 'Census housing units' : 'Residential parcels'
  const file = (grid ? 'estimates/' : housing ? 'housing/' : '') + (z ? 'zip/'+st : st==='US'?'national':'states')
  const result = total ? `${fmt(a.clinic_routes)} have an any-site drive. ${fmt(a.accredited_routes)} have both. ${fmt(total-a.clinic_routes)} have neither.` : 'No qualifying starting points are available here in this layer.'
  openDialog('Data sources',
    `<p class="trace-context"><strong>${clean(label)}</strong> · ${clean(meta.snapshot)} · ${anchor('./data/manifest.json','Snapshot '+meta.version)}</p>
    <h3>${name}</h3><p>${origin}</p>${ids.length ? '<div id="origins"><p role="status">Loading local publishers…</p></div>' : ''}
    <h3>Clinic locations and roads</h3><p>We compared ${fmt(meta.sites)} eligible ACHA locations with the ${fmt(meta.accredited)} individually accredited sites. Routes use the study’s OpenStreetMap extracts from Geofabrik.</p>
    <p>${anchor('https://www.achaheart.org/your-heart/resources/clinic-directory/','ACHA directory')} · ${list('clinics.csv','Study locations')} · ${list('road_extracts.csv','Road snapshots')}</p>
    <h3>Route coverage</h3><p>${result}</p>
    <p>${anchor('./data/'+file+'.json',z?'State ZIP results':'Results file')} · ${list('credits.csv','Credits and terms')}${grid||housing?'':' · '+list('validation.csv','Parcel checks')}</p>
    <p><button class="jump" data-section="journey">Follow this calculation</button> · <button class="jump" data-section="files">Open downloads and feeds</button></p>`,'sources')
  if (!ids.length) return
  const target = $('origins')
  try {
    register ??= publishers(meta,get).catch(err=>{register=null; throw err})
    const sources = await register
    if (!target.isConnected) return
    const items = ids.map(id=>{
      const s = sources.get(id)
      if (!s) return `<p>Source ${clean(id)} · ${list('sources.csv','Check the publisher register')}</p>`
      const url = /^https?:\/\//.test(s.item_url) ? anchor(s.item_url,'Publisher page')+' · ' : ''
      const publisher = String(s.publisher_or_account || '')
      const title = [publisher.includes('@') ? '' : publisher,s.source_name].filter(Boolean).join(' · ')
      const details = [s.origin,s.item_modified_utc ? 'Source modified '+s.item_modified_utc : ''].filter(Boolean).join(' · ')
      return `<details class="publisher"><summary>${clean(id+' · '+title)}</summary><p>${clean(details)}</p>
        <p>${url}${list('credits.csv','Credits and terms')}</p><b>Selection rule</b>
        ${[s.fields,s.query_filter,s.eligible_sql].filter(Boolean).map(rule=>'<code>'+clean(rule)+'</code>').join('')||'<p>See the exact filters file.</p>'}</details>`
    }).join('')
    target.innerHTML = ids.length>3 ? `<details class="publisher"><summary>Inspect ${fmt(ids.length)} local sources</summary>${items}</details>` : items
  } catch {
    if (target.isConnected) target.innerHTML = '<p>Publisher details could not load. '+list('sources.csv','Open the source register')+'</p>'
  }
}


export function setupTours({housing,openDialog,feeds,exportOptions,getState,fmt,states,meta,position,go,message}){
 const tour=$('tour'),coach=$('coach'),halo=$('halo')
 let before,flow=[],at=0,epoch=0,anchor,startingURL,scroll,model
 const example=(type,title,desc,symbol)=>'<button class="example" data-example="'+type+'"><span class="exampleIcon">'+symbol+'</span><span><b>'+title+'</b><small>'+desc+'</small></span><span aria-hidden="true">›</span></button>'
 $('guide').onclick=()=>{
  openDialog('How Tos','<h3 class="guideTitle">Guided examples</h3><p>Follow a real ZIP area through the map. Exit at any step to return to your view.</p>'+
   example('compare','Compare two drives','Annandale, VA · Find the extra time to an accredited center and trace the result to its sources.','01')+
   (housing?example('weight','Read a housing estimate','Brenham, TX · See how blocks are weighted, check missing routes and export the result.','02'):'')+
   (meta.estimates?(housing?
    '<a class="example" target="_blank" rel="noopener" href="./?basis=parcels&amp;example=estimate#TX/77833"><span class="exampleIcon">03</span><span><b>Explore a ZIP without parcels</b><small>Texas · Inspect a grid estimate in the parcel layer. Opens in a new tab.</small></span><span aria-hidden="true">↗</span></a>':
    example('estimate','Explore a ZIP without parcels','Texas · See how grid cells become an estimate and check for missing drives.','02')):'')+
   '<div class="referenceLinks"><button class="jump" data-trace>Explain my current result</button><button class="jump" data-section="sources">Sources for this view</button></div>','examples')
  $('dialogContent').querySelectorAll('[data-example]').forEach(b=>b.onclick=()=>{
   const type=b.dataset.example
   $('dialog').close()
   start(type)
  })
 }
 const urls=new URL(location.href)
 if(meta.estimates&&urls.searchParams.get('example')==='estimate'&&!housing){
  urls.searchParams.delete('example');history.replaceState({},'',urls)
  window.addEventListener('atlas-ready',()=>start('estimate'),{once:true})
 }
 function lesson(st,z,selector,title,body,metric='minutes',active='accredited'){
  return {st,z,selector,title,body,metric,active}
 }
 async function start(kind){
  before=position();startingURL=location.href;scroll=window.scrollY
  const token=++epoch
  try{
   if(kind==='compare'){
    const number=housing?'housing units':'parcel records'
    flow=[
     lesson('VA','','#basisHelp','Check coverage first',r=>'Virginia has '+fmt(r.records)+' '+number+' across '+fmt(r.covered_areas)+' of '+fmt(r.area_count)+' ZIP areas. '+(housing?'Each block contributes its full housing count.':'Even one qualifying parcel counts toward ZIP reach.'+(meta.estimates?' Dotted estimates stay out of this total.':''))),
     lesson('VA','22003','#map','Zoom to Annandale',r=>'Search for 22003 or choose it on the map. These colors show the fastest drive to any listed ACHA site. In this ZIP area the median is '+fmt(r.median_clinic_minutes)+' minutes.','minutes','clinic'),
     lesson('VA','22003','.stats','Compare the two destinations',r=>'The accredited-center median is '+fmt(r.median_accredited_minutes)+' minutes. Both use the fastest connected route for each origin. The mileage shown follows that same route.'),
     lesson('VA','22003','.extra','Calculate the difference first',r=>'For each of the '+fmt(r.accredited_routes)+' '+number+' with both routes, subtract its any-site time from its accredited time. Those differences have a median of '+fmt(r.median_extra_minutes)+' minutes. Subtracting area medians can give a different answer.','extra'),
     lesson('VA','22003','.detailHead','Follow the evidence',()=>housing?'Open the Census file list and see which block counts and network files support the estimate.':'Open the local publisher records to see which fields qualified a parcel and how the results were checked.','extra')
    ]
   }else if(kind==='weight'){
    flow=[
     lesson('TX','77833','#basisHelp','Count homes in each block',r=>'In ZIP area 77833, '+fmt(r.blocks_with_housing)+' block points represent '+fmt(r.records)+' housing units. A drive from a block with 40 units contributes 40 times as much as a drive from a block with one.'),
     lesson('TX','77833','.coverage','Check which drives are possible',r=>fmt(r.accredited_routes)+' units have both drives. '+fmt(r.records-r.accredited_routes)+' have no route to an accredited center in the model. We leave those units out of the drive-time median.','missing'),
     lesson('TX','77833','.stats','Read the median',r=>'The median accredited drive is '+fmt(r.median_accredited_minutes)+' minutes. Half the housing units with a route are at or below this time. The mileage follows the fastest route for each block.'),
     lesson('TX','77833','#export','Keep a copy',()=> 'Open Exports and choose Selected area for this ZIP. The CSV and JSON files include the housing count, paired routes, both drive times and the snapshot version.')
    ]
   }else{
    const [,parcel,rows]=await getState('TX')
    if(token!==epoch)return
    const covered=new Set(parcel.map(p=>p.zcta))
    const available=rows?.filter(r=>r.accredited_routes>=20&&r.clinic_routes<r.sample_cells&&!covered.has(r.zcta))
    const selected=available?.find(r=>r.zcta==='77833')||available?.[0]
    if(!selected)throw Error('No example')
    const z=selected.zcta
    flow=[
     lesson('TX','','#gapOption','Fill only the gaps',()=>fmt(meta.estimates.by_state?.TX?.with_drive??rows.filter(r=>r.clinic_routes).length)+' Texas ZIP areas have an estimated drive despite having no parcel records. Switch off this control at any time to see only parcel data.'),
     lesson('TX',z,'#map','Find a dotted ZIP area',r=>'Look at '+z+' in '+(r.place||r.state)+'. The dots mark an estimate. The color uses the same drive-time scale as the surrounding ZIP areas.'),
     lesson('TX',z,'.sampleNote','Give each cell one vote',r=>fmt(r.source_blocks)+' Census block points with housing fall in '+fmt(r.sample_cells)+' cells. Each cell covers 1 km². We take the block point nearest its center, regardless of how many housing units it contains.'),
     lesson('TX',z,'.coverage','Check the sample',r=>fmt(r.no_road_300m)+' points are too far from a road and '+fmt(r.no_path)+' more lack a connected path. The '+fmt(r.accredited_routes)+' points with both drives determine the median extra time.','missing'),
     lesson('TX',z,'#export','Keep the samples separate',r=>'Export the ZIP summary for '+z+' or the filtered estimates. The file identifies the grid method and counts sampled cells. Parcel and Census tables are separate downloads.')
    ]
   }
   at=0;await step(0)
  }catch{message('This example is unavailable. Try another example or open Data sources.')}
 }
 function layout(){
  if(!tour.open||!anchor)return
  const w=document.documentElement.clientWidth,h=innerHeight
  const cw=coach.offsetWidth,ch=coach.offsetHeight
  let b=anchor.getBoundingClientRect()
  const side=w-b.right>cw+38||b.left>cw+38
  const targetY=side?(h-b.height)/2:Math.max(14,(h-ch-b.height-28)/2)
  window.scrollBy(0,Math.round(b.top-targetY))
  b=anchor.getBoundingClientRect()
  const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v))
  const top=side?clamp(b.top+(b.height-ch)/2,12,h-ch-12):b.bottom+ch+36<h?b.bottom+22:b.top>ch+36?b.top-ch-22:h-ch-12
  const left=side?(w-b.right>cw+38?b.right+22:b.left-cw-22):clamp(b.left+(b.width-cw)/2,12,w-cw-12)
  Object.assign(coach.style,{top:top+'px',left:left+'px'})
  Object.assign(halo.style,{top:b.top-6+'px',left:b.left-6+'px',width:b.width+12+'px',height:b.height+12+'px'})
 }
 async function step(i){
  const n=++epoch, item=flow[i]
  $('backStep').disabled=$('nextStep').disabled=true
  try{
   const r=await go(item)
   if(epoch!==n)return
   anchor=document.querySelector(item.selector)
   if(!anchor||!r)throw Error('Missing step')
   at=i;model=item
   $('stepCount').textContent='GUIDED EXAMPLE   /   '+(i+1)+' OF '+flow.length
   $('stepTitle').textContent=item.title
   $('stepBody').textContent=item.body(r)
   $('backStep').disabled=!i;$('nextStep').disabled=false
   $('nextStep').textContent=i===flow.length-1?(item.selector==='#export'?'Open exports':'See sources'):'Next'
   if(!tour.open)tour.showModal()
   $('nextStep').focus({preventScroll:true});$('coach').scrollTop=0;layout()
  }catch{if(epoch!==n)return;await finish(false);message('Unable to load the example. Please try again.')}
 }
 async function finish(keep){
  ++epoch;anchor=null;tour.close()
  if(keep){
   const u=new URL(startingURL)
   u.searchParams.delete('gaps');u.searchParams.set('metric',model.metric);u.searchParams.set('destination',model.active)
   u.hash=model.st+'/'+model.z;history.pushState({},'',u)
   window.scrollTo(0,0)
   if(model.selector==='#export')exportOptions()
   else feeds()
  }else{
   try{await go(before)}catch{message('The previous view could not be restored. Please select your area again.')}
   window.scrollTo(0,scroll)
   $('guide').focus({preventScroll:true})
  }
 }
 $('leave').onclick=()=>finish(false)
 tour.oncancel=e=>{e.preventDefault();finish(false)}
 $('backStep').onclick=()=>step(at-1)
 $('nextStep').onclick=()=>at+1<flow.length?step(at+1):finish(true)
 tour.onkeydown=e=>{
  if(e.key==='ArrowRight')$('nextStep').click()
  if(e.key==='ArrowLeft')$('backStep').click()
 }
 window.addEventListener('resize',layout)
 return $('guide').onclick
}
