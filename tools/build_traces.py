"""Export field-selected simulator logs to static, file:// compatible replay chunks."""
import argparse
import json
import csv
import re
from collections import defaultdict
from pathlib import Path
import cv2
import numpy as np
from build_media import GROUPS, load_rows, prepare_output, save as save_image

def read(path):
    return json.loads(path.read_bytes())

def keep(obj, names):
    return {k:obj[k] for k in names.split() if k in obj}

def numbers(v,d=2):
    return [round(x,d) for x in v]

def normalized(o):
    if isinstance(o,dict):
        return {k:normalized(v) for k,v in o.items()}
    if isinstance(o,list):
        return [normalized(v) for v in o]
    if isinstance(o,float):
        return round(o,5)
    return o

def save(file, obj, prefix=''):
    s=json.dumps(normalized(obj),ensure_ascii=False,allow_nan=False,indent=None if prefix else 2,separators=(',',':') if prefix else None)
    m=re.search(r'[^\x00-\x7f]|[a-zA-Z]:\\\\|sk-[a-zA-Z0-9]{16,}',s)
    if m:
        raise ValueError(f'Invalid public field in {file.name} at offset {m.start()}')
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(prefix+s+(')\n' if prefix else '\n'),encoding='utf8')

def chunk(name, index, frames):
    save(out/'data'/name/f'trace-{index}.js',[name,index,frames],'window.receiveFrames(')

def area():
    h=np.load(root.parent/'flight16x48/tokyo1700.npz')
    assert h['x0']==-100 and h['z0']==-50 and h['scale']==2
    for name, x,z,side in [('air',0,50,1500),('ground',480,840,240)]:
        v=h['height'][2*z+100:2*z+100+2*side,2*x+200:2*x+200+2*side]
        v=cv2.resize(v,(1000,1000),interpolation=cv2.INTER_AREA)
        y,x=np.gradient(v)
        gray=np.clip(248-np.sqrt(np.maximum(v-3,0))*6+(x+y)*1.8,132,253)
        im=np.stack([gray+3,gray-3,gray-9],axis=2).clip(0,255).astype('uint8')
        save_image(out/'assets'/(name+'-relief.jpg'),im,90)

