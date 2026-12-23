import assert from 'node:assert/strict'
import {test} from 'node:test'
import {randomBytes,createHash,timingSafeEqual} from 'node:crypto'
import worker from '../site/_worker.js'

if(!crypto.subtle.timingSafeEqual) crypto.subtle.timingSafeEqual=(a,b)=>timingSafeEqual(Buffer.from(a),Buffer.from(b))
test('private HeartAccess review session and scoped submission',async()=>{
  const origin='https://heartaccess.org'
  const password=randomBytes(32).toString('base64url')
  const inbox=new Map()
  const env={ADMIN_SESSION_KEY:randomBytes(32).toString('base64url'),
    ADMIN_USERS:JSON.stringify({alice:createHash('sha256').update('alice:'+password).digest('hex')}),
    ASSETS:{fetch:async()=>new Response('<body>atlas</body>')},
    REVIEW_INBOX:{put:async(k,v)=>inbox.set(k,JSON.parse(v))}}
  const get=(path,cookie='')=>worker.fetch(new Request(origin+path,{headers:{cookie}}),env)
  const login=(value)=>worker.fetch(new Request(origin+'/admin/login',{method:'POST',headers:{origin,'content-length':'80'},
    body:new URLSearchParams({user:'alice',password:value})}),env)
  assert.equal(await (await get('/')).text(),'<body>atlas</body>')
  assert.match(await (await get('/admin')).text(),/Admin sign in/)
  assert.equal((await get("/admin")).headers.get("referrer-policy"),"same-origin")
  assert.equal((await get("/admin/")).status,302)
  assert.equal((await worker.fetch(new Request(origin+"/admin/login",{method:"POST",headers:{origin:"null"}}),env)).status,403)
  assert.equal((await login('wrong')).status,401)
  const ok=await login(password)
  assert.equal(ok.status,303)
  const cookie=ok.headers.get('set-cookie').split(';')[0]
  assert.match(await (await get('/admin',cookie)).text(),/admin-tools.js/)
  assert.doesNotMatch(await (await get('/admin',cookie+'0')).text(),/admin-tools.js/)
  const submit=(from,session)=>worker.fetch(new Request(origin+'/admin/feedback',{method:'POST',
    headers:{origin:from,cookie:session,'content-length':'52','content-type':'application/json'},body:JSON.stringify({target:'useHousing',note:'Improve label'})}),env)
  assert.equal((await submit('https://bad.test',cookie)).status,403)
  assert.equal((await submit(origin,'')).status,401)
  const saved=await submit(origin,cookie)
  assert.equal(saved.status,201)
  const result=await saved.json()
  assert.deepEqual(Object.keys(result),['receipt'])
  assert.equal(inbox.size,1)
  assert.equal([...inbox.values()][0].receipt,result.receipt)
  assert.equal([...inbox.values()][0].reviewer,'alice')
  assert.equal([...inbox.values()][0].target,'useHousing')
  assert.equal((await get('/admin/feedback',cookie)).status,404)
  assert.equal((await get('/admin/inbox',cookie)).status,404)
  const {DatabaseSync}=await import('node:sqlite')
  const {readFileSync}=await import('node:fs')
  const db=new DatabaseSync(':memory:')
  db.exec(readFileSync(new URL('../scripts/threads.sql',import.meta.url),'utf8'))
  env.REVIEW_THREADS={prepare(sql){
    const stmt=db.prepare(sql)
    return {all:()=>({results:stmt.all()}),bind:(...args)=>({run:()=>({meta:stmt.run(...args)})})}
  }}
  const post=data=>worker.fetch(new Request(origin+'/admin/threads',{method:'POST',
    headers:{origin,cookie,'content-length':'150','content-type':'application/json'},
    body:JSON.stringify({note:'Test',reviewer:'mallory',...data})}),env)
  assert.equal((await get('/admin/threads')).status,401)
  const read=async()=> (await (await get('/admin/threads',cookie)).json()).comments
  assert.deepEqual(await read(),[])
  const target='zip-MA-02108,clinic-MA-1234'
  const root=await post({target})
  assert.equal(root.status,201)
  const parent=(await root.json()).receipt
  const response=await post({parent,target:'regions'})
  assert.equal(response.status,201)
  assert.equal((await post({parent:(await response.json()).receipt})).status,404)
  assert.equal((await post({target:'bad id'})).status,400)
  const rows=await read()
  assert.deepEqual(rows.map(c=>[c.target,c.reviewer,c.parent]),[[target,'alice',null],[target,'alice',parent]])
  assert.equal(inbox.size,1)
  db.close()
  const logout=await worker.fetch(new Request(origin+'/admin/logout',{method:'POST',headers:{origin,cookie}}),env)
  assert.match(logout.headers.get('set-cookie'),/Max-Age=0/)
  env.ADMIN_USERS='{}'
  assert.equal((await submit(origin,cookie)).status,401)
})
