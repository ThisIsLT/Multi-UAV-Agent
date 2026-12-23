// Use the Tokyo city's original PLATEAU mesh generator and UV charts.
import {readFileSync as read,writeFileSync as save,mkdirSync,existsSync,readdirSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const root=resolve(process.env.FLEET_DATA || 'data');
const scene=resolve(process.env.FLEET_TOKYO || join(root,'tokyo'));
const moduleUrl=name=>pathToFileURL(join(scene,'src',name)).href;
const {decodeTile}=await import(moduleUrl('shared/tileformat.js'));
const {makeSurface}=await import(moduleUrl('shared/decks.js'));
const {buildTile}=await import(moduleUrl('world/meshing.js'));
const dir=join(scene,'public/tiles/tokyo');
const out=resolve(process.env.FLEET_MESH || join(root,'AirTilesV1'));
if(existsSync(out)&&readdirSync(out).length)throw Error('Choose an empty FLEET_MESH directory');
mkdirSync(out,{recursive:true});
const meta=JSON.parse(read(join(dir,'manifest.json')));
function bin(file){const a=read(join(dir,file));return a.buffer.slice(a.byteOffset,a.byteOffset+a.byteLength)}
const grid={...meta.terrain,data:new Float32Array(bin(meta.terrain.file))};
const surface=makeSurface(grid,meta.decks);
const written=[];
for(const tl of meta.tiles){
  const {x,z,file,atlas,walls}=tl;
  if(x < -1 || x>6 || z<0 || z>6)continue;
  const tile=decodeTile(bin(file));
  const {terrain,roads,paint,buildings:b}=buildTile(tile,grid,meta.tileSize,surface);
  const n=terrain.index.length+[roads,paint,b,b.photo].reduce((n,o)=>n+o.position.length/3,0);
  // position xyz, normal xyz, linear colour rgb, uv, layer, room scale
  const target=new Float32Array(n*13);let offset=0;
  function add(o,layer){
    const count=o.index?o.index.length:o.position.length/3;
    for(let j=0;j<count;j++){
      const i=o.index?o.index[j]:j,k=3*i;
      target[offset++]=o.position[k];target[offset++]=o.position[k+1];target[offset++]=o.position[k+2];
      target[offset++]=o.normal[k];target[offset++]=o.normal[k+1];target[offset++]=o.normal[k+2];
      target[offset++]=o.color?.[k]??0.24;target[offset++]=o.color?.[k+1]??0.24;target[offset++]=o.color?.[k+2]??0.24;
      if(layer==2&&o.aPhoto[i*2]>=0&&walls){
        target[offset++]=o.aPhoto[2*i];target[offset++]=1-o.aPhoto[2*i+1];target[offset++]=4;target[offset++]=0;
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
  written.push({x,z,n,key,atlas,walls,buildings:tl.buildings});
}
save(join(out,'geometry.json'),JSON.stringify(written));
console.log('cached',written.length,'tiles',written.reduce((s,v)=>s+v.n,0)/3,'triangles');
