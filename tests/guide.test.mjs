import {citations, mapLink} from '../site/references.js'
import {test} from 'node:test'
import assert from 'node:assert/strict'
import {journeyFrame, gridCautions} from '../site/journey.js'
import {publishers, showTrace} from '../site/guide.js'

// Small, synthetic aggregate records only. Distances and times identify field mappings.
const row = {
  cohort:'all', records:12, clinic_routes:11, accredited_routes:10,
  median_clinic_minutes:7.5, median_accredited_minutes:25.25, median_extra_minutes:15.35,
  median_clinic_miles:2, median_accredited_miles:8,
  clinic_pct_over_60:0, accredited_pct_over_60:20,
  clinic_missing_pct:8.33, accredited_missing_pct:16.67
}

test('extra time uses paired differences, including a true zero',()=>{
  const summary=journeyFrame({row},2)
  assert.match(summary,/15\.35 min/)
  assert.match(summary,/25\.25 − 7\.50 = 17\.75 min/)
  assert.match(summary,/10 of 12/)
  assert.match(journeyFrame({row:{...row,median_extra_minutes:0}},2),/0\.00 min/)
})

test('the final step uses the active measure and destination',()=>{
  const expected = {
    minutes:['7.50 min','25.25 min'],miles:['2.00 mi','8.00 mi'],pct:['0.00%','20.00%'],
    extra:['15.35 min','15.35 min'],missing:['8.33%','16.67%']
  }
  for(const [metric,values] of Object.entries(expected)){
    for(const [i,destination] of ['clinic','accredited'].entries()){
      assert.ok(journeyFrame({row,metric,destination},3).includes('>'+values[i]+'<'))
    }
  }
})

test('null rows and missing pairs never render zero minutes',()=>{
  for(const absent of [undefined,null,{records:0},{records:4,accredited_routes:0,clinic_routes:2}]){
    for(let i=0;i<4;i++){
      const html=journeyFrame({row:absent},i)
      assert.doesNotMatch(html,/NaN|undefined|null|>0\.00 min/)
      if(i>=2)assert.match(html,/Unavailable/)
    }
  }
})

test('grid counts stay separate and reliability flags can overlap',()=>{
  const grid={...row,cohort:'zip_grid_1km',source_blocks:41,sample_cells:10,accredited_routes:4}
  const frame=journeyFrame({row:grid},0)
  assert.match(frame,/>10<.*sampled cells/s)
  assert.match(frame,/41 Census blocks/)
  assert.equal(gridCautions(grid).length,2)
  assert.deepEqual(gridCautions({...grid,accredited_routes:5}),[])
  assert.deepEqual(gridCautions(row),[])
  assert.match(journeyFrame({row:{...row,cohort:'housing_2020',blocks_with_housing:3}},0),/3 Census blocks/)
})

test('old CSV bundles join filters by source ID, respecting quotes, BOM and newlines',async()=>{
  const csv={
    './data/sources.csv':'\uFEFFsource_id,source_name\r\n7,"City, ""West"""\r\n12,County\r\n',
    './data/selection.csv':'source_id,eligible_sql\n12,blue\n7,"line one\nline two"'
  }
  const load=async path=>({ok:true,text:()=>csv[path]})
  const register=await publishers({},()=>assert.fail('unadvertised references fetched'),load)
  assert.equal(register.get('7').source_name,'City, "West"')
  assert.equal(register.get('7').eligible_sql,'line one\nline two')
  assert.equal(register.get('12').eligible_sql,'blue')
  const refs=await publishers({references:'references.json'},async()=>({7:{source_name:'Local'}}),()=>assert.fail('unnecessary CSV request'))
  assert.equal(refs.get('7').source_name,'Local')
})

test('source URLs respect the selected geography, layer and snapshot',async()=>{
  for(const [a,housing,expected] of [[row,false,'zip/VA.json'],[undefined,false,'zip/VA.json'],
    [{...row,cohort:'housing_2020',blocks_with_housing:4},true,'housing/zip/VA.json'],
    [{...row,cohort:'zip_grid_1km',source_blocks:30,sample_cells:12},false,'estimates/zip/VA.json']]){
    let markup
    await showTrace({a,housing,st:'VA',z:'00001',label:'Sample area',
      meta:{snapshot:'fixture-date',version:'fixture-version',sites:5,accredited:2},
      openDialog:(title,html)=>{markup=html},fmt:String,clean:String,anchor:(url,name)=>url+' '+name})
    assert.ok(markup.includes('./data/'+expected))
    assert.ok(markup.includes('fixture-version'))
    assert.doesNotMatch(markup,/NaN|undefined|null/)
  }
})


const context={
  st:'VA',z:'22003',label:'22003 · Annandale, VA',basis:'housing',gaps:false,
  meta:{snapshot:'2026-12-23',version:'fixture'},metric:'extra',active:'clinic',row,
  measure:{key:'median_extra_minutes',unit:' min',caption:'Median additional time'}
}
test('study and page citations preserve the paired result and only public controls',()=>{
  const {study,page}=citations({...context,streetRecord:'private',pin:[31.57,77.9]},'2026-12-24')
  assert.equal(study.url,'https://heartaccess.org/')
  assert.doesNotMatch(study.plain,/22003/)
  assert.match(study.plain,/Version 2026\.12\.23/)
  assert.equal(page.url,'https://heartaccess.org/?basis=housing&destination=clinic&metric=extra#VA/22003')
  for(const s of [page.plain,page.bib,page.ris]){
    assert.ok(s.includes(page.url))
    assert.match(s,/10 of 12 housing units with both drives/)
    assert.match(s,/15\.35 min/)
    assert.doesNotMatch(s,/private|31\.57/)
  }
  assert.match(page.plain,/Accessed 2026-12-24/)
  assert.match(page.ris,/Y2  - 2026\/12\/24/)
  assert.equal(mapLink({...context,basis:'parcel',z:''}),'https://heartaccess.org/?basis=parcels&destination=clinic&metric=extra&gaps=off#VA')
})
test('citations distinguish missing route shares, empty areas, zero and grid reliability',()=>{
  const missing=citations({...context,metric:'missing',measure:{key:'clinic_missing_pct',caption:'Missing routes',unit:'%'}})
  assert.match(missing.page.plain,/8\.33%\. 1 of 12 housing units without a route/)
  const empty=citations({...context,row:undefined})
  assert.match(empty.page.plain,/unavailable\. No qualifying housing units/)
  assert.doesNotMatch(empty.page.plain,/0 min|undefined|NaN/)
  const grid=citations({...context,basis:'grid',gaps:true,row:{sample_cells:12,accredited_routes:3,median_extra_minutes:0}})
  assert.match(grid.page.plain,/0 min\. 3 of 12 sampled cells with both drives/)
  assert.match(grid.page.plain,/Fewer than five paired routes\. Paired coverage below 50%/)
  assert.match(grid.page.url,/basis=parcels/)
  assert.doesNotMatch(grid.page.url,/gaps=off/)
})
