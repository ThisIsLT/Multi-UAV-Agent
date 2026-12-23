"""Match measured surface clouds to independent, synthetic reference views.

The geometry scores are a Qwen hint. Only public templates and points in the
image are used. Studio views are part of the optional vehicle asset pack.
"""
from functools import lru_cache
from pathlib import Path
import os
import numpy as np
from .catalog import CODE,STUDIO
from .shape_prior import _aligned,_describe

@lru_cache(maxsize=1)
def model():
    with np.load(Path(__file__).resolve().parents[2]/'config/roof7.npz',allow_pickle=False) as a:
        legal={(r['reference'],r['code']) for r in STUDIO}
        assert set(zip(a['keys'],a['codes']))==legal
        return a['codes'],np.log(a['sizes']),a['grids'],a['longs'],a['flats']

def distances(desc,bank):
    size,grid,along,across=desc
    codes,dims,maps,longs,flats=bank
    # A log ratio measures relative error. Mirror extensions make width noisy.
    delta=np.minimum(np.abs(dims-np.log(size).astype('f')), .48)
    cost=delta[:,0]*2.3+delta[:,1]*1.25+delta[:,2]*2.2
    index=np.argpartition(cost,320)[:320]
    grid,along,across=grid.astype('f'),along.astype('f'),across.astype('f')
    def distance(a,b,axis):
        valid=(a>0)&(b>0)
        d=np.minimum(np.abs(a-b),.35)
        return np.sum(d*valid,axis=axis)/np.maximum(np.sum(valid,axis=axis),1)
    def match(step):
        tile=distance(maps[index],grid[::step,::step],(1,2))
        longitudinal=distance(longs[index],along[::step],1)
        lateral=distance(flats[index],across[::step],1)
        base=tile*4.5+longitudinal*5.5+lateral*2.1
        # On short low vehicles the roof and rear-window shape varies more
        # reliably by body style than estimated width. Retain the unmodified
        # absolute-fit distance for the separate track admission diagnostic.
        detailed=tile*14.+longitudinal*5.+lateral*2.1
        return base,detailed
    f,fd=match(1)
    b,bd=match(-1)
    score=cost[index]+np.minimum(f,b)
    residual=score.min()
    if size[0]<5.6 and size[2]<2.35:
        score=cost[index]+np.minimum(fd,bd)
    by_code=np.full(len(CODE)+1,np.inf)
    np.minimum.at(by_code,codes[index],score)
    return by_code,residual

def score_points(points, diagnostics=None):
    p=np.asarray(points,dtype=float)
    if len(p)<15:return []
    if len(p)>3200:p=p[np.linspace(0,len(p)-1,3200,dtype=int)]
    distance,residual=distances(_describe(_aligned(p)),model())
    if diagnostics is not None:
        diagnostics["roof_distance"]=round(float(residual),4)
        diagnostics["level_roof"]=round(float(np.mean(np.abs(p[:,1]-np.median(p[:,1]))<.028)),4)
    votes=np.exp(-(distance-distance.min())/.089)
    votes/=votes.sum()
    # Penalize weak absolute fits (street furniture, cropped or occluded roofs).
    votes*=min(1.,.85/max(.01,residual))
    return [[int(k),round(float(votes[k]),4)] for k in np.argsort(-votes)[:3] if votes[k]>0]

def rank(meta,depth,v):
    return v.pop("atlas_match",[])
