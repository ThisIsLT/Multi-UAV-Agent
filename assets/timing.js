'use strict';
(()=>{
 const data=window.moduleTimeline;
 let d,index=0,timer,zoom=matchMedia('(max-width: 850px)').matches;
 const detail=$('cycleMagnifier');
 const sec=t=>t.toFixed(2)+' s';
 const ms=t=>t==null?'—':t.toFixed(1)+' ms';
 const packet=n=>n==null?'—':n?'#'+n:'Onboard';
 const summary=map=>Object.entries(map).map(([name,n])=>n+' '+name).join(' · ')||'None';
 const view=$('moduleWindow'),plot=$('modulePlot'),bar=$('cycleRange'),jump=$('cycleJump');
 const table=(heads,rows)=>'<div class="wide"><table><thead><tr>'+heads.map(h=>'<th>'+clean(h)+'</th>').join('')+'</tr></thead><tbody>'+
  rows.map(row=>'<tr>'+row.map(v=>'<td>'+clean(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
 function records(r){
  const {memory:m,radio:b,plan:p,exec:e,timing:t}=r;
  const packets=[...new Set([...m.refs,...m.stateRefs,...b.received,...b.sent,...b.queued,e.sourceSeq].filter(Boolean))];
  const call=d.calls.find(c=>c.rid===(p.pending||p.rid));
  const related=packets.map(i=>{
   const q=d.packets[i];
   const use=[m.refs.includes(i)&&'Track',m.stateRefs.includes(i)&&'State',e.sourceSeq===i&&'Execution',b.received.includes(i)&&'Read',b.sent.includes(i)&&'Sent',b.queued.includes(i)&&'Queued'].filter(Boolean).join(' · ');
   return q?[use,packet(i),q.kind,vehicle(q.sender),q.frame||'—',sec(q.issued),sec(q.at),sec(q.consumed),q.query?'Query #'+q.query:q.ref?'#'+q.ref:'—']:[use,packet(i),'Outside excerpt'];
  });
  $('cycleRecords').innerHTML='<h4>Local memory · '+sec(r.t)+'</h4>'+table(['Track','Controller focus','Observation','Source','Age','Range','Updated'],
   m.items.map(a=>[a.key,m.selected===a.key?'Yes':'—',a.frame,packet(a.seq),sec(a.age),a.d.toFixed(1)+' m',m.changed.includes(a.key)?'Yes':'—']))+
   '<p>Entered memory · '+clean(m.added.join(', ')||'None')+' &nbsp; / &nbsp; Left memory · '+clean(m.removed.join(', ')||'None')+'</p>'+
   '<h4>Controller and aircraft</h4>'+table(['Stage','Request','Action','Track','Evidence','Effective time'],[
    ['Decision',p.rid,p.action,p.track||'—',packet(p.sourceSeq),sec(p.effective)],
    ['In flight',e.rid,e.skill,e.track||'—',packet(e.sourceSeq),sec(r.t)]
   ])+'<p>Command velocity ('+vec(e.command)+') m/s · Position ('+vec(e.position)+') → ('+vec(e.endPosition)+') m</p>'+
   '<p>Fleet sensing '+ms(r.sense.fleetMs)+' · Control '+ms(t.controlMs)+' · Physics '+ms(e.physicsMs)+' · Cycle '+ms(t.serviceMs)+'</p>'+
   (call?'<h4>'+clean(call.rid)+' · Request history</h4>'+table(['Issued','Adopted','Effective','API latency','Skill','Tool','Evidence at issue','Evidence at adoption'],[
    [sec(call.t),sec(call.end),sec(call.effective),ms(call.latencyMs),call.skill,call.tool,call.atIssue?.frame||'—',call.frame||'—']]):'')+
   '<h4>Packet log · '+related.length+' distinct packets</h4><p>Track and state labels mark explicit references. Arrival is the scheduled delivery time. Read is the recorded inbox time.</p>'+
   table(['Use','Packet','Kind','Sender','Frame','Sent','Arrival','Read','Related'],related);
 }
 function focusCycle(){
  const first=Math.min(100,Math.max(0,index-9)),slice=d.cycles.slice(first,first+20);
  $('cycleWindow').textContent=vehicle(d.agent)+' · '+sec(zoom?slice[0].t:d.start)+' to '+sec(zoom?slice[19].t+.25:d.end);
  if(!zoom)return;
  const counts=(r,k)=>k===0?r.sense.n:k===1?r.memory.updates:k===2?r.radio.received.length:k===3?r.plan.pending?1:0:r.exec.steps;
  const bands=[
   ['Perception','Candidates',Math.max(1,...slice.map(r=>r.sense.n))],
   ['Memory','Updated tracks',Math.max(1,...slice.map(r=>r.memory.updates))],
   ['Communication','Packets read',Math.max(1,...slice.map(r=>r.radio.received.length))],
   ['Planning','Qwen',1],['Execution','Action',5]
  ];
  const head=slice.map((r,i)=>i%4===0?'<b>'+r.t.toFixed(2)+'</b>':'').join('');
  detail.innerHTML='<div class="cycleTicks"><span>Time (s)</span>'+head+'</div>'+bands.map(([name,label,top],k)=>{
   const row=d.cycles[index];
   const val=k<3?label+' · '+counts(row,k):k===3?row.plan.adopt?'Adopted':row.plan.pending?'Pending':'In force':cap(row.exec.skill);
   return '<div class="miniBand"><div><b>'+name+'</b><span>'+clean(val)+'</span></div>'+slice.map((r,j)=>{
    const n=counts(r,k);
    const height=k===3&&r.plan.adopt?100:Math.round(100*n/top);
    const mark=k===3?(r.plan.issue?'↑':r.plan.adopt?'✓':''):k===4?r.exec.skill[0].toUpperCase():'';
    const title=sec(r.t)+' · '+name+' · '+(k===4?r.exec.skill:k===3?r.plan.adopt?'Adopted':r.plan.pending?'Pending':'In force':n);
    return '<button data-position="'+(j+first)+'" title="'+clean(title)+'" aria-label="'+clean(title)+'" aria-current="'+(first+j===index)+'" tabindex="-1"><i class="band'+k+' '+clean(k===4?r.exec.skill:r.plan.adopt&&k===3?'adopted':'')+'" style="height:'+height+'%">'+mark+'</i></button>';
   }).join('')+'</div>';
  }).join('')+'<small>Each bar spans 0.25 s. The first three rows scale to their own peak. ↑ Request · ✓ Adoption · Letters show the first letter of the action.</small>';
 }
 detail.onclick=e=>{
  const b=e.target.closest('[data-position]');
  if(b)seek(Number(b.dataset.position));
 };
 function scale(){
  detail.hidden=!zoom; view.hidden=zoom;
  $('cycleZoom').setAttribute('aria-pressed',String(zoom));
  $('cycleZoom').textContent=zoom?'Show 30 s overview':'Show 5 s detail';
 }
 $('cycleZoom').onclick=()=>{zoom=!zoom;scale();update(index)};
 matchMedia('(max-width: 850px)').addEventListener('change',e=>{zoom=e.matches;scale();update(index)});
 scale();
 function update(i,reveal=true){
  index=Math.max(0,Math.min(d.cycles.length-1,i));
  const r=d.cycles[index],{sense:s,memory:m,radio:b,plan:p,exec:e}=r;
  bar.value=index;focusCycle();
  const left=(200+1160*index/d.cycles.length)/1400;
  $('cycleHighlight').style.left=(100*left)+'%';
  const x=left*plot.offsetWidth;
  if(reveal && (x-view.scrollLeft<28 || x-view.scrollLeft>view.clientWidth-28))
   view.scrollLeft=x-view.clientWidth*.48;
  $('cycleTime').value=sec(r.t);
  bar.setAttribute('aria-valuetext',vehicle(d.agent)+' at '+sec(r.t));
  $('cyclePrev').disabled=index===0;
  $('cycleNext').disabled=index===d.cycles.length-1;
  jump.value=[...jump.options].some(o=>o.value===String(index))?String(index):'';
  const flags=p.issue?'Requested '+p.issue:p.adopt?'Adopted '+p.adopt:p.pending?'Waiting for '+p.pending:'Using '+p.rid;
  const focus=m.items.find(item=>item.key===m.selected);
  const frame=focus?focus.key+' · '+focus.frame:'No track selected';
  const rows=[
   ['Perception',s.counts[0]+' front · '+s.counts[1]+' down',s.frames.join(' / '),ms(s.fleetMs)+' fleet sensing'],
   ['Memory',m.n+' active · '+m.updates+' updated',frame,focus?packet(focus.seq)+' · '+sec(focus.age)+' old':m.removed.length+' expired'],
   ['Communication',b.received.length+' read · '+b.sent.length+' sent',summary(b.in),m.refs.length+' track references'],
   ['Planning',flags,'Active · '+p.skill+' / '+p.tool,'Next · '+p.action+' at '+sec(p.effective)],
   ['Execution',cap(e.skill)+(e.track?' · '+e.track:''),e.rid+' · '+e.steps+' physics steps','Decided at '+sec(e.decided)]
  ];
  $('moduleReadout').innerHTML=rows.map(([name,title,...lines])=>'<div><h4>'+name+'</h4><strong>'+clean(title)+'</strong>'+lines.map(l=>'<span>'+clean(l)+'</span>').join('')+'</div>').join('');
  $('cycleMap').href='?run=air&actor='+d.agent+'&frame='+r.k+'#replay';
  if($('cycleEvidence').open)records(r);
 }
 function stop(){clearInterval(timer);timer=null;$('cyclePlay').textContent='Play'}
 window.stopTimeline=stop;
 function seek(i){stop();update(i)}
 function start(){
  if(timer){stop();return}
  stopClips();pause();
  if(index===d.cycles.length-1)update(0);
  $('cyclePlay').textContent='Pause';
  timer=setInterval(()=>{update(index+1);if(index===d.cycles.length-1)stop()},250/Number($('cycleSpeed').value));
 }
 function episode(id){
  stop();d=data[id];
  tabs('episodes','episode',String(id));
  const svg='assets/architecture/timing'+(id?'36':'')+'.svg?v=8';
  $('moduleChart').src=$('cycleVector').href=svg;
  $('moduleChart').alt=vehicle(d.agent)+' activity from '+d.start+' to '+d.end+' seconds. '+d.summary.detections+' detection candidates, three model requests and 600 physics steps.';
  $('episodeNote').textContent=id?
   'U36 has no local detections in this interval. At 409.25 s it reads alert #126757 from U58. The new cover route takes effect at 410.50 s.':
   'At 68.00 s U11 reads report #21368 from U00 while following L003. It briefly switches to locate L004 at 68.25 s, then resumes following with onboard evidence.';
  const c=d.calls[1],events=new Map();
  const add=(t,text)=>events.set(Math.round((t-d.start)/d.dt),sec(t)+' · '+text);
  for(const a of d.calls){
   const code=a.rid.split('-')[1];
   add(a.t,code+' request');add(a.end,code+' adopted');add(a.effective,code+' in flight');
  }
  if(!id){add(68,'Report #21368');add(68.25,'Locate L004');add(68.5,'Onboard follow')}
  else add(409.25,'Alert #126757 · Q036 request');
  jump.innerHTML=option('','Jump to event')+[...events].sort((a,b)=>a[0]-b[0]).map(a=>option(...a)).join('');
  $('cycleCase').dataset.rid=c.rid;
  $('cycleCase').textContent='Inspect '+c.rid+' and its images';
  view.scrollLeft=0;
  update(Math.round((c.t-d.start)/d.dt));
 }
 $('episodes').querySelectorAll('button').forEach(b=>b.onclick=()=>episode(Number(b.dataset.episode)));
 $('cyclePlay').onclick=start;
 $('cyclePrev').onclick=()=>seek(index-1);
 $('cycleNext').onclick=()=>seek(index+1);
 $('cycleSpeed').onchange=()=>{if(timer){stop();start()}};
 $('cycleEvidence').ontoggle=()=>{if($('cycleEvidence').open)records(d.cycles[index])};
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
 bar.oninput=()=>seek(Number(bar.value));
 jump.onchange=()=>{if(jump.value!=='')seek(Number(jump.value))};
 plot.onclick=event=>{
  const rect=plot.getBoundingClientRect(),x=1400*(event.clientX-rect.left)/rect.width;
  if(x>=199&&x<=1361)seek(Math.floor((x-200)*d.cycles.length/1160));
 };
 episode(0);
})();
