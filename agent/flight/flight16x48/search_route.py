"""Local 16-observer survey and assignment for the virtual Tokyo game.

The only physical inputs here are self state, delivered team positions, local
track memory and the public urban surface. No scene or scorer access.
"""
import math
import numpy as np
from world import norm,limit,unit
from settings6 import ORANGE,BLUE,S,X0,Z0
from scipy.optimize import linear_sum_assignment

# 15 x 15 cells are a coarse visit index, not a claim that a camera saw the floor.
def visits(a):
    if not hasattr(a,'visited'):
        a.cells=np.array([[(j+.5)/15,(k+.5)/15] for j in range(15) for k in range(15)])
        a.cells=a.lo[[0,2]]+a.cells*(a.hi-a.lo)[[0,2]]
        a.visited=np.full(len(a.cells),-1.e4)
        a.leg=None;a.slot_id=None
    if a.t%1.!=0:return
    gps=np.array([a.p]+[p for j,p,s in a.team_positions()])[:,[0,2]]
    dx=a.cells[:,None]-gps
    a.visited[np.einsum('ijk,ijk->ij',dx,dx).min(axis=1)<70.**2]=a.t

def sector(a,turn):
    if not hasattr(a,'visited'):visits(a)
    center=np.array(a.cfg['search_center_xz'],float)
    sides=np.where(center<((a.lo+a.hi)*.5)[[0,2]],1.,-1.)
    # Lateral order from the first received updates avoids crossing neighbours.
    if a.slot_id is None and a.t>0:
        positions=[(a.i,np.round(a.home,2))]+[(j,np.round(p,2)) for j,p,_ in a.team_positions()]
        if len(positions)==ORANGE or a.t>=1.:
            order=sorted(positions,key=lambda q:(float((q[1][[0,2]]-center)@(sides*[-1.,1.])),q[0]))
            a.slot_id=[j for j,_ in order].index(a.i) if len(positions)==ORANGE else a.i
    slot=a.i if a.slot_id is None else a.slot_id
    angle=(slot+.5)*math.pi/(2*ORANGE)
    ray=sides*np.array([math.cos(angle),math.sin(angle)])
    hi=a.hi[[0,2]];lo=a.lo[[0,2]]
    wall=np.where(sides>0,hi-30.,lo+30.)
    dest=center+ray*min((wall-center)/ray)
    p=a.p[[0,2]]
    if a.leg is None and np.linalg.norm(p-dest)<33.:
        a.leg=(-1,-1.e4)
    if a.leg is not None:
        idx,stamp=a.leg
        if idx<0 or np.linalg.norm(a.cells[idx]-p)<27. or a.t-stamp>72.:
            dx=a.cells-p
            dist=np.linalg.norm(dx,axis=1)
            # Prefer neglected cells away from already arriving teammates.
            score=np.minimum(a.t-a.visited,240.)*.94-.67*dist
            score-=250.*(dist<95.)
            score+=turn*.07*(dx[:,1]*ray[0]-dx[:,0]*ray[1])
            near=np.array([b[[0,2]] for j,b,s in a.team_positions()])
            if len(near):
                gap=np.linalg.norm(a.cells[:,None]-near,axis=-1).min(axis=1)
                score-=1.1*np.maximum(0.,150.-gap)
            idx=int(np.argmax(score))
            a.leg=(idx,a.t)
        dest=a.cells[idx]
    return np.array([dest[0],49.+6.*(slot%4),dest[1]])

def assigned(a):
    # Every local assignment contains up to 48 primary slots and a dedicated
    # continue-survey option per observer. Backup slots require a delivered need.
    if not a.active:return None
    self_m=a.memory.get(a.focus)
    team=list(a.team_positions())
    rows=sorted([(j,p,s.get('focus'),s.get('relay'),s['t']) for j,p,s in team]+[
        (a.i,a.p,None if self_m is None else self_m['x'],getattr(a,'handover',None),a.t)])
    keys=[]
    for k in sorted(a.active,key=lambda k:(a.memory[k]['age'],-a.memory[k]['count'],k)):
        m=a.memory[k]
        if m['age']>1.5 or (m['count']<2 and m['age']>.5):continue
        keys.append(k)
        if len(keys)==BLUE:break
    if not keys:return None
    x=np.stack([a.memory[k]['x'] for k in keys])
    if len(keys)>1:
        # Avoid reserving two observers for unmerged local hypotheses.
        dx=x[:,None]-x
        skip=np.tril(np.einsum('ijk,ijk->ij',dx,dx)<1.35**2,k=-1).any(axis=1)
        if skip.any():
            keys=[k for i,k in enumerate(keys) if not skip[i]]
            x=x[~skip]
    xy=np.stack([p for j,p,f,h,t in rows])
    vel=np.stack([a.memory[k]['v'] for k in keys])
    age=np.array([a.memory[k]['age'] for k in keys])
    forecast=np.clip(x+3.*vel,a.lo,a.hi)
    distance=np.linalg.norm(xy[:,None]-x,axis=2)
    cost=.4*distance+.6*np.linalg.norm(xy[:,None]-forecast,axis=2)+12.*age
    own=next(n for n,(j,*_) in enumerate(rows) if j==a.i)
    aid={}
    for n,(j,p,f,request,stamp) in enumerate(rows):
        if f is None:continue
        error=np.linalg.norm(x-((a.t-stamp)*vel+f),axis=1)
        col=int(np.argmin(error))
        if error[col]>3.:continue
        cost[n,col]-=125. if distance[n,col]<7. else 15.
        if request and request.get('need') and request.get('next') is not None and a.t-stamp<.51:
            aid[col]=request['next']
    if a.plan.get('tool')!='share_load' and a.plan.get('focus') in keys:
        cost[own,keys.index(a.plan['focus'])]-=5.
    if aid:
        extra=[]
        for col,other in sorted(aid.items()):
            # A previously nominated nearby observer can overlap the 5 s run.
            extra.append([distance[n,col]+25. if j==other and distance[n,col]<15. else 1000.
                          for n,(j,*_) in enumerate(rows)])
            keys.append(keys[col])
        cost=np.column_stack((cost,np.array(extra).T))
    cost=np.column_stack((cost,np.full((len(rows),len(rows)),178.)))
    _,cols=linear_sum_assignment(cost)
    col=int(cols[own])
    return keys[col] if col<len(keys) else None

