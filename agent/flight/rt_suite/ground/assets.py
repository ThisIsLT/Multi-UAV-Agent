"""Read local, SHA-verified V8 glTF vehicle meshes. GPU outputs RGB and axis depth."""
import json,struct
import cv2,numpy as np
from .airshaders import common
from .placement import LIBRARY
def read_model(key):
    b=(LIBRARY/'models'/(key+'.glb')).read_bytes()
    n=struct.unpack_from('<I',b,12)[0]
    d=json.loads(b[20:20+n]);start=28+n
    def attr(i):
        a=d['accessors'][i];v=d['bufferViews'][a['bufferView']]
        dt={5126:np.dtype('<f4'),5123:np.dtype('<u2'),5125:np.dtype('<u4')}[a['componentType']]
        count={'VEC2':2,'VEC3':3,'SCALAR':1}[a['type']]
        off=start+v.get('byteOffset',0)+a.get('byteOffset',0)
        return np.ndarray((a['count'],count),dtype=dt,buffer=b,offset=off,strides=(v.get('byteStride',count*dt.itemsize),dt.itemsize))
    prim=d['meshes'][0]['primitives'];assert 1<=len(prim)<=2
    m=prim[0];a=m['attributes']
    surface=d['materials'][m['material']]['pbrMetallicRoughness']['baseColorTexture']['index']
    v=d['bufferViews'][d['images'][d['textures'][surface]['source']]['bufferView']]
    data=np.frombuffer(b,dtype=np.uint8,count=v['byteLength'],offset=start+v.get('byteOffset',0))
    img=cv2.imdecode(data,cv2.IMREAD_COLOR)
    if max(img.shape[:2])>512:img=cv2.resize(img,(512,512),interpolation=cv2.INTER_AREA)
    vtx=np.concatenate([attr(a[k]) for k in ['POSITION','NORMAL','TEXCOORD_0']],axis=1)
    idx=attr(m['indices']).astype('u4')
    vtx=np.column_stack((vtx,-np.ones((len(vtx),3),'f4')))
    if len(prim)==2:
        p=prim[1];a=p['attributes']
        xyz=attr(a['POSITION'])
        addition=np.column_stack([xyz,attr(a['NORMAL']),np.zeros((len(xyz),2),'f4'),attr(a['COLOR_0'])])
        idx=np.concatenate([idx,attr(p['indices']).astype('u4')+len(vtx)])
        vtx=np.vstack([vtx,addition])
    return vtx,idx,img

mesh="""
uniform vec4 pose;
uniform float size;
in vec3 point;
mat3 spin() {
    float s=sin(pose.w), c=cos(pose.w);
    return mat3(c,0.,-s,0.,1.,0.,s,0.,c);
}
"""
shadow_v=common+mesh+"""
void main(){ gl_Position=vec4(2.*shadowCoord(pose.xyz+spin()*point*size)-1.,1.); }
"""
vehicle_v=common+mesh+"""
in vec2 uv;
in vec3 norm,shade;
out vec3 paint;
out vec2 tc;
out vec3 n,w;
void main(){
    mat3 R=spin();
    w=pose.xyz+R*point*size;
    n=R*norm;tc=uv;paint=shade;
    gl_Position=project(w);
}
"""
vehicle_f=common+"""
in vec2 tc;
in vec3 n,w,paint;
uniform sampler2D diffuse;
uniform sampler2DShadow shadow;
uniform float label;
layout(location=0) out vec4 color;
layout(location=1) out float axis;
void main(){
    vec3 v=normalize(eye-w);
    vec3 N=normalize(n);
    if(dot(N,v)<0.)N=-N;
    vec3 a=paint.x<0.?texture(diffuse,tc).rgb:pow(max(paint,vec3(0.)),vec3(.454545));
    float lit=texture(shadow,shadowCoord(w+.06*N)-vec3(0.,0.,.00018));
    float direct=max(0.,dot(N,sun))*lit;
    float spec=pow(max(0.,dot(normalize(sun+v),N)),24.)*lit;
    float rim=pow(1.-max(0.,dot(N,v)),4.);
    vec3 body=a*(vec3(.68,.72,.75)+vec3(.49,.445,.385)*direct+.065*N.y)+.11*spec+.025*rim;
    float d=1./gl_FragCoord.w;
    color=vec4(mix(body,vec3(.73,.80,.87),smoothstep(110.,570.,d)*.9),label);
    axis=d;
}
"""
