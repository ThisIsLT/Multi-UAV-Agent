"""Tokyo dynamics and sensor mounts for the non-contact observation experiment.
Only here and in the renderer is true world state shared. Pilots receive one pose.
"""
import math
import numpy as np
from scipy.ndimage import maximum_filter
from settings6 import OUT, MAP as M, X0, Z0, S, COUNT, ORANGE, BLUE
F=np.array([0.,0.,-1.]);D=np.array([0.,-1.,0.]);UP=-D
def norm(v):return float(np.sqrt(v@v))
def unit(v):
    n=norm(v)
    return v/n if n>1e-8 else F.copy()
def limit(v,r):
    n=norm(v)
    return v*(r/n) if n>r else v
def yaw_of(v):
    return math.degrees(math.atan2(v[0],-v[2]))
def rot(v,yaw):
    angle=math.radians(yaw);s,c=math.sin(angle),math.cos(angle)
    return np.array([c*v[0]-s*v[2],v[1],s*v[0]+c*v[2]])
def direction(yaw,tilt=0):
    a=math.radians(tilt);return rot(np.array([0.,math.sin(a),-math.cos(a)]),yaw)
def rotate_to(a,b,degrees):
    b=unit(b);cos=float(a@b)
    angle=math.acos(max(-1.,min(1.,cos)))
    rad=math.radians(degrees)
    if angle<=rad:return b
    d=b-a*cos
    if d@d<1.e-14:
        d=np.cross(a,UP if abs(a[1])<.9 else F)
    return unit(a*math.cos(rad)+unit(d)*math.sin(rad))
def toward(a,b):return unit(np.array(b,dtype=float)-np.array(a,dtype=float))
def policy(duration,seed,phase,sensor):
    return dict(seed=seed,duration=duration,dt=.05,sensor_dt=sensor,side=640,
        bounds=[0,1500,10,90,50,1550],safe=2.,near=5.,outer=10.,speed=[4.,4.],accel=2.,
        gimbal_rate=15.,cone=30.,yaw_rate=90.,loc=1.,hold=5.,model='qwen3.7-flash',
        phase=phase,world='Tokyo',fov=68.,api_interval=12.,radio_delay=.1,shield_margin=.23,front_fov=[34.,68.],
        launch_range=[225,450],search_start_side=50.,search_center_xz=[25.,75.],
        blue_start_spacing=92.,initial_horizontal_gap=225.,blue_grid_shape=[7,7],excluded_cell=[0,0],
        count=COUNT,orange_count=ORANGE,blue_count=BLUE,
        initial_aim='independent',revision='district1500',min_color_px=4,min_surface_px=6,
        mode='peer',wingmen=0,depth='uint16 optical centimetres',agent_instances=False,
        objective='16 observers. Each of the 48 independently becomes inactive on 5 continuous seconds of visible observation within 5 m.')
class Terrain:
    def __init__(self):
        with np.load(M) as raster:self.raw=raster['height']
        if self.raw.shape!=(3400,3400):raise ValueError('Tokyo 1700 map size')
        self.h=maximum_filter(self.raw,size=11)
        self.hi=maximum_filter(self.raw,size=43)
        # One extra sample on each side covers sub-cell diagonal crossings
        # between 20 Hz instants (at most 0.20 m per step, 0.50 m cells).
        self.braking_height=maximum_filter(self.h,size=3)
    def floor(self,p,wide=False):
        x,y,z=p
        return float((self.hi if wide else self.h)[int((z-Z0)*S),int((x-X0)*S)])
    def clear(self,p,v):
        return min((p+v*k)[1]-self.floor(p+v*k) for k in (.5,1.,1.5,2.,2.5,3.))
    def can_stop(self,p,v,dt,dv):
        """Try the commanded step followed by maximum linear braking to rest."""
        speed=norm(v)
        if speed<1.e-10:return True
        k=np.arange(1,math.ceil(speed/dv)+1,dtype=float)
        q=p+((dt*k)*(1.-.5*(k-1)*dv/speed))[:,None]*v
        floor=self.braking_height[((q[:,2]-Z0)*S).astype(int),((q[:,0]-X0)*S).astype(int)]
        return bool(np.all(q[:,1]-floor>=1.35))
    def guide(self,p,cmd):
        if self.clear(p,cmd)>4:return cmd
        options=[]
        for ang in (0,40,-40,85,-85,135,-135,180):
            for vy in (0.,2.,3.6):
                v=rot(cmd,ang)
                v[1]=min(vy,(89-p[1])*.55)
                v=limit(v,norm(cmd))
                clear=self.clear(p,v)
                options.append((min(clear-4,0)*100+float(v@cmd)-abs(ang)*.02,v))
        return max(options,key=lambda z:z[0])[1]
