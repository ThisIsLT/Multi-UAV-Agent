# Single-sample pinhole pass. Alpha is stored independently as an index for evaluation.
common="""
uniform vec3 eye,forward,right,up;
uniform float focal;
float range;
vec4 project(vec3 p) {
    vec3 q=p-eye;
    range=dot(forward,q);
    // Positive forward camera depth, .14-580 m.
    return vec4(focal*dot(right,q),focal*dot(up,q),1.000482875*range-.2800676,range);
}
vec3 sun=normalize(vec3(-.47,.84,-.39));
vec3 shadowCoord(vec3 p) {
    vec2 xz=p.xz-vec2(750,800)-sun.xz/sun.y*p.y;
    return vec3(xz/2050.+.5,.84-p.y/380.);
}
"""
terrain=common+"""
in vec3 point,norm,albedo;
in vec2 uv;
in float kind,scale;
out vec3 vP,vN,vC;
out vec2 vUV;
flat out float vK,vS;
void main(){
    gl_Position=project(point);
    vP=point;vN=norm;vC=albedo;vUV=uv;vK=kind;vS=scale;
}
"""
shade=common+"""
in vec3 point;
void main(){
    gl_Position=vec4(2.*shadowCoord(point)-1.,1.);
}
"""
city=common+"""
uniform sampler2D ortho,wall,roof;
uniform sampler2DShadow shadow;
uniform vec4 orthoMap;
in vec3 vP,vN,vC;
in vec2 vUV;
flat in float vK,vS;
layout(location=0) out vec4 color;
layout(location=1) out float axis;
float hash(vec2 q){
    vec3 p=fract(vec3(q.xyx)*.1031);
    p+=dot(p,p.yzx+33.33);
    return fract((p.x+p.y)*p.z);
}
void main(){
    vec3 n=normalize(vN);
    vec3 a=pow(max(vC,vec3(.0001)),vec3(.454545));
    int k=int(vK+.1);
    vec2 coord=(vP.xz-orthoMap.xy)*orthoMap.zw;
    if(k==0){
        a=texture(ortho,coord).rgb;
    }else if(k==1){
        float weave=hash(floor(vP.xz*7.))*.055-.027;
        a=mix(a,texture(ortho,coord).rgb,.14)+weave;
    }else if(k==2 && vS>.2){
        vec2 grid=vec2(vUV.x,vUV.y/vS);
        vec2 frame=abs(fract(grid)-.5);
        vec2 aa=max(fwidth(grid),vec2(.005));
        vec2 mask=1.-smoothstep(vec2(.345,.28)-aa,vec2(.345,.28)+aa,frame);
        float room=hash(floor(grid+.0001));
        vec3 glass=vec3(.20,.26,.31)*(.74+.36*room);
        glass+=vec3(.22,.26,.30)*smoothstep(0.,90.,vP.y);
        a=mix(a,glass,mask.x*mask.y);
    }else if(k==3){a=texture(roof,vUV).rgb;}
    else if(k==4){a=texture(wall,vUV).rgb;}
    vec3 map=shadowCoord(vP+n*.18);
    float vis=texture(shadow,map-vec3(0.,0.,.00032));
    float ao=smoothstep(-2.,25.,vP.y);
    float sunlit=max(0.,dot(n,sun))*vis;
    vec3 light=vec3(.685,.735,.78)+vec3(.10,.08,.07)*ao+vec3(.465,.42,.36)*sunlit;
    vec3 lit=light*a;
    float depth=1./gl_FragCoord.w;
    float fade=smoothstep(110.,570.,depth)*.92;
    color=vec4(mix(lit,vec3(.73,.80,.87),fade),0.);
    axis=depth;
}
"""
sky_v="""
out vec2 clip;
void main(){
    clip=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
    gl_Position=vec4(clip,.999999,1.);
}
"""
sky_f=common+"""
in vec2 clip;
layout(location=0) out vec4 color;
layout(location=1) out float axis;
void main(){
    vec3 ray=normalize(forward*focal+right*clip.x+up*clip.y);
    vec3 a=mix(vec3(.765,.822,.89),vec3(.26,.55,.83),pow(max(0.,ray.y),.63));
    float c=clamp(dot(ray,sun),0.,1.);
    a+=.17*pow(c,14.)+.60*pow(c,320.);
    color=vec4(a,0.);axis=0.;
}
"""
body=common+"""
uniform vec4 loc[64],vel[64],gaze[128];
uniform int own;
uniform int visible[64];
uniform float time;
in vec3 point,norm,albedo;
in float part;
out vec3 n,c,w;
flat out float label;
mat3 frame(vec3 aim,vec3 r){
    vec3 u=normalize(cross(r,aim));
    return mat3(cross(aim,u),u,-aim);
}
void main(){
    int i=visible[gl_InstanceID];
    if(i==own){
       gl_Position=vec4(2.,2.,2.,1.);
       return;
    }
    vec3 p=point;
    vec4 s=loc[i];
    vec3 dir=vec3(sin(s.w),0.,-cos(s.w));
    vec3 x=vec3(-dir.z,0.,dir.x);
    vec3 y=normalize(vec3(0.,1.,0.)+vel[i].xyz*vec3(.032,0.,.032));
    vec3 tiltedRight=normalize(cross(dir,y));
    mat3 m=mat3(tiltedRight,y,cross(tiltedRight,y));
    int k=int(part+.1);
    n=norm;
    if(k>0 && k<=4){
        vec2 origin=vec2(k==1||k==3?-.157:.157,k<3?-.157:.157);
        float a=(time*(471.2389+i*1.217)+(float(k)*1.25+i*.633))*(k==1||k==4?-1.:1.);
        mat2 rot=mat2(cos(a),sin(a),-sin(a),cos(a));
        p.xz=rot*(p.xz-origin)+origin;n.xz=rot*n.xz;
    }
    if(k==5||k==6){
        vec3 pivot=k==5?vec3(0.,-.023,-.122):vec3(0.,-.075,.01);
        mat3 g=frame(gaze[i*2+k-5].xyz,x);
        w=s.xyz+mat3(x,vec3(0.,1.,0.),-dir)*pivot+g*(p-pivot);
        n=g*n;
    }else{
        w=s.xyz+m*p;
        n=m*n;
    }
    gl_Position=project(w);
    c=albedo.r<0.?(i<16?vec3(255.,76.,20.):vec3(8.,214.,255.))/255.:albedo;
    label=float(i+1)/255.;
}
"""
coating=common+"""
in vec3 n,c,w;
flat in float label;
uniform sampler2DShadow shadow;
layout(location=0) out vec4 color;
layout(location=1) out float axis;
void main(){
    vec3 v=normalize(eye-w);
    vec3 N=normalize(n);
    if(dot(v,N)<0.)N=-N;
    float vis=texture(shadow,shadowCoord(w)-vec3(0.,0.,.0003));
    float diff=max(0.,dot(N,sun))*vis;
    float rim=pow(1.-abs(dot(N,v)),3.);
    float spec=pow(max(dot(N,normalize(v+sun)),0.),32.)*vis;
    vec3 lit=c*(.745+.29*diff+.035*N.y)+.12*spec+.044*rim;
    float depth=1./gl_FragCoord.w;
    color=vec4(mix(lit,vec3(.73,.80,.87),.90*smoothstep(110.,570.,depth)),label);
    axis=depth;
}
"""
def gl(s):
    return '#version 330\n'+s
