'use strict';
(()=>{
const bank={},pending={};
window.loadPlans=(name,plans)=>{bank[name]=plans};
function retrieve(name){
 if(!pending[name])pending[name]=new Promise((resolve,reject)=>{
  const script=document.createElement('script');
  script.src='data/plans-'+name+'.js?v=9';
  script.onload=()=>bank[name]?resolve(bank[name]):reject();
  script.onerror=()=>{delete pending[name];reject()};
  document.head.append(script);
 });
 return pending[name];
}
const html=s=>'<pre>'+clean(s)+'</pre>';
window.inspectPlans=async(name,time,pilots)=>{
 stopClips();
 const title='Qwen decisions · '+time.toFixed(1)+' s';
 modal(title,'<p>Reading the flight record…</p>');
 let plans;
 try{plans=await retrieve(name)}
 catch{if($('modal').open)$('dialogContent').innerHTML='<p>Unable to read this flight. Check the connection and try again.</p>';return}
 if(!$('modal').open||$('dialogTitle').textContent!==title)return;
 const rosters=new Map();
 for(const [ref,p] of Object.entries(plans)){
  if(!rosters.has(p.i))rosters.set(p.i,[]);
  rosters.get(p.i).push({ref,...p});
 }
 const list=[...new Set([...pilots,...rosters.keys()])];
 $('dialogContent').innerHTML='<div class="planSelect"><label>Aircraft <select id="planPilot"></select></label> <label>Applied decision <select id="planChoice"></select></label></div><div id="planDetail"></div>';
 const p=$('planPilot'),q=$('planChoice');
 p.innerHTML=list.map(i=>option(i,vehicle(i)+(pilots.includes(i)?' · on screen':''))).join('');
 function decision(){
  const item=rosters.get(+p.value)[+q.value];
  const r=item&&{...item,images:item.images.map(([label,hash,path])=>[label,hash,path||requestImage(hash)])};
  const body=$('planDetail');
  if(!r){body.innerHTML='<p>Local control was active. The first model decision had yet to arrive. Select another time above to read a decision.</p>';return}
  const pics=r.images.map(([key,hash,path])=>'<figure>'+(path?'<a href="'+clean(path)+'" target="_blank" rel="noopener"><img loading="lazy" alt="'+clean(key)+'" src="'+clean(path)+'"></a>':'')+'<figcaption>'+clean(key)+'<br><code>'+clean(hash)+'</code></figcaption></figure>').join('');
  body.innerHTML='<p><strong>'+clean(r.ref)+'</strong> · Input at '+r.t.toFixed(1)+' s · Applied at '+r.applied.toFixed(1)+' s</p><h4>Model reply</h4>'+html(JSON.stringify(r.answer,null,2))+'<h4>Image inputs and SHA-256</h4><div class="planPics">'+pics+'</div>'+(r.images.every(a=>a[2])?'':'<p>Images for this request are archived locally. The public copy includes their hashes.</p>')+(r.system?'<h4>System prompt</h4>'+html(r.system):'')+'<h4>Request</h4>'+html(r.prompt);
 }
 function pilot(){
  const rows=rosters.get(+p.value);
  const index=rows.reduce((n,r,j)=>r.applied<=time+.000001?j:n,-1);
  q.innerHTML=(index<0?option(-1,'Before first plan'):'')+rows.map((r,i)=>option(i,r.applied.toFixed(1)+' s · '+(r.answer.skill||r.answer.action))).join('');
  q.value=index;decision();
 }
 p.onchange=pilot;q.onchange=decision;pilot();
};
})();
