'use strict';
const $=id=>document.getElementById(id);
const clean=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const cap=s=>String(s??'').replaceAll('_',' ').replace(/^./,x=>x.toUpperCase());
const vehicle=i=>'U'+String(i).padStart(2,'0');
const vec=p=>p?.slice(0,3).map(x=>Number(x).toFixed(1)).join(', ')||'—';
const option=(x,t)=>'<option value="'+clean(x)+'">'+clean(t)+'</option>';
const pair=(k,v)=>'<div class="pair"><span>'+clean(k)+'</span><b>'+clean(v)+'</b></div>';
const entry=(k,t)=>'<div class="entry"><strong>'+clean(k)+'</strong>'+t+'</div>';
const stamp=t=>Math.floor(t/60)+':'+(t%60).toFixed(2).padStart(5,'0');
const tabs=(area,attr,key)=>$(area).querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset[attr]===key));
const tasks={
 air:['Search and evasion','Sixteen searchers leave one corner of a 1.5 km square. A target needs continuous coverage within 5 m for 5 s and visibility at all 21 exposures. Searchers can hand off coverage. Both teams have a 4 m/s speed limit.'],
 StaticStable:['Static vehicles','Localize and classify 120 parked vehicles. Match reports to distinct vehicles within 3 m.'],
 AtlasExtraStatic:['Extended gallery','Compare candidates with extra reference views. Classify and localize 120 parked vehicles.'],
 TaskCodes:['Class filter','Find the 30 vehicles in the requested set of 15 classes among 76 vehicles. Reports on other classes count separately.'],
 MixedV3:['Moving vehicles','Find static and moving vehicles in one area and estimate which tracks are in motion.'],
 TurnEast:['East turns','Maintain identity through turns and camera handoffs. Twelve of the 76 vehicles move.'],
 TurnWest:['West turns','Inspect a second layout and follow moving vehicles through turns and brief gaps.'],
 coverage:['Coverage','Keep all three landmarks within 3 m of a team member for three rounds.'],
 pursuit_evasion:['Pursuit and evasion','Bring two pursuers within 6 m of the evader at the same time.'],
 guided_navigation:['Guided navigation','Use a speaker’s message to guide the listener within 3 m of the assigned goal for three rounds.'],
 private_communication:['Private communication','Send a symbol to the receiver. Success requires a correct receiver answer and an incorrect guess by the fixed observer.'],
 circular_formation:['Circle formation','Hold assigned slots on a circle of radius 22 m for three rounds.'],
 line_formation:['Line formation','Hold slots on a 56 m line with less than 3 m of error for three rounds.'],
 world_communication:['Team communication','Use a leader’s reports to keep contact with foragers. Compare cumulative reward over a fixed horizon.'],
 collection_delivery:['Pickup and delivery','Each collector can carry one package. Use pickup or handover within 3 m of the package or the matching receiver. Open the close-ups to inspect the eight transfers.'],
 goal_concealment:['Goal concealment','Approach the true goal while limiting what the adversary can infer. Compare team reward over a fixed horizon.']
};
const chunks={},loads={},images=new Map();
let runs,key,run,group,tick=0,actor=0,playing=false,timer,zoom=false,mode=0,focus,raw,version=0,positions=[],liftTimer;
function script(src){
 if(loads[src])return loads[src];
 return loads[src]=new Promise((resolve,reject)=>{
  const el=document.createElement('script');el.src=src;el.onload=resolve;
  el.onerror=()=>{delete loads[src];reject(new Error('Cannot read '+src))};document.head.append(el);
 });
}
function picture(src){
 if(!images.has(src)){
  const img=new Image();
  images.set(src,new Promise((resolve,reject)=>{img.onload=()=>resolve(img);img.onerror=()=>{images.delete(src);reject(new Error('Cannot read '+src))};img.src=src}));
  if(images.size>18)images.delete(images.keys().next().value);
 }
 return images.get(src)
}
window.receiveFrames=([name,n,data])=>{chunks[name+'-'+n]=data};
function frames(name,n){
 const id=name+'-'+n;
 if(chunks[id])return Promise.resolve(chunks[id]);
 const src='data/'+name+'/trace-'+n+'.js?v=11';
 if(name==='air')return readFlightData('legacy-'+id,src).then(row=>window.receiveFrames(row)).then(()=>chunks[id]);
 return script(src).then(()=>{
  if(!chunks[id]){delete loads[src];throw new Error('Missing replay data in '+src)}
  return chunks[id]
 });
}
function get(k){return chunks[key+'-'+Math.floor(k/run.chunk)]?.[k%run.chunk]}
// A shared link can open the final sample before any of its history is cached.
// Load the current chunk first and bound the concurrent history requests.
async function replayFrames(name,n,v){
 const current=frames(name,n);
 if(!n||runs[name].group==='yard')return current;
 let previous=n-1;
 async function historyWorker(){
  while(previous>=0&&v===version){
   const part=previous--;
   if(!chunks[name+'-'+part])await frames(name,part);
  }
 }
 const [data]=await Promise.all([current,...Array.from({length:Math.min(3,n)},historyWorker)]);
 return data
}
function choose(name,at,user){
 window.referenceRecords?.();
 if(!Object.hasOwn(runs,name))name='air';
 pause();key=name;run=runs[key];group=run.group;
 const air=group==='air',yard=group==='yard',ground=group==='ground',sum=run.summary;
 zoom=false; mode=0;$('truth').checked=false;
 const ids=yard?run.config.controlled:Array.from({length:run.agents},(_,i)=>i);
 actor=ids.includes(user)?user:air?11:ground?1:0;
 $('actor').innerHTML=ids.map(i=>option(i,vehicle(i)+' · '+(air?(i<16?'Search':'Evasion'):yard?cap(run.config.roles[i]):'Survey'))).join('');$('actor').value=actor;
 $('tasks').innerHTML=air?'':Object.keys(tasks).filter(k=>runs[k].group===group).map(k=>'<button data-task="'+k+'">'+tasks[k][0]+'</button>').join('');
 tabs('group','group',group);tabs('tasks','task',name);
 $('mission').textContent=tasks[key][0];
 $('detail').textContent='Tokyo  /  '+run.agents+' aircraft  /  '+run.hz+' Hz  /  '+(yard?sum.rounds/run.hz:run.frames/run.hz)+' s  /  Seed '+run.config.seed;
 $('objective').innerHTML='<strong>Objective. </strong>'+tasks[key][1];
 $('config').href='configs/'+group+'.json';$('lift').hidden=key!=='collection_delivery';$('catalog').hidden=!ground;
 $('truthWrap').hidden=!ground;
 flightLegend();
 $('events').innerHTML=air?'<label for="jump">Observation windows</label><select id="jump">'+option('', 'Jump to an event')+run.found.map((e,i)=>option(i,stamp(e.start)+' · '+vehicle(e.first)+' → '+vehicle(e.i))).join('')+'</select>':
 yard?'Round 0 to '+sum.rounds+' · terminal view included':'38 classes · '+sum.task_n+' task vehicles · 3 m match radius';
 if(air)$('jump').onchange=()=>{const j=$('jump').value;if(j==='')return;const e=run.found[j];actor=e.first;$('actor').value=actor;pause();seek(Math.round(e.start*run.hz))};
 $('tick').max=run.frames-1;
 seek(Number.isInteger(at)?at:air?258:ground?0:key==='collection_delivery'?2:0);
}
window.receiveRuns=data=>{
 runs=data;
 const q=new URLSearchParams(location.search);
 choose(q.get('run')||'air',parseInt(q.get('frame')),parseInt(q.get('actor')));
};
function pause(){clearTimeout(timer);playing=false;$('play').textContent='▶';$('play').setAttribute('aria-label','Play')}
function play(){
 if(playing)return;
 stopClips();
 playing=true;$('play').textContent='Ⅱ';$('play').setAttribute('aria-label','Pause');
 seek(tick===run.frames-1?0:tick);
}
function next(k){pause();seek(k)}
async function seek(k){
 clearTimeout(timer);const v=++version;
 tick=Math.max(0,Math.min(k,run.frames-1));
 const n=Math.floor(tick/run.chunk),src='data/'+key+'/'+tick;
 const start=performance.now();
 $('tick').value=tick;$('time').textContent=stamp(tick/run.hz);
 $('status').hidden=true;
 raw=null;$('raw').disabled=true;
 const loading=setTimeout(()=>{
  if(v!==version||raw)return;
  $('logBody').textContent=n&&group!=='yard'?'Loading flight history…':'Loading sample…';
  $('survey').hidden=$('plot').hidden=true;positions=[];
 },180);
 try{
  const [data,bg]=await Promise.all([replayFrames(key,n,v),picture(group==='yard'?src+(mode?'-map.jpg':'-oblique.jpg?v=8'):'assets/'+group+'-relief.jpg')]);
  if(v!==version)return;
  focus=data[tick%run.chunk];map(focus,bg);inspect(focus);$('raw').disabled=false;
  if(playing){
   if(tick+1>=run.frames){pause();return}
   const nextSrc='data/'+key+'/'+(tick+1);
   if(group==='yard')picture(nextSrc+(mode?'-map.jpg':'-oblique.jpg?v=8')).catch(()=>{});
   if((tick+1)%run.chunk===0&&v===version)frames(key,n+1).catch(()=>{});
   timer=setTimeout(()=>seek(tick+1),Math.max(12,1000/run.hz/Number($('speed').value)-(performance.now()-start)));
  }
 }catch(err){if(v!==version)return;pause();$('logBody').textContent='Sample unavailable.';
  $('survey').hidden=$('plot').hidden=true;positions=[];
  notice('Replay unavailable. '+err.message);console.error(err)
 }finally{clearTimeout(loading)}
}
function notice(s){$('status').hidden=false;$('status').textContent=s}
function select(i){actor=i;$('actor').value=actor;seek(tick)}
$('actor').onchange=()=>select(+$('actor').value);
$('tick').oninput=()=>next(+$('tick').value);
$('prev').onclick=()=>next(tick-1);$('next').onclick=()=>next(tick+1);
$('play').onclick=()=>playing?pause():play();
$('group').onclick=e=>{let g=e.target.dataset.group;if(g)choose({air:'air',ground:'TurnEast',yard:'collection_delivery'}[g])};
$('tasks').onclick=e=>{let k=e.target.dataset.task;if(k)choose(k)};
$('truth').onchange=()=>{flightLegend();seek(tick)};
$('mapMode').onclick=()=>{if(group==='yard')mode=1-mode;else zoom=!zoom;flightLegend();seek(tick)};
$('share').onclick=async()=>{
 const u=new URL(location.href);u.search=new URLSearchParams({run:key,frame:tick,actor});u.hash='replay';
 try{await navigator.clipboard.writeText(u.href);$('share').textContent='Copied';setTimeout(()=>$('share').textContent='Copy replay link',1800)}
 catch{notice('Replay link  '+u.href)}
};
function drone(ctx,x,y,size,hue,lit,angle,selected,done){
 ctx.save();ctx.translate(x,y);ctx.rotate(angle*Math.PI/180);ctx.scale(size,size);
 let color=done?'#647186':'hsl('+hue+' 83% '+lit+'%)';
 if(selected){ctx.fillStyle='#fff9';ctx.strokeStyle='#10223d';ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,19,0,2*Math.PI);ctx.fill();ctx.stroke()}
 ctx.lineCap='round';
 for(const width of [6.5,3.4]){
  ctx.lineWidth=width;ctx.strokeStyle=width>4?'white':color;ctx.beginPath();
  ctx.moveTo(-7,-7);ctx.lineTo(7,7);ctx.moveTo(7,-7);ctx.lineTo(-7,7);ctx.stroke();
  for(const a of [-7,7])for(const b of [-7,7]){
   ctx.beginPath();ctx.arc(a,b,5.1,0,Math.PI*2);ctx.stroke();
  }
 }
 ctx.fillStyle=color;ctx.fillRect(-3,-6,6,11);ctx.restore()
}
// Normalize elapsed simulation seconds against the duration of this recording.
// The oldest segment keeps 35% of its color even at the very end of the run.
const trailCache=new WeakMap();
function trailDuration(){return (group==='yard'?run.summary.rounds:run.frames)/run.hz}
function trailColor(search,seconds,selected=false){
 const duration=trailDuration();
 const weight=1-.65*Math.log1p(12*seconds/duration)/Math.log(13);
 const rgb=search?(selected?[193,68,13]:[207,87,38]):(selected?[16,70,192]:[32,89,213]);
 return 'rgb('+rgb.map(c=>Math.round(255-(255-c)*weight)).join(',')+')'
}
function mapWidth(){
 return group==='air'?(zoom?375:1500):(zoom?120:240)
}
function flightLegend(){
 const air=group==='air',yard=group==='yard';
 if(yard&&!mode){$('legend').textContent='Evaluator view · fixed and controlled roles';return}
 if(yard&&key==='private_communication'){$('legend').textContent='All aircraft hold position throughout this recording. The ring marks the selected aircraft.';return}
 const roles=yard?'Team paths · the selected aircraft has a thicker line.':air?'<span style="--c:#cf5726">Search</span><span style="--c:#2059d5">Evasion</span><span style="--c:#66758c">Found</span> Higher aircraft appear larger.':
 '<span style="--c:#2059d5">Aircraft</span><span style="--c:#00826e">Reports</span>'+($('truth').checked?'<span style="--c:#ac36bb">Truth · evaluation only</span>':'');
 const duration=trailDuration();
 const ramp=search=>'<i aria-hidden="true" style="display:block;height:4px;background:linear-gradient(to right,'+
  Array.from({length:41},(_,i)=>trailColor(search,duration*i/40)).join(',')+')"></i>';
 $('legend').innerHTML=roles+(yard?'':'<div>'+mapWidth()+' m wide</div>')+'<div style="width:100%;display:grid;gap:3px">Paths since '+(yard?'round 0':'takeoff')+' · darker is newer'+
  (air?ramp(true):'')+ramp(false)+'<div style="display:grid;grid-template-columns:1fr 1fr 1fr">'+
  '<div>Now</div><div style="text-align:center">'+duration/2+' s ago</div><div style="text-align:right">'+duration+' s ago</div></div></div>';
}
function flightPaths(ctx,scale,offsetX,offsetY){
 if(!tick)return;
 const air=group==='air',cache=trailCache.get(run)||[];
 trailCache.set(run,cache);
 const positions=Array.from({length:tick+1},(_,k)=>get(k).p);
 const stride=Math.ceil(run.frames/96);
 // World coordinates let the same history serve the area view and any zoom.
 // Adjacent intervals share a vertex, including the boundary of two trace files.
 function geometry(start,end,first,last){
  const path=new Path2D();
  for(let i=first;i<last;i++){
   let p=positions[start][i];
   path.moveTo(p[0],p[2]);
   for(let k=start+1;k<=end;k++){
    const q=positions[k][i];
    if(q[0]!==p[0]||q[2]!==p[2])path.lineTo(q[0],q[2]);
    p=q;
   }
  }
  return path
 }
 ctx.save();
 ctx.translate(-offsetX,-offsetY);ctx.scale(scale,scale);
 ctx.lineCap='round';ctx.lineJoin='bevel';
 // Cache complete spatial paths only. Each redraw assigns the current age
 // from the segment's end time and clips the unfinished segment at this tick.
 function paint(first,last,selected){
  const search=air&&first<16;
  ctx.lineWidth=(selected?6:2.8)/scale;
  for(let start=0;start<tick;start+=stride){
   const end=Math.min(start+stride,tick);
   ctx.strokeStyle=trailColor(search,(tick-end)/run.hz,selected);
   if(!selected&&end===start+stride){
    const row=cache[start/stride]??=[];
    ctx.stroke(row[first]??=geometry(start,end,first,last));
   }else ctx.stroke(geometry(start,end,first,last));
  }
 }
 if(air)paint(0,16,false);
 paint(air?16:0,run.agents,false);
 paint(actor,actor+1,true);
 ctx.restore();
}
// Match the fixed overhead camera in agent/yard/render.py and the per-aircraft
// lanes in agent/yard/geometry.py. Local observations and the oblique view stay raw.
function yardPaths(d){
 const sheet=$('yardPaths'),ctx=sheet.getContext('2d'),mid=sheet.width/2;
 const lanes=key==='collection_delivery'?[10.2,13.4,3.55,6.15]:[10.2,11.95,13.7,15.45,17.2];
 const scale=lanes.map(h=>mid/Math.tan(41*Math.PI/180)/(105-h));
 const pos=(k,i)=>get(k).p[i].map(u=>mid+scale[i]*u);
 const order=d.p.map((_,i)=>i).filter(i=>i!==actor).concat(actor);
 ctx.clearRect(0,0,sheet.width,sheet.height);
 ctx.lineCap='round';
 for(const halo of [true,false])for(let k=1;k<=tick;k++)for(const i of order){
  const a=pos(k-1,i),b=pos(k,i);
  if(a[0]===b[0]&&a[1]===b[1])continue;
  ctx.strokeStyle=halo?'white':trailColor(false,(tick-k)/run.hz,i===actor);
  ctx.lineWidth=(i===actor?10:6)+(halo?4:0);
  ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();
 }
 // Leave the recorded vehicle and any attached cargo visible.
 ctx.save();ctx.globalCompositeOperation='destination-out';
 for(const i of order){
  ctx.beginPath();ctx.arc(...pos(tick,i),2.5*scale[i],0,Math.PI*2);ctx.fill();
 }
 ctx.restore();
 const point=pos(tick,actor);
 for(const [w,c] of [[6,'white'],[3,'#1046c0']]){
  ctx.lineWidth=w;ctx.strokeStyle=c;ctx.beginPath();ctx.arc(...point,2.8*scale[actor],0,Math.PI*2);ctx.stroke()
 }
}
function map(d,bg){
 const yard=group==='yard',air=group==='air',panel=$('plot');
 $('survey').hidden=!yard;panel.hidden=yard;
 $('mapTitle').textContent=yard?(mode?'Overhead view':'Oblique view'):'Flight paths';
 $('mapMode').textContent=yard?(mode?'Oblique view':'Overhead view'):zoom?'Full area':'Zoom in';
 $('yardPaths').hidden=!yard||!mode;
 if(yard){$('survey').src=bg.src;if(mode)yardPaths(d);return}
 const ctx=panel.getContext('2d'),L=panel.width,origin=air?[0,50]:[480,840],size=air?1500:240;
 const scale=size/mapWidth(),sz=L*scale;
 const pos=p=>[(p[0]-origin[0])*sz/size,(p[2]-origin[1])*sz/size];
 const clamp=q=>Math.min(Math.max(q-L/2,0),sz-L);
 const [ox,oy]=pos(d.p[actor]).map(clamp);
 const xy=p=>{const [x,y]=pos(p);return [x-ox,y-oy]};
 ctx.drawImage(bg,-ox,-oy,sz,sz);
 ctx.strokeStyle='#3a4d611c';ctx.lineWidth=1.4;
 for(let x=0;x<=6;x++){ctx.beginPath();ctx.moveTo(x*L/6,0);ctx.lineTo(x*L/6,L);ctx.moveTo(0,x*L/6);ctx.lineTo(L,x*L/6);ctx.stroke()}
 flightPaths(ctx,sz/size,ox+origin[0]*sz/size,oy+origin[1]*sz/size);
 function dot(p,color,r){ctx.beginPath();ctx.arc(...xy(p),r,0,2*Math.PI);ctx.fillStyle=color;ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=1.5;ctx.stroke()}
 if(!air){
  if($('truth').checked)d.evaluation.forEach(v=>dot(v.slice(2,5),'#ac36bb',7));
  d.r.forEach(r=>dot(r[3],'#018473',5));
 }
 positions=d.p.map(xy);
 const order=d.p.map((_,i)=>i).filter(i=>i!==actor);order.push(actor);
 for(const i of order){
  const p=d.p[i],h=Math.max(0,Math.min(1,(p[1]-10)/80)),[x,y]=positions[i],sel=i===actor;
  const done=air&&run.summary.found[i]!=null&&run.summary.found[i]<=tick/run.hz;
  drone(ctx,x,y,(.85+h*.68)*(sel?1.32:1),air&&i<16?20:210,33+h*24,p[3]||0,sel,done);
  if(sel){
   const a=Math.min(L-86,Math.max(6,x+24)),b=Math.min(L-43,Math.max(6,y-46));
   ctx.fillStyle='#10233c';ctx.fillRect(a,b,80,38);ctx.fillStyle='#fff';ctx.font='bold 26px monospace';ctx.fillText(vehicle(i),a+16,b+28)
  }
 }
}
$('plot').onclick=e=>{const rect=e.target.getBoundingClientRect();let min=48,id=-1;positions.forEach(([x,y],i)=>{let dist=Math.hypot(x-e.offsetX*900/rect.width,y-e.offsetY*900/rect.height);if(dist<min){min=dist;id=i}});if(id>=0)select(id)};

