"""Wall-clock mission for 16 by 48. Controller and renderer receive immutable snapshots."""
from bootstrap import HERE,OUT,BASE,LEGACY
import argparse,asyncio,sys,json,math,time,hashlib,zlib,shutil,gzip,io
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import deque,Counter
import cv2,numpy as np
from scipy.ndimage import maximum_filter
from mission import Ledger,save,pack,sha,observe_all,update_status,launch_delay,choose_images
from referee import Discovery,stop_action
from world import World
from orange3 import Orange3
from blue3 import Blue3
from spacing_route import SpacingRoute
from navigation import execute
from fast import prime,views,cache_peers
from clock_rt import Timer
from rt_render import Atlas
from sight import sense
from airtiles import CACHE
from settings6 import MAP
from time import perf_counter as now

def stats(data):
    if not len(data):return None
    return dict(mean=float(np.mean(data)),median=float(np.median(data)),p95=float(np.percentile(data,95)),max=float(max(data)))
def config(args):
    cfg=json.loads((BASE/'air.json').read_bytes())
    cfg['terrain_sha256']=sha(MAP.read_bytes())
    if args.qwen:
        from provider import model_name
        cfg['model']=model_name()
    assert (CACHE/'geometry.json').is_file(),'Needs existing GPU mesh cache'
    cfg.update(duration=args.duration,side=args.side,seed=args.seed,spacing=args.spacing,
        runtime='rt_air_v1',paced=args.paced,api_enabled=args.qwen,
        packet_issue_offset=.25,decision_offset=.25,model_ttl=args.ttl,
        atlas=True,model_warmup=0.,storage=args.archive,api_interval=args.interval,
        pre_roll='Sensors and static public map warmup, no incoming observations before flight.',
        discovery='21 exposures 4Hz. 5 m, same camera owner in range. Retirement at first actuation after confirmation, +250 ms.')
    return cfg

class Radio(Ledger):
    def __init__(self,root):
        self.root=root
        self.logs={k:(root/(k+'.jsonl')).open('x',encoding='utf8',buffering=1<<20)
                 for k in ('actions','wire','delivery','tools','discoveries')}
        self.seq=0;self.queue=deque();self.retired=set();self.sent=Counter();self.received=Counter()
        self.refs=Counter();self.used=set()
    def log(self,key,obj):
        if key=='wire':
            obj['issued']=round(obj['t']+.25,4);obj['at']=round(obj['at']+.25,4)
            self.sent[obj['kind']]+=1
        if key=='actions':
            refs=(obj.get('blue_path') or {}).get('threat_refs',[])
            if refs:self.refs[obj['i']]+=1;self.used.update(refs)
        super().log(key,obj)
    def deliver(self,t,agents):
        while self.queue and self.queue[0]['at']<=t+1.e-7:
            q=self.queue.popleft()
            for j in q['targets']:
                if j not in self.retired:
                    agents[j].receive(q)
                    self.received[q['kind']]+=1
            self.log('delivery',dict(seq=q['seq'],shot=q['t'],t=q['at'],consumed_at=t,i=q['i'],
                targets=[j for j in q['targets'] if j not in self.retired]))
def eligibility(q,reply,plan,t,a,closing):
    if not reply.get('ok'):return reply.get('error','api')
    if closing:return 'past_end'
    if not plan:return 'invalid'
    if a.retired:return 'retired'
    if q['age_sim_s']+.25>a.cfg['model_ttl'] or q['age_wall_s']+.25>a.cfg['model_ttl']:return 'expired'
    if any(k not in a.active for k in [plan.get('focus'),*plan.get('priority',[])] if k):return 'track_expired'
    return 'adopted'
