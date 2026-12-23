"""Private off-screen renderer. Instance and layout channels never enter the sensor buffer."""
from .pipe import *
from .render import Renderer
from .traffic import build,state
import sys,cv2,time,hashlib
from pathlib import Path
def main():
    cv2.setNumThreads(1)
    config=json.loads(sys.stdin.buffer.readline())
    path=Path(config['root'])/'private';path.mkdir()
    masks=path/'masks';masks.mkdir()
    n=config['side']
    mem,images,depths=mapped(n,config['buffer'])
    actors,rings=build(config['seed'],config['count'],config['moving'])
    (path/'layout.json').write_bytes(encode(dict(actors=actors)))
    renderer=Renderer(actors,n)
    send(dict(ok=True,info=renderer.info))
    try:
        with (path/'truth.jsonl').open('xb') as truth:
            for line in sys.stdin.buffer:
                req=json.loads(line)
                if req is None:break
                t,views=req
                poses,objs=state(t,actors,rings)
                renderer.begin(poses)
                meta=[];proof=[]
                for k,v in enumerate(views):
                    img,d,m,matrix=renderer.camera(v)
                    images[k]=img;depths[k]=d
                    item=dict(i=v['i'],t=t,frame=v['frame'],side=n,matrix=matrix,
                              pose=dict(pos=v['pos'],aim=v['aim']),fov=v['fov'])
                    meta.append(item)
                    if t>=0:
                        packed=cv2.imencode('.png',m,[cv2.IMWRITE_PNG_COMPRESSION,1])[1]
                        (masks/(v['frame']+'.png')).write_bytes(packed)
                        proof.append(dict(i=v['i'],frame=v['frame'],meta=hashlib.sha256(encode(item)).hexdigest(),
                            mask=hashlib.sha256(m).hexdigest(),depth=hashlib.sha256(d).hexdigest()))
                    if config.get("split") and (len(meta)==config["split"] or k==len(views)-1):
                        send(meta)
                        meta=[]
                if t>=0:truth.write(encode(dict(t=t,views=proof,objects=objs)))
                if not config.get("split"):send(meta)
    finally:renderer.close()
    (path/'closed').write_text('ok','ascii')
if __name__=='__main__':main()
