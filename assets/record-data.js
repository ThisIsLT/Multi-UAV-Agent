'use strict';
// The script wrapper allows inspection from a local checkout, including file: URLs.
(()=>{
 const blocks=new Map();
 window.flightBlob=(key,encoded)=>{
  const job=(async()=>{
   const data=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
   const stream=new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'));
   return JSON.parse(await new Response(stream).text());
  })();
  job.catch(()=>{});
  blocks.set(key,job);
 };
 window.readFlightData=async(key,url)=>{
  if(!blocks.has(key))await script(url||'data/records/'+key+'.js?v=11');
  if(!blocks.has(key))throw Error('Missing flight record '+key);
  return blocks.get(key);
 };
})();
