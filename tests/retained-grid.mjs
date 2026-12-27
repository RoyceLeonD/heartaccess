// Run an overlap even on the original, gap-only release. For an expanded atlas
// also exercise an unmodified real overlap, preferring sparse parcel coverage.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {chromium} from 'playwright'
import {retainedGrids} from './retained-grid-data.mjs'

const base = new URL(process.argv[2])
assert.equal(base.hostname,'127.0.0.1')
const root = process.argv[3] || 'build/site'
const overlaps = retainedGrids(root)
const sampled = overlaps.filter(({grid}) => grid.sample_cells > 0)
  .sort((a,b) => a.parcel.accredited_routes - b.parcel.accredited_routes)
const parcel = JSON.parse(readFileSync(join(root,'data/zip/VA.json'),'utf8')).find(r => r.zcta==='22003')
const grid = {
  cohort:'zip_grid_1km',state:'VA',state_name:'Virginia',zcta:parcel.zcta,parcel_records:parcel.records,
  sample_cells:12,source_blocks:20,accredited_routes:3,clinic_routes:4,clinic_only:1,no_path:0,no_road_300m:8,
  median_clinic_minutes:7,median_accredited_minutes:12,median_extra_minutes:4,median_clinic_miles:3,
  median_accredited_miles:5,delta_30_pct:0,paired_pct:25,clinic_pct_over_60:0,accredited_pct_over_60:0
}

async function exercise(browser,viewport,{parcel,grid},fixture) {
  const page = await browser.newPage({viewport,reducedMotion:'reduce',acceptDownloads:true})
  const errors = []
  page.setDefaultTimeout(15000)
  page.on('pageerror',e => errors.push(e.message))
  page.on('response',r => {if (r.status()>=400 && !r.url().endsWith('/favicon.ico')) errors.push(r.url())})
  if (fixture) {
    await page.route(url => url.pathname==='/data/estimates/zip/VA.json',route => route.fulfill({json:[grid]}))
  }
  const hash = '#'+grid.state+'/'+grid.zcta
  const openGrid = page.getByRole('button',{name:'View retained grid estimate',exact:true})
  const openParcels = page.getByRole('button',{name:'View parcel results',exact:true})
  function checkLink(url,basis) {
    assert.equal(url.hash,hash)
    assert.equal(url.searchParams.get('basis'),basis)
    assert.equal(url.searchParams.get('metric'),'miles')
    assert.equal(url.searchParams.get('destination'),'clinic')
  }
  async function checkExport(expected,basis) {
    await page.locator('#export').click()
    const [download] = await Promise.all([page.waitForEvent('download'),page.locator('[data-file=json]').click()])
    const rows = JSON.parse(readFileSync(await download.path(),'utf8'))
    assert.equal(rows.length,1)
    const row = rows[0]
    assert.equal(row.basis,basis)
    for (const key of ['state','zcta','cohort','records','sample_cells','parcel_records',
                       'accredited_routes','median_extra_minutes']) assert.equal(row[key],expected[key],key)
    await page.keyboard.press('Escape')
  }
  try {
    await page.goto(new URL('?basis=parcels&metric=miles&destination=clinic'+hash,base).href)
    await openGrid.waitFor()
    assert.equal(await page.locator('.sampleNote').count(),0)
    const parcelLabel = parcel.records === 1 ? 'covered parcel record' : 'covered parcel records'
    assert.ok((await page.locator('#lead').innerText()).startsWith(parcel.records.toLocaleString('en-US')+' '+parcelLabel+' in this ZIP area.'))
    // Turning off automatic gap filling must leave the explicit grid accessible.
    await page.locator('#gaps').uncheck()
    assert.equal(new URL(page.url()).searchParams.get('gaps'),'off')
    await openGrid.click()
    await openParcels.waitFor()
    assert.equal(new URL(page.url()).searchParams.has('gaps'),false)
    checkLink(new URL(page.url()),'grid')
    assert.equal(await page.locator('.sampleNote strong').innerText(),grid.sample_cells.toLocaleString('en-US')+' sampled cells')
    assert.doesNotMatch(await page.locator('#lead').innerText(),/no parcel/i)
    if (fixture) {
      const note = await page.locator('.sampleNote').innerText()
      assert.match(note,/Fewer than five/)
      assert.match(note,/below 50%/)
    }
    await checkExport(grid,'equal_area_grid')
    await page.locator('#cite').click()
    const link = new URL(await page.locator('[data-cite-kind=page] [data-copy]').getAttribute('data-copy'))
    checkLink(link,'grid')
    await page.goto('about:blank')
    await page.goto(new URL(link.search+link.hash,base).href)
    await page.locator('.sampleNote').waitFor()
    await openParcels.click()
    await openGrid.waitFor()
    checkLink(new URL(page.url()),'parcels')
    assert.equal(await page.locator('.sampleNote').count(),0)
    await checkExport(parcel,'residential_parcels')
    await page.locator('#useHousing').click()
    await page.locator('#useHousing[aria-pressed=true]').waitFor()
    await page.locator('#title').filter({hasText:grid.zcta}).waitFor()
    checkLink(new URL(page.url()),'housing')
    assert.equal(await openGrid.count(),0)
    assert.equal(await page.locator('.sampleNote').count(),0)
    assert.deepEqual(errors,[])
    console.log('PASS retained grid',fixture?'fixture':'real',hash,viewport.width,viewport.height)
  } finally {
    await page.close()
  }
}

const browser = await chromium.launch()
try {
  for (const viewport of [{width:1280,height:850},{width:375,height:812}]) {
    await exercise(browser,viewport,{parcel,grid},true)
    if (sampled.length) await exercise(browser,viewport,sampled[0],false)
  }
} finally {
  await browser.close()
}
