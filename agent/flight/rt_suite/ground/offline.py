"""Independent post-close evaluation. Validate frame provenance and visible instance correspondence."""
import json,hashlib,math,cv2,sys
from pathlib import Path
from itertools import zip_longest
from collections import Counter
import numpy as np
from .pipe import encode

def evaluate(root):
    root=Path(root)
    cfg=json.loads((root/'sensor.json').read_bytes())
    closed=json.loads((root/'closed.json').read_bytes())
    assert closed['closed'] and (root/'private'/'closed').read_text()=='ok'
    frames={};count=Counter();seen=set();matched=set();correct=set();moving=set()
    n=cfg['side'];errors=[]
    with (root/'observations.jsonl').open('rb') as f,(root/'private'/'truth.jsonl').open('rb') as g:
        for k,(s,p) in enumerate(zip_longest(f,g)):
            a=json.loads(s);b=json.loads(p);assert a['t']==b['t']
            objects={q['id']:q for q in b['objects']};assert len(objects)==cfg['count']
            refs={q['frame']:q for q in b['views']}
            assert len(refs)==len(b['views'])==len(a['views'])
            for v in a['views']:
                key=v['frame'];proof=refs[key]
                assert key not in frames
                assert all(v[z]==proof[z] for z in ['meta','depth','i'])
                raw=(root/'private'/'masks'/(key+'.png')).read_bytes()
                m=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_UNCHANGED)
                assert m.shape==(n,n) and m.dtype==np.uint8
                assert hashlib.sha256(m).hexdigest()==proof['mask']
                bins=np.bincount(m.ravel(),minlength=cfg['count']+1)
                assert len(bins)==cfg['count']+1
                pix={str(i):int(x) for i,x in enumerate(bins) if i and x}
                seen.update(map(int,pix.keys()))
                count['visible_views']+=len(pix);count['batches_views']+=1
                proposals=v['items'];count['raw']+=v['total'];count['admitted']+=len(proposals)
                choices=[]
                for j,item in enumerate(proposals):
                    u,w=[int(item[axis]*n/1000) for axis in ('u','v')]
                    i=int(m[w,u])
                    if not i:continue
                    error=math.dist(item['xyz'],objects[i]['xyz'])
                    if error<=3.:choices.append((error,j,i))
                links=[None]*len(proposals)
                for error,j,i in sorted(choices):
                    if i in links:continue
                    links[j]=i
                    matched.add(i);errors.append(error);count['matched']+=1
                    if objects[i]['moving']:moving.add(i);count['moving']+=1
                    if proposals[j]['suggest'][0]==objects[i]['code']:
                        correct.add(i);count['correct']+=1
                        if objects[i]['moving']:count['moving_correct']+=1
                frames[key]=dict(t=a['t'],i=v['i'],objects=b['objects'],matches=links,pixels=pix,
                                  rgb_sha256=v['rgb'],depth_sha256=v['depth'])
            count['batches']+=1
    assert count['batches']==closed['batches']
    summary=dict(count,targets=cfg['count'],moving_targets=cfg['moving'],seen=len(seen),localized=len(matched),
        correct_once=len(correct),moving_localized=len(moving),mean_error_m=float(np.mean(errors)) if errors else None,
        unmatched=count['admitted']-count['matched'])
    (root/'sensor_score.json').write_bytes(encode(summary))
    return dict(summary=summary,frames=frames)
if __name__=='__main__':print(evaluate(Path(sys.argv[2]))['summary'])
