import assert from 'node:assert/strict'
import {test} from 'node:test'
import {randomBytes,createHash,timingSafeEqual} from 'node:crypto'
import worker from '../site/_worker.js'

if(!crypto.subtle.timingSafeEqual) crypto.subtle.timingSafeEqual=(a,b)=>timingSafeEqual(Buffer.from(a),Buffer.from(b))
test('private HeartAccess review session and scoped submission',async()=>{
  const origin='https://heartaccess.org'
  const password=randomBytes(32).toString('base64url')
  const env={ADMIN_SESSION_KEY:randomBytes(32).toString('base64url'),
    ADMIN_USERS:JSON.stringify({alice:createHash('sha256').update('alice:'+password).digest('hex')}),
    ASSETS:{fetch:async()=>new Response('<body>atlas</body>')},
    DX_STUDIO_URL:'https://dx.test/app/dx/',DX_FEEDBACK_URL:'https://dx.test/api/intake/heartaccess',DX_FEEDBACK_TOKEN:'private'}
  const get=(path,cookie='')=>worker.fetch(new Request(origin+path,{headers:{cookie}}),env)
  const login=(value)=>worker.fetch(new Request(origin+'/admin/login',{method:'POST',headers:{origin,'content-length':'80'},
    body:new URLSearchParams({user:'alice',password:value})}),env)
  assert.equal(await (await get('/')).text(),'<body>atlas</body>')
  assert.match(await (await get('/admin')).text(),/Admin sign in/)
  assert.equal((await login('wrong')).status,401)
  const ok=await login(password)
  assert.equal(ok.status,303)
  const cookie=ok.headers.get('set-cookie').split(';')[0]
  assert.match(await (await get('/admin',cookie)).text(),/admin-tools.js/)
  assert.doesNotMatch(await (await get('/admin',cookie+'0')).text(),/admin-tools.js/)
  const submit=(from,session)=>worker.fetch(new Request(origin+'/admin/feedback',{method:'POST',
    headers:{origin:from,cookie:session,'content-type':'application/json'},body:JSON.stringify({target:'useHousing',note:'Improve label'})}),env)
  assert.equal((await submit('https://bad.test',cookie)).status,403)
  assert.equal((await submit(origin,'')).status,401)
  const prior=globalThis.fetch
  try {
    globalThis.fetch=async(url,init)=>{
      assert.equal(url,env.DX_FEEDBACK_URL)
      assert.equal(JSON.parse(init.body).metadata.heartaccessReviewer,'alice')
      return Response.json({id:'FB-7'})
    }
    assert.deepEqual(await (await submit(origin,cookie)).json(),{link:'https://dx.test/app/dx/?dxFeedback=FB-7'})
  }finally{globalThis.fetch=prior}
  const logout=await worker.fetch(new Request(origin+'/admin/logout',{method:'POST',headers:{origin,cookie}}),env)
  assert.match(logout.headers.get('set-cookie'),/Max-Age=0/)
  env.ADMIN_USERS='{}'
  assert.equal((await submit(origin,cookie)).status,401)
})
