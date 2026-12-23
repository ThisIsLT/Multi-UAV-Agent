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
function city(name){
 const ny=name==='nyc';
 const link='scenes/index.html?city='+name;
 $('city').src='assets/cities/'+name+'.jpg';
 $('city').alt=ny?'New York City geometry rendered in WebGL':'Tokyo Station in the Procedural Tokyo scene';
 $('credit').textContent=ny?'New York preview · Slop New York by Mr.doob · NYC Open Data · MTA':'Tokyo preview · Procedural Tokyo by Yong Su · PLATEAU (MLIT Japan) · GSI';
 $('sceneLink').href=link;$('attribution').href=link+'#credits';
 tabs('cityOptions','city',name);
}
document.querySelector('.cities').id='cityOptions';
document.querySelectorAll('[data-city]').forEach(b=>b.onclick=()=>city(b.dataset.city));
city('tokyo');
const tasks={
 air:['Search and evasion','Sixteen searchers leave one corner of a 1.5 km square. A target qualifies after five continuous seconds within 5 m of a searcher that can see it. Both teams have a 4 m/s speed limit.'],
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
 collection_delivery:['Pickup and delivery','Carry one package at a time. Collectors must use the appropriate skill within 3 m of an item or its matching depot. Open the close-ups to inspect the eight transfers.'],
 goal_concealment:['Goal concealment','Approach the true goal while limiting what the adversary can infer. Compare team reward over a fixed horizon.']
};
const chunks={},loads={},images=new Map();
let runs,key,run,group,tick=0,actor=0,playing=false,timer,zoom=false,wall=false,mode=0,focus,raw,version=0,positions=[],liftTimer;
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
 return script('data/'+name+'/trace-'+n+'.js').then(()=>chunks[id]);
}
function get(k){return chunks[key+'-'+Math.floor(k/run.chunk)]?.[k%run.chunk]}
function choose(name,at,user){
 if(!Object.hasOwn(runs,name))name='air';
 pause();key=name;run=runs[key];group=run.group;
 const air=group==='air',yard=group==='yard',ground=group==='ground',sum=run.summary;
 wall=zoom=false; mode=0;$('truth').checked=false;
 const ids=yard?run.config.controlled:Array.from({length:run.agents},(_,i)=>i);
 actor=ids.includes(user)?user:air?11:ground?1:0;
 $('actor').innerHTML=ids.map(i=>option(i,vehicle(i)+' · '+(air?(i<16?'Search':'Evasion'):yard?cap(run.config.roles[i]):'Survey'))).join('');$('actor').value=actor;
 $('tasks').innerHTML=air?'':Object.keys(tasks).filter(k=>runs[k].group===group).map(k=>'<button data-task="'+k+'">'+tasks[k][0]+'</button>').join('');
 tabs('group','group',group);tabs('tasks','task',name);
 $('mission').textContent=tasks[key][0];
 $('detail').textContent='Tokyo  /  '+run.agents+' aircraft  /  '+run.hz+' Hz  /  '+(yard?sum.rounds/run.hz:run.frames/run.hz)+' s  /  Seed '+run.config.seed;
 $('objective').innerHTML='<strong>Objective. </strong>'+tasks[key][1];
 let result=air?'24 of 48 targets qualified. Qwen supplied 2,530 adopted decisions from 2,614 calls. Seventeen of 2,160 camera cycles missed their deadlines.':
 ground?sum.joint+' of '+sum.task_n+' targets jointly correct, '+sum.false_tracks+' false and '+sum.duplicate_tracks+' duplicate tracks. '+(sum.moving_n?sum.moving_joint+' of '+sum.moving_n+' moving vehicles jointly correct. IDF1 '+sum.idf1.toFixed(3)+'.':sum.located+' localized.'+(sum.off_instruction_tracks?' '+sum.off_instruction_tracks+' off-task tracks.':'')):
 (sum.success===null?'Reward only':sum.success?'Satisfied':'Unsatisfied')+' after '+sum.rounds+' rounds. Team return '+sum.episode_return.toFixed(3)+'. '+run.model.applied+' model replies applied. '+(key==='private_communication'?'The observer also guessed correctly.':'');
 $('result').innerHTML='<strong>Recorded outcome. </strong>'+result;
 $('config').href='configs/'+group+'.json';$('receipt').hidden=!air;$('lift').hidden=key!=='collection_delivery';$('catalog').hidden=!ground;
 $('truthWrap').hidden=!ground;
 $('legend').innerHTML=air?'<span style="--c:#2059d5">Search</span><span style="--c:#cf5726">Evasion</span><span style="--c:#66758c">Found</span> Higher aircraft appear larger.':
 ground?'<span style="--c:#2059d5">Aircraft</span><span style="--c:#00826e">Reported track</span> 240 m square':
 'Evaluator view · fixed and controlled roles';
 $('events').innerHTML=air?'<label for="jump">Observation windows</label><select id="jump">'+option('', 'Jump to an event')+run.found.map((e,i)=>option(i,stamp(e.start)+' · '+vehicle(e.first)+' → '+vehicle(e.i))).join('')+'</select>':
 yard?'Round 0 to '+sum.rounds+' · terminal view included':'38 classes · '+sum.task_n+' task vehicles · 3 m match radius';
 if(air)$('jump').onchange=()=>{const j=$('jump').value;if(j==='')return;const e=run.found[j];actor=e.first;$('actor').value=actor;pause();seek(Math.round(e.start*4))};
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
 try{
  const [data,tiles,bg]=await Promise.all([frames(key,n),picture(src+'.jpg'),picture(group==='yard'?src+(mode?'-map.jpg':'-oblique.jpg'):'assets/'+group+'-relief.jpg'),n?frames(key,n-1):null]);
  if(v!==version)return;
  focus=data[tick%run.chunk];map(focus,bg);camera(focus,tiles);inspect(focus);
  if(playing){
   if(tick+1>=run.frames){pause();return}
   const nextSrc='data/'+key+'/'+(tick+1);
   picture(nextSrc+'.jpg').catch(()=>{});
   if(group==='yard')picture(nextSrc+(mode?'-map.jpg':'-oblique.jpg')).catch(()=>{});
   if((tick+1)%run.chunk===0)frames(key,n+1).catch(()=>{});
   timer=setTimeout(()=>seek(tick+1),Math.max(12,1000/run.hz/Number($('speed').value)-(performance.now()-start)));
  }
 }catch(err){if(v!==version)return;pause();notice('Replay unavailable. '+err.message);console.error(err)}
}
function notice(s){$('status').hidden=false;$('status').textContent=s}
function select(i){actor=i;$('actor').value=actor;seek(tick)}
$('actor').onchange=()=>select(+$('actor').value);
$('tick').oninput=()=>next(+$('tick').value);
$('prev').onclick=()=>next(tick-1);$('next').onclick=()=>next(tick+1);
$('play').onclick=()=>playing?pause():play();
$('watch').onclick=()=>{if(run)play()};
$('group').onclick=e=>{let g=e.target.dataset.group;if(g)choose({air:'air',ground:'TurnEast',yard:'collection_delivery'}[g])};
$('tasks').onclick=e=>{let k=e.target.dataset.task;if(k)choose(k)};
$('truth').onchange=()=>seek(tick);$('wall').onclick=()=>{wall=!wall;seek(tick)};
$('mapMode').onclick=()=>{if(group==='yard')mode=1-mode;else zoom=!zoom;seek(tick)};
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
function map(d,bg){
 const yard=group==='yard',air=group==='air',panel=$('plot');
 $('survey').hidden=!yard;panel.hidden=yard;
 $('mapTitle').textContent=yard?(mode?'Overhead view':'Oblique view'):'Flight paths';
 $('mapMode').textContent=yard?(mode?'Oblique view':'Overhead view'):zoom?'Full area':'Zoom in';
 if(yard){$('survey').src=bg.src;return}
 const ctx=panel.getContext('2d'),L=panel.width,origin=air?[0,50]:[480,840],size=air?1500:240;
 const scale=zoom?(air?4:2):1,sz=L*scale;
 const pos=p=>[(p[0]-origin[0])*sz/size,(p[2]-origin[1])*sz/size];
 const clamp=q=>Math.min(Math.max(q-L/2,0),sz-L);
 const [ox,oy]=pos(d.p[actor]).map(clamp);
 const xy=p=>{const [x,y]=pos(p);return [x-ox,y-oy]};
 ctx.drawImage(bg,-ox,-oy,sz,sz);
 ctx.strokeStyle='#3a4d611c';ctx.lineWidth=1.4;
 for(let x=0;x<=6;x++){ctx.beginPath();ctx.moveTo(x*L/6,0);ctx.lineTo(x*L/6,L);ctx.moveTo(0,x*L/6);ctx.lineTo(L,x*L/6);ctx.stroke()}
 function dot(p,color,r){ctx.beginPath();ctx.arc(...xy(p),r,0,2*Math.PI);ctx.fillStyle=color;ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=1.5;ctx.stroke()}
 if(!air){
  if($('truth').checked)d.evaluation.forEach(v=>dot(v.slice(2,5),'#ac36bb',7));
  d.r.forEach(r=>dot(r[3],'#018473',5));
  $('legend').innerHTML='<span style="--c:#2059d5">Aircraft</span><span style="--c:#00826e">Reports</span>'+($('truth').checked?'<span style="--c:#ac36bb">Truth · evaluation only</span>':'240 m square');
 }
 positions=d.p.map(xy);
 const order=d.p.map((_,i)=>i).filter(i=>i!==actor);order.push(actor);
 for(const i of order){
  const selected=i===actor,evader=air&&i>=16;
  ctx.beginPath();
  for(let k=Math.max(0,tick-(selected?115:56));k<=tick;k++){const prev=get(k);if(prev)ctx.lineTo(...xy(prev.p[i]))}
  ctx.lineWidth=selected?6:2.8;ctx.strokeStyle=evader?(selected?'#c24e0b':'#d25b20a6'):(selected?'#144bce':'#2059d59f');ctx.stroke();
 }
 for(const i of order){
  const p=d.p[i],h=Math.max(0,Math.min(1,(p[1]-10)/80)),[x,y]=positions[i],sel=i===actor;
  const done=air&&run.summary.found[i]!=null&&run.summary.found[i]<=tick/4;
  drone(ctx,x,y,(.85+h*.68)*(sel?1.32:1),air&&i>=16?20:222,33+h*24,p[3]||0,sel,done);
  if(sel){
   const a=Math.min(L-86,Math.max(6,x+24)),b=Math.min(L-43,Math.max(6,y-46));
   ctx.fillStyle='#10233c';ctx.fillRect(a,b,80,38);ctx.fillStyle='#fff';ctx.font='bold 26px monospace';ctx.fillText(vehicle(i),a+16,b+28)
  }
 }
 ctx.fillStyle='#10233c';ctx.fillRect(18,L-54,152,40);ctx.fillStyle='#fff';ctx.font='22px monospace';ctx.fillText(size/scale+' m wide',26,L-27)
}
$('plot').onclick=e=>{const rect=e.target.getBoundingClientRect();let min=48,id=-1;positions.forEach(([x,y],i)=>{let dist=Math.hypot(x-e.offsetX*900/rect.width,y-e.offsetY*900/rect.height);if(dist<min){min=dist;id=i}});if(id>=0)select(id)};

