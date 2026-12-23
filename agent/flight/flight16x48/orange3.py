"""Ablatable observers in the Tokyo benchmark. No global identities or simulator poses."""
from collections import defaultdict, deque
import math
import numpy as np
from continuity import ContinuityPilot
from world import norm,limit,unit,direction,UP,D
from agents import xyz,show

class Orange3(ContinuityPilot):
    def __init__(self,*args):
        super().__init__(*args)
        self.options=set(self.cfg['factors'])
        self.trail=defaultdict(lambda:deque(maxlen=6))
        self.handover=None
        self.book=None
    def observe(self,t,pose,frames):
        super().observe(t,pose,frames)
        for k,m in self.memory.items():
            if m['age']>.26:continue
            q=self.trail[k]
            if q and q[-1][0]==m['t']:continue
            if q and m['t']-q[-1][0]>.26:q.clear()
            q.append((m['t'],m['p'].copy(),m['v'].copy()))
    def question(self):
        q=super().question()
        if 'relay' in self.options and self.handover:
            q=q.replace('Last tool result','Latest handover warning '+str(self.handover)+'. Use peer predictions for assignments only. Verify by sight.\nLast tool result')
        return q
    def motion(self,m):
        q=self.trail[self.focus]
        v=m['v'];a=m['acc']
        if len(q)>=4:
            # Compare velocities over two adjacent half-second windows where possible.
            if len(q)>=5:
                av=(q[-1][1]-2*q[-3][1]+q[-5][1])/.25
            else:av=(q[-1][2]-q[-4][2])/.75
            a=limit(.72*av+.28*a,2.)
            v=limit(.47*v+.53*((q[-1][1]-q[-3][1])*2+.24*a),4.)
        return v,a
    def relief(self,m,v,a):
        # Local geometric ranking. A request from the previous packet is not a new view.
        x=m['x'];rows={};refs=[];requested=[];ack=[]
        def margin(p,w):
            delta=p-x
            pred=delta+.86*(w-v)-.37*a
            return max(norm(delta),norm(pred)-.49)
        rows[self.i]=margin(self.p,self.v)
        for j,p,z in self.team_positions():
            if z['focus'] is None or self.t-z['t']>.51:continue
            if norm(xyz(z['focus'])+v*(self.t-z['t'])-x)>2.1:continue
            if norm(p-x)>14.:continue
            score=margin(p,xyz(z['vel']))
            if z.get('seen_age') is None or z['seen_age']>.5:score+=.55
            rows[j]=score;refs.append(z['seq'])
            intent=z.get('relay') or {}
            if intent.get('need') and intent.get('next')==self.i:
                requested.append(j);ack.append(z['seq'])
        rank=sorted(rows,key=lambda j:(round(rows[j],1),j))
        pick=next((j for j in rank if j!=self.i),None)
        need=bool(rows[self.i]>4.72 or self.t-m['own']>.26)
        if requested:self.book=(self.focus,self.t)
        active=bool(self.book and self.book[0]==self.focus and self.t-self.book[1]<=.75)
        role='relief' if active else 'hold' if rank[0]==self.i else 'reserve'
        self.handover=dict(role=role,need=need,next=pick if need else None,from_ids=requested,
            estimate=round(rows[self.i],3),state_refs=refs,ack=ack)
        return active,rank[0]==self.i
    def act(self):
        out=super().act()
        self.handover=None
        k=self.focus;m=self.memory.get(k)
        if not m or out['target'] is None or m['age']>.26 or self.active_gap or m['d']>14:return out
        v,a=self.motion(m);x=m['x'];d=m['d'];axis=unit(x-self.p)
        active=first=False
        if 'relay' in self.options and d<11:
            active,first=self.relief(m,v,a)
            out.update(relay=self.handover)
            h=self.handover
            out['text']+=f" Projected separation {h['estimate']:.2f} m,{h['role']}. "
            if h['next'] is not None:out['text']+=f" Request U{h['next']:02d} relief. "
        # The estimates below are not counted as detections.
        w=xyz(out['vel']).copy()
        bend=False
        lateral=np.zeros(3)
        if 'turn' in self.options and self.slot=='side' and len(self.trail[k])>=5 and norm(v)>1.5:
            curve=a-unit(v)*(unit(v)@a)
            if norm(curve)>.82:
                lateral=unit(curve);bend=True
                omega=min(.72,norm(curve)/norm(v))
                arc=x+3.80*lateral
                ref=v*max(.35,1.-3.80*omega/norm(v))
                off=arc-self.p
                inner=ref+limit(off*.86,math.sqrt(2.5*norm(off)))
                # Preserve close range when already covering, cut across a longer turn otherwise.
                r=float(np.clip((d-3.9)*.58,.14,1.))
                w=w*(1-r)+inner*r
                out['turn_check']=dict(rate=round(omega,3),blend=round(r,3))
        shaped=False
        if 'hold' in self.options and d<8.5:
            # The 20 Hz plant cannot accomplish an arbitrary velocity step in one exposure.
            # Use the relative radial and tangential rates to damp the next change early.
            diff=v-self.v
            recede=diff@axis
            tangent=diff-axis*recede
            desired=3.82
            urgency=(active or first)
            if urgency:desired=3.74
            radial=3.6*(d-desired)+3.52*recede+float(tangent@tangent)/max(2.,d)
            radial=float(np.clip(radial,-4.,4.))
            delta=a+axis*radial+tangent*2.15
            if self.slot=='high':
                high=UP-axis*axis[1]
                delta+=.34*high*float(np.clip(x[1]+1.7-self.p[1],-.65,1.0))
            for j,p,z in self.team_positions():
                away=self.p-p;length=norm(away)
                if length>4.25:continue
                rr=unit(away)
                closing=(xyz(z['vel'])-self.v)@rr
                deficit=2.57-length+.66*max(0.,closing)
                if deficit>0:delta+=rr*min(2.3,deficit*3.5)
            accel=limit(delta,2.)
            proposed=self.v+.25*accel
            mix=float(np.clip((8.5-d)/3.,0.,1.))
            if bend:mix*=float(np.clip(1.-(d-3.8)*.66,0.,1.))
            w=mix*proposed+(1-mix)*w
            out['regulation']=dict(d=round(d,3),rate=round(float(recede),3),tangent=round(norm(tangent),3),acc=show(accel),weight=round(mix,3))
            shaped=True
        if active and d>4.30:
            # A named relief observer matches the estimated motion without waiting
            # for the next high-level model call. Keep the primary observing too.
            lead=x+v*.88+a*.32
            point=lead-self.p
            alt=limit((point-axis*3.8)/.88,self.cap)
            weight=float(np.clip((d-3.98)*.34,0.,.60))
            w=w*(1-weight)+alt*weight;shaped=True
        if shaped or bend:
            if d>4.5 or not shaped:
                for j,p,z in self.team_positions():
                    if norm(self.p-p)<2.85:w+=unit(self.p-p)*(2.85-norm(self.p-p))*.65
            w=self.terrain.guide(self.p,limit(w,self.cap))
            out.update(vel=w.tolist(),projected=show(self.p+w*2),goal=show(self.p+w*2))
        if 'camera' in self.options and d<10 and len(self.colleagues)>=2 and self.slot in ('lead','high'):
            # A common vertical view is particularly fragile when all three are below.
            tilt=math.degrees(math.asin(float(np.clip(out['aim'][0][1],-1,1))))
            bound=-21. if self.slot=='lead' else -5.
            if tilt<bound:
                out['aim'][0]=direction(out['yaw'],bound).tolist()
                out['camera_split']=dict(original=tilt,selected=bound)
                out['text']+=' Keep an oblique front view and cover underneath with the nadir camera.'
        return out
