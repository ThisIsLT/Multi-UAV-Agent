"""Audit stored exposures and decision receipts without loading the simulator or API."""
import argparse,hashlib,json,math
from pathlib import Path
from collections import Counter,defaultdict
import cv2,numpy as np

def require(ok,where):
    if not ok:raise ValueError('Archive mismatch: '+str(where))
def read(path):
    with path.open('r',encoding='utf8') as stream:
        for line in stream:yield json.loads(line)
def digest(data):
    return hashlib.sha256(data).hexdigest()
def size(jpeg):
    require(jpeg[:2]==b'\xff\xd8' and jpeg[-2:]==b'\xff\xd9','JPEG boundaries')
    j=2
    while j<len(jpeg)-9:
        require(jpeg[j]==255,'JPEG marker')
        if jpeg[j+1] in (192,193,194):
            return int.from_bytes(jpeg[j+5:j+7],'big'),int.from_bytes(jpeg[j+7:j+9],'big')
        j+=2+int.from_bytes(jpeg[j+2:j+4],'big')
    raise ValueError('No image size')
def covered(first,last):
    # Independent interval union for a linear relative path over one physics tick.
    ends=[]
    for p,q in zip(first,last):
        d=q-p
        a,b,c=d@d,2*p@d,p@p-25.0
        if a<1.e-16:
            if c<=1.e-9:return True
            continue
        disc=b*b-4*a*c
        if disc<0:continue
        h=math.sqrt(disc)
        ends.append(((-b-h)/(2*a),(-b+h)/(2*a)))
    tip=0.
    for start,end in sorted(ends):
        if start>tip+1.e-8:return False
        tip=max(end,tip)
        if tip>=1.-1.e-8:return True
    return False
