"""Independent observers for the virtual district. No scene state or global track number."""
import json, math
from pathlib import Path
from functools import lru_cache
import numpy as np
import roles
import search_route
from agents import Pilot,xyz,show,pretty
from world import norm,limit,unit,direction,yaw_of,rot,UP,D
@lru_cache(None)
def guide():
    r=json.loads(Path(__file__).with_name('orange_team.json').read_bytes())
    return r['role']+'. '+r['objective']+'\n'+'\n'.join(f'{k} uses {v[1]}, {v[0]}. Then {v[2]}' for k,v in r['skills'].items())

class OrangePilot(Pilot):
    def __init__(self,*args):
        super().__init__(*args)
        self.slot=None;self.colleagues=[];self.last_visual=None;self.group_key=None
        self.active_gap=False;self.held=None;self.report_q=-100.;self.trace={}
    def observe(self,t,pose,frames):
        super().observe(t,pose,frames)
        search_route.visits(self)
    def question(self):
        s=super().question().replace(roles.desc(0),guide())
        if self.trace:
            text='Previous team assignments '+json.dumps(self.trace,ensure_ascii=False)
            if self.active_gap:text+='. Lost close contact. Consider reacquire with query_track.'
            elif self.slot=='high':text+='. Provide an overhead view distinct from the side view. '
            elif self.group_key and len(self.colleagues)>1:text+='. A peer is already observing this contact. Keep ongoing close sight. Other aircraft may take over or disperse as needed.'
            s=s.replace('Last tool result',text+'\nLast tool result')
        if self.cfg.get('reserve'):
            s=s.replace('Provide an overhead view distinct from the side view','Provide overhead relief with about 6 m of height margin while others stay close')
        return s
    def accept(self,rid,r,t):
        event=super().accept(rid,r,t)
        event['result'].update(last_coordination=self.trace.copy())
        return event
    def select(self):
        proposed=roles.assigned(self)
        current=self.memory.get(self.focus)
        self.active_gap=False
        if current is not None:
            age=current['age'];d=current['d']
            if age>(1.25 if self.cfg.get('staged') else .26) and age<5.25 and self.held==self.focus and d<38:
                # If the local tracker restarted, hand over only to a plausible fresh
                # candidate not already covered by a different confirmed group.
                choices=[]
                for k in self.active:
                    n=self.memory[k]
                    if n['age']>.3:continue
                    sep=norm(n['x']-current['x'])
                    if sep<min(22.,1.8+age*age*1.2) and n['t']>current['t'] and n['count']<age/.25+2:
                        choices.append((sep,k))
                if choices:return min(choices)[1]
                self.active_gap=True
                return self.focus
            if age<=.26 and d<=5.25 and self.t-current['own']<=.26:
                # Protect a live viewing interval. Let the other observer move
                # on when a duplicate has not yet entered the same interval.
                return self.focus
            if proposed is None and age<=3. and self.t-current['own']<=3. and d<140 and current['count']>=3:
                if not any(s['focus'] is not None and norm(xyz(s['focus'])-current['x'])<4
                           and norm(p-current['x'])<d+3 for _,p,s in self.team_positions()):
                    return self.focus
        return proposed
    def set_group(self,k,m):
        x=m['x']
        members=[self.i];refs=[]
        for j,p,s in self.team_positions():
            if s['focus'] is None:continue
            pred=xyz(s['focus'])+min(.5,self.t-s['t'])*m['v']
            if norm(pred-x)<(3.4 if not self.active_gap else 7.):
                members.append(j);refs.append(s['seq'])
        members.sort()
        prev=self.group_key
        if prev!=k or not self.active_gap:
            index=members.index(self.i)
            self.slot=('lead','high','side')[min(2,index)] if len(members)>1 else 'lead'
            self.colleagues=members
            self.group_key=k
        if m['age']<=.26 and m['d']<17 and m['count']>=3:self.held=k
        self.trace=dict(slot=self.slot,members=self.colleagues,reference=refs,own_age=round(self.t-m['own'],2) if m['own']>=0 else None,
            picture_age=m['age'],gap=self.active_gap,frame=m['frame'])
    def close_view(self,k,m,aim,turn):
        # Keep one observer high. At close range adapt its horizontal bearing to
        # actual motion, so short obstacle avoidance changes do not cause an orbit.
        if self.slot is None or self.group_key!=k:self.set_group(k,m)
        radius=3.8
        normal=-aim
        level=normal.copy();level[1]=0.
        if norm(level)<.03:level=direction(self.pose['yaw']+180)
        level=unit(level)
        if self.slot=='high':
            target_y=.84
        elif self.slot=='side':target_y=.18
        else:target_y=-.07
        off=unit(level*math.sqrt(1-target_y*target_y)+UP*target_y)
        delta=off-normal*(off@normal)
        bias=limit(delta*(.97 if self.slot=='high' else .53),.69)
        # Independently delivered forecasts, not other aircraft objects.
        for j,q,s in self.team_positions():
            rel=self.p-q
            if norm(rel)>4.:continue
            tangent=rel-normal*(rel@normal)
            if norm(tangent)>.03:bias+=unit(tangent)*max(0.,3.28-norm(rel))*.82
        gap=m['d']-radius
        closing=float((self.v-m['v'])@aim)
        radial=float(np.clip(gap*1.66-.31*closing,-.7,math.sqrt(max(.25,2.65*max(gap,0.)))))
        feed=m['v']+m['acc']*.32
        return limit(feed+aim*radial+limit(bias,1.05),self.cap)
    def act(self):
        out=super().act()
        k=self.focus;m=self.memory.get(k);slot=self.slot
        if m is None:
            self.trace={};self.group_key=None;self.slot=None;self.colleagues=[]
            turn=self.plan.get('turn',0)
            wp=roles.sector(self,turn)
            # Redetermine the current sector when a model waypoint has expired.
            move=xyz(out['vel'])
            if norm(xyz(out['goal'])-wp)>1.:
                move=self.terrain.guide(self.p,unit(wp-self.p)*self.cap)
            move=search_route.bypass(self,wp,move)
            yaw=yaw_of(wp-self.p)+57.*math.sin(self.t*.69+self.i*1.64)+turn*12.
            aim=direction(yaw,-23.)
            down=unit(D+direction(yaw+55.*math.sin(self.t*.28+self.i))*.55)
            self.lens=34. if self.plan.get('tool') in ('scan_sector','query_track') else 68.
            out.update(vel=move.tolist(),goal=show(wp),yaw=yaw,projected=show(self.p+move*2),
                aim=[aim.tolist(),down.tolist()],next_front_fov=self.lens,
                survey=dict(fan=self.slot_id,leg=list(self.leg) if self.leg else None,visited=int((self.visited>=0).sum())))
            return out
        self.set_group(k,m)
        slot=self.slot;age=m['age'];d=m['d']
        aim=unit(m['x']-self.p)
        if self.active_gap:
            # Bounded duration and finite memory. The three views deliberately do
            # not sweep together. Hold local coverage instead of flying out of it.
            h=min(2.4,age)
            center=m['p']+m['v']*h
            yaw=yaw_of(aim)
            sign=1 if slot=='side' else -1
            if slot=='high':
                shift=UP*4.6
                yaw+=math.sin(age*1.9)*min(70,age*22)
                pitch=-11 if age<1.5 else 12.*math.sin(2*age)
            else:
                shift=direction(yaw+sign*92)*min(age*1.7,5.)
                yaw+=sign*min(112.,age*27.)*math.sin(age*1.65)
                pitch=-12 if slot=='lead' else 6
                if age>2.0:pitch+=23*math.sin(age*2.3+sign)
            aim=direction(yaw,pitch)
            dest=np.clip(center+shift,self.lo+5,self.hi-5)
            vel=limit(.68*(dest-self.p)+math.exp(-age*.95)*m['v'],self.cap)
            vel=self.terrain.guide(self.p,vel)
            self.lens=68.
            out.update(skill='reacquire',vel=vel.tolist(),goal=show(dest),projected=show(self.p+vel*2),yaw=yaw,
                aim=[aim.tolist(),unit(D+direction(yaw)*.76).tolist()],next_front_fov=self.lens)
            self.last_skill='reacquire'
            if self.t-self.report_q>=2.25:
                self.signal='query';self.report_q=self.t
        else:
            # Project by a fraction of a sensing period to compensate for image
            # motion. Keep the body-down view available for overhead passes.
            ray=m['x']-self.p+(m['v']-self.v)*.22
            aim=unit(ray);yaw=yaw_of(aim)
            if 6.5<d<14. and m['age']<.51:
                # Start damping strong closing speeds while there is room to brake.
                closing=float((self.v-m['v'])@aim)
                if closing>0. and d<3.8+closing*.45+closing*closing/3.1:
                    move=self.terrain.guide(self.p,self.close_view(k,m,unit(m['x']-self.p),turn=0))
                    out.update(vel=move.tolist(),goal=show(self.p+move*2),projected=show(self.p+move*2))
            if d<16:
                current=out['vel']
                if d>6.5 and slot=='high':
                    rise=np.clip((m['x'][1]+2.8-self.p[1])*.44,-.3,1.25)
                    vel=limit(xyz(current)+rise*UP,self.cap)
                    vel=self.terrain.guide(self.p,vel)
                    out.update(vel=vel.tolist(),goal=show(self.p+2*vel),projected=show(self.p+vel*2))
                if d<=5. and self.t-m['own']<=.26:
                    out['skill']='follow';self.last_skill='follow'
                self.lens=68.
                out.update(yaw=yaw,aim=[aim.tolist(),unit(aim+D*(.67 if slot=='high' else 1.05)).tolist()],next_front_fov=68.)
        if self.cfg.get('reserve') and not self.active_gap and d<24:
            if slot=='high' and len(self.colleagues)>=2:
                # A complementary observer preserves a vertical observation
                # window and need not contribute to the close-band score.
                margin=min(6.2,max(1.4,self.hi[1]-3.-m['x'][1]))
                anchor=m['x']+UP*margin
                forecast=m['v']+.30*m['acc']
                forecast[1]=max(-1.65,forecast[1])
                err=anchor-self.p
                correction=limit(.96*err,math.sqrt(2.40*norm(err)))
                high_speed=forecast+correction
                high_speed[1]=max(-1.85,high_speed[1])
                for j,q,s in self.team_positions():
                    d0=self.p-q
                    if norm(d0)<3.45:high_speed+=unit(d0)*(3.45-norm(d0))
                vel=self.terrain.guide(self.p,limit(high_speed,self.cap))
                # A steep view is covered by the down camera. Keep the front
                # camera level enough to react when a peer reports rapid climb.
                ya=out['yaw'];elev=np.degrees(np.arcsin(np.clip(aim[1],-1.,1.)))
                front=direction(ya,float(np.clip(elev+15,-14,42)))
                self.lens=68.
                out.update(goal=show(anchor),vel=vel.tolist(),projected=show(self.p+vel*2),
                    aim=[front.tolist(),unit(aim+D*.23).tolist()],next_front_fov=68.,reserve=True)
                self.trace['reserve_height']=round(margin,2)
            elif slot=='lead':
                out['aim'][0]=unit(aim+.29*UP).tolist()
        desc={'lead':'continuous sight','high':'overhead support','side':'side relief'}[slot]
        out.update(coordination=self.trace,text=desc+' - '+('coordinated local rescan' if self.active_gap else 'team assignments')+' '+','.join('U%02d'%i for i in self.colleagues)+'. '+out['text'])
        if self.active_gap and self.cfg.get('staged'):
            from staged import search
            return search(self,out)
        return out
