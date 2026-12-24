'use strict';
(()=>{
 const C=clean;
 const count=(n,unit)=>n+' '+unit+(n===1?'':'s');
 const sec=n=>n==null?'—':Number(n).toFixed(1)+' s';
 const u=n=>n==null?'—':vehicle(n);
 const fmt=n=>typeof n==='number'?Number(n.toFixed(3)):n??'—';
 const text=s=>'<p>'+C(s)+'</p>',note=s=>'<p class="lbMuted">'+C(s)+'</p>';
 const title=t=>'<h4>'+C(t)+'</h4>';
 const pre=data=>'<pre>'+C(typeof data==='string'?data:JSON.stringify(data,null,2))+'</pre>';
 const details=(s,data,open=false)=>'<details data-key="'+C(s)+'"'+(open?' open':'')+'><summary>'+C(s)+'</summary>'+data+'</details>';
 const rawData=(s,d)=>details(s,pre(d));
 const list=(values)=>'<dl>'+values.map(([label,val])=>'<dt>'+C(label)+'</dt><dd>'+C(val??'—')+'</dd>').join('')+'</dl>';
 const table=(cols,rows)=>'<div class="lbTable"><table><thead><tr>'+cols.map(c=>'<th>'+C(c)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(cell=>'<td>'+cell+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
 const nav=(s,tab,at,actor,track)=>'<button type="button" data-section="'+tab+'"'+(at!=null?' data-at="'+at+'"':'')+(actor!=null?' data-actor="'+actor+'"':'')+(track!=null?' data-track="'+track+'"':'')+'>'+C(s)+'</button>';
 const track=n=>n==null?'—':nav('#'+n,'memory',null,null,n);
 const code=s=>'<code>'+C(s)+'</code>';
 const signal=(s,d)=>'<div class="lbPair"><b>'+C(s)+'</b> '+C(d)+'</div>';
 function perception({air,k,row,t,world,ledger}){
  const s=row.sense;
  const views=air?s.views:[s],n=air?s.own.length:s.observations.length;
  let h=title('Input · '+sec(t))+text(air?'Forward and downward RGB with depth · 1,280 × 1,280 per view':'Onboard RGB with depth · 1,536 × 1,536')+
   table(['Sensor','Field of view','Position (m)','Detections'],views.map(v=>[C(air?v.frame:'Frame '+k),fmt(v.fov)+'°',C(vec(v.pos)),air?v.detections.length:v.observations.length]));
  h+=note('The camera preview uses the recorded RGB exposure. Boxes are a separate overlay. Depth pixels are not included in this viewer.');
  if(air){
   h+=title('Output · '+count(n,'local observation'));
   const rows=views.flatMap(v=>v.detections.map(d=>[C(v.cam),C(d.u+', '+d.v),C(vec(d.xyz)),d.pixels,fmt(d.q)]));
   h+=rows.length?table(['View','Pixel','Position (m)','Pixels','Quality'],rows):text('Neither camera detected an aircraft at this exposure.');
   h+=rawData('Observations retained by the pilot',s.own);
  }else{
   h+=title('Output · '+count(n,'report'));
   h+=n?table(['Track','Visual class','Position (m)','Score'],s.observations.map(o=>[track(o.track),C(cap(o.key)),C(vec(o.pos)),fmt(o.confidence)])):text('No new report at this exposure.');
   if(s.off_grade?.length)h+=rawData('Off-grade candidates · '+s.off_grade.length,s.off_grade);
  }
  return h+nav('Inspect memory update','memory')+rawData('Camera geometry and detector output',s);
 }
 function memory(x){
  const {air,row,k,hz,ledger,memTrack,a,wire}=x,m=row.memory;
  if(air){
   let h=title('Input · onboard observations and delivered packets')+
    text(count(row.sense.own.length,'local observation')+' · '+count(row.comm.received.length,'packet')+' delivered this tick')+
    title('Output · local track memory')+note('Reconstructed from the original controller and logged inputs. Track keys are local to this aircraft.');
   if(m.frozen)h+=text('Retired aircraft. The last memory state is frozen.');
   h+=list([['Focus',m.focus||'None'],['Stored tracks',m.tracks.length],['Peer states',Object.keys(m.peers).length]]);
   if(m.tracks.length)h+=table(['Key','Evidence','Source','Age','Range'],m.tracks.map(o=>[C(o.key),nav(o.frame||'Observation','sense',o.t,o.source),u(o.source)+(o.seq?' · '+nav('#'+o.seq,'comm',wire[o.seq].delivered):''),sec(o.age),fmt(o.d)+' m']));
   h+=m.tracks.map(o=>details(o.key+' · '+o.count+' updates',list([['Last observed',vec(o.p)],['Prediction',vec(o.x)],['Velocity',vec(o.v)],['Last local sighting',sec(o.own)]])+pre(o))).join('');
   const peers=Object.entries(m.peers).map(([i,id])=>{
    const q=wire[id];return [u(+i),nav('#'+id,'comm',q.delivered),C(vec(q.data.pos)),sec(q.t),sec(q.delivered)];
   });
   if(peers.length)h+=details('Peer states · '+peers.length,table(['From','Packet','Position','Sent','Delivered'],peers));
   return h+rawData('Stored memory at this sample',m);
  }
  const ids=[...new Set([memTrack,m.next,m.focus,...m.reported,...m.from_peers].filter(t=>t!=null))];
  const at=id=>ledger.tracks[id]?.updates.findLast(q=>q[0]<=k);
  let h=title('Input · reports to the shared tracker')+text(m.reported.length+' from this aircraft · '+m.from_peers.length+' associated tracks with peer evidence')+
   title('Output · shared track state')+text(m.total.toLocaleString()+' tracks in the fleet ledger · '+m.updated+' updated this tick')+
   note('The original tracking code reconstructed the shared ledger. Only selected context entered Qwen. Expand a track to see all updates through this sample.')+
   '<div class="lbFind"><label>Track ID <input id="lbTrack" type="number" min="1" value="'+(memTrack??'')+'"></label><button id="lbFindTrack">Look up</button></div>';
  if(memTrack!=null&&!at(memTrack))h+=text('No entry for this track at this time.');
  if(ids.length)h+=table(['Track','Class','Last seen','Hits','Owner'],ids.filter(at).map(id=>{const r=at(id);return [track(id),C(cap(r[8])),sec(r[1]/hz),r[9],u(r[11])]}));
  if(!ids.length)h+=text('No track is associated with this aircraft at this time.');
  for(const id of ids){
   const q=at(id);if(!q)continue;
   const rows=ledger.tracks[id].updates.filter(r=>r[0]<=k).reverse();
   h+=details('#'+id+' · '+cap(q[8])+' · '+rows.length+' updates',list([['Position',vec(q.slice(2,5))],['Velocity',vec(q.slice(5,8))],['Support',fmt(q[10])]])+
    table(['Time','Sources','Vote','Weight','Owner'],rows.map(r=>[nav(sec(r[0]/hz),'memory',r[0]/hz,null,id),r[12].map(i=>nav(u(i),'sense',r[0]/hz,i)).join(' ')||'—',C(r[13]||'—'),fmt(r[14]),u(r[11])])),id===memTrack);
  }
  return h+rawData('Aircraft associations',m);
 }
 function communication(x){
  const {air,row,wire,radioFilter,a,t,k,hz,ledger,mode}=x,m=row.comm;
  if(!air){
   let h=title('Output · '+count(m.reports.length,'shared observation'))+
    (m.reports.length?'<div>'+m.reports.map(track).join(' ')+'</div>':'')+
    title('Input · peer evidence on associated tracks');
   const shared=m.peer_reports.map(id=>{const r=ledger.tracks[id].updates.findLast(row=>row[0]<=k);
    return [track(id),r[12].filter(i=>i!==a).map(i=>nav(u(i),'sense',r[1]/hz,i)).join(' '),C(cap(r[8]))]});
   h+=shared.length?table(['Track','Contributors','Class'],shared):text('No matching peer report at this tick.');
   h+=note('Aircraft contribute to a common tracker. These logs do not record individual packet delivery or read times.');
   if(mode==='static')return h+text('The localization flight has no explicit assignment messages.')+rawData('Report references',m);
   const fleet=wire.events.filter(v=>v.t===t);
   h+=title('Assignment events · '+m.events.length+' local / '+fleet.length+' fleet');
   for(const j of m.events){
    const v=wire.events[j];
    h+=text(cap(v.event)+' · '+(v.key??v.reason??('#'+v.track)))+track(v.track)+(v.source!=null?nav('Evidence from '+u(v.source),'sense',v.t,v.source):'')+rawData('Event '+j,v);
   }
   const recent=wire.events.filter(v=>v.t<=t&&(v.i===a||v.source===a));
   const rows=arr=>table(['Time','Aircraft','Event','Track','Evidence'],arr.map(v=>[nav(sec(v.t),'comm',v.t,v.i),u(v.i),C(v.event),track(v.track),v.source==null?'—':nav(u(v.source),'sense',v.t,v.source)]));
   if(fleet.length)h+=details('All current assignments and releases',rows(fleet));
   return h+(recent.length?details('History involving this aircraft',rows(recent.reverse()),true):text('No assignment history for this aircraft yet.'))+rawData('Report references',m);
  }
  const filter=seq=>radioFilter==='all'||wire[seq].kind===radioFilter;
  let h='<div class="lbFilter">'+['all','query','reply','report','alert','state','plan','found'].map(v=>'<button data-filter="'+v+'" aria-pressed="'+(v===radioFilter)+'">'+cap(v)+'</button>').join('')+'</div>';
  h+=note('Delivery is recorded separately from use. Evidence links show which packet supplied a track or command.');
  function group(packets,inbox){
   const ids=packets.filter(filter).sort((i,j)=>Number(wire[i].kind==='state')-Number(wire[j].kind==='state'));
   let html=title((inbox?'Input · received':'Output · sent')+' · '+ids.length);
   if(!ids.length)return html+text('No matching packet this tick.');
   for(const id of ids){
    const q=wire[id],r=q.data;
    const used=row.memory.tracks.filter(v=>v.seq===id).map(v=>v.key);
    const use=[...used,...(row.exec.source_seq===id?['command']:[]),...(m.queries?.includes(id)?['handled query']:[])];
    const who=inbox?u(q.i)+' → '+u(a):u(a)+' → '+(q.targets.length===1?u(q.targets[0]):q.targets.length+' teammates');
    let block=signal('#'+id+' · '+cap(q.kind),who)+text(q.text)+
     note('Sent '+sec(q.t)+' · Due '+sec(q.at)+' · '+(q.delivered==null?'No delivery recorded':(inbox?'Delivered ':'Delivery log ')+sec(q.delivered)));
    if(use.length)block+=text('Controller references · '+use.join(', '));
    if(q.kind==='reply'&&r.query!=null&&wire[r.query])block+=nav('Query #'+r.query,'comm',wire[r.query].t,wire[r.query].i);
    if(q.frame)block+=nav(q.frame,'sense',r.shot??q.t,q.i);
    if(inbox)block+=nav('Sender at '+sec(q.t),'comm',q.t,q.i);
    if(!inbox&&q.recipients.length)block+=details('Inspect delivery to '+q.recipients.length+' aircraft',q.recipients.map(i=>nav(u(i),'comm',q.delivered,i)).join(' '));
    if(q.kind==='query'){
     const replies=x.responses.get(id)||[];
     if(replies.length)block+=details('Replies in this flight · '+replies.length,replies.map(r=>nav('#'+r.seq+' · '+u(r.i)+' at '+sec(r.t),'comm',r.t,r.i)).join(' '));
    }
    block+=rawData('Packet #'+id,q);
    html+=q.kind==='state'&&radioFilter==='all'?details('State #'+id+' · '+who,block):'<div class="lbMessage">'+block+'</div>'
   }
   return html;
  }
  return h+group(m.received,true)+group(m.sent,false);
 }

 function requestBox(x,r){
  const now=r.end==null||r.end<=x.t+.00001;
  const events=Array.isArray(r.receipts)?r.receipts:[r.receipts];
  const meter=events.find(item=>item.ok)||events.at(-1);
  const counts=meter.usage;
  const caption=!now?'Awaiting reply':r.applied!=null?'Applied at '+sec(r.applied):cap(r.outcome||'not applied');
  let h=title(r.id+' · '+caption)+nav('Input at '+sec(r.t),'plan',r.t);
  if(x.air&&r.end!=null)h+=nav('Return at '+sec(r.end),'plan',r.end);
  if(r.applied!=null&&now)h+=nav('Inspect control','calls',r.applied);
  if(now){
   h+=title('Output · '+(meter.model||'Qwen'))+(r.answer?pre(r.answer):text('No reply text was retained for this outcome.'));
   if(Number.isFinite(counts?.prompt_tokens)&&Number.isFinite(counts?.completion_tokens))h+=note(counts.prompt_tokens+' input tokens · '+(counts.prompt_tokens_details?.image_tokens??'unmetered')+' image tokens · '+counts.completion_tokens+' output tokens');
   else h+=note('Token usage was not returned.');
   h+=rawData('Receipts · '+events.length+' attempt'+(events.length===1?'':'s'),events);
   if(r.command||r.parsed)h+=rawData('Controller interpretation',r.command||r.parsed);
  }else h+=note('The controller was still using its previous plan. Jump to the return time to read the response.');
  h+=title('Input · original request attachments')+'<div class="lbPromptPics">'+r.images.map(im=>{
   const src=requestImage(im.sha256),name=im.path.split('/').pop();
   return '<figure><a href="'+C(src)+'" target="_blank" rel="noopener"><img alt="'+C(name)+'" src="'+C(src)+'" loading="lazy"></a><figcaption>'+C(name)+'</figcaption></figure>';
  }).join('')+'</div>'+rawData('Attachment paths and SHA-256',r.images);
  h+=r.system?details('System prompt',pre(r.system)):note('The request used a single user message. No system message was sent.');
  h+=details('User prompt',pre(r.prompt),true);
  if(r.context)h+=rawData('Context at dispatch',r.context);
  return h+rawData('Available choices',r.options||r.choices||[]);
 }
 function planning(x){
  const {row,file,air,calls,t}=x,p=row.plan;
  const recent=calls.at(-1),active=file.plans[p.active],input=recent||active;
  let h=title('Decision at '+sec(t))+list([['Issued now',p.issued.join(', ')||'None'],...(air?[['Returned now',p.returned.join(', ')||'None']]:[]),['Applied now',p.applied.join(', ')||'None'],['In control',p.active||'Local control']]);
  h+=note(air?'Requests return asynchronously. A rejected or pending reply does not replace the active decision.':'All pilots wait at each request time. API latency is wall time and does not advance the simulation.');
  if(!input)return h+text('Local control is running. No model request has been issued yet.')+rawData('Planner state',p);
  for(const id of p.returned||[])if(id!==input.id&&id!==active?.id)h+=details('Returned now · '+id,requestBox(x,file.plans[id]),true);
  if(active&&active!==input)h+=details('Active decision · '+active.id,requestBox(x,active));
  h+=requestBox(x,input);
  h+=details('Earlier requests · '+Math.max(0,calls.length-1),calls.slice(0,-1).reverse().map(r=>nav(r.id+' · '+sec(r.t),'plan',r.t)).join(' '));
  return h+rawData('Planner state',p)
 }
 function execution(x){
  const {row,air,p,next,cycle,t,hz}=x,e=row.exec;
  const pos=v=>v?vec(v.slice(0,3))+' m':'—';
  let h=title('Input · controller state')+list([['Position',pos(p)],['Plan',row.plan.active||'Local control'],['Skill',cap(e.skill)],['Track',e.track],['Goal',pos(air?e.goal:e.waypoint)]]);
  if(air){
   h+=text(e.text||'No text command recorded.')+title('Output · flight and camera commands')+
    list([['Velocity',vec(e.vel)+' m/s'],['Yaw',fmt(e.yaw)+'°'],['Front field of view',fmt(e.next_front_fov)+'°'],['Source packet',e.source_seq?'#'+e.source_seq:'No peer reference']]);
   h+=title('Result · 20 Hz physics')+table(['Seconds','Position (m)','Velocity (m/s)'],cycle.map(step=>[step.t.toFixed(2),C(vec(step.p)),C(vec(step.p.slice(4,7)))]));
   if(e.coordination)h+=rawData('Team coordination',e.coordination);
   if(e.relay)h+=rawData('Handoff state',e.relay);
  }else{
   h+=title('Output · '+(next?'next state':'terminal exposure'))+list([['Next skill',cap(e.next_skill)],['Next track',e.next_track],['Selected turn',e.turn_deg==null?'—':e.turn_deg+'°'],['Next position',pos(next)]]);
   if(e.candidates.length)h+=table(['Turn','Test','Score'],e.candidates.map(v=>[v.angle+'°',C(v.status),fmt(v.score)]));
   h+=note('Waypoint and steering tests were recomputed using the original controller. Positions come from the exposure log.');
  }
  if(next&&x.k+1<x.file.rows.length)h+=nav('Inspect resulting image · '+sec(t+1/hz),'sense',t+1/hz);
  else h+=text('This is the last recorded exposure.');
  return h+rawData('Execution record',e);
 }
 function tools(x){
  const {air,row,file,k,t,hz}=x,e=row.exec,active=file.plans[row.plan.active];
  let h=title('Skill and control at '+sec(t));
  if(air){
   h+=list([['Requested skill',e.requested_skill],['Executed skill',e.skill],['Plan tool',e.tool],['Track',e.track]]);
   h+=text(e.text||'');
   if(!row.calls.length){
    h+=note('No new tool call at this tick. The current skill and camera commands are evaluated by the flight controller.');
    if(active?.applied!=null){
     h+=nav('Last accepted call · '+sec(active.applied),'calls',active.applied);
     const item=file.rows[Math.round(active.applied*hz)].calls.find(v=>v.rid===active.id);
     if(item)h+=details('Earlier result · '+active.id,pre(item),true);
    }
   }
  }else{
   h+=list([['At exposure',e.skill],['After update',e.next_skill],['Policy',row.plan.policy],['Turn order',row.plan.turn]]);
   h+=note('Qwen selected a policy at planning times. The entries below trace controller functions, including recomputed calls. They are not independent Qwen tool requests.');
  }
  if(active)h+=nav('Read active prompt and reply','plan',active.applied??active.end??active.t);
  for(const v of row.calls){
   h+='<div class="lbCall">'+title(v.name||v.tool)+note(air?v.rid+' · '+v.skill+' · '+v.reason:(v.source==='logged'?'Recorded input or result':'Reconstructed controller step'))+
    '<b>Input</b>'+pre(v.args)+'<b>Output</b>'+pre(v.result)+'</div>';
  }
  return h+nav('Check execution','exec');
 }
 const readers={sense:perception,memory,comm:communication,plan:planning,exec:execution,calls:tools};
 const links=new WeakMap();
 window.renderRecord=info=>{
  if(info.air&&info.tab==='comm'){
   if(!links.has(info.wire)){
    const index=new Map();
    for(const msg of Object.values(info.wire))if(msg.kind==='reply'){
     const id=msg.data.query;if(!index.has(id))index.set(id,[]);index.get(id).push(msg)
    }
    links.set(info.wire,index)
   }
   info.responses=links.get(info.wire);
  }
  return readers[info.tab](info)
 }
})();
