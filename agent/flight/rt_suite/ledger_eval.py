"""Offline paired report-ledger replay. Predictions are sealed before the first label read."""
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from itertools import zip_longest
from pathlib import Path
from time import perf_counter_ns

import numpy as np
from scipy.optimize import linear_sum_assignment

from ground.inspect_runs import BASE, majority, read, records, sha, verify_frame, write


def valid(r):
    return r['n'] >= 2 and r['q'] >= .35 and r.get('strong', 1) > 0


def predict(folder, dest):
    from stable_ledger import Stable
    bank = Stable(merge=True)
    wanted = set(read(folder/'plan.json')['config'].get('filter') or ())
    with dest.open('x', encoding='utf8') as fp:
        for line in records(folder/'events.jsonl'):
            t = line['t']
            items = [item for view in line['views'] for item in view['items']]
            start = perf_counter_ns()
            rows = bank.update(t, items)
            ms = (perf_counter_ns()-start)/1e6
            announced = [r['track'] for r in rows if valid(r) and r['code']
                         and (not wanted or r['code'] in wanted)]
            fp.write(json.dumps(dict(t=t, reports=rows, announced=announced, update_ms=ms),
                                separators=(',', ':'), allow_nan=False, default=lambda v:v.tolist())+'\n')
    return sha(dest.read_bytes())


def assign(edges, ids, tracks):
    if not ids or not tracks:
        return {}
    cost = np.asarray([[edges[i, j] for j in tracks] for i in ids], int)
    return {ids[i]: tracks[j] for i, j in zip(*linear_sum_assignment(-cost)) if cost[i, j]}


class Arm:
    def __init__(self, name):
        self.name = name
        self.ann = defaultdict(list)
        self.motion = Counter()
        self.pred = Counter()
        self.ms = []

    def add(self, row, links, pos, ms):
        self.ms.append(ms)
        official = set(row['announced'])
        reports = row['reports']
        keys = {r['track'] for r in reports}
        assert len(keys) == len(reports) and official <= keys
        for r in reports:
            tr = r['track']
            i = links[r['frame'], r['j']]
            if i and math.dist(r['xyz'], pos[i]['xyz']) > 3:
                i = None
            if tr in official:
                self.ann[tr].append((i, r['code'], r['moving'], row['t']))
            if valid(r) and r['moving']:
                self.pred[tr] += 1
                if i and pos[i]['moving']:
                    self.motion[i, tr] += 1

    def score(self, run, cfg, truth, first):
        ids = sorted(truth)
        moving = [i for i in ids if truth[i][1]]
        tracks = sorted(self.ann)
        strict_edges = Counter()
        owners = []
        false = mixed = 0
        for tr in tracks:
            samples = self.ann[tr]
            matched = [x[0] for x in samples if x[0]]
            owner, count, _ = majority(matched)
            mixed += int(len(set(matched)) > 1)
            if not owner or count*2 < len(samples):
                false += 1
            else:
                owners.append(owner)
            if owner and count*2 > len(samples):
                strict_edges[owner, tr] = count
        pairs = assign(strict_edges, ids, tracks)
        keep = set(cfg.get('filter') or ())
        targets = {}
        for i in ids:
            c, m = truth[i]
            if keep and c not in keep:
                continue
            tr = pairs.get(i)
            rows = self.ann.get(tr, [])
            vote = majority(x[1] for x in rows)[0]
            joint = bool(tr and vote == c)
            hits = [x for x in rows if x[0] == i and x[1] == c]
            motion = joint and m and any(x[2] for x in hits)
            success = hits[0][3] if joint and hits else None
            targets[i] = dict(strict_track=tr, strict_code=vote, strict_joint=joint,
                              strict_moving_joint=motion, first_correct_s=success,
                              delay_s=success-first[i] if success is not None else None)
        motion_pairs = assign(self.motion, moving, sorted(self.pred))
        tp = sum(self.motion[i, j] for i, j in motion_pairs.items())
        total = len(moving)*len(self.ms)
        pred = sum(self.pred.values())
        times = [v['delay_s'] for v in targets.values() if v['delay_s'] is not None]
        result = dict(run=run, arm=self.name, seed=cfg['seed'], ticks=len(self.ms), tasks=len(targets),
                      moving=sum(i in targets for i in moving), tracks=len(tracks), false_tracks=false,
                      duplicates=len(owners)-len(set(owners)), mixed_tracks=mixed,
                      strict=sum(v['strict_joint'] for v in targets.values()),
                      strict_motion=sum(v['strict_moving_joint'] for v in targets.values()),
                      idtp=tp, pred=pred, id_total=total, idf1=2*tp/(pred+total) if pred+total else None,
                      delay_n=len(times), delay_p50_s=np.median(times) if times else None,
                      delay_p95_s=np.percentile(times, 95) if times else None,
                      timing='aggregation_s' if self.name=='original' else 'Stable.update',
                      p50_ms=np.median(self.ms), p95_ms=np.percentile(self.ms, 95), max_ms=max(self.ms))
        return result, targets


