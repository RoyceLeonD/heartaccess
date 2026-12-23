import {mountReview} from './dx-review.js'

// The atlas replaces SVG children on navigation and zoom. Never persist DOM order.
function stamp(root){
  const state=location.hash.slice(1).split('/')[0]
  for(const el of root.querySelectorAll('[data-id], [data-cl], [data-area], [id]')){
    const key=el.dataset.id||el.dataset.area||el.id.slice(1)
    if(el.dataset.cl) el.dataset.reviewId='clinic-'+state+'-'+el.dataset.cl
    else if(/^[A-Z]{2}$/.test(key))el.dataset.reviewId='state-'+key
    else if(/^\d{5}$/.test(key))el.dataset.reviewId='zip-'+state+'-'+key
  }
}
const observer=new MutationObserver(records=>{for(const root of new Set(records.map(r=>r.target)))stamp(root)})
for(const id of ['regions','labels','sites','tbody']){
  const root=document.getElementById(id)
  observer.observe(root,{childList:true})
  stamp(root)
}

async function reveal(id){
  if(id==='atlas')return document.getElementById('map')
  const match=/^(state|zip|clinic)-([A-Z]{2})(?:-(\d+))?$/.exec(id)
  if(!match)return document.getElementById(id)
  const [,kind,state,key]=match
  const hash=kind==='state'?'#US':'#'+state+(kind==='zip'?'/'+key:'')
  if(location.hash!==hash)location.hash=hash
  const pins=document.getElementById('showclinics')
  for(let i=0;i<60;i++){
    await new Promise(resolve=>setTimeout(resolve,100))
    if(kind==='clinic'&&!pins.checked)pins.click()
    const el=document.querySelector('#map [data-review-id="'+id+'"]')
    if(el&&document.getElementById('loading').hidden)return el
  }
}
mountReview({name:'HeartAccess',base:'/admin',general:'atlas',reveal,
  placeholder:'What should change? Omit personal health details.'})
