"""Online RGB-D tools. No scene geometry, instance maps or reference positions."""
X0,Z0,SIZE,STEP=480,840,240,2
import cv2, numpy as np
import math
from pathlib import Path

def jpeg(im):
    return cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,94])[1].tobytes()

def decode(jpg):
    return cv2.imdecode(np.frombuffer(jpg,np.uint8),cv2.IMREAD_COLOR)

def project(meta,depth):
    n=meta['side']
    M=np.asarray(meta['matrix'],np.float32).reshape(4,4).T
    ray=(np.arange(n,dtype=np.float32)+.5-n/2)*np.float32(2*math.tan(math.radians(meta['fov']/2))/n)
    d=depth.astype(np.float32)/100
    return tuple(M[i,3]+d*(M[i,0]*ray[None,:]-M[i,1]*ray[:,None]-M[i,2]) for i in range(3))

def coverage(X,Y,Z,stride=4):
    x,y,z=(a[::stride,::stride] for a in (X,Y,Z))
    valid=(y>-5)&(y<8)&(x>=X0)&(x<X0+SIZE)&(z>=Z0)&(z<Z0+SIZE)
    # 120x120 horizontal cells at street level. Does not count occluding roofs.
    return np.unique(np.minimum(119,((z[valid]-Z0)/STEP).astype(int))*120+np.minimum(119,((x[valid]-X0)/STEP).astype(int)))

def ground_ring(meta,Y,item):
    # Test the four projected edges independently. Vehicles and pedestrians
    # can be partially hidden. Never infer a free lane from an off-frame ray.
    n=meta["side"]
    M=np.asarray(meta["matrix"]).reshape(4,4).T
    x,y,z=item["xyz"]
    length,width,height=item["dims"]
    ground=y-.5*height
    theta=math.radians(item["angle"])
    c,s=math.cos(theta),math.sin(theta)
    samples=np.tile(np.linspace(-.83,.83,7),3)
    offsets=np.repeat([.32,.66,1.02],7)
    u=samples*(length*.5);v=samples*(width*.5)
    du=offsets+length*.5;dv=offsets+width*.5
    a=np.stack([du,-du,u,u])
    b=np.stack([v,v,dv,-dv])
    world=np.stack([x+a*c-b*s,np.full(a.shape,ground),z+a*s+b*c],axis=-1)
    camera=(world-M[:3,3])@M[:3,:3]
    f=n/(2*math.tan(math.radians(meta["fov"]*.5)))
    ix=(n*.5-f*camera[...,0]/camera[...,2]).astype(int)
    iy=(n*.5+f*camera[...,1]/camera[...,2]).astype(int)
    valid=(ix>=0)&(ix<n)&(iy>=0)&(iy<n)
    error=np.abs(Y[iy.clip(0,n-1),ix.clip(0,n-1)]-ground)
    clear=(error<.17)&valid
    return [int(a) for a in clear.sum(axis=1)]

