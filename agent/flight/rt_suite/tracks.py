"""Causal target association and peer handoff independent of the scene generator."""
from collections import Counter,deque
import math
import numpy as np
from scipy.optimize import linear_sum_assignment
def sep(x,y):
    return math.hypot(x[0]-y[0],x[2]-y[2])
def rank(z):
    return [int(x) for x in z.get('suggest',[]) if str(x).isdigit() and 1<=int(x)<=38]
def simple(z):
    return {k:z.get(k) for k in ('xyz','dims','q','box','angle','suggest','fit','roof_distance','clipped','atlas_match','frame','i','j')}
def cap(v,speed):
    return v*min(1.,speed/max(.001,float(np.linalg.norm(v))))
class Track:
    def __init__(self,id,t,z):
        self.id=id;self.first=t;self.t=t
        self.x=np.array(z['xyz'],float);self.v=np.zeros(3)
        self.h=deque(maxlen=10);self.quality=0.;self.owner=-1
        self.n=0;self.w=Counter();self.used=set();self.since=None;self.moving=False
        self.code=0;self.appearance=None;self.strong=0;self.model_sources=set()
    def predict(self,t,adaptive):
        return self.x+self.v*min(t-self.t,2.) if adaptive else self.x
    def accept(self,t,z,adaptive):
        x=np.array(z['xyz'],float)
        if self.h and t>self.t:
            dt=t-self.t
            before,anchor=self.h[max(0,len(self.h)-4)]
            estimate=(x-anchor)/max(.01,t-before)
            estimate[1]=0
            v=cap(estimate,14.)
            prior=self.predict(t,True)
            self.v=.22*self.v+.78*v
            self.x=.88*x+.12*prior if adaptive else x
            if t-self.first>=.5:
                speed=float(np.linalg.norm(self.v))
                if speed>1.85:self.moving=True
                if speed<.92:self.moving=False
        else:self.x=x
        self.t=t;self.h.append((t,x));self.n+=1
        q=float(z['q']);self.quality=q
        self.frame=z['frame'];self.idx=z['j'];self.owner=z['i'];self.appearance=z['dims']
        strong=z.get('fit')==2
        self.strong+=int(strong)
        self.last_fit=2 if strong else 1
        weight=max(.04,q)**2*(1. if strong else .18)
        for i,c in enumerate(rank(z)[:3]):self.w[c]+=weight*(1,.18,.06)[i]
        hint=z.get('hint')
        if hint and hint['rid'] not in self.model_sources:
            self.model_sources.add(hint['rid'])
            self.w[hint['code']]+=min(1.2,.8+weight*.5)
        if self.w:self.code=self.w.most_common(1)[0][0]
    def model(self,source,code,quality):
        if source in self.used:return False
        self.used.add(source);self.w[code]+=min(2.,max(.2,quality*2))
        self.code=self.w.most_common(1)[0][0]
        return True
    def export(self,t):
        return dict(track=self.id,frame=self.frame,j=self.idx,i=self.owner,xyz=self.x.round(3).tolist(),
            vel=self.v.round(3).tolist(),age=round(t-self.t,4),code=self.code,moving=self.moving,n=self.n,q=self.quality,fit=self.last_fit,strong=self.strong)
class Bank:
    def __init__(self,adaptive=True):
        self.all={};self.serial=0;self.adaptive=adaptive
    def horizon(self,a):
        return 2.25 if a.moving else 5.
    def gate(self,a,t):
        gap=t-a.t
        size=2.6+min(6.,gap*(6. if a.moving else 4.)) if self.adaptive else 2.35
        return a.predict(t,self.adaptive),size
    def update(self,t,items):
        # A camera can contribute at most one proposal per cluster. Nearest-agent
        # evidence wins at a tie. No simulated identity or instance mask is read.
        groups=[]
        for z in sorted(items,key=lambda z:(bool(z['clipped']),-z['q'],z['i'],z['j'])):
            same=next((g for g in groups if sep(g[0]['xyz'],z['xyz'])<1.85 and all(a['i']!=z['i'] for a in g)),None)
            if same is not None:same.append(z)
            else:groups.append([z])
        prev=[a for a in self.all.values() if t-a.t<=self.horizon(a)]
        assigned={};obs=sorted([g[0] for g in groups],key=lambda x:(x['i'],x['j']))
        if prev and obs:
            cost=np.full((len(prev),len(obs)),1e6)
            for m,a in enumerate(prev):
                pred,gate=self.gate(a,t)
                for j,z in enumerate(obs):
                    d=sep(pred,z['xyz'])
                    if d>gate:continue
                    score=d
                    if self.adaptive:
                        cats=rank(z)
                        if cats and a.code and a.code not in cats[:2]:score+=.78
                        score+=min(1.4,abs(float(z['dims'][0])-float(a.appearance[0]))*.27)
                    cost[m,j]=score
            for m,j in zip(*linear_sum_assignment(cost)):
                if cost[m,j]<1e5:assigned[j]=prev[m]
        sample=[]
        for j,z in enumerate(obs):
            a=assigned.get(j)
            if a is None:
                self.serial+=1;a=Track(self.serial,t,z);self.all[a.id]=a
            a.accept(t,z,self.adaptive);sample.append(a.export(t))
        for i in list(self.all):
            if t-self.all[i].t>max(6.,self.horizon(self.all[i])):del self.all[i]
        return sample
