"""Private Tokyo scene generator. Coordinates in surveyed pixels on two blocks."""
import hashlib,json,math,random
import numpy as np,cv2
from . import placement as P
from .catalog import PUBLIC,FLEET
STEP=P.STEP
OFF=np.array([P.X0+(P._survey_slice(P.CENTER[0],P.X0,48).start+.5)*STEP,
              P.Z0+(P._survey_slice(P.CENTER[1],P.Z0,48).start+.5)*STEP])
CORNERS=(
    [[164,153],[294,165],[209,395],[85,353]],
    [[359,171],[461,179],[369,450],[272,416]],
)
def unit(a):return a/np.linalg.norm(a)
def track(points,radius=5.1):
    # Smooth tangent fillets. Car length axis is model local Z.
    corners=np.array(points,dtype=float)*STEP+OFF
    arc=[]
    for k,c in enumerate(corners):
        u=unit(corners[k-1]-c);v=unit(corners[(k+1)%4]-c)
        half=math.acos(float(u@v))/2
        centre=c+unit(u+v)*radius/math.sin(half)
        t=radius/math.tan(half)
        start=c+t*u
        a=math.atan2(*(start-centre)[::-1])
        theta=np.linspace(a,a+math.pi-2*half,90)
        arc.append(centre+radius*np.stack([np.cos(theta),np.sin(theta)],axis=1))
    line=np.vstack([*arc,arc[0][0]])
    lengths=np.r_[0,np.linalg.norm(np.diff(line,axis=0),axis=1).cumsum()]
    s=np.linspace(0,lengths[-1],math.ceil(lengths[-1]/.10)+1)
    path=np.array([np.interp(s,lengths,axis) for axis in line.T]).T
    direction=np.roll(path[:-1],-1,0)-np.roll(path[:-1],1,0)
    angle=np.arctan2(direction[:,0],direction[:,1]);angle=np.unwrap(np.r_[angle,angle[0]])
    return path,angle,s
def layers():
    pixels,road,height,yaw,edge=P._streets()
    return pixels,road,height,yaw,edge
def probe():
    pixels,road,height,yaw,edge=layers()
    for points in CORNERS:
        path,a,s=track(points)
        p=np.rint((path-OFF)/STEP).astype(int)
        room=edge[p[:,1],p[:,0]]
        y=height[p[:,1],p[:,0]]
        print('profile',len(p),s[-1],np.percentile(room,[0,1,5,50,95,100]), np.percentile(y,[0,5,50,95,100]), max(abs(np.diff(y))))
        for ix in np.array_split(np.arange(len(p)),10):
            x=ix[np.argmin(room[ix])]
            print('critical',p[x],round(float(room[x]),2),'delta y',round(float(np.ptp(y[ix])),2))
