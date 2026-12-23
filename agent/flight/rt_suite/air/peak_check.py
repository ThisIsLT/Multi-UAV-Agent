"""CPU-only frozen replay of AirQ2's blue-team associations.

Optional comparison of two archived flight directories.
No controller changes on import. install() is opt-in for a separate flight.
"""
from bootstrap import LEGACY, OUT
from agents import Pilot, xyz
import hashlib
import json
import sys
from collections import defaultdict
from time import perf_counter
import numpy as np

ORIGINAL = Pilot.ingest
BASE_SHA = '1d70025c8365ae5a436215871198b3b128671fc6da09a1ef74642d65abf31bdb'


class Candidates:
    """Restrict only items() iteration. Keep original exact distance and tie rules."""
    def __init__(self, memory, items, stamp):
        self.memory = memory
        self.keys = list(memory)
        tracks = list(memory.values())
        age = stamp - np.asarray([m['t'] for m in tracks])
        gate = 1.15 + np.minimum(age*5., age*age*1.8 + age*1.6)
        centers = np.asarray([m['p'] for m in tracks]) + age[:, None]*np.asarray([m['v'] for m in tracks])
        obs = np.asarray([w['xyz'] for w in items], dtype=float)
        # A generous tolerance at kilometre scale protects both tied distances
        # and gate boundaries against reduction-order changes in float64.
        delta = obs[:, None, :] - centers[None, :, :]
        dist = np.sqrt(np.einsum('ijk,ijk->ij', delta, delta))
        dist[:,(age<0)|(age>7)] = np.inf
        self.strict = np.where(dist<gate-1.e-8,dist,np.inf)
        self.maybe = np.where(dist<=gate+1.e-8,dist,np.inf)
        self.rows = iter(zip(self.strict,self.maybe))
        self.index = {key:i for i,key in enumerate(self.keys)}

    def items(self):
        # Each consumed/updated/created key is in Pilot.ingest's taken set.
        # Therefore a key that could still match must be unchanged since entry.
        strict, maybe = next(self.rows)
        # Only a guaranteed in-gate match can rule out more distant tracks.
        # With no such match, forward all candidates within tolerance.
        bound = min(float(strict.min())+1.e-8, 1.e10)
        for i in np.flatnonzero(maybe<=bound):
            key = self.keys[i]
            yield key, self.memory[key]

    def __getitem__(self, key):
        # The verified original reads memory[key] exactly when consuming
        # the winning link, including same-stamp matches with no assignment.
        self.strict[:, self.index[key]] = np.inf
        self.maybe[:, self.index[key]] = np.inf
        return self.memory[key]

    def __setitem__(self, key, value):
        self.memory[key] = value


def ingest(self, items, stamp, src, seq=0):
    # Blue agents have no 'finished' filter. Otherwise the number of calls to
    # memory.items() need not equal len(items), so use the scalar implementation.
    memory = self.memory
    work = len(items)*len(memory)
    if not self.team or self.finished or work<48 or work>200000:
        return ORIGINAL(self, items, stamp, src, seq)
    self.memory = Candidates(memory, items, stamp)
    try:
        return ORIGINAL(self, items, stamp, src, seq)
    finally:
        self.memory = memory


def install():
    if hashlib.sha256((LEGACY/'agents.py').read_text(encoding='utf8').encode('utf8')).hexdigest()!=BASE_SHA:
        raise RuntimeError('Recheck the association loop before applying candidate filtering')
    Pilot.ingest = ingest


START, END = 1600, 1760


def inputs(source):
    own, received = defaultdict(list), defaultdict(list)
    alerts = {}
    with (source/'wire.jsonl').open('rb') as f:
        for line in f:
            if b'"kind":"alert"' not in line:
                continue
            q = json.loads(line)
            k = int(q['t']*4)
            if k>END:
                break
            own[k].append(q)
            alerts[q['seq']] = q
    with (source/'delivery.jsonl').open('rb') as f:
        for line in f:
            d = json.loads(line)
            k = int(d['consumed_at']*4)
            if k>END:
                break
            if d['seq'] in alerts:
                received[k].append((alerts[d['seq']], d['targets']))
    return own, received


def archived(source):
    # Ground-truth aircraft positions are used only for offline error diagnostics.
    timing = [json.loads(line) for line in (source/'timing.jsonl').read_bytes().splitlines()]
    poses, considered, fronts = {}, {}, {}
    for filename, stride, slot, out in [('tracks',5,0,poses), ('frames',128,90,fronts)]:
        with (source/(filename+'.jsonl')).open('rb') as f:
            for index, line in enumerate(f):
                k, j = divmod(index, stride)
                if k>END:
                    break
                if k>=START and j==slot:
                    q = json.loads(line)
                    assert q['t']==k*.25
                    out[k] = q['planes'] if filename=='tracks' else q
    with (source/'actions.jsonl').open('rb') as f:
        for index, line in enumerate(f):
            k, j = divmod(index, 64)
            if k>END:
                break
            if k>=START and j>=16:
                q = json.loads(line)
                if 'blue_path' in q:
                    assert q['blue_path']['n']==len(q['considered'])
                    considered[k,j] = q['considered']
    return timing, poses, considered, fronts


def equal(a, b):
    assert a.seq==b.seq and list(a.memory)==list(b.memory)
    for key, m in a.memory.items():
        n = b.memory[key]
        assert m.keys()==n.keys()
        for name, v in m.items():
            assert np.array_equal(v,n[name]) if isinstance(v,np.ndarray) else v==n[name]