class Decisions:
    def __init__(self,root,log,enabled):
        self.root=root;self.log=log;self.busy={}
        self.enabled=enabled;self.counts=Counter();self.applied=Counter();self.delays=[]
    async def connect(self):
        self.loop=asyncio.get_running_loop()
        if self.enabled:
            from provider import Provider
            self.api=Provider()
    def schedule(self,a,obs,rgb,t):
        if not self.enabled or a.i in self.busy or t>a.cfg['duration']-5. or t<a.next_call:return
        a.ncall+=1
        sl=slice(a.i*2,a.i*2+2)
        rid=f'U{a.i:02}-Q{a.ncall:03}'
        entries,images=choose_images(self.root,a,rid,obs[sl],None,rgb[sl])
        q=dict(rid=rid,t=t,i=a.i,prompt=a.question(),images=entries,options=a.active[:16],dispatch_wall_ns=time.time_ns())
        self.busy[a.i]=(q,asyncio.run_coroutine_threadsafe(self.api.ask(a.i,q['prompt'],images,230),self.loop),now())
        self.counts['issued']+=1;a.next_call=t+a.cfg['api_interval']
    def collect(self,crew,t,closing=False):

        for j,(q,f,sent) in list(self.busy.items()):
            if not f.done():
                if not closing:continue
                f.cancel();reply=dict(ok=False,error='past_end')
            else:reply=f.result()
            pilot=crew[j]
            plan=pilot.parse(reply['text'],q['options']) if reply['ok'] else None
            q.update(age_wall_s=now()-sent,age_sim_s=round(t-q['t'],5))
            outcome=eligibility(q,reply,plan,t,pilot,closing)
            adopted=outcome=='adopted'
            if adopted:
                self.log.log('tools',pilot.accept(q['rid'],plan,t))
                self.applied[j]+=1
            else:pilot.next_call=t+6.
            self.counts[outcome]+=1
            q.update(reply=reply,parsed=plan,applied=adopted,outcome=outcome,end=t,retired=pilot.retired,collected_wall_ns=time.time_ns())
            save(self.root/'requests'/(q['rid']+'.json'),q)
            if reply.get('latency') is not None:self.delays.append(reply['latency'])
            del self.busy[j]
    async def close(self):
        if self.enabled:await self.api.close()
class Evidence:
    def __init__(self,root,args):
        self.args=args;self.root=root
        self.frames=(root/'frames.jsonl').open('x',encoding='utf8',buffering=1<<20)
        self.capture=(root/'camera.bin').open('xb',buffering=1<<20)
        self.done=0;self.full=0;self.masks=0
    def save(self,k,obs,rgb,dep,ids):
        for j,(v,image,d,label) in enumerate(zip(obs,rgb,dep,ids)):
            ref=dict(v)
            ref.update(optical_sha256=sha(image),depth_sha256=sha(d),mask_sha256=sha(label))
            if j<32 and cv2.countNonZero(label):
                data=cv2.imencode('.png',label,[cv2.IMWRITE_PNG_COMPRESSION,1])[1].tobytes()
                ref['mask']=[self.capture.tell(),len(data)]
                self.capture.write(data);self.masks+=1
            if self.args.archive=='full' or (self.args.archive=='key' and (k%4==0 or v['detections'])):
                small=cv2.resize(image,(128,128),interpolation=cv2.INTER_AREA)
                data=cv2.imencode('.jpg',small,[cv2.IMWRITE_JPEG_QUALITY,65])[1].tobytes()
                ref['jpeg']=[self.capture.tell(),len(data)]
                self.capture.write(data);self.full+=1
            self.frames.write(pack(ref)+'\n')
        self.done+=1
    def close(self):
        self.capture.close();self.frames.close()
def prepare(root,args):
    cfg=config(args)
    assert args.duration*4==int(args.duration*4) and args.duration>0
    assert 128<=args.side<=640 and args.side%16==0
    assert shutil.disk_usage(root).free>2_500_000_000
    for k in ['frames','requests','source']:(root/k).mkdir()
    src={}
    for folder in [HERE,LEGACY]:
        for path in folder.iterdir():
            if path.suffix not in ('.py','.pyw','.json'):continue
            dest=root/'source'/folder.name/path.name
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(path,dest);src[folder.name+'/'+path.name]=sha(dest.read_bytes())
    save(root/'sources.json',src);save(root/'config.json',cfg)
    return cfg
def analyze(frames,rgb,depth):
    out=[]
    for f,c,d in zip(frames,rgb,depth):
        out.append(dict(f,detections=sense(f,c,d)))
    return out
def observe(renderer,process,poses,frames,t):
    tic=now()
    rgb,d,ids=renderer.render(poses,frames,t)
    render=now()-tic
    futures=[process.submit(analyze,frames[j:j+16],rgb[j:j+16],d[j:j+16]) for j in range(0,len(frames),16)]
    obs=[x for f in futures for x in f.result()]
    return rgb,d,ids,obs,render,now()-tic-render
