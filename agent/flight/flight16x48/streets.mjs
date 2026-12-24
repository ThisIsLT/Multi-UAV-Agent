// Optional, visual reconstruction only. Work in metres across tile boundaries.
// Index the actual carriageways (not paths, medians or paint). Keep holes.
function extent(ring) {
  let a=Infinity,b=Infinity,c=-Infinity,d=-Infinity;
  for(let i=0;i<ring.length;i+=2) {
    a=Math.min(a,ring[i]); b=Math.min(b,ring[i+1]);
    c=Math.max(c,ring[i]); d=Math.max(d,ring[i+1]);
  }
  return [a,b,c,d];
}
function covers(poly,x,z) {
  let hit=false;
  for(const r of poly) {
    for(let i=0,j=r.length-2;i<r.length;j=i,i+=2) {
      if((r[i+1]>z)!==(r[j+1]>z) &&
         x<r[i]+(z-r[i+1])*(r[j]-r[i])/(r[j+1]-r[i+1]))hit=!hit;
    }
  }
  return hit;
}
export function streetIndex(tiles,kind=1) {
  const cells=new Map(), cell=x=>Math.floor(x/16);
  for(const t of tiles)for(const area of t.areas)if(area.kind===kind)
    for(const poly of area.polygons) {
      const [a,b,c,d]=extent(poly[0]);
      for(let i=cell(a);i<=cell(c);i++)for(let j=cell(b);j<=cell(d);j++){
        const k=i+':'+j;
        if(!cells.has(k))cells.set(k,[]);
        cells.get(k).push({a,b,c,d,poly});
      }
    }
  return (x,z)=>cells.get(cell(x)+':'+cell(z))?.some(p=>
    x>=p.a && x<=p.c && z>=p.b && z<=p.d && covers(p.poly,x,z)) ?? false;
}
// Estimate the fraction of each footprint in live lanes on a sub-metre
// lattice. Reject substantial intersections, tolerate small survey offsets.
export function roadFraction(building,onRoad) {
  let total=0,inside=0;
  for(const poly of building.polygons) {
    const [a,b,c,d]=extent(poly[0]);
    const dx=Math.min(.5,(c-a)/8),dz=Math.min(.5,(d-b)/8);
    if(!(dx>0 && dz>0))continue;
    for(let x=a+dx/2;x<c;x+=dx)for(let z=b+dz/2;z<d;z+=dz) {
      if(!covers(poly,x,z))continue;
      total+=dx*dz;
      if(onRoad(x,z))inside+=dx*dz;
    }
  }
  return total?inside/total:0;
}
// In a single-surface mesh, a depressed underpass can pull the street,
// sidewalks and paint down into a trench. Recover the upper grade together,
// before triangulation. Avoid lowering off-road support or editing source data.
export function restoreGrade(g,onRoad,water) {
  const {w,h,x0,z0,step,data}=g;
  const weight=new Float32Array(w*h), a=data.slice();
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const px=x0+i*step,pz=z0+j*step;
    if(!onRoad(px,pz) || water(px,pz))continue;
    for(let y=Math.max(0,j-2);y<=Math.min(h-1,j+2);y++)
      for(let x=Math.max(0,i-2);x<=Math.min(w-1,i+2);x++){
        const k=y*w+x;
        weight[k]=Math.max(weight[k],Math.min(1,2.5-Math.hypot(i-x,j-y)));
      }
  }
  let adjusted=0;
  for(let k=0;k<a.length;k++)if(weight[k]){
    const i=k%w,j=Math.floor(k/w);
    const samples=[];
    for(let y=Math.max(0,j-5);y<=Math.min(h-1,j+5);y++)
      for(let x=Math.max(0,i-5);x<=Math.min(w-1,i+5);x++)
        if((i-x)**2+(j-y)**2<=26)samples.push(a[y*w+x]);
    samples.sort((x,y)=>x-y);
    const delta=samples[Math.floor(.71*samples.length)]-a[k];
    if(delta<.25 || delta>8)continue;
    data[k]+=weight[k]*delta*Math.min(1,(delta-.25)/.85);
    adjusted++;
  }
  // Blend adjacent grades along the street. Avoid rivers and retain
  // support under buildings at the edge of the corridor.
  const raised=data.slice();
  for(let k=0;k<a.length;k++)if(weight[k]){
    const i=k%w,j=Math.floor(k/w),px=x0+i*step,pz=z0+j*step;
    if(water(px,pz)){data[k]=a[k];continue}
    let sum=0,total=0;
    for(let y=Math.max(0,j-3);y<=Math.min(h-1,j+3);y++)
      for(let x=Math.max(0,i-3);x<=Math.min(w-1,i+3);x++) {
        const val=raised[y*w+x];
        if(Math.abs(val-raised[k])>2.8)continue;
        sum+=val;total++;
      }
    const delta=sum/total-raised[k];
    data[k]+=Math.max(onRoad(px,pz)?-.65:0,delta)*weight[k];
  }
  return adjusted;
}

// Tokyo Station, tile format 7. Local coordinates of the missing crossing.
// Interpolate the approach elevations, leaving the river layer underneath.
export function bridge(roads,drape,station) {
  const {position:p,color:c}=roads;
  for(let k=0;k<p.length;k+=3) {
    // Water uses a lift of 8 cm in this source, compared with 4 cm
    // for the road outline. Keep it 2 cm above terrain at crossings.
    if(c[k]<.02 && c[k+1]>.05 && c[k+1]<.07 && c[k+2]>.08) {
      p[k+1]-=.06;
      continue;
    }
    if(!station)continue;
    const dx=p[k]-1260.994,dz=p[k+2]-935.553;
    const s=.89619635*dx-.44365764*dz,w=Math.abs(.44365764*dx+.89619635*dz);
    const blend=Math.min(1,1+s/5,1+(81.055-s)/5,(8.2-w)/2.5);
    if(blend<=0)continue;
    const y=4.31-.12*Math.min(1,Math.max(0,s/81.055));
    p[k+1]+=Math.max(0,y-drape.height(p[k],p[k+2]))*blend;
  }
}