def metrics(path,through=None):
    cfg=json.loads((path/'config.json').read_bytes())
    require(cfg['counts']==[8,24] and cfg['sensor_dt']==.2 and cfg['dt']==.05,'configuration')
    full=through is None
    steps=cfg['duration']*5 if full else int(through*5)
    require(0<steps<=cfg['duration']*5,'audit horizon')
    clock=read(path/'timing.jsonl');frames=read(path/'frames.jsonl');actions=read(path/'actions.jsonl')
    tracks=read(path/'tracks.jsonl')
    counts=Counter();last={};changed=Counter();decisions=set()
    seen_masks=0;observations=0;nearby=0
    hold={};events={};longest=0
    first_movement=None;old=None
    scan=defaultdict(int);limits=Counter()
    distance=1.e9;lowest=1.e9;closest=None
    def maximum(k,x):limits[k]=max(limits[k],float(np.max(x)))
    def pose(index):
        nonlocal old,distance,first_movement
        record=next(tracks)
        require(record['t']==index/20,'track time')
        planes=record['planes']
        require([p['i'] for p in planes]==list(range(32)),'track order')
        xyz,v,angles,gimbals=[np.asarray([p[f] for p in planes]) for f in ('pos','vel','yaw','gimbal')]
        require(np.all(xyz>=[0.,10.,50.]) and np.all(xyz<=[1000.,90.,1050.]),'flight boundary')
        maximum('speed_m_s',np.linalg.norm(v,axis=1))
        maximum('gimbal_angle_deg',np.degrees(np.arccos(np.clip(np.stack((-gimbals[:,0,2],-gimbals[:,1,1])),-1,1))))
        if index==0:
            require(np.all(xyz[:8,0]<=50.) and np.all(xyz[:8,2]<=100.),'launch square')
            require(len({tuple(p) for p in xyz})==32,'launch separation')
        else:
            before,prev_vel,prev_yaw,prev_gim=old
            if index==1:
                first_movement=int(np.count_nonzero(np.linalg.norm(v,axis=1)>0))
            maximum('accel_m_s2',20*np.linalg.norm(v-prev_vel,axis=1))
            maximum('yaw_rate_deg_s',20*np.abs((angles-prev_yaw+180)%360-180))
            maximum('gimbal_rate_deg_s',20*np.degrees(np.arccos(np.clip((gimbals*prev_gim).sum(-1),-1,1))))
            require(np.allclose(xyz,before+.05*v,rtol=0,atol=1.e-8),'physics integration')
            i,j=np.triu_indices(32,1)
            d=before[i]-before[j];shift=xyz[i]-xyz[j]-d
            s=np.clip(-(d*shift).sum(1)/np.maximum((shift*shift).sum(1),1.e-15),0,1)
            distance=min(distance,float(np.linalg.norm(d+s[:,None]*shift,axis=1).min()))
            for b in tuple(hold):
                if not covered(before[:8]-before[b],xyz[:8]-xyz[b]):del hold[b]
        old=(xyz,v,angles,gimbals)
        return planes,xyz
    with (path/'camera.bin').open('rb') as stream:
        for k in range(steps):
            t=k/5;stamp=next(clock)
            require(stamp['t']==t and stamp['k']==k,'clock')
            planes,xyz=pose(4*k)
            ranges=np.linalg.norm(xyz[:8,None]-xyz[None,8:],axis=-1)
            available=[j for j in range(24) if j+8 not in events]
            if available:
                col=min(available,key=lambda j:ranges[:,j].min())
                if ranges[:,col].min()<lowest:
                    lowest=float(ranges[:,col].min())
                    closest=dict(t=t,observer=int(ranges[:,col].argmin()),subject=col+8,m=lowest)
            if np.any(ranges<=5.):nearby+=1
            witness=defaultdict(list)
            for n in range(64):
                entry=next(frames)
                i,lens=divmod(n,2)
                key=f"U{i:02}-{'D' if lens else 'F'}{k:05}"
                require((entry['t'],entry['i'],entry['cam'],entry['frame'])==(t,i,('front','down')[lens],key),key)
                require(np.allclose(entry['dir'],planes[i]['gaze'][lens]),'exposure direction '+key)
                require(abs(np.linalg.norm(xyz[i]-entry['pos']))<.2,'camera mount '+key)
                offset,length=entry['jpeg']
                require(stream.tell()==offset,'index '+key)
                data=stream.read(length)
                require(size(data)==(1280,1280) and digest(data)==entry['jpeg_sha256'],'frame hash '+key)
                counts[n]+=1
                if n in last and last[n]!=entry['optical_sha256']:changed[n]+=1
                last[n]=entry['optical_sha256']
                if entry['detections']:
                    observations+=len(entry['detections'])
                    scan[i]+=1
                if 'mask' in entry:
                    require(i<8 and stream.tell()==entry['mask'][0],'mask index')
                    data=stream.read(entry['mask'][1]);seen_masks+=1
                    if ranges[i].min()<=5.+1.e-10:
                        mask=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_GRAYSCALE)
                        require(digest(mask)==entry['mask_sha256'],'mask digest '+key)
                        for j in np.flatnonzero(ranges[i]<=5.+1.e-10):
                            b=int(j)+8
                            pixels=int(np.count_nonzero(mask==b+1))
                            if pixels and b not in events:witness[b].append([i,lens,pixels])
            require(stream.tell()==stamp['bytes'],'committed byte count')
            require({str(j):v for j,v in witness.items()}==stamp['witness'],'visible pixels')
            for j in range(8,32):
                if j not in witness:hold.pop(j,None);continue
                since=hold.setdefault(j,k)
                longest=max(longest,k-since)
                if k-since>=25:
                    events[j]=dict(i=j,start=since/5,t=t,first=witness[j][0][0],observers=witness[j],effective=t)
                    del hold[j]
            for i in range(32):
                action=next(actions)
                require(action['i']==i and action['t']==t,'action order')
                if action['rid']:decisions.add(action['rid'])
            for j in (1,2,3):pose(4*k+j)
            if k%100==0:print('verified',k,'of',steps,flush=True)
        if full:
            pose(4*steps)
            require(not stream.read(1),'trailing camera bytes')
            for rows in (clock,actions,frames,tracks):require(next(rows,None) is None,'trailing records')
        committed=stream.tell()
    require(distance>=2-1.e-8,'pair separation')
    for name,bound in zip(('speed_m_s','accel_m_s2','yaw_rate_deg_s','gimbal_rate_deg_s','gimbal_angle_deg'),(4,2,90,15,30)):
        require(limits[name]<=bound+1.e-6,name)
    confirmed={q['i']:q for q in read(path/'discoveries.jsonl') if q['t']<steps/5}
    require(events==confirmed,'independently scored discoveries')
    tools={q['rid']:q for q in read(path/'tools.jsonl') if q['t']<steps/5}
    messages=Counter();delivered=0
    wire=read(path/'wire.jsonl')
    for receipt in read(path/'delivery.jsonl'):
        if receipt['t']>=steps/5:break
        msg=next(wire)
        require(msg['seq']==receipt['seq'] and msg['targets']==receipt['targets'] and msg['at']<=receipt['t'],'delivery')
        require(all((i<8)==(msg['i']<8) and msg['i']!=i for i in msg['targets']),'radio team')
        messages[msg['kind']]+=1;delivered+=len(msg['targets'])
    bills=[];latency=[];receipts=Counter();models=Counter();adopted=Counter();used=Counter()
    intervals=[];calls=defaultdict(list);image_tokens=[]
    for file in sorted((path/'requests').glob('*.json')):
        q=json.loads(file.read_bytes())
        if not full and q['end']>=steps/5:continue
        i=q['i'];rid=q['rid'];reply=q['reply']
        calls[i].append(q['t']);models[reply['model']]+=1
        require(len(q['images']) in (2,3) and q['frames']==[f"U{i:02}-{lens}{round(5*q['t']):05}" for lens in 'FD'],'request camera')
        for image in q['images']:
            loc=(path/image['path']).resolve()
            require(loc.is_relative_to(path.resolve()) and digest(loc.read_bytes())==image['sha256'],'request image')
        receipts[q['outcome']]+=1
        if q['applied']:
            require(reply['status']==200 and reply.get('id') and reply['ok'] and rid in tools and tools[rid]['i']==i,'tool receipt')
            adopted[i]+=1
            if rid in decisions:used[i]+=1
        latency.append(reply['latency'])
        u=reply['usage']
        if u:
            bills.append(u)
            if 'prompt_tokens_details' in u:image_tokens.append(u['prompt_tokens_details']['image_tokens'])
    for arr in calls.values():intervals.extend(np.diff(arr))
    if full and cfg['api_enabled']:require(len(used)==32,'missing model control')
    def stats(x):
        return dict(count=len(x),mean=float(np.mean(x)),p95=float(np.percentile(x,95))) if len(x) else None
    return dict(complete=full,duration_s=steps/5,frames=sum(counts.values()),per_camera=min(counts.values()),
        camera_bytes=committed,min_optical_changes=min(changed[n] for n in counts),masks=seen_masks,
        detections=observations,active_first_tick=first_movement,min_separation_m=distance,physical_maxima=dict(limits),
        nearest=closest,range_ticks=nearby,longest_before_confirmation_s=longest/5,discoveries=events,
        delivered_messages=dict(messages),recipient_deliveries=delivered,receipts=dict(receipts),models=dict(models),
        adopted_pilots=len(adopted),pilots_with_actions=len(used),linked_decisions=sum(used.values()),
        latency_s=stats(latency),interval_sim_s=stats(intervals),image_tokens=stats(image_tokens),
        prompt_tokens=stats([u['prompt_tokens'] for u in bills]),completion_tokens=stats([u['completion_tokens'] for u in bills]))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run',type=Path)
    p.add_argument('--through',type=float,help='Check a completed prefix, excluding this time in seconds.')
    p.add_argument('--save',type=Path)
    args=p.parse_args()
    report=json.dumps(metrics(args.run,args.through),indent=2)
    if args.save:args.save.write_text(report+'\n',encoding='utf8')
    print(report)
