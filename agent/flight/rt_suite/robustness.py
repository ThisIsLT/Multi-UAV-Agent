"""Reconstruct public identity links from unlabelled observations, then audit after sealing."""
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from itertools import zip_longest
from pathlib import Path

import cv2
import numpy as np

from coast import Coast
from stable_ledger import Stable
from tracks import sep
from ledger_eval import Arm, assign, valid
from ground.inspect_runs import BASE, majority, read, records, sha, verify_frame, write

HERE = Path(__file__).resolve().parent
ARMS = ('original', 'stable', 'coast')


def old_kind(cfg):
    return ('coast' if cfg.get('coast') else 'stable' if cfg.get('stable')
            else 'merge' if cfg.get('merge') else 'bank')


def gates(model, t, rows, history, aliases):
    """Independently replay the acceptance decisions using only live kinematics."""
    busy = {aliases.get(r['track'], r['track']) for r in rows}
    details, offers = {}, []
    for row in rows:
        if row['n'] != 1:
            continue
        j = row['track']
        a = model.all[j]
        for k, (stamp, x, vel, size, code) in history.items():
            gap = t-stamp
            travel, delta = sep(x, a.x), abs(a.appearance[0]-size)
            d = sep(x+gap*vel, a.x)
            cost = d+delta+(code != a.code)
            reasons = [reason for fail, reason in (
                (gap > 16, 'expired'), (k in busy, 'already_present'), (gap <= 6, 'too_recent'),
                (not 1.1*gap < travel < 5*gap, 'travel'),
                (delta > 1.3, 'size'), (d > 4.5+.32*gap, 'extrapolation'),
                (code not in a.w and d > 2.2, 'class')) if fail]
            details[k,j] = dict(public_id=k, new_track=j, source_s=stamp, gap_s=gap,
                                travel_m=round(travel, 4), drift_m=round(d, 4),
                                limit_m=round(4.5+.32*gap, 4), size_delta_m=round(delta, 4),
                                source_vote=code, new_vote=a.code, compatible=code in a.w,
                                cost=round(cost, 5), reason=reasons[0] if reasons else '',
                                all_failed='|'.join(reasons))
            if not reasons:
                offers.append((cost, k, j))
    picked = {}
    for cost, k, j in sorted(offers):
        if j in picked or k in busy:
            result = 'taken'
        elif any(abs(s-cost)<1 and (k==i or j==n) and (k,j)!=(i,n) for s,i,n in offers):
            result = 'ambiguous'
        else:
            picked[j] = k
            busy.add(k)
            result = 'accepted'
        details[k,j]['reason'] = result
    assert {**aliases, **picked} == model.alias, ('gate replay differs from coast.py', t)
    return list(details.values())


def short_gates(bank, rows, t):
    """Explain surviving unassigned newborns, for which both track states remain intact."""
    details = []
    if not bank.merge:
        return details
    for row in rows:
        if row['n'] != 1:
            continue
        new = bank.all[row['track']]
        for k, src in bank.retained.items():
            age = t-src.t
            if not 2.25<age<=6:
                continue
            d = sep(src.x+src.v*age,new.x)
            travel = sep(src.x,new.x)
            length = abs(src.appearance[0]-new.appearance[0])
            fail = [key for test,key in (
                (d>=5+.45*age,'extrapolation'), (not 1.1*age<travel<5*age,'travel'),
                (length>=1.25,'size'), (src.code not in new.w and d>2.5,'class')) if test]
            details.append(dict(old=k,new=row['track'],reason='|'.join(fail) or 'assignment',
                                age=age,drift=round(d,4),limit=round(5+.45*age,4),
                                size=round(length,4),compatible=src.code in new.w))
    return details


