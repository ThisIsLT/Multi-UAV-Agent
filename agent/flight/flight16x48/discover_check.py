"""Independent postflight verification of the 16 by 48 Tokyo observation game.

Read-only inputs: closed/config metadata, 20 Hz trajectories (including a possible
braking tail), camera manifests, raw instance images and recorded events/actions.
No controller, simulator, online referee or scoring code is imported.

See rt_suite/air/audit.py for closed run checks.
The output is DistrictA/discovery_check.json. Failure writes ok=false and exits
nonzero. The --selftest source argument exercises the timing and geometry rules
using only in-memory fixtures.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import sys
import time
import traceback
import numpy as np
import cv2
from scipy.ndimage import maximum_filter
from settings6 import OUT, MAP

NA,NB,N=16,48,64
HZ,STRIDE,RATE=20,5,4
NEAR,REQUIRED=5.,21
RAD2=NEAR**2+1.e-9
TAG=('F','D')
LENS=('front','down')
LIMITS=[0,1500,10,90,50,1550]
BASIS=np.array([[0.,0.,-1.],[0.,-1.,0.]])
ALL_IDS=list(range(N))
cv2.setNumThreads(1)


class CheckFailure(ValueError):
    pass


def need(ok,details):
    if not ok:raise CheckFailure(details)


def load(path):
    return json.loads(path.read_bytes())


def vecnorm(x):
    return np.sqrt(np.einsum('...i,...i->...',x,x))


def unit(x):
    return x/vecnorm(x)[...,None]


def stream(path):
    with path.open('rb') as source:
        for line in source:yield json.loads(line)


def digest(arr):
    return hashlib.sha256(arr).hexdigest()


def delta_angle(x,y):
    return np.degrees(2.*np.arcsin(np.minimum(1.,vecnorm(x-y)*.5)))


def verify_contract(cfg,closed):
    for key,expected in dict(count=64,orange_count=16,blue_count=48,
        dt=.05,sensor_dt=.25,side=640,bounds=LIMITS,safe=2.,near=5.,hold=5.,
        speed=[4.,4.],accel=2.,yaw_rate=90.,gimbal_rate=15.,cone=30.,
        search_start_side=50.,search_center_xz=[25.,75.],blue_start_spacing=92.,
        initial_horizontal_gap=225.,blue_grid_shape=[7,7],excluded_cell=[0,0],
        agent_instances=False).items():
        need(cfg.get(key)==expected,('contract',key,cfg.get(key),expected))
    if 'counts' in cfg:need(cfg['counts']==[16,48],'team sizes')
    shots=round(cfg['duration']*RATE)
    need(shots>0 and shots/RATE==cfg['duration'],'duration clock')
    need(closed['closed'] is True and closed['steps']==shots*STRIDE,'unsealed or partial flight')
    return shots


def check_deployment(pos):
    a=pos[:NA,::2];b=pos[NA:,::2]
    span=np.ptp(a,axis=0)
    need(np.max(np.abs(a-[25.,75.]))<=25.+1e-7,'searchers outside NW square')
    idx=np.floor((b-[0.,50.])*7./1500.).astype(int)
    cells={tuple(cell) for cell in idx}
    need(cells=={(x,z) for x in range(7) for z in range(7) if x or z},'dispersed start grid')
    l,r=np.triu_indices(NB,1)
    spacing=float(vecnorm(b[l]-b[r]).min())
    gap=float(vecnorm(a[:,None]-b).min())
    dist=float(vecnorm(pos[:NA,None]-pos[NA:]).min())
    need(spacing>=92.-1.e-7 and gap>=225.-1.e-7 and 225.-1.e-7<=dist<=450.+1.e-7,
         ('launch spacing',spacing,gap,dist))
    return dict(search_span_xz_m=span.tolist(),search_min_xz_m=a.min(axis=0).tolist(),
                search_max_xz_m=a.max(axis=0).tolist(),target_cells=len(cells),
                target_min_horizontal_m=spacing,group_min_horizontal_m=gap,group_min_3d_m=dist)


def trajectories(root,steps):
    # Reserve at most two seconds for a final full-speed brake.
    shape=(steps+1+40,N)
    p=np.empty(shape+(3,));vel=np.empty_like(p)
    yaw=np.empty(shape);gim=np.empty(shape+(2,3));gaze=np.empty_like(gim)
    flags=np.empty(shape+(2,))
    k=0
    filename=root/'braking.jsonl'
    for path in [root/'tracks.jsonl']+([filename] if filename.exists() else []):
        for row in stream(path):
            need(k<shape[0] and row['t']==k/HZ,('trajectory timestamp',k,row['t']))
            planes=row['planes']
            need([q['i'] for q in planes]==ALL_IDS,('aircraft IDs',k))
            p[k]=[q['pos'] for q in planes];vel[k]=[q['vel'] for q in planes]
            yaw[k]=[q['yaw'] for q in planes]
            gim[k]=[q['gimbal'] for q in planes];gaze[k]=[q['gaze'] for q in planes]
            flags[k]=[[-1 if q[key] is None else float(q[key]) for key in ('found_at','stopped_at')] for q in planes]
            for q in planes:
                if q['found_at'] is not None:
                    need(0.<=q['found_at']<=row['t'],('invalid discovery stamp',q['i'],k))
                if q['stopped_at'] is not None:
                    need(q['found_at'] is not None and q['found_at']<=q['stopped_at']<=row['t'],
                         ('invalid stopping stamp',q['i'],k))
            k+=1
        if path.name=='tracks.jsonl':need(k==steps+1,('main trajectory length',k))
        else:need(k>steps+1,'empty braking tail')
    result=tuple(x[:k] for x in (p,vel,yaw,gim,gaze,flags))
    for x in result:need(np.isfinite(x).all(),'non-finite motion or status')
    return result


def separation(p):
    # All 2,016 pairs. A tick is a line segment in relative coordinates.
    l,r=np.triu_indices(N,1)
    best=float('inf');pair=None;stamp=None
    for lo in range(0,len(p)-1,96):
        hi=min(lo+96,len(p)-1)
        dis=p[lo:hi+1,l]-p[lo:hi+1,r]
        a=dis[:-1];step=np.diff(dis,axis=0)
        denom=np.einsum('...i,...i->...',step,step)
        u=np.clip(-np.einsum('...i,...i->...',a,step)/np.maximum(denom,1.e-26),0.,1.)
        dist=vecnorm(a+u[...,None]*step)
        w=int(dist.argmin())
        if dist.flat[w]<best:
            best=float(dist.flat[w]);t,j=divmod(w,len(l))
            stamp=(lo+t+float(u[t,j]))/HZ
            pair=[int(l[j]),int(r[j])]
    need(best>=2.-1.e-8,('unsafe swept separation',best,stamp,pair))
    return dict(min_distance_m=best,closest_pair=pair,closest_t=stamp,checked_pairs=len(l),
                checked_segments=(len(p)-1)*len(l),violations=0)


def dynamics(p,v,yaw,gim,gaze,closed,*,surface=None):
    result=separation(p)
    need(abs(result['min_distance_m']-closed['min_sep'])<1.e-6,'recorded minimum separation differs')
    need(np.all((p>=LIMITS[::2])&(p<=LIMITS[1::2])),'out of bounds')
    need(vecnorm(v[0]).max()<1.e-9,'all aircraft should start at rest')
    residual=vecnorm(np.diff(p,axis=0)-v[1:]/HZ)
    need(residual.max()<1.e-7,('position/velocity mismatch',np.unravel_index(residual.argmax(),residual.shape)))
    for axes in (gim,gaze):need(np.max(np.abs(vecnorm(axes)-1.))<1.e-7,'invalid camera unit vector')
    angle=np.deg2rad(yaw)[...,None]
    x,y,z=np.moveaxis(gim,-1,0)
    world=np.stack((x*np.cos(angle)-z*np.sin(angle),y,z*np.cos(angle)+x*np.sin(angle)),axis=-1)
    need(np.max(np.abs(world-gaze))<1.e-7,'body-gimbal rotation mismatch')
    cone=delta_angle(gim,BASIS)
    values=[
        ('max_speed_m_s',vecnorm(v),4.),
        ('max_accel_m_s2',vecnorm(np.diff(v,axis=0))*HZ,2.),
        ('max_yaw_rate_deg_s',np.abs((np.diff(yaw,axis=0)+180.)%360.-180.)*HZ,90.),
        ('max_gimbal_rate_deg_s',delta_angle(gim[1:],gim[:-1])*HZ,15.),
        ('max_front_cone_deg',cone[...,0],30.),
        ('max_down_cone_deg',cone[...,1],30.)]
    groups=[{},{}]
    for key,array,limit in values:
        result[key]=float(array.max())
        need(result[key]<=limit+1.e-5,(key,result[key],limit,np.unravel_index(array.argmax(),array.shape)))
        for group,sl in enumerate((slice(None,NA),slice(NA,None))):
            groups[group][key]=float(array[:,sl].max())
    if surface is None:
        with np.load(MAP,allow_pickle=False) as npz:h=maximum_filter(npz['height'],size=11)
    else:
        h=surface
    need(h.shape==(3400,3400),'wrong mission surface')
    ground=h[((p[:,:,2]+50)*2.).astype(int),((p[:,:,0]+100)*2.).astype(int)]
    clearance=p[:,:,1]-ground
    need(clearance.min()>=.65-1.e-6,('terrain gap',float(clearance.min())))
    need(abs(closed['min_clearance']-clearance[1:].min())<1.e-6,'recorded minimum terrain gap differs')
    return dict(result,min_clearance_m=float(clearance.min()),limits_by_team=groups,
                min_xyz_m=p.min(axis=(0,1)).tolist(),max_xyz_m=p.max(axis=(0,1)).tolist(),
                max_integrator_residual_m=float(residual.max()))


def camera_geometry(p,yaw,gaze):
    # Reconstruct optical centres and bases from the recorded aircraft states.
    angle=np.deg2rad(yaw)
    f=np.stack((np.sin(angle),np.zeros_like(angle),-np.cos(angle)),axis=-1)
    up=np.array([0.,1.,0.])
    right=np.empty_like(gaze)
    right[:,:,0]=unit(np.cross(gaze[:,:,0],up));right[:,:,1]=unit(np.cross(gaze[:,:,1],f))
    optical_up=unit(np.cross(right,gaze))
    centres=p[:,:,None]+f[:,:,None]*np.array([.122,-.01])[:,None]-up*np.array([.023,.075])[:,None]+.043*gaze
    return np.stack((centres,gaze,right,optical_up),axis=-2)


def frame_catalogue(folder,n):
    seen=np.zeros((n,N,2),dtype=bool)
    with os.scandir(folder) as entries:
        for e in entries:
            s=e.name
            if not s.lower().endswith('.png'):continue
            i=int(s[1:3]);k=int(s[5:9]);lens=TAG.index(s[4])
            need(s==f'U{i:02}-{TAG[lens]}{k:04d}.png' and 0<=i<N and 0<=k<n and
                 e.is_file(follow_symlinks=False) and not seen[k,i,lens],('unexpected mask',s))
            seen[k,i,lens]=True
    need(seen.all(),('missing masks',int(seen.size-seen.sum())))
    return int(seen.size)


def same_frame(row,k,i,lens):
    fid=f'U{i:02}-{TAG[lens]}{k:04d}'
    need((row['frame'],row['i'],row['cam'],row['t'])==(fid,i,LENS[lens],k/RATE),('frame order',fid))
    need(row['fov'] in ((34.,68.) if lens==0 else (68.,)),('camera fov',fid))
    return fid


def decoding(path,raw_hash,cached):
    raw=path.read_bytes()
    if raw==cached[0]:
        need(cached[1]==raw_hash,('empty PNG hash',path.name))
        return None
    mask=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_UNCHANGED)
    need(mask is not None and mask.shape==(640,640) and mask.dtype==np.uint8,('invalid mask',path.name))
    need(digest(mask)==raw_hash,('wrong exposure contents',path.name))
    maximum=mask.max()
    need(maximum<=N,('invalid mask class',path.name,int(maximum)))
    if not maximum:
        cached[:]=[raw,raw_hash]
        return None
    return mask


def witness(mask,b,row,axes,spot,distance):
    hit=mask==(b+1)
    count=int(np.count_nonzero(hit))
    if not count:return None
    y,x=divmod(int(hit.argmax()),640)
    origin,forward,right,up=axes
    u=math.tan(math.radians(.5*row['fov']))/320.
    ray=forward+right*((x-319.5)*u)+up*((319.5-y)*u)
    delta=spot-origin
    depth=float(np.dot(ray,delta)/np.dot(ray,ray))
    error=float(np.linalg.norm(delta-ray*depth))
    need(depth>0. and error<.61,('pixel incompatible with target position',row['frame'],b,x,y,error))
    return dict(i=row['i'],cam=row['cam'],frame=row['frame'],distance_m=round(distance,7),
                pixels=count,pixel_xy=[x,y],ray_offset_m=round(error,7),mask_sha256=row['mask_sha256'])


def images(root,n,p,yaw,gaze):
    folder=root/'evaluation'
    count=frame_catalogue(folder,n)
    print('Mask catalogue checked',count,flush=True)
    epoch=slice(0,n*STRIDE,STRIDE)
    axes=camera_geometry(p[epoch],yaw[epoch],gaze[epoch])
    sensor=p[epoch]
    dataset=stream(root/'frames.jsonl')
    samples=[[[] for _ in range(NB)] for k in range(n)]
    cached=[None,None]
    totals=dict(catalogue_masks=count,frame_rows=0,observer_masks_verified=0,
                close_lenses=0,observer_lens_hits=0)
    for k in range(n):
        pane=[]
        d=vecnorm(sensor[k,:NA,None]-sensor[k,None,NA:])
        for i in range(N):
            for j in range(2):
                v=next(dataset,None)
                need(v is not None,('missing frame metadata',k,i,j))
                fid=same_frame(v,k,i,j)
                totals['frame_rows']+=1
                pane.append((v['pos'],v['dir'],v['right'],v['up']))
                if i>=NA:continue
                mask=decoding(folder/(fid+'.png'),v['mask_sha256'],cached)
                totals['observer_masks_verified']+=1
                near=np.flatnonzero(d[i]<=5.+1.e-10)
                totals['close_lenses']+=len(near)
                if mask is None:continue
                need(not np.any(mask==(i+1)),('self visible',fid))
                for col in near:
                    b=int(col)+NA
                    event=witness(mask,b,v,axes[k,i,j],sensor[k,b],float(d[i,col]))
                    if event is not None:
                        samples[k][col].append(event)
                        totals['observer_lens_hits']+=1
        measured=np.asarray(pane,float).reshape((N,2,4,3))
        err=float(np.max(np.abs(measured-axes[k])))
        need(err<1.e-6,('misaligned camera pose',k,err))
        if k%240==239:print('Aligned exposures',k+1,'of',n,flush=True)
    need(next(dataset,None) is None,'extra frame metadata')
    return samples,totals


def inside_tick(start,end):
    """Check the distance union for every fraction of one 50 ms step.

    Form critical fractions from crossings of the radius sphere by each relative
    motion line. The set of valid observers cannot change inside each open cell,
    so its midpoint suffices. A single convex valid segment needs no subdivision.
    """
    a=vecnorm(start)**2<=RAD2
    b=vecnorm(end)**2<=RAD2
    if np.any(a&b):return True
    if not (a.any() and b.any()):return False
    offset=end-start
    lengths=vecnorm(offset)
    moving=lengths>1.e-12
    lengths=lengths[moving]
    if not len(lengths):return False
    line=offset[moving]/lengths[:,None]
    nearest=-np.einsum('ij,ij->i',line,start[moving])
    gap=RAD2-vecnorm(start[moving]+nearest[:,None]*line)**2
    ok=gap>=0.
    roots=np.stack((nearest[ok]-np.sqrt(gap[ok]),nearest[ok]+np.sqrt(gap[ok])))/lengths[ok]
    breaks=np.unique(np.clip(np.r_[0.,roots.ravel(),1.],0.,1.))
    test=(breaks[:-1]+breaks[1:])*.5
    test=test[np.diff(breaks)>1.e-8]
    return bool((vecnorm(start[None]+test[:,None,None]*offset[None])**2<=RAD2).any(axis=1).all())


def continuous(p,tick,b):
    part=p[tick-STRIDE:tick+1]
    rel=part[:,:NA]-part[:,b,None]
    within=(np.einsum('...j,...j->...',rel,rel)<=RAD2)
    if not within.any(axis=1).all():return False
    needs=np.flatnonzero(~(within[:-1]&within[1:]).any(axis=1))
    return all(inside_tick(rel[k],rel[k+1]) for k in needs)


def first_hit(p,samples,col):
    b=col+NA
    run=best=breaks=hits=0
    for k,ob in enumerate(samples):
        if not ob[col]:
            run=0
            continue
        hits+=1
        if run and not continuous(p,k*STRIDE,b):
            breaks+=1
            run=0
        run+=1;best=max(run,best)
        if run==REQUIRED:
            first=k-REQUIRED+1
            witness_sets=[{w['i'] for w in s[col]} for s in samples[first:k+1]]
            part=p[first*STRIDE:k*STRIDE+1]
            always=vecnorm(part[:,:NA]-part[:,b,None]).max(axis=0)<=5.+1.e-10
            solo=sorted(int(i) for i in set.intersection(*witness_sets) if always[i])
            trace=[dict(t=z/RATE,witnesses=samples[z][col]) for z in range(first,k+1)]
            e=dict(i=b,start=first/RATE,t=k/RATE,first=ob[col][0]['i'],
                   observers=[[w['i'],LENS.index(w['cam']),w['pixels']] for w in ob[col]],
                   witness_ids=sorted(set.union(*witness_sets)),solo_eligible=solo,
                   needs_multiple_observers=not solo,samples=trace)
            return e,hits,best,breaks
    return None,hits,best,breaks


def status(p,v,yaw,flags,steps,closed,events):
    """Infer the first possible settled tick independently of the logged time fields."""
    expected=np.full_like(flags,-1.)
    end=len(p)-1;last=steps
    max_brake=hover_error=0.
    for b,e in events.items():
        hit=round(e['t']*HZ)
        speeds=vecnorm(v[hit:,b])
        stopped=np.flatnonzero(speeds<1.e-9)
        need(stopped.size>0,('retired aircraft never stopped',b))
        delay=int(stopped[0]);stop=hit+delay;last=max(last,stop)
        need(delay<=40,('excessive braking time',b,delay))
        expected[hit:,b,0]=e['t']
        expected[stop:,b,1]=stop/HZ
        heading=v[hit,b]/max(speeds[0],1.e-9)
        expected_vel=heading*np.maximum(0.,speeds[0]-.1*np.arange(delay+1))[:,None]
        drift=vecnorm(p[stop:,b]-p[stop,b])
        err=float(drift.max());hover_error=max(hover_error,err)
        need(np.max(np.abs(v[hit:stop+1,b]-expected_vel))<1.e-7,('braking profile',b))
        need(err<1.e-7 and speeds[delay:].max()<1.e-9,('stationary hold violated',b,err))
        need(np.max(np.abs(yaw[hit:,b]-yaw[hit,b]))<1.e-7,('retired heading changed',b))
        max_brake=max(max_brake,delay/HZ)
        e.update(found_at=e['t'],stopped_at=stop/HZ,braking_s=delay/HZ,
                 distance_to_stop_m=float(vecnorm(p[stop,b]-p[hit,b])),
                 trigger_xyz=p[hit,b].tolist(),stopped_xyz=p[stop,b].tolist(),
                 verified_stationary_s=(end-stop)/HZ)
    need(last==end,('unnecessary or incomplete braking tail',last,end))
    diff=np.abs(flags-expected)>1.e-8
    if diff.any():
        k,i,j=np.argwhere(diff)[0]
        raise CheckFailure(('trajectory status',k/HZ,int(i),('found_at','stopped_at')[j],
                            float(flags[k,i,j]),float(expected[k,i,j])))
    for j,field in enumerate(('found','stopped')):
        final=[None if x<0 else float(x) for x in expected[-1,:,j]]
        need(closed[field]==final,('closed status',field,final))
    return dict(max_braking_s=max_brake,max_hover_drift_m=hover_error,stopped_count=len(events),
                braking_tail_ticks=end-steps,verified_end_s=end/HZ)


def check_actions(records,n,events):
    stopped=0
    for k in range(n):
        for i in range(N):
            q=next(records,None)
            need(q is not None and q['i']==i and q['t']==k/RATE,('command order',k,i))
            inactive=i in events and k/RATE>=events[i]['t']
            need((q['skill']=='stop')==inactive,('stop command timing',k,i))
            if inactive:
                need(q['vel']==[0.,0.,0.] and q['target'] is None and q['rid'] is None,('post-retirement command',k,i))
                stopped+=1
    need(next(records,None) is None,'extra commands')
    return dict(checked_commands=n*N,stop_commands=stopped)


def reconstruct(root):
    cfg=load(root/'config.json');closed=load(root/'closed.json')
    n=verify_contract(cfg,closed)
    steps=n*STRIDE
    p,v,yaw,gim,gaze,flags=trajectories(root,steps)
    print('Loaded tracks',len(p),'physics states',flush=True)
    summary=check_deployment(p[0])
    summary.update(dynamics(p,v,yaw,gim,gaze,closed))
    print('Verified dynamics and launch',summary['min_distance_m'],flush=True)
    samples,counts=images(root,n,p,yaw,gaze)
    summary.update(counts)
    results=[];events={}
    for j in range(NB):
        item,hits,best,gaps=first_hit(p,samples,j)
        if item is not None:events[NA+j]=item
        results.append(dict(i=NA+j,found_at=None if item is None else item['t'],
                    valid_exposures_until_result=hits,longest_prefix_samples=best,
                    longest_prefix_s=max(0,best-1)/RATE,broken_between_exposures=gaps))
    ordered=sorted(events.values(),key=lambda e:(e['t'],e['i']))
    logged=list(stream(root/'discoveries.jsonl'))
    need(len(logged)==len(ordered),('discovery count mismatch',len(logged),len(ordered)))
    for expected,actual in zip(ordered,logged):
        for key in ('i','t','start','first','observers'):
            need(expected[key]==actual[key],('recorded discovery',key,expected[key],actual[key]))
    summary.update(status(p,v,yaw,flags,steps,closed,events))
    summary.update(check_actions(stream(root/'actions.jsonl'),n,events))
    summary.update(found_count=len(events),exposures=n,physics_ticks=steps,
                   verified_witness_times=REQUIRED*len(events),
                   group_required_count=sum(e['needs_multiple_observers'] for e in ordered))
    return dict(schema='independent-discovery-v1',ok=True,found_count=len(events),
        source=root.name,source_sha256=digest(Path(__file__).read_bytes()),
        summary=summary,discoveries=ordered,targets=results,
        rules=dict(teams=[[0,15],[16,63]],near_m=NEAR,hold_s=5.,exposure_hz=RATE,physics_hz=HZ,
             witness='The same search aircraft must be within 5 m and render at least one target pixel in front or down. The observer may change between samples.',
             duration='21 consecutive exposures (20 gaps). At least one searcher must be within 5 m at every instant of each intervening linear physics segment.',
             coverage='Visibility is sampled at 4 Hz only. Range is continuous, including observer handoffs.',
             proof='Each successful exposure records every matching lens, range, pixel count, a concrete pixel coordinate and raw uint8 mask SHA-256. Discovery is never inferred from detections or commands.',
             group_required='No single observer is a valid witness at all 21 exposures with continuous range for this first interval. This is descriptive, not a causal benefit estimate.'))


def main(name):
    root=(OUT/name).resolve()
    need(root.parent==OUT.resolve() and root.is_dir(),'unexpected source path')
    need((root/'closed.json').is_file(),'source not sealed')
    start=time.perf_counter()
    output=root/'discovery_check.json'
    tmp=root/'discovery_check.tmp'
    try:
        data=reconstruct(root)
    except Exception as err:
        data=dict(ok=False,error=repr(err),where=traceback.format_exc(),source=name)
        tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False),'utf8')
        tmp.replace(output)
        raise
    data['wall_s']=round(time.perf_counter()-start,2)
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False),'utf8')
    tmp.replace(output)
    print('Independent verification passed',data['found_count'],'found',data['summary'],flush=True)


def selftest():
    """In-memory fixtures only, never read flight output or invoke an API."""
    def reject(fn):
        try:fn()
        except CheckFailure:return
        raise AssertionError('an invalid sample passed')

    # Same distance coverage at sampled endpoints; only one of the two handoffs
    # is continuously supported in between them.
    a=np.array([[4.9,0.,0.],[-5.1,0.,0.]])
    b=np.array([[5.1,0.,0.],[-4.9,0.,0.]])
    need(inside_tick(a,b),'exact interior handoff')
    a[1,0]= -5.12
    need(not inside_tick(a,b),'hidden interior gap')
    a[1,0]= -5.1
    a[0,0]=4.86
    need(inside_tick(a,b),'overlapping interior handoff')
    initial=np.array([[2.03,.5,0.],[2.03,-.5,0.]])
    crash=np.array([[[0.,0.,0.],[1.9999,.2,0.]],[[0.,0.,0.],[1.9999,-.2,0.]]])
    others=np.zeros((2,N-2,3));others[:,:,2]=np.arange(2,N)*4.
    reject(lambda:separation(np.concatenate((crash,others),axis=1)))

    # 4.75 s, one missing frame, exact threshold, union-only and solo witnesses.
    p=np.full((101,N,3),10.);p[:,NA]=[0.,0.,0.]
    p[:,0]=[5.,0.,0.];p[:,1]=[-4.9,0.,0.]
    samples=[[[dict(i=0 if k<10 else 1,cam='front',pixels=1)]] for k in range(21)]
    need(first_hit(p,samples[:20],0)[0] is None,'early discovery')
    first=first_hit(p,samples,0)[0]
    need(first['start']==0. and first['t']==5. and first['needs_multiple_observers'],'relay interval')
    samples[8][0]=[]
    need(first_hit(p,samples,0)[0] is None,'missing exposure')
    samples[8][0]=[dict(i=0,cam='front',pixels=1)]
    p[42,:2]=[[5.01,0.,0.],[-5.01,0.,0.]]
    need(first_hit(p,samples,0)[0] is None,'gap at a hidden physics tick')
    p[42,:2]=p[0,:2]
    for k in range(10,21):samples[k][0].append(dict(i=0,cam='down',pixels=11))
    first=first_hit(p,samples,0)[0]
    need(first['solo_eligible']==[0],'one observer switched lenses')
    json.dumps(first,allow_nan=False)

    # A stationary initial state, a target accelerated from rest then braking
    # through the 40 ticks of a postmission tail, over an in-memory flat surface.
    surface=np.zeros((3400,3400),dtype='f4')
    start=[]
    for k in range(NA):
        row,col=divmod(k,4)
        start.append([6.25+col*12.5,54.,56.25+row*12.5])
    for k in range(1,49):
        row,col=divmod(k,7)
        x=(col+.5)*1500./7.;z=50+(row+.5)*1500./7.
        pts=[(x+i,z+j) for i in (0,22,-22,44,-44) for j in (0,22,-22,44,-44)]
        x,z=min(pts,key=lambda q:surface[int((q[1]+50)*2),int((q[0]+100)*2)])
        start.append([x,55.,z])
    start=np.array(start)
    check_deployment(start)
    pos=np.tile(start,(141,1,1));v=np.zeros_like(pos)
    v[61:101,NA,1]=np.arange(1,41)*.1
    v[101:141,NA,1]=np.arange(39,-1,-1)*.1
    pos+=v.cumsum(axis=0)*.05
    yaw=np.zeros((len(pos),N));gaze=np.tile(BASIS,(len(pos),N,1,1))
    stamps=np.full((len(pos),N,2),-1.);stamps[100:,NA,0]=5.;stamps[140:,NA,1]=7.
    close=dict(found=[None]*N,stopped=[None]*N,min_sep=12.5,
               min_clearance=float((start[:,1]-surface[((start[:,2]+50)*2).astype(int),
                   ((start[:,0]+100)*2).astype(int)]).min()))
    close['found'][NA]=5.;close['stopped'][NA]=7.
    meta=dynamics(pos,v,yaw,gaze,gaze,close,surface=surface)
    need(meta['checked_pairs']==2016,'pair count')
    events={NA:dict(t=5.)}
    info=status(pos,v,yaw,stamps,105,close,events)
    need(info['braking_tail_ticks']==35 and events[NA]['stopped_at']==7.,'braking tail')
    reject(lambda:status(pos[:-1],v[:-1],yaw[:-1],stamps[:-1],105,close,events))
    stamps[139,NA,1]=6.95
    reject(lambda:status(pos,v,yaw,stamps,105,close,events))
    stamps[139,NA,1]=-1.
    v[120,NA,1]+=.0001
    reject(lambda:status(pos,v,yaw,stamps,105,close,events))
    v[120,NA,1]-=.0001

    # Check a concrete isolated pixel, altered frame metadata and corrupt bytes.
    geo=camera_geometry(pos[:1],yaw[:1],gaze[:1])
    axes=geo[0,0,0];target=axes[0]+axes[1]*4.0
    row=dict(frame='U00-F0001',i=0,t=.25,cam='front',fov=68.)
    need(same_frame(row,1,0,0)==row['frame'],'clock')
    reject(lambda:same_frame(row,2,0,0))
    reject(lambda:same_frame(row,1,0,1))
    mask=np.zeros((640,640),np.uint8);mask[320,320]=NA+1
    row['mask_sha256']=digest(mask)
    class MemoryPNG:
        name='fixture.png'
        def read_bytes(self):return cv2.imencode('.png',mask)[1].tobytes()
    decoded=decoding(MemoryPNG(),row['mask_sha256'],[None,None])
    need(witness(decoded,NA,row,axes,target,4.)['pixels']==1,'witness pixel')
    need(witness(decoded,NA+1,row,axes,target,4.) is None,'wrong target')
    reject(lambda:witness(decoded,NA,row,axes,target+[2.,0.,0.],4.))
    mask[310,310]=NA+1
    reject(lambda:decoding(MemoryPNG(),row['mask_sha256'],[None,None]))
    print('PASS synthetic geometry, 21 exposures, disabled gaps, camera alignment, SHA-256, 2,016 pairs, finite braking and tail',flush=True)


if __name__=='__main__':
    if sys.argv[1:]==['--selftest']:selftest()
    elif len(sys.argv)==2:main(sys.argv[1])
    else:raise SystemExit('Use discover_check.py --selftest or run.py audit RUN_NAME')
