float boxmask(vec2 x,vec2 b){
 vec2 fw=max(fwidth(x),vec2(.002));
 vec2 g=smoothstep(b-fw,b+fw,abs(x));
 return (1.-g.x)*(1.-g.y);
}
float lineS(float p, float b, float fw){return 1.-smoothstep(b-fw,b+fw,abs(fract(p)-.5));}
vec3 block(vec3 n,vec3 src){
 vec3 d=normalize(vP-eye);
 float u=dot(vP.xz,normalize(vec2(n.z,-n.x)));
 float seed=vS>=1. && vK>3.5 && vK<4.5 ? fract(vS) : hash(floor(vC.xy*120.+vC.yz*40.)+.05);
 float phase=hash(vec2(11.,floor(seed*872.)));
 if(vS<0.){
  vec2 panel=vec2(u*.60,vP.y*.71);
  vec3 metal=mix(vec3(.53,.55,.55),vec3(.76,.74,.70),phase);
  return metal*(.84+.16*boxmask(fract(panel)-.5,vec2(.494)));
 }
 vec2 st=vec2(u/(1.45+.62*seed),(vP.y-.68)/(3.40+.4*step(.65,seed)));
 float id=hash(floor(st)+phase*70.);
 float floorId=hash(vec2(floor(st.y),floor(st.x/10.)));
 vec2 q=fract(st)-.5;
 vec2 fw=clamp(fwidth(st),vec2(.002),vec2(.3));
 vec3 stone=mix(vec3(.66,.65,.61),vec3(.86,.84,.79),phase);
 stone=mix(stone,vec3(.39,.435,.461),step(.73,phase));
 vec3 a=mix(src,stone,.82)*(.99+.05*floorId);
 float curtain=step(.70,seed);
 if(seed<.32)stone=mix(vec3(.51,.43,.38),vec3(.77,.72,.64),phase);
 a=mix(a,stone,.73);
 vec2 edge=mix(vec2(.294+.081*phase,.267+.05*seed),vec2(.478,.42),curtain);
 float inside=boxmask(q,edge);
 if(seed<.42 && mod(floor(st.x),6.)<1.)inside=0.;
 float frame=boxmask(q,edge+vec2(.026,.018));
 if(seed<.42 && mod(floor(st.x),6.)<1.)frame=0.;
 vec3 r=reflect(d,n);
 float sky=clamp(.61+.45*r.y+.003*vP.y,0.,1.);
 float structure=hash(vec2(floor((r.x+r.z)*13.+u/24.),.2));
 float refv=step(r.y-.002*vP.y,-.35+.46*structure);
 vec3 glass=mix(vec3(.195,.285,.347),vec3(.39,.525,.612),phase)*(.3+sky*.7);
 glass+=vec3(.20,.222,.235)*clamp(r.y+.16,0.,1.);
 glass*=1.-.38*refv;
 glass+=vec3(.065,.081,.086)*sin(3.14*floorId);
 glass+=vec3(.13,.14,.145)*smoothstep(.15,1.,1.-abs(dot(n,d)));
 glass*=.73+.44*id;
 glass+=vec3(.083,.075,.06)*smoothstep(.3-id*.53,.315-id*.53,q.y)*step(.5,id);
 glass=mix(glass,vec3(.93,.765,.55),step(.96,id)*.7);
 glass=mix(glass,stone*.75,lineS(st.x,.014,fw.x)*step(.18,phase));
 glass=mix(glass,vec3(.82,.81,.78),lineS(st.y-.14,.009,fw.y)*step(.5,id)*.29);
 a*=.86+.14*lineS(st.y,.46,fw.y);
 a=mix(a,vec3(.175,.205,.218),frame);
 a=mix(a,glass,inside);
 a*=1.-.36*smoothstep(.20,.50,q.y);
 a+=.12*lineS(st.y+.418,.021,fw.y);
 a+=.07*lineS(st.x+.435,.022,fw.x)*step(.35,phase);
 a*=1.-.11*lineS(st.x/4.,.017,fw.x/4.);
 return mix(a,mix(stone,vec3(.33,.41,.47),.34+.36*curtain),smoothstep(.23,.53,max(fwidth(st.x),fwidth(st.y))));
}
vec3 topPanel(vec3 src){
 vec2 g=vP.xz*.56;
 vec2 q=fract(g)-.5;
 float matte=.56+.22*hash(floor(vC.xz*90.));
 vec3 a=mix(src,vec3(matte,matte*.99,matte*.96),.84);
 a*=.98+.04*hash(floor(g));
 a*=.89+.11*boxmask(q,vec2(.484));
 vec2 vent=g*.36;
 vec2 x=fract(vent)-.5;
 float pick=step(.81,hash(floor(vent)));
 if(pick>.5){
  a*=1.-.43*boxmask(x-vec2(.06,.04),vec2(.33,.23));
  a=mix(a,vec3(.83,.827,.795),boxmask(x,vec2(.30,.20)));
  a=mix(a,vec3(.47,.53,.52),boxmask(x,vec2(.25,.15)));
  a=mix(a,vec3(.26,.29,.32),boxmask(x,vec2(.24,.14))*(.5+.4*cos(x.y*130.)));
 }
 return a;
}
void main(){
 vec3 n=normalize(vN);
 vec3 orig=pow(max(vC,vec3(.00001)),vec3(.454545));
 int k=int(vK+.1);
 vec2 coord=(vP.xz-orthoMap.xy)*orthoMap.zw;
 vec3 a=orig;
 if(k==0){
  vec3 tx=texture(ortho,coord).rgb;
  a=mix(tx,vec3(.555,.56,.55),.81); a*=.88+.12*boxmask(fract(vP.xz*.61)-.5,vec2(.488));
  a*=.96+.04*hash(floor(vP.xz*4.));
 }else if(k==1){
  float grit=hash(floor(vP.xz*9.))*.065-.032;
  a=mix(a,texture(ortho,coord).rgb,.035)+grit*.46;
 }else{
  if(k==3)a=texture(roof,vUV).rgb;
  if(k==4)a=texture(wall,vUV).rgb;
  if(k==2)a*=.998+.002*clamp(vS,0.,1.);
  if(abs(n.y)<.34 && (k==4 || k==2))a=block(n,a);
  else if(n.y>.4) a=topPanel(a);
 }
 vec3 map=shadowCoord(vP+n*.16);
 float vis=0.;
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
 vis+=texture(shadow,map+vec3(vec2(i,j)*.00016,-.00038))/9.;
 float ao=smoothstep(-3.,28.,vP.y);
 float sunlit=max(0.,dot(n,sun))*vis;
 vec3 lit=a*(vec3(.615,.692,.77)+vec3(.14,.12,.105)*ao+vec3(.58,.492,.38)*sunlit);
 lit+=vec3(.055,.038,.019)*vis*clamp(n.y+.3,0.,1.);
 float depth=1./gl_FragCoord.w;
 float fade=clamp(1.-exp(-.00117*depth),0.,.82)+smoothstep(245.,565.,depth)*.55;
 lit=mix(lit,vec3(.795,.843,.89),min(fade,1.));
 color=vec4(lit,0.);axis=depth;
}
