"""Conservative split bounding boxes and pipelined color/depth readback.
The vertex and fragment shader pair is unchanged. Block rejection tests all
six planes and expands the test by two centimetres. Draw order is preserved.
"""
from bootstrap import LEGACY
from rt_render import Atlas,glmod
from airtiles import load,CACHE
import numpy as np,cv2,math,time

class TrimAtlas(Atlas):
    def __init__(self,side=320,cols=4,rows=4,parts=3072):
        super().__init__(side,cols,rows)
        tile=[];first=[];end=[];boxes=[]
        step=parts*3
        for i,v in enumerate(load()):
            arr=np.memmap(CACHE/v['key'],dtype='f4',mode='r').reshape(-1,13)
            pts=arr[:,:3];bins=np.arange(0,len(arr),step)
            a=np.minimum.reduceat(pts,bins);b=np.maximum.reduceat(pts,bins)
            first.extend(bins);end.extend(np.minimum(bins+step,len(arr)))
            tile.extend([i]*len(a));boxes.append(np.hstack(((a+b)*.5,(b-a)*.5)))
        self.block=np.ascontiguousarray(np.concatenate(boxes).T,dtype='f4')
        self.tile=np.array(tile)
        self.starts=np.array(first);self.ends=np.array(end)
        self.pbo=[(self.ctx.buffer(reserve=self.raw.nbytes),self.ctx.buffer(reserve=self.z.nbytes)) for _ in range(2)]
        self.ids=np.zeros(64,dtype='i4')
        self.info.update(block_triangles=parts,block_count=len(tile),buffered=True)
    def visible(self,views):
        p=np.asarray([q['pos'] for q in views])
        f=np.asarray([q['dir'] for q in views])
        z=np.array([1/math.tan(math.radians(q['fov']*.5)) for q in views])
        up=np.asarray([q['up'] for q in views]);right=np.asarray([q['right'] for q in views])
        u=z[:,None]*up;r=z[:,None]*right
        normals=np.stack([f,f+r,f-r,f+u,f-u,-f],1)
        plane=(normals@p[:,:,None])
        plane[:,-1]-=580.
        M=np.concatenate((normals,np.abs(normals)),axis=-1).astype('f4')
        distances=M@self.block
        keep=(distances>=plane.astype('f4')-.02).all(axis=1)
        start=keep.copy();end=keep.copy()
        cut=self.tile[1:]!=self.tile[:-1]
        start[:,1:]&=(~keep[:,:-1])|cut
        end[:,:-1]&=(~keep[:,1:])|cut
        hull=(normals@self.state[:,:3].T+.60*np.linalg.norm(normals,axis=-1,keepdims=True)>=plane).all(axis=1)
        hull[np.arange(len(views)),[v['i'] for v in views]]=False
        return p,f,right,up,z,start,end,hull
    def _render(self,j,v,parts):
        p,f,r,u,z,start,end,hull=parts
        a,b,c,e=tuple(r[j]),tuple(u[j]),tuple(f[j]),tuple(p[j])
        for prog in [self.floor,self.hull,self.back]:
            prog['right'].value=a;prog['up'].value=b
            prog['forward'].value=c;prog['focal'].value=z[j]
        self.hull['eye'].value=self.floor['eye'].value=e
        self.hull['own'].value=int(v['i'])
        self.ctx.disable(glmod.DEPTH_TEST);self.sky.render(vertices=3)
        self.ctx.enable(glmod.DEPTH_TEST)
        last=-1
        starts=np.flatnonzero(start[j]);ends=np.flatnonzero(end[j])
        index=self.tile[starts].tolist()
        first=self.starts[starts];length=(self.ends[ends]-first).tolist()
        for i,offset,count in zip(index,first.tolist(),length):
            if last!=i:
                va,w,tex=self.tiles[i]
                w.use(1);tex.use(2)
                last=i
            va.render(vertices=count,first=offset)
        selected=np.flatnonzero(hull[j])
        if len(selected):
            self.ids[:len(selected)]=selected
            self.hull['visible'].write(self.ids)
            self.mesh.render(instances=len(selected))
    def render(self,planes,views,t):
        n=len(views);s=self.side
        self.state[:,1]=-2000
        for q in planes:
            i=int(q['i']);self.state[i,:3]=q['pos'];self.state[i,3]=math.radians(q['yaw'])
            self.vel[i,:3]=q['vel'];self.aim[i*2:i*2+2,:3]=q['gaze']
        self.hull['time'].value=float(t)
        self.hull['loc'].write(self.state);self.hull['vel'].write(self.vel);self.hull['gaze'].write(self.aim)
        parts=self.visible(views)
        img=np.empty((n,s,s,3),'u1');dep=np.empty((n,s,s),'u2');ids=np.empty((n,s,s),'u1')
        size=self.rows*self.cols
        def harvest(k,pbo):
            pbo[0].read_into(self.raw);pbo[1].read_into(self.z)
            np.multiply(self.z,100.,out=self.z);np.rint(self.z,out=self.z)
            for j in range(min(n-k,size)):
                x=s*(j%self.cols);y=s*(j//self.cols)
                raw=self.raw[y:y+s,x:x+s]
                cv2.cvtColor(raw,cv2.COLOR_RGBA2BGR,dst=img[k+j])
                cv2.flip(img[k+j],0,img[k+j])
                ids[k+j]=raw[::-1,:,3]
                dep[k+j]=self.z[y:y+s,x:x+s][::-1]
        prior=None
        for k in range(0,n,size):
            self.fbo.clear(depth=1.)
            for j,v in enumerate(views[k:k+size]):
                self.fbo.viewport=(s*(j%self.cols),s*(j//self.cols),s,s)
                self._render(k+j,v,parts)
            self.fbo.viewport=(0,0,self.width,self.height)
            pbo=self.pbo[(k//size)%2]
            self.fbo.read_into(pbo[0],components=4,attachment=0,alignment=1)
            self.fbo.read_into(pbo[1],components=1,attachment=1,dtype='f4',alignment=1)
            if prior is not None:harvest(*prior)
            prior=(k,pbo)
        if prior is not None:harvest(*prior)
        return img,dep,ids
