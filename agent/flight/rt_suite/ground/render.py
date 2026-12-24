"""Native off-screen Tokyo rendering for the simulator only. Per-camera RGB, axis depth and evaluator ID."""
from pathlib import Path
import math,sys,json
import numpy as np
import cv2
from .airtiles import load,TOKYO,CACHE,OUT
from .airshaders import gl,terrain,shade,city,sky_v,sky_f,common
from .assets import read_model,vehicle_v,vehicle_f,shadow_v
try:
    import moderngl as glmod
except ImportError:
    glmod=None  # The CPU fixtures never construct a renderer.

# Only opt in when rendering a separate presentation mesh.
if (CACHE/'display.json').is_file():
    _shader=Path(__file__).resolve().parents[2]/'flight16x48/display.glsl'
    city=city.split('void main()')[0]+_shader.read_text(encoding='ascii')
    sky_f=sky_f.replace('vec3(.26,.55,.83)','vec3(.29,.52,.75)')

def ortho():
    root=TOKYO/'ortho/tokyo'
    meta=json.loads((root/'index.json').read_bytes())
    x0,x1,y0,y1,z=[meta[k] for k in ('x0','x1','y0','y1','z')]
    canvas=np.full(((y1-y0+1)*256,(x1-x0+1)*256,3),107,np.uint8)
    for i in range(x0,x1+1):
        for j in range(y0,y1+1):
            file=root/f'{z}_{i}_{j}.jpg'
            if file.exists():
                x,y=256*(i-x0),256*(j-y0)
                canvas[y:y+256,x:x+256]=cv2.imread(str(file))
    origin=json.loads((TOKYO/'tiles/tokyo/manifest.json').read_bytes())['origin']
    lon,lat=origin['lon'],origin['lat']
    rad=math.radians(lat)
    my=111132.954-559.822*math.cos(2*rad)+1.175*math.cos(4*rad)
    mx=111412.84*math.cos(rad)-93.5*math.cos(3*rad)
    def x(i):return (i/2**z*360-180-lon)*mx
    def y(j):return (lat-math.degrees(math.atan(math.sinh(math.pi*(1-2*j/2**z)))))*my
    return canvas,(x(x0),y(y0),1/(x(x1+1)-x(x0)),1/(y(y1+1)-y(y0)))

