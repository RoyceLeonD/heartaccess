export function mountReview({name,base,general,reveal,placeholder}){
  const host=document.createElement('aside')
  host.setAttribute('aria-label',name+' review')
  const root=host.attachShadow({mode:'open'})
  root.innerHTML=`<style>
  :host{position:fixed;bottom:max(12px,env(safe-area-inset-bottom));right:12px;z-index:2147483646;font:14px/1.45 system-ui;color:#edf6ff;text-align:left}
  [hidden]{display:none!important}
  section,nav,output{background:#101b28;border:1px solid #374855;border-radius:16px;box-shadow:0 8px 32px #00152638}
  nav,header,footer,button{display:flex;align-items:center;gap:6px}
  nav{padding:5px;gap:2px;width:max-content;margin-left:auto}
  section{padding:15px;width:min(360px,calc(100vw - 56px));margin-bottom:8px;max-height:calc(100dvh - 176px);overflow:auto;overscroll-behavior:contain}
  header,footer{justify-content:space-between}
  header{font-size:16px;margin-bottom:10px}
  button,textarea,select{font:inherit;color:inherit;border:none;border-radius:10px;background:#253646;padding:9px;cursor:pointer}
  button{font-weight:600}nav button{background:none}
  button:hover,button[aria-pressed=true],#send{background:#91efda;color:#063831}
  button:disabled{opacity:.45}
  textarea{width:100%;box-sizing:border-box;resize:vertical;margin:10px 0;cursor:text}
  textarea::placeholder{color:#afc1cf}
  small,output{color:#bdd1df;font-size:12px}
  output{display:block;padding:9px 13px;margin-bottom:7px;max-width:calc(100vw - 56px);width:fit-content;margin-left:auto}
  output:empty{display:none}
  #chips,.targets{display:flex;gap:5px;flex-wrap:wrap}
  #chips button,.targets button{font:12px monospace;color:#94f1dd;background:#19383d;overflow-wrap:anywhere;max-width:100%}
  article{border-top:1px solid #34495a;padding:12px 0}
  p{white-space:pre-wrap;overflow-wrap:anywhere;margin:4px 0 10px}
  .reply{margin-left:12px;border-left:2px solid #416171;padding-left:10px}
  @media(max-width:410px){nav button{font-size:12px;padding:9px 6px}nav svg{display:none}}
  </style>
  <output role="status"></output>
  <section hidden id="compose"><header><b>New comment</b><button aria-label="Close composer">×</button></header>
  <div id="chips"></div><textarea rows="4" aria-label="Comment" maxlength="2000"></textarea>
  <footer><select aria-label="Audience"><option value="feedback">Private to owner</option><option value="threads">All reviewers</option></select><button id="send">Send</button></footer></section>
  <section hidden id="feed"><header><b>Reviewer discussion</b><button id="refresh">Refresh</button><button aria-label="Close feedback">×</button></header>
  <small>Shared with signed-in reviewers · Latest 30 threads</small><div id="list"></div></section>
  <nav aria-label="Review"><button id="pick"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M20 4C11 6 7 11 5.5 17.5"/><path d="M4 20c2-6 6-9 13-10"/><path d="M14 5c2.5 1 3.5 2.5 4 6"/></svg>Mark Up</button><button id="cart"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M4 5h2l1.5 11a1.5 1.5 0 0 0 1.5 1.3h8a1.5 1.5 0 0 0 1.5-1.2L20 8H7"/><circle cx="9.5" cy="20" r="1.1" fill="currentColor" stroke="none"/><circle cx="17.5" cy="20" r="1.1" fill="currentColor" stroke="none"/></svg>Comment <span>0</span></button><button id="feedback"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M6 9a6 6 0 0 1 12 0c0 5 2 6 2 6H4s2-1 2-6z"/><path d="M10.5 19a1.8 1.8 0 0 0 3 0"/></svg>Feedback</button><form method="post"><button>Sign out</button></form></nav>`
  const $=s=>root.querySelector(s)
  $('form').action=base+'/logout'
  document.body.append(host)
  const pick=$('#pick'),cart=$('#cart'),feed=$('#feed'),compose=$('#compose'),note=$('textarea'),status=$('output'),audience=$('select'),send=$('#send')
  note.placeholder=placeholder
  const ids=new Set()
  let selecting=false,highlight,reply=null,busy=false
  const button=(text,action)=>{
    const b=document.createElement('button')
    b.textContent=text
    b.onclick=action
    return b
  }
  function ready(){send.disabled=busy||!note.value.trim()}
  function render(){
    $('span').textContent=ids.size
    $('#chips').replaceChildren()
    if(reply)$('#chips').append(button('Reply to '+reply.reviewer+' ×',()=>{reply=null;audience.value='feedback';render()}))
    else for(const id of ids)$('#chips').append(button(id+' ×',()=>{ids.delete(id);render()}))
    if(!reply&&!ids.size)$('#chips').textContent='General comment · Mark Up to select objects'
    audience.disabled=!!reply||busy
    $('b').textContent=reply?'Reply to thread':'New comment'
    ready()
  }
  function open(panel){
    if(busy)return
    selecting=panel===pick
    highlight?.cancel()
    compose.hidden=panel!==compose
    feed.hidden=panel!==feed
    pick.setAttribute('aria-pressed',selecting)
    cart.setAttribute('aria-pressed',!compose.hidden)
    $('#feedback').setAttribute('aria-pressed',!feed.hidden)
    status.textContent=selecting?'Pick up to 8 objects · Esc to finish':''
    render()
    if(panel===compose)note.focus()
    if(panel===feed)refresh()
  }
  pick.onclick=()=>{if(reply){status.textContent='Finish or cancel your reply first.';return}open(selecting?compose:pick)}
  cart.onclick=()=>open(compose.hidden?compose:null)
  $('#feedback').onclick=()=>open(feed.hidden?feed:null)
  for(const b of root.querySelectorAll('[aria-label^="Close"]'))b.onclick=()=>open(null)
  note.oninput=ready
  document.addEventListener('keydown',e=>{
    if(selecting&&e.target!==host&&['Enter',' '].includes(e.key)&&candidate(e.target)){
      e.preventDefault()
      e.stopImmediatePropagation()
      e.target.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true}))
      return
    }
    if(e.key==='Escape')open(selecting&&ids.size?compose:null)
    if(!compose.hidden&&(e.ctrlKey||e.metaKey)&&e.key==='Enter')send.click()
  },true)
  function candidate(el){
    const node=el.closest('[data-review-id],[id]')
    if(el.closest('[data-id],[data-cl],[data-area]')&&!node?.dataset.reviewId)return
    const id=node?.dataset.reviewId||node?.id
    if(node&&/^[A-Za-z][\w-]{0,79}$/.test(id))return {node,id}
  }
  function mark(node,duration){
    highlight?.cancel()
    const style=node instanceof SVGElement?{stroke:'#ff642e',strokeWidth:'4px',fill:'#ffbb61'}:{outline:'3px solid #f56935'}
    highlight=node.animate([style,style],{duration,fill:duration===1?'forwards':'none'})
  }
  document.addEventListener('pointermove',e=>{
    if(!selecting||e.target===host)return
    const item=candidate(e.target)
    highlight?.cancel()
    if(item){mark(item.node,1);status.textContent=item.id+' · Click to add or remove'}
  },true)
  document.addEventListener('click',e=>{
    if(!selecting||e.target===host)return
    e.preventDefault()
    e.stopImmediatePropagation()
    const item=candidate(e.target)
    if(!item){status.textContent='Choose a labeled object';return}
    const {id}=item
    if(ids.delete(id))status.textContent='Removed '+id
    else if(ids.size<8){ids.add(id);status.textContent=id+' added · Open Comment to write'}
    else status.textContent='8 selected · Open Comment to remove one'
    render()
  },true)
  async function refresh(){
    const list=$('#list')
    try{
      const res=await fetch(base+'/threads',{cache:'no-store'})
      if(!res.ok)throw Error()
      const {comments}=await res.json()
      list.textContent=comments.length?'':'No shared comments yet.'
      const roots=comments.filter(c=>!c.parent)
      const latest=new Map(comments.map((c,i)=>[c.parent||c.receipt,i]))
      for(const entry of roots.sort((a,b)=>latest.get(b.receipt)-latest.get(a.receipt))){
        const article=document.createElement('article')
        const targets=document.createElement('div')
        targets.className='targets'
        for(const id of entry.target.split(',')){
          targets.append(button(id,async()=>{
            open(null)
            const el=await reveal(id)
            if(!el){status.textContent='Target unavailable · '+id;return}
            el.scrollIntoView({block:'center'})
            mark(el,3500)
            status.textContent='Viewing '+id
          }))
        }
        article.append(targets)
        for(const c of [entry,...comments.filter(c=>c.parent===entry.receipt)]){
          const row=document.createElement('div'),meta=document.createElement('small'),body=document.createElement('p')
          if(c.parent)row.className='reply'
          meta.textContent=c.reviewer+' · '+new Date(c.submitted).toLocaleString()
          body.textContent=c.note
          row.append(meta,body)
          article.append(row)
        }
        article.append(button('Reply',()=>{
          if(note.value||ids.size){status.textContent='Finish your draft in Comment first.';return}
          reply=entry
          audience.value='threads'
          open(compose)
        }))
        list.append(article)
      }
    }catch{list.textContent='Discussion unavailable. Try Refresh or sign in again.'}
  }
  $('#refresh').onclick=refresh
  send.onclick=async()=>{
    const shared=audience.value==='threads'
    busy=note.disabled=audience.disabled=true
    compose.inert=true
    ready()
    try{
      const res=await fetch(base+'/'+audience.value,{method:'POST',headers:{'content-type':'application/json'},
        body:JSON.stringify({note:note.value,target:[...ids].join(',')||general,parent:reply?.receipt})})
      if(!res.ok)throw Error()
      const {receipt}=await res.json()
      ids.clear()
      reply=null
      note.value=''
      audience.value='feedback'
      busy=false
      open(shared?feed:null)
      status.textContent=(shared?'Shared':'Sent privately')+' · '+receipt.slice(0,8)
    }catch{status.textContent='Could not confirm submission. Draft retained.'}
    finally{compose.inert=busy=note.disabled=false;render()}
  }
  open(null)
}
