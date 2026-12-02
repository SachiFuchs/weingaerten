// Room coverings (Beläge) and slab cutout helpers in /haus3d.
// window.Room3d.build(THREE, group, pick, H, prism, shown, opt) adds meshes; minus(rects, holes) cuts axis-parallel
// rects [x, y, w, h] out of rects (floors, coverings); slabHoles prepares ceiling cutouts for ExtrudeGeometry.
window.Room3d=(function(){
 const cm=t=>(t*100).toFixed(1).replace('.0','').replace('.',',')+' cm';
 const m2=a=>a.toFixed(2).replace('.',',')+' m²';
 // rect minus rect = up to four rects (left, right, top, bottom strips)
 function cut(r,h){const [x,y,w,hh]=r,x1=x+w,y1=y+hh;const hx0=Math.max(x,h[0]),hy0=Math.max(y,h[1]),hx1=Math.min(x1,h[0]+h[2]),hy1=Math.min(y1,h[1]+h[3]);
  if(hx1-hx0<1e-6||hy1-hy0<1e-6)return [r];const out=[];
  if(hx0-x>1e-6)out.push([x,y,hx0-x,hh]);if(x1-hx1>1e-6)out.push([hx1,y,x1-hx1,hh]);
  if(hy0-y>1e-6)out.push([hx0,y,hx1-hx0,hy0-y]);if(y1-hy1>1e-6)out.push([hx0,hy1,hx1-hx0,y1-hy1]);return out}
 function minus(rects,holes){let rs=rects.map(r=>r.slice());(holes||[]).forEach(h=>{rs=rs.flatMap(r=>cut(r,h))});return rs}
 const quad=([x,y,w,h])=>[[x,y],[x+w,y],[x+w,y+h],[x,y+h]];
 const polyRect=pl=>{const xs=pl.map(p=>p[0]),ys=pl.map(p=>p[1]);return [Math.min(...xs),Math.min(...ys),Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys)]};
 // slab cutout rects opening the floor of a storey (foundation cutouts on ground, ceiling cutouts of storey below)
 function cutoutRects(H,ref){const st=(H.storeys||[]).find(s=>s.ref===ref);if(!st)return [];
  const out=[],f=H.foundation;
  if(f&&Math.abs((st.elevation||0)-(f.top||0))<1e-6)(f.cutouts||[]).forEach(pl=>out.push(polyRect(pl)));
  (H.storeys||[]).forEach(o=>{if((o.elevation||0)<(st.elevation||0)-1e-3&&Math.abs(((o.elevation||0)+(o.height||0))-(st.elevation||0))<=0.5)
   (o.ceilings||[]).forEach(c=>(c.cutouts||[]).forEach(pl=>out.push(polyRect(pl))))});
  return out}
 function inside(p,poly){let c=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const a=poly[i],b=poly[j];if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])c=!c}return c}
 // ceiling holes: cutouts shrunk by 2 mm so they stay strictly inside the ceiling outline for ExtrudeGeometry
 function slabHoles(cutouts,poly){return (cutouts||[]).map(pl=>polyRect(pl)).map(([x,y,w,h])=>quad([x+0.002,y+0.002,w-0.004,h-0.004]))
  .filter(q=>q.every(p=>inside(p,poly)))}
 function mat(T,color,op,roughness,tex){const r=roughness!=null?roughness:0.8;
  return tex?new T.MeshStandardMaterial({color:'#ffffff',map:tex,roughness:r,transparent:op<1,opacity:op})
   :new T.MeshStandardMaterial({color,roughness:r,transparent:op<1,opacity:op})}
 function floorCovering(T,group,pick,prism,s,room,c,opt,op){const zones=room.coverings.filter(x=>x.surface==='floor'&&x.scope==='zone').flatMap(x=>x.rects);
  const rects=minus(c.scope==='room'?minus(room.rects,zones):c.rects,cutoutRects(H0,s.ref));
  c.layers.forEach((l,i)=>{const tex=opt.texOf?opt.texOf(l.material):null,ro=opt.rough?opt.rough(l.material):0.8;
   rects.forEach(r=>{const m=new T.Mesh(prism(quad(r),c.z0+l.offset,l.thickness),mat(T,l.color||opt.col(l.material),op,ro,tex));
    m.receiveShadow=true;m.userData={kind:'cov_floor',s,room,c,l,i};group.add(m);pick.push(m)})})}
 function wallCovering(T,group,pick,prism,s,room,c,opt,op){c.segments.forEach(g=>{const wall=s.walls.find(w=>w.id===g.wall);if(!wall)return;
  const [a,b]=g.line,L=Math.hypot(b[0]-a[0],b[1]-a[1]);if(L<1e-6)return;const d=[(b[0]-a[0])/L,(b[1]-a[1])/L];
  // the covering lies on the room side of the face line
  const mid=[(a[0]+b[0])/2,(a[1]+b[1])/2];let n=[-d[1],d[0]];if(!inside([mid[0]+n[0]*0.05,mid[1]+n[1]*0.05],room.polygon))n=[d[1],-d[0]];
  const holes=(wall.openings||[]).filter(o=>g.openings.includes(o.id)).map(o=>[o.rough.u0,o.rough.zb,o.rough.u1-o.rough.u0,o.rough.zt-o.rough.zb]);
  const pieces=minus([[g.u0,g.z0,g.u1-g.u0,g.z1-g.z0]],holes);const P=u=>[a[0]+d[0]*(u-g.u0),a[1]+d[1]*(u-g.u0)];
  c.layers.forEach((l,i)=>{const tex=opt.texOf?opt.texOf(l.material):null,ro=opt.rough?opt.rough(l.material):0.8;
   const addBand=(q0,q1,nx,ny,zb,h)=>{const t0=l.offset,t1=l.offset+l.thickness;
    const fp=[[q0[0]+nx*t0,q0[1]+ny*t0],[q1[0]+nx*t0,q1[1]+ny*t0],[q1[0]+nx*t1,q1[1]+ny*t1],[q0[0]+nx*t1,q0[1]+ny*t1]];
    const m=new T.Mesh(prism(fp,zb,h),mat(T,l.color||opt.col(l.material),op,ro,tex));m.castShadow=op===1;m.receiveShadow=true;
    m.userData={kind:'cov_wall',s,room,c,l,i,w:wall};group.add(m);pick.push(m)};
   pieces.forEach(([u,z,w,h])=>addBand(P(u),P(u+w),n[0],n[1],s.elevation+z,h));
   (wall.end_caps||[]).forEach(ec=>{const ue=ec.end==='start'?0:wall.length;if(ue<g.u0-1e-3||ue>g.u1+1e-3)return;
    const ang=wall.direction*Math.PI/180,sg=ec.end==='start'?-1:1,ox=Math.cos(ang)*sg,oy=Math.sin(ang)*sg;
    ec.quads.forEach(q=>{const zb=Math.max(s.elevation+g.z0,q[0][2]),zt=Math.min(s.elevation+g.z1,q[2][2]);if(zt-zb>1e-6)addBand(q[0],q[1],ox,oy,zb,zt-zb)})})})})}
 let H0=null;
 function build(T,group,pick,H,prism,shown,opt){H0=H;const op=opt.transparent?0.3:1;
  if(opt.coverings)(H.storeys||[]).filter(s=>shown(s.id)).forEach(s=>s.rooms.forEach(room=>(room.coverings||[]).forEach(c=>{
   if(c.surface==='floor')floorCovering(T,group,pick,prism,s,room,c,opt,op);else wallCovering(T,group,pick,prism,s,room,c,opt,op)})))}
 function tip(u){const c=u.c;return [[(c.surface==='floor'?'Bodenbelag ':'Wandbelag ')+(c.name||c.id)+' – '+(u.room.number?u.room.number+' ':'')+u.room.name,c.assembly_name||c.assembly,
  'Schicht '+(u.i+1)+'/'+c.layers.length+', Dicke '+cm(u.l.thickness),c.surface==='floor'?'Fläche '+m2(c.area):'Länge '+c.length.toFixed(2).replace('.',',')+' m, Fläche '+m2(c.area)],u.l.color]}
 return {build,minus,cutoutRects,slabHoles,tip,KINDS:['cov_floor','cov_wall'],MAT_OF:{cov_floor:u=>u.l.material,cov_wall:u=>u.l.material}};
})();
