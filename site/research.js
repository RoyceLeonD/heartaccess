import {registerPublicTools} from './webmcp.js'

const root='https://heartaccess.org/'
const methods=root+'methodology'
const object=(properties,required=[])=>({type:'object',properties,required,additionalProperties:false})
const choices=(...values)=>({type:'string',enum:values})
const text={type:'string'},flag={type:'boolean'},number={type:'integer'}
const records=items=>({type:'array',items})
const limit={type:'integer',minimum:1,maximum:50}
const basis=choices('housing','parcels','grid')
const metric=choices('minutes','miles','pct','missing','extra')
const destination=choices('clinic','accredited')
const limitations='ZIP areas are Census approximations. Housing includes vacant units. Parcel coverage is incomplete. Grid cells are separate estimates excluded from totals. Missing values are not zero. Modeled drives do not describe individual trips.'

// Keep the published aggregate projection independent of future dataset columns.
const columns=`cohort state state_name zcta place county county_fips source_ids records
 housing_units blocks_with_housing building_screen source_blocks parcel_records sample_cells
 estimate_status few_paired_routes low_paired_coverage clinic_routes accredited_routes clinic_only
 no_road_300m no_position no_path clinic_over_60 accredited_over_60 clinic_over_120 accredited_over_120
 clinic_cross_state accredited_cross_state same_destination extra_30_plus accredited_only_over_60
 median_clinic_minutes p90_clinic_minutes median_accredited_minutes p90_accredited_minutes
 median_extra_minutes p90_extra_minutes median_clinic_miles median_accredited_miles top_clinic_id
 top_clinic_parcels top_accredited_id top_accredited_parcels top_clinic_units top_accredited_units
 top_clinic_cells top_accredited_cells clinic_pct_over_60 clinic_pct_over_120 accredited_pct_over_60
 accredited_pct_over_120 delta_30_pct area_count covered_areas unassigned_zcta zip_coverage_pct
 paired_pct clinic_missing_pct accredited_missing_pct`.split(/\s+/)

const optionalText={type:['string','null']}
const aggregate=object(Object.fromEntries(columns.map(key=>{
 if(['state','state_name','cohort','zcta','place','county','county_fips','source_ids','estimate_status'].includes(key))
  return [key,optionalText]
 return [key,{type:['number','null']}]
})))
aggregate.type=['object','null']

