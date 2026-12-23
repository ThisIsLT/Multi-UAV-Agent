"""Optional BluePilot for the enclosed virtual Tokyo task.

Counterpart tracks are local observations or accepted team packets. Path scores
are forecasts, not measured outcomes. Actual movement remains in World.step.
"""
from pathlib import Path
import json
import numpy as np
from settings6 import X0,Z0
import roles
from agents import Pilot, pretty, show, xyz
from world import S, norm, direction, unit, limit

GUIDE=json.loads(Path(__file__).with_name('blue_team.json').read_text('utf-8-sig'))
assert {k:s[1] for k,s in GUIDE['skills'].items()}=={k:s[1] for k,s in roles.role(1)['skills'].items()}
MENU=GUIDE['role']+'. '+GUIDE['objective']+'\nSkills, tools and triggers\n'+'\n'.join(
    f'{name} uses {tool}, {trigger}. Then {finish}' for name,(trigger,tool,finish) in GUIDE['skills'].items())
TIMES=np.array([1.,2.5,4.,6.])
DIRECTIONS=np.array([direction(y,e) for y in range(0,360,20) for e in (-64,-36,-16,0,16,36,64)])
HORIZON=TIMES[:,None,None]
SAMPLES=np.array([.12,.25,.42,.62,.79,.91])
RAYS=np.array([direction(y) for y in range(0,360,45)])
def lengths(v):
    return np.sqrt(np.sum(v*v,axis=-1))