def validate(a, t, pose, expected):
    # Verify the ordered track list consumed by spacing_route in archived actions.
    active = []
    for k, m in a.memory.items():
        age = t-m['t']
        if age<3.5:
            x = m['p'] + min(2.25,age)*m['v']
            delta = xyz(pose['pos'])-x
            d = float(np.sqrt(delta@delta))
            active.append((d+10*age, (k, m['source'],m['frame'],m['seq'],age,round(d,2))))
    actual = [q[1] for q in sorted(active,key=lambda q:q[0])]
    logged = [tuple(u[v] for v in ('key','source','frame','seq','age','d')) for u in expected]
    assert actual==logged, (a.i,t,actual[:3],logged[:3],len(actual),len(logged))


def replay(source, dest):
    assert hashlib.sha256((LEGACY/'agents.py').read_text(encoding='utf8').encode('utf8')).hexdigest()==BASE_SHA
    assert json.loads((source/'sources.json').read_bytes())['flight16x48/agents.py']==BASE_SHA
    cfg = json.loads((source/'config.json').read_bytes())
    own, received = inputs(source)
    timing, poses, considered, fronts = archived(source)
    print('Loaded frozen alerts, receipt ledger and flight evidence',flush=True)
    crew = {i:Pilot(i,cfg,None) for i in range(16,64)}
    twins = {i:Pilot(i,cfg,None) for i in crew}
    rows = []
    checked = observations = 0
    for k in range(END+1):
        t = k*.25
        scores = defaultdict(float)
        def apply(i, q, seq):
            nonlocal observations
            arguments = q['data']['items'], q['data']['shot'], q['i'], seq
            a,b = crew[i],twins[i]
            if k<START:
                ORIGINAL(a,*arguments)
                return
            label = 'u45_remote' if q['i']==45 and seq else 'u45_self' if q['i']==45 else 'other'
            scores[label+'_items'] += len(arguments[0])
            scores[label+'_calls'] += 1
            calls = [(ORIGINAL,a,'old'),(ingest,b,'new')]
            if (i+k)%2:
                calls.reverse()
            for fn,agent,tag in calls:
                start = perf_counter()
                fn(agent,*arguments)
                scores[label+'_'+tag+'_ms'] += (perf_counter()-start)*1000
            observations += len(arguments[0])
        if k==START:
            import copy
            twins = copy.deepcopy(crew)
        for q, targets in received[k]:
            for i in targets:
                apply(i,q,q['seq'])
        for group in ([crew] if k<START else [crew,twins]):
            for a in group.values():
                a.memory = {key:m for key,m in a.memory.items() if t-m['t']<8}
        for q in own[k]:
            apply(q['i'],q,0)
        if k<START:
            continue
        tracks = 0
        for i,a in crew.items():
            if (k,i) in considered:
                equal(a,twins[i])
                validate(a,t,poses[k][i],considered[k,i])
                tracks += len(considered[k,i])
                checked += 1
        f = fronts[k]
        assert f['i']==45 and f['cam']=='front'
        detections = f['detections']
        xyzs = np.array([d['xyz'] for d in detections]).reshape(-1,3)
        pursuers = np.array([a['pos'] for a in poses[k][:16]])
        errors = np.linalg.norm(xyzs[:,None]-pursuers,axis=-1).min(axis=1)
        lo, hi = np.array(cfg['bounds'][::2]), np.array(cfg['bounds'][1::2])
        fields = ('control_ms','service_ms','sensor_ms','deadline_late_ms','physics_ms','observations')
        row = dict(k=k, t=t, tracks=tracks, u45_front=len(detections),
                   outside=int(((xyzs<lo)|(xyzs>hi)).any(axis=1).sum()),
                   outside_1m=int(((xyzs<lo-1)|(xyzs>hi+1)).any(axis=1).sum()),
                   within_1m=int((errors<=1).sum()),
                   min_error_m=float(errors.min()) if len(errors) else None,
                   **{key:timing[k][key] for key in fields}, **scores)
        for tag in ('old','new'):
            row[tag+'_ms'] = sum(row.get(label+'_'+tag+'_ms',0) for label in ('u45_remote','u45_self','other'))
        rows.append(row)
        if k%20==0:
            print(k, 'tracks', tracks, 'old/new ms',round(row['old_ms'],2),round(row['new_ms'],2), flush=True)
    summary = {}
    for a,b in ((1600,1650),(1650,1678),(1678,1723),(1723,1740),(1740,1761)):
        subset = [d for d in rows if a<=d['k']<b]
        agg = {key:float(np.mean([d.get(key,0) for d in subset])) for key in (
            'tracks','control_ms','sensor_ms','service_ms','physics_ms','old_ms','new_ms',
            'u45_remote_old_ms','u45_remote_new_ms','u45_self_old_ms','u45_self_new_ms')}
        for key in ('u45_front','outside','outside_1m','within_1m','u45_remote_calls','u45_remote_items'):
            agg[key] = int(sum(d.get(key,0) for d in subset))
        summary[f'{a}..{b-1}'] = agg
    meta = dict(source=source.name, code=hashlib.sha256(open(__file__,'rb').read()).hexdigest(),
                base_sha=BASE_SHA, validated_agent_frames=checked, item_applications=observations,
                scope='CPU-only paired blue Pilot.ingest, pre-deduplicated own items and delivered alerts. No flight, empty messages, image processing or action replay.',
                summary=summary, rows=rows)
    (dest/'peak.json').write_text(json.dumps(meta,indent=1),encoding='utf8')
    print('validated',checked,observations,summary,flush=True)


if __name__=='__main__':
    replay(OUT/(sys.argv[2] if len(sys.argv)>2 else 'AirQ2'),OUT/sys.argv[1])
