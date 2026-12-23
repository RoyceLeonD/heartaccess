// Run against a local HTTP server serving build/site/. All study requests are synthetic.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {gzipSync} from 'node:zlib'
import {chromium} from 'playwright'

const base = new URL(process.argv[2] || 'http://127.0.0.1:8000/')
assert.ok(['127.0.0.1','localhost','[::1]'].includes(base.hostname))
if (!base.pathname.endsWith('/')) base.pathname += '/'

function fixtures(grid) {
  const a = {
    cohort:'all',records:12,clinic_routes:11,accredited_routes:10,median_clinic_minutes:7.5,
    median_accredited_minutes:25.25,median_extra_minutes:15.35,median_clinic_miles:3,
    median_accredited_miles:8,paired_pct:83.33,accredited_missing_pct:16.67,clinic_missing_pct:8.33,
    clinic_pct_over_60:0,accredited_pct_over_60:20,delta_30_pct:10,area_count:2,covered_areas:1,
    zip_coverage_pct:50,source_ids:'7'
  }
  const va={...a,state:'VA',state_name:'Virginia'}, tx={...a,state:'TX',state_name:'Texas'}
  const housing={...tx,cohort:'housing_2020',source_ids:'',blocks_with_housing:3}
  const sample={...tx,cohort:'zip_grid_1km',records:undefined,zcta:'77833',place:'Brenham',sample_cells:60,
    source_blocks:99,accredited_routes:25,clinic_routes:25,no_road_300m:35,no_path:0,paired_pct:41.67}
  const border='M1000,1000H9000V5000H1000Z'
  const shape=['M1000,1000H5000V5000H1000Z',300,300]
  const empty=['M5000,1000H9000V5000H5000Z',700,300]
  const manifest={snapshot:'2026-01-01',version:'synthetic',sites:4,accredited:2,sources:1}
  if(grid)Object.assign(manifest,{references:'references.json',estimates:{by_state:{TX:{with_drive:1}}}})
  return {
    'data/manifest.json':manifest,'data/clinics.json':[],'data/coverage.json':{},
    'data/national.json':[a],'data/states.json':[va,tx],
    'data/zip/VA.json':[{...va,zcta:'22003',place:'Annandale'}],'data/zip/TX.json':[],
    'data/housing/national.json':[housing],'data/housing/states.json':[{...va,cohort:'housing_2020',blocks_with_housing:3},housing],
    'data/housing/zip/TX.json':[{...housing,zcta:'77833',place:'Brenham'}],
    'shapes/us.bin':{VA:['Virginia','M100 100H500V500H100Z'],TX:['Texas','M500 100H900V500H500Z']},
    'shapes/labels.json':{VA:[300,300],TX:[700,300]},
    'shapes/states.bin':{VA:['Virginia',[1,1,0,0],border],TX:['Texas',[1,1,0,0],border]},
    'shapes/places.bin':[['22003','VA','Annandale','County',0,0],['77833','TX','Brenham','County',0,0]],
    'shapes/VA.bin':{'22003':shape,'00001':empty},'shapes/TX.bin':{'77833':shape,'00001':empty},
    ...(grid ? {
      'data/estimates/index.json':{}, 'data/estimates/zip/VA.json':[], 'data/estimates/zip/TX.json':[sample],
      'data/references.json':{7:{source_name:'Fixture source',eligible_sql:'fixture rule'}}
    } : {
      'data/sources.csv':'source_id,source_name\n7,Fixture source\n',
      'data/selection.csv':'source_id,eligible_sql\n7,fixture rule\n'
    })
  }
}

