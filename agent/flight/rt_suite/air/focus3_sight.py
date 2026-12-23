"""Pinhole projection of observed paint and independent range returns. No IDs."""
import math
import numpy as np
import cv2
cv2.setNumThreads(1)
def sense(view,image,depth):
    n=len(image)
    if image.shape!=(n,n,3) or depth.shape!=(n,n) or image.dtype!=np.uint8 or depth.dtype!=np.uint16:raise ValueError("RGBD only")
    # Team liveries. Use raw optical pixels before chroma subsampling.
    if view['i']<16:
        mask=cv2.inRange(image,(153,118,0),(255,255,82))
    else:
        mask=cv2.inRange(image,(0,33,154),(90,122,255))
    uv=cv2.findNonZero(mask)
    if uv is None:return []
    i,j=uv.reshape(-1,2).T
    d=depth[j,i].astype(float)*.01
    ok=(d>1.)&(d<295.)
    if not ok.any():return []
    j,i,d=j[ok],i[ok],d[ok]
    f=.5*n/math.tan(math.radians(view['fov']*.5))
    rays=(np.asarray(view['dir'])[None]+(i+.5-n*.5)[:,None]/f*view['right']-
          (j+.5-n*.5)[:,None]/f*view['up'])
    points=np.array(view['pos'])+d[:,None]*rays
    ok=(points[:,1]>=9.5)&(points[:,1]<=90.5)
    pts=points[ok];i,j,d=i[ok],j[ok],d[ok]
    results=[]
    for _ in range(128):
        if not len(i):break
        small=(np.abs(pts-pts[0])<.52).all(axis=1)
        center=np.mean(pts[small],axis=0)
        cut=np.sum((pts[small]-center)**2,axis=1).argmin()
        u,v=int(i[small][cut]),int(j[small][cut]);z=float(d[small][cut])
        pts=pts[~small];i,j,d=i[~small],j[~small],d[~small]
        painted=int(small.sum())
        if painted<4 and z<18.:continue
        # Background annulus rejects paint directly attached to rooftops and walls.
        span=int(math.ceil(f*.59/z))+1
        ring=[float(depth[y,x])*.01 for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(-1,-1),(1,-1))
              if 0<=(x:=u+span*dx)<n and 0<=(y:=v+span*dy)<n]
        if not ring or sum(val<=0 or abs(val-z)>.7 for val in ring)<len(ring)*.60:continue
        radius=max(2,int(.47*f/z))
        x,y=max(u-radius,0),max(v-radius,0);x2,y2=min(n,u+radius+1),min(n,v+radius+1)
        patch=depth[y:y2,x:x2]
        jj,ii=np.nonzero(np.abs(patch.astype('i')-round(100*z))<45)
        tiny=painted<4 or len(jj)<6
        if tiny:
            # Distant paint can project to one pixel. Require a floating depth
            # island surrounded by more distant returns and a matching hue.
            if z<18. or not len(jj) or len(ring)<6:continue
            if sum(val<=0 or val>z+1.5 for val in ring)<len(ring)*.875:continue
            blue,green,red=map(float,image[v,u])
            if view['i']<16:
                if abs(green-.84*blue)>17 or red>43:continue
            elif abs(green-.30*red)>17 or abs(blue-.08*red)>22:continue
            if len(jj)>max(9,1.3*(.55*f/z)**2):continue
        ii+=x;jj+=y
        p=np.array(view['pos'])+depth[jj,ii].astype(float)[:,None]*.01*(np.array(view['dir'])[None]+(ii+.5-n*.5)[:,None]*view['right']/f-(jj+.5-n*.5)[:,None]*view['up']/f)
        cen=(np.quantile(p,.05,axis=0)+np.quantile(p,.95,axis=0))*.5
        if np.linalg.norm(cen-center)>.27:continue
        if len(ii)>10:cen+=np.asarray(view['dir'])*.026
        if any(np.linalg.norm(cen-r['xyz'])<.75 for r in results):continue
        results.append(dict(u=u,v=v,xyz=cen.round(4).tolist(),box=[int(ii.min()),int(jj.min()),int(ii.max()-ii.min()+1),int(jj.max()-jj.min()+1)],
                       q=round(min(.49 if tiny else 1.,.32+.18*math.log2(1+len(ii))),2),pixels=len(ii),color_px=painted,**({'sparse':True} if tiny else {})))
    return sorted(results,key=lambda v:-v['q'])[:48]