class Controller:
    def __init__(self,root,cfg,w):
        self.crew=[(Orange3 if i<16 else Blue3)(i,cfg,w.terrain) for i in range(64)]
        for a in self.crew:
            a.next_call=launch_delay(a.i);a.broadcast=None
            a.team_positions=cache_peers.__get__(a)
            if a.team and cfg['spacing']:a.street=SpacingRoute(edge_buffer=True)
        self.radio=Radio(root);self.brain=Decisions(root,self.radio,cfg['api_enabled'])
        self.seen=set();self.judge=Discovery();self.applied=0
    def process(self,k,poses,history,obs,rgb,ids,final):
        t=k*.25;cmds=[];log=self.radio;crew=self.crew
        log.deliver(t,crew)
        for prev,curr in zip(history,history[1:]):self.judge.step(prev,curr)
        new=self.judge.sample(t,history[-1],ids)
        for e in new:
            e['effective']=t+.25
            poses[e['i']]=dict(poses[e['i']],found_at=t)
        observe_all(crew,t,poses,obs)
        update_status(log,crew,poses,new,self.judge.events,self.seen,t)
        self.brain.collect(crew,t)
        for i,a in enumerate(crew):
            if not a.retired:
                if a.rid and t-a.latest>a.cfg['api_interval']+a.cfg['model_ttl']:
                    a.plan={};a.tool_result={};a.rid=None
                self.brain.schedule(a,obs,rgb,t)
                cmd=execute(a)
            else:cmd=stop_action(a)
            cmd.update(effective=t+.25,within_horizon=not final,hold_attitude=a.retired)
            cmds.append(cmd)
            log.log('actions',cmd)
            if not a.retired:log.transmit(a,cmd,k)
        return cmds,new
async def capture(ctl,r,pool,processor,writer,save_sink,k,poses,frames,history,archive,final):
    t=k*.25;tic=now()
    rgb,dep,ids,obs,render,detection=await asyncio.get_running_loop().run_in_executor(pool,observe,r,processor,poses,frames,t)
    latency=now()-tic
    if archive and archive[0].done():archive.popleft().result()
    if len(archive)>=2:archive.popleft().result()
    archive.append(writer.submit(save_sink.save,k,obs,rgb,dep,ids))
    tic=now()
    cmds,new=await asyncio.get_running_loop().run_in_executor(pool,ctl.process,k,poses,history,obs,rgb,ids,final)
    end=now()
    return cmds,new,dict(render_ms=render*1000,detection_ms=detection*1000,sensor_ms=latency*1000,
            control_ms=(end-tic)*1000,ready_at=end,observations=sum(len(o['detections']) for o in obs))

def advance(w,cmds,stamp,origin,clock,pace):
    physical=0.;ts=[];rows=[];history=[w.pos]
    for i in range(5):
        if pace:clock.pause(stamp+.05*i)
        tic=now()
        w.step(cmds)
        physical+=now()-tic
        ts.append(now()-origin);history.append(w.pos)
        rows.append(w.poses())
    return history,rows,ts,physical
