/**
 * Local WebGL 2 preview of the geographic layers supplied with Slop New York.
 * Uses real building outlines and reported roof heights where available.
 * Wall finishes, glazing, rooftop structures and tree crowns are illustrative.
 * This is a static city model. It omits traffic and gameplay.
 */
import * as T from '/three/build/three.module.js';
import { REAL_BUILDINGS } from '/nyc/js/building-geodata.js';
import { REAL_TREES } from '/nyc/js/tree-geodata.js';
import { GEO } from '/nyc/js/nyc-geodata.js';

const scene = new T.Scene();
const camera = new T.PerspectiveCamera(45, innerWidth / innerHeight, 1, 6200);
const renderer = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFShadowMap;
document.body.appendChild(renderer.domElement);
const sky = new T.HemisphereLight(0xf3f8ff, 0x8e91a2, 1.28);
const sun = new T.DirectionalLight(0xffedca, 3.75);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, { left: -1140, right: 1140, top: 1140, bottom: -1140, near: 30, far: 5200 });
sun.shadow.normalBias = 0;
sun.shadow.bias = -0.00016;
scene.add(sky, sun, sun.target);
scene.background = new T.Color(0x9ebfd2);
scene.fog = new T.FogExp2(0xd0dfec, 0.00032);

let state = 57689;
function rnd() {
  state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
  return state / 4294967296;
}
const colors = [0xb8b7af,0xa8b1b5,0xe4ddce,0xae8e7b,0x8d6b5f,0xc8bdb2,0xbaa49b,0x617282,0x985f4b];
const pick = list => list[Math.floor(rnd() * list.length)];
const mesh = (geometry, material, casts = true) => {
  const m = new T.Mesh(geometry, material);
  m.castShadow = casts;
  m.receiveShadow = true;
  scene.add(m);
  return m;
};

// Batch facade triangles and use metre-scale UVs for procedural floor bands.
const positions = [], colorValues = [], windows = [];
function point(x,y,z,col,u,v) {
  positions.push(x,y,z);
  colorValues.push(col.r,col.g,col.b);
  windows.push(u,v);
}
function plane(points, h, color) {
  for (const face of T.ShapeUtils.triangulateShape(points, [])) {
    for (const index of face) {
      const v = points[index];
      point(v.x,h,v.y,color,0,-1);
    }
  }
}
function flatPolygon(coords,y,color) {
  const ring = [];
  for (let j=0; j<coords.length; j+=2) ring.push(new T.Vector2(coords[j],coords[j+1]));
  if (ring.length>2) plane(ring,y,new T.Color(color));
}
flatPolygon(GEO.manhattan, -0.18, 0x91908b);
for (const [ring] of GEO.blocks) {
  if (Math.abs(ring[0]) < 2400 && Math.abs(ring[1]) < 2800) flatPolygon(ring, 0, 0xbbbab3);
}
for (const park of GEO.parks) for (const ring of park.rings) flatPolygon(ring,0.15,0x647652);
flatPolygon(GEO.centralPark.outline,0.25,0x698354);

