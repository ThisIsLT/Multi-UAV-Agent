"""Tiled camera atlas with bounded readback and the original Tokyo shaders."""
from bootstrap import LEGACY
from aircamera import Renderer,glmod
import numpy as np,cv2,math,time,os

class Atlas(Renderer):
    def __init__(self,side,cols=4,rows=4):
        super().__init__(side)
        c=self.ctx
        self.cols,self.rows=cols,rows
        self.width,self.height=sz=(side*cols,side*rows)
        self.fbo=c.framebuffer([c.texture(sz,4),c.texture(sz,1,dtype='f4')],c.depth_renderbuffer(sz))
        self.fbo.use()
        self.ortho.use(0);self.sunmap.use(3)
        self.raw=np.empty((sz[1],sz[0],4),np.uint8)
        self.z=np.empty((sz[1],sz[0]),np.float32)
        self.info['batch']=rows*cols

    def _camera(self,v):
        p,r,u,f=(np.asarray(v[k],dtype=float) for k in ('pos','right','up','dir'))
        z=1/math.tan(math.radians(v['fov']*.5))
        for prog in [self.floor,self.hull,self.back]:
            prog['right'].value=tuple(r);prog['up'].value=tuple(u)
            prog['forward'].value=tuple(f);prog['focal'].value=z
        self.hull['eye'].value=self.floor['eye'].value=tuple(p)
        self.hull['own'].value=int(v['i'])
        self.ctx.disable(glmod.DEPTH_TEST);self.sky.render(vertices=3)
        self.ctx.enable(glmod.DEPTH_TEST)
        normals=np.stack([f,f+z*r,f-z*r,f+z*u,f-z*u,-f])
        d=(self.centers-p)@normals.T+self.sizes@np.abs(normals).T
        d[:,-1]+=580
        for i in np.flatnonzero(np.min(d,axis=1)>=0):
            va,w,a=self.tiles[i]
            w.use(1);a.use(2)
            va.render()
        d=(self.state[:,:3]-p)@normals.T+.60*np.linalg.norm(normals,axis=1)
        d[:,-1]+=580
        active=np.flatnonzero(d.min(axis=1)>=0)
        active=active[active!=v['i']]
        if len(active):
            ids=np.zeros(64,dtype='i4');ids[:len(active)]=active
            self.hull['visible'].write(ids)
            self.mesh.render(instances=len(active))

    def render(self,planes,views,t):
        n=len(views);s=self.side
        self.state[:,1]=-2000
        for plane in planes:
            i=int(plane['i'])
            self.state[i,:3]=plane['pos'];self.state[i,3]=math.radians(plane['yaw'])
            self.vel[i,:3]=plane['vel']
            self.aim[i*2:i*2+2,:3]=plane['gaze']
        self.hull['time'].value=float(t)
        self.hull['loc'].write(self.state);self.hull['vel'].write(self.vel);self.hull['gaze'].write(self.aim)
        img=np.empty((n,s,s,3),'u1');dep=np.empty((n,s,s),'u2');ids=np.empty((n,s,s),'u1')
        size=self.rows*self.cols
        for k in range(0,n,size):
            self.fbo.clear(depth=1.)
            for j,v in enumerate(views[k:k+size]):
                self.fbo.viewport=(s*(j%self.cols),s*(j//self.cols),s,s)
                self._camera(v)
            self.fbo.viewport=(0,0,self.width,self.height)
            self.fbo.read_into(self.raw,components=4,attachment=0,alignment=1)
            self.fbo.read_into(self.z,components=1,attachment=1,dtype='f4',alignment=1)
            np.multiply(self.z,100.,out=self.z);np.rint(self.z,out=self.z)
            for j in range(min(n-k,size)):
                x=s*(j%self.cols);y=s*(j//self.cols)
                raw=self.raw[y:y+s,x:x+s]
                cv2.cvtColor(raw,cv2.COLOR_RGBA2BGR,dst=img[k+j])
                cv2.flip(img[k+j],0,img[k+j])
                ids[k+j]=raw[::-1,:,3]
                dep[k+j]=self.z[y:y+s,x:x+s][::-1]
        return img,dep,ids
