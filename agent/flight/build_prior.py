"""Build a fresh studio prior from licensed vehicle meshes without flight images."""
import sys, math, argparse
from pathlib import Path
import numpy as np
import cv2
sys.path.insert(0,str(Path(__file__).resolve().parent / "rt_suite"))
from ground.catalog import STUDIO_BASE,STUDIO_EXTRA,PUBLIC
from ground.shape_prior import _surface,_aligned,_describe

def shoot(p,rng,jitter):
    # Project an area-sampled surface onto a 0.06-0.15m pixel grid along
    # a random slanted viewing ray. Keep the highest visible point per pixel.
    sx,sy,sz=rng.uniform([.92,.92,.95],[1.045,1.08,1.05]) if jitter else (1.,1.,1.)
    yaw=rng.random()*math.tau
    ca,sa=math.cos(yaw),math.sin(yaw)
    v,u,w=p.T
    v,w,u=v*sx,w*sz,u*sy
    ax,az=rng.uniform(-.56,.56,size=2)
    mpp=rng.uniform(.064,.141)
    n=280
    i=((v*ca+w*sa-u*ax)/mpp+n/2).astype(np.int32)
    j=((w*ca-v*sa-u*az)/mpp+n/2).astype(np.int32)
    im=np.zeros((n,n),'f')
    np.maximum.at(im,(j,i),u)
    band=(im>.59).astype('uint8')
    r=max(3,int(.20/mpp)|1)
    band=cv2.morphologyEx(band,cv2.MORPH_OPEN,np.ones((r,r),np.uint8))
    band=cv2.morphologyEx(band,cv2.MORPH_CLOSE,np.ones((r,r),np.uint8))
    count,label,stats,centers=cv2.connectedComponentsWithStats(band)
    if count<=1:return None
    k=1+np.argmax(stats[1:,cv2.CC_STAT_AREA])
    j,i=np.where((label==k)&(im>.55))
    h=im[j,i]
    h+=rng.normal(0,.004,h.shape)
    h=np.round(h,2)
    return np.column_stack(((i+.5-n/2)*mpp+h*ax,h,(j+.5-n/2)*mpp+h*az))

def process(path,rows,n,jitter,seed):
    rng=np.random.default_rng(seed)
    sizes=[];grids=[];codes=[];keys=[];longs=[];flats=[]
    for item in rows:
        p=_surface(item,seed=item['code']+seed,cloud=True)
        print(item['reference'],item['label'],flush=True)
        for k in range(n):
            sample=shoot(p,rng,jitter)
            if sample is None or len(sample)<15:continue
            size,grid,along,across=_describe(_aligned(sample))
            sizes.append(size);grids.append(grid);codes.append(item['code'])
            keys.append(item['reference']);longs.append(along);flats.append(across)
    np.savez_compressed(path,keys=keys,codes=np.asarray(codes,'i2'),
        sizes=np.asarray(sizes,'f'),grids=np.asarray(grids,'f'),
        longs=np.asarray(longs,'f'),flats=np.asarray(flats,'f'))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    root=parser.parse_args().output
    root.mkdir(parents=True,exist_ok=False)
    # Roof baskets, roof boxes and crossbars can be absent on another example
    # of the same body. Add a bare-roof version only when the accessory is a
    # separate mesh primitive in the independent reference.
    optional=['022-1','023-1','024-1','026-2','028-1']
    variants=STUDIO_BASE+[dict(r,bare=True) for r in STUDIO_BASE if r['reference'] in optional]
    process(root/'base.npz',variants,40,True,7428)
    process(root/'extra.npz',STUDIO_EXTRA,40,True,8584)
    # Optional high boxes and baskets can be removed. Low transverse bars
    # remain useful for distinguishing similar bodies from station wagons.
    with np.load(root/'base.npz') as a, np.load(root/'extra.npz') as b:
        keep=(np.arange(len(a['codes']))<len(STUDIO_BASE)*40)|np.isin(a['keys'],['022-1','023-1','028-1'])
        np.savez_compressed(root/'roof7.npz',**{k:np.concatenate([a[k][keep],b[k]]) for k in a.files})