def seal(folder, out, cfg):
    base, coast = Stable(merge=cfg.get('merge', True)), Coast(merge=cfg.get('merge', True))
    with out.open('x', encoding='utf8') as output:
        for line in records(folder/'events.jsonl'):
            t = line['t']
            items = [x for v in line['views'] for x in v['items']]
            assert all(not {'id','mask','truth','instance','matches','moving','code'} & x.keys()
                       for x in items)
            history, aliases = dict(coast.history), dict(coast.alias)
            rows = base.update(t, [dict(z) for z in items])
            public = coast.update(t, [dict(z) for z in items])
            assert len(rows)==len(public)
            assert all(dict(r, track=q['track'])==q for r,q in zip(rows, public))
            data = dict(t=t, reports=rows, ids=[q['track'] for q in public],
                        gates=gates(coast,t,rows,history,aliases), short=short_gates(base,rows,t),
                        memory={k:v[0] for k,v in coast.history.items()})
            output.write(json.dumps(data, allow_nan=False, separators=(',',':'),
                                    default=lambda z:z.tolist())+'\n')
    return sha(out.read_bytes())


def make_arm(t, rows, wanted):
    return dict(t=t, reports=rows, announced=[r['track'] for r in rows if valid(r) and r['code']
                                              and (not wanted or r['code'] in wanted)])


def archive_compare(folder, run, arm):
    name = folder/(run+'_predictions.jsonl')
    if not name.exists():
        return None
    assert (folder/'exit').read_text().strip()=='0'
    rec = next(r for r in csv_rows(folder/'checks.csv') if r['run']==run)
    assert sha(name.read_bytes())==rec['predictions_sha256']
    return (folder.name, arm, records(name))


def csv_rows(file):
    with file.open(encoding='utf-8-sig',newline='') as fp:
        yield from csv.DictReader(fp)


def evidence(sensor, n, line, raw, snap):
    pos = {a['id']:a for a in snap['objects']}
    refs = {v['frame']:v for v in raw['views']}
    proofs = {v['frame']:v for v in snap['views']}
    assert refs.keys()==proofs.keys()=={v['frame'] for v in line['views']}
    links, visible = {}, set()
    for v in line['views']:
        key = v['frame']
        proof = proofs[key]
        data = (sensor/'private'/'masks'/(key+'.png')).read_bytes()
        mask = cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_UNCHANGED)
        assert mask.shape==(n,n) and sha(mask)==proof['mask']
        visible.update(map(int,np.flatnonzero(np.bincount(mask.ravel()))))
        for j,i in enumerate(verify_frame(v,proof,dict(mask=mask,side=n),refs[key],pos)):
            links[key,j] = i
    return pos, links, visible


def sample(row, public_id, t, links, pos):
    i = links[row['frame'],row['j']]
    error = math.dist(row['xyz'],pos[i]['xyz']) if i else math.inf
    return dict(t=t, frame=row['frame'], j=row['j'], stable=row['track'], coast=public_id,
                truth=i, located=i if error<=3. else None, code=row['code'], moving=row['moving'],
                xyz=row['xyz'], vel=row['vel'], gt=pos.get(i), valid=valid(row), count=row['n'], strong=row['strong'],
                speed=round(math.hypot(row['vel'][0], row['vel'][2]), 4))


def endpoint(s, prefix):
    return {prefix+'_'+key:s[key] for key in ('t','frame','j','stable','coast','truth','located','code')}


def compare(a,b):
    if not a or not b:
        return 'unknown'
    return 'same' if a==b else 'different'


def history_reason(source, t, stamp):
    if stamp is not None:
        if t-stamp>16:
            return 'expired'
        if t-stamp<=6:
            return 'too_recent'
    if source['count']<4:
        return 'under_four'
    if not source['moving']:
        return 'stationary'
    if not source['strong']:
        return 'weak'
    if not 1.6<source['speed']<5.:
        return 'speed'
    return 'memory_absent'


def drift(a, b):
    # Forensic decomposition on measured endpoint matches only; never sent to a ledger.
    if not a['gt'] or a['truth']!=b['truth']:
        return dict(ideal_cv_m=None, speed_error_mps=None, velocity_term_m=None,
                    start_error_m=None, end_error_m=None)
    dt = b['t']-a['t']
    x,y = a['gt'],b['gt']
    ideal = np.asarray(x['xyz'])+dt*np.asarray(x['vel'])
    velocity_error = sep(a['vel'],x['vel'])
    return dict(ideal_cv_m=round(sep(ideal,y['xyz']),4),speed_error_mps=round(velocity_error,4),
                velocity_term_m=round(dt*velocity_error,4),
                start_error_m=round(sep(a['xyz'],x['xyz']),4),end_error_m=round(sep(b['xyz'],y['xyz']),4))