async def fly(args):
    setup=now();root=OUT/args.name
    cfg=prepare(root,args)
    w=World(cfg)
    prime(w)
    ctl=Controller(root,cfg,w)
    await ctl.brain.connect()
    pool=ThreadPoolExecutor(1);processor=ThreadPoolExecutor(6);writer=ThreadPoolExecutor(1);physics=ThreadPoolExecutor(1)
    loop=asyncio.get_running_loop()
    r=await loop.run_in_executor(pool,Atlas,cfg['side'])
    record=Evidence(root,args);archive=deque()
    poses=w.poses()
    save(root/'initial.json',poses)
    frames=views(poses,ctl.crew,0)
    await loop.run_in_executor(pool,observe,r,processor,poses,frames,0.)
    print('ready',r.info,'init_s',round(now()-setup,2),'qwen',args.qwen,flush=True)
    cmds=[dict(vel=[0.,0.,0.],yaw=q['yaw'],aim=q['gaze']) for q in poses]
    steps=round(cfg['duration']*4)
    timing=[];tick_times=[];history=[w.pos]
    tracks=(root/'tracks.jsonl').open('x',encoding='utf8',buffering=1<<20)
    def logtrack(planes,tick):
        tracks.write(pack(dict(t=round(tick*.05,4),planes=planes))+'\n')
    ticklog=(root/'timing.jsonl').open('x',encoding='utf8',buffering=1<<16)
    try:
        ticks=Timer();wake=Timer()
        t0=now()
        for k in range(steps):
            start=now();due=t0+k*.25
            logtrack(poses,k*5)
            shots=views(poses,ctl.crew,k)
            future=asyncio.create_task(capture(ctl,r,pool,processor,writer,record,k,poses.copy(),shots,history,archive,k==steps-1))
            history,points,ts,physical=await loop.run_in_executor(physics,advance,w,cmds,due,t0,ticks,args.paced)
            tick_times.extend(ts)
            for j,q in enumerate(points[:4]):logtrack(q,k*5+j+1)
            poses=points[-1]
            cmds,new,d=await future
            for e in new:w.retire(e['i'],e['effective'])
            if new:poses=w.poses()
            # Retirement takes effect at the actual hand-off. Hold the most recent
            # orientation, not the one a frame earlier at optical exposure.
            for i in range(16,64):
                if w.found[i] is not None:
                    cmds[i]=dict(cmds[i],yaw=poses[i]['yaw'],aim=poses[i]['gaze'],goal=poses[i]['pos'])

            finish=now()
            data=dict(k=k,t=k*.25,elapsed=start-t0,ready=d.pop('ready_at')-t0,finished=finish-t0,
                      lag_ms=(start-due)*1000,service_ms=(finish-start)*1000,
                      deadline_late_ms=max(0.,(finish-due-.25)*1000),physics_ms=physical*1000,
                      physics_at=ts,archive_backlog=len(archive),**d)
            timing.append(data);ticklog.write(pack(data)+'\n')
            if k%20==0 or k==steps-1:
                print(k,round(finish-t0,2),'ms',*[round(data[key],1) for key in ['render_ms','detection_ms','control_ms','physics_ms','service_ms','deadline_late_ms']],
                      'found',len(ctl.judge.events),'calls',dict(ctl.brain.counts),flush=True)
                ticklog.flush()
            if args.paced:await loop.run_in_executor(physics,wake.pause,due+.25)
        wall=now()-t0
        logtrack(poses,w.tick)
        if any(w.found[i] is not None and w.stopped[i] is None for i in range(16,64)):
            stop=[dict(vel=[0.,0.,0.],yaw=q['yaw'],aim=q['gaze']) for q in poses]
            with (root/'braking.jsonl').open('x',encoding='utf8') as stream:
                for _ in range(40):
                    w.step(stop)
                    stream.write(pack(dict(t=round(w.tick*.05,5),planes=w.poses()))+'\n')
                    if all(w.found[i] is None or w.stopped[i] is not None for i in range(16,64)):break
        assert all(w.found[i] is None or w.stopped[i] is not None for i in range(16,64))
        if ctl.brain.busy:await asyncio.wait([asyncio.wrap_future(x[1]) for x in ctl.brain.busy.values()],timeout=4.)
        ctl.brain.collect(ctl.crew,args.duration,True)
        for f in archive:f.result()
    finally:
        ticks.close();wake.close()
        await loop.run_in_executor(pool,r.close)
        for x in (pool,processor,writer,physics):x.shutdown()
        await ctl.brain.close();ctl.radio.close();tracks.close();ticklog.close();record.close()
    assert record.done==steps
    intervals=np.diff(tick_times)*1000.
    per=stats(intervals.tolist())
    progress=dict(duration=args.duration,wall_s=wall,startup_s=t0-setup,total_s=now()-setup,rtf=args.duration/wall,
        camera_hz=steps/wall,physical_hz=steps*5/wall,physics_intervals_ms=per,
        missed=sum(d['deadline_late_ms']>0 for d in timing),overspent=sum(d['service_ms']>250 for d in timing),
        frames=steps*128,exposures=steps,physics_steps=steps*5,blobs=record.full,evaluation_masks=record.masks,
        stats={key:stats([d[key] for d in timing]) for key in ['service_ms','lag_ms','render_ms','sensor_ms','detection_ms','control_ms','physics_ms','deadline_late_ms']},
        seed=args.seed,side=args.side,spacing=args.spacing,paced=args.paced,qwen=args.qwen,engine=r.info,
        count=len(ctl.judge.events),found=w.found,stopped=w.stopped,min_separation=w.min_sep,min_clearance=w.min_clear,
        calls=ctl.brain.counts,adopted=ctl.brain.applied,latency_s=stats(ctl.brain.delays),sent=ctl.radio.sent,
        deliveries=ctl.radio.received,alert_users=len(ctl.radio.refs),referenced_alerts=len(ctl.radio.used),pending=len(ctl.radio.queue),
        actions=64*steps,closed=True)
    save(root/'closed.json',progress)
    print('rtf',progress['rtf'],'missed',progress['missed'],'stats',progress['stats'],flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('name');p.add_argument('--duration',type=float,default=20.)
    p.add_argument('--seed',type=int,default=190581);p.add_argument('--side',type=int,default=320)
    p.add_argument('--qwen',action='store_true');
    p.add_argument('--spacing',action='store_true');p.add_argument('--paced',action='store_true')
    p.add_argument('--ttl',type=float,default=6.);p.add_argument('--interval',type=float,default=12.)
    p.add_argument('--archive',choices=['key','full','none'],default='key')
    args=p.parse_args()
    asyncio.run(fly(args))
