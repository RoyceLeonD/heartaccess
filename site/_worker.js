// Private review handlers must remain independent from public atlas routes.
const headers = { 'cache-control': 'private, no-store', 'x-frame-options': 'DENY', 'x-robots-tag':'noindex, nofollow',
  'referrer-policy': 'same-origin', 'x-content-type-options': 'nosniff' }
const reply = (text, status) => new Response(text, {status, headers})
const encoder = new TextEncoder()
const cookie = '__Host-heartaccess'
const username = /^[a-z0-9_-]{3,40}$/
const hex = buffer => Array.from(new Uint8Array(buffer),b=>b.toString(16).padStart(2,'0')).join('')
const unhex = str => Uint8Array.from(str.match(/../g)||[],pair=>parseInt(pair,16))
const sessionHeaders = (token, seconds) => ({...headers,
  'set-cookie':cookie+'='+token+'; Max-Age='+seconds+'; Path=/; Secure; HttpOnly; SameSite=Strict',
  location:'/admin'})
const loginPage = (error=false) => new Response(`<!doctype html><html lang="en">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Admin sign in · HeartAccess</title><style>
body{margin:0;background:#f2f6f8;color:#102d40;font:16px system-ui;display:grid;min-height:100svh;place-items:center}
main{width:min(340px,76vw);background:white;padding:32px;border:1px solid #d0dfe2;border-radius:18px}
a{color:#006d66;font-weight:650;text-decoration:none}h1{font-size:26px;margin:30px 0 20px}
input,button{box-sizing:border-box;width:100%;padding:12px;border-radius:9px;border:1px solid #b3c8ce;font:inherit;margin:6px 0 18px}
button{background:#006d66;color:white;font-weight:650;margin-bottom:0}p{color:#91300f}
</style><main><a href="/">← HeartAccess</a><h1>Admin sign in</h1>
${error?'<p role="alert">Sign-in failed. Check your credentials.</p>':''}
<form method="post" action="/admin/login"><label>Username<input name="user" autocomplete="username" required maxlength="40"></label>
<label>Password<input type="password" name="password" autocomplete="current-password" required maxlength="128"></label>
<button>Sign in</button></form></main></html>`,{status:error?401:200,headers:{...headers,
  'content-type':'text/html; charset=utf-8','content-security-policy':"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"}})

async function authenticate(request,env,path) {
  if(request.method==='POST' && request.headers.get('origin')!=='https://heartaccess.org') return reply('Forbidden',403)
  if(path==='/admin/logout' && request.method==='POST') return new Response(null,{status:303,headers:sessionHeaders('',0)})
  if(!env.ADMIN_USERS || !env.ADMIN_SESSION_KEY || env.ADMIN_SESSION_KEY.length<43) return reply('Admin access is not configured.',503)
  const users=JSON.parse(env.ADMIN_USERS)
  const key=await crypto.subtle.importKey('raw',encoder.encode(env.ADMIN_SESSION_KEY),
    {name:'HMAC',hash:'SHA-256'},false,['sign','verify'])
  const record=user=>username.test(user) && Object.hasOwn(users,user) && /^[a-f0-9]{64}$/.test(users[user]) ? users[user] : null
  if(path==='/admin/login' && request.method==='POST'){
    if(!request.headers.get('content-type')?.startsWith('application/x-www-form-urlencoded') ||
       Number(request.headers.get('content-length') || Infinity)>1024) return reply('Bad request',400)
    const form=await request.formData()
    const user=String(form.get('user')), password=String(form.get('password'))
    // Only uniformly random 256-bit passwords from scripts/issue-admin.mjs are supported.
    const digest=await crypto.subtle.digest('SHA-256',encoder.encode(user+':'+password))
    const verifier=record(user)
    const same=crypto.subtle.timingSafeEqual(digest,unhex(verifier || '0'.repeat(64)))
    if(!same || !verifier || !/^[\w-]{43}$/.test(password)) return loginPage(true)
    const payload=user+'.'+(Date.now()+3600000)+'.'+crypto.randomUUID()
    const signature=await crypto.subtle.sign('HMAC',key,encoder.encode(payload+'.'+verifier))
    return new Response(null,{status:303,headers:sessionHeaders(payload+'.'+hex(signature),3600)})
  }
  const token=(request.headers.get('cookie')||'').split(/;\s*/).find(c=>c.startsWith(cookie+'='))?.slice(cookie.length+1)||''
  const [user,expires,nonce,sig]=token.split('.')
  const verifier=record(user)
  if(verifier && Number(expires)>Date.now() && /^[a-f0-9]{64}$/.test(sig||'') &&
    await crypto.subtle.verify('HMAC',key,unhex(sig),encoder.encode([user,expires,nonce,verifier].join('.')))) return user
  return path==='/admin' && request.method==='GET' ? loginPage() : reply('Sign in required',401)
}