class Renderer:
    def _texture(self,a):
        tex=self.ctx.texture((a.shape[1],a.shape[0]),3,cv2.cvtColor(a,cv2.COLOR_BGR2RGB).tobytes(),alignment=1)
        tex.repeat_x=tex.repeat_y=False
        tex.build_mipmaps()
        return tex

    def _atlas(self,name):
        file=TOKYO/'tiles/tokyo'/name if name else None
        if file and file.is_file():
            a=cv2.imread(str(file))
            if max(a.shape[:2])>1024:
                a=cv2.resize(a,(1024,1024),interpolation=cv2.INTER_AREA)
        else:a=np.full((8,8,3),132,np.uint8)
        return self._texture(a)

    def __init__(self,actors,side=512):
        self.side=side
        self.ctx=c=glmod.create_standalone_context(require=330)
        self.info={'renderer':c.info['GL_RENDERER'],'version':c.info['GL_VERSION']}
        self.back=back=c.program(vertex_shader=gl(sky_v),fragment_shader=gl(sky_f))
        self.floor=floor=c.program(vertex_shader=gl(terrain),fragment_shader=gl(city))
        self.hull=hull=c.program(vertex_shader=gl(vehicle_v),fragment_shader=gl(vehicle_f))
        zonly=c.program(vertex_shader=gl(shade),fragment_shader=gl('void main(){}'))
        self.sky=c.vertex_array(back,[])
        ortho_img,bounds=ortho()
        self.ortho=self._texture(ortho_img)
        floor['orthoMap'].value=bounds
        for i,key in enumerate(('ortho','wall','roof','shadow')):floor[key].value=i
        hull['shadow'].value=3
        self.sunmap=c.depth_texture((4096,4096))
        self.sunmap.repeat_x=self.sunmap.repeat_y=False
        sunpass=c.framebuffer(depth_attachment=self.sunmap)
        sunpass.use();sunpass.clear(depth=1.)
        c.enable_only(glmod.DEPTH_TEST)
        self.tiles=[];boxes=[]
        records=[rec for rec in load() if 0<=rec["x"]<=4 and 1<=rec["z"]<=5]
        for tile in records:
            arr=np.fromfile(CACHE/tile['key'],dtype='f4').reshape(-1,13)
            xyz=arr[:,:3]
            boxes.append((xyz.min(axis=0),xyz.max(axis=0)))
            vbo=c.buffer(arr)
            va=c.vertex_array(floor,[(vbo,'3f 3f 3f 2f 1f 1f','point','norm','albedo','uv','kind','scale')])
            vr=c.vertex_array(zonly,[(vbo,'3f 40x','point')])
            vr.render();vr.release()
            self.tiles.append((va,self._atlas(tile.get('walls')),self._atlas(tile.get('atlas'))))
        self.info.update(triangles=sum(t['n'] for t in records)//3,buildings=sum(t['buildings'] for t in records),tiles=len(records))
        self.boxes=np.array(boxes)
        self.centers=self.boxes.mean(axis=1)
        self.sizes=(self.boxes[:,1]-self.boxes[:,0])*.5
        self.sunpass=sunpass;self.zonly=zonly
        self.fbo=c.framebuffer([c.texture((side,side),4),c.texture((side,side),1,dtype='f4')],c.depth_renderbuffer((side,side)))
        self.fbo.use()
        self.ortho.use(0);self.sunmap.use(3)
        self.raw=np.empty((side,side,4),np.uint8)
        self.z=np.empty((side,side),np.float32)
        self.ptr=np.empty((side,side),np.float32)


        self.depth_only=c.program(vertex_shader=gl(shadow_v),fragment_shader=gl('void main(){}'))
        self.hull['diffuse'].value=4
        self.vehicles=[]
        shapes={}
        for obj in actors:
            key=obj['key']
            if key not in shapes:
                vertices,idx,texture=read_model(key)
                vbo=c.buffer(vertices);ibo=c.buffer(idx)
                shape=c.vertex_array(self.hull,[(vbo,'3f 3f 2f 3f','point','norm','uv','shade')],ibo)
                s=c.vertex_array(self.depth_only,[(vbo,'3f 32x','point')],ibo)
                shapes[key]=(shape,s,self._texture(texture))
            self.vehicles.append((*shapes[key],obj['scale_xyz'][0]))
        self.radius=np.array([np.linalg.norm([*a['half_xz'],a['extent_xyz'][1]]) for a in actors])
        self.info.update(glbs=len(shapes))
        self.vehicle_sunmap=c.depth_texture((4096,4096))
        self.vehicle_sunmap.repeat_x=self.vehicle_sunmap.repeat_y=False
        self.sunbuffer=c.framebuffer(depth_attachment=self.vehicle_sunmap)

    def begin(self,poses):
        self.poses=poses
        self.ctx.copy_framebuffer(self.sunbuffer,self.sunpass)
        self.sunbuffer.use()
        prog=self.depth_only
        for i,pose in enumerate(poses):
            _,mesh,_,sz=self.vehicles[i]
            prog['pose'].value=tuple(pose)
            prog['size'].value=sz
            mesh.render()
        self.fbo.use()
        self.ortho.use(0);self.vehicle_sunmap.use(3)

    def camera(self,v):
        p,a=(np.asarray(v[k],float) for k in ('pos','aim'))
        f=a-p;f/=np.linalg.norm(f)
        r=np.cross(f,[0.,0.,-1.])
        r/=np.linalg.norm(r);u=np.cross(r,f)
        z=1/math.tan(math.radians(v['fov']*.5))
        for prog in (self.floor,self.hull,self.back):
            prog['right'].value=tuple(r);prog['up'].value=tuple(u)
            prog['forward'].value=tuple(f);prog['focal'].value=z
        self.floor['eye'].value=self.hull['eye'].value=tuple(p)
        self.fbo.clear(depth=1.)
        self.ctx.disable(glmod.DEPTH_TEST);self.sky.render(vertices=3)
        self.ctx.enable(glmod.DEPTH_TEST)
        normals=np.stack([f,f+z*r,f-z*r,f+z*u,f-z*u,-f])
        d=(self.centers-p)@normals.T+self.sizes@np.abs(normals).T
        d[:,-1]+=580.
        for i in np.flatnonzero(d.min(1)>=0):
            va,w,b=self.tiles[i]
            w.use(1);b.use(2);va.render()
        d=(self.poses[:,:3]-p)@normals.T+self.radius[:,None]*np.linalg.norm(normals,axis=1)
        d[:,-1]+=580.
        for i in np.flatnonzero(d.min(1)>=0):
            shape,_,tex,sz=self.vehicles[i]
            self.hull['pose'].value=tuple(self.poses[i])
            self.hull['size'].value=sz
            self.hull['label'].value=(int(i)+1)/255.
            tex.use(4);shape.render()
        self.fbo.read_into(self.raw,components=4,attachment=0,alignment=1)
        self.fbo.read_into(self.z,components=1,attachment=1,dtype='f4',alignment=1)
        np.multiply(self.z,100.,out=self.ptr)
        np.rint(self.ptr,out=self.ptr)
        dep=self.ptr[::-1].astype('uint16')
        img=cv2.flip(cv2.cvtColor(self.raw,cv2.COLOR_RGBA2BGR),0)
        mask=self.raw[::-1,:,3].copy()
        mat=np.eye(4);mat[:3,:]=np.stack((r,u,-f,p),axis=1)
        return img,dep,mask,mat.T.ravel().tolist()
    def close(self):
        if self.ctx:self.ctx.release();self.ctx=None
