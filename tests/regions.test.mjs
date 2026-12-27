import { test } from 'node:test'
import assert from 'node:assert/strict'
import worker from '../site/_worker.js'

const url='https://heartaccess.org'
const publicRequest=(path,method='GET')=>new Request(url+path,{method,headers:{cookie:'review=test',authorization:'private'}})
test('ZIP routes isolate state prefixes and never forward browser credentials',async()=>{
  const seen=[]
  const env={ASSETS:{fetch:async req=>{
    assert.equal(req.headers.get('cookie'),null)
    assert.equal(req.headers.get('authorization'),null)
    seen.push(req.url)
    return Response.json({'02108':'<h1>Boston</h1>'})
  }}}
  const read=(p,m)=>worker.fetch(publicRequest(p,m),env)
  const p='/states/MA/02108'
  const response=await read(p+'?extra=ignored')
  assert.equal(response.status,200)
  assert.match(response.headers.get('cache-control'),/no-transform/)
  assert.match(response.headers.get('content-security-policy'),/default-src 'none'/)
  assert.equal(await response.text(),'<h1>Boston</h1>')
  assert.deepEqual(seen,[url+'/regions/MA/021.json'])
  assert.equal(await (await read(p,'HEAD')).text(),'')
  assert.equal((await read(p,'POST')).status,405)
  for(const bad of ['02107','2108','02108/extra','abcde','02108%2Fadmin']){
    assert.equal((await read('/states/MA/'+bad)).status,404)
  }
  assert.equal((await worker.fetch(publicRequest(p),{ASSETS:{fetch:async()=>new Response(null,{status:500})}})).status,503)
})
