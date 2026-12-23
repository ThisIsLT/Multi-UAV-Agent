"""Asynchronous Qwen planning, synchronous simulated sensing, 20 Hz independent execution."""
import json,sys,time,asyncio,hashlib,shutil,math,os
from collections import deque,Counter
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cv2,numpy as np
from settings6 import OUT
from referee import Discovery,stop_action
from navigation import execute
from agents import Pilot,friends,show,pretty
from world import World,policy
from sight import sense,jpg,crop
from provider import Provider
from aircamera import Renderer

def pack(d):return json.dumps(d,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def sha(b):return hashlib.sha256(b).hexdigest()
def save(p,d):
    with p.open('x',encoding='utf8') as h:json.dump(d,h,ensure_ascii=False,indent=1,allow_nan=False)
class Ledger:
    def __init__(self,root):
        self.root=root
        self.logs={name:(root/(name+'.jsonl')).open('x',encoding='utf8',buffering=1) for name in ('tracks','frames','wire','delivery','actions','tools','discoveries')}
        self.seq=0;self.queue=deque();self.retired=set()
    def log(self,key,obj):self.logs[key].write(pack(obj)+'\n')
    def send(self,a,kind,data,text,to=None,frame=None):
        self.seq+=1
        q=dict(seq=self.seq,t=a.t,i=a.i,kind=kind,frame=frame,targets=[j for j in friends(a.i) if j not in self.retired] if to is None else [to],
               data=data,text=text,at=round(a.t+a.cfg['radio_delay'],5))
        self.log('wire',q);self.queue.append(q)
        return q['seq']
    def deliver(self,t,agents):
        while self.queue and self.queue[0]['at']<=t+1e-6:
            q=self.queue.popleft()
            for j in q['targets']:agents[j].receive(q)
            self.log('delivery',dict(seq=q['seq'],t=t,i=q['i'],targets=q['targets']))
    def transmit(self,a,cmd,epoch):
        extra=cmd.get('coordination') or {}
        relay=cmd.get('relay')
        self.send(a,'state',dict(relay=relay,pos=show(a.p),vel=show(a.v),skill=cmd['skill'],focus=cmd['target'],slot=extra.get('slot'),seen_age=extra.get('own_age'),gap=extra.get('gap')),
            f"Position {pretty(a.p)}, velocity {pretty(a.v)}, skill {cmd['skill']}"+(f", slot {extra['slot']}, observers {extra['members']}" if extra else '')+(f", relay {relay['role']}, relief required {relay['need']}" if relay else ''))
        obs_seq=None
        if a.own:
            obs_seq=self.send(a,'alert' if a.team else 'report',dict(items=a.own,shot=a.t),
              ('Search aircraft alert. ' if a.team else 'Contact report. ')+f"Visible aircraft {len(a.own)}. "+' '.join(f"{z['frame']} position {pretty(z['xyz'])}" for z in a.own),frame=a.own[0]['frame'])
        if a.signal or cmd['skill']!=a.broadcast:
            self.send(a,'plan',dict(rid=a.rid,goal=cmd['goal'],skill=cmd['skill']),
                  f"Intent {cmd['skill']}. "+cmd['text'])
            a.broadcast=cmd['skill']
        if a.signal=='query' or (a.t-a.lastseen>=1 and a.t-a.last_ask>6. and (epoch+a.i)%5==0):
            self.send(a,'query',dict(pos=show(a.p),rid=a.rid,around=cmd['target'],last_frame=extra.get('frame')),
                (f"Local rescan {pretty(cmd['target'])}, last frame {extra['frame']}. Report new observations and times." if extra.get('gap') else 'Share recent observations of the other team and exposure times to update the track.'))
            a.last_ask=a.t
        for j,seq in a.ask:
            if j in self.retired:continue
            if a.own or a.i==next((u for u in friends(j) if u not in self.retired),-1):
                self.send(a,'reply',dict(items=[],shot=a.t,query=seq,ref=obs_seq),
                   f"Reply to query {seq}. "+(f'Position already sent in event #{obs_seq}.' if a.own else 'No new observations in view.'),j,
                   a.own[0]['frame'] if a.own else None)
        a.ask=[];a.signal=None
    def close(self):
        for h in self.logs.values():h.close()
EMPTY_MASK=cv2.imencode('.png',np.zeros((640,640),np.uint8),[cv2.IMWRITE_PNG_COMPRESSION,9])[1].tobytes()
def store_frame(args):
    root,v,image,d,mask=args
    f=v['frame']
    jpeg=None  # Encode full size only when this exposure is actually requested.
    # Full RGB-D always enters sense(). Only non-request playback previews are downsized.
    buf=cv2.imencode('.jpg',cv2.resize(image,(192,192),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,64])[1].tobytes()
    (root/'frames'/(f+'.jpg')).write_bytes(buf)
    v.update(optical_sha256=sha(image),depth_sha256=sha(d),mask_sha256=sha(mask))
    items=[('evaluation',mask)]
    if not np.any(mask):
        slot=int(f[5:])//5
        shared=root/'empty'/f'{slot:04d}.png'
        target=root/'evaluation'/(f+'.png')
        if shared.is_file():os.link(shared,target)
        else:target.write_bytes(EMPTY_MASK)
        return jpeg
    for key,arr in items:
        if not cv2.imwrite(str(root/key/(f+'.png')),arr,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise IOError(key)
    return jpeg
def inspect(args):
    v,image,d=args
    return dict(v,detections=sense(v,image,d))
def choose_images(root,a,rid,pair,blobs,raw):
    entries=[];images=[]
    for v,image in zip(pair,raw):
        buf=jpg(image)
        if v['i']!=a.i or not v['frame'].startswith(f'U{a.i:02}-'):raise ValueError('cross-camera')
        (root/'frames'/(v['frame']+'.jpg')).write_bytes(buf)
        entries.append(dict(path='frames/'+v['frame']+'.jpg',sha256=sha(buf)))
        images.append(buf)
    choices=[(item['q'],j,item['box']) for j,f in enumerate(pair) for item in f['detections']]
    if choices:
        _,j,box=max(choices)
        chip=jpg(crop(raw[j],box));path='requests/'+rid+'-crop.jpg'
        (root/path).write_bytes(chip);images.append(chip)
        entries.append(dict(path=path,sha256=sha(chip),source=pair[j]['frame'],box=box))
    if not all(buf[:3]==b'\xff\xd8\xff' for buf in images):raise ValueError('Image channel')
    return entries,images
class Brain:
    def __init__(self,root,api,log):
        self.log=log
        self.root=root;self.api=api;self.busy={};self.stats=Counter()
    def schedule(self,a,pair,blobs,raw):
        if a.i in self.busy or a.t>a.cfg['duration']-5. or a.t<a.next_call:return
        a.ncall+=1
        rid=f'U{a.i:02}-Q{a.ncall:03}'
        entries,images=choose_images(self.root,a,rid,pair,blobs,raw)
        q=dict(rid=rid,t=a.t,i=a.i,prompt=a.question(),images=entries,options=a.active[:16],
               dispatch_wall_ns=time.time_ns())
        self.busy[a.i]=(q,asyncio.create_task(self.api.ask(a.i,q['prompt'],images,230)))
        self.stats['issued']+=1
        a.next_call=a.t+a.cfg['api_interval']
    async def collect(self,agents,t,closing=False):
        if closing and self.busy:
            await asyncio.wait([v[1] for v in self.busy.values()],timeout=8.)
        for i,(q,f) in list(self.busy.items()):
            if not f.done():
                if not closing:continue
                f.cancel()
                q['reply']=dict(ok=False,id='',model=self.api.model,status=0,text='',error='past_end')
            else:q['reply']=f.result()
            a=agents[i]
            data=a.parse(q['reply']['text'],q['options']) if q['reply']['ok'] else None
            valid=data is not None and not closing and not a.retired
            if valid:self.log.log('tools',a.accept(q['rid'],data,t))
            else:a.next_call=t+6.
            q.update(end=t if not closing else t+.01,retired=a.retired,parsed=data,applied=valid,collected_wall_ns=time.time_ns())
            save(self.root/'requests'/(q['rid']+'.json'),q)
            self.stats['applied' if valid else 'not_applied']+=1
            del self.busy[i]
def launch_delay(i):
    # Each 0.5 s window contains one searcher and three targets.
    slot=(i*4 if i<16 else (i-16)//3*4+1+(i-16)%3)
    return (slot//2)*.25
def update_status(log,agents,poses,new,events,notified,t):
    for e in new:
        j=e['i'];agents[j].retired=True
        log.retired.add(j)
        log.log('discoveries',e)
    for j,e in events.items():
        a=agents[e['first']]
        final=poses[j]['stopped_at'] is not None
        if j not in notified and (final or e['t']==t):
            # The acknowledgement is only about an already retired aircraft.
            info=dict(event=j,pos=poses[j]['pos'],found=e['t'],stopped=final)
            a.receive(dict(kind='found',data=info,i=a.i,targets=[a.i]))
            log.send(a,'found',info,f"Referee confirmed U{j:02} found, "+('hovering.' if final else 'braking.'))
            if final:notified.add(j)
def observe_all(agents,t,poses,obs):
    for j,a in enumerate(agents):
        if poses[j]['found_at'] is not None:
            a.t=t;a.pose=poses[j];a.retired=True;a.own=[];a.ask=[]
        else:a.observe(t,poses[j],obs[2*j:2*j+2])
async def fly(root,cfg):
    t0=time.perf_counter();w=World(cfg);log=Ledger(root)
    from orange import OrangePilot
    from continuity import ContinuityPilot
    from blue import BluePilot
    if cfg.get('blue3'):
        from blue3 import Blue3 as BluePilot
    if cfg.get('orange3'):
        from orange3 import Orange3 as ContinuityPilot
    agents=[(ContinuityPilot if i<16 and cfg['continuity'] else OrangePilot if i<16 and cfg['orange_v2'] else BluePilot if i>=16 and cfg['blue_v2'] else Pilot)(i,cfg,w.terrain) for i in range(64)]
    selected=[set() for _ in agents]
    for a in agents:
        a.next_call=launch_delay(a.i)
        a.broadcast=None
    judge=Discovery()
    final_notice=set()
    api=Provider();brain=Brain(root,api,log)
    assert api.model==cfg['model']
    render=ThreadPoolExecutor(1);process=ThreadPoolExecutor(6);files=ThreadPoolExecutor(8)
    loop=asyncio.get_running_loop()
    r=await loop.run_in_executor(render,Renderer,cfg['side'])
    print('ready',r.info,api.slots,flush=True)
    period=cfg['sensor_dt'];stride=round(period/cfg['dt']);duration=cfg['duration']
    steps=round(duration/period)
    try:
        for k in range(steps):
            t=round(k*period,5)
            poses=w.poses();views=w.views(poses)
            for h,v in enumerate(views):
                if v['cam']=='front':v['fov']=agents[v['i']].lens
                v.update(t=t,frame=f"U{v['i']:02}-{'D' if h%2 else 'F'}{k:04d}")
            # World-state renderer. The detector receives three arguments and no evaluator output.
            rgb,d,ids=await loop.run_in_executor(render,r.render,poses,views,t)
            archive=[loop.run_in_executor(files,store_frame,(root,*tup)) for tup in zip(views,rgb,d,ids)]
            obs=await asyncio.gather(*(loop.run_in_executor(process,inspect,tup) for tup in zip(views,rgb,d)))
            new=judge.sample(t,w.pos,ids)
            for e in new:w.retire(e['i'],t)
            if new:poses=w.poses()
            observe_all(agents,t,poses,obs)
            update_status(log,agents,poses,new,judge.events,final_notice,t)
            blobs=await asyncio.gather(*archive)
            for frame,v in zip(obs,views):
                frame.update(optical_sha256=v['optical_sha256'],depth_sha256=v['depth_sha256'],mask_sha256=v['mask_sha256'])
                log.log('frames',frame)
            await brain.collect(agents,t)
            cmds=[]
            for j,a in enumerate(agents):
                if a.retired:
                    action=stop_action(a);cmds.append(action);log.log('actions',action)
                    continue
                sl=slice(j*2,j*2+2)
                brain.schedule(a,obs[sl],blobs[sl],rgb[sl])
                action=execute(a);cmds.append(action)
                if action['source_seq']:selected[j].add(action['source_seq'])
                log.log('actions',action);log.transmit(a,action,k)
            for sub in range(stride):
                stamp=round(t+sub*cfg['dt'],5)
                log.log('tracks',dict(t=stamp,planes=poses if sub==0 else w.poses()))
                before=w.pos
                w.step(cmds)
                judge.step(before,w.pos)
                log.deliver(round(stamp+cfg['dt'],5),agents)
            if k%max(1,round(5/period))==0:
                distances=np.linalg.norm(w.pos[:16,None]-w.pos[None,16:],axis=2).min(axis=0)
                print(t,'wall',round(time.perf_counter()-t0,2),'seen',sum(bool(a.own) for a in agents),
                      'found',len(judge.events),'ongoing',len(judge.start),'closest',round(float(min((d for j,d in enumerate(distances,16) if j not in judge.events),default=0)),2),'min',round(w.min_sep,3),'safety',w.shield,w.avoid,
                      dict(brain.stats),flush=True)
            await asyncio.sleep(0)
        log.log('tracks',dict(t=duration,planes=w.poses()))
        # Preserve finite braking after a discovery in the final two seconds.
        if any(w.found[j] is not None and w.stopped[j] is None for j in range(16,64)):
            poses=w.poses()
            stop=[dict(vel=[0.,0.,0.],yaw=q['yaw'],aim=q['gaze']) for q in poses]
            with (root/'braking.jsonl').open('x',encoding='utf8') as fp:
                for k in range(40):
                    w.step(stop)
                    fp.write(pack(dict(t=round((w.tick)*.05,5),planes=w.poses()))+'\n')
                    if all(w.found[j] is None or w.stopped[j] is not None for j in range(16,64)):break
        assert all(w.found[i] is None or w.stopped[i] is not None for i in range(16,64))
        await brain.collect(agents,duration,True)
    finally:
        await loop.run_in_executor(render,r.close)
        files.shutdown();process.shutdown();render.shutdown()
        await api.close();log.close()
    save(root/'closed.json',dict(closed=True,steps=steps*stride,wall=time.perf_counter()-t0,engine=r.info,
        found=w.found,stopped=w.stopped,min_sep=w.min_sep,calls=dict(brain.stats),n_messages=log.seq,consulted=[len(a.used) for a in agents],used=[len(y) for y in selected],shield=w.shield,terrain_brakes=w.avoid,stop_guard=w.stop_guard,min_clearance=w.min_clear))
    print('flight closed',time.perf_counter()-t0,flush=True)
def setup(root,cfg):
    for mode in ['frames','optical','depth','evaluation','requests','source']:(root/mode).mkdir()
    (root/'empty').mkdir()
    for j in range(math.ceil(cfg['duration']/cfg['sensor_dt']/5)):
        (root/'empty'/f'{j:04d}.png').write_bytes(EMPTY_MASK)
    cfg['sources']={}
    for p in Path(__file__).parent.iterdir():
        if p.suffix in ('.py','.pyw','.mjs','.md','.html','.json'):
            shutil.copyfile(p,root/'source'/p.name)
            cfg['sources'][p.name]=sha((root/'source'/p.name).read_bytes())
    save(root/'config.json',cfg)