// The preview represents streets on one level. Clip that layer at the actual
// footprints, including holes. Leave the source geography and heights intact.
const clipping = window.polygonClipping;
const buildings = REAL_BUILDINGS.filter(b=>Math.abs(b.cz)<=3000 && Math.abs(b.cx)<=2300 && b.height>0);
const index = new Map();
const cell = v=>Math.floor(v/64);
function visit(bounds,fn) {
  for(let i=cell(bounds.minX);i<=cell(bounds.maxX);i++)
    for(let j=cell(bounds.minZ);j<=cell(bounds.maxZ);j++) fn(i+','+j);
}
const footprints = new Map();
for(const b of buildings) {
  footprints.set(b,b.polygons.map(p=>[p.outer,...p.holes].map(r=>r.map(v=>[v.x,v.z]))));
  visit(b,key=>{
    if (!index.has(key)) index.set(key,[]);
    index.get(key).push(b);
  });
}
function nearby(ring) {
  const xs=ring.map(q=>q[0]), zs=ring.map(q=>q[1]);
  const bounds={minX:Math.min(...xs),maxX:Math.max(...xs),minZ:Math.min(...zs),maxZ:Math.max(...zs)};
  const found=new Set();
  visit(bounds,key=>{
    for(const b of index.get(key) || []) {
      if(b.minX < bounds.maxX && b.maxX > bounds.minX && b.minZ < bounds.maxZ && b.maxZ > bounds.minZ)
        found.add(footprints.get(b));
    }
  });
  return [...found];
}
function rectangle([x,,z,w,,d],gap=.05) {
  const a=w/2+gap,b=d/2+gap;
  return [[x-a,z-b],[x+a,z-b],[x+a,z+b],[x-a,z+b]];
}
function outsideBuildings(entry) {
  const bounds=rectangle(entry);
  return !nearby(bounds).some(footprint=>clipping.intersection([bounds],footprint).length);
}
function street(x1,z1,x2,z2,w) {
  const d = Math.hypot(x2-x1,z2-z1);
  if (d < 1) return;
  const dx = (z2-z1)/d*w*0.5, dz = (x1-x2)/d*w*0.5;
  const strip=[[x1-dx,z1-dz],[x1+dx,z1+dz],[x2+dx,z2+dz],[x2-dx,z2-dz]];
  const nearbyShapes=nearby(strip);
  const exposed=nearbyShapes.length ? clipping.difference([strip],...nearbyShapes) : [[strip]];
  for (const polygon of exposed) {
    const [outer,...holes]=polygon.map(r=>r.map(([x,z])=>new T.Vector2(x,z)));
    const faces=T.ShapeUtils.triangulateShape(outer,holes);
    const vertices=outer.concat(...holes);
    const color=new T.Color(0x4e5156);
    for (const f of faces) for(const i of f) point(vertices[i].x,.045,vertices[i].y,color,0,-1);
  }
}
for (const {x,segs} of GEO.avenues) for (const {z0,z1,w} of segs) street(x,z0,x,z1,w);
for (const {z,segs} of GEO.streets) for (const [x0,x1,,w] of segs) street(x0,z,x1,z,w);
for (const road of GEO.roads) {
  const p=road[5];
  for (let j=2; j<p.length; j+=2) street(p[j-2],p[j-1],p[j],p[j+1],road[1]);
}
const roofUnits = [], hosts = [];
for (const b of buildings) {
  const h = b.height;
  const glass = h>95 && ((b.year>=1960 && rnd()>.17) || rnd()>.62);
  const wall = new T.Color(glass ? pick([0xbbcfda,0x9cbad1,0x657686,0xa4b3ba]) : pick(colors));
  const roof = new T.Color(pick([0xa9acb3,0x797b7a,0xcfccbd,0x93989e,0xadada9]));
  for (const poly of b.polygons) {
    const contour=poly.outer.map(v=>new T.Vector2(v.x,v.z));
    const holes=poly.holes.map(r=>r.map(v=>new T.Vector2(v.x,v.z)));
    const faces=T.ShapeUtils.triangulateShape(contour,holes);
    const points=contour.concat(...holes);
    for (const f of faces) for (const i of f) point(points[i].x,h,points[i].y,roof,0,-1);
    for (const ring of [contour,...holes]) {
      for(let i=0;i<ring.length;i++){
        const a=ring[i], b=ring[(i+1)%ring.length], width=a.distanceTo(b);
        if(width<0.1) continue;
        const count=Math.max(1,Math.round(width/(glass?2.0:2.9)));
        const floors=Math.max(1,Math.round(h/3.55));
        const u0=glass?1000:0, u1=u0+count;
        point(a.x,h,a.y,wall,u0,floors);point(a.x,0,a.y,wall,u0,0);point(b.x,h,b.y,wall,u1,floors);
        point(b.x,h,b.y,wall,u1,floors);point(a.x,0,a.y,wall,u0,0);point(b.x,0,b.y,wall,u1,0);
      }
    }
  }
  const xspan=b.maxX-b.minX,zspan=b.maxZ-b.minZ;
  if(xspan>12 && zspan>12 && h>13 && Math.abs(b.cz)<1600) {
    const size=Math.min(xspan,zspan,30);
    roofUnits.push([b.cx,h,b.cz,size*(0.24+rnd()*.29),2+rnd()*3,size*(0.2+rnd()*.23)]);
    const n=Math.floor(size/6);
    for(let k=0;k<n;k++) {
      roofUnits.push([b.cx+(k-(n-1)*.5)*2.5,h,b.cz-size*.28,2,1+2*rnd(),1.9]);
    }
    if(rnd()>.72)roofUnits.push([b.cx+size*.23,h,b.cz+size*.18,.45,5+6*rnd(),.45]);
    while(hosts.length<roofUnits.length) hosts.push(b);
  }
}
const geometry=new T.BufferGeometry();
geometry.setAttribute('position', new T.Float32BufferAttribute(positions,3));
geometry.setAttribute('uv',new T.Float32BufferAttribute(windows,2));
geometry.setAttribute('color',new T.Float32BufferAttribute(colorValues,3));
geometry.computeVertexNormals();
const facade = new T.MeshLambertMaterial({ side:T.DoubleSide, vertexColors:true });
facade.shadowSide=T.DoubleSide;
facade.onBeforeCompile=shader=>{
  shader.vertexShader='varying vec2 band;\n'+shader.vertexShader.replace('#include <uv_vertex>','#include <uv_vertex>\n band=uv;');
  shader.fragmentShader='varying vec2 band;\n'+shader.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n'+[
    'if (band.y>=0.0){',
    '  float glass=step(999.0,band.x);',
    '  vec2 inner=min(fract(band),1.-fract(band));',
    '  vec2 aa=min(fwidth(band)*0.6,vec2(0.34));',
    '  vec2 line=mix(vec2(0.185,0.135),vec2(0.045,0.072),glass);',
    '  vec2 panes=smoothstep(line-aa,line+aa,inner);',
    '  float r=fract(sin(dot(floor(band),vec2(11.12,61.23)))*4123.7);',
    '  vec3 tint=mix(vec3(.045,.083,.127),vec3(.135,.24,.36),glass)*(0.78+r*0.43);',
    '  diffuseColor.rgb=mix(diffuseColor.rgb,tint,panes.x*panes.y*.94);',
    '  diffuseColor.rgb*=mix(0.54,1.0,smoothstep(0.,8.,band.y));',
    '}'
  ].join('\n'));
};
mesh(geometry,facade);
function instances(shape, entries, palette, keep=()=>true) {
  // Assign colors before filtering so rejected details do not change the
  // placement or color of unrelated objects in the seeded scene.
  const colors=entries.map(()=>new T.Color(pick(palette)));
  const selected=entries.map((entry,i)=>i).filter(i=>keep(entries[i],i));
  const m=new T.InstancedMesh(shape, new T.MeshLambertMaterial(), selected.length);
  const dummy=new T.Object3D();
  selected.forEach((j,i)=>{
    const [x,y,z,sx,sy,sz]=entries[j];
    dummy.position.set(x,y+sy/2,z);
    dummy.scale.set(sx,sy,sz);
    dummy.updateMatrix();
    m.setMatrixAt(i,dummy.matrix);
    m.setColorAt(i,colors[j]);
  });
  m.castShadow=m.receiveShadow=true;
  scene.add(m);
}
instances(new T.BoxGeometry(),roofUnits,[0xc7c8c8,0x93999e,0xc6bcaa,0x777a7d],
  (entry,i)=>clipping.difference([rectangle(entry)],footprints.get(hosts[i])).length===0);
