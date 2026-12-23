"""Local obstacle avoidance using only the public city raster and the pilot's pose."""
import numpy as np
from collections import deque
from scipy.ndimage import maximum_filter
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from settings6 import S,X0,Z0
from world import direction,unit,limit,norm
from agents import show
SIDE=375
def ixz(grid,x):
    return grid[((x[...,-1]-Z0)*S).astype(int),((x[...,0]-X0)*S).astype(int)]
def build_map(terrain):
    if hasattr(terrain,'net'):return
    # 4 m grid, with further clearance on top of the simulator's inflated brake corridor.
    nodes=np.arange(SIDE*SIDE).reshape(SIDE,SIDE)
    xz=np.stack([nodes.ravel()%SIDE*4.+2.,nodes.ravel()//SIDE*4.+52.],1)
    h=ixz(maximum_filter(terrain.braking_height,17),xz)
    ok=(h<=40.)&(xz[:,0]>5)&(xz[:,0]<1495)&(xz[:,1]>55)&(xz[:,1]<1545)
    ss=[];ee=[];cc=[]
    for y,x in [(1,0),(0,1),(1,1),(1,-1)]:
        a=nodes[:SIDE-y,max(0,-x):SIDE-max(x,0)].ravel()
        b=a+y*SIDE+x
        m=ok[a]&ok[b];a=a[m];b=b[m]
        ss.extend([a,b]);ee.extend([b,a])
        v=np.hypot(y,x)*(1.+.003*np.maximum(0,h[a]+h[b]-50.))
        cc.extend([v,v])
    terrain.net=(csr_matrix((np.concatenate(cc),(np.concatenate(ss),np.concatenate(ee))),shape=(len(h),len(h))),xz,ok)

def route(a,goal):
    build_map(a.terrain)
    graph,xz,ok=a.terrain.net
    def nearest(p,valid):
        delta=xz-p[[0,2]]
        d=np.einsum('ji,ji->j',delta,delta)
        d[~valid]=np.inf
        return int(d.argmin())
    start=nearest(a.p,ok)
    dist,parent=dijkstra(graph,directed=True,indices=start,return_predecessors=True)
    end=nearest(goal,ok&np.isfinite(dist))
    rev=[end]
    while rev[-1]!=start:rev.append(int(parent[rev[-1]]))
    return xz[rev[::-1]]
def cruise(a,out):
    g=np.asarray(out['goal'])
    if norm(g-a.p)<13.:return
    p=a.p[[0,2]]
    old=getattr(a,'city_goal',None)
    if old is None or norm(g-old)>25. or np.min(np.linalg.norm(a.city_path-p,axis=1))>16. and a.t-a.city_time>=3.:
        a.city_path=route(a,g);a.city_goal=g;a.city_time=a.t
    path=a.city_path
    k=int(np.argmin(np.linalg.norm(path-p,axis=1)))
    waypoint=path[min(k+3,len(path)-1)]
    for j in range(min(k+5,len(path)-1),k,-1):
        line=p+(path[j]-p)*np.linspace(.025,1.,30)[:,None]
        if ixz(a.terrain.braking_height,line).max()<=min(a.p[1]-4,43.):
            waypoint=path[j]
            break
    v=np.array([waypoint[0]-p[0],0.,waypoint[1]-p[1]])
    v=unit(v)*4.
    # Ascend before returning to a high cruise corridor from a low observation.
    if a.p[1]<45 and ixz(a.terrain.braking_height,p+np.arange(.1,3,.15)[:,None]*v[[0,2]]).max()>a.p[1]-4:
        v*=.13
    v[1]=np.clip((g[1]-a.p[1])*.52,-2.7,3.5)
    for j,q,_ in a.team_positions():
        if norm(q-a.p)<5.:v+=unit(a.p-q)*(5.-norm(a.p-q))*.78
    v=limit(v,4.)
    out.update(vel=v.tolist(),projected=show(a.p+v*2),city_waypoint=waypoint.tolist())
ANG=np.array([direction(d,v) for d in range(0,360,15) for v in [0,25,55]]+[[0.,1.,0.]])
STEPS=np.r_[.005,.02,.05,.1,.2,.4,.6,.8,np.arange(1.,19.,.5)]
def unblock(a,out):
    if not hasattr(a,'recent_pos'):
        a.recent_pos=deque(maxlen=9);a.until=-1.
    a.recent_pos.append(a.p.copy())
    if a.t>=a.until and len(a.recent_pos)==9 and norm(a.p-a.recent_pos[0])<1.25 and norm(a.v)<1.05:
        # A nearby wall can lie much closer than a coarse look-ahead ray's first sample.
        trial=a.p+ANG[:,None]*STEPS[None,:,None]
        guard=ixz(a.terrain.braking_height,trial)
        pad=np.minimum(trial-a.lo,a.hi-trial).min(2)
        valid=(trial[...,1]-guard>=1.35)&(pad>=.06)
        reach=(np.minimum.accumulate(valid,axis=1)*STEPS).max(1)
        away=unit(np.asarray(out['goal'])-a.p)
        margin=np.minimum(15.,trial[...,1]-guard)
        vote=np.minimum(13.,reach)*3.+.7*np.minimum(10.,margin[:,17])+2.*(ANG@away)-2.8*ANG[:,1]
        if a.p[1]>78.:vote-=30*ANG[:,1]
        for _,p,_ in a.team_positions():
            if norm(a.p-p)<12.:
                vote-=np.maximum(0.,4.-np.linalg.norm(trial[:,::3]-p,axis=2).min(1))*3.
        vote[reach<2]-=80.
        best=int(np.argmax(vote))
        a.release_vec=ANG[best]*3.8;a.until=a.t+min(3.,max(1.,float(reach[best])/4.))
        a.recent_pos.clear()
        if not a.team:a.city_goal=None
    if a.t<a.until:
        v=a.release_vec
        out.update(vel=v.tolist(),projected=show(a.p+2*v),unstick=True)
        out['text']+=' Little movement over 2 s. Follow verified clearance away from the obstacle.'
    return out
def execute(a):
    cmd=a.act()
    if not a.team and cmd['skill']=='search':cruise(a,cmd)
    return unblock(a,cmd)
