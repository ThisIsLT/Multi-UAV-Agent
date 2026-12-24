/**
 * Prepare an in-memory display layer for Tokyo Station, tile format 7.
 * The original byte ranges for roads, props, signs and retained buildings
 * stay intact. Stored meshes and observation data are never rewritten.
 */
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { streetIndex, roadFraction } from '../agent/flight/flight16x48/streets.mjs';

// Read polygon rings and offsets only. The field layout follows the pinned
// Procedural Tokyo src/shared/tileformat.js (see the code notice in licenses/).
function inspect(buf, tile) {
  if (buf.readUInt32LE(0)!==0x31594b54 || buf.readUInt16LE(4)!==7 ||
      buf.readInt32LE(8)!==tile.x || buf.readInt32LE(12)!==tile.z)
    throw new Error('Tokyo tile does not match its manifest.');
  let offset=40;
  const short=()=>{ const n=buf.readUInt16LE(offset); offset+=2; return n; };
  function ring() {
    const n=buf.readUInt32LE(offset)*2;
    offset+=4;
    if (offset+4*n>buf.length) throw new Error('Incomplete Tokyo ring.');
    const points=new Float32Array(n);
    for(let i=0;i<n;i++,offset+=4) points[i]=buf.readFloatLE(offset);
    return points;
  }
  const polygons=()=>Array.from({length:short()},()=>Array.from({length:short()},ring));
  const buildings=[],areas=[];
  for(let i=0;i<buf.readUInt32LE(16);i++) {
    const start=offset;
    offset+=20;
    const shape=polygons(), count=short();
    for(let j=0;j<count;j++) {
      const stride=(buf[offset++]&2)?16:12;
      const rings=buf[offset++];
      for(let k=0;k<rings;k++) {
        const count=short();
        offset+=count*stride;
      }
    }
    if(offset>buf.length) throw new Error('Incomplete Tokyo building.');
    buildings.push({polygons:shape,start,end:offset});
  }
  for(let i=0;i<buf.readUInt32LE(20);i++) {
    const kind=buf[offset];
    offset+=4;
    const shape=polygons();
    if(kind===1) areas.push({kind,polygons:shape});
  }
  return {buildings,areas};
}

export async function tokyoDisplay(directory,manifest) {
  const tiles=[];
  for(const tile of manifest.tiles) {
    if(!/^t_-?\d+_-?\d+\.bin$/.test(tile.file)) throw new Error('Invalid Tokyo tile name.');
    const file=path.join(directory,tile.file);
    const data=await readFile(file);
    tiles.push({...tile,...inspect(data,tile)});
  }
  const onRoad=streetIndex(tiles);
  const replacements=new Map();
  const omitted=[];
  for(const tile of tiles) {
    const spans=[];
    tile.buildings.forEach((building,index)=>{
      const fraction=roadFraction(building,onRoad);
      if(fraction<.18) return;
      spans.push(building);
      omitted.push({tile:[tile.x,tile.z],index,fraction});
    });
    if(!spans.length) continue;
    const data=await readFile(path.join(directory,tile.file));
    let offset=0;
    const parts=[];
    for(const {start,end} of spans) {
      parts.push(data.subarray(offset,start));
      offset=end;
    }
    parts.push(data.subarray(offset));
    const display=Buffer.concat(parts);
    display.writeUInt32LE(tile.buildings.length-spans.length,16);
    replacements.set(tile.file,display);
  }
  return {replacements,omitted};
}
