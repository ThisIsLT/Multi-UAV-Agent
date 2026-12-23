"""Causal public-ID restoration. All predictions are committed before opening the referee."""
import csv
import json
import math
import sys
from collections import Counter, defaultdict, deque
from itertools import zip_longest
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from coast import Coast
from ground.inspect_runs import BASE, majority, read, records, sha, write
from ledger_eval import Arm, assign, valid

# The same thresholds apply to all observation streams. Seconds, metres, degrees.
CFG = dict(window=10, min_frames=5, min_span=1., max_wait=2.25, max_blind=16.,
           speed_low=1.3, speed_high=5.5, max_dspeed=1.5, max_size=1.2,
           bend_low=25., bend_high=140., base_gate=2.7, growth=.22, margin=.45)
MODES = {'line':(False,6.), 'turn':(True,6.), 'both':(True,2.25)}
ARMS = ('coast', *MODES)


def estimate(seq, last):
    if len(seq)<CFG['min_frames'] or seq[-1][0]-seq[0][0]<CFG['min_span']:
        return None
    if not any(s[5] for s in seq) or not any(s[6] for s in seq):
        return None
    ts = np.array([s[0] for s in seq])
    p = np.array([s[1] for s in seq])
    dt = ts-ts.mean()
    v = dt@p / (dt@dt)
    speed = float(np.linalg.norm(v))
    if not CFG['speed_low']<=speed<=CFG['speed_high']:
        return None
    index = -1 if last else 0
    return dict(t=ts[index], p=p.mean(axis=0)+dt[index]*v, s=speed, u=v/speed,
                length=float(np.median([s[2] for s in seq])),
                code=majority(s[3] for s in seq)[0], top=Counter(c for s in seq for c in s[4]))


def evaluate_pair(a, b, allow_turn):
    gap = b['t']-a['t']
    ds = abs(b['s']-a['s'])
    dl = abs(a['length']-b['length'])
    same = a['code']==b['code'] and a['code']>0
    similar = same or (a['top'][b['code']]>=2 and b['top'][a['code']]>=2)
    angle = math.degrees(math.acos(float(np.clip(a['u']@b['u'],-1.,1.))))
    travel = gap*(a['s']+b['s'])*.5
    err = b['p']-a['p']-a['u']*travel
    cv = float(np.linalg.norm(err))
    change = travel*(b['u']-a['u'])
    bend = allow_turn and angle>=CFG['bend_low']
    fraction = float(np.clip((err@change)/max(1e-9,change@change),0.,1.)) if bend else 0.
    residual = float(np.linalg.norm(err-fraction*change))
    gate = CFG['base_gate']+gap*CFG['growth']
    failures = [reason for fail,reason in (
        (angle>CFG['bend_high'],'heading'), (ds>CFG['max_dspeed'],'speed'),
        (dl>CFG['max_size'],'size'), (not similar,'category'), (residual>gate,'path')) if fail]
    cost = residual/gate+.3*ds+.35*dl+.25*(not same)
    return dict(gap_s=gap, source_code=a['code'], new_code=b['code'], category_ok=bool(similar),
                angle_deg=angle, source_mps=a['s'], new_mps=b['s'], size_delta_m=dl,
                path='bend' if bend else 'line', after_turn_fraction=fraction,
                cv_m=cv, residual_m=residual, threshold_m=gate, cost=cost,
                reason='|'.join(failures))


