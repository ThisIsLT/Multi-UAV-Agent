"""A sensor worker receives camera matrices, RGB and depth. No instance inputs."""
from .pipe import *
from .vision import proposals
from .roof import model
import cv2,time,hashlib
def observe(meta,depth):
    values,cov=proposals(meta,depth,with_shapes=True)
    n=meta['side']
    keep=[]
    for q in values:
        if not q['suggest']:continue
        x,y,w,h=q['box']
        q['clipped']=min(x,y,n-x-w,n-y-h)<=2
        flat=q['level_roof'];distance=q['roof_distance'];support=sum(q['ground_ring'])
        length,breadth,height=q['dims']
        flags=sum([flat>.80,support<18,distance>.80,breadth<1.3 or breadth>4 or length<1.22*height])
        if flags>1 or distance>1.15 or support<10 or flat>.82 or q['q']<.44:continue
        limit=.55 if flat>.55 or q['q']<.80 else .95
        q['fit']=2 if support>=14 and distance<=limit and q['q']>=.55 and not q['clipped'] else 1
        keep.append(q)
    return keep,cov.tolist(),len(values)
def main():
    cv2.setNumThreads(1)
    model()
    n,name=json.loads(sys.stdin.buffer.readline())
    mem,images,depths=mapped(n,name)
    send(True)
    for line in sys.stdin.buffer:
        job=json.loads(line)
        if job is None:break
        batch=[]
        for k,meta in job:
            d=depths[k];img=images[k]
            start=time.perf_counter()
            items,cov,total=observe(meta,d)
            jpeg=cv2.imencode('.jpg',img,[cv2.IMWRITE_JPEG_QUALITY,93])[1]
            size=jpeg.size;assert size<img.size
            img.reshape(-1)[:size]=jpeg
            batch.append([k,size,items,cov,total,round((time.perf_counter()-start)*1000,3)])
        send(batch)
if __name__=='__main__':main()
