"""After-flight only. Per-object search, motion recognition and track identity."""
from core import *
from collections import defaultdict
from tracks import Bank
from scipy.optimize import linear_sum_assignment
import math,csv
def table(p,r):
    with p.open('w',encoding='utf-8-sig',newline='') as h:
        if not r:return
        f=csv.DictWriter(h,fieldnames=list(r[0]));f.writeheader();f.writerows(r)
def events(p):
    with (p/'events.jsonl').open('rb') as h:
        for line in h:yield json.loads(line)
def aggregate(f,truth,mode,config):
    by=defaultdict(list);valids=Counter();got=Counter();objects={};pixels=Counter()
    from refinement import Merge
    bank=(Merge if config.get('merge') and mode not in ['fixed_nn','no_merge'] else Bank)(mode!='fixed_nn');pred=Counter();links=Counter();dup=0;nd=0;total=0
    if config.get('stable') and mode not in ('no_stable','fixed_nn'):
        from stable_ledger import Stable
        bank=Stable(config.get('merge') and mode!='no_merge')
    if config.get('coast') and mode not in ('no_stable','no_merge','fixed_nn','no_coast'):
        from coast import Coast
        bank=Coast()
    per=defaultdict(list);classes=Counter();found_at={};previous={};sw=0
    hand=right=wrong=0;frames=0;observed=Counter();owners=defaultdict(set);reported=defaultdict(list)
    missed=0;joins=Counter()
    masks=truth['frames'];seen_ids=set()
    for line in events(f):
        k=frames;frames+=1;t=line['t'];assert k/4==t
        allitems=[];matching={};vis=Counter()
        for v in line['views']:
            proof=masks[v['frame']];assert t==proof['t'] and v['i']==proof['i']
            assert proof['rgb_sha256']==v['sha'] and proof['depth_sha256']==v['depth_sha']
            if mode=='online':assert digest((f/'images'/(v['frame']+'.jpg')).read_bytes())==v['sha']
            if v['i']==0:objects={int(z['id']):z for z in proof['objects']}
            vis.update({int(i):int(pix) for i,pix in proof['pixels'].items() if pix>0})
            assert len(v['items'])==len(proof['matches'])
            for d,m in zip(v['items'],proof['matches']):
                matching[(v['frame'],d['j'])]=m;allitems.append(d)
                if m is not None:seen_ids.add(int(m))
        for id,n in vis.items():pixels[id]+=1
        expected=set(line['announced'])
        if mode=='online':items=line['reports']
        else:
            if mode=='no_model':
                for z in allitems:z.pop('hint',None)
            items=bank.update(t,allitems)
            if mode=='reproduced':assert js(items)==js(line['reports'])
            expected={x['track'] for x in items if x['n']>=2 and x['q']>=.35 and (mode=='weak' or x['strong']>0) and x['code'] and (not config['filter'] or x['code'] in config['filter'])}
        chosen={};assigned=Counter()
        for d in items:
            id=matching[(d['frame'],d['j'])]
            if id is not None:id=int(id)
            confirmed=d['track'] in expected
            if id is not None:
                x=objects[id];err=math.dist(d['xyz'],x['xyz'])
                if err>3.:id=None
            if confirmed:
                reported[d['track']].append(id)
                if id is not None:
                    valids[id]+=1
                    if id not in found_at:found_at[id]=t
                    got[id,d['code']]+=1
            good=d['n']>=2 and d['q']>=.35 and (mode=='weak' or d['strong']>0)
            if not good:continue
            total+=1
            if id is None:
                missed+=1
                if d['moving']:pred[d['track']]+=1
                continue
            if d['moving']:pred[d['track']]+=1
            target=objects[id]
            if d['moving'] and target['moving']:links[id,d['track']]+=1
            if d['moving'] and not target['moving']:wrong+=1
            if not d['moving'] and target['moving']:nd+=1
            row=dict(t=t,id=id,track=d['track'],i=d['i'],frame=d['frame'],code=d['code'],actual=target['code'],
                error_m=round(err,4),moving=d['moving'],true_motion=target['moving'],confirmed=confirmed,
                speed_error=round(math.dist(target['vel'],d['vel']),4))
            if id in chosen and chosen[id]['error_m']<=err:continue
            chosen[id]=row
        for id,row in chosen.items():
            if row['true_motion'] and row['moving']:
                if id in previous:
                    old=previous[id];cross=old['i']!=row['i']
                    if cross:hand+=1;right+=int(old['track']==row['track'])
                    if old['track']!=row['track']:sw+=1
                previous[id]=row
            per[id].append(row)
        if mode=='online':
            for a in line['actions']:
                assert a['source'] is None or a['source']<min(s['seq'] for s in line['packets'])
        for row in chosen.values():by[row['id']].append(row)
    assert frames==config['seconds']*4 and len(objects)==config['count']
    moving=[i for i,x in objects.items() if x['moving']]
    ids=list(pred);counts=np.array([[links[i,j] for j in ids] for i in moving],int)
    true_m=len(moving)*frames
    matched=sum(int(counts[i,j]) for i,j in zip(*linear_sum_assignment(-counts))) if moving and ids else 0
    traces=[];details=[]
    for id,x in sorted(objects.items()):
        r=by[id];traces.extend(r);m=x['moving'];obs=[q for q in r if q['moving']] if m else r
        dominant=Counter(q['track'] for q in r if q['confirmed']).most_common(1)
        winner=dominant[0][0] if dominant else None
        votes=Counter(q['code'] for q in r if q['track']==winner and q['confirmed'])
        category=votes.most_common(1)[0][0] if votes else None
        a=[q for q in obs if q['code']==x['code']]
        peak=0;run=0;last=None
        for v in obs:
            run=run+1 if last and v['track']==last['track'] and v['t']==last['t']+.25 else 1
            peak=max(peak,run);last=v
        details.append(dict(id=id,code=x['code'],moving=m,visible=pixels[id],located=len(r),first=found_at.get(id),reported_class=category,
            joint=category==x['code'],top_track=winner,motion_hits=len(obs) if m else None,
            fine_motion_hits=len(a) if m else None,best_continuous_s=max(0,peak-1)*.25,
            distinct_tracks=len(set(q['track'] for q in obs)),observing_agents=len(set(q['i'] for q in r))))
    track_match={}
    fp=0
    for j,records in reported.items():
        common=Counter(z for z in records if z is not None).most_common(1)
        if not common or common[0][1]*2<len(records):fp+=1
        else:track_match[j]=common[0][0]
    ground_truth=[r for r in details if not config['filter'] or r['code'] in config['filter']]
    active=[r for r in ground_truth if r['moving']]
    extras=sum(v not in [x['id'] for x in ground_truth] for v in track_match.values())
    ratio=lambda n,d:round(n/d,5) if d else None
    result=dict(task_n=len(ground_truth),moving_n=len(active),frames=frames,visible=sum(x['visible']>0 for x in ground_truth),
        detected_ids=len(seen_ids),located=sum(r['first']!=None for r in ground_truth),joint=sum(x['joint'] for x in ground_truth),
        moving_joint=sum(x['joint'] and x['motion_hits']>0 for x in active),
        reported_tracks=len(reported),false_tracks=fp,off_instruction_tracks=extras,
        duplicate_tracks=len(track_match)-len(set(track_match.values())),unmatched_samples=missed,tracked_samples=total,
        error_m=stats([r['error_m'] for r in traces]),motion_truth_steps=true_m,motion_pred_steps=sum(pred.values()),
        idtp=matched,idf1=ratio(2*matched,true_m+sum(pred.values())),motion_recall=ratio(sum(r['motion_hits'] for r in details if r['moving']),true_m),
        joint_motion_recall=ratio(sum(r['fine_motion_hits'] for r in details if r['moving']),true_m),
        static_as_moving=wrong,miss_motion=nd,id_switches=sw,handoffs=hand,identity_retained=right,
        motion_velocity_error=stats([q['speed_error'] for q in traces if q['true_motion'] and q['moving']]))
    if mode=='online':
        table(f/'targets.csv',details);table(f/'track_samples.csv',traces)
    return result
def score(f):
    assert (f/'closed.json').exists()
    from ground import evaluate
    proof=evaluate(f/'sensor')
    config=load(f/'plan.json')['config']
    assert len(proof['frames'])==config['seconds']*4*config['n']
    initial=aggregate(f,proof,'online',config)
    if not config['no_predict']:assert initial==aggregate(f,proof,'reproduced',config)
    replay=aggregate(f,proof,'fixed_nn',config)
    data=dict(sensor=proof['summary'],online=initial,fixed_nn=replay,weak=aggregate(f,proof,'weak',config))
    if config['qwen']:data['no_model']=aggregate(f,proof,'no_model',config)
    if config.get('merge'):data['no_merge']=aggregate(f,proof,'no_merge',config)
    if config.get('stable'):data['no_stable']=aggregate(f,proof,'no_stable',config)
    if config.get('coast'):data['no_coast']=aggregate(f,proof,'no_coast',config)
    save(f/'score.json',data)
    print('score',initial,flush=True)
if __name__=='__main__':score(Path(sys.argv[2]))
