// Validate the kit's closed subset of JSON Schema even when the browser doesn't.
function accepts(s,x){
 if(s.enum&&!s.enum.includes(x))return false
 switch(s.type){
  case 'object':
   if(!x||typeof x!=='object'||Object.getPrototypeOf(x)!==Object.prototype)return false
   return Object.keys(x).length>=(s.minProperties??0)
    &&(s.required??[]).every(k=>Object.hasOwn(x,k))
    &&Object.keys(x).every(k=>Object.hasOwn(s.properties,k)&&accepts(s.properties[k],x[k]))
  case 'array':
   return Array.isArray(x)&&x.length>=(s.minItems??0)&&x.length<=s.maxItems&&x.every(v=>accepts(s.items,v))
  case 'string':
   return typeof x==='string'&&x.length<=(s.maxLength??256)&&x.length>=(s.minLength??0)
    &&(!s.pattern||new RegExp(s.pattern).test(x))
  case 'integer':return Number.isSafeInteger(x)&&x>=s.minimum&&x<=s.maximum
  case 'boolean':return typeof x==='boolean'
  default:return false
 }
}

// Mount only explicit public capabilities. Never opt in to cross-origin discovery.
export async function registerPublicTools(tools,host=globalThis){
 const manager=[host.toolManager,host.document?.modelContext,host.navigator?.modelContext]
  .find(m=>typeof m?.registerTool==='function')
 if(!manager)return ()=>{}
 const modern=manager===host.toolManager
 const lifetime=new AbortController(),registered=[]
 function dispose(){
  lifetime.abort()
  if(!modern)for(const name of registered.splice(0))manager.unregisterTool?.(name)
 }
 try{
  for(const {name,description,inputSchema,outputSchema,readOnly=false,execute} of tools){
   const annotations={readOnlyHint:readOnly}
   const invoke=async(input,{signal}={})=>{
    signal?.throwIfAborted()
    if(!accepts(inputSchema,input))throw new TypeError('Invalid tool arguments')
    let result
    try{result=await execute(input,signal)}
    catch{signal?.throwIfAborted();throw Error('Public operation unavailable for this selection')}
    signal?.throwIfAborted()
    return modern?result:{content:[{type:'text',text:JSON.stringify(result)}]}
   }
   const properties={description,inputSchema,outputSchema,annotations}
   const tool=modern?{name,naturalLanguageProperties:properties,execute:invoke}:{name,...properties,execute:invoke}
   await manager.registerTool(tool,{signal:lifetime.signal})
   registered.push(name)
  }
  return dispose
 }catch(error){
  dispose()
  throw error
 }
}
