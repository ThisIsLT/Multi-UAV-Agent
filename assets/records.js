'use strict';
(()=>{
 const specs={
  air:{name:'Air search and evasion',n:32,hz:5,frames:750,width:1000,x:0,z:50,pilot:3,k:385},
  static:{name:'Stationary vehicle and pedestrian localization',n:64,hz:2.5,frames:121,width:2000,x:-500,z:-700,pilot:20,k:50},
  moving:{name:'Moving vehicle and pedestrian tracking',n:128,hz:2.5,frames:151,width:2000,x:-500,z:-700,pilot:79,k:50}
 };
 const modules=['sense','memory','comm','plan','exec','calls'];
 const bounds=(n,max)=>Math.max(0,Math.min(max,Math.round(+n||0)));
 const btn=(id,val)=>$(id).textContent=val;
 const map=$('lbMap'),screen=$('lbScreen'),video=$('lbVideo'),view=$('lbDetail');
 const ctx=map.getContext('2d'),camera=screen.getContext('2d'),media=window.flightMedia;
 const matchKeys=['air','static','moving','reference'];
 let mode='',a=0,k=0,tab='sense',spec,world,file,wire,ledger,air,ready=false,zoom=false,seq=0,playing=false,timer,visible=[],events=[],eventKeys=[],memTrack=null,radioFilter='all';
 let vURL=null,vKey='',vTick=-1,retryVideo,activeStream,bitmap,started=false;
 const count=(n,unit)=>n+' '+unit+(n===1?'':'s');
 const timestamp=t=>Number(t).toFixed(1)+' s';
 const read=(mode,name)=>readFlightData(mode+'-'+name);
 const selected=()=>file.rows[k];
 const state=()=>world.p[air?k*4:k];
 const historyKey=()=>'?flight='+mode+'&actor='+a+'&frame='+k+'&module='+tab+'#replay';
 const colors=['#b54513','#1659ab','#007563'];
 function stop(){
  clearTimeout(timer);playing=false;btn('lbPlay','▶');$('lbPlay').setAttribute('aria-label','Play flight record');
 }
 window.stopFlightRecord=stop;
 function stopEverything(){
  stopClips();pause();
 }
 function panel(which){
  const old=which==='reference';
  $('legacyRuns').hidden=!old;$('logbook').hidden=old;
  tabs('bookTabs','book',which);
 }
 window.referenceRecords=()=>{
  stop();started=true;++seq;ready=false;panel('reference');mode='reference'
 };
 function setPilotList(){
  $('lbPilot').innerHTML=Array.from({length:spec.n},(_,i)=>option(i,vehicle(i)+(air?(i<8?' · Search':' · Evasion'):''))).join('');
 }
 function message(s){
  $('lbLoading').hidden=!s;btn('lbLoading',s||'');
 }
 function detach(){
  vKey='';vTick=-1;clearTimeout(retryVideo);
  activeStream?.abort();video.onloadeddata=video.onseeked=video.onerror=null;
  video.removeAttribute('src');video.load();
  if(vURL)URL.revokeObjectURL(vURL);vURL=null;
 }
 async function cameraFile(id){
  const name=mode,rel='media/'+name+'/'+id+'.mp4',token=seq;
  detach();screen.width=air?960:480;screen.height=480;
  message('Loading '+vehicle(id)+'…');
  const current=()=>token===seq&&mode===name&&a===id;
  function fail(){
   if(!current())return;
   message('Preview unavailable. ');
   const button=document.createElement('button');button.textContent='Retry';
   button.onclick=()=>cameraFile(id);$('lbLoading').append(button)
  }
  async function remote(){
   try{
    const abort=new AbortController();activeStream=abort;
    retryVideo=setTimeout(()=>abort.abort(),48000);
    const r=await fetch(media.remote+rel,{signal:abort.signal,credentials:'omit'});
    if(!r.ok)throw Error(String(r.status));
    const bytes=await r.arrayBuffer();
    if(!current())return;
    clearTimeout(retryVideo);vURL=URL.createObjectURL(new Blob([bytes],{type:'video/mp4'}));
    video.onerror=fail;video.src=vURL;
   }catch{fail()}
  }
  video.onloadeddata=video.onseeked=()=>{if(current()){vKey=name+'-'+id;updateVideo()}};
  if(media.local){video.onerror=()=>{if(current()){video.onerror=fail;remote()}};video.src=media.media(rel)}
  else await remote();
 }
 function updateVideo(){
  if(!ready||vKey!==mode+'-'+a||video.readyState<1)return;
  const target=k/spec.hz;
  if(Math.abs(video.currentTime-target)>.001){
   vTick=-1;camera.clearRect(0,0,screen.width,480);message('Seeking…');
   video.currentTime=target;return;
  }
  if(video.seeking||video.readyState<2)return;
  const r=selected().sense;
  camera.drawImage(video,0,0);vTick=k;message('');
  if(!$('lbBoxes').checked)return;
  const mark=(box,x0)=>{
   if(!box)return;
   const [x,y,l,b]=box,s=480/(air?1280:1536);
   const width=(air?l:l-x)*s,height=(air?b:b-y)*s;
   for(const [w,c] of [[3.2,'#15212b'],[1.6,'#ffed50']]){
    camera.strokeStyle=c;camera.lineWidth=w;
    camera.strokeRect(x0+s*x-1,y*s-1,width+2,height+2);
   }
  };
  if(air)r.views.forEach((v,j)=>v.detections.forEach(d=>mark(d.box,j*480)));
  else r.observations.forEach(d=>mark(d.box,0));
 }
 function expand(c,title){
  if(!ready||c===screen&&vTick!==k)return;
  stop();$('modal').classList.add('expanded');
  modal(title+' · '+vehicle(a)+' · '+timestamp(k/spec.hz),'<canvas id="lbLarge"></canvas>');
  const v=$('lbLarge');v.width=c.width;v.height=c.height;v.getContext('2d').drawImage(c,0,0)
 }
 $('lbFull').onclick=()=>expand(map,'Flight paths');
 $('lbExpand').onclick=screen.onclick=()=>expand(screen,air?'Forward / Downward':'Camera');
 $('lbBoxes').onchange=updateVideo;
 $('lbZoom').onclick=()=>{zoom=!zoom;btn('lbZoom',zoom?'Full area':'Zoom in');drawMap()};
 function drawMap(){
  if(!ready)return;
  const size=map.width,mult=zoom?3:1,L=size*mult,R=L/spec.width,p=state();
  const bound=x=>Math.max(0,Math.min(x-size/2,L-size));
  const dx=bound((p[a][0]-spec.x)*R),dy=bound((p[a][2]-spec.z)*R);
  const xy=v=>[(v[0]-spec.x)*R-dx,(v[2]-spec.z)*R-dy];
  ctx.drawImage(bitmap,-dx,-dy,L,L);
  const last=air?4*k:k,hz=air?20:spec.hz;
  const span=(spec.frames-1)/spec.hz;
  const order=Array.from({length:p.length},(_,i)=>i).filter(i=>i!==a);order.push(a);
  const col=i=>air?(i<8?0:1):(p[i][4]==='follow'?2:1);
  ctx.lineJoin='round';ctx.lineCap='round';
  for(const i of order){
   const base=colors[col(i)].slice(1).match(/../g).map(x=>parseInt(x,16));
   ctx.lineWidth=i===a?6:air?3.5:2.8;
   const step=air?20:3;
   for(let n=0;n<last;n+=step){
    const end=Math.min(n+step,last),age=(last-end)/hz;
    const fade=.65*Math.log1p(12*age/span)/Math.log(13);
    ctx.strokeStyle='rgb('+base.map(x=>Math.round(x+(255-x)*fade)).join(',')+')';
    ctx.beginPath();ctx.moveTo(...xy(world.p[n][i]));
    for(let j=n+1;j<=end;j++)ctx.lineTo(...xy(world.p[j][i]));
    ctx.stroke()
   }
  }
  visible=p.map(xy);
  for(const i of order){
   const [x,y]=visible[i];
   if(x< -30||y< -30||x>size+30||y>size+30)continue;
   const h=Math.min(1,Math.max(0,(p[i][1]-10)/(air?80:140)));
   const scale=(air ? .62 : .42)*(1+h*.75)*(i===a?1.38:1);
   drone(ctx,x,y,scale,col(i)===0?19:col(i)===1?213:165,33+18*h,p[i][3]||0,i===a,air&&p[i][7]);
  }
  const [x,y]=visible[a];
  ctx.fillStyle='#162f46';const X=Math.max(0,Math.min(size-103,x+25)),Y=Math.max(0,Math.min(size-44,y-47));
  ctx.fillRect(X,Y,103,44);ctx.fillStyle='white';ctx.font='bold 28px monospace';ctx.fillText(vehicle(a),X+12,Y+32);
  btn('lbLegend',(air?'Orange search · Blue evasion · Gray confirmed':mode==='static'?'Blue survey aircraft':'Blue search or approach · Green follow')+' · '+Math.round(spec.width/mult)+' m wide');
 }
 map.onclick=e=>{
  if(!ready)return;
  const rect=map.getBoundingClientRect(),x=(e.clientX-rect.left)*map.width/rect.width,y=(e.clientY-rect.top)*map.height/rect.height;
  let near=-1,best=38;visible.forEach(([u,v],i)=>{const d=Math.hypot(x-u,y-v);if(d<best){near=i;best=d}});
  if(near!==-1)open(mode,k,near,tab);
 };
 function listEvents(){
  events=[];
  for(const [n,r] of file.rows.entries()){
   const tags=[],m=r.comm,plan=r.plan,previous=file.rows[n-1];
   if(tab==='sense'||tab==='memory'){
    const count=air?r.sense.own.length:r.sense.observations.length;
    const prior=!previous?0:air?previous.sense.own.length:previous.sense.observations.length;
    if(count!==prior)tags.push(count+' observations');
    if(tab==='memory'&&air&&r.memory.focus!==previous?.memory.focus)tags.push('Focus '+(r.memory.focus||'cleared'));
   }
   if(tab==='comm'&&air){
    for(const dir of ['sent','received']){
     const names=[...new Set(m[dir].map(x=>wire[x].kind).filter(x=>radioFilter==='all'?x!=='state':x===radioFilter))];
     if(names.length)tags.push((dir==='sent'?'Sent ':'Received ')+names.join(', '));
    }
   }
   if(!air&&m.events?.length)tags.push(...m.events.map(j=>wire.events[j].event+' #'+wire.events[j].track));
   if(!air&&['memory','comm'].includes(tab)&&m.peer_reports.length)tags.push('Peer observations');
   if(tab!=='comm'||!air){
    if(plan.issued.length)tags.push('Request '+plan.issued.join(', '));
    if(air&&plan.returned.length)tags.push(...plan.returned.map(id=>id+' · '+file.plans[id].outcome));
    if(r.exec.skill!==previous?.exec.skill)tags.push(cap(r.exec.skill));
    if(air&&r.calls.length)tags.push(r.calls[0].tool)
   }
   if(tags.length)events.push([n,tags.join(' · ')]);
  }
  eventKeys=events.map(x=>x[0]);
  $('lbEvent').innerHTML=option('','Jump to event · '+events.length)+events.map(([n,title])=>option(n,timestamp(n/spec.hz)+' · '+title)).join('');
 }
 function stepEvent(dir){
  const i=dir<0?eventKeys.findLast(n=>n<k):eventKeys.find(n=>n>k);
  if(i!=null)seek(i)
 }
 $('lbEvent').onchange=()=>{if($('lbEvent').value!=='')seek(+$('lbEvent').value)};
 $('lbPast').onclick=()=>stepEvent(-1);$('lbFuture').onclick=()=>stepEvent(1);

 function inspect(){
  const row=selected(),t=k/spec.hz,p=state()[a],next=air?world.p[k*4+4][a]:world.p[k+1]?.[a];
  const obs=air?row.sense.own.length:row.sense.observations.length;
  const timings=air?world.wall[k]:ledger.wall[k];
  const cycle=air?world.p.slice(k*4,k*4+5).map((s,j)=>({t:(k*4+j)/20,p:s[a]})):null;
  const packet=id=>wire[id];
  const m=row.comm;
  const calls=Object.values(file.plans).filter(x=>x.t<=t+.00001).sort((x,y)=>x.t-y.t);
  const whole={flight:mode,aircraft:vehicle(a),sample:k,time_s:t,position:p.slice(0,3),next_position:next?.slice(0,3),cycle,
    ...row,requests:calls.filter(r=>[...row.plan.issued,...row.plan.applied,...(row.plan.returned||[]),row.plan.active].includes(r.id)),
    communication:air?{outgoing:m.sent.map(packet),arrivals:m.received.map(packet)}:{events:m.events.map(i=>wire.events[i])}};
  $('lbRaw').onclick=()=>{stop();modal('Sample '+k+' · '+vehicle(a)+' · '+timestamp(t),'<pre>'+clean(JSON.stringify(whole,null,2))+'</pre>')};
  $('lbInfo').innerHTML='<b>'+vehicle(a)+'</b> · '+cap(row.exec.skill)+' · '+p[1].toFixed(1)+' m high · '+count(obs,'observation')+
   '<div class="lbMuted">Position ('+vec(p)+') m · '+(air?'5 Hz':'2.5 Hz')+' · '+(timings[0]*1000).toFixed(0)+' ms fleet sensing</div>';
  const summary=[count(obs,'report'),air?count(row.memory.tracks.length,'track'):row.memory.total+' shared',
   air?m.received.length+' in · '+m.sent.length+' out':count(m.reports.length,'report'),
   row.plan.issued.length?'Request':row.plan.applied.length?'Adopted':row.plan.returned?.length?'Returned':
   calls.at(-1)?.end>t?'Pending':row.plan.active?'Active plan':'Local',
   cap(row.exec.next_skill||row.exec.skill),count(row.calls.length,air?'call':'step')];
  $('lbModules').querySelectorAll('button').forEach((button,i)=>{
   const sub=button.querySelector('small')||button.appendChild(document.createElement('small'));sub.textContent=summary[i];
  });
  tabs('lbModules','module',tab);
  const scroll=view.scrollTop,kept=Array.from(view.querySelectorAll('details[open]')).map(d=>d.dataset.key);
  const info={mode,air,a,k,t,hz:spec.hz,tab,p,next,row,file,wire,ledger,world,cycle,calls,radioFilter,memTrack};
  view.innerHTML=window.renderRecord(info);
  if(playing){
   view.querySelectorAll('details').forEach(d=>{if(kept.includes(d.dataset.key))d.open=true});
   view.scrollTop=scroll;
  }else view.scrollTop=0;
 }
 function draw(){
  if(!ready)return;
  $('lbRange').value=k;
  if(document.activeElement!==$('lbTime')||playing)$('lbTime').value=(k/spec.hz).toFixed(1);
  btn('lbSample',(k+1)+' / '+spec.frames);
  $('lbPrev').disabled=!k;$('lbNext').disabled=k===spec.frames-1;
  $('lbPast').disabled=!(eventKeys[0]<k);$('lbFuture').disabled=!(eventKeys.at(-1)>k);
  $('lbEvent').value=eventKeys.includes(k)?String(k):'';
  btn('lbCamName',(air?'Forward / Downward':'Aircraft view')+' · '+timestamp(k/spec.hz));
  btn('lbCamNote',(air?selected().sense.views.map(v=>v.frame).join(' · '):'Frame '+k+' · '+vehicle(a))+' · 480 px preview per view');
  drawMap();updateVideo();inspect();
 }
 function seek(n){
  stop();if(!ready)return;
  k=bounds(n,spec.frames-1);draw()
 }
 function loop(){
  if(!playing)return;
  if(k===spec.frames-1){stop();return}
  const start=performance.now();
  k++;draw();timer=setTimeout(loop,Math.max(15,1000/spec.hz/+$('lbSpeed').value-(performance.now()-start)))
 }
 $('lbPlay').onclick=()=>{
  if(playing)return stop();
  if(!ready)return;
  stopEverything();if(k===spec.frames-1)seek(0);
  playing=true;btn('lbPlay','Ⅱ');$('lbPlay').setAttribute('aria-label','Pause flight record');
  timer=setTimeout(loop,1000/spec.hz/+$('lbSpeed').value)
 };
 $('lbRange').oninput=e=>seek(+e.target.value);
 $('lbTime').onchange=e=>{seek(+e.target.value*spec.hz);e.target.value=(k/spec.hz).toFixed(1)};
 $('lbTime').onkeydown=e=>{if(e.key==='Enter')e.target.blur()};
 $('lbNext').onclick=()=>seek(k+1);$('lbPrev').onclick=()=>seek(k-1);
 $('lbPilot').onchange=e=>open(mode,k,+e.target.value,tab);
 $('lbModules').onclick=e=>{
  const v=e.target.dataset.module;if(!modules.includes(v)||!ready)return;
  stop();tab=v;listEvents();draw()
 };
 view.addEventListener('pointerdown',stop);
 view.addEventListener('focusin',stop);
 view.addEventListener('wheel',stop,{passive:true});
 view.addEventListener('click',e=>{
  const el=e.target.closest('button');if(!el)return;
  const {actor,at,section,filter,track}=el.dataset;
  if(filter!=null){radioFilter=filter;listEvents();draw();return}
  if(el.id==='lbFindTrack'){
   const tid=$('lbTrack').value;memTrack=tid===''?null:+tid;inspect();return
  }
  if(track!=null)memTrack=+track;
  if(section||at!=null||actor!=null){
   const n=at==null?k:bounds(+at*spec.hz,spec.frames-1);
   if(actor!=null&&+actor!==a)return open(mode,n,+actor,section||tab);
   if(section)tab=section;
   listEvents();seek(n)
  }
 });
 $('lbCopy').onclick=async()=>{
  if(!ready)return;
  const url=new URL(historyKey(),location.href);
  try{await navigator.clipboard.writeText(url.href);btn('lbCopy','Copied');setTimeout(()=>btn('lbCopy','Copy link'),1800)}
  catch{modal('Link to this sample','<pre>'+clean(url.href)+'</pre>')}
 };
 function showError(err,name,n,i,module){
  const line=$('lbStatus');line.hidden=false;
  line.textContent='Could not read the flight record. '+err.message+' ';
  const retry=document.createElement('button');retry.textContent='Retry';retry.onclick=()=>open(name,n,i,module);line.append(retry)
 }
 async function open(name,n,i,module){
  if(!specs[name])return;
  stopEverything();started=true;
  const same=mode===name;const version=++seq;
  mode=name;air=mode==='air';spec=specs[name];ready=false;
  if(!same){zoom=false;btn('lbZoom','Zoom in');setPilotList()}
  radioFilter='all';memTrack=null;
  k=bounds(n??spec.k,spec.frames-1);a=bounds(i??spec.pilot,spec.n-1);tab=modules.includes(module)?module:'sense';
  $('lbPilot').value=String(a);
  panel(mode);$('lbBody').hidden=true;$('lbStatus').hidden=false;btn('lbStatus','Reading '+vehicle(a)+'…');
  $('lbCopy').disabled=$('lbRaw').disabled=true;
  btn('lbTitle',spec.name);btn('lbDesc','Tokyo · '+(spec.width/1000)+' × '+(spec.width/1000)+' km · '+spec.n+' aircraft · '+spec.hz+' Hz · 0–'+timestamp((spec.frames-1)/spec.hz));
  btn('lbOld',timestamp((spec.frames-1)/spec.hz)+' ago');
  btn('lbTip',air?'Recorded sensor times. The path includes every 20 Hz pose. Inspect the command and its four physics steps under Execution.':'Recorded sensor times only. The map follows the original 2.5 Hz updates, including the final exposure.');
  $('lbRange').max=String(spec.frames-1);$('lbTime').step=String(1/spec.hz);$('lbTime').max=String((spec.frames-1)/spec.hz);
  try{
   const img='data/records/'+(air?'air':'ground')+'.jpg?v=11';
   const blobs=await Promise.all([read(name,'map'),read(name,a),read(name,'wire'),air?null:read(name,'memory'),picture(img)]);
   if(seq!==version)return;
   [world,file,wire,ledger,bitmap]=blobs;
   if(file.rows.length!==spec.frames)throw Error('Sample count mismatch');
   $('lbStatus').hidden=true;$('lbBody').hidden=false;$('lbCopy').disabled=$('lbRaw').disabled=false;
   ready=true;listEvents();cameraFile(a);draw()
  }catch(e){if(seq===version)showError(e,name,n,i,module)}
 }
 function go(name,at,i,module){
  const conf=specs[name];
  if(!conf)return;
  open(name,at==null?conf.k:Math.floor(+at*conf.hz+.0001),i,module);
  if(location.protocol.startsWith('http'))history.replaceState(null,'',historyKey());
  $('replay').scrollIntoView();
 }
 window.openFlightRecord=go;
 $('bookTabs').onclick=e=>{
  const name=e.target.dataset.book;
  if(!matchKeys.includes(name))return;
  if(name==='reference'){stopEverything();window.referenceRecords();if(location.protocol.startsWith('http'))history.replaceState(null,'','?run='+key+'&actor='+actor+'&frame='+tick+'#replay');return}
  go(name)
 };
 const pars=new URLSearchParams(location.search);
 if(pars.has('run')&&!pars.has('flight'))window.referenceRecords();
 else{
  const name=Object.hasOwn(specs,pars.get('flight'))?pars.get('flight'):'air',conf=specs[name];
  panel(name);
  const load=()=>{if(!started)open(name,pars.get('frame')??conf.k,pars.get('actor')??conf.pilot,pars.get('module'))};
  if(location.hash==='#replay'||pars.has('flight'))load();
  else{
   const o=new IntersectionObserver(entries=>{if(entries.some(x=>x.isIntersecting)){o.disconnect();load()}},{rootMargin:'400px'});
   o.observe($('replay'));
  }
 }
})();
