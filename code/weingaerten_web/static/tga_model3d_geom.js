// Shared 3D geometry builder, procedural pattern engine, orthographic 2D projection, bounds and legacy importer
// for TGA component `install.layout.model3d`. Used by /katalog/tga (6-view editor & 3D preview), /haus3d, and /waende.
window.TgaModel3dGeom=(()=>{
 const DEG=Math.PI/180;
 const VIEWS={
  top:   {id:'top',   label:'Oben',   u:[1,0,0],  v:[0,0,-1], d:[0,1,0],  uLbl:'+x',vLbl:'-w',col:2,row:1},
  left:  {id:'left',  label:'Links',  u:[0,0,1],  v:[0,1,0],  d:[-1,0,0], uLbl:'+w',vLbl:'+y',col:1,row:2},
  front: {id:'front', label:'Vorne',  u:[1,0,0],  v:[0,1,0],  d:[0,0,1],  uLbl:'+x',vLbl:'+y',col:2,row:2},
  right: {id:'right', label:'Rechts', u:[0,0,-1], v:[0,1,0],  d:[1,0,0],  uLbl:'-w',vLbl:'+y',col:3,row:2},
  back:  {id:'back',  label:'Hinten', u:[-1,0,0], v:[0,1,0],  d:[0,0,-1], uLbl:'-x',vLbl:'+y',col:4,row:2},
  bottom:{id:'bottom',label:'Unten',  u:[1,0,0],  v:[0,0,1],  d:[0,-1,0], uLbl:'+x',vLbl:'+w',col:2,row:3}
 };
 const VIEW_ORDER=['top','left','front','right','back','bottom'];
 const PRIMITIVE_LABELS={box:'Quader',cylinder:'Zylinder',cone:'Kegel',ring:'Ring',sphere:'Kugel',tube:'Rohr/Kabel',prism:'Prisma',text:'Text'};
 const PATTERNS={solid:'Glatt',stripes:'Streifen',hatch:'Schraffur',grid:'Gitter',dots:'Lochblech / Punkte',ribs:'Rippen / Gewinde',brushed:'Gebürstet'};
 const MATERIAL_PRESETS={
  matte:  {label:'Matt',       metalness:0.0,  roughness:0.9,  opacity:1.0},
  plastic:{label:'Kunststoff', metalness:0.05, roughness:0.45, opacity:1.0},
  metal:  {label:'Metall',     metalness:0.75, roughness:0.32, opacity:1.0},
  brass:  {label:'Messing',    metalness:0.72, roughness:0.28, opacity:1.0},
  copper: {label:'Kupfer',     metalness:0.80, roughness:0.25, opacity:1.0},
  chrome: {label:'Chrom',      metalness:0.92, roughness:0.14, opacity:1.0},
  glass:  {label:'Glas',       metalness:0.10, roughness:0.08, opacity:0.35},
  custom: {label:'Benutzerdef.',metalness:0.1, roughness:0.5,  opacity:1.0}
 };
 const FACE_ROT={front:[0,0,0],back:[0,180,0],right:[0,90,0],left:[0,-90,0],top:[-90,0,0],bottom:[90,0,0]};
 const texCache=new Map(),labelCache=new Map();

 // --- vector / matrix helpers (local space: x right, y up, w out of wall) -----------------------------------------
 const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
 const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
 const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
 const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
 const scale=(a,s)=>[a[0]*s,a[1]*s,a[2]*s];
 const norm=a=>{const l=Math.hypot(a[0],a[1],a[2]);return l>1e-9?[a[0]/l,a[1]/l,a[2]/l]:[0,0,1]};

 function isActive(layout){
  const m=layout&&layout.model3d;
  return Boolean(m&&m.active!==false&&Array.isArray(m.primitives)&&m.primitives.length>0);
 }
 function axisMap(axis,cx,cy,cz){
  if(axis==='x')return [cz,cy,-cx];
  if(axis==='y')return [cx,cz,-cy];
  return [cx,cy,cz];
 }
 function rotMatrix(rot){
  const r=rot||[0,0,0],ax=(r[0]||0)*DEG,ay=(r[1]||0)*DEG,az=(r[2]||0)*DEG;
  const cx=Math.cos(ax),sx=Math.sin(ax),cy=Math.cos(ay),sy=Math.sin(ay),cz=Math.cos(az),sz=Math.sin(az);
  return [
   cy*cz,            -cy*sz,             sy,
   sx*sy*cz+cx*sz,   -sx*sy*sz+cx*cz,   -sx*cy,
   -cx*sy*cz+sx*sz,   cx*sy*sz+sx*cz,    cx*cy
  ];
 }
 function applyMat(m,v){return [m[0]*v[0]+m[1]*v[1]+m[2]*v[2],m[3]*v[0]+m[4]*v[1]+m[5]*v[2],m[6]*v[0]+m[7]*v[1]+m[8]*v[2]]}
 function xform(p,prim,useAxis){
  const v=useAxis?axisMap(prim.axis||'w',p[0],p[1],p[2]):p;
  const r=applyMat(rotMatrix(prim.rot),v);
  const o=prim.pos||[0,0,0];
  return [o[0]+r[0],o[1]+r[1],o[2]+r[2]];
 }
 function resolvePortPos(ports,id,pipeLen){
  const q=(ports||[]).find(p=>p.id===id);
  if(!q||!q.pos)return null;
  return [q.pos[0]+(q.at_length?(pipeLen||0):0),q.pos[1],q.pos[2]];
 }
 function tubeControlPoints(prim,ports,pipeLen){
  const out=[];
  if(prim.from){const a=resolvePortPos(ports,prim.from,pipeLen);if(a)out.push(a)}
  (prim.points||[]).forEach(pt=>{if(Array.isArray(pt)&&pt.length===3)out.push(pt.slice())});
  if(prim.to){const b=resolvePortPos(ports,prim.to,pipeLen);if(b)out.push(b)}
  return out;
 }
 function sampleTubePath(pts,smooth,closed){
  if(pts.length<2)return pts;
  if(!smooth||pts.length<3)return closed?[...pts,pts[0]]:pts;
  const out=[],n=pts.length,segs=closed?n:n-1,steps=10;
  for(let i=0;i<segs;i++){
   const p0=pts[closed?(i-1+n)%n:Math.max(0,i-1)];
   const p1=pts[i],p2=pts[(i+1)%n];
   const p3=pts[closed?(i+2)%n:Math.min(n-1,i+2)];
   for(let k=0;k<steps;k++){
    const t=k/steps,t2=t*t,t3=t2*t;
    const c=j=>0.5*(2*p1[j]+(-p0[j]+p2[j])*t+(2*p0[j]-5*p1[j]+4*p2[j]-p3[j])*t2+(-p0[j]+3*p1[j]-3*p2[j]+p3[j])*t3);
    out.push([c(0),c(1),c(2)]);
   }
  }
  out.push(closed?pts[0]:pts[n-1]);
  return out;
 }

 // --- mesh face generator: returns {verts:[[x,y,w],...], faces:[[i0,i1,i2,(i3)],...], uvs:[[u,v],...], creases:[[i0,i1],...]}
 function makeMeshData(prim,ports,segs,pipeLen){
  const N=segs||24,kind=prim.kind;
  const verts=[],faces=[],creases=[];
  const pushV=v=>{verts.push(v);return verts.length-1};
  const addQuad=(a,b,c,d)=>faces.push([a,b,c,d]);
  const addTri=(a,b,c)=>faces.push([a,b,c]);

  if(kind==='box'){
   const [dx,dy,dw]=prim.size||[0.05,0.05,0.04],hx=dx/2,hy=dy/2,hw=dw/2;
   const c=[[-hx,-hy,-hw],[hx,-hy,-hw],[hx,hy,-hw],[-hx,hy,-hw],[-hx,-hy,hw],[hx,-hy,hw],[hx,hy,hw],[-hx,hy,hw]];
   c.forEach(p=>pushV(xform(p,prim,false)));
   addQuad(4,5,6,7);addQuad(1,0,3,2);addQuad(3,7,6,2);addQuad(0,1,5,4);addQuad(5,1,2,6);addQuad(0,4,7,3);
   [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]].forEach(e=>creases.push(e));
   return {verts,faces,creases};
  }
  if(kind==='cylinder'||kind==='cone'){
   const isCone=kind==='cone';
   const rBot=isCone?(prim.r_bottom??0.025):(prim.r||0.02);
   const rTop=isCone?(prim.r_top??0):(prim.r||0.02);
   const h=prim.h||0.06,hz=h/2;
   const a0=(prim.arc_start||0)*DEG,aLen=Math.min(360,Math.max(1,prim.arc_angle??360))*DEG,full=aLen>=359.99*DEG;
   const cutS=isCone?0:Math.tan((prim.cut_start||0)*DEG),cutE=isCone?0:Math.tan((prim.cut_end||0)*DEG);
   const nSeg=Math.max(4,Math.round(N*(aLen/(2*Math.PI)))),count=full?nSeg:nSeg+1;
   const botIdx=[],topIdx=[];
   for(let i=0;i<count;i++){
    const th=a0+(full?i/nSeg:i/nSeg)*aLen,ct=Math.cos(th),st=Math.sin(th);
    let zb=-hz+rBot*ct*cutS,zt=hz+rTop*ct*cutE;
    if(zb>zt-1e-4){const mid=(zb+zt)/2;zb=mid-5e-5;zt=mid+5e-5}
    botIdx.push(pushV(xform([rBot*ct,rBot*st,zb],prim,true)));
    topIdx.push(pushV(xform([rTop*ct,rTop*st,zt],prim,true)));
   }
   const cBot=pushV(xform([0,0,-hz],prim,true)),cTop=pushV(xform([0,0,hz],prim,true));
   for(let i=0;i<nSeg;i++){
    const j=full?(i+1)%nSeg:i+1;
    if(rBot>1e-6&&rTop>1e-6)addQuad(botIdx[i],botIdx[j],topIdx[j],topIdx[i]);
    else if(rBot>1e-6)addTri(botIdx[i],botIdx[j],cTop);
    else if(rTop>1e-6)addTri(topIdx[j],topIdx[i],cBot);
    if(rBot>1e-6)addTri(cBot,botIdx[j],botIdx[i]);
    if(rTop>1e-6)addTri(cTop,topIdx[i],topIdx[j]);
   }
   if(!full){
    addQuad(cBot,botIdx[0],topIdx[0],cTop);
    addQuad(cBot,cTop,topIdx[nSeg],botIdx[nSeg]);
    creases.push([cBot,botIdx[0]],[botIdx[0],topIdx[0]],[topIdx[0],cTop],[cBot,cTop],[cBot,botIdx[nSeg]],[botIdx[nSeg],topIdx[nSeg]],[topIdx[nSeg],cTop]);
   }
   return {verts,faces,creases};
  }
  if(kind==='ring'){
   const rOut=prim.r_outer||0.03,rIn=Math.min(rOut-0.0005,Math.max(0,prim.r_inner??0.015));
   const a0=(prim.arc_start||0)*DEG,aLen=Math.min(360,Math.max(1,prim.arc_angle??360))*DEG,full=aLen>=359.99*DEG;
   const nSeg=Math.max(4,Math.round(N*(aLen/(2*Math.PI)))),count=full?nSeg:nSeg+1;
   if((prim.profile||'flat')==='round'){
    const R=(rOut+rIn)/2,tr=Math.max(0.0005,(rOut-rIn)/2),nTub=Math.max(8,Math.round(N*0.55));
    const rings=[];
    for(let i=0;i<count;i++){
     const th=a0+(i/nSeg)*aLen,ct=Math.cos(th),st=Math.sin(th),ring=[];
     for(let k=0;k<nTub;k++){
      const ph=(k/nTub)*2*Math.PI,rr=R+tr*Math.cos(ph),zz=tr*Math.sin(ph);
      ring.push(pushV(xform([rr*ct,rr*st,zz],prim,true)));
     }
     rings.push(ring);
    }
    for(let i=0;i<nSeg;i++){
     const j=full?(i+1)%nSeg:i+1;
     for(let k=0;k<nTub;k++){const k2=(k+1)%nTub;addQuad(rings[i][k],rings[j][k],rings[j][k2],rings[i][k2])}
    }
    if(!full){
     const c0=pushV(xform([R*Math.cos(a0),R*Math.sin(a0),0],prim,true));
     const a1=a0+aLen,c1=pushV(xform([R*Math.cos(a1),R*Math.sin(a1),0],prim,true));
     for(let k=0;k<nTub;k++){const k2=(k+1)%nTub;addTri(c0,rings[0][k2],rings[0][k]);addTri(c1,rings[nSeg][k],rings[nSeg][k2])}
    }
    return {verts,faces,creases};
   }
   const hz=(prim.h||0.015)/2;
   const ob=[],ot=[],ib=[],it=[];
   for(let i=0;i<count;i++){
    const th=a0+(i/nSeg)*aLen,ct=Math.cos(th),st=Math.sin(th);
    ob.push(pushV(xform([rOut*ct,rOut*st,-hz],prim,true)));
    ot.push(pushV(xform([rOut*ct,rOut*st,hz],prim,true)));
    ib.push(pushV(xform([rIn*ct,rIn*st,-hz],prim,true)));
    it.push(pushV(xform([rIn*ct,rIn*st,hz],prim,true)));
   }
   for(let i=0;i<nSeg;i++){
    const j=full?(i+1)%nSeg:i+1;
    addQuad(ob[i],ob[j],ot[j],ot[i]);
    if(rIn>1e-6)addQuad(ib[j],ib[i],it[i],it[j]);
    addQuad(it[i],ot[i],ot[j],it[j]);
    addQuad(ib[j],ob[j],ob[i],ib[i]);
   }
   if(!full){
    addQuad(ib[0],ob[0],ot[0],it[0]);
    addQuad(ob[nSeg],ib[nSeg],it[nSeg],ot[nSeg]);
   }
   return {verts,faces,creases};
  }
  if(kind==='sphere'){
   const r=prim.r||0.025;
   const p0=(prim.phi_start||0)*DEG,pLen=Math.min(360,Math.max(1,prim.phi_length??360))*DEG,pFull=pLen>=359.99*DEG;
   const t0=Math.max(0,Math.min(179,prim.theta_start||0))*DEG;
   const tLen=Math.max(1,Math.min(180-(prim.theta_start||0),prim.theta_length??180))*DEG;
   const nPhi=Math.max(6,Math.round(N*(pLen/(2*Math.PI)))),nTh=Math.max(4,Math.round((N/2)*(tLen/Math.PI)));
   const grid=[];
   for(let it=0;it<=nTh;it++){
    const th=t0+(it/nTh)*tLen,st=Math.sin(th),ct=Math.cos(th),row=[];
    for(let ip=0;ip<=nPhi;ip++){
     const ph=p0+(ip/nPhi)*pLen;
     row.push(pushV(xform([r*st*Math.cos(ph),r*ct,r*st*Math.sin(ph)],prim,false)));
    }
    grid.push(row);
   }
   for(let it=0;it<nTh;it++)for(let ip=0;ip<nPhi;ip++){
    addQuad(grid[it][ip],grid[it][ip+1],grid[it+1][ip+1],grid[it+1][ip]);
   }
   // close hemisphere / truncated sphere cap along bottom/top latitude if open
   if(t0>1e-3){
    const cTop=pushV(xform([0,r*Math.cos(t0),0],prim,false));
    for(let ip=0;ip<nPhi;ip++)addTri(cTop,grid[0][ip+1],grid[0][ip]);
   }
   if(t0+tLen<Math.PI-1e-3){
    const cBot=pushV(xform([0,r*Math.cos(t0+tLen),0],prim,false));
    for(let ip=0;ip<nPhi;ip++)addTri(cBot,grid[nTh][ip],grid[nTh][ip+1]);
   }
   if(!pFull){
    const c=pushV(xform([0,0,0],prim,false));
    for(let it=0;it<nTh;it++){addTri(c,grid[it][0],grid[it+1][0]);addTri(c,grid[it+1][nPhi],grid[it][nPhi])}
   }
   return {verts,faces,creases};
  }
  if(kind==='prism'){
   const h=prim.h||0.03,hz=h/2;
   let poly=prim.polygon;
   if(!Array.isArray(poly)||poly.length<3){
    const s=Math.max(3,Math.min(24,Math.round(prim.sides||6))),r=prim.r||0.02;
    poly=[];for(let i=0;i<s;i++){const th=(i/s)*2*Math.PI;poly.push([r*Math.cos(th),r*Math.sin(th)])}
   }
   // ensure CCW winding
   let area=0;for(let i=0;i<poly.length;i++){const a=poly[i],b=poly[(i+1)%poly.length];area+=a[0]*b[1]-b[0]*a[1]}
   if(area<0)poly=poly.slice().reverse();
   const bot=poly.map(p=>pushV(xform([p[0],p[1],-hz],prim,true)));
   const top=poly.map(p=>pushV(xform([p[0],p[1],hz],prim,true)));
   const m=poly.length;
   for(let i=0;i<m;i++){const j=(i+1)%m;addQuad(bot[i],bot[j],top[j],top[i]);creases.push([bot[i],bot[j]],[top[i],top[j]],[bot[i],top[i]])}
   // fan triangulation for caps (works for convex & star-shaped polygons)
   let cx=0,cy=0;poly.forEach(p=>{cx+=p[0];cy+=p[1]});cx/=m;cy/=m;
   const cb=pushV(xform([cx,cy,-hz],prim,true)),ct=pushV(xform([cx,cy,hz],prim,true));
   for(let i=0;i<m;i++){const j=(i+1)%m;addTri(cb,bot[j],bot[i]);addTri(ct,top[i],top[j])}
   return {verts,faces,creases};
  }
  if(kind==='tube'){
   const ctrl=tubeControlPoints(prim,ports,pipeLen);
   if(ctrl.length<2)return {verts,faces,creases};
   const pts=sampleTubePath(ctrl,prim.smooth!==false,Boolean(prim.closed));
   const r=prim.r||0.006,nTub=Math.max(8,Math.round(N*0.5));
   // parallel transport frame along polyline
   const tangents=pts.map((p,i)=>{
    if(i===0)return norm(sub(pts[1],pts[0]));
    if(i===pts.length-1)return norm(sub(pts[i],pts[i-1]));
    return norm(sub(pts[i+1],pts[i-1]));
   });
   let up=Math.abs(tangents[0][1])<0.9?[0,1,0]:[1,0,0];
   let b1=norm(cross(tangents[0],up)),b2=norm(cross(tangents[0],b1));
   const rings=[];
   for(let i=0;i<pts.length;i++){
    if(i>0){
     const tPrev=tangents[i-1],tCur=tangents[i],ax=cross(tPrev,tCur),sinA=Math.hypot(...ax);
     if(sinA>1e-6){
      const k=scale(ax,1/sinA),cosA=Math.max(-1,Math.min(1,dot(tPrev,tCur))),ang=Math.atan2(sinA,cosA);
      const rotVec=v=>add(add(scale(v,Math.cos(ang)),scale(cross(k,v),Math.sin(ang))),scale(k,dot(k,v)*(1-Math.cos(ang))));
      b1=norm(rotVec(b1));b2=norm(cross(tCur,b1));
     }
    }
    const ring=[];
    for(let k=0;k<nTub;k++){
     const ph=(k/nTub)*2*Math.PI,off=add(scale(b1,r*Math.cos(ph)),scale(b2,r*Math.sin(ph)));
     ring.push(pushV(add(pts[i],off)));
    }
    rings.push(ring);
   }
   for(let i=0;i<pts.length-1;i++){
    for(let k=0;k<nTub;k++){const k2=(k+1)%nTub;addQuad(rings[i][k],rings[i][k2],rings[i+1][k2],rings[i+1][k])}
   }
   if(!prim.closed){
    const c0=pushV(pts[0]),c1=pushV(pts[pts.length-1]);
    for(let k=0;k<nTub;k++){const k2=(k+1)%nTub;addTri(c0,rings[0][k2],rings[0][k]);addTri(c1,rings[pts.length-1][k],rings[pts.length-1][k2])}
   }
   return {verts,faces,creases,centerline:pts};
  }
  return {verts,faces,creases};
 }

 // --- procedural patterns (CanvasTexture for 3D + SVG <pattern> for 2D) -------------------------------------------
 function resolveMatProps(prim){
  const preset=MATERIAL_PRESETS[prim.material||'plastic']||MATERIAL_PRESETS.plastic;
  return {
   color:prim.color||'#9EA3A8',
   stroke:prim.stroke||'#455A64',
   pattern:prim.pattern||'solid',
   patternColor:prim.pattern_color||'#455A64',
   patternScale:prim.pattern_scale||1.0,
   patternAngle:prim.pattern_angle||0,
   metalness:prim.metalness!=null?prim.metalness:preset.metalness,
   roughness:prim.roughness!=null?prim.roughness:preset.roughness,
   opacity:prim.opacity!=null?prim.opacity:preset.opacity
  };
 }
 function drawPatternCanvas(ctx,sz,pat,bg,fg){
  ctx.fillStyle=bg;ctx.fillRect(0,0,sz,sz);
  ctx.strokeStyle=fg;ctx.fillStyle=fg;
  if(pat==='stripes'){
   ctx.fillRect(0,0,sz,sz*0.42);
  }else if(pat==='hatch'){
   ctx.lineWidth=Math.max(4,sz*0.07);
   for(let x=-sz;x<=sz*2;x+=sz/3){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x+sz,sz);ctx.stroke()}
  }else if(pat==='grid'){
   ctx.lineWidth=Math.max(4,sz*0.07);
   for(let k=0;k<=sz;k+=sz/4){
    ctx.beginPath();ctx.moveTo(k,0);ctx.lineTo(k,sz);ctx.stroke();
    ctx.beginPath();ctx.moveTo(0,k);ctx.lineTo(sz,k);ctx.stroke();
   }
  }else if(pat==='dots'){
   const step=sz/4,r=sz*0.075;
   for(let y=step/2;y<sz;y+=step)for(let x=step/2;x<sz;x+=step){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill()}
  }else if(pat==='ribs'){
   for(let y=0;y<sz;y+=sz/8){
    ctx.fillStyle=fg;ctx.globalAlpha=0.55;ctx.fillRect(0,y,sz,sz/20);
    ctx.fillStyle='#ffffff';ctx.globalAlpha=0.25;ctx.fillRect(0,y+sz/20,sz,sz/24);
   }
   ctx.globalAlpha=1;
  }else if(pat==='brushed'){
   ctx.lineWidth=1.5;
   for(let i=0;i<44;i++){
    const y=(i*29)%sz;ctx.globalAlpha=i%2?0.22:0.14;
    ctx.strokeStyle=i%3?fg:'#ffffff';ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(sz,y);ctx.stroke();
   }
   ctx.globalAlpha=1;
  }
 }
 function patternTexture(T,mp){
  if(!mp.pattern||mp.pattern==='solid')return null;
  const key=[mp.pattern,mp.color,mp.patternColor,mp.patternScale,mp.patternAngle].join('|');
  if(texCache.has(key))return texCache.get(key);
  const sz=128,c=document.createElement('canvas');c.width=sz;c.height=sz;
  drawPatternCanvas(c.getContext('2d'),sz,mp.pattern,mp.color,mp.patternColor);
  const tex=new T.CanvasTexture(c);
  tex.colorSpace=T.SRGBColorSpace;tex.wrapS=T.RepeatWrapping;tex.wrapT=T.RepeatWrapping;
  const rep=Math.max(0.2,2.0/(mp.patternScale||1.0));
  tex.repeat.set(rep,rep);tex.center.set(0.5,0.5);tex.rotation=(mp.patternAngle||0)*DEG;
  texCache.set(key,tex);return tex;
 }
 function labelTexture(T,text,color){
  const key=text+'|'+color;if(labelCache.has(key))return labelCache.get(key);
  const aspect=Math.max(1,text.length*0.68),h=128,w=Math.round(h*aspect);
  const c=document.createElement('canvas');c.width=w;c.height=h;const ctx=c.getContext('2d');
  ctx.font='bold 92px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';
  ctx.lineJoin='round';ctx.lineWidth=10;ctx.strokeStyle='rgba(255,255,255,0.85)';ctx.strokeText(text,w/2,h/2+4);
  ctx.fillStyle=color;ctx.fillText(text,w/2,h/2+4);
  const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;
  const out={tex,aspect};labelCache.set(key,out);return out;
 }
 function svgPatternId(mp,prefix){
  const raw=(mp.pattern+'_'+mp.color+'_'+mp.patternColor+'_'+mp.patternScale+'_'+mp.patternAngle).replace(/[^a-zA-Z0-9_]/g,'');
  return (prefix||'m3p')+'_'+raw;
 }
 function ensureSvgPattern(sv,defs,mp,unitPx,prefix){
  if(!mp.pattern||mp.pattern==='solid')return mp.color;
  const id=svgPatternId(mp,prefix);
  if(defs.querySelector('#'+id))return 'url(#'+id+')';
  const s=Math.max(0.002,(unitPx||0.012)*(mp.patternScale||1.0));
  const pat=sv('pattern',{id,patternUnits:'userSpaceOnUse',width:s,height:s,patternTransform:mp.patternAngle?'rotate('+mp.patternAngle+')':null});
  pat.appendChild(sv('rect',{x:0,y:0,width:s,height:s,fill:mp.color}));
  if(mp.pattern==='stripes'){
   pat.appendChild(sv('rect',{x:0,y:0,width:s,height:s*0.42,fill:mp.patternColor}));
  }else if(mp.pattern==='hatch'){
   pat.appendChild(sv('path',{d:'M0 '+s+' L'+s+' 0 M'+(-s/2)+' '+(s/2)+' L'+(s/2)+' '+(-s/2)+' M'+(s/2)+' '+(s*1.5)+' L'+(s*1.5)+' '+(s/2),stroke:mp.patternColor,'stroke-width':s*0.14}));
  }else if(mp.pattern==='grid'){
   pat.appendChild(sv('path',{d:'M'+s+' 0 L0 0 0 '+s,fill:'none',stroke:mp.patternColor,'stroke-width':s*0.15}));
  }else if(mp.pattern==='dots'){
   pat.appendChild(sv('circle',{cx:s/2,cy:s/2,r:s*0.18,fill:mp.patternColor}));
  }else if(mp.pattern==='ribs'){
   pat.appendChild(sv('line',{x1:0,y1:s*0.3,x2:s,y2:s*0.3,stroke:mp.patternColor,'stroke-width':s*0.18,'stroke-opacity':0.7}));
   pat.appendChild(sv('line',{x1:0,y1:s*0.8,x2:s,y2:s*0.8,stroke:mp.patternColor,'stroke-width':s*0.18,'stroke-opacity':0.7}));
  }else if(mp.pattern==='brushed'){
   pat.appendChild(sv('line',{x1:0,y1:s*0.25,x2:s,y2:s*0.25,stroke:mp.patternColor,'stroke-width':s*0.07,'stroke-opacity':0.45}));
   pat.appendChild(sv('line',{x1:0,y1:s*0.7,x2:s,y2:s*0.7,stroke:'#ffffff','stroke-width':s*0.07,'stroke-opacity':0.45}));
  }
  defs.appendChild(pat);
  return 'url(#'+id+')';
 }

 // --- Three.js mesh builder (local (x,y,w) -> Three.js (x,y,z)) ------------------------------------------------------
 function bufferFromMeshData(T,data){
  const pos=[],uvs=[];
  const pushTri=(a,b,c)=>{
   const va=data.verts[a],vb=data.verts[b],vc=data.verts[c];
   const e1=sub(vb,va),e2=sub(vc,va),n=norm(cross(e1,e2));
   const ax=Math.abs(n[0]),ay=Math.abs(n[1]),az=Math.abs(n[2]);
   const projUV=v=>az>=ax&&az>=ay?[v[0]*12,v[1]*12]:(ay>=ax?[v[0]*12,v[2]*12]:[v[2]*12,v[1]*12]);
   [va,vb,vc].forEach(v=>{pos.push(v[0],v[1],v[2]);const uv=projUV(v);uvs.push(uv[0],uv[1])});
  };
  data.faces.forEach(f=>{
   if(f.length===3)pushTri(f[0],f[1],f[2]);
   else if(f.length===4){pushTri(f[0],f[1],f[2]);pushTri(f[0],f[2],f[3])}
  });
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(pos,3));
  g.setAttribute('uv',new T.Float32BufferAttribute(uvs,2));
  g.computeVertexNormals();
  return g;
 }
 function buildPrimitiveMesh(T,prim,ports,opts){
  const o=opts||{},tr=o.transparent?0.65:1,mp=resolveMatProps(prim);
  if(prim.kind==='text'){
   if(!prim.text)return null;
   const {tex,aspect}=labelTexture(T,String(prim.text),mp.color||'#111827');
   const sz=prim.font_size||0.02;
   const m=new T.Mesh(new T.PlaneGeometry(sz*aspect,sz),new T.MeshBasicMaterial({map:tex,transparent:true,alphaTest:0.08,depthWrite:false,side:T.DoubleSide}));
   const fr=FACE_ROT[prim.face||'front']||[0,0,0],pr=prim.rot||[0,0,0],pos=prim.pos||[0,0,0];
   m.rotation.set((fr[0]+(pr[0]||0))*DEG,(fr[1]+(pr[1]||0))*DEG,(fr[2]+(pr[2]||0))*DEG,'XYZ');
   m.position.set(pos[0],pos[1],pos[2]);
   return m;
  }
  const data=makeMeshData(prim,ports,o.segs||28,o.pipeLen);
  if(!data.faces.length)return null;
  const geo=bufferFromMeshData(T,data);
  const tex=patternTexture(T,mp),op=mp.opacity*tr;
  const mat=new T.MeshStandardMaterial({
   color:tex?'#ffffff':mp.color,map:tex||null,
   metalness:mp.metalness,roughness:mp.roughness,
   transparent:op<0.999,opacity:op,depthWrite:op>=0.999,side:T.DoubleSide
  });
  return new T.Mesh(geo,mat);
 }
 const EMITTER_IDS=new Set(['globe','lens','strip-glow','bulb','diffuser']);
 function isEmitterPrimitive(prim){
  if(!prim||prim.kind==='text')return false;
  if(prim.role==='emitter'||prim.emissive===true)return true;
  const id=String(prim.id||'').toLowerCase();
  return EMITTER_IDS.has(id)||prim.material==='glass';
 }
 function kelvinToHex(kelvin){
  const t=Math.max(1500,Math.min(10000,Number(kelvin)||3000))/100;
  let r,g,b;
  if(t<=66){
   r=255;
   g=99.4708025861*Math.log(Math.max(1,t))-161.1195681661;
   b=t<=19?0:138.5177312231*Math.log(Math.max(1,t-10))-305.0447927307;
  }else{
   r=329.698727446*Math.pow(t-60,-0.1332047592);
   g=288.1221695283*Math.pow(t-60,-0.0755148492);
   b=255;
  }
  const hx=v=>Math.max(0,Math.min(255,Math.round(v))).toString(16).padStart(2,'0');
  return '#'+hx(r)+hx(g)+hx(b);
 }
 function resolveLightHex(st){
  if(!st)return '#FFD27D';
  const raw=String(st.color_hex||'').trim();
  if(/^#[0-9a-fA-F]{6}$/.test(raw))return raw;
  if(st.color_temp_k)return kelvinToHex(st.color_temp_k);
  return '#FFD27D';
 }
 function applyLightState(T,target,lightState){
  if(!target)return;
  const meshes=[];
  if(Array.isArray(target))target.forEach(m=>{if(m&&m.isMesh)meshes.push(m)});
  else if(target.traverse)target.traverse(o=>{if(o.isMesh)meshes.push(o)});
  const hex=resolveLightHex(lightState);
  const bri=lightState&&lightState.brightness!=null?Math.max(0.05,Math.min(1,Number(lightState.brightness)/100)):1;
  meshes.forEach(m=>{
   const u=m.userData||{},mat=m.material;
   if(!u.isEmitter||!mat||!mat.emissive)return;
   if(!lightState){
    mat.color.set(u.origColor||'#FFF6DF');
    mat.emissive.set('#000000');
    mat.emissiveIntensity=0;
    const op=u.origOpacity!=null?u.origOpacity:0.9;
    mat.opacity=op;mat.transparent=op<0.999;mat.depthWrite=op>=0.999;
    mat.needsUpdate=true;
    return;
   }
   if(lightState.on){
    mat.color.set(hex);
    mat.emissive.set(hex);
    mat.emissiveIntensity=0.35+bri*1.45;
    const op=Math.min(1,0.78+bri*0.22);
    mat.opacity=op;mat.transparent=op<0.999;mat.depthWrite=op>=0.999;
   }else{
    mat.color.set('#B8BEC6');
    mat.emissive.set('#000000');
    mat.emissiveIntensity=0;
    const op=Math.max(0.55,(u.origOpacity!=null?u.origOpacity:0.9)*0.75);
    mat.opacity=op;mat.transparent=op<0.999;mat.depthWrite=op>=0.999;
   }
   mat.needsUpdate=true;
  });
 }
 function buildThreeGroup(T,model3d,ports,opts){
  const g=new T.Group(),prims=(model3d&&model3d.primitives)||[],o=opts||{};
  prims.forEach((prim,idx)=>{
   const m=buildPrimitiveMesh(T,prim,ports,o);
   if(!m)return;
   const mp=resolveMatProps(prim);
   m.userData={primIndex:idx,primId:prim.id||null,primName:prim.name||null,assemblyPart:prim.assembly_part||null,isEmitter:isEmitterPrimitive(prim),origColor:mp.color,origOpacity:mp.opacity*(o.transparent?0.65:1)};
   if(o.selectedIndex===idx&&m.material&&m.material.emissive){
    m.material.emissive=new T.Color('#1C69D4');m.material.emissiveIntensity=0.45;
   }
   g.add(m);
  });
  if(o.lightState)applyLightState(T,g,o.lightState);
  return g;
 }
 // Places model3d into /haus3d or /waende 3D scene using part's exact origin + (ax.x, ax.y, ax.w) basis.
 function addPartMeshes(T,group,pick,p,model3d,opts){
  const v3=pt=>new T.Vector3(pt[0],pt[2],pt[1]);
  const X=v3(p.axes.x).normalize(),Y=v3(p.axes.y).normalize(),W=v3(p.axes.w).normalize();
  const holder=new T.Group();
  holder.matrixAutoUpdate=false;
  holder.matrix.makeBasis(X,Y,W).setPosition(v3(p.origin));
  holder.matrixWorldNeedsUpdate=true;
  const localPorts=(p.ports||[]).map(q=>{
   const d=[q.position[0]-p.origin[0],q.position[1]-p.origin[1],q.position[2]-p.origin[2]];
   return {id:q.id,pos:[dot(d,p.axes.x),dot(d,p.axes.y),dot(d,p.axes.w)]};
  });
  const sub=buildThreeGroup(T,model3d,localPorts,opts);
  sub.children.slice().forEach(m=>{
   m.userData=Object.assign(m.userData||{},{kind:'ip_part',p});
   holder.add(m);
   pick.push(m);
  });
  group.add(holder);
  return holder;
 }

 // --- 2D orthographic projection (for 6-view editor AND /waende 2D wall elevation) ----------------------------------
 function projectPt(pt,view){return [dot(pt,view.u),dot(pt,view.v),dot(pt,view.d)]}
 function unprojectDelta(du,dv,view){return add(scale(view.u,du),scale(view.v,dv))}

 function projectPrimitive(prim,view,ports,pipeLen){
  if(prim.kind==='text'){
   const pos=prim.pos||[0,0,0],[u,v,d]=projectPt(pos,view);
   const sz=prim.font_size||0.02,hw=Math.max(sz,(prim.text||'T').length*sz*0.58)/2;
   return {kind:'text',u,v,depth:d,hw,hh:sz/2,text:prim.text||'T',size:sz,bbox:[u-hw,v-sz/2,u+hw,v+sz/2]};
  }
  const data=makeMeshData(prim,ports,18,pipeLen);
  if(!data.verts.length)return null;
  const pv=data.verts.map(pt=>projectPt(pt,view));
  let u0=1e9,u1=-1e9,v0=1e9,v1=-1e9,dSum=0,dMax=-1e9;
  pv.forEach(([u,v,d])=>{if(u<u0)u0=u;if(u>u1)u1=u;if(v<v0)v0=v;if(v>v1)v1=v;dSum+=d;if(d>dMax)dMax=d});
  const visFaces=[];
  data.faces.forEach(f=>{
   const a=pv[f[0]],b=pv[f[1]],c=pv[f[2]];
   const nz=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
   if(nz>1e-10){
    const fd=f.reduce((s,idx)=>s+pv[idx][2],0)/f.length;
    visFaces.push({pts:f.map(idx=>[pv[idx][0],pv[idx][1]]),depth:fd});
   }
  });
  visFaces.sort((a,b)=>a.depth-b.depth);
  const edges=data.creases.map(([i,j])=>[[pv[i][0],pv[i][1]],[pv[j][0],pv[j][1]]]);
  const center=data.centerline?data.centerline.map(pt=>projectPt(pt,view)):null;
  return {kind:prim.kind,faces:visFaces,edges,center,depth:dSum/pv.length,dMax,bbox:[u0,v0,u1,v1]};
 }
 function polyPath(pts){
  if(!pts.length)return '';
  return 'M'+pts.map(p=>p[0].toFixed(4)+' '+p[1].toFixed(4)).join(' L')+' Z';
 }
 function drawProjected2d(sv,g,defs,model3d,ports,view,opts){
  const o=opts||{},prims=(model3d&&model3d.primitives)||[],xray=Boolean(o.xray),u=o.unit||0.001;
  const items=[];
  prims.forEach((prim,i)=>{
   const pr=projectPrimitive(prim,view,ports,o.pipeLen);
   if(pr)items.push({prim,i,pr});
  });
  items.sort((a,b)=>a.pr.depth-b.pr.depth);
  items.forEach(({prim,i,pr})=>{
   const mp=resolveMatProps(prim),on=o.selectedIndex===i;
   const fill=ensureSvgPattern(sv,defs,mp,Math.max(0.006,12*u),o.patPrefix||'m3p');
   const stroke=on?'#1C69D4':mp.stroke,sw=on?2.2*u:1.1*u;
   const op=xray?Math.min(0.28,mp.opacity):mp.opacity;
   const ng=sv('g',{'data-prim':i,style:o.cursor?'cursor:'+o.cursor:null});
   if(pr.kind==='text'){
    const t=sv('text',{x:pr.u,y:-pr.v,transform:'scale(1,-1)','font-size':pr.size,fill:on?'#1C69D4':mp.color,'text-anchor':'middle','dominant-baseline':'middle','font-weight':on?'bold':'600'});
    t.textContent=pr.text;ng.appendChild(t);
   }else{
    if(pr.faces.length){
     const dStr=pr.faces.map(f=>polyPath(f.pts)).join(' ');
     ng.appendChild(sv('path',{d:dStr,fill,stroke:'none','fill-opacity':op}));
     // crisp silhouette & face borders (subtle on curved solids, solid on boxes/prisms)
     const edgeOp=prim.kind==='box'||prim.kind==='prism'?0.9:0.22;
     ng.appendChild(sv('path',{d:dStr,fill:'none',stroke,'stroke-width':sw*0.75,'stroke-opacity':on?0.9:edgeOp,'stroke-linejoin':'round'}));
    }
    if(pr.edges.length){
     const ed=pr.edges.map(([a,b])=>'M'+a[0].toFixed(4)+' '+a[1].toFixed(4)+' L'+b[0].toFixed(4)+' '+b[1].toFixed(4)).join(' ');
     ng.appendChild(sv('path',{d:ed,fill:'none',stroke,'stroke-width':sw,'stroke-linecap':'round'}));
    }
    if(pr.center&&pr.center.length>1){
     const cd='M'+pr.center.map(p=>p[0].toFixed(4)+' '+p[1].toFixed(4)).join(' L');
     ng.appendChild(sv('path',{d:cd,fill:'none',stroke:on?'#1C69D4':'transparent','stroke-width':on?sw:8*u}));
    }
   }
   g.appendChild(ng);
  });
  return items;
 }
 // Renders active model3d on /waende 2D SVG wall elevation using the part's real 3D orientation relative to the wall face.
 function drawWallPart2d(sv,svgRoot,g,p,P2,isCur,S){
  if(!isActive(p.layout))return false;
  const m3=p.layout.model3d;
  let defs=svgRoot.querySelector('defs#m3d-wall-defs');
  if(!defs){defs=sv('defs',{id:'m3d-wall-defs'});svgRoot.prepend(defs)}
  const W3=l=>P2([0,1,2].map(i=>p.origin[i]+l[0]*p.axes.x[i]+l[1]*p.axes.y[i]+l[2]*p.axes.w[i]));
  const localPorts=(p.ports||[]).map(q=>{
   const d=[q.position[0]-p.origin[0],q.position[1]-p.origin[1],q.position[2]-p.origin[2]];
   return {id:q.id,pos:[dot(d,p.axes.x),dot(d,p.axes.y),dot(d,p.axes.w)]};
  });
  const dash=P2(p.origin)[2]<0?'4 2':'none';
  const items=[];
  m3.primitives.forEach(prim=>{
   if(prim.kind==='text'){
    const c=W3(prim.pos||[0,0,0]),cTop=W3(add(prim.pos||[0,0,0],[0,prim.font_size||0.02,0]));
    items.push({prim,depth:c[2],textPt:c,pxSz:Math.max(6,Math.hypot(cTop[0]-c[0],cTop[1]-c[1]))});
    return;
   }
   const data=makeMeshData(prim,localPorts,14,p.length);
   if(!data.verts.length)return;
   const pv=data.verts.map(W3);
   const vis=[];
   data.faces.forEach(f=>{
    const a=pv[f[0]],b=pv[f[1]],c=pv[f[2]];
    const nz=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
    if(Math.abs(nz)>1e-4)vis.push({pts:f.map(idx=>[pv[idx][0],pv[idx][1]]),depth:f.reduce((s,idx)=>s+pv[idx][2],0)/f.length});
   });
   vis.sort((a,b)=>a.depth-b.depth);
   const dAvg=pv.reduce((s,q)=>s+q[2],0)/pv.length;
   items.push({prim,depth:dAvg,vis,creases:data.creases.map(([i,j])=>[pv[i],pv[j]])});
  });
  items.sort((a,b)=>a.depth-b.depth);
  items.forEach(it=>{
   const mp=resolveMatProps(it.prim),stroke=isCur?'#1C69D4':mp.stroke;
   if(it.textPt){
    const t=sv('text',{x:it.textPt[0],y:it.textPt[1],'font-size':it.pxSz,fill:isCur?'#1C69D4':mp.color,'text-anchor':'middle','dominant-baseline':'middle','pointer-events':'none'});
    t.textContent=it.prim.text||'';g.appendChild(t);return;
   }
   const fill=ensureSvgPattern(sv,defs,mp,Math.max(6,(S||200)*0.015),'m3w');
   // In 2D wall elevation, keep panel plaster/board boxes translucent so internal heating tubes stay visible for planning.
   const fillOp=(p.shape==='panel'&&it.prim.kind==='box')?Math.min(mp.opacity,0.35):mp.opacity;
   if(it.vis&&it.vis.length){
    const dStr=it.vis.map(f=>'M'+f.pts.map(q=>q[0].toFixed(1)+' '+q[1].toFixed(1)).join(' L')+' Z').join(' ');
    g.appendChild(sv('path',{d:dStr,fill,'fill-opacity':fillOp,stroke:isCur?'#1C69D4':'none','stroke-width':isCur?1.2:0}));
    g.appendChild(sv('path',{d:dStr,fill:'none',stroke,'stroke-width':isCur?1.5:0.7,'stroke-opacity':it.prim.kind==='box'||it.prim.kind==='prism'?0.9:0.25,'stroke-dasharray':dash}));
   }
   if(it.creases&&it.creases.length){
    const cd=it.creases.map(([a,b])=>'M'+a[0].toFixed(1)+' '+a[1].toFixed(1)+' L'+b[0].toFixed(1)+' '+b[1].toFixed(1)).join(' ');
    g.appendChild(sv('path',{d:cd,fill:'none',stroke,'stroke-width':isCur?2:1,'stroke-dasharray':dash}));
   }
  });
  return true;
 }

 // --- bounding box & legacy shape importer -------------------------------------------------------------------------
 function computeBounds(model3d,ports,sizeFallback,pipeLen){
  const xs=[],ys=[],ws=[];
  const push=(x,y,w)=>{xs.push(x);ys.push(y);ws.push(w)};
  ((model3d&&model3d.primitives)||[]).forEach(prim=>{
   if(prim.kind==='text'){const p=prim.pos||[0,0,0],s=prim.font_size||0.02;push(p[0]-s,p[1]-s/2,p[2]-0.002);push(p[0]+s,p[1]+s/2,p[2]+0.002);return}
   const data=makeMeshData(prim,ports,12,pipeLen);
   data.verts.forEach(v=>push(v[0],v[1],v[2]));
  });
  (ports||[]).forEach(q=>{
   const p=[q.pos[0]+(q.at_length?(pipeLen||0):0),q.pos[1],q.pos[2]];
   push(p[0],p[1],p[2]);
   if(q.dir)push(p[0]+q.dir[0]*0.015,p[1]+q.dir[1]*0.015,p[2]+q.dir[2]*0.015);
  });
  if(!xs.length&&sizeFallback){
   const [bx,by,bw]=sizeFallback;push(-bx/2,-by/2,-bw/2);push(bx/2,by/2,bw/2);
  }
  if(!xs.length)return {x0:-0.05,x1:0.05,y0:-0.05,y1:0.05,w0:-0.05,w1:0.05,size:[0.1,0.1,0.1]};
  const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys),w0=Math.min(...ws),w1=Math.max(...ws);
  const r4=v=>Math.round(v*1e4)/1e4;
  return {x0,x1,y0,y1,w0,w1,size:[Math.max(0.001,r4(x1-x0)),Math.max(0.001,r4(y1-y0)),Math.max(0.001,r4(w1-w0))]};
 }
 function importFromLegacy(install){
  const r4=v=>Math.round(v*1e4)/1e4;
  const shapes=((install&&install.layout)||{}).shapes||[];
  const out=[];let n=1;
  const base=(s,kind,name)=>{
   const p={id:'p'+(n++),kind,name,color:(s.fill&&s.fill!=='none')?s.fill:(s.stroke||'#9EA3A8'),stroke:s.stroke||'#455A64',pattern:'solid',material:'plastic'};
   if(s.metalness!=null){p.metalness=s.metalness;p.material=s.metalness>=0.5?'metal':'custom'}
   if(s.roughness!=null)p.roughness=s.roughness;
   if(s.opacity!=null)p.opacity=s.opacity;
   return p;
  };
  if(!shapes.length&&install&&install.size){
   const [bx,by,bw]=install.size;
   const off=install.shape==='box'?-bw/2:0;
   out.push({id:'p1',kind:'box',name:'Körper',pos:[0,0,r4(off)],rot:[0,0,0],size:[r4(bx),r4(by),r4(bw)],color:'#9EA3A8',stroke:'#455A64',pattern:'solid',material:'plastic'});
  }
  shapes.forEach(s=>{
   const z=s.z||0;
   if(s.kind==='rect'){
    const w=s.w||0.02,h=s.h||0.02,d=s.d||Math.min(w,h);
    if(s.cyl){
     const ax=s.cyl,len=ax==='x'?w:ax==='y'?h:d,rad=(ax==='x'?h:ax==='y'?w:Math.min(w,h))/2;
     if(s.r_top!=null||s.r_bot!=null){
      out.push(Object.assign(base(s,'cone','Kegel'),{pos:[r4(s.x||0),r4(s.y||0),r4(z)],rot:[0,0,0],axis:ax,r_bottom:r4(s.r_bot??rad),r_top:r4(s.r_top??rad),h:r4(len),arc_start:0,arc_angle:360}));
     }else{
      out.push(Object.assign(base(s,'cylinder','Zylinder'),{pos:[r4(s.x||0),r4(s.y||0),r4(z)],rot:[0,0,0],axis:ax,r:r4(rad),h:r4(len),arc_start:0,arc_angle:360,cut_start:0,cut_end:0}));
     }
    }else{
     out.push(Object.assign(base(s,'box','Quader'),{pos:[r4(s.x||0),r4(s.y||0),r4(z)],rot:[0,0,0],size:[r4(w),r4(h),r4(d)]}));
    }
   }else if(s.kind==='circle'){
    const r=s.r||0.01,d=s.d||0.012;
    if(s.axis==='sphere'){
     out.push(Object.assign(base(s,'sphere','Kugel'),{pos:[r4(s.x||0),r4(s.y||0),r4(z)],rot:[0,0,0],r:r4(r),phi_start:0,phi_length:360,theta_start:0,theta_length:180}));
    }else{
     out.push(Object.assign(base(s,'cylinder','Scheibe'),{pos:[r4(s.x||0),r4(s.y||0),r4(z)],rot:[0,0,0],axis:s.axis||'w',r:r4(r),h:r4(d),arc_start:0,arc_angle:360,cut_start:0,cut_end:0}));
    }
   }else if(s.kind==='line'){
    out.push(Object.assign(base(s,'tube','Strebe'),{points:[[r4(s.x||0),r4(s.y||0),r4(z)],[r4(s.x2??s.x??0),r4(s.y2??s.y??0),r4(s.z2??z)]],r:r4(s.r||0.005),smooth:false,closed:false}));
   }else if(s.kind==='cable'){
    out.push(Object.assign(base(s,'tube','Kabel'),{from:s.from,to:s.to,points:(s.points||[]).map(q=>[r4(q[0]),r4(q[1]),r4(z)]),r:r4((s.width||0.008)/2),smooth:true,closed:false}));
   }else if(s.kind==='text'&&s.text){
    out.push(Object.assign(base(s,'text','Text'),{pos:[r4(s.x||0),r4(s.y||0),r4(z+0.002)],rot:[0,0,0],face:'front',text:s.text,font_size:r4(s.size||0.015),color:s.stroke||'#111827'}));
   }
  });
  return {version:1,active:true,primitives:out};
 }

 return {
  VIEWS,VIEW_ORDER,PRIMITIVE_LABELS,PATTERNS,MATERIAL_PRESETS,
  isActive,resolveMatProps,makeMeshData,buildThreeGroup,addPartMeshes,
  isEmitterPrimitive,kelvinToHex,resolveLightHex,applyLightState,
  projectPt,unprojectDelta,projectPrimitive,drawProjected2d,drawWallPart2d,
  computeBounds,importFromLegacy,tubeControlPoints,resolvePortPos
 };
})();