class Reconcile:
    """Accept only current public Coast reports and their originating live observations."""
    def __init__(self, mode):
        self.turn,self.lower = MODES[mode]
        self.seq = {}
        self.born = {}
        self.alias = {}
        self.last = {}
        self.retired = set()
        self.log = []
        self.conflicts = []

    def update(self, t, reports, items):
        active = {r['track'] for r in reports}
        assert len(active)==len(reports)
        offered = []
        changed = []
        keys = defaultdict(list)
        for k in active:
            keys[self.alias.get(k,k)].append(k)
        if any(len(group)>1 for group in keys.values()):
            # Roll back the affected aliases from this tick forward only.
            for k, group in keys.items():
                if len(group)>1:
                    self.conflicts.append(dict(t=t,key=k,tracks=sorted(group)))
                    for x in list(self.alias):
                        if self.alias[x]==k:
                            self.alias.pop(x)
        for k in list(self.seq):
            if t-self.seq[k][-1][0]>CFG['max_blind']+CFG['max_wait']:
                del self.seq[k]
                self.born.pop(k,None)
        for r in reports:
            k = r['track']
            z = items[r['frame'],r['j']]
            if k not in self.seq:
                self.seq[k] = deque(maxlen=CFG['window'])
                if r['n']==1 and k not in self.last:
                    self.born[k] = t
            elif t-self.seq[k][-1][0]>.5:
                self.seq[k].clear()
                self.born.pop(k,None)
            seq = self.seq[k]
            seq.append((t,[r['xyz'][0],r['xyz'][2]],z['dims'][0],r['code'],
                        tuple(z['suggest'][:3]),z['fit']==2,r['moving']))
            self.last[k] = t
            start = self.born.get(k)
            if start is None or t-start>CFG['max_wait'] or k in self.alias:
                continue
            if seq[0][0]!=start:
                # Preserve the original start for a delayed decision, not a sliding pseudo-birth.
                continue
            new = estimate(seq,False)
            if new:
                changed.append((k,new))
        busy = {self.alias.get(k,k) for k in active}
        for j,b in changed:
            for k,seq in self.seq.items():
                root = self.alias.get(k,k)
                if root in busy or k in self.retired or k in active:
                    continue
                if not self.lower < b['t']-seq[-1][0] <= CFG['max_blind']:
                    continue
                a = estimate(seq,True)
                if not a:
                    continue
                row = dict(t=t, old=k, new=j, public=root, before=a['t'], birth=b['t'],
                           delay_s=t-b['t'], **evaluate_pair(a,b,self.turn))
                self.log.append(row)
                if not row['reason']:
                    offered.append(row)
        for q in sorted(offered, key=lambda x:x['cost']):
            j,k,root = q['new'],q['old'],q['public']
            if root in busy or j in self.alias:
                q['reason']='claimed'
            elif any(w is not q and (w['new']==j or w['public']==root) and
                     w['cost']<=q['cost']+CFG['margin'] for w in offered):
                q['reason']='ambiguous'
            else:
                self.alias[j] = root
                self.retired.add(k)
                self.born.pop(j,None)
                busy.add(root)
                q['reason']='accept'
        ids = [self.alias.get(r['track'],r['track']) for r in reports]
        assert len(set(ids))==len(ids)
        return ids


class TurnCoast(Coast):
    """Optional standalone ledger for future simulations. Does not touch sealed runs."""
    def __init__(self, mode='turn', **kwargs):
        super().__init__(**kwargs)
        self.reconcile = Reconcile(mode)

    def update(self,t,items):
        rows = super().update(t,items)
        ids = self.reconcile.update(t,rows,{(x['frame'],x['j']):x for x in items})
        return [dict(r,track=k) for r,k in zip(rows,ids)]


def encode(x):
    return json.dumps(x,allow_nan=False,default=lambda value:value.tolist(),separators=(',',':'))


def seal(run,out):
    folder = BASE/run
    assert (folder/'exit').read_text().strip()=='0' and (folder/'closed.json').exists()
    coast = Coast()
    models = {key:Reconcile(key) for key in MODES}
    elapsed = defaultdict(list)
    file = out/(run+'_predictions.jsonl')
    detail = out/(run+'_gates.json')
    with file.open('x',encoding='utf8') as fp:
        for obs in records(folder/'events.jsonl'):
            t = obs['t']
            items = [x for v in obs['views'] for x in v['items']]
            assert all(not x.keys() & {'id','truth','instance','moving','matches','mask','code'} for x in items)
            data = {(x['frame'],x['j']):x for x in items}
            rows = coast.update(t,items)
            ids = {}
            for key,model in models.items():
                start = perf_counter_ns()
                ids[key] = model.update(t,rows,data)
                elapsed[key].append((perf_counter_ns()-start)/1e6)
            fp.write(encode(dict(t=t,reports=rows,ids=ids))+'\n')
    detail.write_text(encode({k:dict(offers=m.log,conflicts=m.conflicts,
                                    p95_extra_ms=np.percentile(elapsed[k],95))
                              for k,m in models.items()}),encoding='utf8')
    return {f.name:sha(f.read_bytes()) for f in (file,detail)}

def id_hits(samples,motion_ids,bank,arm):
    chosen = assign(bank.motion,sorted(motion_ids),sorted(bank.pred))
    return {(r['truth'],r['t']) for r in samples.values() if r['motion'] and
            chosen.get(r['truth'])==r[arm]}