def trace(run, snap, samples, state, logs, moving):
    t = snap['t']
    prior, history, last, memory = state
    short = {(w['old'],w['new']):w for w in snap['short']}
    by_key = {(w['public_id'], w['new_track']):w for w in snap['gates']}
    by_id = defaultdict(list)
    for s in samples:
        if s['truth']:
            by_id[s['truth']].append(s)
    for w in snap['gates']:
        if w['reason'] in ('too_recent','already_present','expired'):
            continue
        k, j = w['public_id'], w['new_track']
        a = history[w['source_s'],k]
        b = next(s for s in samples if s['stable']==j)
        logs['offers'].append(dict(run=run,t=t, **w, source_truth=a['truth'], new_truth=b['truth'],
                                    same=compare(a['truth'],b['truth']), **drift(a,b)))
        if w['reason'] == 'accepted':
            assert b['coast']==k and b['count']==1
            prev = last[k]
            logs['joins'].append(dict(run=run,t=t, **w, **endpoint(a,'source'), **endpoint(prev,'last'),
                                      **endpoint(b,'new'), actual_gap_s=t-prev['t'],
                                      source_pair=compare(a['truth'],b['truth']),
                                      last_pair=compare(prev['truth'],b['truth']),
                                      located_pair=compare(a['located'],b['located'])))
    for i, group in by_id.items():
        if i not in moving:
            continue
        if i in prior:
            s0 = prior[i]
            k = s0['coast']
            dt = t-s0['t']
            s = min(group,key=lambda x:(x['coast']!=k,x['stable']!=s0['stable'],not x['valid']))
            if dt>.25 or s0['stable']!=s['stable']:
                detail = by_key.get((k,s['stable']))
                if s0['stable']==s['stable']:
                    why = 'stable_retained'
                elif s['coast']==k:
                    why = 'coast_retained'
                elif s['count']!=1:
                    why = 'not_new'
                elif detail:
                    why = detail['reason']
                else:
                    why = history_reason(s0,t,memory.get(k))
                earlier = short.get((s0['stable'],s['stable']),{})
                logs['returns'].append(dict(run=run,id=i, **endpoint(s0,'prev'), **endpoint(s,'next'),
                                            gap_s=dt, selected_same=s['coast']==k,
                                            outcome=why, memory_s=memory.get(k),
                                            rejected=detail['all_failed'] if detail else '',
                                            alternatives=len(group), prev_count=s0['count'],
                                            prev_strong=s0['strong'], prev_moving=s0['moving'],
                                            merge_rejected=earlier.get('reason'),
                                            merge_drift_m=earlier.get('drift'),
                                            merge_limit_m=earlier.get('limit'), merge_size=earlier.get('size'),
                                            **drift(s0,s)))
        else:
            s = max(group,key=lambda x:x['valid'])
        prior[i] = s
    for s in samples:
        k = s['coast']
        history[t,k] = last[k] = s
        logs['samples'][s['stable']].append(s)
        if not s['moving'] and s['count']>=4:
            memory.pop(k,None)
    for k,stamp in snap['memory'].items():
        memory[int(k)] = stamp

def classify(vehicles, visible, detected, samples):
    by_id = defaultdict(list)
    for s in samples:
        by_id[s['truth']].append(s)
    for i, counts in vehicles.items():
        present = by_id[i]
        loc = [s for s in present if s['located']]
        ok = [s for s in loc if s['valid']]
        if i not in visible:
            reason = 'invisible'
        elif i not in detected:
            reason = 'no_measurement'
        elif not present:
            reason = 'not_selected'
        elif not loc:
            reason = 'position'
        elif not ok:
            reason = 'quality'
        elif not any(s['moving'] for s in ok):
            reason = 'not_moving'
        else:
            reason = 'supported'
        counts[reason] += 1