const cars=[];
for (const {z,segs} of GEO.streets) {
  if(Math.abs(z)>1600) continue;
  for(const [x0,x1,,w] of segs) {
    for(let x=x0+12;x<x1-14;x+=8+rnd()*16) {
      if(Math.abs(x)>1600) continue;
      cars.push([x,.18,z+(rnd()>.5?1:-1)*w*.29,4.3,1.63,1.97]);
    }
  }
}
for (const {x,segs} of GEO.avenues) {
  if(Math.abs(x)>1600) continue;
  for(const {z0,z1,w} of segs) {
    for(let z=z0+12;z<z1-14;z+=8+rnd()*12) {
      if(Math.abs(z)>1600) continue;
      cars.push([x+(rnd()>.5?1:-1)*w*.29,.18,z,1.97,1.68,4.55]);
    }
  }
}
instances(new T.BoxGeometry(),cars,[0xf3ab1f,0xcccaca,0xa21d24,0x651812,0xffffff,0x172634,0x21242a,0x565459,0xd7d9dc],outsideBuildings);
const crowns=[];
for(let i=0;i<REAL_TREES.length;i+=2) {
  const x=REAL_TREES[i],z=REAL_TREES[i+1];
  if(Math.abs(x)>1880||Math.abs(z)>1900) continue;
  const sz=4+rnd()*4;
  crowns.push([x,2,z,sz,sz*1.2,sz]);
}
instances(new T.IcosahedronGeometry(.5,1),crowns,[0x426332,0x67804d,0x5d7c3d,0x7e9147]);
instances(new T.CylinderGeometry(.35,.5,1,6),crowns.map(([x,,z])=>[x,-.2,z,.42,3.5,.42]),[0x655449]);
const water=mesh(new T.PlaneGeometry(20000,20000),new T.MeshLambertMaterial({color:0x487691}),false);
water.rotation.x=-Math.PI/2;
water.position.y=-1;
function draw(p, gridNorthDeg = GEO.frame?.bearingDeg) {
  if (GEO.frame?.units !== 'm' || !Number.isFinite(gridNorthDeg) ||
      GEO.frame.bearingDeg !== gridNorthDeg || !REAL_BUILDINGS.length || !REAL_TREES.length) {
    throw new Error('The NYC grid or geographic layers differ from the expected scene.');
  }
  const golden=p.time==='golden';
  camera.position.set(...p.from);
  camera.fov=p.fov;camera.aspect=innerWidth/innerHeight;
  camera.lookAt(...p.at);
  camera.updateProjectionMatrix();
  sun.target.position.set(p.at[0],0,p.at[2]);
  sun.position.copy(sun.target.position).add(new T.Vector3(p.from[0]<0?-1480:1480,golden?890:1710,p.from[2]<0?-700:700));
  sun.color.set(golden?0xffc17f:0xffefdf);
  scene.fog.color.set(golden?0xffddc2:0xd5e1ed);
  renderer.render(scene,camera);
  return {from:camera.position.toArray(),at:p.at,fov:camera.fov,aspect:camera.aspect,time:p.time,
    quaternionXYZW:camera.quaternion.toArray()};
}
window.drawCity=draw;

