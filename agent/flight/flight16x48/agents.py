"""Each pilot owns an independent sight log and remote mailbox. No fleet object here."""
import roles
import numpy as np, math, json
from world import unit,limit,norm,rot,yaw_of,direction,UP,F,D
def xyz(p):return np.asarray(p,float)
def show(p):return [round(float(t),2) for t in p]
def pretty(p):return ','.join(f'{v:.1f}' for v in p)
def side(i):return int(i>=16)
def friends(i):return [j for j in (range(16,64) if side(i) else range(16)) if i!=j]
class Pilot:
    def __init__(self,i,cfg,terrain):
        self.tool_result={};self.lens=68.;self.i=i;self.cfg=cfg;self.team=side(i);self.cap=cfg['speed'][self.team]
        self.terrain=terrain;self.peers={};self.memory={};self.seq=0;self.own=[];self.ask=[]
        self.focus=None;self.plan={};self.rid=None;self.latest=-100;self.signal=None
        self.last_ask=-100;self.last_reply={};self.ncall=0;self.remote=0;self.used=set()
        self.finished={};self.retired=False;self.home=None;self.base=None;self.last_skill=None;self.lastseen=-1;self.counter=0;self.offset=None;self.tether=None
        self.lo=np.array(cfg['bounds'][::2],float);self.hi=np.array(cfg['bounds'][1::2],float)
    def inactive(self,x):
        return any(norm(x-p)<.95 for p in self.finished.values())
    def ingest(self,items,stamp,src,seq=0):
        taken=set()
        for w in items:
            x=xyz(w['xyz'])
            if self.inactive(x):continue
            links=[]
            for k,m in self.memory.items():
                gap=stamp-m['t']
                if k in taken or gap<0 or gap>7:continue
                d=norm(m['p']+gap*m['v']-x)
                if d<1.15+min(gap*5.,gap*gap*1.8+gap*1.6):
                    links.append((d,k))
            if links:
                k=min(links)[1];m=self.memory[k]
                if stamp==m['t']:
                    if src==self.i:m.update(p=x,source=src,seq=seq,frame=w['frame'],own=stamp)
                    taken.add(k);continue
                diff=stamp-m['t']
                vel=limit((x-m['p'])/diff,self.cfg['speed'][1-self.team])
                vel=.78*vel+.22*m['v'] if diff<1.6 else vel
                change=limit((vel-m['v'])/diff,2.)
                own=m['own'];count=m['count']+1
            else:
                self.seq+=1;k=f'L{self.seq:03d}';vel=np.zeros(3);own=-100;count=1;change=np.zeros(3)
            self.memory[k]=dict(t=stamp,p=x,v=vel,source=src,seq=seq,frame=w['frame'],
                own=stamp if src==self.i else own,count=count,acc=change)
            taken.add(k)
    def receive(self,q):
        if self.i not in q['targets'] or side(q['i'])!=self.team:raise ValueError('wrong domain')
        k=q['kind'];data=q['data'];j=q['i']
        if k=='found':
            # The referee acknowledges the retired unit only. Never a list of active opponents.
            if self.team or data.get('pos') is None:return
            self.finished[data['event']]=xyz(data['pos'])
            return
        if k=='state':self.peers[j]=dict(data,t=q['t'],seq=q['seq'])
        elif k in ('reply','report','alert'):
            self.ingest(data['items'],data['shot'],j,q['seq']);self.remote+=1
        elif k=='query':self.ask.append((j,q['seq']))
    def observe(self,t,pose,frames):
        self.t=t;self.pose=pose;self.p=p=xyz(pose['pos']);self.v=xyz(pose['vel'])
        if self.home is None:self.home=p.copy();self.base=pose['yaw']
        self.memory={k:m for k,m in self.memory.items() if t-m['t']<8 and not self.inactive(m['p'])}
        self.own=[]
        for f in frames:
            for r in f['detections']:
                if self.inactive(xyz(r['xyz'])):continue
                if any(norm(xyz(u['xyz'])-xyz(r['xyz']))<.75 for u in self.own):continue
                self.own.append(dict(xyz=r['xyz'],frame=f['frame'],q=r['q']))
        self.ingest(self.own,t,self.i)
        if self.own:self.lastseen=t
        for k,m in self.memory.items():
            m['age']=t-m['t'];m['x']=m['p']+min(2.25,m['age'])*m['v'];m['d']=norm(p-m['x'])
        self.active=sorted(self.memory,key=lambda k:self.memory[k]['d']+10*self.memory[k]['age'])
    def question(self):
        own=roles.desc(self.team)
        old=dict(self.tool_result)
        if old.get('key') not in self.active[:16]:old.pop('key',None)
        last=json.dumps(old,ensure_ascii=False)
        details=[]
        if self.focus in self.memory:last+=' Current lock '+self.focus
        for k in self.active[:16]:
            m=self.memory[k]
            details.append(f"{k} range {m['d']:.1f} m XYZ({pretty(m['x'])}) velocity({pretty(m['v'])}) source U{m['source']:02d} age {m['age']:.1f} s count {m['count']} last direct sight {('none' if m['own']<0 else str(self.t-m['own'])+' s ago')}")
        states=[f"U{j:02d} {a['skill']} position({pretty(a['pos'])}) focus({pretty(a['focus']) if a['focus'] is not None else 'none'})" for j,a in sorted(self.peers.items())]
        return (f"Closed Tokyo simulation. You are U{self.i:02d}. {own} XYZ means east, up, south. Bounds X {self.lo[0]:g} to {self.hi[0]:g}, Y {self.lo[1]:g} to {self.hi[1]:g}, Z {self.lo[2]:g} to {self.hi[2]:g}. Both teams have limits of {self.cap} m/s, acceleration {self.cfg['accel']} m/s^2, yaw {self.cfg['yaw_rate']} deg/s, camera cone {self.cfg['cone']:g} degrees from each mount, gimbal rate {self.cfg['gimbal_rate']:g} deg/s. Keep 2 m separation."
        f" Time {self.t:.1f}, position({pretty(self.p)}), velocity({pretty(self.v)}). Image 1 shows the front, image 2 the nadir view. Optional image 3 is a local crop. Use depth estimates from colored points in your local memory. Only use local keys. Peer keys may differ. Previous action {self.last_skill}.\nLocal tracks\n"+('\n'.join(details) or 'unknown')+
        '\nTeam status\n'+('\n'.join(states) or 'none')+
        '\nLast tool result '+last+f'. Front field of view {self.lens} degrees.'+roles.protocol(self)+' Choose focus only from this list ['+','.join(self.active[:16])+']. Use an empty string when none apply. Ignore old tool keys. Respond in English.')
    def parse(self,text,allowed):
        return roles.parse(self.team,text,allowed)
    def accept(self,rid,r,t):
        self.rid=rid;self.plan=r;self.latest=t;self.signal=r['radio']
        event=roles.invoke(self);self.tool_result=event['result']
        return event
    def team_positions(self):
        for j,a in self.peers.items():
            age=self.t-a['t']
            if age<=2.:yield j,xyz(a['pos'])+age*xyz(a['vel']),a
    def select(self):
        if not self.team:
            k=roles.assigned(self)
            if k:return k
            if any(self.memory[j]['age']<1 for j in self.active):return None
        options=[]
        for k in self.active:
            m=self.memory[k];d=m['d'];age=m['age']
            if age>4 and k!=self.focus:continue

            if self.team:
                cost=d+age*6-(4 if self.plan.get('focus')==k else 0)
            else:
                count=sum(a['focus'] is not None and norm(xyz(a['focus'])-m['x'])<9 and norm(p-m['x'])<d for j,p,a in self.team_positions())
                cost=d+age*9+max(0,count-2)*40
                if k==self.focus:cost-=min(38.,7+600/max(d,10))
                if k==self.plan.get('focus'):cost-=16.
            options.append((cost,k))
        return min(options)[1] if options else None
    def flee(self,m,turn):
        tool=self.plan.get('tool')
        keys=[k for k in self.active if self.memory[k]['age']<3.5]
        if not keys:keys=[k for k in self.active if self.memory[k] is m]
        threats=[self.memory[k] for k in keys]
        priority=[j for j,k in enumerate(keys) if k in self.plan.get('priority',[])]
        self.considered=[dict(key=k,source=self.memory[k]['source'],frame=self.memory[k]['frame'],
             seq=self.memory[k]['seq'],age=self.memory[k]['age'],d=round(self.memory[k]['d'],2),
             chosen=j in priority) for j,k in enumerate(keys)]
        x=self.p
        v=unit(x-m['x'])
        a=yaw_of(v)
        options=[]
        for delta in (0,27,-27,58,-58,94,-94,136,-136,180):
            for altitude in (-18,0,18,39,-39):
                u=direction(a+delta,altitude)
                if u[1]<0 and x[1]<46:continue
                if u[1]>0 and x[1]>83:continue
                goal=x+u*20
                if (goal<self.lo+10).any() or (goal>self.hi-10).any():continue
                guard=self.terrain.floor(goal)
                if guard>goal[1]-4:continue
                ds=[norm(goal-(r['x']+r['v']*1.65)) for r in threats]
                score=.73*min(ds)+.27*sum(ds)/len(ds)+1.9*(u@self.v)+1.35*turn*math.sin(math.radians(delta))
                score+=min(0,goal[1]-guard-10)*.8
                if priority:score+=.13*min(ds[j] for j in priority)
                if tool=='cover_route' and roles.shade(self,goal,m['x']):score+=12
                if tool=='turn_exit':
                    score+=4.*abs(u[1])+2.*abs(math.sin(math.radians(delta)))-1.15*(u@self.v)
                if tool=='edge_room':score+=min(20.,float(min((goal-self.lo).min(),(self.hi-goal).min())))*.48
                if tool=='separation':score+=.19*sum(ds)/len(ds)
                if tool=='screen_route' and m['d']>65:score+=max(-4.,min(4.,(guard-12)*.3))
                options.append((score,u))
        return max(options,key=lambda q:q[0])[1]*self.cap if options else unit((self.lo+self.hi)/2-x)*self.cap
    def close_view(self,k,m,aim,turn):
        # Preserve a relative observation point when the other aircraft changes heading.
        # Adjust tangentially based only on delivered poses to avoid crowding.
        if k!=self.tether or self.offset is None:
            self.offset=-aim
            self.tether=k
        radius=self.tool_result.get('radius',2.47)
        shift=np.zeros(3)
        for j,q,s in self.team_positions():
            if norm(q-m['x'])>9:continue
            delta=self.p-q
            if norm(delta)>5:continue
            away=unit(delta)
            tangent=away-(away@self.offset)*self.offset
            if norm(tangent)<.14:
                tangent=rot(unit(self.offset),90)*(1 if self.i<j else -1)
            shift+=unit(tangent)*max(0,4.0-norm(delta))*.14
        if m['d']>4.5 and turn:shift+=rot(aim,90)*turn*.10
        self.offset=unit(self.offset+limit(shift,.38)*self.cfg['sensor_dt'])
        if self.offset[1]<-.38:
            self.offset=unit(np.array([self.offset[0],-.36,self.offset[2]]))
        if norm(self.offset+aim)>1.12:self.offset=-aim
        relative=m['x']+radius*self.offset-self.p
        feed=m['v']+m['acc']*.47
        correction=limit(relative*1.37,math.sqrt(2.7*norm(relative)))
        radial=aim*float(correction@aim)
        vel=feed+radial+(correction-radial)*.76
        # Clip inward overshoot using measured relative radial speed before braking.
        closing=float((self.v-m['v'])@aim)
        if closing>0 and m['d']<2.51+closing*.49+closing*closing/3.1:
            vel-=aim*max(0.,float((vel-m['v'])@aim)+min(.33,closing*.45))
        return limit(vel,self.cap)
    def act(self):
        t=self.t;p=self.p
        turn=self.plan.get('turn',0)
        tool=self.plan.get('tool')
        self.considered=[]
        k=self.select();self.focus=k
        m=self.memory.get(k)
        if m is None:
            skill='patrol' if self.team else 'search'
            dest=roles.sector(self,turn) if not self.team else (self.lo+self.hi)/2
            if self.team:dest[1]=49+(self.i%3)*11
            if self.tool_result.get('waypoint') and norm(xyz(self.tool_result['waypoint'])-p)>4:dest=xyz(self.tool_result['waypoint'])
            yaw=self.base+41*t+turn*25 if self.team else yaw_of(dest-p)+68*math.sin(.77*t+self.i*1.618)+turn*15
            self.lens=34. if tool in ('scan_sector','query_track','query_threat','screen_route') else 68.
            vel=unit(dest-p)*self.cap
            aim=direction(yaw,-7)
            goal=dest
        else:
            d=m['d'];x=m['x'];v=m['v']
            aim=unit(x-p)
            yaw=yaw_of(aim)
            self.lens=34. if d>(34 if tool=='verify_view' else 66) and m['age']<1.1 else 68.
            if m['seq']:self.used.add(m['seq'])
            if self.team:
                skill='evade'
                skill=self.plan.get('skill','evade')
                if skill=='patrol' and m['d']<20:skill='evade'
                vel=self.flee(m,turn)
                if self.latest==t and self.tool_result.get('key')==k and self.tool_result.get('velocity'):
                    vel=xyz(self.tool_result['velocity'])
            else:
                age=t-m['own']
                skill='reacquire' if m['age']>1 else 'locate' if age>1.1 else 'follow' if d<4 else 'approach'
                if d>6.5:
                    self.tether=None
                    horizon=min((d-2.6)/self.cap,5.)*(1.15 if self.plan.get('skill')=='approach' else .88)
                    if tool=='lead_point' and self.tool_result.get('key')==k:
                        horizon=min(self.tool_result.get('horizon',horizon),horizon)
                    aimlead=x-p+v*horizon
                    shift=rot(unit(x-p),90)*min(4,d*.07)*turn;shift[1]=0
                    vel=unit(aimlead+shift)*self.cap
                else:
                    vel=self.close_view(k,m,aim,turn)
                if skill=='reacquire':
                    yaw+=32*math.sin(t*2)
                if d>3.5 and self.plan.get('skill')=='locate':yaw+=6*turn
            goal=p+vel*2
        for j,b,a in self.team_positions():
            z=p-b;dist=norm(z)
            spacing=6. if self.team or m is None or m['d']>10 else 2.70
            if dist<spacing:vel+=unit(z)*(spacing-dist)*.73
        vel=limit(vel,self.cap)
        for j in range(3):
            vel[j]=max(-math.sqrt(2.8*max(0,p[j]-self.lo[j]-2)),min(vel[j],math.sqrt(2.8*max(0,self.hi[j]-2-p[j]))))
        vel=self.terrain.guide(p,vel)
        below=unit(aim+D*.9) if m is not None else unit(direction(yaw+turn*60)+D*1.1)
        self.last_skill=skill
        action=dict(t=t,i=self.i,skill=skill,goal=show(goal),vel=vel.tolist(),target=show(m['x']) if m is not None else None,
            track=k,rid=self.rid,tool=tool,considered=self.considered,requested_skill=self.plan.get('skill'),next_front_fov=self.lens,projected=show(p+vel*2),yaw=float(yaw),aim=[aim.tolist(),below.tolist()],source_seq=m['seq'] if m else None,
            text=(f"{k} estimated range {m['d']:.1f} m, last source U{m['source']:02d}, age {m['age']:.1f} s. " if m else 'No reliable track. Scan the assigned sector. ')+
                 (self.plan.get('reason','') if self.plan else 'Initial autonomous scan.'))
        return action