def proposals(meta,depth,with_shapes=False,basic=False):
    X,Y,Z=project(meta,depth)
    cov=coverage(X,Y,Z)
    n=meta['side']
    mpp=(meta['pose']['pos'][1]-3)*2*math.tan(math.radians(meta['fov']/2))/n
    # Local lower envelope after suppressing spurious deep pixels.
    ys=np.where((Y>-5)&(Y<11.8),Y,12.).astype('f')
    low=cv2.erode(cv2.medianBlur(ys,5),np.ones((int(5/mpp)|1,)*2,'uint8'))
    relief=ys-low
    band=((relief>.59)&(ys<11.2)&(low<5.4)&(relief<6.3)).astype('uint8')
    r=max(3,int(.20/mpp)|1)
    band=cv2.morphologyEx(band,cv2.MORPH_OPEN,np.ones((r,r),np.uint8))
    band=cv2.morphologyEx(band,cv2.MORPH_CLOSE,np.ones((r,r),np.uint8))
    def regions(band):
        count,comp,stats,centers=cv2.connectedComponentsWithStats(band)
        result=[]
        for k in range(1,count):
            x,y,w,h,area=map(int,stats[k])
            if not 1.8 < area*mpp*mpp < 70. or max(w,h)*mpp<2.: continue
            j,i=np.nonzero(comp[y:y+h,x:x+w]==k)
            i+=x;j+=y
            valid=(relief[j,i]<6.3)&(relief[j,i]>.55)
            j,i=j[valid],i[valid]
            if len(i)<20:continue
            pts=np.column_stack((X[j,i],Z[j,i])).astype('f')
            rect=cv2.minAreaRect(pts)
            breadth,length=sorted(rect[1])
            if not (.85<breadth<5.0 and 2.2<length<16 and length>1.19*breadth):continue
            xc,zc=rect[0]
            if not(X0<=xc<=X0+SIZE and Z0<=zc<=Z0+SIZE): continue
            # Cite an actually measured depth pixel close to the estimated centre.
            idx=int(np.argmin((pts[:,0]-xc)**2+(pts[:,1]-zc)**2))
            u,v=int(i[idx]),int(j[idx])
            ypeak=float(np.percentile(Y[j,i],98));ground=float(np.median(low[j,i]))
            height=ypeak-ground
            if height<.9 or height>6 or (height>4.9 and (breadth<1.95 or breadth>3.9 or length>8.8)):continue
            angle=rect[2]+(90 if rect[1][0]<rect[1][1] else 0)
            quality=min(1.,area*mpp*mpp/(length*breadth))*(1 if min(x,y,n-x-w,n-y-h)>2 else .5)
            result.append(dict(xyz=[round(xc,2),round(ground+.5*height,2),round(zc,2)],
                u=round((u+.5)*1000/n,3),v=round((v+.5)*1000/n,3),box=[x,y,w,h],
                dims=[round(a,1) for a in (length,breadth,height)],angle=round(angle%180,2),q=round(quality,3)))
            if with_shapes:
                result[-1]['_points']=np.column_stack((X[j,i],Y[j,i]-ground,Z[j,i]))
        return result
    def finish(result):
        if with_shapes:
            from .roof import score_points
            for item in result:
                item['atlas_match']=score_points(item.pop('_points'),item)
                item['ground_ring']=ground_ring(meta,Y,item)
                item['suggest']=[k for k,_ in item['atlas_match']]
        return sorted(result,key=lambda a:-a['q']),cov
    result=regions(band)
    if basic:return finish(result)
    # A tree crown or a facade can touch the roof in projection.
    # Re-segment below the high clutter and veto duplicate components.
    low_band=((relief>.63)&(relief<4.55)&(low<5.4)&(ys<11.2)).astype('uint8')
    r=max(3,int(.72/mpp)|1)
    low_band=cv2.morphologyEx(low_band,cv2.MORPH_OPEN,np.ones((r,r),np.uint8))
    for item in regions(low_band):
        if item['q']<.52 or item['dims'][0]<2.75 or item['dims'][1]>3.9:continue
        def overlap(other):
            x,y,w,h=other['box']
            a,b,c,d=item['box']
            intersection=max(0,min(x+w,a+c)-max(x,a))*max(0,min(y+h,b+d)-max(y,b))
            dist=math.hypot(other['xyz'][0]-item['xyz'][0],other['xyz'][2]-item['xyz'][2])
            return dist<2.35 or intersection>.63*min(w*h,c*d)
        prior=[v for v in result if overlap(v)]
        if prior and any(v['q']>=.44 and (v['dims'][2]<4.75 or v['dims'][0]>5.8) for v in prior):continue
        for v in prior:result.remove(v)
        item['layer']='lower'
        result.append(item)
    # Long elevated cargo roofs can stay joined to lower branches. Recover
    # the continuous raised slab, without treating the cab as a second car.
    high=((relief>1.2)&(relief<4.05)&(ys<11.2)&(low<5.4)).astype('uint8')
    high=cv2.morphologyEx(high,cv2.MORPH_OPEN,np.ones((r,r),np.uint8))
    for slab in regions(high):
        l,b,_=slab['dims']
        if l<9.3 or b<1.9 or b>3.85 or slab['q']<.67:continue
        x,y,w,h=slab['box']
        if min(x,y,n-x-w,n-y-h)<3:continue
        same=[v for v in result if x-3<v['u']*n/1000<x+w+3 and y-3<v['v']*n/1000<y+h+3 and
              math.hypot(v['xyz'][0]-slab['xyz'][0],v['xyz'][2]-slab['xyz'][2])<.47*l]
        if any(v['dims'][0]>.85*l and v['q']>.5 and v['dims'][2]<4.65 for v in same):continue
        for v in same:result.remove(v)
        slab['layer']='cargo'
        result.append(slab)
    return finish(result)

def crop(image,box):
    x,y,w,h=box;n=len(image)
    d=max(9,round(.13*max(w,h)))
    return image[max(0,y-d):min(n,y+h+d),max(0,x-d):min(n,x+w+d)]

def mosaic(entries,cols=4):
    # Stable local proposal numbers, separate from category codes.
    width,height=232,218
    grid=np.full((height*math.ceil(len(entries)/cols),width*cols,3),238,'uint8')
    for j,(name,im) in enumerate(entries):
        h,w=im.shape[:2]
        scale=min((width-6)/w,(height-33)/h)
        tile=cv2.resize(im,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_CUBIC)
        h,w=tile.shape[:2];x,y=j%cols*width,j//cols*height
        left=x+(width-w)//2;top=y+29+(height-29-h)//2
        grid[top:top+h,left:left+w]=tile
        cv2.rectangle(grid,(x,y),(x+width-2,y+26),(68,54,32),-1)
        cv2.putText(grid,name,(x+7,y+20),cv2.FONT_HERSHEY_SIMPLEX,.48,(255,255,255),1,cv2.LINE_AA)
    return jpeg(grid)

def board(rgb,items,extra=()):
    image=decode(rgb)
    cards=[(f"P{j+1} {v['badge']}  "+'x'.join(f'{q:g}' for q in v['dims']),crop(image,v['box'])) for j,v in enumerate(items)]
    cards.extend(extra)
    return mosaic(cards,min(4,len(cards))) if cards else None