def summarize(run, logs, vehicles, banks, truth, out):
    segments = {}
    for tr, seq in logs['samples'].items():
        ids = Counter(s['truth'] for s in seq if s['truth'])
        winner, count, _ = majority(s['truth'] for s in seq if s['truth'])
        strict = winner if count*2>len(seq) else None
        segments[tr] = dict(run=run,stable=tr,coast=seq[0]['coast'],first_s=seq[0]['t'],
                            last_s=seq[-1]['t'],frames=len(seq),owner=strict,mixed=len(ids)>1,
                            unmatched=len(seq)-sum(ids.values()),counts=json.dumps(ids,sort_keys=True))
    out['segments'].extend(segments.values())
    for w in logs['joins']:
        a,b = segments[w['source_stable']],segments[w['new_stable']]
        w.update(source_owner=a['owner'], new_owner=b['owner'],
                 owner_pair=compare(a['owner'],b['owner']), either_mixed=a['mixed'] or b['mixed'])
    for name in ('joins','offers','returns'):
        out[name].extend(logs[name])
    moving = sorted(vehicles)
    mappings = {name:assign(bank.motion,moving,sorted(bank.pred)) for name,bank in banks.items()}
    for i in moving:
        diag = vehicles[i]
        row = dict(run=run,id=i,code=truth[i][0], **{k:diag[k] for k in (
                   'invisible','no_measurement','not_selected','position','quality','not_moving','supported')})
        for name in ARMS:
            j = mappings[name].get(i)
            row[name+'_id'] = j
            row[name+'_tp'] = banks[name].motion[i,j]
        row['delta_tp'] = row['coast_tp']-row['stable_tp']
        row['stable_fragmented'] = row['supported']-row['stable_tp']
        row['coast_fragmented'] = row['supported']-row['coast_tp']
        assert 0 <= row['coast_tp'] <= row['supported'] and row['stable_fragmented']>=0
        out['vehicles'].append(row)


def verify_scores(run, results, targets, out):
    for name in ('StrictFinal','ContinuityStrict','StrictAll','DistanceStrict','StrictStable',
                 'LongReference','CoastCheck'):
        ref = BASE/name
        if not (ref/'scores.csv').exists():
            continue
        expected = [x for x in csv_rows(ref/'scores.csv') if x['run']==run]
        if not expected:
            continue
        assert (ref/'exit').read_text().strip()=='0'
        for x in expected:
            arm = x.get('arm','original')
            if name=='CoastCheck' and arm=='stable':
                arm = 'coast'
            computed = results[arm]
            common = sorted(set(x) & set(computed) - {'arm'})
            failed = [k for k in common if x[k] != ('' if computed[k] is None else str(computed[k]))]
            nrows = 0
            if 'arm' not in x:
                by_id = {int(r['id']):r for r in csv_rows(ref/'targets.csv') if r['run']==run}
                nrows = len(by_id)
                if set(by_id)!=set(targets):
                    failed.append('target_set')
                for i,r in targets.items():
                    for key in ('strict_track','strict_code','strict_joint','strict_moving_joint'):
                        val = '' if r[key] is None else str(r[key])
                        if by_id.get(i,{}).get(key)!=val:
                            failed.append(str(i)+'/'+key)
            out['checks'].append(dict(run=run,reference=name,arm=arm,fields=len(common),
                                      target_rows=nrows,status='FAIL' if failed else 'PASS',
                                      differences='|'.join(failed)))


