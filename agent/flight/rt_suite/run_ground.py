"""Ground control isolated from truth. Only one observation packet reaches each pilot."""
from core import *
from tracks import Bank,Pilot,routes,rank,simple
import argparse,shutil
def main():
    import ground
    arg=argparse.ArgumentParser()
    arg.add_argument('out',type=Path);arg.add_argument('--seed',type=int,default=64012)
    arg.add_argument('--count',type=int,default=38);arg.add_argument('--moving',type=int,default=8)
    arg.add_argument('--seconds',type=int,default=24);arg.add_argument('--side',type=int,default=384)
    arg.add_argument('--n',type=int,default=16);arg.add_argument('--filter',nargs='+',type=int,default=[])
    for flag in ('qwen','no-peer','fast','no-follow','no-predict','refined','merge','guard-motion','pipelined','compact','stable','coast'):arg.add_argument('--'+flag,action='store_true')
    a=arg.parse_args();out=a.out
    assert a.n<=64 and not(a.qwen and a.fast) and a.seconds>=1
    assert all(1<=v<=38 for v in a.filter)
    if a.compact:assert a.refined
    from protocol3 import SinglePilot
    snapshot(out,[HERE/'coast.py',HERE/'stable_ledger.py',HERE/'protocol3.py',HERE/'score_ground.py',HERE/'core.py',HERE/'tracks.py',HERE/'refinement.py',Path(__file__),*(HERE/'ground').glob('*.py')],dict(vars(a),out=a.out.name))
    folder=HERE.parent/'config'
    save(out/'asset_hashes.json',{name:digest((folder/name).read_bytes()) for name in ('atlas.jpg','roof7.npz')})
    from refinement import RefinedPilot,Merge,packet
    start=now()
    renderer=ground.Ground(out/'sensor',seed=a.seed,moving=a.moving,count=a.count,side=a.side,pipelined=a.pipelined)
    homes=routes(a.n);pilots=[(SinglePilot if a.compact else RefinedPilot if a.refined else Pilot)(i,homes,not a.no_follow) for i in range(a.n)]
    for p in pilots:p.wanted=a.filter
    atlas=(out/'sensor'/'atlas.jpg').read_bytes()
    catalog=' '.join(f"{v['code']} {v['name']}({v['feature']})" for v in ground.CATALOG)
    writer=Writer(out);(out/'images').mkdir()
    renderer.capture(-.25,[p.view() for p in pilots])
    brain=Brain(out) if a.qwen else None
    for p in pilots:p.next=(p.i%16//4)*.25
    from stable_ledger import Stable
    assert not(a.stable and a.no_predict)
    stream=[];seq=0
    ledger=Stable(a.merge) if a.stable else (Merge if a.merge else Bank)(not a.no_predict)
    if a.coast:
        assert a.stable and a.merge
        from coast import Coast
        ledger=Coast()
    summary=Counter();last={}
    warm=now()-start;print('warm',round(warm,3),'s',flush=True)
    clock=Clock(.25,not a.fast)
    try:
        for k in range(a.seconds*4):
            t=clock.begin()
            inputs=[p.view() for p in pilots]
            observations=renderer.capture(t,inputs);capture=now()
            assert len(observations)==a.n
            results=brain.collect(t) if brain else {}
            rows=[];files=[];sent=[];actions=[]
            for p,frame in zip(pilots,observations):
                i=p.i;assert frame['i']==i and frame['t']==t
                assert not any(key in frame for key in ('mask','truth','labels','objects','matches'))
                name='images/'+frame['frame']+'.jpg'
                image=frame['rgb'];files.append((name,image))
                local=[]
                for j,z in enumerate(frame['items']):
                    assert not any(key in z for key in ('id','truth','instance','matches','moving','code'))
                    d=simple(z);d.update(i=i,j=j,frame=frame['frame']);local.append(d)
                own=p.local.update(t,local)
                if i in results:p.receive_model(results[i],t)
                if brain and t>=p.next and t<max(1.,a.seconds-3.) and i not in brain.pending:
                    prompt,options=p.request(frame,own,catalog)
                    batch=[(name,image)]
                    if a.refined and options:
                        crop=('images/'+frame['frame']+'-keys.jpg',packet(frame,options))
                        files.append(crop);batch.append(crop)
                    if not a.refined or options:batch.append(('sensor/atlas.jpg',atlas))
                    brain.ask(i,t,prompt,options,batch,dict(frame=frame['frame']),160 if a.compact else 108)
                    p.next=t+8.
                # A peer gets only a previous exposure's packet. The aggregate
                # ledger is a read-only reporting subscriber, not a controller.
                peers=[] if a.no_peer else [v for v in stream if v['i']!=i and v['at']<=t]
                if a.guard_motion:
                    action=RefinedPilot.decide(p,t,peers)
                else:action=Pilot.decide(p,t,peers)
                actions.append(action)
                if action['source'] is not None:assert any(m['seq']==action['source'] for m in peers)
                for v in own:
                    row=local[v['j']];row['local']=v['track'];active=p.local.all[v['track']]
                    row['confirmed']=active.code if active.used else 0
                    if hasattr(active,'hint'):row['hint']=active.hint
                seq+=1
                sent.append(dict(i=i,seq=seq,t=t,at=t+.25,items=own,peer_recipients=0 if a.no_peer else a.n-1))
                rows.append(dict(i=i,frame=frame['frame'],view=inputs[i],sha=digest(image),
                    depth_sha=digest(np.ascontiguousarray(frame['depth'])),items=local))
                summary['views']+=1;summary['proposals']+=len(local);summary[action['act']]+=1
            planned=now()
            delivered=[z for r in rows for z in r['items']]
            # Observer-side report aggregation, no feedback of the team ledger to aircraft.
            public=ledger.update(t,delivered)
            announced=[]
            for v in public:
                if v['n']<2 or v['code']==0 or v['q']<.35 or v['strong']<1:continue
                if a.filter and v['code'] not in a.filter:continue
                announced.append(v['track'])
            summary['announced']+=len(announced)
            stream=sent
            writer.write(dict(t=t,views=rows,actions=actions,packets=sent,reports=public,announced=announced),files)
            clock.finish(sensor_s=capture-clock.issued,plan_s=planned-capture,aggregation_s=now()-planned)
            if k%20==0:print(t,round((now()-clock.issued)*1e3,2),'ms','public',len(public),'moving',sum(v['moving'] for v in public),flush=True)
        timing=clock.report(out)
    finally:
        writer.close()
        renderer.close()
        api=brain.close(a.seconds) if brain else None
    save(out/'closed.json',dict(clock=timing,warm_s=warm,wall_to_archive_s=now()-start,model=api,summary=summary,queue=writer.maxq))
    print('closed',round(timing['rtf'],3),timing['missed'],'p95 ms',timing['release_to_output_ms']['p95'],api and api['status'],flush=True)
    from score_ground import score
    score(out)
if __name__=='__main__':main()