function airMessages(){
 const sent=[],inbox=[];
 for(let k=Math.max(0,tick-9);k<=tick;k++)for(const r of get(k)?.w||[]){
  const [seq,who,kind,at,to,info,readAt,excluded=[]]=r;
  const me=who===actor,logged=readAt!=null&&readAt<=tick/4;
  const delivered=logged&&!excluded.includes(actor)&&
   ((to==='S'&&actor<16)||(to==='E'&&actor>=16)||(Array.isArray(to)&&to.includes(actor)));
  if(me?k/4+run.config.packet_issue_offset>tick/4:!delivered)continue;
  const count=to==='S'?15:to==='E'?47:to.length;
  const label=me?'Sent to '+count+' · '+stamp(k/4+run.config.packet_issue_offset)+
   (logged?' · delivered to '+(count-excluded.length):' · pending'):
   vehicle(who)+' → '+vehicle(actor)+' · arrived '+stamp(at)+' · read '+stamp(readAt);
  const msg={sequence:seq,sender:who,kind,issued:k/4+run.config.packet_issue_offset,scheduled_arrival:at,recipients:to,inbox_read:logged?readAt:null,...(logged?{excluded,delivery_count:count-excluded.length}:{}),...info};
  const extra=(info.query?' · query #'+info.query:'')+(info.observations?' · '+info.observations.length+' contacts':'');
  const html='<div class="packet">'+cap(kind)+' #'+seq+extra+'<small>'+label+'</small></div>';
  (me?sent:inbox).push({msg,html,sort:kind==='state'?0:1});
 }
 const arrange=a=>a.reverse().sort((x,y)=>y.sort-x.sort);
 return [arrange(sent),arrange(inbox)];
}
function inspect(d){
 const a=d.a[actor],p=d.p[actor],id=vehicle(actor);
 let html='',metrics='',sample=stamp(tick/run.hz);
 raw={run:key,sample_s:tick/run.hz,aircraft:id};
 if(group==='air'){
  const [skill,rid,tool,target,velocity,goal,seq,fov]=a;
  const [sent,received]=airMessages(),t=d.tools[actor];
  const found=run.summary.found[actor],evader=actor>=16,detected=evader&&found!=null&&found<=tick/4;
  const stopped=run.summary.stopped[actor],qualified=evader&&run.found.some(e=>e.i===actor&&e.t<=tick/4);
  const status=detected?(stopped!=null&&stopped<=tick/4?'Stopped':'Braking'):qualified?'Qualified':cap(skill);
  metrics=pair('Team',evader?'Evasion':'Search')+pair('Altitude',p[1].toFixed(1)+' m')+pair('Ground position',vec([p[0],p[2]])+' m')+pair('Heading',((p[3]%360+360)%360)+'°')+pair('Qualified',run.found.filter(e=>e.t<=tick/4).length+' of 48')+pair('Status',status);
  raw={...raw,position:p.slice(0,3),yaw:p[3],status,action:{skill,rid,tool,target,velocity,goal,source_sequence:seq,next_front_fov:fov},tool_event:t||null,outgoing:sent.map(x=>x.msg),inbox:received.map(x=>x.msg)};
  html=entry('Execution',pair('Skill',cap(skill))+pair('Velocity',vec(velocity)+' m/s')+pair('Waypoint',vec(goal))+(rid?pair('Request',rid):'')+(seq?pair('Source packet','#'+seq):'')+pair('Tool',tool?cap(tool):'Local control')+
  (t?'<p>'+clean(cap(t.tool))+' · '+t.result.observed+' active local tracks.</p>':''));
  html+=entry('Outgoing · recent',sent.slice(0,3).map(o=>o.html).join('')||'No new packets.');
  html+=entry('Inbox · available',received.slice(0,4).map(o=>o.html).join('')||'No packets available.');
  html+='<small>Last 2.5 s, with state updates listed last. Inbox reads indicate delivery, not use in a decision.</small>';
 }else if(group==='ground'){
  const [act,rid,target,aim,source]=a,b=d.b[actor],w=d.w.filter(x=>x[0]===actor),reports=d.r.filter(x=>x[0]===actor);
  metrics=pair('Position',vec(p))+pair('Next aim',vec(aim))+pair('Reports',reports.length)+pair('Frame',id+'-F'+String(tick).padStart(6,'0'));
  raw={...raw,position:p,input_candidates:b.map(v=>({box:v.slice(0,4),classes:v[4],position:v[5],quality:v[6]})),action:{act,rid,target,aim,source},packets:w,reports};
  html=entry('Perception',b.map(x=>'<p>'+clean(x[4].join(' / '))+' · '+clean(cap(run.catalog[x[4][0]]))+'<small>XYZ '+vec(x[5])+'</small></p>').join('')||'No candidates in this view.');
  html+=entry('Execution',pair('Action',cap(act))+pair('Request',rid||'Local control')+pair('Target',target??'—'));
  html+=entry('Track reports',reports.map(x=>'<p>#'+x[1]+' · '+clean(cap(run.catalog[x[2]]||'Unclassified'))+'<small>'+clean(x[5])+' · '+(x[4]?'Moving':'Static')+'</small></p>').join('')||'No reports.');
  html+=entry('Broadcast',w.map(x=>'Packet #'+x[1]+' to '+x[3]+' peers · '+x[4]+' items · available at '+stamp(x[2])).join('<br>')||'No transmission.');
 }else{
  const s=d.inputs[actor],choice=d.choices[actor],sent=d.w.filter(x=>x.sender===actor);
  const showMsgs=list=>list.map(m=>'<p>#'+m.seq+' · '+clean(cap(m.kind))+' · '+vehicle(m.sender)+' → '+vehicle(m.to)+'<small>Available in round '+m.available_round+'</small></p>').join('')||'No packets.';
  metrics=pair('Role',cap(run.config.roles[actor]))+pair('Position',vec(p))+pair('Team return',d.score?.toFixed(3)??'—')+pair('Visible peers',s?.visible?.length??'—');
  raw={...raw,local_input:s,choice,execution:a||null,sent};
  html=entry('Local input',pair('Options',s?.options?.length??0)+pair('Cargo',s?.own?.cargo?.id||'None')+(s?.private&&Object.keys(s.private).length?'<small>Role-specific input in JSON</small>':''));
  html+=entry('Execution',a?pair('Skill',cap(a.skill))+pair('Target',a.params?.target_id??'—')+pair('Velocity',vec(a.velocity))+(choice?pair('Source',cap(choice.source))+pair('Tool',cap(choice.tool)||'—')+pair('Choice',choice.selected??'—'):''):'Terminal observation. No further action.');
  html+=entry('Received',showMsgs(s?.messages||[]))+entry('Sent',showMsgs(sent));
 }
 $('logBody').innerHTML='<div id="telemetry">'+metrics+'</div>'+html;
}
function modal(title,html){
 window.stopFlightRecord?.();
 pause();$('dialogTitle').textContent=title;$('dialogContent').innerHTML=html;$('modal').showModal();$('dialogContent').scrollTop=0
}
$('close').onclick=()=>$('modal').close();
$('modal').onclose=()=>{clearTimeout(liftTimer);$('modal').classList.remove('expanded')};
$('raw').onclick=()=>modal('Selected record · '+vehicle(actor)+' · '+stamp(tick/run.hz),'<p>English field view of the archived simulator record. Coordinates are in metres. Free-form historical text is omitted.</p><pre>'+clean(JSON.stringify(raw,null,2))+'</pre>');
$('catalog').onclick=()=>modal('Vehicle guide · 38 classes','<p>Reference views rendered for the English agent. <a download href="agent/flight/config/atlas.jpg">Save image ↓</a> · <a download href="agent/flight/config/catalog.json">Captions and credits ↓</a></p><a href="agent/flight/config/atlas.jpg"><img style="width:100%" src="agent/flight/config/atlas.jpg" alt="Overhead and oblique views of 38 vehicle classes"></a>');
$('lift').onclick=()=>{
 const list=run.lift;
 modal('Pickup and handover','<p>Illustrated transfer motion between recorded states. Intermediate cable positions are excluded from scoring and agent observations.</p><div class="row"><select id="transfer">'+list.map(({event:e,tick:t},i)=>option(i,'Round '+t+' · '+vehicle(e.i)+' · '+cap(e.kind)+' '+e.id)).join('')+'</select><button id="motion" class="mini">Play transfer</button></div><img id="pose" class="closeup" alt="Cargo suspended from the collector">');
 function draw(j=0){
  clearTimeout(liftTimer);const k=+$('transfer').value;
  const pose=$('pose');
  pose.onload=()=>{if(j<10&&$('modal').open)liftTimer=setTimeout(()=>draw(j+1),170)};
  pose.src='data/lift/'+k+'-'+j+'.jpg?v=8';
 }
 $('transfer').onchange=()=>draw();$('motion').onclick=()=>draw();draw();
};
window.receiveFiles=files=>{
 const keys=Object.keys(files);
 $('file').innerHTML=keys.map(k=>option(k,k)).join('');
 $('file').onchange=()=>{const k=$('file').value;$('source').textContent=files[k];$('source').scrollTop=0;$('save').href=k};
 $('file').onchange()
};
script('assets/library.js?v=7').catch(()=>$('source').textContent='Source preview unavailable. Download the code package above.');

