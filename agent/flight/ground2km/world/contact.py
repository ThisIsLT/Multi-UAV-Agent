"""Soft contact shadows, evaluated on the visible surface only."""
from rt_suite.ground.airshaders import common

vertex = (
    common
    + """
uniform vec4 base;
uniform vec2 halfSize;
uniform vec2 pitch;
out vec2 p;
out float z;
void main(){
    vec2 q=vec2((gl_VertexID&1)==0?-1.:1.,(gl_VertexID&2)==0?-1.:1.);
    float c=cos(base.w),s=sin(base.w);
    vec2 r=halfSize*q*1.64;
    vec2 a=mat2(c,-s,s,c)*r;
    vec3 pt=base.xyz+vec3(a.x,dot(r,pitch),a.y);
    p=q*1.64;
    gl_Position=project(pt);
    z=range;
}
"""
)
fragment = """
uniform sampler2D axisDepth;
uniform vec2 halfSize;
in vec2 p;
in float z;
layout(location=0) out vec4 value;
void main(){
    float d=texelFetch(axisDepth,ivec2(gl_FragCoord.xy),0).r;
    float gate=1.-smoothstep(.065,.20,abs(d-z));
    vec2 q=abs(p);
    float factor;
    if(halfSize.y<1.0){
        factor=.34*exp(-dot(q,q)*1.45);
    }else{
        float radius=length(max(q-vec2(.5,.6),vec2(0.)));
        factor=.58*(1.-smoothstep(.06,.78,radius));
    }
    value=vec4(vec3(1.-factor*gate),1.);
}
"""
