"""Reconstruct clocks, packet references, local model inputs and outputs on sealed runs."""
from core import *
from tracks import Pilot,routes,Bank,simple
from score_ground import events
from itertools import zip_longest
def verify_time(f,r):
    data=load(f/'timing.json')
    dt=1./r['nominal_hz']
    assert len(data)==round(r['sim_s']/dt)
    assert all(x['seq']==i and abs(x['release_s']-i*dt)<1.e-6 and x['actual_s']>=x['release_s']-.002
       and x['result_s']>=x['actual_s'] and (i==0 or data[i-1]['result_s']<=x['actual_s']) for i,x in enumerate(data))
    assert sum(x['late_s']>0 for x in data)==r['missed']
    assert abs(r['rtf']-r['sim_s']/r['wall_s'])<1.e-8 and r['wall_s']>=data[-1]['result_s']
def check_api(f,c):
    ids=set()
    q=load(f/'requests.json') if c else []
    for item in q:
        reply=item['reply']
        assert item['issued_wall']<=item['dispatch_wall']<=item['received_wall']<=item['considered_wall']
        if reply['ok']:
            assert reply['id'] not in ids and reply['status']==200 and reply['model']==c['model']
            ids.add(reply['id'])
        if item['status']=='applied':
            assert reply['ok'] and item['parsed']==json.loads(reply['text'])
            assert item['issued_sim']<=item['applied_t']==item['considered_sim']
        for m in item['images']:
            p=f/m['path'];assert p.resolve().is_relative_to(f.resolve()) and digest(p.read_bytes())==m['sha']
    if c:assert len(q)==c['issued'] and len(ids)==c['responses']
    return q
