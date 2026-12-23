"""Short-horizon, height-aware street routes in the closed Tokyo simulation.

All mutable route memory belongs to one Blue3 object. The height field is
the static public city raster. The only dynamic inputs are its local pose,
visual tracks and already received messages; no global targets or IDs.
"""
import numpy as np
from scipy.ndimage import maximum_filter
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from settings6 import S,X0,Z0,ORANGE
from world import direction,unit,norm,rot,limit
from agents import show,xyz

def mag(v):
    return np.sqrt(np.einsum('...i,...i->...',v,v))

# 4 m lattice. The local origin is always the actual current position.
STEP=4.
N=33
G=np.arange(N*N).reshape(N,N)
CENTER=G[N//2,N//2]
OFF=np.stack([(G.ravel()%N-N//2)*STEP,(G.ravel()//N-N//2)*STEP],axis=1)
FROM=[];TO=[]
for y,x in [(1,0),(0,1),(1,1),(1,-1)]:
    a=G[:N-y,max(0,-x):N-max(x,0)].ravel()
    FROM.extend(a);TO.extend(a+y*N+x)
I=np.array(FROM);J=np.array(TO)
DS=mag(OFF[J]-OFF[I])
DIRECTIONS=np.array([direction(y,e) for y in np.arange(0,360,22.5) for e in (-38,-15,0,15,38)]+[[0,1.,0],[0,-1.,0]])
D8=np.array([direction(y) for y in range(0,360,45)])
TIMES=np.array([1.,2.,3.,4.])
SAMPLE=np.arange(.2,4.01,.2)[:,None,None]
AIM=(TIMES[:,None,None])
PROBE=np.array([.12,.25,.4,.6,.8,.9])
def lookup(grid,xz):
    return grid[((xz[...,-1]-Z0)*S).astype(int),((xz[...,0]-X0)*S).astype(int)]

def nearby_traffic(a):
    # Local positions extrapolated only from the latest delivered peer state.
    rows=[(p[[0,2]],np.asarray(s['vel'])[[0,2]]) for _,p,s in a.team_positions()
            if norm(p-a.p)<135. and a.t-s['t']<=1.]
    if not rows:return np.empty((0,2)),np.empty((0,2))
    p,v=zip(*rows)
    return np.asarray(p),np.asarray(v)

class SpacingRoute:
    def __init__(self,edge_buffer=True):
        self.edge_buffer=edge_buffer
        self.path=[]
        self.replan=-99.
        self.start=None
        self.threat=None
        self.prev=None
        self.anchor=None
        self.drift=-99.
        self.block=-99.
        self.reason=''
        self.cache=None
        self.serial=0
        self.edge=False

    def plan(self,a,angles,origin,weight):
        # Dijkstra on the 3D graph. Half-cell bounds and maximum-filtered
        # heights reserve extra space for corridor sides and diagonal arcs.
        p=a.p;terrain=a.terrain
        if not hasattr(terrain,'street_h'):
            terrain.street_h=maximum_filter(terrain.h,size=9)
        xz=p[[0,2]]+OFF
        pad=np.minimum(xz-a.lo[[0,2]],a.hi[[0,2]]-xz).min(1)
        floor=lookup(terrain.street_h,xz)
        h=np.maximum(18.,floor+7.)
        h[CENTER]=p[1]
        allowed=(h<86)&(pad>7.)
        allowed[CENTER]=True
        ok=allowed[I]&allowed[J]
        cost=DS+1.05*np.abs(h[J]-h[I])+.10*np.maximum(0.,np.maximum(h[I],h[J])-23.)
        graph=csr_matrix((cost[ok],(I[ok],J[ok])),shape=(len(h),len(h)))
        length,parent=dijkstra(graph,directed=False,indices=CENTER,return_predecessors=True)
        radial=mag(OFF)
        valid=np.flatnonzero(np.isfinite(length)&(radial>12)&allowed)
        self.start=p.copy()
        self.serial+=1
        self.replan=a.t+5.+.25*(a.i%4)
        self.threat=origin[0].copy() if len(origin) else None
        self.path=[]
        if not len(valid):
            self.replan=a.t+1.25
            self.reason='local climb'
            return
        loc=xz[valid];dy=h[valid]
        cost=length[valid];xy=OFF[valid]
        heading=unit(a.v) if norm(a.v)>.8 else direction(a.pose['yaw']+37.*(a.i-ORANGE))
        if self.prev is not None:heading=self.prev
        if a.t<self.block:heading=rot(heading,115 if a.i%2 else -115)
        heading=rot(heading,angles*19.)
        score=.68*radial[valid]-.33*cost-.78*np.maximum(dy-21.,0.)
        score+=.20*(xy@heading[[0,2]])-.10*np.abs(radial[valid]-51.)
        score-=1.12*np.maximum(37.-pad[valid],0.)
        # Prefer streets beside tall surfaces rather than open roof tops.
        around=lookup(terrain.hi,loc)
        score+=.32*np.minimum(12.,np.maximum(0.,around-dy))
        if len(origin):
            d=mag(loc[:,None,:]-origin[None,:,[0,2]])
            base=mag(p[[0,2]]-origin[:,[0,2]])
            score+=.36*(d.min(1)-base.min())+.12*((d-base)@weight)
        if self.edge:score+=.55*np.minimum(pad[valid],61.)
        if self.anchor is not None:
            score+=.14*np.minimum(mag(loc-self.anchor[[0,2]]),48.)
        # Spread the choice of streets ahead, rather than compensating only
        # after two aircraft have converged on the same way-point.
        other,velocity=nearby_traffic(a)
        if len(other):
            occupied=other+velocity*5.
            ranges=mag(loc[:,None,:]-occupied[None,:,:])
            crowd=np.square(np.maximum(0.,1.-ranges/90.)).sum(1)
            # A short predicted corridor can include many peers. Saturate so
            # that avoiding a close observation can remain the primary task.
            score-=15.*np.log1p(crowd)+.26*np.maximum(0.,46.-ranges.min(1))
            if self.edge_buffer:
                score-=.62*np.maximum(0.,56.-pad[valid])
        end=int(valid[np.argmax(score)])
        while end!=CENTER:
            self.path.append(np.array([xz[end,0],h[end],xz[end,1]]))
            end=int(parent[end])
            if end<0:raise ValueError('bad street predecessor')
        self.path.reverse()
        self.prev=unit(self.path[-1]-p)

    def guide(self,a,turn,origin,weight):
        p=a.p
        margin=float(np.minimum(p-a.lo,a.hi-p)[[0,2]].min())
        old=self.edge
        self.edge=margin<(50. if old else 28.)
        if self.anchor is None:self.anchor=p.copy();self.drift=a.t
        if a.t-self.drift>=3.:
            if norm(p-self.anchor)<3.5:
                self.block=a.t+5.
                self.replan=a.t
            self.anchor=p.copy();self.drift=a.t
        if (self.threat is None)!= (len(origin)==0):self.replan=a.t
        elif len(origin) and norm(origin[0]-self.threat)>24. and self.replan-a.t<4.:self.replan=a.t
        while self.path and norm(self.path[0]-p)<5.:self.path.pop(0)
        if not self.path or self.replan<=a.t or old!=self.edge:
            self.reason='leave the edge' if self.edge else 'reroute to clear a blockage' if a.t<self.block else 'detour around buildings'
            self.plan(a,turn,origin,weight)
        if not self.path:
            goal=p+unit((a.hi+a.lo)*.5-p)*11.
            goal[1]=min(a.hi[1]-3.,max(p[1]+5.,a.terrain.floor(p)+9.))
            return goal
        # Follow a look-ahead vertex instead of re-aiming at the final point
        # through walls. Climb before the high vertex, descend on clear ground.
        idx=min(len(self.path)-1,2)
        goal=self.path[idx].copy()
        goal[1]=max(w[1] for w in self.path[:idx+1])
        return goal

    def path_velocity(self,a,keys,turn):
        token=(a.t,tuple(keys),turn,a.rid)
        if self.cache is not None and self.cache[0]==token:
            a.blue_path=self.cache[2]
            return self.cache[1].copy()
        tracks=[a.memory[k] for k in keys]
        ages=np.asarray([r['age'] for r in tracks])
        origin=np.asarray([r['x'] for r in tracks]).reshape(-1,3)
        conf=np.exp(-ages*.62)
        weight=conf/max(.001,conf.sum())
        p=a.p
        goal=self.guide(a,turn,origin,weight)
        way=unit(goal-p)
        candidates=np.vstack((DIRECTIONS,way,unit(a.v)))*a.cap
        change=candidates-a.v
        tau=np.maximum(mag(change)/a.cfg['accel'],1e-8)[None,:,None]
        tt=np.minimum(SAMPLE,tau)
        dense=p+a.v*SAMPLE+change*(SAMPLE-tt+.5*tt**2/tau)
        path=dense[4::5];end=path[-1]
        floor=lookup(getattr(a.terrain,"braking_height",a.terrain.h),dense)
        clear=(dense[...,1]-floor).min(0)
        pad=np.minimum(dense-a.lo,a.hi-dense)
        room=pad.min(axis=(0,2))
        edge=pad[-1][:,[0,2]].min(1)
        base=lookup(a.terrain.street_h,end)
        prefer=np.maximum(18.,base+7.)
        tool=a.plan.get('tool')
        close=bool(tracks and min(t['d'] for t in tracks)<16.)
        # Preserve motion through and around the block. The stop invariant
        # is enforced separately by World at every 20 Hz integration step.
        score=-15.*np.maximum(5.-clear,0.)-31.*np.maximum(3.0-room,0.)
        score-=1.2*np.maximum(13.-edge,0.)+.38*np.maximum(30.-edge,0.)
        if self.edge or tool=='edge_room':score+=.39*np.minimum(edge,50.)
        score-=.64*np.maximum(prefer-end[:,1],0.)+(.56 if not close else .34)*np.maximum(end[:,1]-19.,0.)
        score+=((.90 if self.edge or a.t<self.block else .32 if close else .62)*((end-p)@way))
        score+=.095*(candidates@a.v)+.09*mag((end-p)[:,[0,2]])
        peers=[(j,x,s) for j,x,s in a.team_positions() if norm(x-p)<47.]
        if peers:
            others=np.array([q for j,q,s in peers])+AIM*np.array([s['vel'] for j,q,s in peers])
            sep=mag(path[:,:,None,:]-others[:,None,:,:]).min(axis=(0,2))
            score-=1.8*np.maximum(9.-sep,0.)
        probe=end[:,None,None,:]+D8[None,:,None,:]*np.array([10.,18.,30.])[None,None,:,None]
        sides=(lookup(a.terrain.raw,probe)>probe[...,1]+2.).any(2).sum(1)
        score+=sides*(.44 if not close else .14)
        screen=np.zeros(len(end))
        dist=avg=None
        if tracks:
            pred=np.clip(origin+np.minimum(AIM,2.75)*conf[:,None]*np.array([r['v'] for r in tracks]),a.lo,a.hi)
            ds=mag(path[:,:,None,:]-pred[:,None,:,:])
            dist=(ds+1.35*ages).min(2)
            avg=ds@weight
            w=np.array([.35,.35,.22,.08] if close else [.08,.2,.32,.4])
            risk=(.76 if close else .55) if tool!='separation' else .75
            score+=risk*(w@dist)+.19*(w@avg)
            score-=np.maximum(6.1-dist,0.).sum(0)*.81
            chosen=[j for j,k in enumerate(keys) if k in a.plan.get('priority',[])]
            if chosen:score+=.12*(w@ds[:,:,chosen].min(axis=2))
            # Test solid structures using the unexpanded city raster at
            # two forecast times. No readout of the opponent field of view.
            idx=np.argsort([r['d']+2.*r['age'] for r in tracks])[:3]
            start=path[1::2,:,None,None,:]
            finish=pred[1::2,None,idx,None,:]
            rays=start+(finish-start)*PROBE[:,None]
            clipped=(lookup(a.terrain.raw,rays)>rays[...,1]+.35).any(3)
            screen=(clipped@conf[idx]).mean(0)/conf[idx].sum()
            score+=screen*(6. if tool=='cover_route' else 3.8)
            if close:
                vec=unit(p-origin[idx[0]])
                side=np.array([-vec[2],0.,vec[0]])
                score+=.22*turn*(candidates@side)
                if tool=='turn_exit':score+=.3*np.abs(candidates@side)
        other,velocity=nearby_traffic(a)
        if len(other):
            delta=mag(end[:,None,[0,2]]-(other+4.*velocity)[None,:,:])
            density=np.square(np.maximum(0.,1.-delta/58.)).sum(1)
            strength=0.16 if close else 1.
            score-=strength*(9.*np.log1p(density)+.23*np.maximum(0.,34.-delta.min(1)))
            if self.edge_buffer:
                # Do not treat lateral escape space past the map edge as a
                # way to reduce density. Increase the margin before a corner.
                score-=.8*np.maximum(0.,38.-edge)+1.8*np.maximum(0.,32.-edge)
        best=int(np.argmax(score))
        v=candidates[best].copy()
        remote=sorted({r['seq'] for r in tracks if r['seq'] and r['source']!=a.i})
        intent=self.reason
        if remote:intent+=', using peer reports'
        if screen[best]>.3:intent+=', using estimated cover'
        info=dict(mode='distance' if tracks else 'screen',version=5,spacing_neighbors=len(other),n=len(keys),v=show(v),
            endpoint=show(end[best]),nearest=show(dist[:,best]) if tracks else [],mean=show(avg[:,best]) if tracks else [],
            clear=round(float(clear[best]),2),room=round(float(room[best]),2),times=TIMES.tolist(),
            screen=int(clipped[-1,best].sum()) if tracks else 0,mid_screen=round(float(screen[best]),3) if tracks else None,
            low_cover=True,screened_sectors=int(sides[best]),preferred_height=round(float(prefer[best]),2),
            peer_states=[s['seq'] for j,x,s in peers],threat_refs=remote,
            route=self.serial,waypoint=show(goal),remaining=len(self.path),edge=self.edge,
            edge_room=round(float(edge[best]),2),
            recovering=bool(a.t<self.block),intent=intent)
        a.blue_path=info
        self.cache=(token,v.copy(),info)
        return v