def horizontal(a,b):
    return math.hypot(a[0]-b[0],a[2]-b[2])

def starting(seed,terrain):
    """NW 50 m square. One target in each of 48 remaining 7 x 7 cells."""
    rng=np.random.default_rng(seed)
    orange=[]
    levels=rng.permutation(4)
    for j in range(16):
        r,c=divmod(j,4)
        x,z=6.25+12.5*c+rng.uniform(-2.,2.),56.25+12.5*r+rng.uniform(-2.,2.)
        height=39+4*levels[(r%2)*2+c%2]+rng.uniform(0,2.9)
        p=np.array([x,height,z])
        if terrain.floor(p,True)+8>height:raise ValueError('unsafe search start')
        orange.append((p,135+rng.uniform(-33,33)))
    for plan in range(100):
        targets=[]
        width=1500./7.
        for j in rng.permutation(np.arange(1,49)):
            r,c=divmod(int(j),7)
            choices=[]
            for attempt in range(800):
                p=np.array([c*width+rng.uniform(12,width-12),0.,50+r*width+rng.uniform(12,width-12)])
                if min(horizontal(p,q) for q,_ in orange)<225.:continue
                if any(horizontal(p,q)<92. for q,_ in targets):continue
                floor=terrain.floor(p,True)
                if floor>26:continue
                p[1]=max(rng.uniform(14.,24.),floor+rng.uniform(8.,12.))
                choices.append((p,rng.uniform(-180.,180.)))
                if len(choices)>=3:break
            if not choices:break
            targets.append(min(choices,key=lambda q:q[0][1]))
        if len(targets)==48:
            rng.shuffle(targets);return orange+targets
    raise ValueError(('deployment failed',seed))

def lengths(x):
    return np.sqrt(np.einsum('...i,...i->...',x,x))

def capped(x,cap):
    return x*np.minimum(1.,cap/np.maximum(lengths(x),1.e-12))[...,None]

def slew(a,b,degrees):
    """Batched shortest arcs on the unit sphere. Tangent fallback at antipodes."""
    a=np.broadcast_to(a,b.shape)
    mag=lengths(b)[...,None]
    b=np.where(mag>1e-10,b/np.maximum(mag,1.e-10),a)
    cs=np.einsum('...i,...i->...',a,b)
    rad=math.radians(degrees)
    side=b-a*cs[...,None]
    length=lengths(side)
    anti=(length<1.e-8)&(cs<0)
    if anti.any():
        basis=a[anti]
        side[anti]=np.cross(basis,np.where((np.abs(basis[:,1])<.9)[:,None],UP,F))
        length[anti]=lengths(side[anti])
    side/=np.maximum(length,1.e-10)[...,None]
    z=np.where((cs<math.cos(rad))[...,None],a*math.cos(rad)+side*math.sin(rad),b)
    return z/lengths(z)[...,None]

def body_rotate(v,yaw):
    angles=np.deg2rad(yaw)[:,None]
    c,s=np.cos(angles),np.sin(angles)
    return np.stack((v[...,0]*c-v[...,2]*s,v[...,1],v[...,0]*s+v[...,2]*c),axis=-1)

