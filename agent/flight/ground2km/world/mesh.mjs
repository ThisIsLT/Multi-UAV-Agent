// Use the Tokyo city's original PLATEAU mesh generator and UV charts.
import {readFileSync as read,writeFileSync as save,mkdirSync,existsSync,readdirSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
const here=fileURLToPath(new URL('.',import.meta.url));
const flight=resolve(process.env.FLEET_FLIGHT || join(here,'../..'));
const root=resolve(process.env.FLEET_DATA || 'data');
const scene=resolve(process.env.FLEET_TOKYO || join(root,'tokyo'));
const moduleUrl=name=>pathToFileURL(join(scene,'src',name)).href;
const {decodeTile}=await import(moduleUrl('shared/tileformat.js'));
const {makeSurface}=await import(moduleUrl('shared/decks.js'));
const {buildTile}=await import(moduleUrl('world/meshing.js'));
const dir=join(scene,'public/tiles/tokyo');
const out=resolve(process.env.FLEET_MESH || join(here,'cache'));
if(existsSync(out)&&readdirSync(out).length)throw Error('Choose an empty FLEET_MESH directory');
mkdirSync(out,{recursive:true});
const meta=JSON.parse(read(join(dir,'manifest.json')));
function bin(file){const a=read(join(dir,file));return a.buffer.slice(a.byteOffset,a.byteOffset+a.byteLength)}
const grid={...meta.terrain,data:new Float32Array(bin(meta.terrain.file))};
const presentation=true;
const selection=meta.tiles.filter(t=>t.x>=-3 && t.x<=6 && t.z>=-4 && t.z<=5);
let prepare=null,restoreBridge=null;
if(presentation){
  const {streetIndex,roadFraction,restoreGrade,bridge}=await import(pathToFileURL(join(flight,'flight16x48/streets.mjs')).href);
  const survey=selection.map(t=>decodeTile(bin(t.file)));
  const index=streetIndex(survey);
  const {createDraper}=await import(moduleUrl('world/drape.js'));
  const station=meta.origin.lon===139.76712 && meta.origin.lat===35.68124;
  restoreBridge=(roads,paint)=>{
    const drape=createDraper(grid,surface,meta.tileSize);
    bridge(roads,drape,station);bridge(paint,drape,station);
  };
  const audit={gradeSamples:restoreGrade(grid,index,streetIndex(survey,7)),omitted:[],tested:0};
  prepare=tile=>{
    tile.buildings=tile.buildings.filter((b,i)=>{
      const fraction=roadFraction(b,index);
      audit.tested++;
      if(fraction<.18)return true;
      audit.omitted.push({tile:[tile.tx,tile.tz],index:i,fraction});
      return false;
    });
  };
  process.on('exit',code=>{
    if(code===0)save(join(out,'display.json'),JSON.stringify(audit,null,2));
  });
}
const surface=makeSurface(grid,meta.decks);
const written=[];
for(const tl of selection){
  const {x,z,file,atlas,walls}=tl;
  const tile=decodeTile(bin(file));
  prepare(tile);
  const outlines=[];
  for(const a of tile.areas) if([1,2,3,7].includes(a.kind))
    for(const poly of a.polygons) outlines.push([a.kind,poly.map(r=>Array.from(r))]);
  for(const b of tile.buildings)
    for(const poly of b.polygons) outlines.push([10,poly.map(r=>Array.from(r))]);
  save(join(out,x+'_'+z+'.json'),JSON.stringify(outlines));
  const {terrain,roads,paint,buildings:b}=buildTile(tile,grid,meta.tileSize,surface);
  if(restoreBridge)restoreBridge(roads,paint);
  const n=terrain.index.length+[roads,paint,b,b.photo].reduce((n,o)=>n+o.position.length/3,0);
  // position xyz, normal xyz, linear colour rgb, uv, layer, room scale
  const target=new Float32Array(n*13);let offset=0;
  function add(o,layer){
    let building=0;
    const count=o.index?o.index.length:o.position.length/3;
    for(let j=0;j<count;j++){
      const i=o.index?o.index[j]:j,k=3*i;
      if(presentation&&layer===2)while(building<b.ends.length && i>=b.ends[building])building++;
      target[offset++]=o.position[k];target[offset++]=o.position[k+1];target[offset++]=o.position[k+2];
      target[offset++]=o.normal[k];target[offset++]=o.normal[k+1];target[offset++]=o.normal[k+2];
      target[offset++]=o.color?.[k]??0.24;target[offset++]=o.color?.[k+1]??0.24;target[offset++]=o.color?.[k+2]??0.24;
      if(layer==2&&o.aPhoto[i*2]>=0&&walls){
        target[offset++]=o.aPhoto[2*i];target[offset++]=1-o.aPhoto[2*i+1];target[offset++]=4;
        // Layer 4 has unused room scale. Reserve it for a stable material
        // key over all faces of the same building in the display shader.
        const object=tile.buildings[building];
        target[offset++]=!presentation?0:object.height<6?-1:1+((building*373+x*47+z*61+4096)%997)/997;
      }else if(layer==3&&atlas){
        target[offset++]=o.uv[2*i];target[offset++]=1-o.uv[2*i+1];target[offset++]=3;target[offset++]=0;
      }else{
        target[offset++]=o.aFacade?.[4*i]??0;target[offset++]=o.aFacade?.[4*i+1]??0;
        target[offset++]=(layer==2&&o.aBldg[4*i+2]==0)?2:(layer>=2?5:layer);
        target[offset++]=o.aFacade?.[4*i+2]??0;
      }
    }
  }
  add(b,2);add(b.photo,3);add(paint,1);add(roads,1);add(terrain,0);
  if(offset!==n*13)throw Error('tile length mismatch');
  const key=x+'_'+z+'.bin';
  save(join(out,key),new Uint8Array(target.buffer));
  written.push({x,z,n,key,atlas,walls,buildings:prepare?tile.buildings.length:tl.buildings});
}
save(join(out,'geometry.json'),JSON.stringify(written));
console.log('cached',written.length,'tiles',written.reduce((s,v)=>s+v.n,0)/3,'triangles');
