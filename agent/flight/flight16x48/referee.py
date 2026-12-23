"""Simulation-only adjudication. Masks never enter the agents or model requests."""
import numpy as np
from settings6 import ORANGE as A,COUNT as N
def covered(prev,curr,b,radius=5.):
    """Exact union of the within-radius intervals of each observer over a physics tick."""
    x=prev[:A]-prev[b]
    y=curr[:A]-curr[b]
    a=(x*x).sum(1);c=(y*y).sum(1)
    R=radius*radius+1e-9
    if ((a<=R)&(c<=R)).any():return True
    if a.min()>R or c.min()>R:return False
    intervals=[]
    for v,w in zip(x,y-x):
        k=w@w;m=w@v
        if k<1e-15:continue
        disc=m*m-k*(v@v-R)
        if disc<0:continue
        half=disc**.5
        intervals.append(((-m-half)/k,(-m+half)/k))
    end=0.
    for lo,hi in sorted(intervals):
        if lo>end+1.e-8:break
        end=max(end,hi)
    return end>=1.-1.e-8

class Discovery:
    def __init__(self):
        self.start={};self.events={};self.witness={}
    def step(self,before,after):
        for b in tuple(self.start):
            if not covered(before,after,b):del self.start[b]
    def sample(self,t,pos,masks):
        # Require an actual, depth-tested pixel in one of this same close aircraft's lenses.
        ranges=np.linalg.norm(pos[:A,None]-pos[None,A:],axis=-1)
        visible={}
        for i,j in zip(*np.nonzero(ranges<=5.+1.e-10)):
            b=int(A+j);i=int(i)
            if b in self.events:continue
            for lens in range(2):
                pixels=int(np.count_nonzero(masks[2*i+lens]==b+1))
                if pixels:
                    visible.setdefault(b,[]).append([i,lens,pixels])
        new=[]
        for b in range(A,N):
            if b not in visible:self.start.pop(b,None);continue
            since=self.start.setdefault(b,t)
            if t-since>=5.-1.e-8:
                event=dict(i=b,t=t,start=since,first=visible[b][0][0],observers=visible[b])
                self.events[b]=event
                new.append(event);del self.start[b]
        self.witness=visible
        return new

def stop_action(a):
    return dict(t=a.t,i=a.i,skill='stop',goal=a.pose['pos'],vel=[0.,0.,0.],target=None,
       track=None,rid=None,tool=None,considered=[],requested_skill=None,next_front_fov=a.lens,
       projected=a.pose['pos'],yaw=a.pose['yaw'],aim=a.pose['gaze'],source_seq=None,
       text=('Found. Braking to hover.' if a.pose['stopped_at'] is None else 'Found and stopped. Save images for replay.'))