class World:
    def __init__(self,cfg):
        self.cfg=cfg;self.terrain=Terrain()
        start=starting(cfg['seed'],self.terrain)
        self.pos=np.array([v[0] for v in start]);self.yaw=np.array([v[1] for v in start],float)
        self.vel=np.zeros((COUNT,3));self.maxv=np.array([cfg['speed'][int(i>=ORANGE)] for i in range(COUNT)])
        self.gim=np.tile(np.array([F,D]),(COUNT,1,1))
        self.min_clear=1e9;self.min_sep=1e9;self.shield=0;self.avoid=0;self.stop_guard=0
        self.lo=np.array(cfg['bounds'][::2],float);self.hi=np.array(cfg['bounds'][1::2],float)
        self.aa,self.bb=np.triu_indices(COUNT,1)
        if not (cfg['bounds']==[0,1500,10,90,50,1550] and cfg['speed']==[4.,4.]
                and (cfg['dt'],cfg['accel'],cfg['yaw_rate'],cfg['gimbal_rate'],cfg['cone'])==(.05,2.,90.,15.,30.)):
            raise ValueError('64 aircraft common physics')
        a0,b0=self.pos[:ORANGE],self.pos[ORANGE:]
        lo,hi=cfg['launch_range']
        if not lo<=min(norm(a-b) for a in a0 for b in b0)<=hi:raise ValueError('initial range')
        if min(horizontal(a,b) for a in a0 for b in b0)<cfg['initial_horizontal_gap']:raise ValueError('launch gap')
        if max(np.ptp(a0[:,[0,2]],axis=0))>cfg['search_start_side']:raise ValueError('launch square')
        if min(horizontal(a,b) for i,a in enumerate(b0) for b in b0[i+1:])<cfg['blue_start_spacing']:raise ValueError('blue spacing')
        cells={(int(x*7/1500.),int((z-50)*7/1500.)) for x,y,z in b0}
        if cells!={(i,j) for i in range(7) for j in range(7) if (i,j)!=(0,0)}:raise ValueError('blue cells')
        if np.abs(a0[:,[0,2]]-[25.,75.]).max()>25.:raise ValueError('NW corner')
        self.stop_steps=np.arange(1.,41.)
        self.pair_stop=0
        self.tick=0
        self.found=[None]*COUNT
        self.stopped=[None]*COUNT
    def retire(self,i,t):
        assert ORANGE<=i<COUNT and self.found[i] is None and abs(self.tick*.05-t)<1e-6
        self.found[i]=t
        if norm(self.vel[i])<1.e-9:self.stopped[i]=t
    def poses(self):
        gaze=body_rotate(self.gim,self.yaw)
        return [dict(i=i,found_at=self.found[i],stopped_at=self.stopped[i],pos=p.tolist(),vel=self.vel[i].tolist(),yaw=float(self.yaw[i]),
                gimbal=self.gim[i].tolist(),gaze=gaze[i].tolist()) for i,p in enumerate(self.pos)]
    def views(self,poses):
        result=[]
        for a in poses:
            f=direction(a['yaw'])
            for j,name in enumerate(('front','down')):
                gaze=np.array(a['gaze'][j])
                right=unit(np.cross(gaze,f if j else UP))
                up=unit(np.cross(right,gaze))
                pos=np.array(a['pos'])+f*(.122 if not j else -.01)+D*(.023 if not j else .075)+gaze*.043
                result.append(dict(i=a['i'],cam=name,pos=pos.tolist(),dir=gaze.tolist(),up=up.tolist(),
                                   right=right.tolist(),fov=self.cfg['fov']))
        return result
    def stop_positions(self,velocity,dv,dt):
        # Endpoints with a candidate velocity on this step and linear braking
        # to rest thereafter. Exactly 40 steps at the shared 4 m/s speed cap.
        speed=lengths(velocity)[:,None]
        n=np.minimum(self.stop_steps,np.maximum(1.,np.ceil(speed/dv)))
        travel=dt*n*(1.-.5*(n-1)*dv/np.maximum(speed,1.e-12))
        return self.pos[:,None]+travel[...,None]*velocity[:,None]
    def protect(self,proposal,dv,dt,wide,near):
        """Preserve a shared emergency stop if independent shields conflict."""
        braking=self.vel-capped(self.vel,dv)
        held=np.zeros(COUNT,bool)
        # A stop from 4 m/s travels at most 4.1 m, including this step.
        # A pair farther than 10.3 m cannot cross during two such stops.
        close=near[0];other=near[1]
        corridor=self.stop_positions(proposal,dv,dt)
        # Include every potentially crossed cell at each 20 Hz step. The
        # one-cell expanded heights cover the substep, even at an edge.
        lower=np.flatnonzero(wide<6.)
        if len(lower):
            q=corridor[lower]
            floor=self.terrain.braking_height[((q[...,2]-Z0)*S).astype(int),((q[...,0]-X0)*S).astype(int)]
            held[lower]=np.any(q[...,1]-floor<1.35,axis=1)
        boundary=np.any((corridor[:,-1]<self.lo+.05)|(corridor[:,-1]>self.hi-.05),axis=1)
        self.stop_guard+=int(held.sum());self.avoid+=int(held.sum())
        held|=boundary
        if held.any():
            proposal[held]=braking[held]
            corridor[held]=self.stop_positions(proposal,dv,dt)[held]
        if not len(close):return proposal
        # 2.02 m endpoint clearance also protects the interior of a line
        # segment of relative length <=0.40 m. Both endpoints can be
        # 2.02 m from the origin only if its interior stays >=2.010 m.
        pending=np.ones(len(close),bool)
        fallback=None
        while pending.any():
            a,b=close[pending],other[pending]
            delta=corridor[a]-corridor[b]
            bad=(np.einsum('ijk,ijk->ij',delta,delta)<2.02**2).any(axis=1)
            if not bad.any():break
            prev=held.copy()
            held[a[bad]]=True;held[b[bad]]=True
            change=held&~prev
            if not change.any():break
            if fallback is None:fallback=self.stop_positions(braking,dv,dt)
            proposal[change]=braking[change]
            corridor[change]=fallback[change]
            self.pair_stop+=int(change.sum());self.shield+=int(bad.sum())
            # Two fallback paths are the already checked paths from last tick.
            pending=(change[close]&~held[other])|(change[other]&~held[close])
        return proposal

    def step(self,cmds):
        dt=self.cfg['dt'];dv=self.cfg['accel']*dt
        w=np.array([a['vel'] for a in cmds],dtype=float)
        p,v=self.pos,self.vel
        rate=self.cfg['yaw_rate']*dt
        az=np.array([a['yaw'] for a in cmds],dtype=float)
        self.yaw+=np.clip((az-self.yaw+180.)%360.-180.,-rate,rate)
        aim=body_rotate(np.array([a['aim'] for a in cmds],float),-self.yaw)
        goal=slew(np.array([F,D]),aim,self.cfg['cone'])
        self.gim=slew(self.gim,goal,self.cfg['gimbal_rate']*dt)
        nv=v+capped(capped(w,self.maxv)-v,dv)
        wide=p[:,1]-self.terrain.hi[((p[:,2]-Z0)*S).astype(int),((p[:,0]-X0)*S).astype(int)]
        for i in np.flatnonzero(wide<10.):
            if self.terrain.clear(p[i],nv[i])<2.3:
                self.avoid+=1
                brake=np.array([0.,max(0.,min(3.,88-p[i,1])),0.])
                nv[i]=v[i]+limit(brake-v[i],dv)
        # Emergency separation layer shared by both groups.
        a,b=self.aa,self.bb
        diff=p[b]-p[a];dist=lengths(diff)
        near=np.flatnonzero(dist<10.3)
        if len(near):
            j,k=a[near],b[near]
            axis=diff[near]/dist[near,None]
            closing=np.einsum('ij,ij->i',nv[j]-nv[k],axis)
            gap=dist[near]-self.cfg['shield_margin']-self.cfg['safe']
            threat=(closing>0)&(gap<closing*dt+closing**2/4.55)
            if threat.any():
                self.shield+=int(threat.sum())
                impulse=np.zeros_like(v)
                np.add.at(impulse,j[threat],-axis[threat])
                np.add.at(impulse,k[threat],axis[threat])
                blocked=np.unique(np.r_[j[threat],k[threat]])
                nv[blocked]=v[blocked]+capped(impulse[blocked],1.)*dv
        # Reserve braking distance on *each* approaching face, even if a pair
        # constraint was active. Project acceleration, never reposition the craft.
        low=np.sqrt(2.2*np.maximum(0.,p-self.lo-1.35))
        high=np.sqrt(2.2*np.maximum(0.,self.hi-p-1.35))
        desired=np.clip(nv,-low,high)
        delta=desired-v
        hard=np.where(np.linalg.norm(delta,axis=1)>dv+1.e-9)[0]
        for j in hard:
            # Prioritize the normal component. Keep the tangential velocity
            # when full braking is needed instead of braking in all axes.
            normal=(nv[j]<-low[j])|(nv[j]>high[j])
            if not np.any(normal):continue
            comp=np.where(normal,delta[j],0.)
            tangent=np.where(normal,0.,delta[j])
            desired[j]=v[j]+limit(comp,dv)+limit(tangent,math.sqrt(max(0,dv*dv-comp@comp)))
        retired=np.array([t is not None for t in self.found])
        if retired.any():
            # A shared braking corridor was guaranteed on the preceding tick.
            desired[retired]=v[retired]-capped(v[retired],dv)
        self.vel=self.protect(capped(desired,self.maxv),dv,dt,wide,(a[near],b[near]))
        self.tick+=1
        for i in np.flatnonzero(retired):
            if norm(self.vel[i])<1e-9:
                self.vel[i]=0.
                if self.stopped[i] is None:self.stopped[i]=round(self.tick*dt,5)
        self.pos=p+self.vel*dt
        x,y,z=self.pos.T
        clearance=y-self.terrain.h[((z-Z0)*S).astype(int),((x-X0)*S).astype(int)]
        self.min_clear=min(self.min_clear,float(clearance.min()))
        # Check the actual swept distances of every pair, including the last tick.
        change=(self.vel[b]-self.vel[a])*dt
        t=np.clip(-np.einsum('ij,ij->i',diff,change)/np.maximum(np.einsum('ij,ij->i',change,change),1e-20),0.,1.)
        self.min_sep=min(self.min_sep,float(lengths(diff+t[:,None]*change).min()))
        if not np.isfinite(self.pos).all() or np.any((self.pos<self.lo)|(self.pos>self.hi)) or self.min_sep<2 or self.min_clear<.65:
            raise RuntimeError(('unsafe',self.min_sep,self.min_clear,self.pos.min(0),self.pos.max(0)))
