export function mountReview({name,base,general,reveal,placeholder}){
  const host=document.createElement('aside')
  host.style.cssText='margin:0;padding:0;border:0;background:none;width:auto;max-width:none;min-width:0;display:block;left:auto;top:auto;transform:none;position:fixed;right:12px;bottom:max(12px,env(safe-area-inset-bottom));z-index:2147483646'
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
  button,textarea{font:inherit;color:inherit;border:none;border-radius:10px;background:#253646;padding:9px;cursor:pointer}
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
  #boxes{position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:-1}
  .box{position:absolute;border:2px solid #ff713d;box-shadow:0 0 0 1px white,inset 0 0 0 1px white;border-radius:5px}
  .box i{position:absolute;top:-10px;left:-9px;background:#963710;color:white;font:bold 11px/19px system-ui;min-width:19px;text-align:center;border:1px solid white;border-radius:20px}
  #pick{border-radius:10px 3px 3px 10px}
  #cart{border-radius:3px 10px 10px 3px}
  #pick,#cart{background:#253646}
  #pick[aria-pressed=true],#cart[aria-expanded=true],#next{background:#91efda;color:#063831}
  #pick:hover,#cart:hover{outline:1px solid #91efda}
  #cart span{font:600 12px system-ui}
  #guide{width:min(300px,calc(100vw - 56px))}
  #guide p{margin:8px 0 14px}
  #guide header{margin:0}
  #guide small{color:#91efda}
  #send small{color:inherit}
  #chips:empty{display:none}
  @media(max-width:380px){nav button{font-size:12px;padding:10px 5px}}
  </style>
  <div id="boxes" aria-hidden="true"></div>
  <output role="status"></output>
  <section hidden id="guide" aria-label="Review guide" aria-live="polite">
    <header><small></small><button aria-label="Dismiss guide">×</button></header>
    <strong></strong><p></p><footer><button id="back">Back</button><button id="next">Next</button></footer>
  </section>
  <section hidden id="compose"><header><b>New comment</b><button aria-label="Close composer">×</button></header>
  <div id="chips"></div><textarea rows="3" aria-label="Comment" maxlength="2000"></textarea>
  <footer><small>Visible to all reviewers</small><button id="send" aria-label="Send" aria-keyshortcuts="Meta+Enter Control+Enter">Send <small></small></button></footer></section>
  <section hidden id="feed"><header><b>Reviewer discussion</b><button id="refresh">Refresh</button><button aria-label="Close feedback">×</button></header>
  <small>Shared with signed-in reviewers · Latest 30 threads</small><div id="list"></div></section>
  <nav aria-label="Review"><button id="pick" title="Toggle markup (M)" aria-keyshortcuts="M"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M20 4C11 6 7 11 5.5 17.5"/><path d="M4 20c2-6 6-9 13-10"/><path d="M14 5c2.5 1 3.5 2.5 4 6"/></svg>Mark Up</button><button id="cart" title="Comment (C)" aria-keyshortcuts="C" aria-controls="compose">Comment<span></span></button><button id="feedback"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M6 9a6 6 0 0 1 12 0c0 5 2 6 2 6H4s2-1 2-6z"/><path d="M10.5 19a1.8 1.8 0 0 0 3 0"/></svg>Feedback</button><button id="help" aria-label="Review guide" title="Review guide">?</button><form method="post"><button>Sign out</button></form></nav>`
  const $=s=>root.querySelector(s)
  $('form').action=base+'/logout'
  document.body.append(host)
  const pick=$('#pick'),cart=$('#cart'),feed=$('#feed'),compose=$('#compose'),note=$('textarea'),status=$('output'),send=$('#send')
  note.placeholder=placeholder
  const ids=new Map()
  const guide=$('#guide')
  const shortcut=/Mac|iPhone|iPad/.test(navigator.platform)?'⌘ Enter':'Ctrl Enter'
  $('#send small').textContent=shortcut
  const steps=[
    ['Mark a spot','Press M or tap Mark Up. Select up to eight objects. Each gets a numbered box. Select it again to remove it.'],
    ['Write a comment','Press C or tap Comment and start typing. Close the popup to see more of the map. Your draft and boxes stay until you send or remove them.'],
    ['Share with reviewers','Press '+shortcut+' or tap Send. Open Feedback to see responses and revisit marked objects. Press Esc to close the popup or leave markup.']
  ]
  let step=0,selecting=false,highlight,reply=null,busy=false,frame=0
  const guideKey='dx-review-guide-v2:'+name
  function teach(i){
    if(i===steps.length){dismiss();return}
    step=i
    guide.hidden=false
    $('#guide small').textContent='QUICK TOUR  ·  '+(i+1)+' / '+steps.length
    $('#guide strong').textContent=steps[i][0]
    $('#guide p').textContent=steps[i][1]
    $('#next').textContent=i===steps.length-1?'Done':'Next'
    $('#back').textContent=i?'Back':'Skip'
  }
  function dismiss(){
    guide.hidden=true
    try{localStorage.setItem(guideKey,'seen')}catch{}
  }
  $('#next').onclick=()=>teach(step+1)
  $('#back').onclick=()=>step?teach(step-1):dismiss()
  $('#guide header button').onclick=dismiss
  $('#help').onclick=()=>{if(guide.hidden){open(null);teach(0)}else dismiss()}
  // Follow the selected element through pan, zoom and re-render. Only measure
  // active boxes. Re-resolve by the domain key when the host replaces a node.
  function draw(){
    frame=0
    let n=0
    for(const [id,item] of ids){
      const {box}=item
      n++
      if(!item.node?.isConnected || (item.node.dataset.reviewId||item.node.id)!==id){
        item.node=document.querySelector('[data-review-id="'+id+'"]')||document.getElementById(id)
      }
      const rect=item.node?.getBoundingClientRect()
      box.hidden=!rect||!rect.width||!rect.height
      if(box.hidden)continue
      const {left,top,width,height}=rect
      const style='left:'+(left-4)+'px;top:'+(top-4)+'px;width:'+(width+4)+'px;height:'+(height+4)+'px'
      if(style!==item.style){box.style.cssText=style;item.style=style}
      if(box.firstChild.textContent!==String(n))box.firstChild.textContent=n
    }
    if(ids.size)frame=requestAnimationFrame(draw)
  }
  function remove(id){
    ids.get(id).box.remove()
    ids.delete(id)
  }
  function add({node,id}){
    const box=document.createElement('div')
    box.className='box'
    box.append(document.createElement('i'))
    $('#boxes').append(box)
    ids.set(id,{node,box})
    if(!frame)draw()
  }
  const button=(text,action)=>{
    const b=document.createElement('button')
    b.textContent=text
    b.onclick=action
    return b
  }
  function ready(){send.disabled=busy||!note.value.trim()}
  function render(){
    $('#cart span').textContent=ids.size||''
    $('#chips').replaceChildren()
    if(reply)$('#chips').append(button('Reply to '+reply.reviewer+' ×',()=>{reply=null;render()}))
    let i=0
    for(const id of ids.keys())$('#chips').append(button(++i+' · '+id+' ×',()=>{remove(id);render();note.focus()}))
    $('b').textContent=reply?'Reply to thread':'New comment'
    ready()
  }
  function toggle(on){
    if(busy||reply)return
    selecting=on
    highlight?.cancel()
    pick.setAttribute('aria-pressed',on)
    status.textContent=on?'Select objects · M to stop':''
  }
  function open(panel){
    if(busy)return
    if(!guide.hidden)dismiss()
    highlight?.cancel()
    if(panel!==compose)note.blur()
    compose.hidden=panel!==compose
    feed.hidden=panel!==feed
    cart.setAttribute('aria-expanded',!compose.hidden)
    $('#feedback').setAttribute('aria-pressed',!feed.hidden)
    status.textContent=''
    render()
    if(panel===compose){note.focus({preventScroll:true});note.select()}
    if(panel===feed){toggle(false);refresh()}
  }
  pick.onclick=()=>{
    if(reply){status.textContent='Finish or cancel your reply first.';return}
    if(!guide.hidden)dismiss()
    if(!feed.hidden)open(null)
    toggle(!selecting)
  }
  cart.onclick=()=>open(compose.hidden?compose:null)
  $('#feedback').onclick=()=>open(feed.hidden?feed:null)
  for(const b of root.querySelectorAll('[aria-label^="Close"]'))b.onclick=()=>open(null)
  note.oninput=ready
  document.addEventListener('keydown',e=>{
    if(busy||e.defaultPrevented||e.isComposing||e.repeat||document.querySelector('dialog[open]'))return
    const el=e.composedPath()[0]
    const typing=el.isContentEditable||el.closest?.('input,textarea,select,[role="textbox"]')
    const plain=!e.ctrlKey&&!e.metaKey&&!e.altKey&&!e.shiftKey
    let action
    if(el===note&&(e.ctrlKey||e.metaKey)&&e.key==='Enter')action=()=>send.click()
    else if(e.key==='Escape'&&(!typing||el===note)){
      if(!guide.hidden)action=dismiss
      else if(!compose.hidden||!feed.hidden)action=()=>open(null)
      else if(selecting)action=()=>toggle(false)
    }else if(plain&&!typing){
      if(e.key==='m')action=()=>pick.click()
      else if(e.key==='c')action=()=>open(compose)
      else if(selecting&&e.target!==host&&['Enter',' '].includes(e.key)&&candidate(e.target))
        action=()=>e.target.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true}))
    }
    if(action){e.preventDefault();e.stopImmediatePropagation();action()}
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
    highlight?.cancel()
    if(ids.has(id)){remove(id);status.textContent='Removed '+id}
    else if(ids.size<8){add(item);status.textContent=id+' added · C to comment'}
    else status.textContent='8 selected · Remove one to add another'
    render()
    if(!compose.hidden)note.focus({preventScroll:true})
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
          open(compose)
        }))
        list.append(article)
      }
    }catch{list.textContent='Discussion unavailable. Try Refresh or sign in again.'}
  }
  $('#refresh').onclick=refresh
  send.onclick=async()=>{
    toggle(false)
    busy=note.disabled=true
    compose.inert=true
    ready()
    try{
      const res=await fetch(base+'/threads',{method:'POST',headers:{'content-type':'application/json'},
        body:JSON.stringify({note:note.value,target:[...ids.keys()].join(',')||general,parent:reply?.receipt})})
      if(!res.ok)throw Error()
      if(!(await res.json()).receipt)throw Error()
      for(const id of ids.keys())remove(id)
      reply=null
      note.value=''
      busy=false
      open(null)
      status.textContent='Shared with reviewers · Open Feedback to view'
    }catch{status.textContent='Could not confirm submission. Draft retained.'}
    finally{compose.inert=busy=note.disabled=false;render()}
  }
  open(null)
  toggle(false)
  try{if(!localStorage.getItem(guideKey))teach(0)}catch{}
}
