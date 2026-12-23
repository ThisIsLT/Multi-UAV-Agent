"""Same local Blue3 policy, using a conservative local peer index and batched shade tests.
No new communication or world data. Launch with run.py air RunName.
"""
from bootstrap import HERE
import sys
import numpy as np
from focus3_fly import Avoid,Dispersion
import focus3_fast as core
import fly,roles
from fast import cache_peers
from settings6 import S,X0,Z0
from world import direction

ANG=np.arange(0,360,20)
STEP=np.array([direction(a)*36. for a in range(0,360,20)])
ENDS=np.array([direction(a)*46. for a in range(0,360,45)])
FRAC=np.array([.13,.25,.38,.5,.62,.75,.87])
ORIGINAL=roles.screened

def peers(a):
    if not a.team or not getattr(a,'_local_control',False):
        return cache_peers(a)
    if getattr(a,'_control_time',None)!=a.t:
        px,_,pz=map(float,a.p)
        around=[]
        for sender,state in a.peers.items():
            age=a.t-state['t']
            if age>2.:continue
            p=state['pos'];v=state['vel']
            x=p[0]+age*v[0]
            if abs(x-px)>136.:continue
            z=p[2]+age*v[2]
            if abs(z-pz)>136.:continue
            around.append((sender,np.array([x,p[1]+age*v[1],z]),state))
        a._local_rows=around
        a._control_time=a.t
    return iter(a._local_rows)

def screened(a,turn):
    if not a.team:return ORIGINAL(a,turn)
    def heights(q):
        return a.terrain.h[((q[...,2]-Z0)*S).astype(int),((q[...,0]-X0)*S).astype(int)].astype(float)
    x=a.p+STEP
    floor=heights(x)
    x[:,1]=np.clip(np.maximum(x[:,1]-5.,floor+9.),35.,67.)
    valid=~((x<a.lo+8.).any(axis=1)|(x>a.hi-8.).any(axis=1)|(floor>x[:,1]-6.))
    if not valid.any():return (a.hi+a.lo)/2
    x=x[valid]
    rays=x[:,None]+ENDS
    # Keep x + ((x+delta)-x)*f in precisely the original order.
    samples=x[:,None,None]+(rays-x[:,None])[:,:,None]*FRAC[None,None,:,None]
    score=(heights(samples)>samples[...,1]).any(axis=2).sum(axis=1)*5.
    nearby=[p for j,p,s in a.team_positions()]
    if nearby:
        diff=x[:,None]-np.asarray(nearby)
        score+=np.minimum(35.,np.sqrt(np.square(diff).sum(axis=2).min(axis=1)))*.35
    else:score+=35.*.35
    score+=4.*np.cos(np.radians(ANG[valid]-a.pose['yaw']-turn*75))
    if len(score)>1 and np.diff(np.sort(score))[-1]<1.e-8:return ORIGINAL(a,turn)
    return x[score.argmax()]

class LocalAvoid(Avoid):
    """Only the existing blue decision branches are range-limited.

    Pilot spacing 6 m, local crowd 32 m, predicted path peers 47 m, street
    planner 135 m. Candidate destinations in screened are 36 m away with
    spread clipped at 35 m. Messages, prompts and stored peers stay intact.
    """
    def act(self):
        self._local_control=True
        try:return super().act()
        finally:self._local_control=False

def pilot(i,cfg,terrain):
    a=LocalAvoid(i,cfg,terrain)
    a.team_positions=peers.__get__(a)
    a.street=Dispersion(edge_buffer=True)
    return a

def config(args):
    cfg=core.configure(args)
    cfg['local_peers_136m']=True
    cfg['vector_shade']=True
    cfg['local_module_sha']=fly.sha((HERE/'focus3_local.py').read_bytes())
    return cfg

if __name__=='__main__':
    if '--plain-control' in sys.argv:
        sys.argv.remove('--plain-control')
        core.version.configure=core.configure
    else:
        if '--baseline-notes' in sys.argv:raise ValueError('Use --plain-control for the notes ablation')
        core.version.Avoid=LocalAvoid
        fly.cache_peers=peers
        roles.screened=screened
        core.version.configure=config
    fly.Evidence=core.ParallelStore
    core.version.main()
