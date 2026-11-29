// Balcony and stair railings (Geländer, incl. wrought-iron scrollwork) in /haus3d.
// window.Railing3d.build(THREE, group, pick, storeys, prism, shown, opt) adds meshes; tip(u) returns tooltip lines.
window.Railing3d=(function(){
 const cm=t=>(t*100).toFixed(1).replace('.0','').replace('.',',')+' cm';
 let mnameFn=r=>r||'–';
 function tubeGeo(T,pts,radius,seg){
  const curve=new T.CatmullRomCurve3(pts.map(([x,y])=>new T.Vector3(x,y,0)));
  return new T.TubeGeometry(curve,seg||20,radius,6,false);
 }
 function buildLargeScrollGeos(T){
  const geos=[];
  // four symmetric C/S volutes radiating from the center bar
  const q=[[0,0.08],[0.18,0.28],[0.45,0.46],[0.47,0.30],[0.30,0.18],[0.18,0.27],[0.27,0.34]];
  [1,-1].forEach(sx=>[1,-1].forEach(sy=>{
   geos.push(tubeGeo(T,q.map(([x,y])=>[x*sx,y*sy]),0.018,22));
  }));
  // two center forge-collar bands
  [-0.07,0.07].forEach(y=>{
   const b=new T.BoxGeometry(0.16,0.032,0.024);b.translate(0,y,0);geos.push(b);
  });
  return geos;
 }
 function buildSmallScrollGeos(T){
  const geos=[];
  // paired upper and lower C-scrolls flanking the baluster bar
  const c1=[[0,0.09],[0.30,0.20],[0.46,0.36],[0.30,0.48],[0.14,0.38],[0.24,0.28]];
  [1,-1].forEach(sx=>[1,-1].forEach(sy=>{
   geos.push(tubeGeo(T,c1.map(([x,y])=>[x*sx,y*sy]),0.035,16));
  }));
  const collar=new T.BoxGeometry(0.24,0.06,0.028);geos.push(collar);
  return geos;
 }
 function build(T,group,pick,storeys,prism,shown,opt){
  if(opt.mname)mnameFn=opt.mname;
  const op=opt.transparent?0.3:1;
  const edgeMat=new T.LineBasicMaterial({color:'#A8AEB5',transparent:true,opacity:0.35});
  let largeGeos=null,smallGeos=null;
  storeys.filter(s=>shown(s.id)).forEach(s=>(s.railings||[]).forEach(r=>{
   const mat=new T.MeshStandardMaterial({
    color:r.color||opt.col(r.material),roughness:0.45,metalness:0.15,
    transparent:opt.transparent,opacity:op
   });
   (r.parts||[]).forEach(p=>{
    const geo=prism(p.footprint,p.z0,p.z1-p.z0);
    const m=new T.Mesh(geo,mat);
    m.castShadow=!opt.transparent;m.receiveShadow=true;
    m.userData={kind:'railing',r,p};group.add(m);pick.push(m);
    if(p.kind==='handrail'||p.kind==='bottom_rail'||p.kind==='post'){
     group.add(new T.LineSegments(new T.EdgesGeometry(geo),edgeMat));
    }
   });
   (r.ornaments||[]).forEach(o=>{
    if(o.kind==='scroll_large'&&!largeGeos)largeGeos=buildLargeScrollGeos(T);
    if(o.kind==='scroll_small'&&!smallGeos)smallGeos=buildSmallScrollGeos(T);
    const geos=o.kind==='scroll_large'?largeGeos:smallGeos;
    const og=new T.Group();
    og.position.set(o.center[0],o.center[2],o.center[1]);
    og.rotation.y=-Math.atan2(o.direction[1],o.direction[0]);
    og.scale.set(o.width,o.height,1);
    geos.forEach(geo=>{
     const m=new T.Mesh(geo,mat);
     m.castShadow=!opt.transparent;m.receiveShadow=true;
     m.userData={kind:'railing',r,p:o};og.add(m);pick.push(m);
    });
    group.add(og);
   });
  }));
 }
 function tip(u){
  const r=u.r,p=u.p;
  const lines=[(r.name||r.id)+(r.estimated?' (geschätzt)':''),
   (p?p.name+': ':'')+mnameFn(r.material)];
  if(r.paint)lines.push('Lack: '+mnameFn(r.paint));
  lines.push('Höhe '+cm(r.height)+', Länge '+r.length.toFixed(2).replace('.',',')+' m');
  return [lines,r.color];
 }
 return {build,tip,KINDS:['railing'],MAT_OF:{railing:u=>u.r.material}};
})();
