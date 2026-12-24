'use strict';
(()=>{
 const pin='bec9eaa2fefe508830597d05b187b4205afe09de';
 const remote='https://raw.githubusercontent.com/ThisIsLT/Multi-UAV-Agent/'+pin+'/';
 const local=location.protocol==='file:'||['127.0.0.1','localhost','[::1]'].includes(location.hostname);
 const media=rel=>(local?'replay-media/':remote)+rel;
 const link=h=>'requests/'+h.slice(0,2)+'/'+h+'.jpg';
 window.flightMedia={pin,remote,local,media,link};
 window.requestImage=h=>media(link(h));
 document.addEventListener('error',e=>{
  const node=e.target;
  if(node instanceof HTMLImageElement&&local&&node.src.includes('/replay-media/')){
   node.src=remote+node.src.split('/replay-media/').pop();
   if(node.closest('a'))node.closest('a').href=node.src;
  }
 },true);
})();
