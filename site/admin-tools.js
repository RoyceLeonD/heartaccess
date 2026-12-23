const host = document.createElement('aside')
const panel = host.attachShadow({mode:'open'})
panel.innerHTML = `<style>
:host{position:fixed;right:20px;bottom:20px;z-index:2147483646}
section{font:14px/1.45 system-ui;background:#101822;color:#eef5fa;border:1px solid #334659;box-shadow:0 10px 36px #00142138;padding:16px;border-radius:14px;width:min(305px,calc(100vw - 76px))}
header,footer{display:flex;align-items:center;justify-content:space-between;gap:12px}
button,textarea{font:inherit;border-radius:7px;padding:8px 11px;border:1px solid #405261;background:#192734;color:white}
button{cursor:pointer;background:#94f1dd;color:#083932;font-weight:650}
button:disabled{opacity:.55}a{color:#94f1dd}
textarea{width:100%;box-sizing:border-box;margin:9px 0;resize:vertical}
output{display:block;margin-top:12px;color:#c3d6e2;overflow-wrap:anywhere}
</style><section><header><b>HeartAccess review</b><form action="/admin/logout" method="post"><button>Sign out</button></form></header>
<output role="status">Leave a general comment or select an element.</output>
<textarea rows="3" maxlength="2000" aria-label="Comment" placeholder="What should change? Omit personal health details."></textarea>
<footer><button id="pick">Select element</button><button id="send" disabled>Submit comment</button></footer></section>`
document.body.append(host)
const pick=panel.querySelector('#pick'), send=panel.querySelector('#send'), note=panel.querySelector('textarea'), status=panel.querySelector('output')
let selecting=false, target=null, highlight=null
function ready(){send.disabled=!note.value.trim() || selecting}
function toggle(value){
  selecting=value
  pick.textContent=value?'Cancel':'Select element'
  if(!value) highlight?.cancel()
  ready()
}
pick.onclick=()=>toggle(!selecting)
note.oninput=ready
const candidate=e=>e.target===host?null:e.target.closest('[id]')
document.addEventListener('pointermove',e=>{
  if(!selecting)return
  highlight?.cancel()
  const el=candidate(e)
  if(el) highlight=el.animate([{outline:'3px solid #008477'}],{duration:1,fill:'forwards'})
},true)
document.addEventListener('keydown',e=>{if(e.key==='Escape')toggle(false)})
document.addEventListener('click',e=>{
  if(!selecting || e.target===host)return
  e.preventDefault()
  e.stopImmediatePropagation()
  const el=candidate(e)
  if(!el || !/^[a-zA-Z][\w-]{0,79}$/.test(el.id)){status.textContent='Choose a labeled control.';return}
  target=el.id
  status.textContent='Selected · #'+target
  toggle(false)
  note.focus()
},true)
send.onclick=async()=>{
  send.disabled=pick.disabled=note.disabled=true
  try{
    const res=await fetch('/admin/feedback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({target:target || 'atlas',note:note.value})})
    if(!res.ok) throw Error()
    const {receipt}=await res.json()
    if (!receipt) throw Error()
    status.textContent='Comment received · '+receipt.slice(0,8)
    target=null
    note.value=''
  }catch{status.textContent='Could not confirm submission. Your draft is still here.'}
  finally{pick.disabled=note.disabled=false;ready()}
}