async function run(browser,grid,width,height) {
  const data=fixtures(grid), errors=[]
  const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce',acceptDownloads:true})
  page.setDefaultTimeout(8000)
  page.on('pageerror',error=>errors.push(error.message))
  await page.route('**/*',async route=>{
    const url=new URL(route.request().url())
    if(url.origin!==base.origin){errors.push('External request '+url.origin);return route.abort()}
    const path=url.pathname.slice(base.pathname.length)
    if(!path.startsWith('data/') && !path.startsWith('shapes/'))return route.continue()
    if(!Object.hasOwn(data,path)){errors.push('Unexpected request '+path);return route.fulfill({status:404})}
    const value=data[path]
    if(path.endsWith('.bin'))return route.fulfill({body:gzipSync(JSON.stringify(value)),contentType:'application/octet-stream'})
    if(path.endsWith('.csv'))return route.fulfill({body:value,contentType:'text/csv'})
    return route.fulfill({json:value})
  })
  const el=sel=>page.locator(sel)
  const click=sel=>el(sel).first().click()
  const text=()=>el('#dialogContent').innerText()
  const check=async()=>{
    assert.deepEqual(errors,[])
    assert.doesNotMatch(await text(),/NaN|undefined|null/)
    if(!grid)assert.equal(await el('#dialog [href*="estimates/"]').count(),0)
    const overflow=await page.evaluate(()=>[document.documentElement,document.querySelector('#dialog')].some(e=>e.scrollWidth>e.clientWidth+1))
    assert.equal(overflow,false,'Unexpected horizontal overflow')
  }
  try {
    await page.goto(base.href+'?basis=parcels')
    await el('#details h2').waitFor()
    assert.equal(await el('dialog[open]').count(),0)
    assert.ok(await el('header .repoLink').isVisible())
    assert.equal(await el('#gapOption').isVisible(),grid)
    await el('#regions [data-id=VA]').press('Enter')
    await el('#tbody [data-area="22003"] button').press('Enter')
    await el('#title').filter({hasText:'22003'}).waitFor()
    await click('#details [data-trace]')
    await el('.hj-steps button').first().press('ArrowRight')
    await el('.hj-steps button').nth(1).press('ArrowRight')
    assert.match(await text(),/15\.35 min/)
    await click('.hj-body summary')
    assert.match(await text(),/17\.75 min/)
    await check()
    await click('#dialogContent [data-section=sources]')
    await click('#origins summary')
    assert.match(await text(),/fixture rule/)
    await click('#dialogNav [data-section=methods]')
    await el('.speeds tbody th').first().waitFor()
    await click('.chapters [href="#routing"]')
    assert.match(await el('#routing').innerText(),/3.6 × meters/)
    assert.match(page.url(),/#VA\/22003$/)
    await check()
    await click('#dialogNav [data-section=files]')
    await click('.fileBlock summary')
    await el('#exportState').selectOption('TX')
    assert.equal(await el('#stateFiles a[href="./data/housing/zip/TX.csv"]').count(),1)
    await check()
    const [download]=await Promise.all([page.waitForEvent('download'),click('[data-file=json]')])
    assert.equal(download.suggestedFilename(),'HeartAccess-Parcels-VA-22003.json')
    const [item] = JSON.parse(await readFile(await download.path(),'utf8'))
    assert.equal(item.zcta,'22003')
    assert.equal(item.snapshot_version,'synthetic')
    assert.equal(item.median_extra_minutes,15.35)
    assert.equal(item.basis,'residential_parcels')
    await page.keyboard.press('Escape')
    assert.equal(await el('#dialog').isVisible(),false)
    await el('[data-help=extra]').press('Enter')
    assert.match(await text(),/15\.35 min/)
    await page.keyboard.press('Escape')
    await el('#filter').fill('22003')
    await click('#guide')
    assert.equal(await el('[data-example=estimate]').count(),grid?1:0)
    await click('[data-example=compare]')
    await el('#tour[open]').waitFor()
    await page.keyboard.press('ArrowRight')
    await el('#stepCount').filter({hasText:'2 OF 5'}).waitFor()
    await page.keyboard.press('Escape')
    await page.waitForFunction(()=>document.querySelector('#filter').value==='22003')
    await page.goto(base.href+'?basis=parcels#VA/00001')
    await el('#switchGap').waitFor()
    await click('#details [data-trace]')
    assert.match(await text(),/no qualifying records/i)
    await check()
    await page.keyboard.press('Escape')
    if(grid) {
      await click('#guide')
      await click('[data-example=estimate]')
      await el('#tour[open]').waitFor()
      for(let i=2;i<=5;i++){
        await click('#nextStep')
        await el('#stepCount').filter({hasText:i+' OF 5'}).waitFor()
      }
      await click('#nextStep')
      await el('#dialogContent [data-file=json]').first().waitFor()
      assert.match(await text(),/Filtered ZIP estimates/)
      await check()
      await page.keyboard.press('Escape')
      await click('#gaps')
      await el('#switchGap').waitFor()
      await click('#switchGap')
      await el('.sampleNote').waitFor()
      assert.match(await el('.sampleNote').innerText(),/below 50%/)
    }
    await page.goto(base.href+'#TX/77833')
    await el('#details h2').waitFor()
    assert.equal(await el('#useHousing').getAttribute('aria-pressed'),'true')
    await click('#cite')
    assert.match(await text(),/2020 Census housing units/)
    assert.match(await text(),/The full study/)
    await check()
    await click('#dialogContent [data-section=sources]')
    assert.match(await text(),/Census block files/)
    await check()
    await click('#dialogNav [data-section=examples]')
    await click('[data-example=weight]')
    await el('#tour[open]').waitFor()
    for(let i=2;i<=4;i++){
      await click('#nextStep')
      await el('#stepCount').filter({hasText:i+' OF 4'}).waitFor()
    }
    await click('#nextStep')
    await el('#dialogContent [data-file=json]').first().waitFor()
    assert.match(await text(),/Filtered housing table/)
    await check()
    console.log('PASS', grid?'grid':'two layers', width,height)
  } finally {
    await page.close()
  }
}

const browser=await chromium.launch()
try {
  for (const grid of [false,true]) {
    for (const [width,height] of [[1280,850],[320,640],[760,380]]) await run(browser,grid,width,height)
  }
} finally {
  await browser.close()
}

