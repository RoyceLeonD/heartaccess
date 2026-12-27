// Exercise the minified public build with the draft WebMCP interface.
import assert from 'node:assert/strict'
import {chromium} from 'playwright'

const base=new URL(process.argv[2])
assert.equal(base.hostname,'127.0.0.1')
const browser=await chromium.launch()
try{
  const page=await browser.newPage()
  const errors=[],requests=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('request',r=>requests.push(new URL(r.url()).pathname))
  await page.addInitScript(()=>{
    const tools=new Map()
    Object.defineProperty(window,'toolManager',{value:{
      registerTool(t){tools.set(t.name,t)},
      waitForToolsUntil(p){window.registration=p},
    }})
    window.invoke=(name,input={})=>tools.get(name).execute(input)
    window.registered=()=>tools.size
  })
  await page.goto(base.href)
  await page.waitForFunction(()=>window.registered()===13)
  const result=await page.evaluate(async()=>{
    await window.registration
    const area={state:'VA',zip:'22003'}
    const meta=await (await fetch('./data/manifest.json')).json()
    const research=await invoke('list_articles')
    if(!research.rss.endsWith('/blog/feed.xml') || !research.articles[0].markdown.endsWith('/article.md'))throw Error('Missing study')
    const region=await invoke('get_region_data',area)
    const comparison=await invoke('compare_regions',{regions:[area,{state:'US'}]})
    const places=await invoke('search_regions',{query:'02108',state:'MA'})
    const clinics=await invoke('get_clinics')
    const source=await invoke('get_data_sources')
    const cite=await invoke('get_citation',area)
    const method=await invoke('get_methodology')
    const coverage=await invoke('get_coverage')
    const download=await invoke('export_data',{scope:'zip',state:'VA'})
    await invoke('navigate_map',area)
    await invoke('set_map_filters',{metric:'miles',destination:'clinic',clinics:true})
    const view=await invoke('get_current_view')
    return [region.data.records,comparison.results[1].data.records===meta.housing.housing_units,
      places.results[0].zip,clinics.total===meta.sites,source.version===meta.version,
      cite.url===region.url,method.model===meta.model,coverage.housing_units===meta.housing.housing_units,
      download.url,view.metric,location.hash]
  })
  assert.deepEqual(result,[19769,true,'02108',true,true,true,true,true,
    'https://heartaccess.org/data/housing/zip/VA.csv','miles','#VA/22003'])
  assert.equal(await page.locator('#metric').inputValue(),'miles')
  assert.ok(!requests.some(p=>p.startsWith('/admin')))
  // The reviewer shell shares the same HTML. Route isolation must work before authentication.
  await page.route('**/admin',async r=>r.fulfill({response:await page.request.get(base.href)}))
  await page.goto(new URL('admin',base).href)
  await page.waitForFunction(()=>document.querySelector('#loading').hidden)
  assert.equal(await page.evaluate(()=>window.registered()),0)
  assert.deepEqual(errors,[])
  const unsupported=await browser.newPage()
  await unsupported.addInitScript(()=>{
    for(const [target,key] of [[window,'toolManager'],[document,'modelContext'],[navigator,'modelContext']])
      Object.defineProperty(target,key,{value:undefined})
  })
  const modules=[]
  unsupported.on('request',r=>modules.push(r.url()))
  await unsupported.goto(base.href)
  await unsupported.waitForFunction(()=>document.querySelector('#loading').hidden)
  assert.ok(!modules.some(url=>/\/(webmcp|research)\.js$/.test(url)))
  console.log('PASS 13 WebMCP operations, reviewer isolation and unsupported browser')
}finally{await browser.close()}