function camera(d,tiles){
 const c=$('camera'),ctx=c.getContext('2d'),air=group==='air',yard=group==='yard',id=vehicle(actor);
 $('wall').textContent=wall?'Selected aircraft':'All cameras';
 $('cameraTitle').textContent=wall?(air?'128':yard?run.config.controlled.length*5:'16')+' camera views':id+' cameras';
 c.dataset.wall=String(wall);
 if(wall){
  c.width=tiles.width;c.height=tiles.height;ctx.drawImage(tiles,0,0);
  const i=yard?run.config.controlled.indexOf(actor):actor;
  ctx.strokeStyle='#fff642';ctx.lineWidth=4;
  const w=air?192:yard?900:160,h=air?96:yard?180:160,cols=air?8:yard?1:4;
  ctx.strokeRect((i%cols)*w+2,Math.floor(i/cols)*h+2,w-4,h-4);
  $('camLegend').textContent=(air?'Front and down in pairs. ':yard?'One aircraft per row. ':'Rows of four. ')+'Select a view to inspect it.';
 }else if(air){
  c.width=600;c.height=296;
  for(let j=0;j<2;j++)ctx.drawImage(tiles,(actor%8)*192+j*96,Math.floor(actor/8)*96,96,96,j*304,0,296,296);
  $('camLegend').innerHTML='<b>Front</b> · '+(d.a[actor][7]??'—')+'° next FOV <b style="margin-left:auto">Down</b>';
 }else if(yard){
  c.width=600;c.height=400;ctx.fillStyle='#eff4fc';ctx.fillRect(0,0,600,400);
  for(let j=0;j<5;j++)ctx.drawImage(tiles,j*180,run.config.controlled.indexOf(actor)*180,180,180,(j%3)*201,Math.floor(j/3)*201,198,198);
  ctx.fillStyle='#254974';ctx.font='bold 32px monospace';ctx.textAlign='center';ctx.fillText(id,500,295);ctx.font='24px monospace';ctx.fillText('Round '+tick,500,332);
  $('camLegend').textContent='North · East · South · West · Down';
 }else{
  c.width=c.height=500;
  ctx.drawImage(tiles,actor%4*160,Math.floor(actor/4)*160,160,160,0,0,500,500);
  const ratio=500/run.config.side;ctx.lineWidth=2;ctx.strokeStyle='#ffdb44';ctx.font='bold 17px monospace';
  for(const [x,y,w,h,codes] of d.b[actor]){
   ctx.strokeRect(x*ratio,y*ratio,w*ratio,h*ratio);ctx.fillStyle='#112b47';ctx.fillRect(x*ratio,y*ratio-19,27,19);ctx.fillStyle='white';ctx.fillText(codes[0]||'?',x*ratio+3,y*ratio-4)
  }
  $('camLegend').textContent='Candidate boxes · leading class ID · '+d.b[actor].length+' visible';
 }
}
$('camera').onclick=e=>{
 if(!wall)return;
 const r=e.target.getBoundingClientRect(),c=e.target,scale=Math.min(r.width/c.width,r.height/c.height),x=(e.clientX-r.left-r.width/2)/scale+c.width/2,y=(e.clientY-r.top-r.height/2)/scale+c.height/2;
 if(x<0||x>=c.width||y<0||y>=c.height)return;
 const i=group==='air'?Math.floor(y/96)*8+Math.floor(x/192):group==='ground'?Math.floor(y/160)*4+Math.floor(x/160):run.config.controlled[Math.floor(y/180)];
 wall=false;select(i)
};
function airMessages(){
 const sent=[],inbox=[];
 for(let k=Math.max(0,tick-9);k<=tick;k++)for(const r of get(k)?.w||[]){
  const [seq,who,kind,at,to,info]=r;
  const me=who===actor,delivered=at<=tick/4&&((to==='S'&&actor<16)||(to==='E'&&actor>=16)||(Array.isArray(to)&&to.includes(actor)));
  if(me?k/4+run.config.packet_issue_offset>tick/4:!delivered)continue;
  const count=to==='S'?15:to==='E'?47:to.length;
  const label=me?'Sent to '+count+' · '+stamp(k/4+run.config.packet_issue_offset):vehicle(who)+' → '+vehicle(actor)+' · '+stamp(at);
  const msg={sequence:seq,sender:who,kind,issued:k/4+run.config.packet_issue_offset,available:at,recipients:to,...info};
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
  metrics=pair('Team',evader?'Evasion':'Search')+pair('Altitude',p[1].toFixed(1)+' m')+pair('Ground position',vec([p[0],p[2]])+' m')+pair('Heading',p[3]+'°')+pair('Qualified',run.found.filter(e=>e.effective<=tick/4).length+' of 48')+pair('Status',detected?'Found':cap(skill));
  raw={...raw,position:p.slice(0,3),yaw:p[3],action:{skill,rid,tool,target,velocity,goal,source_sequence:seq,next_front_fov:fov},tool_event:t||null,outgoing:sent.map(x=>x.msg),inbox:received.map(x=>x.msg)};
  html=entry('Execution',pair('Skill',cap(skill))+pair('Velocity',vec(velocity)+' m/s')+pair('Waypoint',vec(goal))+(rid?pair('Request',rid):'')+(seq?pair('Source packet','#'+seq):'')+pair('Tool',tool?cap(tool):'Local control')+
  (t?'<p>'+clean(cap(t.tool))+' returned '+t.result.observed+' observations.</p>':''));
  html+=entry('Outgoing · recent',sent.slice(0,3).map(o=>o.html).join('')||'No new packets.');
  html+=entry('Inbox · available',received.slice(0,4).map(o=>o.html).join('')||'No packets available.');
  html+='<small>Non-periodic packets appear first. The JSON includes state updates in the same window.</small>';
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
 $('logBody').innerHTML=html;$('telemetry').innerHTML=metrics;
}
function modal(title,html){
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
  $('pose').src='data/lift/'+k+'-'+j+'.jpg';
  if(j<10)liftTimer=setTimeout(()=>draw(j+1),170);
 }
 $('transfer').onchange=()=>draw();$('motion').onclick=()=>draw();draw();
};
window.receiveReview=({cases,dispatch})=>{
 let horizon='6';
 $('bars').innerHTML=[['tools','Tool default'],['firstword','First word'],['rule','Rule parser'],['once','Qwen at start'],['explicit','Explicit reference']].map(([k,label])=>{
 const n=dispatch[k].joint;return '<div class="graph">'+label+'<span><i style="width:'+100*n/12+'%"></i></span><b>'+n+' / 12</b></div>'
 }).join('');
 $('filter').innerHTML+=Array.from(new Set(cases.map(c=>c.task))).map(k=>option(k,cap(k))).join('');
 function filter(){
  const rows=cases.filter(r=>(!$('filter').value||r.task===$('filter').value)&&(!$('outcome').value||r['sign'+horizon]===$('outcome').value));
  $('matches').textContent=rows.length+' of '+cases.length;
  $('rows').innerHTML=rows.map(r=>'<tr><td>'+clean(r.uid)+'</td><td>'+cap(r.role)+'</td><td>'+cap(r.default)+' '+clean(r.default_target)+'</td><td>'+cap(r.skill)+' '+clean(r.target)+'</td><td>'+Number(r.lag_s).toFixed(2)+'s</td><td class="'+r['sign'+horizon]+'">'+Number(r['d'+horizon]).toPrecision(4)+'</td></tr>').join('');
 }
 function plot(){
  tabs('horizons','horizon',horizon);
  const values=['gain','tie','loss'].map(k=>[k,cases.filter(r=>r['sign'+horizon]===k).length]);
  $('comparison').innerHTML=values.map(([k,v])=>'<div class="'+k+'" style="width:'+v/cases.length*100+'%"></div>').join('');
  $('counts').innerHTML=values.map(([k,v])=>'<span class="'+k+'">'+v+' '+(k==='gain'?'better':k==='loss'?'worse':'unchanged')+'</span>').join('');
  const losses=cases.filter(r=>r['sign'+horizon]==='loss');
  $('analysis').textContent=losses.filter(r=>r.task==='goal_concealment').length+' of the '+losses.length+' losses occurred in goal concealment. '+(horizon==='6'?losses.filter(r=>r.instant_sign6!=='loss').length+' of all '+losses.length+' losses were neutral or beneficial in a separate replay from the earlier request state. ':'')+'Several changes can belong to the same episode.';
  filter()
 }
 $('filter').onchange=$('outcome').onchange=filter;
 $('horizons').onclick=e=>{if(e.target.dataset.horizon){horizon=e.target.dataset.horizon;plot()}};
 plot()
};
window.receiveFiles=files=>{
 const keys=Object.keys(files);
 $('file').innerHTML=keys.map(k=>option(k,k)).join('');
 $('file').onchange=()=>{const k=$('file').value;$('source').textContent=files[k];$('source').scrollTop=0;$('save').href=k};
 $('file').onchange()
};
script('assets/library.js').catch(()=>$('source').textContent='Source preview unavailable. Download the code package above.');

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
$('receipt').onclick=()=>{
 modal('Archived request · U00-Q001','<p>At launch, U00 sent these two original images to Qwen. The instruction below is an English summary. The model’s recorded rationale and tool note have been translated.</p><div class="receipt"><figure><img src="assets/U00-F0000.jpg" alt="Front view sent to Qwen"><figcaption>Front · U00-F0000</figcaption></figure><figure><img src="assets/U00-D0000.jpg" alt="Downward view sent to Qwen"><figcaption>Down · U00-D0000</figcaption></figure></div><h3>Input at 0.00 s</h3><p>Search from the corner with U01 through U15. Choose one skill and its tool. There are no active tracks or fresh teammate messages. Report an observation or query the team if information is missing.</p><h3>Adopted at 1.00 s</h3><pre>'+clean(JSON.stringify({skill:'search',tool:'scan_sector',focus:'',priority:[],turn:0,radio:'query',reason:'No contact at launch. Fan out toward the unsearched interior.'},null,2))+'</pre><h3>Tool result</h3><p>No valid track was available. The sector scan computed a waypoint at [1470, 67, 1384.67] m.</p><button class="btn blue small" id="receiptJump">Inspect this action in replay</button>');
 $('receiptJump').onclick=()=>{$('modal').close();choose('air',4,0)}
};

$('expand').onclick=()=>{
 const c=$('camera');
 $('modal').classList.add('expanded');
 modal($('cameraTitle').textContent+' · '+stamp(tick/run.hz),'<canvas id="still" aria-label="Expanded camera preview"></canvas><p class="note">'+clean($('camLegend').textContent)+'</p>');
 const full=$('still');full.width=c.width;full.height=c.height;full.getContext('2d').drawImage(c,0,0);
 if(wall){
  full.style.cursor='crosshair';
  full.onclick=e=>{
   const rect=full.getBoundingClientRect(),x=(e.clientX-rect.left)/rect.width,y=(e.clientY-rect.top)/rect.height;
   let i=group==='air'?Math.floor(y*8)*8+Math.floor(x*8):group==='ground'?Math.floor(y*4)*4+Math.floor(x*4):run.config.controlled[Math.floor(y*run.config.controlled.length)];
   if(Number.isInteger(i)&&i<run.agents){$('modal').close();wall=false;select(i)}
  }
 }
};
