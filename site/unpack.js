// A short-lived, same-origin worker for already compressed geometry.
self.onmessage=async ({data})=>{
 try{
  const stream=new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'))
  self.postMessage({ok:true,value:await new Response(stream).json()})
 }catch{self.postMessage({ok:false})}
}