$('example').onclick=()=>{
 const id=group==='air'?'air':group==='yard'?key:key==='MixedV3'?'moving':key.startsWith('Turn')?'tracking':'static';
 const data=window.englishExamples[id];
 const intro=group==='yard'?'The first round of the English tool baseline for U00. The prompt is a preview of the optional text planner.':'An English CPU test case with synthetic inputs and local actions. The system message constrains the allowed reply.';
 let html='<p>'+intro+' No API request was made. <a download href="data/english.json">All English examples ↓</a></p>';
 for(const [name,value] of Object.entries(data)){
  if(name==='prompts')value.forEach((t,i)=>{html+='<h3>'+(i===0?'Search':'Evasion')+' prompt</h3><pre>'+clean(t)+'</pre>'});
  else html+='<h3>'+cap(name)+'</h3><pre>'+clean(typeof value==='string'?value:JSON.stringify(value,null,2))+'</pre>'
 }
 modal('English agent input and output · '+cap(id),html)
};
function stopClips(){window.stopFlightRecord?.();window.stopTimeline?.();window.stopSky?.();$('movie').pause(); window.stopTrace?.()}
$('survey').onclick=()=>{
 if(group!=='yard'||!raw)return;
 $('modal').classList.add('expanded');
 const overlay=mode?'<img class="fullPaths" alt="" src="'+$('yardPaths').toDataURL()+'">':'';
 modal($('mapTitle').textContent+' · '+stamp(tick/run.hz),'<div class="fullScene"><img id="viewFull" alt="Full simulation view" src="'+clean($('survey').src)+'">'+overlay+'</div><a download href="'+clean($('survey').src)+'">Save original image</a>');
};
$('survey').onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();$('survey').click()}};

// Keep the citation usable from a local checkout or with clipboard access disabled.
const copyBib=$('copyBib');
copyBib.hidden=false;
copyBib.onclick=async()=>{
 const field=$('bibtex'),feedback=$('citeStatus');
 try{
  await navigator.clipboard.writeText(field.textContent+'\n');
  feedback.textContent='BibTeX copied.';
 }catch{
  const range=document.createRange();
  range.selectNodeContents(field);
  const selection=window.getSelection();
  selection.removeAllRanges();selection.addRange(range);
  feedback.textContent='BibTeX selected. Use the Copy command or download the file.';
 }
};
