"""Optional follow-on after a brief interruption in the virtual task."""
import math
import numpy as np
from world import unit,limit,norm,UP,D,direction,yaw_of
from agents import show
def search(a,out):
    if not a.active_gap:return out
    m=a.memory[a.focus];age=m['age'];axis=unit(m['v']*np.array([1.,0.,1.]))
    side=direction(yaw_of(axis)+90.)
    pose=a.p
    # Maintain the original look briefly before diverging, then search separate
    # elevation hypotheses with the same non-contact limits and local history.
    key=a.slot or 'lead'
    lateral={'lead':-2.,'high':0.,'side':2.}[key]
    lift={'lead':1.1,'high':2.85,'side':0.}[key]
    travel=min(6.,age)
    drift=m['v'].copy()
    drift[1]=np.clip(drift[1]+lift,-3.1,3.4)
    drift=limit(drift,4.0)
    forecast=m['p']+travel*drift
    correction=side*lateral+UP*(2.5 if key=='high' else -.2)
    waypoint=np.clip(forecast+correction,a.lo+4,a.hi-4)
    vel=limit(drift*max(0.,min(1.,(6.-age)*.5))+.57*(waypoint-pose),a.cap)
    for j,q,_ in a.team_positions():
        if norm(pose-q)<3.4:vel+=unit(pose-q)*(3.4-norm(pose-q))
    vel=a.terrain.guide(pose,limit(vel,a.cap))
    delta=forecast-pose
    yaw=yaw_of(delta)
    if norm(delta*np.array([1,0,1]))<1.:yaw=yaw_of(axis)
    yaw+=math.sin(1.48*age+lateral)*max(0.,age-2.5)*8
    pitch={'lead':-16,'high':-25,'side':3}[key]
    aim=direction(yaw,pitch)
    out.update(skill='reacquire',goal=show(waypoint),projected=show(pose+2*vel),vel=vel.tolist(),yaw=yaw,
        aim=[aim.tolist(),unit(direction(yaw)*.57+D).tolist()],staged=True,
        text='Local rescan based on recent motion and alternative heights.'+out['text'])
    return out
