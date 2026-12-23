"""Experimental scoring for the closed two-colour simulation.

Evaluate the same admissible candidate velocities as BluePilot. The additional
terms use only the agent's optical tracks, delivered peer states, its own past
command and the public simulation height map. No evaluator dependency.
"""
import json
from pathlib import Path
import numpy as np
from settings6 import X0,Z0,ORANGE
from low_route import StreetRoute
from blue import BluePilot, GUIDE, MENU, HORIZON, TIMES, SAMPLES, lengths, RAYS
from world import direction, unit, norm, yaw_of, S
from agents import xyz

V3=json.loads(Path(__file__).with_name('blue3_team.json').read_text('utf-8-sig'))
assert {k:v[1] for k,v in V3['skills'].items()}=={k:v[1] for k,v in GUIDE['skills'].items()}
DESC=V3['role']+'. '+V3['objective']+'\nSkills, tools and triggers\n'+'\n'.join(
    f'{k} uses {v[1]}, {v[0]}. Then {v[2]}' for k,v in V3['skills'].items())


class Blue3(BluePilot):
    def __init__(self,i,cfg,terrain):
        super().__init__(i,cfg,terrain)
        self.previous=None
        self._keys=()
        self.street=StreetRoute()
        self.shelter=bool(cfg.get('low_cover',False))

    def question(self):
        peers=list(self.team_positions())
        near=sum(self.memory[k]['age']<=1 and self.memory[k]['d']<=10 for k in self.active)
        return super().question().replace(MENU,DESC)+(
            f'\nPeer updates in 2 s {len(peers)}. Tracks within 10 m in the last second {near}. Last low route intent {self.blue_path.get("intent","pending")}. '
            'Updates may be stale. No sightings do not rule out observation by others. Cover estimates come from terrain. '+
            ('The low route tool uses public streets and turns inward near edges. Peer alerts include coordinates. Check the source and time of each track.' if self.shelter else ''))

    def _paths(self):
        target,path,floor,end,score=super()._paths()
        peers=list(self.team_positions())
        refs=[]
        # Keep future group positions distinct, even if an aircraft ahead is
        # turning. Use a short projection for each recently delivered velocity.
        for j,p,s in peers:
            projected=p+np.minimum(HORIZON,3.)*xyz(s['vel'])
            sep=lengths(path-projected)
            score-=.36*np.maximum(0.,22.-sep[-1])
            score-=.15*np.maximum(0.,16.-sep[1])
            refs.append(s['seq'])
        tracks=[self.memory[k] for k in self._keys]
        coverage=np.zeros(len(path[0]))
        if tracks:
            x=np.stack([m['x'] for m in tracks])
            age=np.array([m['age'] for m in tracks])
            conf=np.exp(-age*.85)
            vel=np.stack([m['v'] for m in tracks])
            acc=np.stack([m['acc'] for m in tracks])
            # Forecast a second, finite-inertia hypothesis. Weight observed
            # curvature only briefly, never convert a forecast to a detection.
            horizon=np.minimum(HORIZON,3.)
            impulse=acc*np.minimum(.65,horizon/2)
            vel2=vel+impulse
            vel2*=np.minimum(1.,self.cfg['speed'][0]/np.maximum(lengths(vel2),1.e-8))[...,None]
            other=np.clip(x+horizon*vel2*conf[:,None],self.lo,self.hi)
            ds=lengths(path[:,:,None]-other[:,None])
            near=np.min(ds+1.4*age,axis=-1)
            avg=(ds@conf)/conf.sum()
            # Short close encounters should not erase the group objective.
            # Reward separation sustained over more than one decision step.
            close=float(np.clip((18.-min(m['d']+1.4*m['age'] for m in tracks))/12.,0,1))
            score+=np.array([.04,.13,.19,.17])@(avg-avg.mean(axis=1,keepdims=True))
            score+=close*(np.array([.28,.41,.21,.10])@np.minimum(near,10.))
            score-=close*(np.array([.35,.55,.2,0.])@np.clip(4.5-near,0.,1.5))
            if close<1.:
                idx=np.argsort([m['d']+3*m['age'] for m in tracks])[:3]
                # Sample two intermediate parts of the path in addition to
                # the inherited terminal screening test.
                start=path[1:3,:,None,None,:]
                lines=start+(other[1:3,None,idx,None,:]-start)*SAMPLES[:,None]
                blocked=(self._height(lines)>lines[...,1]+.6).any(axis=-1)
                coverage=(blocked@conf[idx]).mean(axis=0)/conf[idx].sum()
                score+=(1.-close)*(3.0 if self.plan.get('tool')=='cover_route' else 1.75)*coverage
        else:
            close=0.
            # No fabricated threat. Prefer to survey different parts of the
            # district, without immediately converging at the centre.
            dist=lengths((path[-1]-(self.hi+self.lo)*.5)*np.array([1.,0.,1.]))
            score+=.26*np.minimum(dist,134.)
        if self.previous is not None:
            score+=(.55-.42*close)*(target@self.previous)/(self.cap*self.cap)
        self._last_candidates=(target,coverage,refs,close)
        return target,path,floor,end,score

    def _path(self,keys,turn):
        if self.shelter:return self.street.path_velocity(self,keys,turn)
        self._keys=tuple(keys)
        v=super()._path(keys,turn)
        targets,coverage,refs,close=self._last_candidates
        k=int(np.argmin(lengths(targets-v)))
        self.blue_path.update(version=3,peer_states=refs,close_weight=round(close,3),
            mid_screen=round(float(coverage[k]),3) if keys and close<1. else None)
        return v

    def accept(self,rid,r,t):
        event=super().accept(rid,r,t)
        result=event['result']
        result['text']=V3['skills'][r['skill']][2]+('. ' if self.blue_path['n'] else '. No fresh tracks. Patrol using public terrain.')
        return event

    def act(self):
        a=super().act()
        self.previous=xyz(a['vel']).copy()
        if not a['track']:
            # Complementary survey directions from local time and team index.
            # Body and gimbal bounds are still imposed by the simulator.
            bearing=yaw_of((self.hi+self.lo)*.5-self.p)
            phase=(self.i-ORANGE)*np.pi/8
            yaw=float(bearing+78*np.sin(.53*self.t+phase))
            a['yaw']=yaw
            a['aim']=[direction(yaw,5.).tolist(),direction(yaw,-60.).tolist()]
            a['text']+=' Scan the public area in sequence.'
        if self.shelter:
            a['text']+=f" {self.blue_path['intent']}, low route {self.blue_path['route']}, next waypoint {self.blue_path['waypoint']}, alert references {self.blue_path['threat_refs']}. Terrain screens {self.blue_path['screened_sectors']}/8 sectors at a reference height of {self.blue_path['preferred_height']} m."
        a['text']+=f" Compared {len(self.blue_path['peer_states'])} delivered peer states."
        return a
