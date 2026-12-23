// Real aggregate smoke test. No mock network and no location data from the browser.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {chromium} from 'playwright'
const base = new URL(process.argv[2])
assert.equal(base.hostname, '127.0.0.1')
const browser=await chromium.launch()
try {
  const page=await browser.newPage({reducedMotion:'reduce'})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('response',r=>{if(r.status()>=400&&!r.url().endsWith('/favicon.ico'))errors.push(r.url())})
  await page.goto(new URL('#VA/22003',base).href)
  await page.locator('#title').filter({hasText:'22003'}).waitFor()
  assert.match(await page.locator('#details').innerText(),/16,530/)
  await page.locator('[data-help=extra]').first().click()
  assert.match(await page.locator('#dialogContent').innerText(),/17\.63/)
  await page.locator('#dialogNav [data-section=sources]').click()
  await page.locator('#origins summary').first().click()
  assert.match(await page.locator('#origins').innerText(),/290/)
  await page.keyboard.press('Escape')
  const meta=await (await page.request.get(new URL('data/manifest.json',base).href)).json()
  if(meta.estimates){
    await page.goto(new URL('?basis=parcels#TX/77833',base).href)
    await page.locator('.sampleNote').filter({hasText:'352'}).waitFor()
    await page.locator('#export').click()
    const [download]=await Promise.all([page.waitForEvent('download'),page.locator('[data-file=json]').click()])
    const [row]=JSON.parse(await readFile(await download.path(),'utf8'))
    assert.equal(row.zcta,'77833')
    assert.equal(row.basis,'equal_area_grid')
    assert.equal(row.snapshot_version,meta.version)
    assert.equal(row.parcel_records,0)
    assert.equal(row.sample_cells,352)
    assert.equal(row.accredited_routes,202)
    assert.equal(row.median_clinic_minutes,59.23)
    assert.equal(row.median_accredited_minutes,75.96)
    assert.equal(row.low_paired_coverage,false)
    assert.equal(row.few_paired_routes,false)
    await page.keyboard.press('Escape')
  }
  await page.goto(new URL('?basis=housing#TX/77833',base).href)
  await page.locator('#details').filter({hasText:'10,212'}).waitFor()
  assert.deepEqual(errors,[])
  console.log('PASS real aggregate lookups and available layers')
} finally {await browser.close()}