def attach(run, mode, q, samples):
    old = samples[q['before'],q['old']]
    birth = samples[q['birth'],q['new']]
    current = samples[q['t'],q['new']]
    raw = {r['measurement'] for r in (old,birth,current)}
    located = {r['truth'] for r in (old,birth,current)}
    def state(s):
        return 'different' if len(s-{None})>1 else 'unknown' if None in s else 'same'
    return dict(run=run,arm=mode, **q, source_id=old['measurement'],birth_id=birth['measurement'],
                now_id=current['measurement'],measurement=state(raw),position=state(located),
                before_frame=old['frame'],before_j=old['j'],birth_frame=birth['frame'],birth_j=birth['j'],
                confirm_frame=current['frame'],confirm_j=current['j'])


def gaps(run,series,output):
    for i,ticks in series.items():
        seq = []
        for group in ticks.values():
            seq.append(min(group,key=lambda x:(bool(seq) and x['coast']!=seq[-1]['coast'],not x['motion'])))
        for j, r in enumerate(seq):
            if not j:
                continue
            p = seq[j-1]
            gap = r['t']-p['t']
            if gap<=2.25:
                continue
            period = []
            for x in seq[j:]:
                if x['t']-r['t']>CFG['max_wait'] or x['coast']!=r['coast']:
                    break
                period.append(x)
            for key in MODES:
                before = p['coast']==r['coast']
                wait = next((x['t']-r['t'] for x in period if x[key]==p[key]),None)
                after = wait is not None
                result = ('kept' if before else 'new') if after else ('lost' if before else 'miss')
                output['returns'].append(dict(run=run,arm=key,id=i,prior=p['t'],birth=r['t'],gap_s=gap,
                    long=gap>6,old=p['coast'],new=r['coast'],base_same=before,result=result,delay_s=wait))


