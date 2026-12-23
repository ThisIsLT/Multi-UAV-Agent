"""Read-only audit of time, RGBD metadata, communication, motion and discovery."""
from bootstrap import BASE,OUT,LEGACY,HERE
import os,json,csv,sys,hashlib,time,math
from collections import Counter
from pathlib import Path
import cv2,numpy as np
import discover_check as dc

def read(p):return json.loads(p.read_bytes())
def result(p,v):p.write_text(json.dumps(v,indent=1,ensure_ascii=False,allow_nan=False),'utf8')
def digest(b):return hashlib.sha256(b).hexdigest()
def csvout(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as h:
        c=csv.DictWriter(h,fieldnames=rows[0].keys());c.writeheader();c.writerows(rows)
def rows(p):
    with p.open('rb') as h:
        for line in h:yield json.loads(line)
def optics(f,p,yaw,gaze,n,side):
    sensor=p[:n*5:5]
    axes=dc.camera_geometry(sensor,yaw[:n*5:5],gaze[:n*5:5])
    records=rows(f/'frames.jsonl')
    samples=[[[] for _ in range(48)] for k in range(n)]
    visible=np.zeros((n,48),int);localized=np.zeros((n,48),bool)
    stats=Counter();empty=digest(np.zeros((side,side),'u1'))
    with (f/'camera.bin').open('rb') as stream:
        def block(ref):
            offset,length=ref
            assert stream.tell()==offset and length>0
            raw=stream.read(length);assert len(raw)==length
            return raw
        for k,pose in enumerate(sensor):
            dist=np.linalg.norm(pose[:16,None]-pose[None,16:],axis=-1)
            for i in range(64):
                for lens in range(2):
                    v=next(records);dc.same_frame(v,k,i,lens)
                    stats['frames']+=1;stats['candidates']+=len(v['detections'])
                    frame_axes=axes[k,i,lens]
                    assert np.max(np.abs(frame_axes-np.asarray([v[key] for key in ['pos','dir','right','up']])))<1.e-7
                    assert len(v['optical_sha256'])==len(v['depth_sha256'])==len(v['mask_sha256'])==64
                    if i<16:
                        stats['masks']+=1
                        if 'mask' not in v:assert v['mask_sha256']==empty
                        else:
                            stats['written_masks']+=1
                            mask=cv2.imdecode(np.frombuffer(block(v['mask']),np.uint8),-1)
                            assert mask.shape==(side,side) and mask.dtype==np.uint8 and digest(mask)==v['mask_sha256']
                            assert mask.max()<=64 and not np.any(mask==i+1)
                            hits=np.bincount(mask.ravel(),minlength=65)[17:]
                            visible[k]=np.maximum(visible[k],hits)
                            for item in v['detections']:
                                u,j=int(item['u']),int(item['v'])
                                target=int(mask[j,u])
                                if not target:
                                    values=np.unique(mask[max(0,j-1):j+2,max(0,u-1):u+2]);values=values[values>0]
                                    target=int(values[0]) if len(values)==1 else 0
                                if target>16 and np.linalg.norm(np.asarray(item['xyz'])-pose[target-1])<=1.00000001:
                                    localized[k,target-17]=True
                            for col in np.flatnonzero((dist[i]<=5.0000000001)&(hits>0)):
                                x=int(col)
                                yy,xx=divmod(int((mask==x+17).argmax()),side)
                                origin,forward,right,up=frame_axes
                                ray=forward+(right*(xx+.5-side*.5)+up*(side*.5-.5-yy))*math.tan(math.radians(.5*v['fov']))/(side*.5)
                                offset=pose[x+16]-origin
                                proj=offset@ray/(ray@ray)
                                assert proj>0 and np.linalg.norm(offset-proj*ray)<.61
                                samples[k][x].append(dict(i=i,cam=v['cam'],frame=v['frame'],
                                    pixels=int(hits[x]),pixel=[xx,yy],distance=float(dist[i,x])))
                    if 'jpeg' in v:
                        b=block(v['jpeg'])
                        assert b.startswith(b'\xff\xd8') and b.endswith(b'\xff\xd9')
                        stats['jpegs']+=1
        assert not stream.read(1) and next(records,None) is None
    return samples,visible,localized,stats
def timings(f,c,n):
    data=list(rows(f/'timing.jsonl'));assert len(data)==n
    dt=np.array([x['physics_at'] for x in data]).ravel()
    assert np.all(np.diff(dt)>0) and dt[-1]<=c['wall_s'] and c['physics_steps']==len(dt)
    lag=np.array([x['finished']-x['t']-.25 for x in data])
    assert sum(lag>0)==c['missed']
    assert all(x['k']==k and x['t']==k*.25 and x['ready']<=x['finished'] and
        x['elapsed']<=x['ready'] and len(x['physics_at'])==5 for k,x in enumerate(data))
    return dict(deadline_hits=n-c['missed'],deadline_total=n,deadline_pct=round((1.-c['missed']/n)*100,3),
        missed=c['missed'],max_late_ms=max(0,float(lag.max()*1000)),
        command_latency_p95_ms=float(np.percentile([1000*(v['ready']-v['elapsed']) for v in data],95)),
        measured_intervals_p95_ms=float(np.percentile(np.diff(dt)*1000,95)),
        frames_per_second=n/c['wall_s'],steps_per_second=len(dt)/c['wall_s'],rtf=n*.25/c['wall_s'])
def comms(f,c,n):
    from provider import checked, prompt_contract
    from roles import parse
    arrivals={};refs=Counter();wire={}
    for s in rows(f/'wire.jsonl'):
        i=s['i'];assert s['seq']==len(wire)+1
        assert abs(s['at']-s['issued']-.1)<1e-8 and s['issued']==s['t']+.25
        assert all(i!=j and (i>=16)==(j>=16) for j in s['targets'])
        wire[s['seq']]=(i,s['kind'],s['at'],sum(1<<j for j in s['targets']))
    for d in rows(f/'delivery.jsonl'):
        i,kind,at,mask=wire[d['seq']]
        assert d['seq'] not in arrivals and d['i']==i and at==d['t']<=d['consumed_at']
        actual=sum(1<<j for j in d['targets'])
        assert (actual&mask)==actual
        arrivals[d['seq']]=(d['consumed_at'],actual)
    assert len(wire)==sum(c['sent'].values())==len(arrivals)+c['pending']
    def check(seq,kinds):
        i,k,at,mask=wire[seq];time,used=arrivals[seq]
        assert k in kinds and time<=a['t'] and used&(1<<a['i'])
        refs[k]+=1
    active=0;issues=Counter();applied=Counter()
    for k,a in enumerate(rows(f/'actions.jsonl')):
        assert a['t']==(k//64)*.25 and a['i']==k%64
        assert a['effective']==a['t']+.25
        if a['skill']=='stop':assert c['found'][a['i']]<=a['effective']
        else:assert c['found'][a['i']] is None or c['found'][a['i']]>a['effective']
        bp=a.get('blue_path') or {};relay=a.get('relay') or {}
        for seq in bp.get('threat_refs',[]):check(seq,['alert'])
        for seq in bp.get('peer_states',[])+relay.get('state_refs',[])+relay.get('ack',[]):check(seq,['state'])
        if a.get('source_seq'):check(a['source_seq'],['alert','report'])
        if a['skill']!='stop' and a['i']>=16:assert bp['version']==(5 if c['spacing'] else 4)
        active+=1
    assert active==64*n
    cfg=read(f/'config.json');models=set()
    actions=list(rows(f/'tools.jsonl'))
    tools={r['rid']:r for r in actions}
    assert len(tools)==len(actions)
    ids=set();image_count=0
    for path in (f/'requests').glob('*.json'):
        q=read(path);j=q['i'];issues[j]+=1
        assert q['rid']==path.stem and len(q['images']) in (2,3)
        assert q['prompt'].startswith(f"Closed Tokyo simulation. You are U{j:02}.")
        if q['reply'].get('ok'):
            reply=q['reply']
            assert checked(reply['text'],True)
            assert reply['system']==prompt_contract(q['prompt'])
            assert q['parsed']==parse(int(j>=16),reply['text'],q['options'])
        for k,v in enumerate(q['images']):
            p=f/v['path']
            assert p.resolve().is_relative_to(f.resolve()) and p.parent.name in ('frames','requests')
            if k<2:
                assert v['path']==f"frames/U{j:02}-{'D' if k else 'F'}{round(q['t']*4):04}.jpg"
            else:
                assert v['path']=='requests/'+q['rid']+'-crop.jpg'
                assert v['source'] in [Path(x['path']).stem for x in q['images'][:2]]
            assert digest(p.read_bytes())==v['sha256']
            image_count+=1
        if q['applied']:
            r=q['reply']
            assert r['ok'] and r['status']==200 and r['id'] and r['id'] not in ids and r['model']==cfg['model']
            assert q['outcome']=='adopted' and q['parsed'] and q['rid'] in tools
            assert tools[q['rid']]['i']==j and tools[q['rid']]['t']==q['end'] and not q['retired']
            tool=tools[q['rid']]
            assert all(tool[key]==q['parsed'][key] for key in ('skill','tool','reason'))
            assert tool['args']=={key:q['parsed'][key] for key in ('focus','priority','turn','radio')}
            assert max(q['age_wall_s'],q['age_sim_s'])+.25<=cfg['model_ttl']
            assert abs(q['end']-q['t']-q['age_sim_s'])<1.e-7
            ids.add(r['id']);models.add(r['model']);applied[j]+=1
        else:assert q['rid'] not in tools
    assert sum(issues.values())==c['calls'].get('issued',0)
    assert len(tools)==sum(applied.values())==c['calls'].get('adopted',0)
    return dict(packets=len(wire),delivered=len(arrivals),references=refs,actions=active,
            requested=len(issues),adopted=len(applied),models=sorted(models),image_count=image_count,
            missing_requests=[i for i in range(64) if i not in issues],missing_adoptions=[i for i in range(64) if i not in applied])
def audit(f,write=True):
    cfg=read(f/'config.json');closed=c=read(f/'closed.json')
    from settings6 import MAP
    assert digest(MAP.read_bytes())==cfg['terrain_sha256'], 'Air terrain differs from this run'
    assert c['closed'] and (f/'exit').read_text()=='0'
    n=c['exposures'];steps=n*5;side=c['side']
    assert c['frames']==128*n and not cfg['agent_instances'] and c['duration']==n*.25
    assert cfg['counts']==[16,48] and cfg['sensor_dt']==.25 and cfg['dt']==.05
    assert cfg['near']==5 and cfg['hold']==5 and cfg['speed']==[4.,4.] and cfg['wingmen']==0
    for k,v in read(f/'sources.json').items():
        path=(f/'source'/k).resolve()
        assert path.is_relative_to((f/'source').resolve()) and digest(path.read_bytes())==v
    p,v,yaw,gim,gaze,flags=dc.trajectories(f,steps)
    deployment=dc.check_deployment(p[0])
    dynamics=dc.dynamics(p,v,yaw,gim,gaze,dict(min_sep=c['min_separation'],min_clearance=c['min_clearance']))
    timing=timings(f,c,n)
    print('motion and timing ok',timing,flush=True)
    samples,visible,located,frames=optics(f,p,yaw,gaze,n,side)
    assert frames['jpegs']==c['blobs'] and frames['written_masks']==c['evaluation_masks']
    events={};targets=[]
    for j in range(48):
        i=j+16
        entry,hits,best,breaks=dc.first_hit(p,samples,j)
        eff=None if entry is None else entry['t']+.25
        if entry is not None:events[i]=dict(entry,exposure=entry['t'],t=eff)
        assert c['found'][i]==eff
        last=round(eff*4) if entry else n
        seen=visible[:last,j]>0;loc=located[:last,j]
        distances=dc.vecnorm(p[:last*5,:16]-p[:last*5,i,None]).min(axis=1)
        targets.append(dict(i=i,visible=bool(seen.any()),located=bool(loc.any()),closest_m=float(distances.min()),
                 in_range_visible_frames=hits,longest_s=max(0.,(best-1)*.25),range_breaks=breaks,
                 qualified=None if entry is None else entry['t'],retired=eff,stopped=c['stopped'][i]))
    assert len(events)==c['count']
    live=list(rows(f/'discoveries.jsonl'))
    assert {e['i'] for e in live}==set(events) and len(live)==len(events)
    for e in live:
        q=events[e['i']]
        assert q['start']==e['start'] and q['exposure']==e['t'] and q['t']==e['effective'] and q['observers']==e['observers']
    status=dc.status(p,v,yaw,flags,steps,c,events)
    print('discovery ok',len(events),flush=True)
    calls=comms(f,c,n)
    summary=dict(visible=sum(x['visible'] for x in targets),located=sum(x['located'] for x in targets),
           close=sum(x['closest_m']<=5. for x in targets),qualifying=sum(x['in_range_visible_frames']>0 for x in targets),found=len(events))
    if write:
        result(f/'audit.json',dict(ok=True,deployment=deployment,dynamics=dynamics,timing=timing,frames=frames,
              model_and_radio=calls,status=status,score=summary,discoveries=events))
        csvout(f/'targets.csv',targets)
    print('passed',summary,calls['requested'],calls['adopted'],flush=True)
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('--wait',action='store_true')
    options=parser.parse_args()
    f=(OUT/options.name).resolve()
    if f.parent!=OUT:parser.error('Expected a run under FLEET_RUNS')
    if options.wait:
        while not (f/'exit').exists():time.sleep(2.)
    audit(f,write=False)
