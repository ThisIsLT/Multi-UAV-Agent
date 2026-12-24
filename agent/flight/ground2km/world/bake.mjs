// Freeze each rig on a periodic pose lattice. Surface textures stay at source resolution.
import {readFileSync as read,writeFileSync as write,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join,resolve} from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
const here=fileURLToPath(new URL('.',import.meta.url));
const refs=resolve(process.env.FLEET_SHARED||join(here,'assets'));
const output=resolve(process.env.FLEET_MESH||join(here,'cache'),'walkers');
const three=join(resolve(process.env.FLEET_TOKYO||'data/tokyo'),'node_modules/three');
const T=await import(pathToFileURL(join(three,'build/three.module.js')).href);
const {GLTFLoader}=await import(pathToFileURL(join(three,'examples/jsm/loaders/GLTFLoader.js')).href);
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
const lib=JSON.parse(read(join(refs,'manifest.assets.json'))).assets;
const frames=20;
mkdirSync(output,{recursive:true});
const report=[];
for (const id of ['maya','harper','sam','jordan']) {
  const key='pedestrian-'+id;
  const entry=lib.find(m=>m.id===key);
  const bytes=read(join(refs,'processed',key+'.glb'));
  const sha256=createHash('sha256').update(bytes).digest('hex');
  if(sha256!==entry.sha256||entry.license!=='CC0-1.0')throw Error(key+' provenance');
  const root=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
  const {scene,animations,parser}=root;
  const clip=T.AnimationClip.findByName(animations,entry.walkClip);
  const mixer=new T.AnimationMixer(scene);
  const action=mixer.clipAction(clip);
  action.play();
  const parts=[];
  scene.traverseVisible(obj=>{if(obj.isMesh)parts.push(obj)});
  const vec=new T.Vector3(),textures=[];
  const vbo=[],infos=[];
  let start=0,indices=[];
  for(const obj of parts){
    let material=obj.material, name=material.name;
    let paint=material.color.toArray(), tex=null;
    if(/original top|full-length top/.test(name))paint=[-4,-4,-4];
    else if(name.includes('tailored business fabric'))paint=[-3,-3,-3];
    else if(material.map){
      const image=parser.json.textures[parser.associations.get(material.map).textures].source;
      tex=textures.indexOf(image);
      if(tex===-1){tex=textures.length;textures.push(image)}
      paint=[-2,-2,-2];
    }
    const buf=obj.geometry, len=buf.getAttribute('position').count;
    const idx=buf.index ? Array.from(buf.index.array) : Array.from({length:len},(_,i)=>i);
    for (const i of idx)indices.push(i+start);
    infos.push({obj,start,len,paint,tex});
    start+=len;
  }
  if(!infos.some(({paint})=>[-3,-4].includes(paint[0])))throw Error('No top '+key);
  const bodyIndices=indices.length;
  for(const [a,b,h,y] of [[.225,.225,.014,-.068],[.096,.122,.107,-.020]]) {
    const g=new T.CylinderGeometry(a/1.74,b/1.74,h/1.74,32);
    g.translate(0,y/1.74,0);
    const len=g.attributes.position.count;
    infos.push({obj:new T.Mesh(g),start,len,paint:[-5,-5,-5],hat:true});
    for(const i of g.index.array)indices.push(i+start);
    start+=len;
  }
  const columns=Math.ceil(Math.sqrt(textures.length));
  for(let j=0;j<frames;j++){
    mixer.setTime(j/frames*clip.duration);scene.updateMatrixWorld(true);
    const arr=new Float32Array(start*11);
    const bound=new T.Box3();
    for (const {obj,start,len,paint,tex,hat} of infos){
      const geom=obj.geometry;
      const positions=new T.BufferAttribute(new Float32Array(len*3),3);
      const g=new T.BufferGeometry();
      for(let i=0;i<len;i++){
        obj.getVertexPosition(i,vec).applyMatrix4(obj.matrixWorld);
        positions.setXYZ(i,vec.x,vec.y,vec.z);
        if(!hat)bound.expandByPoint(vec);
      }
      g.setAttribute('position',positions);
      if(geom.index)g.setIndex(geom.index);
      g.computeVertexNormals();
      for(let i=0;i<len;i++){
        const k=(i+start)*11;
        arr.set(positions.array.subarray(i*3,i*3+3),k);
        arr.set(g.attributes.normal.array.subarray(i*3,i*3+3),k+3);
        if(tex!==null && tex!==undefined) {
          const uv=geom.attributes.uv;
          arr[k+6]=(tex%columns+Math.min(.999,Math.max(.001,uv.getX(i))))/columns;
          arr[k+7]=(Math.floor(tex/columns)+Math.min(.999,Math.max(.001,uv.getY(i))))/columns;
        }
        arr.set(paint,k+8);
      }
    }
    vbo.push({arr,bound});
  }
  const H=Math.max(...vbo.map(x=>x.bound.max.y-x.bound.min.y));
  const max=new T.Vector3(0,0,0);
  let radius=0;
  for(const {arr,bound} of vbo) {
    const c=bound.getCenter(new T.Vector3());
    const crown=new T.Box3();
    for(let i=0;i<arr.length;i+=11){
      if(arr[i+8]===-5)continue;
      arr[i]=(arr[i]-c.x)/H;arr[i+1]=(arr[i+1]-bound.min.y)/H;arr[i+2]=(arr[i+2]-c.z)/H;
      if(arr[i+1]>(bound.max.y-bound.min.y)/H-.04)crown.expandByPoint(vec.fromArray(arr,i));
    }
    const p=crown.getCenter(new T.Vector3());
    for(let i=0;i<arr.length;i+=11){
      if(arr[i+8]===-5){
        arr[i]+=p.x;arr[i+1]+=(bound.max.y-bound.min.y)/H;arr[i+2]+=p.z;
      }
      max.max(vec.set(Math.abs(arr[i]),arr[i+1],Math.abs(arr[i+2])));
      radius=Math.max(radius,Math.hypot(arr[i],arr[i+2]));
    }
  }
  write(join(output,key+'.f32'),Buffer.concat(vbo.map(({arr})=>Buffer.from(arr.buffer))));
  write(join(output,key+'.u32'),new Uint8Array(new Uint32Array(indices).buffer));
  const source=entry.sourceUrl || entry.source;
  const meta={key,frames,vertices:start,bodyIndices,textures,columns,radius,extent:[2*max.x,max.y,2*max.z],sha256,source,clip:clip.name,duration:clip.duration,walkSpeed:entry.walkSpeed};
  report.push(meta);
  console.log(meta);
}
write(join(output,'baked.json'),JSON.stringify(report,null,2));
