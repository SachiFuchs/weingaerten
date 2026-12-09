// Installed parts (Einbauteile) in /haus3d: pipe legs as cylinders, boxes and inserts as flat boxes, panels with
// catalog layout shapes (board, Pressfenster, 3D heating pipes, type label), ports as small spheres.
// window.Parts3d.build(THREE, group, pick, inst, trade, opts) adds meshes (optionally filtered by trade / storey);
// tip(u) returns tooltip lines for kinds ip_*.
window.Parts3d=(function(){
 const PORT={open:'#E53935',connected:'#2E7D32',open_ok:'#1C69D4',transfer:'#1C69D4'};
 const STATUS_DE={open:'offen',connected:'verbunden',open_ok:'bewusst offen',transfer:'Übergabe'};
 const TRANSFER_DE={beside:'Nachbarraum',above:'Geschoss oben',below:'Geschoss unten'};
 const v3=(T,p)=>new T.Vector3(p[0],p[2],p[1]);
 const m2=t=>t.toFixed(2).replace('.',',')+' m';
 const labelTexCache=new Map();
 function mat(T,color,opacity){return new T.MeshStandardMaterial({color,roughness:0.5,metalness:0.05,transparent:opacity<1,opacity,depthWrite:opacity>=1})}
 function worldPt(p,lx,ly,lw){const o=p.origin,ax=p.axes;
  return [o[0]+lx*ax.x[0]+ly*ax.y[0]+lw*ax.w[0],o[1]+lx*ax.x[1]+ly*ax.y[1]+lw*ax.w[1],o[2]+lx*ax.x[2]+ly*ax.y[2]+lw*ax.w[2]]}
 function portW(p,id,fallback){const q=(p.ports||[]).find(x=>x.id===id);if(!q||!q.position)return fallback;
  const o=p.origin,w=p.axes.w;return (q.position[0]-o[0])*w[0]+(q.position[1]-o[1])*w[1]+(q.position[2]-o[2])*w[2]}
 function labelTex(T,text,color){const key=text+'|'+color;if(labelTexCache.has(key))return labelTexCache.get(key);
  const aspect=Math.max(1,text.length*0.72),h=128,w=Math.round(h*aspect);
  const c=document.createElement('canvas');c.width=w;c.height=h;const ctx=c.getContext('2d');
  ctx.font='bold 96px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';
  ctx.lineJoin='round';ctx.lineWidth=12;ctx.strokeStyle='rgba(255,255,255,0.8)';ctx.strokeText(text,w/2,h/2+4);
  ctx.fillStyle=color;ctx.fillText(text,w/2,h/2+4);
  const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;
  const out={tex,aspect};labelTexCache.set(key,out);return out}
 function cylinder(T,a,b,radius,color){const A=v3(T,a),B=v3(T,b),len=A.distanceTo(B);if(len<1e-4)return null;
  const m=new T.Mesh(new T.CylinderGeometry(radius,radius,len,18,1,false),mat(T,color,1));
  m.position.copy(A).add(B).multiplyScalar(0.5);m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),B.clone().sub(A).normalize());return m}
 function add(group,pick,m,data){if(!m)return;m.userData=data;group.add(m);pick.push(m)}
 function partBasis(T,ax){const X=v3(T,ax.x).normalize(),Y=v3(T,ax.y).normalize();return new T.Matrix4().makeBasis(X,Y,X.clone().cross(Y))}
 // box along the part axes: x width, y height, w depth (the body lies behind the front face for boxes)
 function body(T,p,opts,shapes){const [w,h,d]=p.size||[0.07,0.07,0.04];const ax=p.axes;
  const isPanel=p.shape==='panel';
  const mainRect=isPanel&&(shapes||[]).find(s=>s.kind==='rect'&&Math.abs((s.w||0)-w)<0.01&&Math.abs((s.h||0)-h)<0.01);
  const fillCol=(mainRect&&mainRect.fill&&mainRect.fill!=='none')?mainRect.fill:p.color;
  const op=isPanel?(opts&&opts.transparent?0.3:1):p.shape==='box'?0.85:1;
  const geo=new T.BoxGeometry(w,h,d);
  const m=new T.Mesh(geo,mat(T,fillCol,op));
  // the plan -> scene swap of y and z mirrors, so the third axis is rebuilt as a cross product (box is symmetric)
  m.quaternion.setFromRotationMatrix(partBasis(T,ax));
  const off=p.shape==='box'?-d/2:d/2;m.position.copy(v3(T,p.origin.map((c,i)=>c+ax.w[i]*off)));
  return {mesh:m,stroke:mainRect&&mainRect.stroke}}
 function addPanelShapes(T,group,pick,p,shapes,opts){const [w,h,d]=p.size||[0.07,0.07,0.04];const op=!!(opts&&opts.transparent);
  const basis=partBasis(T,p.axes),W=v3(T,p.axes.w).normalize(),Y=v3(T,p.axes.y).normalize();
  shapes.forEach(s=>{
   if(s.kind==='rect'){
    if(Math.abs((s.w||0)-w)<0.01&&Math.abs((s.h||0)-h)<0.01)return;
    const geo=new T.BoxGeometry(s.w||0.05,s.h||0.05,0.0014);
    const m=new T.Mesh(geo,mat(T,s.fill&&s.fill!=='none'?s.fill:'#EFEBE9',op?0.55:0.95));
    m.quaternion.setFromRotationMatrix(basis);m.position.copy(v3(T,worldPt(p,s.x||0,s.y||0,d+0.0007)));
    group.add(m);
    if(s.stroke){const e=new T.LineSegments(new T.EdgesGeometry(geo),new T.LineBasicMaterial({color:s.stroke,transparent:true,opacity:0.7}));
     e.quaternion.copy(m.quaternion);e.position.copy(m.position);group.add(e)}}
   else if(s.kind==='cable'){
    const ends=s.ends||[],raw=ends.length===2?[ends[0],...(s.points||[]),ends[1]]:(s.points||[]);
    if(raw.length<2)return;
    const lw=portW(p,s.from,d-0.01),pts3=[];
    raw.forEach(([lx,ly])=>{const pt=v3(T,worldPt(p,lx,ly,lw));if(!pts3.length||pts3[pts3.length-1].distanceToSquared(pt)>1e-10)pts3.push(pt)});
    if(pts3.length<2)return;
    const curve=new T.CatmullRomCurve3(pts3);
    const segs=Math.min(Math.max(pts3.length,48),260),rad=(s.width||0.0116)/2;
    const m=new T.Mesh(new T.TubeGeometry(curve,segs,rad,6,false),mat(T,s.stroke||'#D84315',1));
    add(group,pick,m,{kind:'ip_part',p})}
   else if(s.kind==='text'&&s.text){
    const {tex,aspect}=labelTex(T,String(s.text),s.stroke||'#2E7D32');
    const sz=s.size||0.14;
    const worldUp=new T.Vector3(0,1,0),up=worldUp.clone().addScaledVector(W,-worldUp.dot(W));
    if(up.lengthSq()<1e-6)up.copy(Y);up.normalize();
    const right=up.clone().cross(W).normalize();
    const m=new T.Mesh(new T.PlaneGeometry(sz*aspect,sz),new T.MeshBasicMaterial({map:tex,transparent:true,alphaTest:0.08,depthWrite:false,side:T.DoubleSide}));
    m.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(right,up,W));
    m.position.copy(v3(T,worldPt(p,s.x||0,s.y||0,d+0.002)));
    group.add(m)}})}
 function build(T,group,pick,inst,trade,opts){if(!inst||!inst.parts)return;
  const o=opts||{},tradeOf=o.tradeOf||(p=>p.trade),shown=o.shown;
  const catByRef=new Map((inst.catalog||[]).map(c=>[c.ref,c]));
  const parts=inst.parts.filter(p=>(!trade||tradeOf(p)===trade)&&(!shown||!p.storey||shown(p.storey)));
  parts.forEach(p=>{const r=(p.outer_diameter||0.02)/2;
   const layout=p.layout||(catByRef.get(p.component)||{}).layout,shapes=(layout&&layout.shapes)||[];
   if(p.shape==='box'||p.shape==='insert'||p.shape==='panel'){
    const b=body(T,p,o,shapes);add(group,pick,b.mesh,{kind:'ip_part',p});
    if(p.shape==='panel'){
     const edge=new T.LineSegments(new T.EdgesGeometry(b.mesh.geometry),new T.LineBasicMaterial({color:b.stroke||'#6D4C41',transparent:true,opacity:0.55}));
     edge.quaternion.copy(b.mesh.quaternion);edge.position.copy(b.mesh.position);group.add(edge);
     if(shapes.length)addPanelShapes(T,group,pick,p,shapes,o)}}
   p.legs.forEach(([a,b])=>add(group,pick,cylinder(T,a,b,r,p.color),{kind:'ip_part',p}));
   // socket ends (Muffe) thicker: shows the flow direction of HT pipes (socket upstream)
   p.ports.forEach(q=>{if(q.gender!=='socket')return;const leg=p.legs.find(l=>l.some(x=>Math.hypot(x[0]-q.position[0],x[1]-q.position[1],x[2]-q.position[2])<1e-6));if(!leg)return;
    const o2=Math.hypot(leg[0][0]-q.position[0],leg[0][1]-q.position[1],leg[0][2]-q.position[2])<1e-6?leg[1]:leg[0];
    const len=Math.hypot(o2[0]-q.position[0],o2[1]-q.position[1],o2[2]-q.position[2]);if(len<1e-6)return;const k=Math.min(3*r,len/2)/len;
    add(group,pick,cylinder(T,q.position,q.position.map((v,i)=>v+(o2[i]-v)*k),r*1.35,p.color),{kind:'ip_part',p})});
   if(p.shape==='valve'){const s=new T.Mesh(new T.SphereGeometry(r*1.8,16,12),mat(T,'#C62828',1));s.position.copy(v3(T,p.origin));add(group,pick,s,{kind:'ip_part',p})}
   p.ports.forEach(q=>{const s=new T.Mesh(new T.SphereGeometry(Math.max(0.008,r*0.6),12,8),mat(T,PORT[q.status],1));
    s.position.copy(v3(T,q.position));add(group,pick,s,{kind:'ip_port',p,q})})})}
 function tip(u){const p=u.p,est=p.estimated?' (geschätzt)':'';
  const lines=[(p.component_name||p.component)+est,'Teil '+p.id+(p.wall_name?' – '+p.wall_name:'')];
  if(p.length!=null)lines.push('Länge '+m2(p.length));
  if(u.kind==='ip_port'){const q=u.q;lines.push('Anschluss '+q.id+': '+STATUS_DE[q.status]+(q.transfer?' ('+TRANSFER_DE[q.transfer]+')':''),
   q.connected_to?'an '+q.connected_to:q.line.toUpperCase()+' DN '+q.dn);return [lines,PORT[q.status]]}
  const open=p.ports.filter(q=>q.status==='open').length;if(open)lines.push(open+' offene Anschlüsse');
  return [lines,p.color]}
 // catalog ref of the TGA component behind a pick (tooltip link)
 return {build,tip,KINDS:['ip_part','ip_port'],COMP_OF:{ip_part:u=>u.p.component,ip_port:u=>u.p.component}}})();
