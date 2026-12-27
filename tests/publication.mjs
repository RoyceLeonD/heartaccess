// Run against the exact aggregate site before packaging it for either destination.
import assert from 'node:assert/strict'
import {readFileSync, readdirSync} from 'node:fs'
import {join} from 'node:path'
import {gunzipSync} from 'node:zlib'
import {mountResearch} from '../site/research.js'
import worker from '../site/_worker.js'
import {retainedGrids} from './retained-grid-data.mjs'

const root=process.argv[2]||'build/site'
const read=path=>readFileSync(join(root,path),'utf8')
const json=path=>JSON.parse(read(path))
const origin='https://heartaccess.org/'
const catalog=json('ai-catalog.json')
const meta=json('data/manifest.json')
assert.equal(catalog.version,meta.version)
assert.equal(catalog.snapshot,meta.snapshot)
assert.match(read('robots.txt'),/^Disallow: \/admin$/m)
assert.ok(read('robots.txt').includes('Sitemap: '+origin+'sitemap.xml'))
assert.ok(read('llms.txt').includes(origin+'ai-catalog.json'))
assert.ok(read('index.html').includes('href="/states"'))
assert.ok(read('404.html').includes('noindex'))
const locs=file=>[...read(file).matchAll(/<loc>([^<]+)<\/loc>/g)].map(match=>match[1])
const expected=['sitemap-pages.xml']
const states=Object.fromEntries(json('data/housing/states.json').map(s=>[s.state,s]))
const directory=read('states.html')
const inventory=locs('sitemap-pages.xml')
assert.deepEqual(inventory,['','methodology','blog','blog/virginia-heart-care','privacy','states',...Object.keys(states).sort().map(st=>'states/'+st)].map(p=>origin+p))
const story=catalog.articles[0]
const local=url=>{assert.ok(url.startsWith(origin));return url.slice(origin.length)}
const article=read(local(story.url)+'.html')
assert.equal(story.atlas_snapshot,'2026-12-23')
assert.equal(read('.well-known/llms.txt'), read('llms.txt'))
for(const path of ['blog','privacy',local(story.url)]){
  assert.ok(read(path+'.html').includes('rel="canonical" href="'+origin+path+'"'))
  assert.ok(read('index.html').includes('href="/'+path+'"'))
  assert.ok(read('llms.txt').includes(origin+path))
}
const schema=JSON.parse(article.match(/<script type="application\/ld\+json">([^<]+)<\/script>/)[1])
assert.equal(schema['@type'],'Article')
assert.equal(schema.hasPart['@type'],'Dataset')
assert.equal(schema.image.length,4)
const markdown=read(local(story.markdown))
assert.ok(markdown.startsWith('# '+schema.headline))
assert.ok(!markdown.includes('[figure:'))
assert.ok(!article.includes('data:text/csv'))
assert.ok(article.includes('value="routed" aria-pressed="true"'))
assert.ok(article.includes('89.4 min') && article.includes('112.3 min'))
assert.equal(json(local(story.figures)).length,5)
for(const figure of json(local(story.figures))){
  assert.ok(article.includes('id="'+new URL(figure.url).hash.slice(1)+'"'))
  assert.ok(story.tables.includes(figure.data))
}
for(const url of story.images){
  assert.ok(read('sitemap-pages.xml').includes('<image:loc>'+url+'</image:loc>'))
  assert.ok(article.includes(url) && markdown.includes(url))
  assert.ok(readFileSync(join(root,local(url))).length>500)
}
for(const url of story.tables)assert.ok(read(local(url)).includes(','))
assert.ok(article.includes(story.download) && markdown.includes(story.download))
assert.equal(readFileSync(join(root,local(story.download))).subarray(0,2).toString(),'PK')
function navigation(html){
  const nav = html.match(/<header class="siteHeader">([\s\S]*?)<\/header>/g)
  assert.equal(nav?.length,1)
  assert.match(nav[0], /href="\/blog"[^>]*>Blog<\/a>/)
  assert.match(nav[0], /href="\/methodology"[^>]*>Methods<\/a>/)
  assert.ok(html.includes('type="application/rss+xml"'))
  for(const label of ['Atlas','GitHub','Cite','Exports'])assert.ok(nav[0].includes('>'+label+'<'))
}
for(const file of ['index','methodology','states','blog','privacy','404',local(story.url)])navigation(read(file+'.html'))
const rss=read(local(catalog.rss))
assert.ok(rss.includes('<guid isPermaLink="true">'+story.url+'</guid>'))
assert.ok(read('blog.html').includes('id="copy-feed"'))
assert.ok(read('blog.html').includes('src="/blog/virginia-heart-care/art/03-destinations.svg"'))
assert.equal((read('index.html').match(/href="\/states\/[A-Z]{2}"/g)||[]).length,51)
const key=readFileSync('site/indexnow.txt','utf8').trim()
assert.equal(read(key+'.txt'),key)
function profile(html,id){
  navigation(html)
  assert.ok(!html.includes('rel="stylesheet"'), 'Geography pages must not wait for a stylesheet')
  assert.ok(html.includes('rel="canonical" href="'+origin+'states/'+id+'"'),id)
  assert.ok(html.includes('#'+id+'"')&&html.includes('Cite this page')&&html.includes(meta.snapshot),id)
  assert.doesNotMatch(html,/\/admin|undefined|NaN|@@/)
}
let count=0
for(const st of Object.keys(states).sort()){
  const file='sitemap-'+st+'.xml'
  expected.push(file)
  const state=read('states/'+st+'.html')
  assert.ok(directory.includes('href="/states/'+st+'"'))
  profile(state,st)
  const shapes=JSON.parse(gunzipSync(readFileSync(join(root,'shapes',st+'.bin'))))
  const keys=Object.keys(shapes).sort()
  assert.deepEqual(locs(file),keys.map(z=>origin+'states/'+st+'/'+z))
  assert.equal(catalog.geography.states[st].count,keys.length)
  const links=new Set([...state.matchAll(/href="\/states\/([A-Z]{2}\/\d{5})"/g)].map(m=>m[1]))
  const served=[]
  for(const f of readdirSync(join(root,'regions',st))){
    for(const [zip,html] of Object.entries(json('regions/'+st+'/'+f))){
      assert.equal(f,zip.slice(0,3)+'.json')
      profile(html,st+'/'+zip)
      assert.ok(links.delete(st+'/'+zip))
      served.push(zip)
    }
  }
  assert.equal(links.size,0)
  assert.deepEqual(served.sort(),keys)
  count+=keys.length
}
assert.deepEqual(locs('sitemap.xml'),expected.map(path=>origin+path))
assert.equal(count,catalog.geography.state_zip_count)
if (meta.estimates) retainedGrids(root)
const tools={}
await mountResearch({meta,states},{toolManager:{registerTool(t){tools[t.name]=t}}})
assert.deepEqual(Object.keys(tools).sort(),catalog.webmcp.tools.sort())
const env={ASSETS:{fetch:async req=>new Response(read(new URL(req.url).pathname))}}
const response=await worker.fetch(new Request(origin+'states/VA/22003'),env)
assert.equal(response.status,200)
const page=await response.text()
for(const path of ['data/housing/zip/VA.json','data/zip/VA.json']){
  const record=json(path).find(r=>r.zcta==='22003')
  if(record){
    assert.ok(page.includes(record.records.toLocaleString('en-US')))
    if(record.median_accredited_minutes!=null)assert.ok(page.includes(record.median_accredited_minutes+' min'))
  }
}
console.log('PASS',count,'ZIP areas,',Object.keys(states).length,'state profiles, sitemap, catalog and edge rendering')