class BluePilot(Pilot):
    def __init__(self,i,cfg,terrain):
        super().__init__(i,cfg,terrain)
        if not self.team:raise ValueError('BluePilot only for U16..U63')
        self.blue_path={};self.patrol_until=-1.;self.patrol_point=None

    def question(self):
        room=np.minimum(self.hi-self.p,self.p-self.lo)
        info=(f"\nMargins to nearest edges {pretty(room)} m. "
              f"Local tracks from the last 2 s {sum(m['age']<=2 for m in self.memory.values())}. "
              "Future positions use current motion and public terrain. Treat them as predictions.")
        return super().question().replace(roles.desc(1),MENU+info)

    def _height(self,x):
        # The same public maximum-filtered city map as Terrain.floor.
        return self.terrain.h[((x[...,2]-Z0)*S).astype(int),((x[...,0]-X0)*S).astype(int)]

    def _paths(self):
        # Bounded acceleration for each candidate constant-velocity command.
        target=np.vstack((DIRECTIONS,unit(self.v)))*self.cap
        change=target-self.v
        tau=np.maximum(lengths(change)/self.cfg['accel'],1.e-8)[None,:,None]
        elapsed=np.minimum(tau,HORIZON)
        path=self.p+self.v*HORIZON+change*(HORIZON-elapsed+.5*elapsed**2/tau)
        # Sample the intervening path at 0.125 s steps, not only the four
        # scoring times. Reserve a lateral margin for turn and braking error.
        sample=np.arange(.125,6.01,.125)[:,None,None]
        tt=np.minimum(tau,sample)
        dense=self.p+self.v*sample+change*(sample-tt+.5*tt**2/tau)
        if not hasattr(self.terrain,'route_h'):
            from scipy.ndimage import maximum_filter
            self.terrain.route_h=maximum_filter(self.terrain.raw,size=21)
        iz=((dense[...,2]-Z0)*S).astype(int)
        ix=((dense[...,0]-X0)*S).astype(int)
        margin=dense[:,:,1]-self.terrain.route_h[iz,ix]
        floor=(dense[:,:,1]-self._height(dense)).min(axis=0)
        margins=np.minimum(path-self.lo,self.hi-path)
        room=margins.min(axis=(0,2))
        end=margins[-1].min(axis=1)
        # Score the trajectory rather than only its endpoint. The physical
        # engine still applies the exact 20 Hz geometry and safety constraints.
        score=-16*np.maximum(5.-floor,0.)-18*np.maximum(4.-room,0.)
        score-=12*np.maximum(6.-margin,0.).mean(0)+24*np.maximum(6.-margin.min(0),0.)
        score-=1.3*np.maximum(32.-path[-1,:,1],0.)
        score+=.16*np.minimum(15.,end)
        score+=.18*np.minimum(24.,margins[-1,:,[0,2]].min(axis=0))
        score+=.32*(target@self.v)/(self.cap*self.cap)
        for _,p,s in self.team_positions():
            delta=lengths(path-p-HORIZON*xyz(s['vel']))
            score-=2.5*np.maximum(9.-delta.min(axis=0),0.)
            score+=.04*np.minimum(40.,delta[-1])
        return target,path,floor,end,score

    def _path(self,keys,turn):
        target,path,floor,end,score=self._paths()
        tool=self.plan.get('tool','screen_route')
        loc=path[-1]
        if not keys:
            # Unknown viewing directions. Estimate local screening potential
            # over eight directions without inventing opponent observations.
            rays=loc[:,None,None,:]+RAYS[None,:,None]*SAMPLES[None,None,:,None]*44.
            screen=(self._height(rays)>rays[...,1]).any(axis=2).sum(axis=1)
            score+=2.8*screen-.11*np.abs(loc[:,1]-40.)
            if self.patrol_point is not None and self.t<self.patrol_until:
                score-=.44*lengths(loc-self.patrol_point)
            score+=.32*(target@direction(self.pose['yaw']+turn*65.))
            distances=means=None
        else:
            tracks=[self.memory[k] for k in keys]
            ages=np.array([m['age'] for m in tracks])
            confidence=np.exp(-.6*ages)
            primary=np.array([k in self.plan.get('priority',[]) for k in keys])
            origin=np.stack([m['x'] for m in tracks])
            velocity=np.stack([m['v'] for m in tracks])
            # Dampen stale extrapolations. No simulated opposing poses enter.
            forward=np.minimum(HORIZON,3.0)*confidence[None,:,None]
            other=np.clip(origin+velocity*forward,self.lo,self.hi)
            dist=lengths(path[:,:,None]-other[:,None])
            distances=(dist+ages[None,None,:]*1.2).min(axis=2)
            means=(dist*confidence).sum(axis=2)/confidence.sum()
            near=min(m['d'] for m in tracks)
            close=near<10.
            weights=np.array([.35,.39,.20,.06] if close else [.08,.18,.32,.42])
            mix=.78 if close else .65
            if tool=='separation':mix-=.07
            score+=weights@(mix*distances+(1.-mix)*means)
            if primary.any():score+=.11*(weights@dist[:,:,primary].min(axis=2))
            score-=.92*np.maximum(3.5-distances[:2],0.).sum(axis=0)
            nearest=int(np.argmin([m['d'] for m in tracks]))
            axis=unit(self.p-origin[nearest])
            side=np.array([-axis[2],0.,axis[0]])
            score+=.20*turn*(target@side)
            if tool=='edge_room':score+=.40*np.minimum(19.,end)
            if tool=='turn_exit' and close:
                score+=.25*np.abs(target@side)+.32*np.abs(target[:,1])
            # Count likely occlusions of the closest current observation rays.
            idx=np.argsort([m['d'] for m in tracks])[:3]
            lines=loc[:,None,None,:]+(other[-1,idx]-loc[:,None,:])[:,:,None,:]*SAMPLES[None,None,:,None]
            screen=(self._height(lines)>lines[...,1]).any(axis=2).sum(axis=1)
            if not close:
                score+=screen*(3. if tool=='cover_route' else 1.1)
        best=int(np.argmax(score))
        self.blue_path=dict(mode='distance' if keys else 'screen',n=len(keys),v=show(target[best]),
            endpoint=show(loc[best]),nearest=show(distances[:,best]) if keys else [],
            mean=show(means[:,best]) if keys else [],clear=round(float(floor[best]),2),
            room=round(float(end[best]),2),screen=int(screen[best]),times=TIMES.tolist())
        return target[best].copy()

    def flee(self,m,turn):
        keys=[k for k in self.active if self.memory[k]['age']<3.5]
        self.considered=[dict(key=k,source=z['source'],frame=z['frame'],seq=z['seq'],
            age=z['age'],d=round(z['d'],2),chosen=k in self.plan.get('priority',[]))
            for k in keys for z in [self.memory[k]]]
        return self._path(keys,turn)

    def select(self):
        k=super().select()
        if k and self.memory[k]['age']<3.5:return k
        return next((k for k in self.active if self.memory[k]['age']<3.5),None)

    def accept(self,rid,r,t):
        event=super().accept(rid,r,t)
        key=self.select()
        v=self.flee(self.memory[key] if key else None,r['turn'])
        info=event['result']
        info['text']=GUIDE['skills'][r['skill']][2]+('. No fresh tracks. Patrol using public terrain.' if not key else '. ')
        if not key:
            self.patrol_point=xyz(self.blue_path['endpoint'])
            self.patrol_until=t+6.
            info['waypoint']=show(self.patrol_point)
        else:info.pop('waypoint',None)
        info['velocity']=show(v);info['blue_path']=self.blue_path
        return event

    def act(self):
        a=super().act()
        if not a['track']:
            vel=self._path([],self.plan.get('turn',0))
            vel=self.terrain.guide(self.p,limit(vel,self.cap))
            a.update(vel=vel.tolist(),goal=self.blue_path['endpoint'],projected=show(self.p+vel*2))
            if self.patrol_point is None or self.t>=self.patrol_until:
                self.patrol_point=xyz(self.blue_path['endpoint']);self.patrol_until=self.t+6.
        a.update(blue_path=self.blue_path)
        a['text']+=f" Compared predicted paths for {self.blue_path['n']} fresh tracks. Horizontal end margin {self.blue_path.get('edge_room',self.blue_path['room'])} m."
        return a
