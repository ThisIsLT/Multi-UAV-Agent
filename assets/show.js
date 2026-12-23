'use strict';
(()=>{
const {cases,usage,roles,rounds}=window.flightRecords;
const video=$('movie'), value=(id,s)=>$(id).textContent=s;
const bind=(id,prop,update)=>$(id).querySelectorAll('button').forEach(button=>button.onclick=()=>update(button.dataset[prop]));
const titles={
 flight:['Air search in Tokyo','Sixteen aircraft leave one corner to search for 48 others. The external camera follows recorded paths. Facades are illustrative and the displayed scale applies only to the aircraft models.',7.5,[[0,'Departure',0,0],[16,'Descent',35,11],[23,'U11 follows U19',55,11],[36,'U58 sends an alert',404,58],[42,'U36 reacts',410,36],[49,'U08 closes in',422,8]]],
 district:['District B flight log','Three excerpts from the original District B map recording, with a synchronized local view. U00 and U15 both observe U41. Only U00 maintains the full five seconds. This earlier flight has its own clock.',72.25,[[0,'Fan-out'],[22,'U03 regains contact'],[50,'U15 reports to U00']]],
 ground:['One vehicle across five aircraft','Three pairs of aircraft follow the same SUV in Tokyo. The blue ticks mark reports used by the receiving controller. The camera poses are recorded. The HD views, target brackets and route are for review.',38.25,[[0,'U08 to U04',18,8],[18,'U00 to U01',45,0],[31,'U01 to U02',58,1]]],
 yard:['Formation, guidance and delivery','Five aircraft form a circle, a speaker guides a listener, and two collectors transfer four parcels to two receivers. Flight between recorded rounds and winch movements are illustrated.',0,[[0,'Formation'],[16,'Radio guidance'],[32.125,'Parcel transfer']]]
};
let current='flight';
const url=(run,frame,actor)=>'?run='+run+'&frame='+frame+'&actor='+actor+'#replay';
function openRecord(e){
 if(e.metaKey||e.altKey||e.ctrlKey||e.shiftKey||!runs)return;
 e.preventDefault();stopClips();
 const link=e.currentTarget,q=new URL(link.href).searchParams;
 choose(q.get('run'),+q.get('frame'),+q.get('actor'));
 if(location.protocol.startsWith('http'))history.replaceState(null,'',link.href);
 else location.hash='replay';
 $('replay').scrollIntoView();
}
const time=()=>$("begin").hidden&&video.readyState>=2&&(video.played.length||video.currentTime)?video.currentTime:titles[current][2];
function sync(){
 const t=time(),chapters=titles[current][3],row=chapters.filter(a=>a[0]<=t+.00001).pop();
 $('chapters').querySelectorAll('button').forEach(b=>b.setAttribute('aria-current',String(+b.dataset.start===row[0])));
 if(current==='district')return;
 let target;
 if(current==='yard'){
  const [,task,round]=rounds.filter(a=>a[0]<=t+.00001).pop();
  target=[task,round,0];
 }else{
  const sec=row[2]+Math.max(0,Math.min(t,video.duration||999)-row[0]-(video.ended ? .001 : 0));
  target=[current==='flight'?'air':'TurnEast',Math.floor(sec*4+1e-6),row[3]];
 }
 $('sync').href=url(...target);
}
function selectFilm(key){
 const [title,note,,chapters]=titles[key];
 if(key!==current){
  video.controls=false;$('begin').hidden=false;
  video.pause();current=key;
  video.poster='data/demos/'+key+'.jpg';
  video.src='data/demos/'+key+'.mp4';video.load();
 }
 tabs('filmTabs','film',key);
 video.setAttribute('aria-label',title);
 if(!video.played.length&&video.paused){video.controls=false;$('begin').hidden=false}
 value('filmNote',note);$('dlFilm').href=video.src;
 $('sync').hidden=key==='district';
 $('chapters').innerHTML=chapters.map(([t,name])=>'<button data-start="'+t+'"><span>'+Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')+'</span> '+name+'</button>').join('');
 bind('chapters','start',start=>{video.currentTime=+start;video.play().catch(()=>{})});
 sync();
}
function save(href,name){
 const a=document.createElement('a');a.href=href;a.download=name;document.body.append(a);a.click();a.remove();
}
$('capture').onclick=()=>{
 video.pause();const file=current+'-'+time().toFixed(3);
 if(!$("begin").hidden||video.readyState<2||(!video.currentTime&&!video.played.length))return save(video.poster,file+'.jpg');
 const canvas=document.createElement('canvas');canvas.width=video.videoWidth;canvas.height=video.videoHeight;
 canvas.getContext('2d').drawImage(video,0,0);
 try{
  canvas.toBlob(blob=>{
   if(!blob)return;
   const ref=URL.createObjectURL(blob);save(ref,file+'.png');setTimeout(()=>URL.revokeObjectURL(ref),15000);
  });
 }catch{
  modal('Save a frame','<p>Use the <a href="https://thisislt.github.io/Multi-UAV-Agent/#demos">online viewer</a> or serve this directory over HTTP to export frames.</p>');
 }
};
bind('filmTabs','film',selectFilm);
$('begin').onclick=()=>video.play().catch(()=>{video.controls=true;$('begin').hidden=true});
video.onplay=()=>{pause();stopTrace();video.controls=true;$('begin').hidden=true};
video.onemptied=()=>{video.controls=false;$('begin').hidden=false};
video.onpause=video.ontimeupdate=video.onseeked=video.onloadedmetadata=sync;
$('sync').onclick=$('toTrace').onclick=openRecord;
selectFilm(current);
const figures={
 agent:'Perception supplies observations. Communication delivers peer reports. Memory stores local tracks. Planning selects a skill and tool. Execution checks the proposal and issues flight and camera commands.',
 timing:'While Qwen evaluates a request, the controller continues with the previous plan. Each 250 ms cycle has five physics steps. Sensing and control run in sequence within the cycle.',
 exchange:'U58 broadcasts a sighting. U36 updates its track, selects a cover route and asks for a more recent observation. The reply references a report already sent.'
};
function figure(id){
 tabs('figTabs','fig',id);$('vector').href=$('diagram').src='assets/architecture/'+id+'.svg';
 $('diagram').alt=figures[id];value('figCaption',figures[id]+' Select the figure to enlarge it.');
}
bind('figTabs','fig',figure);figure('agent');

const modules=['Perception','Communication','Memory','Planning','Execution'];
const sec=x=>x==null?'—':x.toFixed(2)+' s';
const pretty=v=>clean(typeof v==='string'?v:JSON.stringify(v,null,2));
function table(cols,rows){
 return '<div class="wide"><table><thead><tr>'+cols.map(v=>'<th>'+clean(v)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+clean(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function detail(label,v){return '<details><summary>'+clean(label)+'</summary><pre>'+pretty(v)+'</pre></details>'}
function shot(id,caption){
 return '<a class="camera" target="_blank" rel="noopener" href="data/views/'+id+'.jpg"><img alt="'+clean(caption)+'" src="data/views/'+id+'.jpg"><span>'+clean(caption)+' · '+id+'</span></a>';
}
const cameraPair=(c,t)=>['F','D'].map(name=>c.receiver+'-'+name+String(Math.round(t*4)).padStart(4,'0'));
const pictures=(ids,labels)=>'<div class="stills">'+ids.map((v,i)=>shot(v,labels[i])).join('')+'</div><small>HD reconstruction from recorded poses. Open a view to inspect it at full resolution.</small>';
function showInputs(c){
 return '<p class="prompt">'+clean(c.prompt)+'</p><small>'+clean(c.promptFormat)+'</small><div class="attachments">'+c.images.map(v=>{
 const file=v.path.split('/').pop();
 return '<a target="_blank" rel="noopener" title="SHA-256 '+v.sha256+'" href="assets/inputs/'+file+'"><img alt="'+file+'" src="assets/inputs/'+file+'">'+file+'</a>';
 }).join('')+'</div><small>Original request images at native resolution on opening. Teammates exchange reports. These images come from the aircraft making the request.</small>'+
 '<details><summary>Compare HD views at the same camera poses</summary>'+pictures(cameraPair(c,c.request),['Forward','Downward'])+'</details>';
}
let trace=cases[0],index=0,clock;
function stopTrace(){
 clearTimeout(clock);clock=null;value('animate','Play events');
}
window.stopTrace=stopTrace;
function selectEvent(i){
 const c=trace,events=c.events;
 index=Math.max(0,Math.min(i,events.length-1));
 const e=events[index],dt=e.t-c.shot;
 $('lanes').style.setProperty('--col',1+Math.round(dt*4));
 $('lanes').querySelectorAll('button').forEach(b=>{
  b.classList.toggle('past',+b.dataset.event<index);
  b.setAttribute('aria-pressed',String(+b.dataset.event===index));
 });
 $('earlier').disabled=index===0;$('later').disabled=index===events.length-1;
 value('atEvent',sec(e.t)+'  ·  '+(index+1)+' / '+events.length);
 const who=e.module==='Perception'?c.observingAircraft:e.title==='Team alert'?c.sender:c.receiver;
 $('toTrace').href=url('air',Math.round(e.t*4),+who.slice(1));
 value('toTrace','Map · '+who+' ↗');
 const eventTitle='<h3>'+clean(e.module)+'  /  '+clean(e.title)+'</h3>';
 const io='<div class="io"><p><b>Input</b>'+clean(e.input)+'</p><p><b>Output</b>'+clean(e.output)+'</p></div>';
 let more='';
 if(e.module==='Perception'){
  more=pictures([c.sourceFrame],[c.observingAircraft+' forward view'])+detail('Detection fields',c.detection);
 }else if(e.module==='Communication'){
  const ids=[...(e.input+' '+e.output).matchAll(/#(\d+)/g)].map(m=>+m[1]);
  const subset=c.radio.filter(p=>ids.includes(p.seq)||[p.issued,p.consumed].includes(e.t));
  const packets=subset.length?subset:c.radio;
  more=packetTable(packets)+detail('Message fields',packets);
 }else if(e.module==='Memory'){
  const m=c.memory;
  more=table(['Local key','Source','Age','Updates','Range','Position (m)'],[[m.key,m.source,sec(m.age),m.updates,m.distance+' m',vec(m.position)]])+detail('Track state and active keys',m);
 }else if(e.module==='Planning'){
  more=e.t===c.request?showInputs(c):'<pre>'+pretty(c.decision)+'</pre><p class="note">Parsed response from '+clean(c.model)+' · '+clean(c.id)+'</p>';
 }else if(e.title==='Tool call'){
  more='<p><code>'+clean(c.decision.skill)+' → '+clean(c.decision.tool)+'('+clean(c.tool.key)+')</code></p>'+pictures([c.tool.frame],['Observation used by the controller'])+detail('Tool input and result',{decision:c.decision,tool:c.tool});
 }else{
  more='<div class="beforeAfter">'+pictures(cameraPair(c,c.effective),['Forward at activation','Downward at activation'])+pictures(cameraPair(c,c.effective+.25),['Forward after 0.25 s','Downward after 0.25 s'])+'</div>'+
   table(['State','Position (m)','Velocity (m/s)'],[c.poseAtActivation,c.poseAfterCycle].map(s=>[sec(s.t),vec(s.position),vec(s.velocity)]))+detail('Command, camera settings and resulting pose',{action:c.action,poseAtActivation:c.poseAtActivation,poseAfterCycle:c.poseAfterCycle});
 }
 $('eventBody').innerHTML=eventTitle+io+more+'<p class="recordRef">'+clean(e.source)+'</p>';
 const item=$('lanes').querySelector('[aria-pressed=true]');
 if(item){
  const a=$('lanes').getBoundingClientRect(),b=item.getBoundingClientRect();
  if(b.right>a.right||b.left<a.left+120)$('lanes').scrollLeft+=b.left-(a.left+a.width*.65);
 }
}
function packetTable(rows){
 return table(['Packet','Kind','From','Sent','Arrival','Read','Report','Query'],rows.map(p=>['#'+p.seq,p.kind,p.sender,sec(p.issued),sec(p.arrived),sec(p.consumed),p.report||'—',p.query||'—']));
}
function pickCase(id){
 stopTrace();trace=cases[+id];
 const c=trace;tabs('caseTabs','case',String(id));
 const n=1+Math.round(4*(c.events.at(-1).t-c.shot));
 value('caseTitle',c.id+'  ·  '+c.decision.skill+' / '+c.decision.tool);
 value('latency','API '+c.apiSeconds.toFixed(3)+' s  ·  request to motion '+(c.effective-c.request).toFixed(2)+' s');
 const col=t=>Math.round((t-c.shot)*4)+1;
 let markup='<div class="laneChart" style="--n:'+n+';min-width:'+(120+44*n)+'px"><div class="lane"><b>Sim time (s)</b><div class="line">';
 for(let i=0;i<n;i++)markup+='<span>'+(i%2===0||n<=8?(c.shot+i/4).toFixed(2):'')+'</span>';
 markup+='</div></div>';
 modules.forEach(name=>{
  markup+='<div class="lane"><b>'+name+'</b><div class="line">';
  if(name==='Planning')markup+='<div class="pending" style="grid-column:'+col(c.request)+' / '+(col(c.adopted)+1)+'">Qwen</div>';
  if(name==='Execution')markup+='<div class="previous" style="grid-column:'+col(c.request)+' / '+col(c.adopted)+'">'+c.cycles[0].controller+'</div>';
  c.events.forEach((event,i)=>{
   if(event.module!==name)return;
   const label=clean(sec(event.t)+' · '+event.title);
   markup+='<button data-event="'+i+'" aria-label="'+label+'" title="'+label+'" style="grid-column:'+col(event.t)+'">'+(i+1)+'</button>';
  });
  markup+='</div></div>';
 });
 $('lanes').innerHTML=markup+'</div>';
 bind('lanes','event',j=>{stopTrace();selectEvent(+j)});
 $('timingData').innerHTML='<p>Each row is one 250 ms cycle. Physics advances in five steps while sensing and control run. The times below measure elapsed work and can overlap.</p>'+
 table(['Sim time','Active request','Skill','Sensing (ms)','Control (ms)','Physics (ms)'],c.cycles.map(v=>[sec(v.t),v.controller,v.skill,v.sensorMs,v.controlMs,v.physicsMs]))+
 '<p>The controller accepted '+clean(c.id)+' at '+sec(c.adopted)+' and applied the command at '+sec(c.effective)+'. Arrival and inbox read times are separate.</p>'+packetTable(c.radio)+detail('Flight record references and image hashes',{sources:c.sources,images:c.images})+detail('Cycle timestamps',c.cycles);
 value('limits',c.limits);selectEvent(0);
}
$('caseTabs').innerHTML=cases.map((c,i)=>'<button data-case="'+i+'">'+clean(c.title)+'</button>').join('');
bind('caseTabs','case',pickCase);pickCase(0);
$('earlier').onclick=()=>{stopTrace();selectEvent(index-1)};
$('later').onclick=()=>{stopTrace();selectEvent(index+1)};
$('animate').onclick=()=>{
 if(clock)return stopTrace();
 pause();video.pause();
 if(index===trace.events.length-1)selectEvent(0);
 value('animate','Pause');
 const advance=()=>{
  selectEvent(index+1);
  if(index===trace.events.length-1)stopTrace();
  else clock=setTimeout(advance,2350);
 };
 clock=setTimeout(advance,1750);
};

function contract(){
 const role=roles[+$('rolePick').value],name=$('skillPick').value,[when,tool,behavior]=role.skills[name];
 const example=cases.findIndex(c=>c.decision.skill===name);
 $('contract').innerHTML='<div class="io"><p><b>When to use '+clean(name)+'</b>'+clean(when)+'</p><p><b>Tool · '+clean(tool)+'</b>'+clean(behavior)+'</p></div>'+
 (example<0?'':'<button class="flat" id="actual">Inspect '+clean(cases[example].id)+' in the flight trace ↑</button>')+detail('Required fields and argument rules',{objective:role.objective,response:role.schema,arguments:role.arguments});
 if($('actual'))$('actual').onclick=()=>{
  pickCase(example);selectEvent(trace.events.findIndex(e=>e.title==='Tool call'));$('trace').scrollIntoView();
 };
}
function menu(){
 const index=+$('rolePick').value,role=roles[index];
 $('skillPick').innerHTML=Object.keys(role.skills).map(name=>option(name,name)).join('');
 $('skillPick').value=index?'conceal':'follow';
 $('roleFile').href='agent/flight/flight16x48/'+(index?'blue3':'search')+'_team.json';contract();
}
$('rolePick').onchange=menu;$('skillPick').onchange=contract;menu();
const examples=window.englishExamples;
function promptPart(){
 const x=examples[$('promptTask').value][$('promptPart').value];
 value('promptSample',typeof x==='string'?x:JSON.stringify(x,null,2));
}
function taskFields(){
 const x=examples[$('promptTask').value];
 $('promptPart').innerHTML=Object.keys(x).map(s=>option(s,cap(s))).join('');
 promptPart();
}
$('promptTask').innerHTML=Object.keys(examples).map(k=>option(k,tasks[k]?.[0]||cap(k))).join('');
$('promptTask').onchange=taskFields;$('promptPart').onchange=promptPart;taskFields();
const fmt=x=>x.toLocaleString('en-US');
$('byTask').querySelector('tbody').innerHTML=usage.map(row=>{
 const title=row.group==='Archive'?clean(row.name)+' (separate)':'<a href="?run='+row.id+'#replay">'+clean(row.name)+'</a>';
 return '<tr><td>'+title+'</td><td>'+fmt(row.measured)+' / '+fmt(row.requests)+'</td>'+['input','image','output','total'].map(k=>'<td>'+fmt(row[k])+'</td>').join('')+'</tr>';
}).join('');
if(location.hash==='#usage')$('costs').open=true;
document.querySelector('[href="#usage"]').addEventListener('click',()=>{$('costs').open=true});
})();
