import test from 'node:test'
import assert from 'node:assert/strict'
import {mountResearch} from '../site/research.js'

const va={state:'VA',zip:'22003'}
async function setup(){
 const tools={},urls=[]
 const meta={snapshot:'2026-12-23',version:'release',estimates:{},model:'Car',zcta:'2020',
  coverage:'Incomplete',housing:{basis:'Housing units',housing_units:9}}
 const states={VA:{state:'VA',state_name:'Virginia'},MA:{state:'MA',state_name:'Massachusetts'}}
 const files={
  'housing/zip/VA.json':[{state:'VA',zcta:'22003',records:3,median_clinic_minutes:null,secret:'hidden'}],
  'housing/zip/MA.json':[], 'estimates/zip/VA.json':[{state:'VA',zcta:'22003',sample_cells:7}],
  'national.json':[{cohort:'all',records:5}],
  'coverage.json':{US:{represented:2,counties:3},VA:{represented:1,counties:2}},
  'clinics.json':[{clinic_id:9,state:'VA',accredited_site:true,secret:'hidden'}]
 }
 const view={state:'US',basis:'housing',metric:'minutes',destination:'clinic',clinics:false,gaps:false,secret:'hidden'}
 await mountResearch({meta,states,
  get:async path=>{urls.push(path);return files[path.slice(7)]},
  places:async()=>[['22003','VA','Annandale','Fairfax County'],['02108','MA','Boston','Suffolk County']],
  view:()=>view,navigate:(state,zip)=>Object.assign(view,{state,zip}),filters:args=>Object.assign(view,args)
 },{toolManager:{registerTool(t){tools[t.name]=t}}})
 return {call:(name,input={})=>tools[name].execute(input),tools,urls}
}
test('public tools preserve state, leading zeros, null values and release provenance',async()=>{
 const {call,tools}=await setup()
 assert.equal(Object.keys(tools).length,12)
 for(const t of Object.values(tools)){
  const props=t.naturalLanguageProperties
  assert.equal(props.inputSchema.additionalProperties,false)
  assert.equal(props.outputSchema.type,'object')
  assert.equal(props.annotations.readOnlyHint,!['navigate_map','set_map_filters'].includes(t.name))
 }
 assert.equal((await call('search_regions',{query:'Boston'})).results[0].zip,'02108')
 const r=await call('get_region_data',va)
 assert.equal(r.url,'https://heartaccess.org/states/VA/22003')
 assert.equal(r.data.median_clinic_minutes,null)
 assert.ok(!('secret' in r.data))
 assert.equal((await call('get_region_data',{state:'US',basis:'parcels'})).data.records,5)
 const grid=await call('get_region_data',{...va,basis:'grid'})
 assert.equal(grid.data.sample_cells,7)
 assert.equal(grid.map,'https://heartaccess.org/?basis=grid#VA/22003')
 const comparison=await call('compare_regions',{regions:[va,{state:'MA',zip:'02108'}]})
 assert.deepEqual(comparison.results.map(r=>r.data?.records??null),[3,null])
 assert.equal((await call('get_methodology')).model,'Car')
 assert.equal((await call('get_data_sources')).version,'release')
 assert.match((await call('get_citation',va)).citation,/2026.12.23.*22003/)
 assert.equal((await call('get_coverage')).represented,2)
 assert.equal((await call('export_data',{scope:'zip',state:'MA'})).url,'https://heartaccess.org/data/housing/zip/MA.csv')
 const clinics=await call('get_clinics',{state:'VA',accredited:true})
 assert.equal(clinics.total,1)
 assert.ok(!JSON.stringify(clinics).includes('hidden'))
})
test('only explicit controls mutate the map and output excludes private context',async()=>{
 const {call}=await setup()
 await call('navigate_map',va)
 await call('set_map_filters',{metric:'miles',clinics:true})
 const view=await call('get_current_view')
 assert.equal(view.zip,'22003')
 assert.equal(view.metric,'miles')
 assert.equal(view.clinics,true)
 assert.ok(!JSON.stringify(view).includes('hidden'))
})
test('malformed and mismatched requests are rejected before a fetch or map change',async()=>{
 const {call,urls}=await setup()
 for(const [name,args] of [
  ['get_region_data',{state:'../admin'}],['get_region_data',{state:'US',zip:'22003'}],
  ['get_region_data',{state:'VA',zip:22003}],['get_current_view',{extra:true}],
  ['navigate_map',{state:'MA',zip:'22003'}],['set_map_filters',{clinics:'yes'}],
  ['set_map_filters',{}],['get_clinics',{limit:200}],['search_regions',{query:' '}],
  ['compare_regions',{regions:[va]}],['export_data',{scope:'zip'}],['export_data',{scope:'../'}]
 ])await assert.rejects(call(name,args))
 assert.deepEqual(urls,[])
 assert.equal((await call('get_current_view')).state,'US')
})
