// Only include public map controls in a reference. Never include search text or coordinates.
const site='https://heartaccess.org/'
export const repository='https://github.com/RoyceLeonD/heartaccess'
const title='HeartAccess: U.S. driving access to adult congenital heart care'
const num=n=>Number(n).toLocaleString('en-US',{maximumFractionDigits:3})
const text=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const layerName={housing:'2020 Census housing units',parcel:'Residential parcels',grid:'Equal-area grid estimate'}
const singular={housing:'housing units',parcel:'parcel records',grid:'sampled cells'}
export function mapLink({st,z,basis,gaps,metric,active}){
  const url=new URL(site)
  url.searchParams.set('basis',basis==='grid'?'grid':basis==='housing'?'housing':'parcels')
  url.searchParams.set('destination',active)
  url.searchParams.set('metric',metric)
  if(basis!=='housing'&&!gaps) url.searchParams.set('gaps','off')
  url.hash=st+(z?'/'+z:'')
  return url.href
}

function evidence(c){
  const {basis,active,metric,row:r,measure}=c
  const n=(basis==='grid'?r?.sample_cells:r?.records)??0
  const paired=metric==='extra',missing=metric==='missing'
  const group=active==='clinic'?'any eligible ACHA site':'an individually accredited center'
  const subject=paired?'Median extra time for accreditation':measure.caption+' for '+group
  const v=r?.[measure.key]
  const value=v==null?'unavailable':num(v)+measure.unit
  const available=paired?r?.accredited_routes:r?.[active+'_routes']
  const count=available??0
  const units=singular[basis]
  let detail=n?num(count)+' of '+num(n)+' '+units+(paired?' with both drives':' with a route'):'No qualifying '+units
  if(missing&&n)detail=num(n-count)+' of '+num(n)+' '+units+' without a route'
  if(basis==='grid'&&count>0&&r.accredited_routes>0){
    if(r.accredited_routes<5)detail+='. Fewer than five paired routes'
    if(r.accredited_routes*2<n)detail+='. Paired coverage below 50%'
  }
  return {subject,value,detail}
}

export function citations(c,accessed=new Date().toISOString().slice(0,10)){
  const date=c.meta.snapshot,version=date.replaceAll('-','.'),year=date.slice(0,4)
  const id=c.meta.version, link=mapLink(c),layer=layerName[c.basis]
  const {subject,value,detail}=evidence(c)
  const full=`DSouza, Royce. (${year}). ${title} (Version ${version}) [Data set and interactive atlas]. ${site}`
  const note=`${layer}. ${subject}, ${value}. ${detail}. Data snapshot ${date} (${id}).`
  const page=`DSouza, Royce. (${year}). ${c.label}. In ${title} (Version ${version}). ${note} Accessed ${accessed}. ${link}`
  const key='HeartAccess'+date.replaceAll('-','')
  const item=(key,title,url,note,plain)=>{
    const safe=s=>s.replace(/[{}\r\n]/g,' ').replace(/([%&#_$])/g,'\\$1')
    const bib=`@misc{${key},
  author = {DSouza, Royce},
  title = {{${safe(title)}}},
  year = {${year}},
  version = {${version}},
  url = {${url}},
  urldate = {${accessed}},
  note = {${safe(note)}}
}`
    const ris=['TY  - DATA','AU  - DSouza, Royce','TI  - '+title,'PY  - '+year,
      'DA  - '+date.replaceAll('-','/'),'ET  - '+version,'N1  - '+note,'UR  - '+url,'Y2  - '+accessed.replaceAll('-','/'),'ER  - '].join('\r\n')+'\r\n'
    return {plain,bib,ris,url}
  }
  return {study:item(key,title,site,'Data set and interactive atlas. Snapshot '+id+'.',full),
    page:item(key+c.st+(c.z||'')+c.basis+c.active+c.metric,title+' — '+c.label+' • '+layer,link,note,page)}
}

export function saveText(name,body,mime='text/plain'){
  const url=URL.createObjectURL(new Blob([body],{type:mime+';charset=utf-8'}))
  const a=document.createElement('a')
  a.href=url;a.download=name;a.click()
  setTimeout(()=>URL.revokeObjectURL(url),3000)
}

export async function copyText(button,value){
  const status=button.closest('.refBlock,.fileBlock')?.querySelector('[role=status]')||document.querySelector('#copied')
  try{
    await navigator.clipboard.writeText(value)
    if(status)status.textContent=button.hasAttribute('data-copy')?'Link copied.':'Citation copied.'
  }catch{
    if(!status)return
    const box=document.createElement('textarea')
    box.readOnly=true;box.value=value;box.rows=3;box.setAttribute('aria-label','Select and copy')
    status.replaceChildren('Select and copy the text below.',box);box.focus();box.select()
  }
}

export function showCitations(c,openDialog){
  const refs=citations(c), folder=repository+'/blob/main/releases/'+c.meta.snapshot.replaceAll('-','.')
  const block=(key,label)=>`<section class="refBlock" data-cite-kind="${key}">
    <h3>${label}</h3><p class="refText">${text(refs[key].plain)}</p>
    <div class="refButtons"><button class="strongButton" data-format="plain">Copy citation</button>
    <button data-format="bib">BibTeX</button><button data-format="ris">RIS</button>
    <button data-copy="${text(refs[key].url)}">Copy link</button></div><div role="status"></div></section>`
  openDialog('Cite HeartAccess',`<div class="subContext">${text(c.label)} · ${layerName[c.basis]}</div>
    ${block('page','This page')}${block('study','The full study')}
    <h3>Sources and attribution</h3>
    <p>The study combines the Adult Congenital Heart Association directory, U.S. Census Bureau block and ZIP geography, local parcel publishers, and © OpenStreetMap contributors via Geofabrik. GeoNames supplies locality labels. OpenAddresses contributed to parcel discovery.</p>
    <div class="referenceLinks"><button class="jump" data-section="sources">Sources for this view</button>
    <a href="./data/credits.csv" download>All publisher credits</a><a href="${text(folder)}/manifest.json" target="_blank" rel="noopener">Release manifest</a>
    <a href="./methodology.html#sources" target="_blank" rel="noopener">Full references</a></div>`,'cite')
  for(const button of document.querySelectorAll('.refBlock [data-format]'))button.onclick=()=>{
    const format=button.dataset.format, kind=button.closest('[data-cite-kind]').dataset.citeKind
    const data=refs[kind][format]
    if(format==='plain')return copyText(button,data)
    const scope=kind==='study'?'Study':c.st+(c.z?'-'+c.z:'')+'-'+c.basis
    saveText('HeartAccess-'+scope+'-'+c.meta.snapshot+'.'+format,data,format==='ris'?'application/x-research-info-systems':'application/x-bibtex')
  }
}
