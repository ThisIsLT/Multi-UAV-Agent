"""Optional long-range continuity for the local observer.
One transient sighting may justify another look, not a verified position.
"""
import math
import numpy as np
from agents import xyz,show
from world import direction,limit,norm,unit,UP,D,yaw_of
from orange import OrangePilot
class ContinuityPilot(OrangePilot):
    def __init__(self,*a):
        super().__init__(*a);self.watch=None
    def question(self):
        q=super().question()
        if self.watch and self.t-self.watch['stamp']>.5:
            q=q.replace('Last tool result',f"An old bearing remains unverified. Exposure age {self.t-self.watch['stamp']:.2f} s. Separate prediction from direct local sight.\nLast tool result")
        return q
    def act(self):
        out=super().act()
        k=self.focus;m=self.memory.get(k)
        if m and m['age']<=.26:
            if m['d']>14:
                self.watch=dict(key=k,p=m['p'].copy(),v=m['v'].copy(),stamp=m['t'],seq=m['seq'],
                    source=m['source'],frame=m['frame'],count=m['count'],slot=self.slot)
            else:self.watch=None
            if self.cfg.get('staged'):return out
            if 33<m['d']<78 and self.slot!='side':
                self.lens=34.;out.update(next_front_fov=34.)
            if m['d']<10 and self.slot=='high' and len(self.colleagues)>1:
                # Protect the observation angle for a change of vertical direction.
                # Relax the height reserve once the relative descent has ended.
                vel=xyz(out['vel'])
                gap=self.p[1]-m['x'][1]
                need=2.15+.54*max(0.,-m['v'][1])
                if m['v'][1]<-.55 and gap<need+.65:
                    vel[1]=max(vel[1],-.99+.47*min(1.5,need-gap))
                    vel=self.terrain.guide(self.p,limit(vel,self.cap))
                    out.update(vel=vel.tolist(),projected=show(self.p+2*vel),dynamic_height=True)
                out['aim'][0]=direction(out['yaw'],max(-16.,math.degrees(math.asin(np.clip(out['aim'][0][1],-1,1)))+10.)).tolist()
            return out
        w=self.watch
        if not w:return out
        # Released or retired local track. A prior photo cannot revive it.
        if w['key'] not in self.memory or k!=w['key']:
            self.watch=None
            return out
        if self.active_gap:return out
        age=self.t-w['stamp']
        if age>(9.0 if self.cfg.get('staged') else 12.0):
            self.watch=None
            return out
        if age<=.26:return out
        # Widen the search around the last observed direction as its age increases.
        # Unobserved predictions are never uploaded as detections.
        v=w['v'] if w['count']>1 else np.zeros(3)
        mid=np.clip(w['p']+min(age,8.)*v,self.lo+2,self.hi-2)
        ray=mid-self.p
        turn={'lead':0,'side':-1,'high':1}.get(w['slot'],0)
        spread=min(38,2+3.1*age)
        yaw=yaw_of(ray)+spread*(.42*turn+.55*math.sin(1.37*age+turn))
        pitch=math.degrees(math.asin(np.clip(unit(ray)[1],-1.,1.)))
        aim=direction(yaw,pitch+5*math.sin(.89*age+turn))
        dest=np.clip(mid+turn*direction(yaw+90)*min(13,age*1.65),self.lo+4,self.hi-4)
        vel=limit(.65*(dest-self.p),self.cap)
        vel=self.terrain.guide(self.p,vel)
        if self.t-self.report_q>2.25:self.signal='query';self.report_q=self.t
        self.lens=34. if norm(ray)>36. else 68.
        if w['seq']:self.used.add(w['seq'])
        out.update(skill='reacquire',next_front_fov=self.lens,vel=vel.tolist(),goal=show(dest),
            projected=show(self.p+vel*2),yaw=float(yaw),aim=[aim.tolist(),unit(D+.8*aim).tolist()],
            lookback=dict(frame=w['frame'],age=age,source=w['source'],index=w['key'],slot=w['slot']),
            target=None,track=None,source_seq=w['seq'],text=f"Old frame {w['frame']} age {age:.2f} s. Rescan the last bearing and await a fresh exposure.")
        self.last_skill='reacquire'
        return out
