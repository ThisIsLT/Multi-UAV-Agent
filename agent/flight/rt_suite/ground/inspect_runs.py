"""Read-only independent audit of sealed ground runs. Never import the live agent or API."""
import sys,os,json,math,hashlib,csv
from pathlib import Path
from collections import Counter,defaultdict
from itertools import zip_longest
BASE=Path(os.environ.get("FLEET_RUNS",Path.cwd()/"runs")).resolve()
RUNS='Mixed01 Static01 Less01 Survey01 Mixed02 Static02 Focus1 Handoff1 MixedV2 StaticV2 HoldA HoldB'.split()
def read(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def records(p):
    with p.open('rb') as fp:
        for line in fp:yield json.loads(line)
def write(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        if rows:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def majority(v):
    best=Counter(v).most_common(2)
    return (best[0][0],best[0][1],len(best)>1 and best[0][1]==best[1][1]) if best else (None,0,False)
def verify_frame(v,proof,sensed,ref,positions):
    n=sensed['side'];mask=sensed['mask']
    assert v['frame']==proof['frame']==ref['frame']
    assert ref['i']==v['i']==proof['i']
    assert proof['depth']==ref['depth']==v['depth_sha']
    assert ref['rgb']==v['sha'] and ref['meta']==proof['meta']
    links=[];items=v['items'];source=ref['items']
    assert len(source)==len(items)
    for j,q in enumerate(source):
        assert j==items[j]['j'] and items[j]['frame']==v['frame']
        assert all(q[k]==items[j][k] for k in ('xyz','dims','q','box','angle','suggest'))
        u,w=[int(q[k]*n/1000) for k in ('u','v')]
        i=int(mask[w,u])
        if i:
            gap=math.dist(q['xyz'],positions[i]['xyz'])
            if gap<=3.:links.append((gap,j,i))
    out=[None]*len(items)
    for err,j,i in sorted(links):
        if i not in out:out[j]=i
    return out
def audit(name):
    import cv2,numpy as np
    cv2.ocl.setUseOpenCL(False);cv2.setNumThreads(1)
    from scipy.optimize import linear_sum_assignment
    f=BASE/name;g=f/'sensor';obs=g/'observations.jsonl';priv=g/'private'
    assert (f/'exit').read_text().strip()=='0' and read(f/'closed.json')
    cfg=read(f/'plan.json')['config'];score=read(f/'score.json')['online']
    n=cfg['side']
    class_list={};legacy=defaultdict(list);ann=defaultdict(list)
    track_log=defaultdict(list);pred=Counter();motion_edges=Counter()
    total_moving=0;seen=set();detected=set();num=0
    for k,(line,raw,snap) in enumerate(zip_longest(records(f/'events.jsonl'),records(obs),records(priv/'truth.jsonl'))):
        assert line['t']==raw['t']==snap['t']==k*.25
        num+=1
        pos={a['id']:a for a in snap['objects']}
        class_list={i:(a['code'],a['moving']) for i,a in pos.items()}
        total_moving+=sum(x['moving'] for x in pos.values())
        by_key={v['frame']:v for v in raw['views']};refs={v['frame']:v for v in snap['views']}
        assert len(by_key)==len(refs)==len(line['views'])==cfg['n']
        matches={}
        for v in line['views']:
            key=v['frame'];proof=refs[key]
            p=priv/'masks'/(key+'.png')
            mask=cv2.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv2.IMREAD_UNCHANGED)
            assert mask.shape==(n,n) and sha(mask)==proof['mask']
            assert sha((f/'images'/(key+'.jpg')).read_bytes())==v['sha']
            seen.update(int(z) for z in np.where(np.bincount(mask.ravel()))[0] if z>0)
            links=verify_frame(v,proof,dict(mask=mask,side=n),by_key[key],pos)
            for j,i in enumerate(links):
                matches[key,j]=i
                if i:detected.add(i)
        official=set(line['announced']);single={}
        assert len({x['track'] for x in line['reports']})==len(line['reports'])
        for d in line['reports']:
            tr=d['track'];tid=matches[d['frame'],d['j']]
            err=math.dist(d['xyz'],pos[tid]['xyz']) if tid else math.inf
            if err>3:tid=None
            row=dict(t=line['t'],id=tid,track=tr,code=d['code'],moving=d['moving'],announced=tr in official,
                     err=round(err,4),who=d['i'],frame=d['frame'])
            if tr in official:
                track_log[tr].append(row)
                if tid is not None:ann[tid].append(row)
            valid=d['n']>=2 and d['q']>=.35 and d.get('strong',1)>0
            if valid:
                if d['moving']:
                    pred[tr]+=1
                    if tid and class_list[tid][1]:motion_edges[tid,tr]+=1
                if tid and (tid not in single or single[tid]['err']>err):
                    single[tid]=row
        for tid,row in single.items():legacy[tid].append(row)
    assert num==cfg['seconds']*4 and total_moving==cfg['moving']*num
    # Assign all reported tracks globally. Task metrics alone use the requested class subset.
    requested=set(cfg.get('filter') or ())
    ids=[i for i,(c,m) in class_list.items() if not requested or c in requested]
    selected=set(ids)
    tids=sorted(track_log);motion_ids=sorted(i for i,v in class_list.items() if v[1]);pred_ids=sorted(pred)
    global_match={}
    edge=Counter((q['id'],tr) for tr,rows in track_log.items() for q in rows if q['id'])
    track_rows=[];old_ids=[];false=0
    for tr in tids:
        rows=track_log[tr];nviews=len(rows)
        entity,nv,tie=majority(q['id'] for q in rows if q['id'])
        cla,support,ct=majority(q['code'] for q in rows)
        if not entity or nv*2<nviews:false+=1
        else:old_ids.append(entity)
        if entity and nv*2>nviews:global_match[tr]=entity
        track_rows.append(dict(run=name,track=tr,frames=nviews,top_target=entity,occurrences=nv,
                 strict_owner=global_match.get(tr),mixed=len(set(q['id'] for q in rows if q['id']))>1,
                 id_tie=tie,code=cla,code_tie=ct,code_votes=support,unmatched=sum(not q['id'] for q in rows)))
    def assign(edges,tids,ids):
        if not tids or not ids:return {}
        cost=np.asarray([[edges[i,j] for j in tids] for i in ids],int)
        return {ids[i]:tids[j] for i,j in zip(*linear_sum_assignment(-cost)) if cost[i,j]>0}
    # One-to-one assignment solely from identity overlap, never from fine code.
    mapping=assign(edge,tids,sorted(class_list))
    strict=assign(Counter({(i,tr):edge[i,tr] for tr,i in global_match.items()}),tids,sorted(class_list))
    dominant={i:majority(q['track'] for q in legacy[i] if q['announced'])[0] for i in ids}
    winners=Counter(j for j in dominant.values() if j is not None)
    def chosen(i,tr,local=False):
        if not tr:return False,None,False
        c,m=class_list[i]
        rows=track_log[tr]
        code,_,tie=majority(q['code'] for q in rows if not local or q['id']==i)
        fine=code==c
        mov=m and fine and any(q['id']==i and q['moving'] and q['code']==c for q in rows)
        return fine,code,mov
    target_rows=[];winc=Counter()
    for i in sorted(ids):
        c,m=class_list[i];win=dominant[i];r=legacy[i]
        code,cnt,tie=majority(q['code'] for q in r if q['track']==win and q['announced'])
        old=code==c
        if old:winc[win]+=1
        oldmove=old and m and any(q['moving'] for q in r)
        same=old and m and any(q['moving'] and q['announced'] and q['track']==win and q['code']==c for q in r)
        pair=chosen(i,mapping.get(i),True)
        unq=chosen(i,mapping.get(i))
        strictpick=chosen(i,strict.get(i))
        target_rows.append(dict(run=name,id=i,code=c,moving=m,legacy_track=win,legacy_code=code,
            legacy_joint=old,legacy_moving_joint=oldmove,legacy_same_motion=same,tie=tie,
            legacy_reused=bool(win and winners[win]>1),legacy_owner=bool(win and global_match.get(win)==i),
            matched_track=mapping.get(i),local_vote_joint=pair[0],unique_code=unq[1],unique_joint=unq[0],
            unique_moving_joint=unq[2],strict_track=strict.get(i),strict_code=strictpick[1],
            strict_joint=strictpick[0],strict_moving_joint=strictpick[2]))
    def count(key):return sum(int(q[key]) for q in target_rows)
    assigned=assign(motion_edges,pred_ids,motion_ids)
    idtp=sum(motion_edges[i,j] for i,j in assigned.items())
    result=dict(run=name,seed=cfg['seed'],tasks=len(ids),moving=len(selected.intersection(motion_ids)),ticks=num,
        visible=len(seen & selected),detected=len(detected),located=len(selected.intersection(ann)),joint=count('legacy_joint'),
        moving_joint=count('legacy_moving_joint'),motion_same=count('legacy_same_motion'),
        reused_track=sum(n>1 for n in winners.values()),double_correct=sum(max(0,n-1) for n in winc.values()),
        mixed_tracks=sum(int(v['mixed']) for v in track_rows),tracks=len(tids),false_tracks=false,duplicates=len(old_ids)-len(set(old_ids)),
        assignment_local=count('local_vote_joint'),assignment_global=count('unique_joint'),
        assignment_motion=count('unique_moving_joint'),strict=count('strict_joint'),strict_motion=count('strict_moving_joint'),
        lost_strict=sum(q['legacy_joint'] and not q['strict_joint'] for q in target_rows),
        gain_strict=sum(q['strict_joint'] and not q['legacy_joint'] for q in target_rows),
        idtp=idtp,pred=sum(pred.values()),id_total=total_moving)
    for a,b in [('tasks','task_n'),('moving','moving_n'),('visible','visible'),('detected','detected_ids'),('located','located'),
        ('joint','joint'),('moving_joint','moving_joint'),('tracks','reported_tracks'),('false_tracks','false_tracks'),
        ('duplicates','duplicate_tracks'),('idtp','idtp'),('pred','motion_pred_steps'),('id_total','motion_truth_steps')]:
        assert result[a]==score[b],(name,a,result[a],score[b])
    pairs=[]
    for tr,rows in track_log.items():
        if len({v['id'] for v in rows if v['id']})>1:
            for item in rows:pairs.append(dict(run=name,**item))
    return result,target_rows,track_rows,pairs

def scores(out):
    summary=[];targets=[];tracks=[];pairs=[]
    for name in RUNS:
        data,t,k,p=audit(name);pairs.extend(p)
        summary.append(data);targets.extend(t);tracks.extend(k)
        print(name,'legacy',data['joint'],'reused',data['reused_track'],'double correct',data['double_correct'],'strict',data['strict'],'motion',data['moving_joint'],data['strict_motion'],flush=True)
    write(out/'scores.csv',summary);write(out/'targets.csv',targets);write(out/'tracks.csv',tracks);write(out/'mixed.csv',pairs)
    return summary

def shape(text):
    try:value=json.loads(text)
    except (ValueError,TypeError):return 'malformed',None
    if isinstance(value,dict):return 'object',value
    if isinstance(value,list):
        if len(value)==1 and isinstance(value[0],dict):return 'singleton',value[0]
        return ('multiple' if len(value)>1 else 'empty_list'),None
    return 'scalar',None
def validate_json(value,opts,refined):
    if not isinstance(value,dict):return 'not_object'
    key=value.get('key');code=value.get('code');skill=value.get('skill')
    if type(key)!=int or type(code)!=int:return 'bad_types'
    if not opts:
        if key==0 and code==0 and skill=='scan':return 'valid_scan'
        return 'fabricated_empty'
    if key==0 and code==0 and skill=='scan' and not refined:return 'valid_scan'
    entry=next((q for q in opts if q['key']==key),None)
    if not entry:return 'foreign_key'
    if not 1<=code<=38:return 'illegal_code'
    if refined and code not in entry['top']:return 'foreign_code'
    if skill not in (('verify','follow') if refined else ('verify','follow','scan')):return 'illegal_skill'
    return 'valid_choice'
def requests(out):
    all_requests=[];summary=[];patterns=Counter()
    for name in RUNS:
        f=BASE/name
        cfg=read(f/'plan.json')['config']
        if not cfg.get('qwen', True):
            continue
        if not (f/'exit').is_file() or (f/'exit').read_text().strip()!='0':raise ValueError(name)
        requests=read(f/'requests.json')
        status=Counter(z['status'] for z in requests)
        assert dict(status)==read(f/'closed.json')['model']['status']
        advanced=cfg.get('refined',False)
        failures=Counter();empty=0;recoverable=0
        local=defaultdict(list)
        for batch in records(f/'events.jsonl'):
            for packet in batch['packets']:
                for item in packet['items']:
                    local[packet['i'],item['track']].append(batch['t'])
        fresh_n=0
        for z in requests:
            rep=z['reply'];text=rep.get('text') or ''
            fmt,answer=shape(text);opts=z['options'];st=z['status']
            rules=validate_json(answer,opts,advanced)
            reason=st
            if not opts:empty+=1
            if st=='error':
                reason=rep['error']
                if reason=='incomplete_completion':
                    assert rep['finish']=='length'
                    reason='length'
            elif st=='invalid':
                assert rep['ok'] and fmt!='object'
                reason=fmt
                if fmt=='singleton' and rules=='valid_choice':recoverable+=1
            elif st in ('invalid_option','outside_shortlist'):
                reason=rules
            elif st=='applied':
                assert fmt=='object' and rep['ok']
            if st!='applied':failures[reason]+=1
            has_json='json' in z['prompt'].lower()
            patterns[(advanced,bool(opts),has_json,reason)]+=1
            answer=answer or {}
            key=answer.get('key')
            at=z['considered_sim']
            fresh=False
            if rules=='valid_choice':
                tick=max((x for x in local[z['i'],key] if x<=at),default=-999.)
                fresh=(0<=at-tick<=.75 and 0<=at-z['issued_sim']<=5.0 and at<cfg['seconds'])
                if st=='applied':assert fresh
                if st=='lost':assert not fresh
                if st=='invalid' and fmt=='singleton' and fresh:fresh_n+=1
            q=dict(run=name,rid=z['rid'],fresh=fresh,i=z['i'],t=z['issued_sim'],refined=advanced,empty=not bool(opts),
                json_literal=has_json,status=st,reason=reason,format=fmt,rule=rules,
                suggest_singleton_recheck=bool(st=='invalid' and fmt=='singleton' and rules=='valid_choice'),
                code=answer.get('code'),key=answer.get('key'),skill=answer.get('skill'),
                options=' '.join(str(m['key']) for m in opts),finish=rep.get('finish'),http=rep.get('status'),
                completion_tokens=rep.get('usage',{}).get('completion_tokens'),images=len(z['images']),
                wall_request_s=round(z['received_wall']-z['dispatch_wall'],4),
                queue_s=round(z['dispatch_wall']-z['issued_wall'],4),age_sim_s=z['considered_sim']-z['issued_sim'])
            all_requests.append(q)
        row=dict(run=name,refined=advanced,requests=len(requests),applied=status['applied'],empty=empty,
            invalid=status['invalid'],error=status['error'],invalid_option=status['invalid_option'],outside=status['outside_shortlist'],
            timeout=failures['timeout'],http_400=failures['http_400'],length=failures['length'],
            singleton=failures['singleton'],singleton_valid=recoverable,singleton_fresh=fresh_n,multiple=failures['multiple'],malformed=failures['malformed'],
            lost=failures['lost'],expired=failures['expired'],other=json.dumps(dict(failures),ensure_ascii=False))
        print(name,len(requests),status['applied'],dict(failures),flush=True)
        summary.append(row)
    write(out/'requests.csv',all_requests);write(out/'api_summary.csv',summary)
    (out/'patterns.json').write_text(json.dumps([dict(refined=k[0],has_options=k[1],literal_json=k[2],result=k[3],n=v) for k,v in patterns.items()],indent=1),'utf8')
    return summary
if __name__=='__main__':
    out=Path(sys.argv[1]).resolve()
    if out.parent!=(BASE/'ground_dev').resolve():raise ValueError('Expected new ground_dev job directory')
    if '--api' not in sys.argv or '--scores' in sys.argv:scores(out)
    if '--scores' not in sys.argv or '--api' in sys.argv:requests(out)