// The host supplies only the public atlas and map controls. Never read user-entered
// addresses, coordinates, current URL parameters or document contents.
export function mountResearch({meta,states,get,places,view,navigate,filters},host){
 const codes=Object.keys(states)
 const state=choices(...codes)
 const region={state:choices('US',...codes),zip:{type:'string',pattern:'^[0-9]{5}$',maxLength:5}}
 const selected=object(region,['state'])
 const input=object({...region,basis},['state'])
 const viewSchema=object({...region,metric,destination,basis,clinics:flag,gaps:flag,map:text})
 const {snapshot,version}=meta
 const provenance={snapshot,version,methodology:methods}
 const dataset=b=>b==='housing'?'data/housing/':b==='grid'?'data/estimates/':'data/'
 const publicUrl=({state,zip})=>state==='US'?root:root+'states/'+state+(zip?'/'+zip:'')
 const map=({state,zip,basis,metric,destination,gaps})=>{
  const params=new URLSearchParams({basis})
  if(metric)params.set('metric',metric)
  if(destination)params.set('destination',destination)
  if(basis==='parcels'&&gaps===false)params.set('gaps','off')
  return root+'?'+params+'#'+state+(zip?'/'+zip:'')
 }
 function current(){
  const {state,zip,basis,metric,destination,clinics,gaps}=view()
  const result={state,...zip&&{zip},basis,metric,destination,clinics,gaps}
  return {...result,map:map(result)}
 }
 async function check({state,zip}){
  if(zip&&(state==='US'||!(await places()).some(([z,s])=>z===zip&&s===state)))throw Error()
 }
 async function read({state,zip,basis=view().basis}){
  await check({state,zip})
  if(basis==='grid'&&(!zip||!meta.estimates))throw Error()
  const path=dataset(basis)+(zip?'zip/'+state:state==='US'?'national':'states')+'.json'
  const rows=await get('./'+path)
  const row=state==='US'?rows[0]:rows.find(r=>r.state===state&&(!zip||r.zcta===zip))
  const data=row?Object.fromEntries(columns.filter(k=>Object.hasOwn(row,k)).map(k=>[k,row[k]])):null
  return {...provenance,state,...zip&&{zip},basis,data,limitations,source:root+path,
   url:publicUrl({state,zip}),map:map({state,zip,basis,gaps:basis==='grid'})}
 }
 async function search({query,state,limit=10}){
  const q=query.trim().toLowerCase()
  const results=Object.values(states).filter(s=>(!state||s.state===state)&&
   (s.state.toLowerCase()===q||s.state_name.toLowerCase().startsWith(q)))
   .map(s=>({state:s.state,name:s.state_name,url:publicUrl(s)}))
  for(const [zip,st,place,county] of await places()){
   if(results.length>=limit)break
   if(state&&state!==st)continue
   if(zip.startsWith(q)||[place,county].some(s=>s&&(s+' '+st).toLowerCase().startsWith(q)))
    results.push({state:st,zip,place,county,url:publicUrl({state:st,zip})})
  }
  return {results:results.slice(0,limit)}
 }
 async function clinics({state,accredited,limit=20,offset=0}){
  const rows=(await get('./data/clinics.json')).filter(c=>(!state||state===c.state)&&
   (accredited===undefined||c.accredited_site===accredited))
  return {total:rows.length,results:rows.slice(offset,offset+limit)
   .map(({clinic_id,clinic,state,city,accredited_site,profile_url})=>({clinic_id,clinic,state,city,accredited_site,profile_url}))}
 }
 function download({scope,state,basis=view().basis,format='csv'}){
  if((scope==='zip')!==!!state||basis==='grid'&&(scope!=='zip'||format!=='json'||!meta.estimates))throw Error()
  const path=scope==='clinics'?'data/clinics':dataset(basis)+(scope==='zip'?'zip/'+state:scope)
  return {snapshot,version,format,url:root+path+'.'+format}
 }
 const result=object({snapshot:text,version:text,methodology:text,...region,basis,data:aggregate,
  limitations:text,source:text,url:text,map:text})
 const tool=(name,description,inputSchema,outputSchema,execute,readOnly=true)=>
  ({name,description,inputSchema,outputSchema,execute,readOnly})
 return registerPublicTools([
  tool('search_regions','Search atlas states, ZIP areas, places or counties locally. Use a state code to narrow results.',
   object({query:{type:'string',pattern:'\\S',maxLength:80},state,limit},['query']),object({results:records(object({...region,name:text,place:optionalText,county:optionalText,url:text}))}),search),
  tool('get_region_data','Read aggregate drives for US, state or state-qualified ZIP. Defaults to map basis. Grid requires a ZIP. Null means unavailable.',
   input,result,read),
  tool('compare_regions','Compare two to five regions on one basis. Grid requires ZIP areas.',
   object({regions:{type:'array',items:selected,minItems:2,maxItems:5},basis},['regions']),object({results:records(result)}),
   async({regions,basis})=>({results:await Promise.all(regions.map(r=>read({...r,basis})))})),
  tool('get_clinics','List public ACHA sites by state and accreditation. Use offset to page through results.',
   object({state,accredited:flag,limit,offset:{type:'integer',minimum:0,maximum:10000}}),object({total:number,results:records(object({clinic_id:number,clinic:text,state:text,city:text,accredited_site:flag,profile_url:text}))}),clinics),
  tool('list_articles','Find HeartAccess research, dated atlas snapshots, full text, figures, data downloads and RSS.',object({}),
   object({rss:text,articles:records(object({title:text,url:text,published:text,atlas_snapshot:text,markdown:text,figures:text,download:text}))}),
   async()=>{
    const {rss,articles}=await get('./ai-catalog.json')
    return {rss,articles:articles.map(({title,url,published,atlas_snapshot,markdown,figures,download})=>
      ({title,url,published,atlas_snapshot,markdown,figures,download}))}
   }),
  tool('get_methodology','Explain the driving model, geography, weighting and limitations.',object({}),
   object({snapshot:text,version:text,methodology:text,model:text,geography:text,housing:text,parcels:text,limitations:text}),
   ()=>({...provenance,model:meta.model,geography:meta.zcta,housing:meta.housing.basis,parcels:meta.coverage,limitations})),
  tool('get_data_sources','Get snapshot provenance, source tables, references and attribution.',object({}),
   object({snapshot:text,version:text,methodology:text,manifest:text,housing:text,parcels:text,credits:text,references:text}),
   ()=>({...provenance,manifest:root+'data/manifest.json',housing:root+'data/housing/sources.csv',
    parcels:root+'data/sources.csv',credits:root+'data/credits.csv',references:root+'data/references.json'})),
  tool('get_coverage','Get parcel county coverage and housing coverage nationally or by state.',object({state}),
   object({state:region.state,counties:number,represented:number,housing_units:number,limitations:text}),async({state})=>{
    const {counties,represented}=(await get('./data/coverage.json'))[state||'US']
    return {state:state||'US',counties,represented,
     housing_units:state?(await get('./data/housing/states.json')).find(r=>r.state===state).housing_units:meta.housing.housing_units,limitations}
   }),
  tool('get_citation','Cite a US, state or state-qualified ZIP data snapshot and basis.',input,
   object({citation:text,map:text,source:text,url:text}),async args=>{
    const {state,zip,basis,map,source,url}=await read(args)
    const citation=`DSouza, Royce. (${snapshot.slice(0,4)}). HeartAccess: U.S. driving access to adult congenital heart care (Version ${snapshot.replaceAll('-','.')}) [Data set and interactive atlas]. ${state} ${zip||''} (${basis}), snapshot ${version}. ${url}`
    return {citation,map,source,url}
   }),
  tool('export_data','Return a public CSV or JSON URL. ZIP exports require state. Grid supports state ZIP JSON only.',
   object({scope:choices('national','states','zip','clinics'),format:choices('csv','json'),basis,state},['scope']),
   object({snapshot:text,version:text,format:text,url:text}),download),
  tool('navigate_map','Show US, a state or a state-qualified ZIP in the interactive map.',selected,viewSchema,
   async(args,signal)=>{
    await check(args)
    signal?.throwIfAborted()
    await navigate(args.state,args.zip)
    const v=current()
    if(v.state!==args.state||v.zip!==args.zip)throw Error()
    return v
   },false),
  tool('set_map_filters','Change the displayed metric, destination class or clinic markers.',
   {...object({metric,destination,clinics:flag}),minProperties:1},viewSchema,args=>{filters(args);return current()},false),
  tool('get_current_view','Read public region and map filters only.',object({}),viewSchema,current)
 ],host)
}
