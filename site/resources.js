// Share one published article between the map and its printable, linkable page.
export async function openMethods(openDialog,meta){
 openDialog('Methodology',`<div class="articleIntro"><span>From source records to drive times</span>
  <a href="./methodology.html" target="_blank" rel="noopener">Open full page ↗</a></div>
  <div id="methodHost"><p role="status">Loading the methodology…</p></div>`,'methods')
 const host=document.getElementById('methodHost')
 try{
  const response=await fetch('./methodology.html')
  if(!response.ok)throw Error('Missing methodology')
  const doc=new DOMParser().parseFromString(await response.text(),'text/html')
  const article=doc.querySelector('[data-methodology]')
  if(!article)throw Error('Invalid methodology')
  if(!host.isConnected)return
  if(!meta.estimates)article.querySelector('[data-grid-method]')?.remove()
  for(const link of article.querySelectorAll('a')){
   const href=link.getAttribute('href')
   if(href.startsWith('#')){
    link.onclick=e=>{
     e.preventDefault()
     const heading=article.querySelector(href+' h2')
     if(!heading)return
     heading.tabIndex=-1
     heading.focus({preventScroll:true})
     heading.scrollIntoView({block:'start'})
    }
   }else{
    link.target='_blank'
    link.rel='noopener'
   }
  }
  host.replaceChildren(article)
 }catch{
  host.textContent='The article could not load here. Use the full-page link above to try again.'
 }
}

export function showExports(c,openDialog,{anchor,clean,fmt,states,tbl,isGrid,row}){
 const {meta,st,basis}=c
 const grids=tbl.filter(isGrid).length,housing=basis==='housing'
 const layer={housing:'Census housing units',parcel:'Residential parcels',grid:'ZIP estimate'}[basis]
 const download=(title,id)=>row(title,`<button data-file="${id}">CSV</button><button data-file="${id==='one'?'json':id+'-json'}">JSON</button>`)
 const file=(path,label='CSV')=>anchor('./data/'+path,label,true)
 const json=path=>file(path,'JSON')+`<button data-copy="./data/${path}">Copy URL</button>`
 const feed=(title,path)=>row(title,file(path+'.csv')+json(path+'.json'))
 const group=(title,body)=>`<details class="method-item fileBlock"><summary>${title}</summary>${body}<div role="status"></div></details>`
 const options=Object.keys(states).sort((a,b)=>states[a].state_name.localeCompare(states[b].state_name)).map(k=>
  `<option value="${clean(k)}"${st===k?' selected':''}>${clean(states[k].state_name)}</option>`).join('')
 const zipLinks=state=>feed('Census housing units','housing/zip/'+state)+feed('Residential parcels','zip/'+state)+
  (meta.estimates?row('ZIP estimates',json('estimates/zip/'+state+'.json')):'')
 const summaries=(title,dir)=>group(title,feed('United States',dir+'national')+feed('States and D.C.',dir+'states')+
  row('All ZIP areas',file(dir+'zip_areas.csv')))
 openDialog('Comprehensive exports',`
  <div class="downloadBox"><div><h3>Full public dataset</h3>
  <p>${clean(meta.snapshot)} · All summary tables, source registers, checks, file guide and citation. Each layer has its own tables.</p></div>
  <a class="strongButton" href="./HeartAccess-data.zip" download>Download ZIP</a></div>
  <h3>This view</h3><p class="subContext">${clean(c.label)} · ${layer}</p>
  ${c.row?download('Selected area','one'):'<p>No result is available in this layer for the selected area.</p>'}
  ${tbl.length>grids?download('Filtered '+(housing?'housing':'parcel')+' table · '+fmt(tbl.length-grids)+' rows','table'):''}
  ${grids?download('Filtered ZIP estimates · '+fmt(grids)+' rows','grid'):''}
  <p class="fileHint">Filtered exports include all pages in the current sort order. Keep ZIP codes as text to preserve leading zeros. Blank values mean a measure is unavailable.</p>
  <h3>Tables and data feeds</h3>
  ${group('ZIP areas for one state',`<label class="exportState">State or district<select id="exportState">${options}</select></label><div id="stateFiles"></div>`)}
  ${summaries('Census housing units','housing/')}
  ${summaries('Residential parcels','')}
  ${meta.estimates?group('ZIP estimates',`<p>Each sampled cell counts once. Keep estimates separate from the parcel and Census totals.</p>`+
   row('All ZIP estimates',file('estimates/zip_areas.csv'))+row('ZIP index',json('estimates/index.json'))+row('Method and counts',json('estimates/method.json'))):''}
  ${group('County coverage and changes',row('County parcel summaries',file('counties.csv'))+
   row('All counties and their status',file('county_coverage.csv'))+row('State coverage',json('coverage.json'))+row('Changes by state',file('changes.csv')))}
  ${group('Clinics, roads and Census sources',row('ACHA directory, including exclusions',file('clinics.csv'))+
   row('Eligible clinic locations',json('clinics.json'))+row('Road extracts and dates',file('road_extracts.csv'))+row('Census block files',file('housing/sources.csv')))}
  ${group('Parcel sources, selection and validation',row('Contributing sources',file('sources.csv'))+row('Field mappings and selection rules',file('selection.csv'))+
   row('Validation checks',file('validation.csv'))+row('OpenAddresses candidate catalog',file('openaddresses_parcel_catalog.csv'))+
   '<p class="fileHint">The catalog includes candidates outside the study. Publisher terms vary.</p>')}
  ${group('Release files and attribution',row('Source credits and license terms',file('credits.csv'))+row('OpenAddresses and Basesheet licenses',file('OpenAddresses-LICENSE.txt','OpenAddresses')+file('Basesheet-LICENSE.txt','Basesheet'))+
   (meta.references?row('Source lookup',json('references.json')):'')+row('Map release manifest',json('manifest.json')))}
  <p class="fileHint">Feed URLs track the release currently on the site. Keep the ZIP and its checksums to preserve this snapshot.</p>
  <div class="referenceLinks"><button class="jump" data-section="cite">Cite this view</button><button class="jump" data-section="methods">Read the methodology</button></div>`,'files')
 const selector=document.getElementById('exportState')
 selector.onchange=()=>{
  if(Object.hasOwn(states,selector.value)){
   document.getElementById('stateFiles').innerHTML=zipLinks(selector.value)
   selector.closest('.fileBlock').querySelector('[role=status]').replaceChildren()
  }
 }
 selector.onchange()
}