def distance_phase(p,x):return float(math.hypot(p[0]-x[0],p[2]-x[2]))
def routes(n):
    k=int(math.isqrt(n));assert k*k==n
    d=240./k
    return np.array([[480+d*(j%k+.5),60.+(j%3)*1.5,840+d*(j//k+.5)] for j in range(n)])
class Pilot:
    def __init__(self,i,homes,tracking=True):
        self.i=i;self.p=homes[i].copy();self.home=self.p.copy();self.homes=homes
        self.look=np.array([0.,0.,0.]);self.v=np.zeros(3)
        self.local=Bank(True);self.tracking=tracking;self.intent=None;self.last=None
        self.next=0.;self.rid=None;self.control=None;self.last_update=-1
        self.focus_until=-1.;self.focus=None
    def view(self):
        return dict(i=self.i,pos=self.p.tolist(),aim=(self.p+[0,-self.p[1]+3,0]+self.look).tolist(),fov=68.)
    def request(self,frame,items,catalog):
        parts=[]
        for a in sorted(items,key=lambda z:(not z['moving'],z['q']<.6,-z['q']))[:6]:
            j=a['j'];item=frame['items'][j]
            parts.append(dict(key=a['track'],box=item['box'],dims=item['dims'],top=rank(item)[:4],moving=a['moving']))
        prompt=('You observe the Tokyo simulation. Image 1 is the current aerial view and image 2 the public guide. Identify vehicle body structures. Sizes and proposed classes are estimates. '
          'Review one local key and return its guide code with scan, verify or follow. Prioritize sustained observation of moving vehicles. '
          'If there are no candidates, use key 0, code 0 and scan. Return only JSON in English {"key":0,"code":0,"skill":"scan","why":"short evidence"}.\n'
          +catalog+'\nObservations '+str(parts))
        return prompt,parts
    def receive_model(self,q,t):
        r=q['parsed']
        if not r:return
        if t-q['issued_sim']>5.0:q['status']='expired';return
        k=r.get('key');code=r.get('code');skill=r.get('skill')
        if type(k)!=int or type(code)!=int or skill not in ('scan','verify','follow'):q['status']='invalid_option';return
        if not k and not code and skill=='scan':
            self.focus=None;self.focus_until=-1.
        else:
            option=next((z for z in q['options'] if z['key']==k),None)
            if not option or not 1<=code<=38:q['status']='invalid_option';return
            target=self.local.all.get(k)
            if not target or t-target.t>.75:q['status']='lost';return
            if not target.model(q['context']['frame'],code,target.quality):q['status']='duplicate';return
            self.focus=k;self.focus_until=t+3.
            target.hint=dict(rid=q['rid'],key=k,code=code,source_frame=q['context']['frame'])
        self.rid=q['rid'];self.intent=skill;self.last_update=t
        q.update(status='applied',applied_t=t)
    def decide(self,t,peers):
        # All positions are from local observations or prior, delivered peer reports.
        dt=.25
        sweep=[math.sin(.68*t+self.i),0,math.cos(.68*t+self.i)]
        aim=np.array(sweep)*6.;from_msg=None;action='scan';target=None
        self.last=None
        candidates=[]
        if self.tracking:
            for msg in peers:
                if t-msg['t']>.6:continue
                for x in msg['items']:
                    if not x['moving']:continue
                    p=np.array(x['xyz'])+np.array(x['vel'])*.65
                    distances=np.linalg.norm((self.homes-p)[:,[0,2]],axis=1)
                    rankid=np.argsort(distances)
                    if self.i not in rankid[:2] or distances[self.i]>53:continue
                    cost=distances[self.i]+(0 if rankid[0]==self.i else 10.)
                    candidates.append((cost,p,msg['seq']))
            for x in self.local.all.values():
                if x.moving and t-x.t<=.5 and sep(self.p,x.x)<43:
                    candidates.append((sep(self.p,x.x)-5.,x.predict(t+.45,True),None))
        if self.focus and t<self.focus_until and self.intent!='scan':
            a=self.local.all.get(self.focus)
            if a and t-a.t<=.5 and (a.moving or self.intent=='verify'):candidates.append((-1.,a.predict(t+.35,True),None))
        if candidates:
            _,target,from_msg=min(candidates,key=lambda z:z[0]);offset=target-self.p;offset[1]=0
            aim=cap(offset,18.);action='handoff' if from_msg else 'observe'
        self.look+=cap(aim-self.look,3.6)
        vgoal=cap((self.home+self.look*.46-self.p)*.7,3.6)
        self.v+=cap(vgoal-self.v,dt*2.)
        self.p+=self.v*dt
        self.control=dict(i=self.i,act=action,source=from_msg,rid=self.rid if t-self.last_update<=3 else None,
              target=None if target is None else target.round(3).tolist(),next_view=self.view())
        return self.control
