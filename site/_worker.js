// Only /admin and /admin/* invoke this function. No credentials in static files.
const headers = { 'cache-control': 'private, no-store', 'x-frame-options': 'DENY',
  'referrer-policy': 'no-referrer', 'x-content-type-options': 'nosniff' }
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

export default {
  async fetch(request, env) {
    const url = new URL(request.url)
    if (!/^\/admin(?:\/|$)/.test(url.pathname)) return env.ASSETS.fetch(request)
    if (url.origin !== 'https://heartaccess.org') return reply('Unavailable',404)
    let user
    try { user = await authenticate(request,env,url.pathname) }
    catch { return reply('Admin access unavailable.',503) }
    if (user instanceof Response) return user
    if (url.pathname === '/admin' && request.method === 'GET') {
      const page = await env.ASSETS.fetch(new URL('/',url))
      if (!page.ok) return reply('Atlas unavailable',503)
      return new Response((await page.text()).replace('</body>', '<script type="module" src="/admin-tools.js"></script></body>'),
        {headers:{...headers,'content-type':'text/html; charset=utf-8'}})
    }
    if (url.pathname !== '/admin/feedback' || request.method !== 'POST') return reply('Not found',404)
    if (request.headers.get('origin') !== url.origin ||
        !request.headers.get('content-type')?.startsWith('application/json')) return reply('Forbidden',403)
    if (!env.DX_STUDIO_URL?.startsWith('https://') || !env.DX_FEEDBACK_URL?.startsWith('https://') || !env.DX_FEEDBACK_TOKEN) return reply('Feedback integration not configured.',503)
    if (Number(request.headers.get('content-length')) > 8192) return reply('Report too large',413)
    const data = await request.json().catch(()=>null)
    if (typeof data?.note !== 'string' || !data.note.trim() || data.note.length > 2000 ||
        !/^[a-zA-Z][\w-]{0,79}$/.test(data?.target || '') || typeof data.target !== 'string') return reply('Invalid report',400)
    const target = {sel:'#'+data.target,componentId:'heartaccess.'+data.target, label:data.target}
    const body = {title:'HeartAccess · '+data.note.trim().slice(0,90),body:data.note.trim(),
      targets:[target],metadata:{heartaccessReviewer:user,note:data.note.trim(),source:'https://heartaccess.org/',targets:[target]}}
    try {
      const result = await fetch(env.DX_FEEDBACK_URL,{method:'POST',redirect:'error',
        headers:{'Content-Type':'application/json',Authorization:'Bearer '+env.DX_FEEDBACK_TOKEN},
        body:JSON.stringify(body),signal:AbortSignal.timeout(10000)})
      if (result.ok) {
        const value = await result.json()
        const id = value.feedback?.id ?? value.data?.feedback?.id ?? value.data?.id ?? value.id
        if (id && /^[a-zA-Z0-9_-]{1,128}$/.test(id)) {
          const link = new URL(env.DX_STUDIO_URL)
          if (link.protocol === 'https:') {
            link.searchParams.set('dxFeedback',id)
            return Response.json({link:link.href},{headers})
          }
        }
      }
    } catch { /* Never expose upstream errors or repeat a write. */ }
    return reply('Check dxStudio before resubmitting.',502)
  },
}
