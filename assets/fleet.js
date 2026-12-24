'use strict';
(()=>{
const {usage,units,groups}=window.fleetData;
const {air,flights}=window.recordings;
const {symbols,hz,chapters:cuts,samples}=air;
const v=$('skyVideo'), shell=$('theater'),screen=$('skyScreen'),pilot=$('skyPilot'),seek=$('skyPosition');
const limit=symbols.length-1, clamp=i=>Math.max(0,Math.min(limit,i));
seek.max=limit;
const clock=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
const frame=()=>clamp(Math.floor(v.currentTime*hz+1e-5));
const chapter=()=>cuts.reduce((a,c,k)=>c[0]<=index?k:a,0);
const sec=i=>cuts[chapter()][1]+(i-cuts[chapter()][0])/hz;
const pairs=cuts.map(([,t,a,b])=>[a,b]);
$('skyChapters').innerHTML=cuts.map(([f,t,a,b])=>'<button data-jump="'+f+'">'+clock(f/hz)+' <b>'+vehicle(a)+' and '+vehicle(b)+'</b></button>').join('');
const chapters=[...$('skyChapters').children];
pilot.insertAdjacentHTML('beforeend',Array.from({length:32},(_,i)=>option(i,vehicle(i)+(i<8?' · Search':' · Evasion'))).join(''));
let index=0,mode='wall',unit=-1,lastMap='wall',pending=null,playWanted=false,starting=true;
const write=(id,s)=>$(id).textContent=s;
const num=(x,d=0)=>x==null?'—':x.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
const timegap=x=>x==null?'—':num(x,2)+' s';
const tick=i=>{
 index=clamp(i);seek.value=index;
 write('skyClock',clock(v.ended?(limit+1)/hz:index/hz)+' / '+clock((limit+1)/hz));
 write('skySim','Sim '+sec(index).toFixed(1)+' s');
 chapters.forEach((b,k)=>b.setAttribute('aria-current',String(k===chapter())));
 const who=unit<0?pairs[chapter()][0]:unit;
 const [alt,speed,skill,decision]=samples[index][who];
 write('airLine',vehicle(who)+'    ·    '+alt.toFixed(1)+' m    ·    '+speed.toFixed(1)+' m/s    ·    '+skill+'    ·    '+(decision?'Plan '+decision:'Local control'));
};
function playing(on){
 playWanted=on;write('skyPlay',on?'Ⅱ':'▶');$('skyPlay').setAttribute('aria-label',on?'Pause recording':'Play recording');
}
function stop(){
 playWanted=false;v.pause();playing(false);
}
window.stopSky=stop;
$('recordAir').onclick=()=>window.openFlightRecord('air',sec(index),unit<0?pairs[chapter()][0]:unit);
$('inspectAir').onclick=()=>window.inspectPlans('air',sec(index),unit<0?pairs[chapter()]:[unit]);
function start(){
 window.stopFlightRecord?.();
 starting=false;$('skyStart').hidden=true;
 window.stopTimeline?.();pause();$('movie').pause();window.stopTrace?.();playing(true);
 if(v.ended&&pending===null){v.currentTime=0;tick(0)}
 v.play().catch(error=>{if(error.name!=='AbortError'){playing(false);$('waitSky').hidden=true}});
}
function go(i,play=false){
 stop();starting=false;$('skyStart').hidden=true;tick(i);
 pending=index;
 if(v.readyState<1){v.preload='auto';if(!v.networkState||v.networkState===3)v.load();$('waitSky').hidden=false}
 else {v.currentTime=index/hz;pending=null}
 if(play)start();
}
function update(){
 if(pending===null&&v.readyState>=2&&!v.seeking)tick(frame());
}
function toggle(){if(playWanted)stop();else start()}
function load(view,u=-1){
 if(view===mode&&unit===u&&!v.error)return;
 const resume=playWanted;
 stop();
 if(view!=='single')lastMap=view;
 mode=view;unit=u;
 pilot.value=u<0?'':String(u);
 const asset=u<0?view:'bank'+Math.floor(u/8),src='data/fleet/'+asset+'.mp4?v=10';
 const dual=unit>=0;
 tabs('skyViews','sky',view);
 $('skyReturn').hidden=!dual;
 screen.classList.toggle('dual',dual);
 $('lensNames').hidden=!dual;
 write('skyTip',dual?'Both cameras on '+vehicle(u)+' at the recorded pose. Select another aircraft or return to the map at this instant.':'Select an aircraft on the map or a camera pair to enlarge both views. Switch layouts at any time.');
 if(dual){
  v.style.left=u%2?'-100%':'0%';
  v.style.top=-(Math.floor(u%8/2)*100)+'%';
  write('srcFront',vehicle(u)+' · Forward');write('srcDown',vehicle(u)+' · Downward');
 }else {v.style.left=v.style.top='0%'}
 v.setAttribute('aria-label',dual?'Forward and downward cameras on '+vehicle(u):view==='wall'?'Map and 64 cameras':'Map and four enlarged cameras');
 if(v.getAttribute('src')!==src||v.error){
  write('waitSky','Loading video…');
  $('waitSky').hidden=starting&&!dual;
  if(dual||!starting){starting=false;$('skyStart').hidden=true}
  v.poster=dual?'':'data/fleet/'+view+'.jpg?v=10';
  pending=starting?null:index;
  v.preload=starting?'none':'auto';v.src=src;v.load();
  v.playbackRate=+$('skySpeed').value;
  }
 if(resume)start();
 tick(index);
}
v.onloadedmetadata=()=>{
 if(pending!==null){let k=pending;pending=null;v.currentTime=k/hz}
 v.playbackRate=+$('skySpeed').value;
};
v.onplaying=v.oncanplay=v.onseeked=()=>{$('waitSky').hidden=true;update()};
v.onwaiting=()=>{$('waitSky').hidden=false};
v.onerror=()=>{stop();write('waitSky','Unable to load this view. Try a different layout or the MP4 links below.');$('waitSky').hidden=false};
v.onended=()=>{playing(false);tick(limit)};
v.ontimeupdate=update;
if(v.requestVideoFrameCallback){
 const redraw=(_,m)=>{if(!v.paused&&pending===null&&!v.seeking)tick(clamp(Math.round(m.mediaTime*hz)));v.requestVideoFrameCallback(redraw)};
 v.requestVideoFrameCallback(redraw);
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
$('skyPlay').onclick=toggle;
$('skyStart').onclick=e=>{e.stopPropagation();start()};
$('skyBack').onclick=()=>go(index-1);
$('skyStep').onclick=()=>go(index+1);
$('skyReturn').onclick=()=>load(lastMap);
seek.oninput=()=>go(+seek.value);
$('skySpeed').onchange=()=>{v.playbackRate=+$('skySpeed').value};
const expand=$('skyExpand');
expand.onclick=async()=>{
 try{
  if(document.fullscreenElement)return await document.exitFullscreen();
  if(shell.requestFullscreen)return await shell.requestFullscreen();
 }catch{}
 shell.classList.toggle('expandedSky');
};
document.addEventListener('keydown',e=>{if(e.key==='Escape')shell.classList.remove('expandedSky')});
$('skyViews').querySelectorAll('button').forEach(b=>b.onclick=()=>load(b.dataset.sky));
pilot.onchange=()=>pilot.value===''?load(lastMap):load('single',+pilot.value);
chapters.forEach(b=>b.onclick=()=>go(+b.dataset.jump,true));
function hit(e){
 if(unit>=0)return -1;
 const b=screen.getBoundingClientRect(),x=(e.clientX-b.left)*3840/b.width,y=(e.clientY-b.top)*2160/b.height;
 if(x>=40&&x<1700&&y>=120&&y<1780){
  let distance=58,best=-1;
  symbols[index].forEach(([a,b],k)=>{
   const d=Math.hypot(a-x,b-y);if(d<distance){best=k;distance=d}
  });
  return best;
 }
 if(mode==='wall'&&x>=1760&&y>=120){
  const col=Math.floor((x-1760)/256),row=Math.floor((y-120)/252);
  if(col<8&&row<8)return row*4+Math.floor(col/2);
 }else if(mode==='focus'&&x>=1760&&x<3790&&y>=120&&y<2143)return pairs[chapter()][y>=1137?1:0];
 return -1;
}
screen.onpointermove=e=>{
 const i=hit(e);screen.style.cursor=i<0?'pointer':'zoom-in';
 screen.title=i<0?'Play or pause':'Inspect '+vehicle(i);
};
screen.onclick=e=>{
 const i=hit(e);if(i<0)toggle();else load('single',i);
};
tick(0);

const row=(cells,attr='')=>'<tr '+attr+'>'+cells.map(x=>'<td>'+x+'</td>').join('')+'</tr>';
const costs=r=>[num(r.input,1),num(r.input-r.image,1),num(r.image,1),num(r.share,2)+'%',num(r.output,1)];
$('groupRates').innerHTML=groups.map(r=>row([clean(r.name),timegap(r.gap),num(r.calls,2),...costs(r)])).join('');
const max=Math.max(...groups.map(r=>r.input));
$('usageBars').innerHTML=groups.slice(1).map(r=>{
 const pct=n=>100*n/max+'%';
 return '<div><span>'+clean(r.name)+'</span><div class="barShell"><b style="width:'+pct(r.input-r.image)+'"></b><i style="width:'+pct(r.image)+'"></i></div><strong>'+num(r.input)+'</strong></div>';
}).join('')+'<div class="keyBar"><span>Mean input per call</span><b></b> Text <i></i> Image</div>';
$('byTask').querySelector('tbody').innerHTML=usage.map(r=>{
 const title=r.id==='DistrictB'?'District B (separate)':'<a href="?run='+r.id+'#replay">'+clean(r.name)+'</a>';
 return row([title,timegap(r.gap),num(r.measured)+' / '+num(r.requests),num(r.input,1),num(r.image,1),num(r.share,2)+'%',num(r.output,1)]);
}).join('');
const opts=units.map((u,i)=>option(i,u.id+' · '+u.role)).join('');
$('flightTotals').innerHTML=flights.map(r=>row([clean(r.name),r.adopted+' / '+r.n,timegap(r.gap),num(r.calls,2),num(r.input,1),num(r.image,1),num(r.share,2)+'%',num(r.output,1)])).join('');
$('ratePilot').innerHTML=opts;
$('unitRows').innerHTML=units.map((u,i)=>row(['<button data-unit="'+i+'">'+u.id+'</button>',u.requests,timegap(u.gap),...costs(u)],'data-row="'+i+'"')).join('');
function showUnit(i){
 const r=units[i];
 $('ratePilot').value=String(i);
 write('rateSpan',num(r.requests)+' requests from '+timegap(r.first)+' to '+timegap(r.last));
 $('rateDetail').innerHTML='<div class="wide"><table class="rates"><thead><tr><th>Mean gap</th><th>Median</th><th>Input</th><th>Text</th><th>Image</th><th>Image share</th><th>Output</th></tr></thead><tbody>'+row([timegap(r.gap),timegap(r.median),...costs(r)])+'</tbody></table></div>';
 write('rangeInfo','The shortest gap was '+timegap(r.shortest)+' and the longest was '+timegap(r.longest)+'. '+(r.retired==null?'This aircraft remained active through the end.':'This aircraft retired at '+timegap(r.retired)+'.')+' Its requests included '+r.crops+' additional '+(r.crops===1?'crop.':'crops.'));
 $('unitRows').querySelectorAll('tr').forEach(tr=>tr.classList.toggle('highlight',+tr.dataset.row===i));
}
$('unitRows').onclick=e=>{const el=e.target.closest('[data-row]');if(el){showUnit(+el.dataset.row);$('airRates').scrollIntoView({block:'nearest'})}};
$('ratePilot').onchange=e=>showUnit(+e.target.value);
showUnit(11);
})();
