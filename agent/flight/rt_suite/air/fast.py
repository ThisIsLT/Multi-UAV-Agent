"""Pure caches for the static graph and messages. No peer data across bodies."""
import functools
import math,numpy as np
from scipy.sparse.csgraph import dijkstra as shortest
from scipy.ndimage import maximum_filter
import navigation
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from world import F,D,UP
from agents import Pilot,xyz

def prime(w):
    navigation.build_map(w.terrain)
    w.terrain.street_h=maximum_filter(w.terrain.h,size=9)
    graph,xz,ok=w.terrain.net
    @functools.lru_cache(maxsize=48)
    def tree(start):
        return shortest(graph,directed=True,indices=start,return_predecessors=True)
    def route_cache(g,*,directed,indices,return_predecessors):
        assert g is graph and directed and return_predecessors
        return tree(int(indices))
    navigation.dijkstra=route_cache
    components,labels=connected_components(graph,directed=False)
    valid=np.flatnonzero(ok)
    public=cKDTree(xz[valid])
    @functools.lru_cache(maxsize=12)
    def candidates(label):
        select=np.flatnonzero(ok&(labels==label))
        return select,cKDTree(xz[select])
    def near(ids,index,p):
        distance,point=index.query(p[[0,2]])
        tie=index.query_ball_point(p[[0,2]],distance+1e-9)
        return min(int(ids[t]) for t in tie)
    def route(a,goal):
        start=near(valid,public,a.p)
        distance,parent=tree(start)
        ids,index=candidates(int(labels[start]))
        end=near(ids,index,goal)
        path=[end]
        while path[-1]!=start:
            n=int(parent[path[-1]])
            if n<0:raise RuntimeError('unreachable')
            path.append(n)
        return xz[path[::-1]]
    navigation.route=route
    for p in w.pos[:16]:
        dist=xz-p[[0,2]]
        d=np.einsum('ij,ij->i',dist,dist);d[~ok]=np.inf
        tree(int(d.argmin()))
        candidates(int(labels[d.argmin()]))
    return tree

def cache_peers(a):
    age=a.t
    if getattr(a,'cached_peers_at',None)!=age:
        # In this runner inbox delivery is atomic immediately before observe_all().
        a.cached_peers_at=age
        a.cached_peers=[(j,xyz(q['pos'])+(age-q['t'])*xyz(q['vel']),q)
            for j,q in a.peers.items() if age-q['t']<=2.]
    return iter(a.cached_peers)

def views(poses,crew,k):
    # Match the two original camera mounts. Ground plane uses X and Z.
    yaw=np.deg2rad(np.asarray([p['yaw'] for p in poses]))
    forward=np.stack([np.sin(yaw),yaw*0.,-np.cos(yaw)],axis=1)
    gaze=np.asarray([p['gaze'] for p in poses])
    right=np.cross(gaze,np.stack([np.broadcast_to(UP,forward.shape),forward],axis=1))
    right/=np.linalg.norm(right,axis=-1,keepdims=True)
    up=np.cross(right,gaze)
    up/=np.linalg.norm(up,axis=-1,keepdims=True)
    mount=np.asarray([p['pos'] for p in poses])[:,None,:]+forward[:,None,:]*np.asarray([.122,-.01])[None,:,None]
    center=mount+D*np.asarray([.023,.075])[None,:,None]+gaze*.043
    return [dict(i=i,cam='down' if m else 'front',pos=center[i,m].tolist(),dir=gaze[i,m].tolist(),
          up=up[i,m].tolist(),right=right[i,m].tolist(),fov=68. if m else crew[i].lens,
          t=k*.25,frame=f"U{i:02}-{'D' if m else 'F'}{k:04}") for i in range(64) for m in range(2)]