// Geographic pages are built from the public snapshot. On the edge, read
// just one ZIP prefix and never forward request headers, cookies or queries.
async function region(request, assets, url) {
  if (!['GET','HEAD'].includes(request.method)) return new Response(null,{status:405,headers:{Allow:'GET, HEAD'}})
  const match=/^\/states\/([A-Z]{2})(?:\/(\d{5}))?$/.exec(url.pathname)
  const missing=()=>new Response(request.method==='HEAD'?null:'Area not found',{status:404})
  if(!match)return missing()
  const [,state,zip]=match
  if(!zip){
    const page=await assets.fetch(new Request(new URL(url.pathname,url),{method:request.method}))
    return page.ok?page:missing()
  }
  try{
    const group=await assets.fetch(new Request(new URL('/regions/'+state+'/'+zip.slice(0,3)+'.json',url)))
    if(group.status===404||group.headers.get('content-type')?.startsWith('text/html'))return missing()
    if(!group.ok)throw Error()
    const html=(await group.json())[zip]
    if(typeof html!=='string')return missing()
    return new Response(request.method==='HEAD'?null:html,{headers:{
      'content-type':'text/html; charset=utf-8',
      // ZIP profiles are script-free. Avoid edge injection of an analytics script blocked by CSP.
      'cache-control':'public, no-transform, max-age=900, stale-while-revalidate=3600',
      'x-content-type-options':'nosniff',
      'content-security-policy':"default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
    }})
  }catch{return new Response(null,{status:503,headers:{'retry-after':'60'}})}
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url)
    if (url.pathname.startsWith("/states/")) return region(request,env.ASSETS,url)
    if (!/^\/admin(?:\/|$)/.test(url.pathname)) return env.ASSETS.fetch(request)
    if (url.origin !== 'https://heartaccess.org') return reply('Unavailable',404)
    if (request.method === 'GET' && url.pathname === '/admin/') return Response.redirect(url.origin+'/admin',302)
    let user
    try { user = await authenticate(request,env,url.pathname) }
    catch { return reply('Admin access unavailable.',503) }
    if (user instanceof Response) return user
    if (url.pathname === '/admin' && request.method === 'GET') {
      const page = await env.ASSETS.fetch(new Request(new URL('/',url)))
      if (!page.ok) return reply('Atlas unavailable',503)
      return new Response((await page.text()).replace('</body>', '<script type="module" src="/admin-tools.js"></script></body>'),
        {headers:{...headers,'content-type':'text/html; charset=utf-8'}})
    }
    if (url.pathname === '/admin/threads') return threads(request,env.REVIEW_THREADS,user)
    if (url.pathname !== '/admin/feedback' || request.method !== 'POST') return reply('Not found',404)
    if (request.headers.get('origin') !== url.origin ||
        !request.headers.get('content-type')?.startsWith('application/json')) return reply('Forbidden',403)
    if (!env.REVIEW_INBOX) return reply('Comments unavailable.',503)
    if (Number(request.headers.get('content-length') || Infinity) > 16384) return reply('Report too large',413)
    const data = await request.json().catch(()=>null)
    if (typeof data?.note !== 'string' || !data.note.trim() || data.note.length > 2000 ||
        typeof data.target !== 'string' || !validTargets(data.target)) return reply('Invalid report',400)
    const receipt=crypto.randomUUID()
    const submitted=new Date().toISOString()
    const entry={receipt,submitted,reviewer:user,target:data.target,note:data.note.trim()}
    try{
      await env.REVIEW_INBOX.put('feedback:'+submitted+':'+receipt, JSON.stringify(entry))
      return Response.json({receipt},{status:201,headers})
    }catch{return reply('Could not confirm submission.',503)}
  },
}

// dxStudio review adapter
function validTargets(value){
  return typeof value==='string' && value.split(',').length<=8 &&
    value.split(',').every(id=>/^[a-zA-Z][\w-]{0,79}$/.test(id))
}
// Mount behind the host's session and origin checks. Use one database per site.
async function threads(request,db,user) {
  const headers={'cache-control':'private, no-store'}
  const respond=(data,status=200)=>Response.json(data,{headers,status})
  if(!user)return respond(null,401)
  if(!db)return respond(null,503)
  try{
    if(request.method==='GET'){
      const {results}=await db.prepare(`WITH recent AS (
        SELECT coalesce(parent,receipt) AS id FROM comments
        GROUP BY id ORDER BY max(submitted) DESC LIMIT 30
      ) SELECT * FROM comments WHERE coalesce(parent,receipt) IN (SELECT id FROM recent)
        ORDER BY submitted, rowid`).all()
      return respond({comments:results})
    }
    if(request.method!=='POST')return respond(null,405)
    if(request.headers.get('origin')!==new URL(request.url).origin ||
       !request.headers.get('content-type')?.startsWith('application/json'))return respond(null,403)
    if(Number(request.headers.get('content-length')||Infinity)>16384)return respond(null,413)
    const data=await request.json().catch(()=>null)
    if(typeof data?.note!=='string'||!data.note.trim()||data.note.length>2000)return respond(null,400)
    const {parent=null,target}=data
    if(parent!==null){
      if(typeof parent!=='string'||!/^[a-f0-9-]{36}$/.test(parent))return respond(null,400)
    }else if(typeof target!=='string'||!validTargets(target))return respond(null,400)
    const receipt=crypto.randomUUID(), time=new Date().toISOString()
    const result=await db.prepare(`INSERT INTO comments(receipt,submitted,reviewer,note,parent,target)
      SELECT ?,?,?,?,NULL,? WHERE ? IS NULL
      UNION ALL SELECT ?,?,?,?,receipt,target FROM comments WHERE receipt=? AND parent IS NULL`)
      .bind(receipt,time,user,data.note.trim(),parent?null:target,parent,receipt,time,user,data.note.trim(),parent).run()
    return result.meta.changes===1?respond({receipt},201):respond(null,404)
  }catch{return respond(null,503)}
}