if __name__=='__main__':probe()
def plans(road,height):
    # Tiny holes in the road label can be retained by the semantic survey.
    # Permit at most two touching cells only if continuous with the pavement.
    ids,holes,areas,centre=cv2.connectedComponentsWithStats(1-road)
    repaired=road.copy()
    for idx in np.flatnonzero(areas[:,4]<=2):
        if not idx:continue
        x,z,w,h=areas[idx,:4]
        block=height[max(0,z-1):z+h+1,max(0,x-1):x+w+1]
        if np.ptp(block)<.15:repaired[holes==idx]=1
    from scipy.ndimage import gaussian_filter1d,map_coordinates
    out=[]
    for pts in CORNERS:
        path,a,s=track(pts)
        axis=(path-OFF)/STEP
        y=map_coordinates(height,axis.T[::-1],order=1)
        smoothed=gaussian_filter1d(y[:-1],11,mode='wrap')
        assert np.max(np.abs(smoothed-y[:-1]))<.16
        y=np.r_[smoothed,smoothed[0]]+.015
        width=1.29;length=2.83
        # Confirm road support over a 0.1 m centre sweep and 0.25 m body grid.
        across=np.linspace(-width,width,12);along=np.linspace(-length,length,24)
        du,dv=[w.ravel()[None,:] for w in np.meshgrid(across,along)]
        c=np.cos(a[:,None]);r=np.sin(a[:,None])
        u=np.rint(axis[:,0,None]+(du*c+dv*r)/STEP).astype(int)
        v=np.rint(axis[:,1,None]+(-du*r+dv*c)/STEP).astype(int)
        bad=np.flatnonzero((1-repaired[v,u]).any(axis=1))
        if len(bad):
            raise ValueError(('road label',len(bad),axis[bad][::max(1,len(bad)//12)].round(1)))
        err=np.max(np.abs(height[v,u]-y[:,None]))
        if err>.23:raise ValueError(('road grade',err))
        out.append((s,path,a,y))
    return out

def build(seed,count,moving):
    rng=random.Random(seed)
    models=P._models()
    pixels,road,height,yaw,edge=layers()
    if not 1<=count<=120 or not 0<=moving<=min(count,24):raise ValueError('fleet count')
    rings=plans(road,height) if moving else []
    labels=list(FLEET)
    codes={c['label']:c['code'] for c in PUBLIC}
    small=[l for l in labels if all(np.all(np.array(models[k]['half_xz'])<=[1.29,2.83]) for k in FLEET[l])]
    queue=labels*(count//38)
    extra=labels.copy();rng.shuffle(extra)
    if count<38:extra.sort(key=lambda l:l not in small)
    queue+=extra[:count%38]
    rng.shuffle(queue);keys=[rng.choice(FLEET[l]) for l in queue]
    menu=[k for k in keys if models[k]['label'] in small]
    if len(menu)<moving:raise ValueError(f'{moving} requested but {len(menu)} small-body variants available')
    rng.shuffle(menu)
    movers=menu[:moving]
    for k in movers:keys.remove(k)
    actors=[]
    for j,(s,path,a,y) in enumerate(rings):
        arm=movers[j::2]
        offset=rng.random()*s[-1]
        speed=rng.uniform(2.6,3.55)
        for k,name in enumerate(arm):
            obj=dict(models[name],route=j,speed=speed,offset=(offset+s[-1]*(k+rng.uniform(-.05,.05))/len(arm))%s[-1])
            actors.append(obj)
    points=np.array([p[2:] for p in pixels])
    angles=np.array([float(yaw[v,u]) for u,v,_,_ in pixels])
    widths,lengths=np.array([m['half_xz'] for m in models.values()]).T
    available=np.ones((len(models),len(pixels)),dtype=bool)
    index={key:i for i,key in enumerate(models)}
    # Every active loop reserves a ribbon, including the lateral excursion of
    # both bumper corners through the fillet. Rectangles are separated along a
    # common SAT axis. Check the moving body sweep at 0.5 metre intervals.
    for j,(s,path,a,y) in enumerate(rings):
        arm=[x for x in actors if x['route']==j]
        if not arm:continue
        w,l=np.max([x['half_xz'] for x in arm],axis=0)
        if len(arm)>1:
            from scipy.spatial.distance import pdist
            off=np.array([x['offset'] for x in arm])
            for t in np.arange(0,s[-1],.3):
                xyz=np.array([np.interp((t+off)%s[-1],s,coord) for coord in path.T]).T
                assert pdist(xyz).min()>math.hypot(w,l)*2+1.
        from scipy.spatial import cKDTree
        tree=cKDTree(points)
        at=np.arange(0,len(path),5)
        local=tree.query_ball_point(path[at],13.)
        m,n=np.repeat(at,list(map(len,local))),np.concatenate(local).astype(int)
        dx,dz=(points[n]-path[m]).T
        along=np.abs(dx*np.sin(a[m])+dz*np.cos(a[m]));across=np.abs(dx*np.cos(a[m])-dz*np.sin(a[m]))
        sn,cs=np.abs(np.sin(a[m]-angles[n])),np.abs(np.cos(a[m]-angles[n]))
        for ik,(b,g) in enumerate(zip(widths,lengths)):
            invalid=(along<l+g*cs+b*sn+1.4)&(across<w+b*cs+g*sn+1.4)
            available[ik,n[invalid]]=False
    keys.sort(key=lambda key:-lengths[index[key]]-3*widths[index[key]])
    for key in keys:
        allowed=available[index[key]]
        choices=np.flatnonzero(allowed).tolist();rng.shuffle(choices)
        for k in choices:
            pose=P._pose(models[key],pixels[k],road,height,yaw,edge)
            if pose is not None:break
            allowed[k]=False
        else:raise ValueError(('insufficient static slots',key,len(actors)))
        actor=dict(models[key],**pose,route=-1)
        actors.append(actor)
        P._separate(available,points,angles,widths[:,None],lengths[:,None],actor)
    rng.shuffle(actors)
    for i,obj in enumerate(actors,1):
        obj.update(id=i,code=codes[obj['label']],moving=bool(obj['route']>=0))
    return actors,rings

def state(t,actors,rings):
    render=[];truth=[]
    for item in actors:
        if item['moving']:
            s,path,ang,y=rings[item['route']]
            d=(item['offset']+t*item['speed'])%s[-1]
            x,z=[float(np.interp(d,s,coord)) for coord in path.T]
            xyz=[x,float(np.interp(d,s,y)),z]
            yaw=float(np.interp(d,s,ang))
            v=[math.sin(yaw)*item['speed'],0.,math.cos(yaw)*item['speed']]
        else:
            xyz=item['xyz'];yaw=item['yaw'];v=[0.,0.,0.]
        center=xyz.copy();center[1]+=.5*item['extent_xyz'][1]
        render.append([*xyz,yaw])
        truth.append(dict(id=item['id'],code=item['code'],xyz=center,vel=v,moving=item['moving'],yaw=yaw))
    return np.array(render),truth