def air():
    src=root/'air_dev/AirRT3Local'
    config=keep(read(src/'config.json'),'seed duration dt sensor_dt side bounds safe near outer speed accel gimbal_rate cone yaw_rate loc hold model phase world fov api_interval radio_delay shield_margin front_fov launch_range search_start_side search_center_xz blue_start_spacing spacing paced packet_issue_offset decision_offset model_ttl variant sparse_rgbd local_peers_136m')
    summary=keep(read(src/'closed.json'),'duration wall_s startup_s total_s rtf camera_hz physical_hz missed frames exposures physics_steps seed paced qwen count found stopped min_separation min_clearance calls adopted latency_s sent deliveries actions closed')
    found=list(load_rows(src/'discoveries.jsonl'))
    meta['air']=dict(group='air',frames=2160,hz=4,agents=64,config=config,summary=summary,found=found,chunk=120)
    save(out/'configs/air.json',config)
    wire=defaultdict(list)
    deliveries=iter(load_rows(src/'delivery.jsonl'))
    receipt=next(deliveries,None)
    for p in load_rows(src/'wire.jsonl'):
        data=p['data']
        details=keep(data,'query rid ref around last_frame skill slot event')
        if 'items' in data:
            details['observations']=[[item.get('frame'),numbers(item.get('xyz',[]),1)] for item in data['items']]
        if p['kind']=='state':
            details={}
        ids=p['targets']
        recipient='S' if ids==[i for i in range(16) if i!=p['i']] else 'E' if ids==[i for i in range(16,64) if i!=p['i']] else ids
        # The scheduled recipients can differ from the active inboxes at delivery.
        msg=[p['seq'],p['i'],p['kind'],p['at'],recipient,details]
        if receipt and p['seq']==receipt['seq']:
            if (p['i']!=receipt['i'] or receipt['t']!=p['at'] or
                    p['t']!=receipt['shot'] or not set(receipt['targets']).issubset(ids)):
                raise ValueError('Inconsistent packet receipt '+str(p['seq']))
            msg.append(receipt['consumed_at'])
            excluded=sorted(set(ids)-set(receipt['targets']))
            if excluded:
                msg.append(excluded)
            receipt=next(deliveries,None)
        elif p['at'] <= (meta['air']['frames']-1)/meta['air']['hz']:
            raise ValueError('Missing packet receipt '+str(p['seq']))
        else:
            msg.append(None)
        wire[int(p['t']*4)].append(msg)
    if receipt:
        raise ValueError('Unmatched delivery record')
    tools=defaultdict(dict)
    for p in load_rows(src/'tools.jsonl'):
        tools[int(p['t']*4)][p['i']]=dict(keep(p,'rid skill tool args'),result=keep(p['result'],'key available observed waypoint'))
    acts=iter(load_rows(src/'actions.jsonl'))
    track=iter(load_rows(src/'tracks.jsonl'))
    for start in range(0,2160,120):
        frames=[]
        for k in range(start,start+120):
            step=next(track)
            assert abs(step['t']-k*.25)<.001
            if k<2159:
                for _ in range(4):
                    next(track)
            positions=[numbers(p['pos'],1)+[round(p['yaw'])] for p in step['planes']]
            actions=[]
            for i in range(64):
                a=next(acts)
                assert a['i']==i and a['t']==k*.25
                actions.append([a['skill'],a['rid'],a['tool'],a['target'],numbers(a['vel']),numbers(a['goal'],1) if a['goal'] else None,a.get('source_seq'),a.get('next_front_fov')])
            frames.append(dict(p=positions,a=actions,w=wire[k],tools=tools[k]))
        chunk('air',start//120,frames)
    print('Air complete')

def ground():
    config={}
    for name in GROUPS:
        src=root/name
        s=read(src/'score.json')['online']
        conf=read(src/'plan.json')['config']
        conf.pop('out',None)
        config[name]=conf
        names='taxi_sedan electric_taxi taxi_van street_sweeper tow_truck food_truck postal_van snowplow'.split()
        catalog={c['code']:c['label'] if c['code']<=30 else names[c['code']-31] for c in read(src/'sensor/catalog.json')}
        meta[name]=dict(group='ground',frames=s['frames'],hz=4,agents=16,summary=s,config=conf,catalog=catalog,chunk=120)
        frames=[]
        truth=iter(load_rows(src/'sensor/private/truth.jsonl'))
        for k,z in enumerate(load_rows(src/'events.jsonl')):
            truth_row=next(truth)
            assert truth_row['t']==z['t']==k*.25
            positions=[numbers(v['view']['pos']) for v in z['views']]
            boxes=[[it['box']+[it['suggest'][:3],numbers(it['xyz']),round(it['q'],3)] for it in v['items']] for v in z['views']]
            acts=[[a['act'],a['rid'],a['target'],numbers(a['next_view']['aim']),a.get('source')] for a in z['actions']]
            wire=[[a['i'],a['seq'],a['at'],a['peer_recipients'],len(a['items'])] for a in z['packets']]
            reports=[[r['i'],r['track'],r['code'],numbers(r['xyz']),r['moving'],r.get('frame')] for r in z['reports']]
            objects=[[v['id'],v['code'],*numbers(v['xyz']),v['moving']] for v in truth_row['objects']]
            frames.append(dict(p=positions,a=acts,b=boxes,w=wire,r=reports,evaluation=objects))
            if len(frames)==120 or k+1==s['frames']:
                chunk(name,k//120,frames)
                frames=[]
        assert k+1==s['frames']
        print(name,k+1)
    save(out/'configs/ground.json',config)

def yard():
    src=root/'Y3PlanA'
    config={}
    for s in read(src/'suite.json'):
        name=s['task']
        if not name.isidentifier():
            raise ValueError('Invalid task folder.')
        config[name]=keep(s,'task seed mode roles controlled')
        meta[name]=dict(group='yard',frames=s['result']['rounds']+1,hz=2,agents=len(s['roles']),summary=keep(s['result'],'success rounds episode_return returns messages invalid ended'),config=config[name],model=keep(s['model'],'model issued responses applied'),chunk=120)
        frames=[]
        for k,z in enumerate(load_rows(src/name/'events.jsonl')):
            step=z['step'] or {}
            w=z['world']
            state={i:keep(a,'own private visible options messages') for i,a in z['state'].items()}
            choices={i:keep(a,'local tool_default tool source selected changed') for i,a in z['choices'].items()}
            decisions={d['i']:keep(d,'skill params label velocity destination fixed') for d in step.get('decisions',[])}
            frames.append(dict(p=w['positions'],objects=w['objects'],events=w['last_events'],inputs=state,a=decisions,choices=choices,w=step.get('messages',[]),score=w['episode_return']))
        assert k+1==meta[name]['frames']
        chunk(name,0,frames)
        print(name,k+1)
    save(out/'configs/yard.json',config)
    meta['collection_delivery']['lift']=[dict(tick=e['tick'],event=e['event'],frames=len(e['poses'])) for e in read(root/'Y3ClearFilms/movies.json')['Y3PlanA/collection_delivery']]

def reviews():
    rows=[keep(r,'uid task actor role issued_round decision_round lag_s skill target default default_target d6 sign6 dend signend instant_sign6') for r in csv.DictReader((root/'ChoiceReview03/choices.csv').open(encoding='utf-8-sig'))]
    dispatch=keep(read(root/'Y3HeldProof/summary.json'),'tools firstword rule explicit once')
    save(out/'data/review.js',dict(cases=rows,dispatch=dispatch),'window.receiveReview(')
    with (out/'data/decisions.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    save(out/'data/dispatch.json',dispatch)
    print('Review',len(rows))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('evidence',type=Path)
    ap.add_argument('--out',type=Path,required=True,help='New or empty directory for exported traces')
    args=ap.parse_args()
    root,out=prepare_output(ap,args)
    meta={}
    area()
    reviews()
    yard()
    ground()
    air()
    save(out/'data/runs.js',meta,'window.receiveRuns(')
    save(out/'data/runs.json',meta)
