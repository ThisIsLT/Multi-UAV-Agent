"""Ordered RGB-D evidence pipeline for focus3; same hashes, masks and replay formats."""
from bootstrap import OUT,HERE
import focus3_fly as version
import fly
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
import cv2

class ParallelStore(fly.Evidence):
    def __init__(self,root,args):
        super().__init__(root,args)
        self.cpu=ThreadPoolExecutor(4)
        self.measure=(root/'evidence_timing.jsonl').open('x',encoding='utf8')

    def save(self,k,obs,rgb,dep,ids):
        start=perf_counter()
        def encode(lo):
            batch=[]
            for j in range(lo,lo+16):
                image,d,label=rgb[j],dep[j],ids[j]
                hashes=dict(optical_sha256=fly.sha(image),depth_sha256=fly.sha(d),mask_sha256=fly.sha(label))
                data={}
                if j<32 and cv2.countNonZero(label):
                    data['mask']=cv2.imencode('.png',label,[cv2.IMWRITE_PNG_COMPRESSION,1])[1].tobytes()
                small=cv2.resize(image,(128,128),interpolation=cv2.INTER_AREA)
                data['jpeg']=cv2.imencode('.jpg',small,[cv2.IMWRITE_JPEG_QUALITY,65])[1].tobytes()
                batch.append((j,hashes,data))
            return batch
        assert self.args.archive=='full' and len(obs)==128 and self.done==k
        for batch in self.cpu.map(encode,range(0,128,16)):
            for j,hashes,data in batch:
                ref=dict(obs[j],**hashes)
                for name,b in data.items():
                    ref[name]=[self.capture.tell(),len(b)]
                    self.capture.write(b)
                self.masks+=int('mask' in data)
                self.full+=1
                self.frames.write(fly.pack(ref)+'\n')
        self.done+=1
        self.measure.write(fly.pack(dict(k=k,write_ms=(perf_counter()-start)*1000))+'\n')

    def close(self):
        self.cpu.shutdown()
        self.measure.close()
        super().close()

base=version.configure
def configure(args):
    cfg=base(args)
    cfg.update(ordered_encoder_workers=4,encoder_sha=fly.sha((HERE/'focus3_fast.py').read_bytes()))
    return cfg

if __name__=='__main__':
    version.configure=configure
    fly.Evidence=ParallelStore
    version.main()