def judge(run, saved, cfg, digest, out):
    assert sha(saved.read_bytes())==digest
    f = BASE/run
    sensor = f/'sensor'
    wanted = set(cfg.get('filter') or ())
    archives = [z for z in [archive_compare(BASE/'LongReference',run,'stable'),
                            archive_compare(BASE/'CoastCheck',run,'coast')] if z]
    banks = {key:Arm(key) for key in ARMS}
    truth, first = None, {}
    logs = dict(joins=[],offers=[],returns=[],samples=defaultdict(list))
    state = ({},{},{},{})
    same = old_kind(cfg)
    checks = Counter()
    streams = (records(f/'events.jsonl'), records(saved), records(sensor/'observations.jsonl'),
               records(sensor/'private'/'truth.jsonl'))
    for tick,(line,replay,raw,snap) in enumerate(zip_longest(*streams)):
        t = line['t']
        assert tick*.25==t==raw['t']==replay['t']==snap['t']
        assert len(line['views'])==cfg['n']
        pos, links, visible = evidence(sensor, cfg['side'], line, raw, snap)
        labels = {i:(p['code'],p['moving']) for i,p in pos.items()}
        if truth is None:
            truth = labels
            vehicles = {i:Counter() for i,(_,m) in truth.items() if m}
            assert len(vehicles)==cfg['moving']
        assert labels==truth
        detected = {i for i in links.values() if i}
        for i in detected:
            first.setdefault(i,t)
        stable = replay['reports']
        public = [dict(r,track=k) for r,k in zip(stable,replay['ids'])]
        arms = dict(original=line,stable=make_arm(t,stable,wanted),coast=make_arm(t,public,wanted))
        for name,bank in banks.items():
            bank.add(arms[name],links,pos,0)
        if same in ('stable','coast'):
            assert all(line[k]==arms[same][k] for k in ('reports','announced')), (run,t,same)
            checks['live_'+same]+=1
        for name,mode,reader in archives:
            past = next(reader)
            assert all(past[k]==arms[mode][k] for k in ('t','reports','announced')), (run,t,name)
            checks[name+'_'+mode]+=1
        samples = [sample(r,k,t,links,pos) for r,k in zip(stable,replay['ids'])]
        trace(run,replay,samples,state,logs,vehicles)
        classify(vehicles,visible,detected,samples)
    ticks = tick+1
    assert ticks==cfg['seconds']*4
    for _,_,reader in archives:
        assert next(reader,None) is None
    results = {}
    for key,bank in banks.items():
        score,per_id = bank.score(run,cfg,truth,first)
        for k in ('timing','p50_ms','p95_ms','max_ms'):
            del score[k]
        if key=='original':
            targets = per_id
        results[key] = score
        out['scores'].append(score)
    verify_scores(run,results,targets,out)
    summarize(run,logs,vehicles,banks,truth,out)
    for key in ARMS:
        assert results[key]['idtp']==sum(r[key+'_tp'] for r in out['vehicles'] if r['run']==run)
    for field in ('pred','id_total','ticks'):
        assert results['stable'][field]==results['coast'][field]
    joins = logs['joins']
    missed = [r for r in logs['returns'] if r['gap_s']>6 and not r['selected_same']]
    return dict(run=run,seed=cfg['seed'],live=same,ticks=ticks,sha256=digest,
                exact_reproduction_ticks=checks,joins=len(joins),
                **{field:Counter(r[field] for r in joins) for field in (
                   'source_pair','last_pair','located_pair','owner_pair')},
                either_mixed=sum(r['either_mixed'] for r in joins),
                long_missed=Counter(r['outcome'] for r in missed),
                long_returns=Counter(r['outcome'] for r in logs['returns'] if r['gap_s']>6),
                changes=Counter(r['outcome'] for r in logs['returns'] if not r['selected_same']),
                delta_tp=results['coast']['idtp']-results['stable']['idtp'],
                delta_idf1=(results['coast']['idf1'] or 0)-(results['stable']['idf1'] or 0))


def main(out, runs):
    if not __debug__ or not runs or len(runs)!=len(set(runs)):
        raise ValueError('Supply distinct run names and enable Python assertions')
    cv2.ocl.setUseOpenCL(False)
    cv2.setNumThreads(1)
    sealed = {}
    for run in runs:
        assert Path(run).name==run and run not in ('.','..')
        folder = BASE/run
        assert (folder/'exit').read_text().strip()=='0' and (folder/'closed.json').is_file()
        cfg = read(folder/'plan.json')['config']
        dest = out/(run+'_sealed.jsonl')
        sealed[run] = dest,cfg,seal(folder,dest,cfg)
        print('sealed',run,sealed[run][-1],flush=True)
    data = defaultdict(list)
    summary = []
    for run in runs:
        summary.append(judge(run,*sealed[run],data))
        print(json.dumps(summary[-1]),flush=True)
    for key in ('scores','checks','joins','returns','vehicles','segments','offers'):
        write(out/(key+'.csv'),data[key])
    info = dict(runs=summary,source_sha={f:sha((HERE/f).read_bytes()) for f in (
                'robustness.py','coast.py','stable_ledger.py','refinement.py','tracks.py',
                'ledger_eval.py','ground/inspect_runs.py')})
    (out/'summary.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    if any(r['status']!='PASS' for r in data['checks']):
        raise AssertionError('See checks.csv for archived reference differences')


if __name__=='__main__':
    main(Path(sys.argv[1]),sys.argv[2:])
