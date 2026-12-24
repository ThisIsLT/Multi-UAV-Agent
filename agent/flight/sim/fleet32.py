"""Single-process adapter for Tokyo 8 + 24. Import before the original flight modules."""
import os,sys,json
from pathlib import Path
FLIGHT=Path(os.environ.get('FLEET_FLIGHT',Path(__file__).resolve().parents[1])).resolve()
sys.path[:0]=[str(FLIGHT/'flight16x48'),str(FLIGHT/'rt_suite/air'),str(FLIGHT)]
for var in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[var]='1'
import settings6
N=settings6.COUNT=32
A=settings6.ORANGE=8
B=settings6.BLUE=N-A
import numpy as np
import world,aircamera,agents,navigation,sight
from world import F,D,Terrain,horizontal
def team(i):
    return int(i>=A)
def friends(i):
    return [j for j in (range(A,N) if i>=A else range(A)) if i!=j]
agents.side=team
agents.friends=friends
navigation.SIDE=250
# Configure the existing two paint swatches in the vertex shader and detector.
assert 'i<16?' in aircamera.body
aircamera.body=aircamera.body.replace('i<16?',f'i<{A}?')
def sense(view,image,depth):
    # The old detector uses camera owner only to select a paint swatch.
    return sight.sense(dict(view,i=16*team(view['i'])),image,depth)
import mission,referee
from orange3 import Orange3
from blue3 import Blue3
from spacing_route import SpacingRoute
from fast import prime,cache_peers
def configuration(seed,duration,paid):
    cfg=json.loads((FLIGHT/'config/air.json').read_bytes())
    cfg.update(seed=seed,duration=duration,sensor_dt=.2,side=1280,bounds=[0,1000,10,90,50,1050],
        count=N,orange_count=A,blue_count=B,counts=[A,B],blue_grid_shape=[5,5],
        revision='Tokyo1000_Search8',cell_edges=CELLS.tolist(),blue_start_spacing=76.,initial_horizontal_gap=100.,
        launch_range=[100.,245.],api_interval=10.,api_enabled=paid,model_ttl=6.,
        first_model='Interleaved individual requests with simultaneous physical departure.',
        objective='Eight search aircraft and 24 independently moving avoidance aircraft.',
        discovery='Continuous 5 m range union at 20 Hz with depth-tested direct visibility on 26 consecutive 5 Hz exposures. Immediate braking upon confirmation.',
        storage='5 Hz native 1280x1280 optical images as JPEG Q94, pose log at 20 Hz, per-frame visual detections, and evaluator-only nonempty search masks.')
    return cfg

CELLS=np.array([0.,128.,346.,564.,782.,1000.])
def starting(cfg,terrain):
    rng=np.random.default_rng(cfg['seed'])
    orange=[]
    for j in range(A):
        r,c=divmod(j,4)
        x,z=6.25+12.5*c+rng.uniform(-2,2),60.+28*r+rng.uniform(-3.,3.)
        height=39+3*(j%4)+rng.uniform(0,2.9)
        p=np.array([x,height,z])
        assert terrain.floor(p,True)+8<height
        orange.append((p,135+rng.uniform(-28.,28.)))
    blue=[]
    for j in range(1,25):
        r,c=divmod(j,5)
        options=[]
        for attempt in range(1750):
            x,z=CELLS[[c,r]]+rng.uniform(10,np.diff(CELLS)[[c,r]]-10)+[0.,50.]
            p=np.array([x,0.,z])
            gap=min(horizontal(p,q) for q,_ in orange)
            if gap<cfg['initial_horizontal_gap']:continue
            if any(horizontal(p,q)<cfg['blue_start_spacing'] for q,_ in blue):continue
            floor=terrain.floor(p,True)
            if floor>26.:continue
            p[1]=max(rng.uniform(15.,24.),floor+rng.uniform(8.,12.))
            options.append((p,rng.uniform(-180,180),gap))
            if len(options)>=25:break
        if not options:raise RuntimeError(('No clear start in cell',j))
        # In the three adjacent cells favour early crossings, still one pilot per cell.
        q=min(options,key=lambda x:x[2] if j in (1,5,6) else x[0][1])
        blue.append(q[:2])
    rng.shuffle(blue)
    return orange+blue
class World32(world.World):
    def __init__(self,cfg):
        self.cfg=cfg;self.terrain=Terrain()
        start=starting(cfg,self.terrain)
        self.pos=np.array([v[0] for v in start]);self.yaw=np.array([v[1] for v in start],float)
        self.vel=np.zeros((N,3));self.maxv=np.array([cfg['speed'][team(i)] for i in range(N)])
        self.gim=np.tile(np.array([F,D]),(N,1,1))
        self.min_clear=1e9;self.min_sep=1e9;self.shield=0;self.avoid=0;self.stop_guard=0
        self.lo=np.array(cfg['bounds'][::2],float);self.hi=np.array(cfg['bounds'][1::2],float)
        self.aa,self.bb=np.triu_indices(N,1)
        a,b=self.pos[:A],self.pos[A:]
        assert self.pos.shape==(N,3) and np.all(self.pos>=self.lo) and np.all(self.pos<=self.hi)
        assert np.all(np.abs(a[:,[0,2]]-[25.,75.])<=25.)
        assert {(int(np.searchsorted(CELLS,x)-1),int(np.searchsorted(CELLS,z-50)-1)) for x,y,z in b}=={divmod(k,5) for k in range(1,25)}
        gap=min(horizontal(p,q) for p in a for q in b)
        assert cfg['launch_range'][0]<=gap<=cfg['launch_range'][1]
        assert cfg['speed']==[4.,4.] and cfg['cone']==30. and cfg['dt']==.05
        self.stop_steps=np.arange(1.,41.)
        self.pair_stop=0;self.tick=0
        self.found=[None]*N;self.stopped=[None]*N
    def exposures(self,poses,crew,k):
        views=self.views(poses)
        for j,v in enumerate(views):
            i=j//2
            v.update(t=k/5,frame=f"U{i:02}-{'D' if j%2 else 'F'}{k:05}",fov=68. if j%2 else crew[i].lens)
        return views
class Task:
    def question(self):
        return super().question().replace('U00 to U15','U00 to U07').replace('48 blue','24 blue').replace('16 aircraft','8 aircraft').replace('16 orange','8 orange').replace('U16 to U63','U08 to U31')
class Search(Task,Orange3):
    def motion(self,m):
        # The legacy filter assumed a 250 ms visual update. Fit the observed timestamps.
        trail=self.trail[self.focus]
        if len(trail)<5:return m['v'],m['acc']
        q=list(trail)[-5:]
        t=np.array([x[0] for x in q]);t-=t[-1]
        p=np.array([x[1] for x in q])
        if np.min(np.diff(t))<1.e-4:return m['v'],m['acc']
        dt=t-t.mean()
        v=world.limit((dt@p)/(dt@dt),self.cap)
        h,g=t[-1]-t[2],t[2]-t[0]
        curve=2*((p[-1]-p[2])/h-(p[2]-p[0])/g)/(h+g)
        acc=world.limit(.55*curve+.45*m['acc'],self.cfg['accel'])
        return world.limit(.55*(v-acc*t.mean())+.45*m['v'],self.cap),acc
class Avoid(Task,Blue3):pass
def aircraft(w):
    prime(w)
    crew=[(Search if i<A else Avoid)(i,w.cfg,w.terrain) for i in range(N)]
    for a in crew:
        a.team_positions=cache_peers.__get__(a)
        a.broadcast=None
        if a.team:a.street=SpacingRoute(edge_buffer=True)
    return crew