YAW=np.deg2rad([0,22,-22,46,-46,75,-75,102,-102,136,-136,180])
COS=np.cos(YAW);SIN=np.sin(YAW)
HORIZON=np.array([3.,6.,10.,15.,21.,29.,39.])
def bypass(a,dest,basic):
    """Probe a short set of flight corridors at cruise height, steering away from tall walls."""
    delta=dest-a.p
    flat=delta.copy();flat[1]=0.
    if norm(flat)<12:return basic
    axis=unit(flat)
    route=axis[None]*COS[:,None]+np.array([-axis[2],0,axis[0]])*SIN[:,None]
    points=a.p+route[:,None]*HORIZON[:,None]
    ix=((points[:,:,0]-X0)*S).astype(int)
    iz=((points[:,:,2]-Z0)*S).astype(int)
    h=a.terrain.h[iz,ix]
    outside=(points[:,:,0]<a.lo[0]+4.)|(points[:,:,0]>a.hi[0]-4.)|(points[:,:,2]<a.lo[2]+4.)|(points[:,:,2]>a.hi[2]-4.)
    room=a.p[1]-h
    if not (outside[0]|(room[0]<6.)).any():
        return basic
    safe=np.minimum(1.,np.maximum(0.,(room-3)/4))
    safe[outside]=0.
    spare=np.minimum.accumulate(safe,axis=1)
    value=spare@np.array([50.,28.,19.,10.,6.,3.,1.])+COS*12.+route@a.v*1.5
    old=getattr(a,'detour',None)
    if old is not None and a.t-old[1]<1.5:value+=route@old[0]*2.
    k=int(np.argmax(value))
    a.detour=(route[k],a.t)
    cmd=route[k]*a.cap
    cmd[1]=max(-.6,min(1.8,delta[1]*.16))
    if spare[k,2]<.7 and a.p[1]<85.:cmd[1]=2.8
    for j,p,_ in a.team_positions():
        off=a.p-p
        if norm(off)<5:cmd+=unit(off)*(5.-norm(off))*.74
    return a.terrain.guide(a.p,limit(cmd,a.cap))



if __name__=='__main__':
    import json
    from world import World,policy
    from orange3 import Orange3
    cfg=policy(540,548983,'test',.25)
    cfg.update(staged=True,factors=['camera','relay','turn'])
    w=World(cfg)
    p=w.poses()
    pilots=[Orange3(i,cfg,w.terrain) for i in range(16)]
    for i,b in enumerate(pilots):
        b.observe(0.,p[i],[])
        initial=b.act()
        assert initial['goal'][0]>p[i]['pos'][0] and initial['goal'][2]>p[i]['pos'][2]
        assert json.loads(json.dumps(initial))==initial
        for j in range(16):
            if i!=j:b.peers[j]=dict(t=0.,pos=p[j]['pos'],vel=[0.,0.,0.],seq=j+1,focus=None,skill='search')
        b.observe(.25,p[i],[])
        assert b.act()['skill']=='search'
        assert '48 blue' in b.question()
    print('slots',[b.slot_id for b in pilots],flush=True)
    assert len(set(b.slot_id for b in pilots))==16
    for b in pilots:
        b.ingest([dict(xyz=[100,23,120],q=1,frame='U00-F0002')],.5,0,1)
        b.observe(.5,p[b.i],[])
    jobs=[b.act() for b in pilots]
    print('assigned',sum(j['target'] is not None for j in jobs),flush=True)
    assert sum(j['target'] is not None for j in jobs)==1
    b=pilots[0]
    for k in range(1,28):
        f=dict(frame='U00-F%04d'%k,detections=[dict(xyz=(b.p+[3.8,0,0]).tolist(),q=1)])
        b.observe(.5+.25*k,p[0],[f])
        cmd=b.act();assert cmd['skill']=='follow'
        assert json.loads(json.dumps(cmd))==cmd
    b.finished['example']=b.p+[3.8,0,0]
    b.observe(8.,p[0],[f])
    assert b.act()['target'] is None
    print('observation and release checked',flush=True)
