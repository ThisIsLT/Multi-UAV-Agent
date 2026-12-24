"""Run the 32-aircraft demonstration with independent vision and Qwen planning."""
import argparse,asyncio,threading,time,shutil,hashlib,json
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from fleet32 import (A,B,N,Path,np,configuration,World32,aircraft,mission,referee,sense,navigation,settings6)
from provider import Provider,model_name,credentials_present
from airtiles import CACHE
from rt_render import Atlas
import cv2

def digest(data):
    return hashlib.sha256(data).hexdigest()
def pixels(view,bgr,depth,labels):
    detections=sense(view,bgr,depth)
    ok,img=cv2.imencode('.jpg',bgr,[cv2.IMWRITE_JPEG_QUALITY,94])
    if not ok:raise RuntimeError('Image encoding failed')
    record=dict(view,detections=detections,jpeg_sha256=digest(img),optical_sha256=digest(bgr),
                depth_sha256=digest(depth),mask_sha256=digest(labels))
    mask=None
    if view['i']<A and cv2.countNonZero(labels):
        mask=cv2.imencode('.png',labels,[cv2.IMWRITE_PNG_COMPRESSION,1])[1].tobytes()
    return record,img.tobytes(),mask

class Planner:
    """One visual request per pilot. Revalidate track keys on receipt before adoption."""
    def __init__(self,root,crew,cfg,log):
        self.crew=crew;self.cfg=cfg;self.root=root;self.log=log
        self.next_tick=[(i*4 if i<A else (i-A)//3*4+1+(i-A)%3) for i in range(N)]
        self.slots={};self.receipts=[];self.adopted=Counter()
        self.enabled=cfg['api_enabled']
        if self.enabled:
            self.loop=asyncio.new_event_loop()
            self.thread=threading.Thread(target=self.loop.run_forever,daemon=True)
            self.thread.start()
            async def init():return Provider()
            self.api=self.submit(init()).result()
    def submit(self,op):
        return asyncio.run_coroutine_threadsafe(op,self.loop)
    def issue(self,k,a,frames,rgb):
        i=a.i
        if not self.enabled or i in self.slots or k<self.next_tick[i] or k>5*self.cfg['duration']-10:return
        a.ncall+=1
        rid=f'U{i:02}-Q{a.ncall:03}'
        sl=slice(2*i,2*i+2)
        entries,images=mission.choose_images(self.root,a,rid,frames[sl],None,rgb[sl])
        prompt=a.question()+' Use exactly the six fields skill,tool,turn,radio,focus,reason and copy reason verbatim from the system list. Do not add punctuation.'
        request=dict(rid=rid,i=i,t=k/5,options=a.active[:16],images=entries,prompt=prompt,
                     frames=[v['frame'] for v in frames[sl]],dispatch_wall_ns=time.time_ns())
        self.slots[i]=(request,self.submit(self.api.ask(i,prompt,images,230)))
        self.next_tick[i]=k+int(5*self.cfg['api_interval'])
    def collect(self,k,closing=False):
        for i,(q,f) in list(self.slots.items()):
            if not f.done() and not closing:continue
            reply=f.result(timeout=35);a=self.crew[i]
            plan=a.parse(reply['text'],q['options']) if reply['ok'] else None
            age=k/5-q['t']
            if not reply['ok']:state=reply['error']
            elif not plan:state='invalid_plan'
            elif closing:state='past_end'
            elif a.retired:state='retired'
            elif age>self.cfg['model_ttl']:state='expired'
            elif any(key not in a.active for key in plan.get('priority',[])):state='track_expired'
            else:
                state='adopted'
                self.log.log('tools',a.accept(q['rid'],plan,k/5))
                self.adopted[i]+=1
            if state!='adopted' and not self.adopted[i]:self.next_tick[i]=min(k+11,self.next_tick[i])
            q.update(reply=reply,parsed=plan,applied=state=='adopted',outcome=state,end=k/5,
                     age_sim_s=round(age,4),collected_wall_ns=time.time_ns())
            mission.save(self.root/'requests'/(q['rid']+'.json'),q)
            self.receipts.append(q)
            del self.slots[i]
    def close(self,k):
        if not self.enabled:return
        self.collect(k,True)
        self.submit(self.api.close()).result()
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join();self.loop.close()
    def summary(self):
        pilots=[]
        for i in range(N):
            qs=[q for q in self.receipts if q['i']==i]
            counts=[q['reply']['usage'] for q in qs if q['reply'].get('usage')]
            images=[u['prompt_tokens_details']['image_tokens'] for u in counts if 'prompt_tokens_details' in u]
            avg=lambda x:round(float(np.mean(x)),4) if len(x) else None
            pilots.append(dict(i=i,issued=len(qs),outcomes=dict(Counter(q['outcome'] for q in qs)),
                applied=self.adopted[i],latency_s=avg([q['reply']['latency'] for q in qs]),
                interval_sim_s=avg(np.diff([q['t'] for q in qs])),billed=len(counts),
                prompt_tokens=avg([u['prompt_tokens'] for u in counts]),
                completion_tokens=avg([u['completion_tokens'] for u in counts]),image_tokens=avg(images)))
        return pilots

def capture(r,pool,planes,views,t):
    # Submit eight distinct camera rays per tile pass. CPU detection and encoding
    # can overlap remaining draws, but control waits for the entire exposure.
    rows=[];images=[]
    for start in range(0,len(views),8):
        block=views[start:start+8]
        rgb,d,labels=r.render(planes,block,t)
        images.extend(rgb)
        rows.extend((pool.submit(pixels,v,b,z,y),y) for v,b,z,y in zip(block,rgb,d,labels))
    results=[f.result() for f,y in rows]
    return results,images,[y for f,y in rows]

def fly(args):
    if args.duration<=0:raise ValueError('Use a positive whole number of seconds')
    if args.qwen and not credentials_present():raise ValueError('Set QWEN_API_KEY or DASHSCOPE_API_KEY before enabling Qwen')
    if not (CACHE/'display.json').is_file():raise ValueError('Prepare a separate --presentation mesh for this demonstration. See sim/README.md.')
    root=Path(args.out).resolve()
    cfg=configuration(args.seed,args.duration,args.qwen)
    cfg.update(model=model_name() if args.qwen else None,terrain_sha256=digest(settings6.MAP.read_bytes()))
    root.mkdir(parents=True,exist_ok=False)
    for k in ('frames','requests'):(root/k).mkdir()
    mission.save(root/'config.json',cfg)
    display=json.loads((CACHE/'display.json').read_bytes())
    mission.save(root/'scene.json',dict(mesh='presentation',terrain='original survey',excluded=len(display['omitted']),
        geometry_sha256=digest((CACHE/'geometry.json').read_bytes()),display_sha256=digest((CACHE/'display.json').read_bytes())))
    t0=time.perf_counter()
    w=World32(cfg)
    crew=aircraft(w)
    r=Atlas(cfg['side'],4,2)
    mission.save(root/'renderer.json',r.info)
    print('ready',r.info,'Qwen',args.qwen,'init',round(time.perf_counter()-t0,2))
    log=mission.Ledger(root)
    planner=Planner(root,crew,cfg,log)
    judge=referee.Discovery();notified=set()
    bytecount=0;detections=0;exposures=0
    poses=w.poses()
    mission.save(root/'initial.json',poses)
    try:
        with (root/'camera.bin').open('xb',buffering=1<<20) as stream,(root/'timing.jsonl').open('x',encoding='utf8',buffering=1) as timing,ThreadPoolExecutor(12) as pool:
            for k in range(args.duration*5):
                t=k/5
                if (root/"STOP").exists():break
                if k%5==0 and (bytecount>38_000_000_000 or shutil.disk_usage(root).free<4_000_000_000):
                    print('storage guard',t);break
                tic=time.perf_counter()
                log.deliver(t,crew)
                views=w.exposures(poses,crew,k)
                rows,rgb,labels=capture(r,pool,poses,views,t)
                sensor=time.perf_counter()-tic
                frames=[]
                for v,jpg,mask in rows:
                    v['jpeg']=[stream.tell(),len(jpg)]
                    stream.write(jpg)
                    if mask:
                        v['mask']=[stream.tell(),len(mask)]
                        stream.write(mask)
                    frames.append(v)
                stream.flush()
                bytecount=stream.tell()
                for v in frames:log.log('frames',v)
                new=judge.sample(t,w.pos,labels)
                for event in new:
                    w.retire(event['i'],t)
                    event['effective']=t
                if new:poses=w.poses()
                log.log('tracks',dict(t=t,planes=poses))
                observations=[dict(frame=v['frame'],i=v['i'],detections=v['detections']) for v in frames]
                mission.observe_all(crew,t,poses,observations)
                mission.update_status(log,crew,poses,new,judge.events,notified,t)
                planner.collect(k)
                commands=[]
                for a in crew:
                    if a.retired:cmd=referee.stop_action(a)
                    else:
                        planner.issue(k,a,observations,rgb)
                        cmd=navigation.execute(a)
                        log.transmit(a,cmd,k)
                    cmd.update(effective=t)
                    log.log('actions',cmd);commands.append(cmd)
                nearest=np.linalg.norm(w.pos[:A,None]-w.pos[None,A:],axis=2)
                candidates=[(float(nearest[:,b].min()),int(nearest[:,b].argmin()),b+A) for b in range(B) if b+A not in judge.events]
                closest=min(candidates,default=(None,None,None))
                for tick in (1,2,3,4):
                    prev=w.pos;w.step(commands);judge.step(prev,w.pos)
                    poses=w.poses()
                    if tick<4:log.log('tracks',dict(t=(4*k+tick)/20,planes=poses))
                num=sum(len(v['detections']) for v in frames)
                detections+=num;exposures+=1
                elapsed=time.perf_counter()-t0
                timing.write(mission.pack(dict(k=k,t=t,sensor_s=sensor,tick_s=time.perf_counter()-tic,elapsed_s=elapsed,
                    bytes=bytecount,detections=num,nearest=closest,witness=judge.witness,found=len(judge.events)))+'\n')
                if k%5==0 or new:
                    print(f't={t:.1f} elapsed={elapsed:.1f} sensor={sensor:.3f} GB={bytecount/1e9:.3f}',
                          'tracks',num,detections,'minimum',round(closest[0] or 0,2),closest[1:],
                          'found',len(judge.events),'Qwen',len(planner.receipts),sum(planner.adopted.values()),len(planner.adopted))
                if len(judge.events)==B and all(x is not None for x in w.stopped[A:]):break
            log.log('tracks',dict(t=exposures/5,planes=poses))
    finally:
        r.close();planner.close(exposures);log.close()
    summary=dict(elapsed_s=time.perf_counter()-t0,duration_s=exposures/5,camera_frames=64*exposures,
                 min_clearance_m=w.min_clear,min_separation_m=w.min_sep,bytes=bytecount,detections=detections,
                 discoveries=judge.events,pilots=planner.summary())
    mission.save(root/'summary.json',summary)
    print('Complete',exposures,bytecount,'all used Qwen',len(planner.adopted)==N)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--duration',type=int,default=150,help='Simulated seconds at 5 Hz per camera (default 150)')
    p.add_argument('--seed',type=int,default=126254,help='Start layout seed (default 126254)')
    p.add_argument('--out',required=True,help='Fresh directory for images, trajectories and receipts')
    p.add_argument('--qwen',action='store_true',help='Enable paid visual decisions on all 32 aircraft')
    fly(p.parse_args())
