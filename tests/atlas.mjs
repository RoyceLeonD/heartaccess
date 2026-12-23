// Real aggregate smoke test. No mock network and no location data from the browser.
import assert from 'node:assert/strict'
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
  await page.goto(new URL('?basis=housing#TX/77833',base).href)
  await page.locator('#details').filter({hasText:'10,212'}).waitFor()
  assert.deepEqual(errors,[])
  console.log('PASS published parcel and housing lookups')
} finally {await browser.close()}
