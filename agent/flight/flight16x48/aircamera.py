"""Native off-screen Tokyo rendering for the simulator only. Per-camera RGB, axis depth and evaluator ID."""
from pathlib import Path
import math,sys,json
import numpy as np
import cv2
from airtiles import load,TOKYO,CACHE,OUT
from airshaders import gl,terrain,shade,city,sky_v,sky_f,body,coating
from airframe import build
try:
    import moderngl as glmod
except ImportError:
    glmod=None  # The CPU fixtures never construct a renderer.

# Only opt in when rendering a separate presentation mesh.
if (CACHE/'display.json').is_file():
    _shader=Path(__file__).with_name('display.glsl')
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

    def __init__(self,side=640):
        self.side=side
        self.ctx=c=glmod.create_standalone_context(require=330)
        self.info={'renderer':c.info['GL_RENDERER'],'version':c.info['GL_VERSION']}
        self.back=back=c.program(vertex_shader=gl(sky_v),fragment_shader=gl(sky_f))
        self.floor=floor=c.program(vertex_shader=gl(terrain),fragment_shader=gl(city))
        self.hull=hull=c.program(vertex_shader=gl(body),fragment_shader=gl(coating))
        zonly=c.program(vertex_shader=gl(shade),fragment_shader=gl('void main(){}'))
        self.sky=c.vertex_array(back,[])
        self.mesh=c.vertex_array(hull,[(c.buffer(build()),'3f 3f 3f 1f','point','norm','albedo','part')])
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
        records=load()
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
        sunpass.release();zonly.release()
        self.fbo=c.framebuffer([c.texture((side,side),4),c.texture((side,side),1,dtype='f4')],c.depth_renderbuffer((side,side)))
        self.fbo.use()
        self.ortho.use(0);self.sunmap.use(3)
        self.raw=np.empty((side,side,4),np.uint8)
        self.z=np.empty((side,side),np.float32)
        self.ptr=np.empty((side,side),np.float32)
        self.state=np.zeros((64,4),np.float32);self.state[:,1]=-2000
        self.vel=np.zeros_like(self.state)
        self.aim=np.zeros((128,4),np.float32)
        self.aim[:,2]=-1

    def _camera(self,v):
        p,r,u,f=(np.asarray(v[k],dtype=float) for k in ('pos','right','up','dir'))
        z=1/math.tan(math.radians(v['fov']*.5))
        for prog in [self.floor,self.hull,self.back]:
            prog['right'].value=tuple(r);prog['up'].value=tuple(u)
            prog['forward'].value=tuple(f);prog['focal'].value=z
        self.hull['eye'].value=self.floor['eye'].value=tuple(p)
        self.hull['own'].value=int(v['i'])
        self.fbo.clear(depth=1.)
        self.ctx.disable(glmod.DEPTH_TEST);self.sky.render(vertices=3)
        self.ctx.enable(glmod.DEPTH_TEST)
        # Frustum-AABB occluder submission. Applies to city geometry only.
        normals=np.stack([f,f+z*r,f-z*r,f+z*u,f-z*u,-f])
        d=(self.centers-p)@normals.T+self.sizes@np.abs(normals).T
        d[:,-1]+=580
        for i in np.flatnonzero(np.min(d,axis=1)>=0):
            va,w,a=self.tiles[i]
            w.use(1);a.use(2)
            va.render()
        # Conservative hull culling uses a 0.6 m enclosing sphere.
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
        for j,v in enumerate(views):
            self._camera(v)
            self.fbo.read_into(self.raw,components=4,attachment=0,alignment=1)
            self.fbo.read_into(self.z,components=1,attachment=1,dtype='f4',alignment=1)
            cv2.cvtColor(self.raw,cv2.COLOR_RGBA2BGR,dst=img[j])
            cv2.flip(img[j],0,img[j])
            ids[j]=self.raw[::-1,:,3]
            np.multiply(self.z,100.,out=self.ptr)
            np.rint(self.ptr,out=self.ptr)
            dep[j]=self.ptr[::-1]
        return img,dep,ids

    def close(self):
        if self.ctx is not None:
            self.ctx.release();self.ctx=None