def verify_ground(f,write=True):
    cfg=load(f/'plan.json');c=cfg['config'];r=load(f/'closed.json')
    for k,h in cfg['source_sha'].items():
        path=(HERE/k).resolve()
        assert path.is_relative_to(HERE) or path==HERE.parent/'flight16x48/provider.py'
        assert digest(path.read_bytes())==h,(f,k)
    assets=load(f/'asset_hashes.json')
    assert set(assets)=={'atlas.jpg','roof7.npz'}
    for filename,h in assets.items():
        assert digest((HERE.parent/'config'/filename).read_bytes())==h
    assert digest((f/'sensor/atlas.jpg').read_bytes())==assets['atlas.jpg']
    verify_time(f,r['clock']);api=check_api(f,r['model'])
    from provider import checked, prompt_contract
    from ground.catalog import PUBLIC
    for q in api:
        reply=q['reply']
        if reply['ok']:
            assert checked(reply['text'],False) and q['parsed']==json.loads(reply['text'])
            assert reply['system']==prompt_contract(q['prompt'])
        else:
            assert q['parsed'] is None and q['status']=='error'
    cat=load(f/'sensor/catalog.json')
    assert cat==PUBLIC
    catalog=' '.join(f"{v['code']} {v['name']}({v['feature']})" for v in cat)
    prompts={(q['issued_sim'],q['i']):q for q in api}
    assert len(prompts)==len(api)
    arrivals={(q['considered_sim'],q['i']):q for q in api if q['considered_sim']<c['seconds']}
    from refinement import RefinedPilot,Merge,packet
    from protocol3 import SinglePilot
    homes=routes(c['n']);agents=[(SinglePilot if c.get('compact') else RefinedPilot if c.get('refined') else Pilot)(i,homes,not c['no_follow']) for i in range(c['n'])]
    for a in agents:a.wanted=c.get("filter",[])
    messages=[];seq=0;timeline=[];stats=Counter()
    ledger=(Merge if c.get('merge') else Bank)(not c['no_predict'])
    if c.get('stable'):
        from stable_ledger import Stable
        ledger=Stable(c.get('merge'))
    if c.get('coast'):
        from coast import Coast
        ledger=Coast()
    with (f/'sensor/observations.jsonl').open('rb') as sf:
        for k,(line,raw) in enumerate(zip_longest(events(f),sf)):
            t=k*.25;assert t==line['t'];batch=json.loads(raw)
            original={v['i']:v for v in batch['views']}
            sent=[];localobs=[]
            assert len(original)==len(line['views'])==len(line['actions'])==len(agents)
            for i,a in enumerate(agents):
                v=line['views'][i]
                assert v['i']==i and v['view']==a.view() and v['frame']==original[i]['frame']
                assert v['sha']==original[i]['rgb'] and v['depth_sha']==original[i]['depth']
                assert v['sha']==digest((f/'images'/(v['frame']+'.jpg')).read_bytes())
                local=[]
                for j,item in enumerate(original[i]['items']):
                    d=simple(item);d.update(i=i,j=j,frame=v['frame']);local.append(d)
                tracks=a.local.update(t,local)
                q=arrivals.pop((t,i),None)
                if q:
                    x=dict(q,status='unused') if q['parsed'] else q
                    a.receive_model(x,t)
                    assert x['status']==q['status']
                q=prompts.pop((t,i),None)
                if q:
                    text,opts=a.request(v,tracks,catalog)
                    assert q['prompt']==text and opts==q['options']
                    names=['images/'+v['frame']+'.jpg']
                    if c.get('refined') and opts:
                        names.append('images/'+v['frame']+'-keys.jpg')
                        assert packet(dict(rgb=(f/names[0]).read_bytes()),opts)==(f/names[-1]).read_bytes()
                    if not c.get('refined') or opts:names.append('sensor/atlas.jpg')
                    assert [x['path'] for x in q['images']]==names
                    assert q['context']['frame']==v['frame']
                arrived=[] if c['no_peer'] else [m for m in messages if m['i']!=i and m['at']<=t]
                action=(RefinedPilot if c.get('guard_motion') else Pilot).decide(a,t,arrived)
                assert action==line['actions'][i]
                for x in tracks:
                    z=local[x['j']];z['local']=x['track'];tr=a.local.all[x['track']]
                    z['confirmed']=tr.code if tr.used else 0
                    if hasattr(tr,'hint'):z['hint']=tr.hint
                assert local==v['items']
                localobs.extend(local)
                stats[action['act']]+=1
                if action['source'] is not None:
                    assert any(m['seq']==action['source'] and m['i']!=i for m in arrived)
                seq+=1
                sent.append(dict(i=i,seq=seq,t=t,at=t+.25,items=tracks,peer_recipients=0 if c['no_peer'] else len(agents)-1))
            assert sent==line['packets'];messages=sent
            est=ledger.update(t,localobs)
            assert est==line['reports']
            assert [a['track'] for a in est if a['n']>=2 and a['q']>=.35 and a['strong'] and a['code'] and (not c['filter'] or a['code'] in c['filter'])]==line['announced']
            pos=np.stack([a.p for a in agents])
            mindist=np.min(np.linalg.norm(pos[:,None]-pos[None,:],axis=2)+np.eye(len(agents))*1.e6)
            assert mindist>=2. and pos[:,1].min()>53.
            timeline.append(mindist)
    assert not prompts and not arrivals and len(timeline)==c['seconds']*4
    out=dict(verified=True,actions=seq,counts=stats,requests=len(api),min_agent_separation=float(min(timeline)),samples=len(timeline),
      verified_model_images=sum(len(z["images"]) for z in api),events_digest=digest((f/'events.jsonl').read_bytes()))
    if write:save(f/'integrity.json',out)
    print(f.name,out['actions'],out['requests'],dict(stats),flush=True)
def verify_aero(f):
    res=load(f/'suite.json');all_ids=set()
    for r in res:
        z=f/(r['task']+'_'+str(r['seed']))
        verify_time(z,r['clock'])
        q=check_api(z,r['model'])
        lines=list(events(z))
        assert len(lines)==r['result']['rounds']
        for w in q:
            i=w['i'];t=w['issued_sim']
            obs=lines[round(t*2)]['state'][str(i)]
            assert w['prompt'].endswith(js(obs)) and w['options']==obs['options']
            assert not w['images']
            if w['reply']['ok']:
                rid=w['reply']['id']
                assert rid not in all_ids;all_ids.add(rid)
            if w['status']=='applied':
                assert w['applied_t']-t<=3
                at=lines[round(w['applied_t']*2)]
                old=next(x for x in w['options'] if x['label']==w['parsed']['label'])
                actual=next(x for x in at['state'][str(i)]['options'] if x['label']==at['selected'][str(i)])
                assert old['params']==actual['params'] and old['skill']==actual['skill'] and at['source'][str(i)]==w['rid']
    print(f.name,len(res),'tasks',len(all_ids),'unique responses',flush=True)
if __name__=='__main__':
    if len(sys.argv)<2:raise SystemExit('Provide one or more completed run names.')
    sys.path.insert(0,str(HERE.parent))
    from run import audit
    for x in sys.argv[1:]:
        folder=(OUT/x).resolve()
        if folder.parent!=OUT:raise ValueError('Expected a run under FLEET_RUNS')
        if (folder/'suite.json').is_file():verify_aero(folder)
        else:audit(x)
    print('all checks passed')