def compare(run, out, digests, output):
    from robustness import evidence, make_arm, archive_compare
    folder = BASE/run
    cfg = read(folder/'plan.json')['config']
    for name,digest in digests.items():
        assert digest==sha((out/name).read_bytes())
    gates = read(out/(run+'_gates.json'))
    banks = {name:Arm(name) for name in ARMS}
    past = archive_compare(BASE/'CoastCheck',run,'coast')
    sensor = folder/'sensor'
    truth = None
    first, samples, series = {},{},defaultdict(dict)
    streams = (records(folder/'events.jsonl'),records(out/(run+'_predictions.jsonl')),
               records(sensor/'observations.jsonl'),records(sensor/'private'/'truth.jsonl'))
    for tick,(line,pred,obs,snap) in enumerate(zip_longest(*streams)):
        t = line['t']
        assert t==tick*.25==pred['t']==obs['t']==snap['t']
        pos,links,_ = evidence(sensor,cfg['side'],line,obs,snap)
        for i in links.values():
            if i:
                first.setdefault(i,t)
        labels = {i:(p['code'],p['moving']) for i,p in pos.items()}
        assert truth is None or labels==truth
        truth = labels
        rows = pred['reports']
        ids = dict(coast=[r['track'] for r in rows], **pred['ids'])
        for key in ARMS:
            assert len(ids[key])==len(rows)
            arm = make_arm(t,[dict(r,track=k) for r,k in zip(rows,ids[key])],cfg.get('filter'))
            banks[key].add(arm,links,pos,0)
            if key=='coast':
                if cfg.get('coast'):
                    assert all(line[x]==arm[x] for x in ('t','reports','announced'))
                if past:
                    ref = next(past[-1])
                    assert all(ref[x]==arm[x] for x in ('t','reports','announced'))
        for idx,r in enumerate(rows):
            i = links[r['frame'],r['j']]
            located = i if i and math.dist(r['xyz'],pos[i]['xyz'])<=3 else None
            sample = dict(t=t,frame=r['frame'],j=r['j'],measurement=i,truth=located,
                          motion=bool(located and pos[i]['moving'] and valid(r) and r['moving']),
                          **{a:ids[a][idx] for a in ARMS})
            samples[t,r['track']] = sample
            if i and pos[i]['moving']:
                series[i].setdefault(t,[]).append(sample)
    assert tick+1==4*cfg['seconds']
    if past:
        assert next(past[-1],None) is None
    gaps(run,series,output)
    moving = [i for i in truth if truth[i][1]]
    assert len(moving)==cfg['moving']
    base = None
    for mode,bank in banks.items():
        score,targets = bank.score(run,cfg,truth,first)
        for x in ('timing','p50_ms','p95_ms','max_ms'):
            del score[x]
        hits = id_hits(samples,moving,bank,mode)
        assert len(hits)==score['idtp']
        if mode=='coast':
            base,original,accepted = score.copy(),hits,targets
            external = BASE/'IdentityAudit03'/'scores.csv'
            check = 'unavailable'
            if external.exists():
                with external.open(encoding='utf-8-sig') as fp:
                    for ref in csv.DictReader(fp):
                        if ref['run']==run and ref['arm']=='coast':
                            assert all(ref[k]==('' if v is None else str(v)) for k,v in base.items())
                            check='pass'
            output['checks'].append(dict(run=run,live_steps=tick+1 if cfg.get('coast') else 0,
                                         coastcheck_steps=tick+1 if past else 0,identity03=check))
        assert score['pred']==base['pred'] and score['id_total']==base['id_total']
        for i in moving:
            b = {k for k in original if k[0]==i}
            v = {k for k in hits if k[0]==i}
            output['vehicles'].append(dict(run=run,arm=mode,id=i,coast_tp=len(b),tp=len(v),
                                           gained=len(v-b),lost=len(b-v),delta=len(v)-len(b)))
        for i,q in targets.items():
            if q['strict_joint']!=accepted[i]['strict_joint'] or q['strict_moving_joint']!=accepted[i]['strict_moving_joint']:
                output['changes'].append(dict(run=run,arm=mode,id=i,
                     before=accepted[i]['strict_joint'],after=q['strict_joint'],
                     moving_before=accepted[i]['strict_moving_joint'],moving_after=q['strict_moving_joint']))
        choices = gates.get(mode, {})
        audit = []
        for q in choices.get('offers',[]):
            detail = attach(run,mode,q,samples)
            output['offers'].append(detail)
            if q['reason']=='accept':
                audit.append(detail)
                output['joins'].append(detail)
        returns = [r for r in output['returns'] if r['run']==run and r['arm']==mode]
        if mode=='coast':
            returns = [dict(r,result='kept' if r['base_same'] else 'miss') for r in output['returns']
                       if r['run']==run and r['arm']=='turn']
        score.update(gained=len(hits-original),lost=len(original-hits),delta_tp=len(hits)-len(original),
                     delta_idf1=score['idf1']-base['idf1'] if score['idf1'] is not None else None,
                     joins=len(audit),same=sum(d['measurement']=='same' for d in audit),
                     wrong=sum(d['measurement']=='different' for d in audit),
                     unknown=sum(d['measurement']=='unknown' for d in audit),
                     conflicts=len(choices.get('conflicts',[])),extra_p95_ms=choices.get('p95_extra_ms'))
        for window,flag in [('long',True),('short',False)]:
            for outcome in ('kept','new','lost','miss'):
                score[window+'_'+outcome] = sum(r['result']==outcome and r['long']==flag for r in returns)
        output['scores'].append(score)
        print(run,mode,'IDTP',len(hits),'gain/loss',score['gained'],score['lost'],
              'joins',score['joins'],'wrong',score['wrong'],'mixed',score['mixed_tracks'],flush=True)


def main(out,runs):
    import cv2
    cv2.ocl.setUseOpenCL(False)
    cv2.setNumThreads(1)
    if not __debug__ or not runs or len(runs)!=len(set(runs)):
        raise ValueError('Unique closed runs and assertions required')
    here = Path(__file__).resolve().parent
    files = ('turn_test.py','coast.py','stable_ledger.py','tracks.py','refinement.py',
             'ledger_eval.py','robustness.py','ground/inspect_runs.py')
    plan = dict(config=CFG,modes=MODES,runs=runs,sha256={f:sha((here/f).read_bytes()) for f in files})
    (out/'frozen.json').write_text(encode(plan),encoding='utf8')
    predictions = {}
    for run in runs:
        assert Path(run).name==run and run not in ('.','..')
        predictions[run]=seal(run,out)
        print('sealed',run,flush=True)
    (out/'sealed.json').write_text(encode(predictions),encoding='utf8')
    output = defaultdict(list)
    for run in runs:
        compare(run,out,predictions[run],output)
    for name in ('scores','checks','vehicles','changes','offers','joins','returns'):
        write(out/(name+'.csv'),output[name])
    assert all(sha((here/f).read_bytes())==plan['sha256'][f] for f in files)


if __name__=='__main__':
    main(Path(sys.argv[1]),sys.argv[2:])