def evaluate(run, dest, digest):
    import cv2
    cv2.ocl.setUseOpenCL(False)
    cv2.setNumThreads(1)
    assert sha(dest.read_bytes()) == digest
    f = BASE/run
    sensor = f/'sensor'
    priv = sensor/'private'
    cfg = read(f/'plan.json')['config']
    side = cfg['side']
    old, new = Arm('original'), Arm('stable')
    first = {}
    truth = None
    streams = (records(f/'events.jsonl'), records(dest), records(sensor/'observations.jsonl'),
               records(priv/'truth.jsonl'), read(f/'timing.json'))
    for k, (line, replay, raw, snap, timing) in enumerate(zip_longest(*streams)):
        assert k*.25 == line['t'] == replay['t'] == raw['t'] == snap['t']
        pos = {a['id']: a for a in snap['objects']}
        labels = {i: (a['code'], a['moving']) for i, a in pos.items()}
        assert truth is None or truth == labels
        truth = labels
        refs = {v['frame']: v for v in raw['views']}
        proofs = {v['frame']: v for v in snap['views']}
        assert len(refs) == len(proofs) == len(line['views']) == cfg['n']
        links = {}
        for v in line['views']:
            key = v['frame']
            proof, ref = proofs[key], refs[key]
            assert len(v['items']) == len(ref['items'])
            if not v['items']:
                continue
            data = (priv/'masks'/(key+'.png')).read_bytes()
            mask = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
            assert mask.shape == (side, side) and sha(mask) == proof['mask']
            for j, i in enumerate(verify_frame(v, proof, dict(mask=mask, side=side), ref, pos)):
                links[key, j] = i
                if i:
                    first.setdefault(i, line['t'])
        old.add(line, links, pos, timing['aggregation_s']*1000)
        new.add(replay, links, pos, replay['update_ms'])
    assert len(old.ms) == cfg['seconds']*4 and sum(v[1] for v in truth.values()) == cfg['moving']
    a, left = old.score(run, cfg, truth, first)
    b, right = new.score(run, cfg, truth, first)
    rows = []
    for i, x in left.items():
        y = right[i]
        rows.append(dict(run=run, id=i, code=truth[i][0], moving=truth[i][1], first_seen_s=first.get(i),
                         **{'original_'+k:v for k,v in x.items()}, **{'stable_'+k:v for k,v in y.items()},
                         delta=int(y['strict_joint'])-int(x['strict_joint']),
                         motion_delta=int(y['strict_moving_joint'])-int(x['strict_moving_joint'])))
    return a, b, rows


def load_csv(name):
    rows=[]
    for sub in ['StrictAll','DistanceStrict','StrictFinal','StrictStable','ContinuityStrict']:
        if not (BASE/sub/'exit').exists():continue
        assert (BASE/sub/'exit').read_text().strip()=='0'
        with (BASE/sub/name).open(encoding='utf-8-sig',newline='') as fp:
            rows.extend(csv.DictReader(fp))
    return rows


def main(out, names):
    if not __debug__ or not names or len(set(names)) != len(names):
        raise ValueError('Supply distinct run names and keep Python assertions enabled')
    sealed = {}
    for run in names:
        assert Path(run).name == run and run not in ('.', '..')
        folder = BASE/run
        assert (folder/'exit').read_text().strip() == '0' and read(folder/'closed.json')
        dest = out/(run+'_predictions.jsonl')
        sealed[run] = dest, predict(folder, dest)
    ref = {x['run']:x for x in load_csv('scores.csv')}
    by_target = {(x['run'], int(x['id'])):x for x in load_csv('targets.csv')}
    scores, targets, checks, paired = [], [], [], []
    for run in names:
        a, b, rows = evaluate(run, *sealed[run])
        scores.extend((a, b))
        targets.extend(rows)
        differences = []
        if run in ref:
            for k in a.keys() & ref[run].keys():
                if str(a[k]) != ref[run][k]:
                    differences.append(k)
            if {i for r, i in by_target if r == run} != {r['id'] for r in rows}:
                differences.append('target_ids')
            for r in rows:
                expected = by_target.get((run, r['id']), {})
                for key in ('strict_track','strict_code','strict_joint','strict_moving_joint'):
                    value = r['original_'+key]
                    if ('' if value is None else str(value)) != expected.get(key):
                        differences.append(str(r['id'])+'/'+key)
        state = 'MISSING' if run not in ref else 'FAIL' if differences else 'PASS'
        checks.append(dict(run=run, StrictAll=state, differences=' '.join(sorted(differences)),
                           predictions_sha256=sealed[run][1]))
        pair = dict(run=run, StrictAll=state, gains=sum(x['delta']==1 for x in rows),
                    losses=sum(x['delta']==-1 for x in rows),
                    motion_gains=sum(x['motion_delta']==1 for x in rows),
                    motion_losses=sum(x['motion_delta']==-1 for x in rows))
        for key in ('strict','strict_motion','false_tracks','duplicates','mixed_tracks','tracks','idf1'):
            pair['delta_'+key] = b[key]-a[key] if None not in (a[key], b[key]) else None
        paired.append(pair)
        print(pair, flush=True)
    for file, data in [('scores',scores), ('targets',targets), ('paired',paired), ('checks',checks)]:
        write(out/(file+'.csv'), data)
    if any(x['StrictAll'] == 'FAIL' for x in checks):
        raise RuntimeError('StrictAll mismatch; see checks.csv')


if __name__ == '__main__':
    main(Path(sys.argv[1]), sys.argv[2:])
