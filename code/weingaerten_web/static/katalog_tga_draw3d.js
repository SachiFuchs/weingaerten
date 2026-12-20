// Katalog – TGA: 3D-Modellierungs-Editor mit 6-Ansichten-Würfelnetz (oben / links-vorne-rechts-hinten / unten)
// + ausklappbarer 3D-Vorschau (Three.js) + 8 Basiselementen + 3D-Anschlusspunkten + Farbe/Muster/Material.
const KatTgaDraw3d=window.KatTgaDraw3d=(()=>{
 const NS='http://www.w3.org/2000/svg';
 const TOOLS={
  select:'Auswahl',box:'Quader',cylinder:'Zylinder',cone:'Kegel',ring:'Ring',
  sphere:'Kugel',tube:'Rohr/Kabel',prism:'Prisma',text:'Text',port:'Anschluss'
 };
 const DIRS={'-1,0,0':'links','1,0,0':'rechts','0,1,0':'oben','0,-1,0':'unten','0,0,1':'vorne (aus Wand)','0,0,-1':'hinten (in Wand)'};
 const ANGLE={'':'Standard (Leitung beliebig, sonst rechtwinklig)',right:'nur rechtwinklig',any:'beliebiger Winkel'};
 const LINES={ht:'HT',kg:'KG',ppr:'PP-R',alu_composite:'Alu-Verbund',conduit:'Leerrohr',insert:'Einsatz',power:'Kabelende',schuko:'Schuko',e27:'E27',gu10:'GU10',thread:'Gewinde',metal:'Metall',other:'Sonstige'};
 const GEND={spigot:'Spitzende',socket:'Muffe',any:'beliebig'};
 const FACES={front:'Vorne',back:'Hinten',top:'Oben',bottom:'Unten',left:'Links',right:'Rechts'};
 const AXES={x:'X (Breite)',y:'Y (Höhe)',w:'W (Tiefe)'};
 const AX_IDX={x:0,y:1,w:2};
 const AX_NAME=['x','y','w'];
 const r4=v=>Math.round(v*1e4)/1e4;
 const mm=v=>v==null?'':String(Math.round(v*10000)/10).replace('.',',');
 const fromMm=s=>{const t=String(s).trim().replace(',','.');return t===''?null:+t/1000};
 const sv=(tag,a)=>{const e=document.createElementNS(NS,tag);for(const k in a||{})if(a[k]!=null)e.setAttribute(k,a[k]);return e};
 const axisInfo=vec=>{for(let i=0;i<3;i++)if(Math.abs(vec[i])>0.5)return {idx:i,sign:vec[i]>0?1:-1};return {idx:0,sign:1}};
 const pipeLen=e=>{const s=((e||st.e)&&((e||st.e).cut||((e||st.e).install||{}).stretch))||{};return s.default_length||s.max_length||0};

 let st={};
 let keysOn=false;
 const view3dHost=document.createElement('div');
 view3dHost.className='m3d-3dcanvas';

 function model(){
  const l=st.e.install.layout=st.e.install.layout||{};
  if(!l.model3d)l.model3d={version:1,active:true,primitives:[]};
  l.model3d.primitives=l.model3d.primitives||[];
  return l.model3d;
 }
 function prims(){return model().primitives}
 function nextId(){
  const used=new Set(prims().map(p=>p.id));let n=prims().length+1;
  while(used.has('p'+n))n++;return 'p'+n;
 }
 function snapV(v){const s=st.snap||0.001;return r4(Math.round(v/s)*s)}
 function pushUndo(){
  const snap=JSON.stringify({model3d:st.e.install.layout&&st.e.install.layout.model3d,ports:st.e.install.ports,size:st.e.install.size});
  if(st.undo.length&&st.undo[st.undo.length-1]===snap)return;
  st.undo.push(snap);if(st.undo.length>50)st.undo.shift();st.redo=[];
 }
 function restoreSnap(json){
  const d=JSON.parse(json);
  const l=st.e.install.layout=st.e.install.layout||{};
  if(d.model3d)l.model3d=d.model3d;else delete l.model3d;
  if(d.ports)st.e.install.ports=d.ports;
  if(d.size)st.e.install.size=d.size;
  st.pick=null;st.onChange();draw();
 }
 function undo(){
  if(!st.editable||!st.undo.length)return;
  const cur=JSON.stringify({model3d:st.e.install.layout&&st.e.install.layout.model3d,ports:st.e.install.ports,size:st.e.install.size});
  st.redo.push(cur);restoreSnap(st.undo.pop());
 }
 function redo(){
  if(!st.editable||!st.redo.length)return;
  const cur=JSON.stringify({model3d:st.e.install.layout&&st.e.install.layout.model3d,ports:st.e.install.ports,size:st.e.install.size});
  st.undo.push(cur);restoreSnap(st.redo.pop());
 }
 function changed(){st.onChange()}

 function bindKeys(){
  if(keysOn)return;keysOn=true;
  document.addEventListener('keydown',ev=>{
   if(!st.box||!st.box.isConnected||!st.active)return;
   const a=document.activeElement;if(a&&/INPUT|SELECT|TEXTAREA/.test(a.tagName))return;
   if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='z'){ev.preventDefault();if(ev.shiftKey)redo();else undo();return}
   if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='y'){ev.preventDefault();redo();return}
   if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='d'&&st.editable&&st.pick&&st.pick.t==='prim'){ev.preventDefault();duplicatePrim(st.pick.i);return}
   if(ev.key==='Escape'){
    if(st.focusView){st.focusView=null;draw();return}
    if(st.expand3d){st.expand3d=false;draw();return}
    if(st.fullscreen){st.fullscreen=false;draw();return}
    st.pick=null;st.tubeFrom=null;st.tool='select';draw();return;
   }
   if(!st.editable||!st.pick)return;
   if(ev.key==='Delete'||ev.key==='Backspace'){ev.preventDefault();removeSelected();return}
   const dir={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[ev.key];
   if(!dir)return;ev.preventDefault();
   const step=ev.shiftKey?Math.max(0.01,st.snap*10):st.snap;
   const vd=TgaModel3dGeom.VIEWS[st.activeView||'front'];
   const d3=TgaModel3dGeom.unprojectDelta(dir[0]*step,dir[1]*step,vd);
   pushUndo();applyDelta3d(d3,captureSel());changed();draw();
  });
 }

 // --- selection state snapshot / move / duplicate / mirror / delete ------------------------------------------------
 function captureSel(){
  const pk=st.pick;if(!pk)return null;
  if(pk.t==='port')return st.e.install.ports[pk.i].pos.slice();
  const f=prims()[pk.i];if(!f)return null;
  if(pk.t==='bend')return f.points[pk.j].slice();
  return {pos:(f.pos||[0,0,0]).slice(),points:(f.points||[]).map(q=>q.slice())};
 }
 function applyDelta3d(d3,orig){
  const pk=st.pick;if(!pk||!orig)return;
  if(pk.t==='port'){const q=st.e.install.ports[pk.i];q.pos=[r4(orig[0]+d3[0]),r4(orig[1]+d3[1]),r4(orig[2]+d3[2])];return}
  const f=prims()[pk.i];if(!f)return;
  if(pk.t==='bend'){f.points[pk.j]=[r4(orig[0]+d3[0]),r4(orig[1]+d3[1]),r4(orig[2]+d3[2])];return}
  if(f.kind==='tube'){f.points=orig.points.map(q=>[r4(q[0]+d3[0]),r4(q[1]+d3[1]),r4(q[2]+d3[2])]);return}
  f.pos=[r4(orig.pos[0]+d3[0]),r4(orig.pos[1]+d3[1]),r4(orig.pos[2]+d3[2])];
 }
 function removeSelected(){
  const pk=st.pick;if(!pk)return;
  pushUndo();
  if(pk.t==='prim'){prims().splice(pk.i,1);st.pick=null}
  else if(pk.t==='bend'){prims()[pk.i].points.splice(pk.j,1);st.pick={t:'prim',i:pk.i}}
  else if(pk.t==='port'){
   const ps=st.e.install.ports;if(ps.length<2)return;
   const id=ps[pk.i].id;
   ps.splice(pk.i,1);
   prims().forEach(p=>{if(p.kind==='tube'){if(p.from===id)delete p.from;if(p.to===id)delete p.to}});
   st.pick=null;
  }
  changed();draw();
 }
 function duplicatePrim(idx){
  const src=prims()[idx];if(!src)return;
  pushUndo();
  const cp=JSON.parse(JSON.stringify(src));
  cp.id=nextId();cp.name=(src.name||TgaModel3dGeom.PRIMITIVE_LABELS[src.kind]||src.kind)+' Kopie';
  if(cp.kind==='tube')cp.points=(cp.points||[]).map(q=>[r4(q[0]+0.01),r4(q[1]),r4(q[2])]);
  else cp.pos=[r4((cp.pos||[0,0,0])[0]+0.01),r4((cp.pos||[0,0,0])[1]),r4((cp.pos||[0,0,0])[2])];
  prims().push(cp);st.pick={t:'prim',i:prims().length-1};changed();draw();
 }
 function mirrorPrim(idx,axIdx){
  const src=prims()[idx];if(!src)return;
  pushUndo();
  const cp=JSON.parse(JSON.stringify(src));
  cp.id=nextId();cp.name=(src.name||TgaModel3dGeom.PRIMITIVE_LABELS[src.kind]||src.kind)+' ('+AX_NAME[axIdx].toUpperCase()+'-Spiegel)';
  if(cp.kind==='tube'){
   delete cp.from;delete cp.to;
   const pts=TgaModel3dGeom.tubeControlPoints(src,st.e.install.ports,pipeLen(st.e));
   cp.points=pts.map(q=>{const n=q.slice();n[axIdx]=r4(-n[axIdx]);return n});
  }else{
   const p=(cp.pos||[0,0,0]).slice();p[axIdx]=r4(-p[axIdx]);cp.pos=p;
   const rot=(cp.rot||[0,0,0]).slice();
   for(let k=0;k<3;k++)if(k!==axIdx)rot[k]=r4(-rot[k]);
   cp.rot=rot;
   if(cp.kind==='cylinder'){const cs=cp.cut_start||0,ce=cp.cut_end||0;if(AX_IDX[cp.axis||'w']===axIdx){cp.cut_start=-ce;cp.cut_end=-cs}}
  }
  prims().push(cp);st.pick={t:'prim',i:prims().length-1};changed();draw();
 }
 function autoSize(){
  const b=TgaModel3dGeom.computeBounds(model(),st.e.install.ports,st.e.install.size,pipeLen(st.e));
  pushUndo();st.e.install.size=b.size.slice();changed();draw();
 }
 function importLegacy(){
  if(prims().length&&!confirm('Bisherige 2D-Formen als 3D-Elemente hinzufügen (bestehende 3D-Elemente bleiben)?'))return;
  pushUndo();
  const imp=TgaModel3dGeom.importFromLegacy(st.e.install);
  imp.primitives.forEach(p=>{p.id=nextId();prims().push(p)});
  st.pick=prims().length?{t:'prim',i:prims().length-1}:null;
  changed();fitZoom();draw();
 }

 // --- synchronized view extent & zoom ------------------------------------------------------------------------------
 function modelBounds(){
  const b=TgaModel3dGeom.computeBounds(model(),st.e.install.ports,st.e.install.size,pipeLen(st.e));
  const half=Math.max(0.06,Math.abs(b.x0),Math.abs(b.x1),Math.abs(b.y0),Math.abs(b.y1),Math.abs(b.w0),Math.abs(b.w1));
  return {cx:0,cy:0,cw:0,half:half*1.28,raw:b};
 }
 function fitZoom(){
  const mb=modelBounds();
  st.half=mb.half;
  st.pan={x:(mb.raw.x0+mb.raw.x1)/2,y:(mb.raw.y0+mb.raw.y1)/2,w:(mb.raw.w0+mb.raw.w1)/2};
 }
 function viewWindow(vd){
  const h=st.dragHalf||st.half||0.12;
  const c=st.pan||{x:0,y:0,w:0};
  const cu=TgaModel3dGeom.projectPt([c.x,c.y,c.w],vd);
  return {u0:cu[0]-h,u1:cu[0]+h,v0:cu[1]-h,v1:cu[1]+h,span:h*2};
 }

 // --- handles per primitive in a given view ------------------------------------------------------------------------
 function primHandles(prim,vd){
  if(!st.editable)return [];
  const hs=[],uAx=axisInfo(vd.u),vAx=axisInfo(vd.v),dAx=axisInfo(vd.d);
  const pos=prim.pos||[0,0,0],rot=prim.rot||[0,0,0];
  const unrot=Math.abs(rot[0]||0)<1e-3&&Math.abs(rot[1]||0)<1e-3&&Math.abs(rot[2]||0)<1e-3;
  const [cu,cv]=TgaModel3dGeom.projectPt(pos,vd);

  if(prim.kind==='box'){
   const sz=prim.size||[0.05,0.05,0.04];
   if(unrot){
    const hu=sz[uAx.idx]/2,hv=sz[vAx.idx]/2;
    [[-1,-1],[1,-1],[1,1],[-1,1]].forEach(([su,sv])=>hs.push({u:cu+su*hu,v:cv+sv*hv,type:'boxCorner',su,sv,uAx,vAx,cursor:'nwse-resize'}));
   }else{
    const pr=TgaModel3dGeom.projectPrimitive(prim,vd,st.e.install.ports,pipeLen(st.e));
    if(pr)hs.push({u:pr.bbox[2],v:pr.bbox[3],type:'boxScale',cursor:'nwse-resize'});
   }
   return hs;
  }
  if(prim.kind==='cylinder'||prim.kind==='cone'||prim.kind==='ring'||prim.kind==='prism'){
   const pAx=AX_IDX[prim.axis||'w'];
   const h=(prim.h||0.04)/2;
   const r=prim.kind==='ring'?(prim.r_outer||0.03):prim.kind==='cone'?Math.max(prim.r_bottom||0,prim.r_top||0):(prim.r||0.02);
   if(unrot){
    if(pAx===dAx.idx){
     // looking along the axis -> radial handles
     if(prim.kind==='ring'){
      hs.push({u:cu+(prim.r_outer||0.03),v:cv,type:'rOuter',cursor:'ew-resize'});
      hs.push({u:cu,v:cv+(prim.r_inner||0.01),type:'rInner',cursor:'ns-resize',round:true});
     }else if(prim.kind==='cone'){
      hs.push({u:cu+(prim.r_bottom||0.02),v:cv,type:'rBot',cursor:'ew-resize'});
      hs.push({u:cu,v:cv+(prim.r_top||0.01),type:'rTop',cursor:'ns-resize',round:true});
     }else{
      hs.push({u:cu+r,v:cv,type:'radius',cursor:'ew-resize'});
     }
    }else if(pAx===uAx.idx){
     // axis horizontal in this view
     const s=uAx.sign;
     if(!(prim.kind==='ring'&&(prim.profile||'flat')==='round')){
      hs.push({u:cu+h*s,v:cv,type:'lenEnd',side:1,pAx,uAx,vAx,axisInView:'u',cursor:'ew-resize'});
      hs.push({u:cu-h*s,v:cv,type:'lenEnd',side:-1,pAx,uAx,vAx,axisInView:'u',cursor:'ew-resize'});
     }
     if(prim.kind==='cone'){
      hs.push({u:cu-h*s,v:cv+(prim.r_bottom||0),type:'rBot',cursor:'ns-resize',round:true});
      hs.push({u:cu+h*s,v:cv+(prim.r_top||0),type:'rTop',cursor:'ns-resize',round:true});
     }else if(prim.kind==='ring'){
      hs.push({u:cu,v:cv+(prim.r_outer||0.03),type:'rOuter',cursor:'ns-resize'});
     }else{
      hs.push({u:cu,v:cv+r,type:'radius',cursor:'ns-resize'});
     }
    }else if(pAx===vAx.idx){
     // axis vertical in this view
     const s=vAx.sign;
     if(!(prim.kind==='ring'&&(prim.profile||'flat')==='round')){
      hs.push({u:cu,v:cv+h*s,type:'lenEnd',side:1,pAx,uAx,vAx,axisInView:'v',cursor:'ns-resize'});
      hs.push({u:cu,v:cv-h*s,type:'lenEnd',side:-1,pAx,uAx,vAx,axisInView:'v',cursor:'ns-resize'});
     }
     if(prim.kind==='cone'){
      hs.push({u:cu+(prim.r_bottom||0),v:cv-h*s,type:'rBot',cursor:'ew-resize',round:true});
      hs.push({u:cu+(prim.r_top||0),v:cv+h*s,type:'rTop',cursor:'ew-resize',round:true});
     }else if(prim.kind==='ring'){
      hs.push({u:cu+(prim.r_outer||0.03),v:cv,type:'rOuter',cursor:'ew-resize'});
     }else{
      hs.push({u:cu+r,v:cv,type:'radius',cursor:'ew-resize'});
     }
    }
   }
   return hs;
  }
  if(prim.kind==='sphere'){
   hs.push({u:cu+(prim.r||0.025),v:cv,type:'radius',cursor:'ew-resize'});
   return hs;
  }
  return hs;
 }

 // --- SVG rendering of one orthographic view -----------------------------------------------------------------------
 function renderOrthoSvg(vd){
  const win=viewWindow(vd),W=win.span,H=win.span;
  const svg=sv('svg',{class:'m3d-svg',viewBox:[win.u0,-win.v1,W,H].join(' '),preserveAspectRatio:'xMidYMid meet'});
  const defs=sv('defs',{});svg.appendChild(defs);
  const g=sv('g',{transform:'scale(1,-1)'});svg.appendChild(g);
  const pxRef=st.focusView===vd.id?480:210;
  const u=W/pxRef;
  // grid
  const step=W>0.8?0.1:W>0.25?0.05:0.01;
  for(let x=Math.ceil(win.u0/step)*step;x<=win.u1+1e-9;x+=step){
   const maj=Math.abs(Math.round(x*100)%10)===0;
   g.appendChild(sv('line',{x1:x,y1:win.v0,x2:x,y2:win.v1,stroke:maj?'#DCDCDC':'#F0F0F0','stroke-width':0.7*u}));
  }
  for(let y=Math.ceil(win.v0/step)*step;y<=win.v1+1e-9;y+=step){
   const maj=Math.abs(Math.round(y*100)%10)===0;
   g.appendChild(sv('line',{x1:win.u0,y1:y,x2:win.u1,y2:y,stroke:maj?'#DCDCDC':'#F0F0F0','stroke-width':0.7*u}));
  }
  g.append(
   sv('line',{x1:win.u0,y1:0,x2:win.u1,y2:0,stroke:'#BDBDBD','stroke-width':u}),
   sv('line',{x1:0,y1:win.v0,x2:0,y2:win.v1,stroke:'#BDBDBD','stroke-width':u})
  );
  // subtle bounding box of install.size
  const sz=st.e.install.size;
  if(Array.isArray(sz)&&sz.length===3){
   const uAx=axisInfo(vd.u),vAx=axisInfo(vd.v);
   const off=[0,0,st.e.install.shape==='box'?-sz[2]/2:0];
   const [bu,bv]=TgaModel3dGeom.projectPt(off,vd),bw=sz[uAx.idx],bh=sz[vAx.idx];
   g.appendChild(sv('rect',{x:bu-bw/2,y:bv-bh/2,width:bw,height:bh,fill:'none',stroke:'#90A4AE','stroke-dasharray':4*u,'stroke-width':1.1*u}));
  }
  // primitives
  const selPrim=st.pick&&(st.pick.t==='prim'||st.pick.t==='bend')?st.pick.i:-1;
  const projected=TgaModel3dGeom.drawProjected2d(sv,g,defs,model(),st.e.install.ports,vd,{
   selectedIndex:selPrim,xray:st.xray,unit:u,patPrefix:'m3_'+vd.id,pipeLen:pipeLen(st.e),cursor:st.editable?'move':'pointer'
  });
  // selection box & handles
  if(selPrim>=0&&prims()[selPrim]){
   const sp=prims()[selPrim];
   const hitItem=projected.find(it=>it.i===selPrim);
   if(hitItem){
    const [b0,b1,b2,b3]=hitItem.pr.bbox,pad=3*u;
    g.appendChild(sv('rect',{x:b0-pad,y:b1-pad,width:(b2-b0)+pad*2,height:(b3-b1)+pad*2,fill:'none',stroke:'#1C69D4','stroke-width':0.8*u,'stroke-dasharray':3*u,'pointer-events':'none'}));
   }
   const hs=primHandles(sp,vd),hsz=8.5*u;
   hs.forEach((hd,hi)=>{
    if(hd.round)g.appendChild(sv('circle',{cx:hd.u,cy:hd.v,r:hsz*0.65,fill:'#fff',stroke:'#1C69D4','stroke-width':1.4*u,'data-hd':hi,style:'cursor:'+hd.cursor}));
    else g.appendChild(sv('rect',{x:hd.u-hsz/2,y:hd.v-hsz/2,width:hsz,height:hsz,fill:'#fff',stroke:'#1C69D4','stroke-width':1.4*u,'data-hd':hi,style:'cursor:'+hd.cursor}));
   });
   if(sp.kind==='tube'){
    (sp.points||[]).forEach((q,j)=>{
     const [bu,bv]=TgaModel3dGeom.projectPt(q,vd);
     const on=st.pick.t==='bend'&&st.pick.j===j;
     g.appendChild(sv('circle',{cx:bu,cy:bv,r:hsz*0.75,fill:on?'#1C69D4':'#fff',stroke:'#1C69D4','stroke-width':1.4*u,'data-bend':j,style:'cursor:move'}));
    });
   }
  }
  // 3D ports
  const pLen=pipeLen(st.e);
  (st.e.install.ports||[]).forEach((q,i)=>{
   const on=(st.pick&&st.pick.t==='port'&&st.pick.i===i)||st.tubeFrom===q.id;
   const col=on?'#1C69D4':'#C62828';
   const p3=[q.pos[0]+(q.at_length?pLen:0),q.pos[1],q.pos[2]];
   const [pu,pv]=TgaModel3dGeom.projectPt(p3,vd);
   const [du,dv,dd]=TgaModel3dGeom.projectPt(q.dir||[0,0,1],vd);
   const L=16*u,pg=sv('g',{'data-port':i,style:'cursor:'+(st.editable?'move':'pointer')});
   if(Math.hypot(du,dv)>0.05){
    pg.append(
     sv('line',{x1:pu,y1:pv,x2:pu+du*L,y2:pv+dv*L,stroke:col,'stroke-width':1.6*u}),
     sv('circle',{cx:pu+du*L,cy:pv+dv*L,r:2.2*u,fill:col})
    );
   }else{
    pg.append(
     sv('circle',{cx:pu,cy:pv,r:5.5*u,fill:'none',stroke:col,'stroke-width':1.2*u}),
     dd>=0?sv('circle',{cx:pu,cy:pv,r:1.5*u,fill:col}):sv('path',{d:'M'+(pu-3*u)+' '+(pv-3*u)+' L'+(pu+3*u)+' '+(pv+3*u)+' M'+(pu-3*u)+' '+(pv+3*u)+' L'+(pu+3*u)+' '+(pv-3*u),stroke:col,'stroke-width':1.1*u})
    );
   }
   pg.appendChild(sv('circle',{cx:pu,cy:pv,r:3.6*u,fill:col}));
   const lb=sv('text',{x:pu,y:-(pv+8*u),transform:'scale(1,-1)','font-size':9.5*u,fill:col,'text-anchor':'middle','pointer-events':'none'});
   lb.textContent=q.id;pg.appendChild(lb);
   g.appendChild(pg);
  });

  wireViewEvents(svg,vd,u,projected);
  return svg;
 }

 // --- pointer hit-testing & drag interaction per orthographic view ------------------------------------------------
 function svgCoords(svg,ev){
  const ctm=svg.getScreenCTM();if(!ctm)return [0,0];
  const p=svg.createSVGPoint();p.x=ev.clientX;p.y=ev.clientY;
  const q=p.matrixTransform(ctm.inverse());
  return [snapV(q.x),snapV(-q.y)];
 }
 function segDist(x,y,a,b){
  const L=(b[0]-a[0])**2+(b[1]-a[1])**2;
  const t=L?Math.max(0,Math.min(1,((x-a[0])*(b[0]-a[0])+(y-a[1])*(b[1]-a[1]))/L)):0;
  return {d:Math.hypot(a[0]+t*(b[0]-a[0])-x,a[1]+t*(b[1]-a[1])-y),t};
 }
 function hitTestView(uVal,vVal,vd,unit,projected){
  const tol=12*unit,near=(a,b)=>Math.hypot(a-uVal,b-vVal)<=tol;
  const selPrim=st.pick&&(st.pick.t==='prim'||st.pick.t==='bend')?st.pick.i:-1;
  if(selPrim>=0&&prims()[selPrim]){
   const sp=prims()[selPrim];
   const hs=primHandles(sp,vd);
   for(let hi=0;hi<hs.length;hi++)if(near(hs[hi].u,hs[hi].v))return {kind:'handle',hd:hs[hi]};
   if(sp.kind==='tube'){
    const pts=sp.points||[];
    for(let j=0;j<pts.length;j++){const [bu,bv]=TgaModel3dGeom.projectPt(pts[j],vd);if(near(bu,bv))return {kind:'bend',i:selPrim,j}}
   }
  }
  // ports
  const pLen=pipeLen(st.e);
  let bestP=-1,bd=1e9;
  (st.e.install.ports||[]).forEach((q,i)=>{
   const [pu,pv]=TgaModel3dGeom.projectPt([q.pos[0]+(q.at_length?pLen:0),q.pos[1],q.pos[2]],vd);
   const d=Math.hypot(pu-uVal,pv-vVal);if(d<=tol*1.4&&d<bd){bd=d;bestP=i}
  });
  if(bestP>=0)return {kind:'port',i:bestP};
  // primitives (front-most first = reverse painter order)
  for(let k=projected.length-1;k>=0;k--){
   const {prim,i,pr}=projected[k];
   if(pr.kind==='tube'&&pr.center){
    for(let s=0;s<pr.center.length-1;s++)if(segDist(uVal,vVal,pr.center[s],pr.center[s+1]).d<=tol*1.2)return {kind:'prim',i,curve:true};
   }
   const [b0,b1,b2,b3]=pr.bbox;
   if(uVal>=b0-tol&&uVal<=b2+tol&&vVal>=b1-tol&&vVal<=b3+tol)return {kind:'prim',i};
  }
  return null;
 }
 function wireViewEvents(svg,vd,unit,projected){
  svg.addEventListener('wheel',ev=>{
   ev.preventDefault();
   const cur=st.half||0.12;
   st.half=Math.max(0.015,Math.min(4.0,cur*(ev.deltaY<0?0.85:1/0.85)));
   refreshViewsOnly();
  },{passive:false});
  svg.addEventListener('pointermove',ev=>{
   if(!st.coordLbl)return;
   const [uv,vv]=svgCoords(svg,ev);
   st.coordLbl.textContent=vd.label+': '+vd.uLbl+' '+mm(uv)+' mm · '+vd.vLbl+' '+mm(vv)+' mm';
  });
  svg.addEventListener('dblclick',ev=>{
   if(!st.editable||!st.pick)return;
   const [uv,vv]=svgCoords(svg,ev),hit=hitTestView(uv,vv,vd,unit,projected);
   if(hit&&hit.kind==='bend'){ev.preventDefault();pushUndo();prims()[hit.i].points.splice(hit.j,1);st.pick={t:'prim',i:hit.i};changed();draw()}
  });
  svg.addEventListener('pointerdown',ev=>{
   if(ev.button!==0)return;
   ev.preventDefault();st.activeView=vd.id;
   const [u0,v0]=svgCoords(svg,ev),hit=hitTestView(u0,v0,vd,unit,projected);

   // tube tool connecting ports
   if(st.editable&&st.tool==='tube'&&hit&&hit.kind==='port'){
    const pid=st.e.install.ports[hit.i].id;
    if(!st.tubeFrom||st.tubeFrom===pid){st.tubeFrom=pid;draw();return}
    pushUndo();
    prims().push({id:nextId(),kind:'tube',name:'Rohr '+st.tubeFrom+'→'+pid,from:st.tubeFrom,to:pid,points:[],r:0.006,smooth:true,closed:false,color:'#D84315',stroke:'#7F230A',pattern:'solid',material:'plastic'});
    st.tubeFrom=null;st.tool='select';st.pick={t:'prim',i:prims().length-1};changed();draw();return;
   }
   // resize handle drag
   if(hit&&hit.kind==='handle'&&st.editable){
    const sp=prims()[st.pick.i],hd=hit.hd,orig=JSON.parse(JSON.stringify(sp));
    pushUndo();
    runDrag(svg,vd,null,(cu,cv)=>applyHandleDrag(sp,orig,hd,vd,cu,cv));
    return;
   }
   // bend point drag
   if(hit&&hit.kind==='bend'){
    st.pick={t:'bend',i:hit.i,j:hit.j};
    if(!st.editable){draw();return}
    const orig=captureSel();pushUndo();
    runDrag(svg,vd,ev,(cu,cv)=>applyDelta3d(TgaModel3dGeom.unprojectDelta(cu-u0,cv-v0,vd),orig));
    draw();return;
   }
   // select / move existing port or primitive (when select tool OR clicking an existing element)
   if(hit&&(st.tool==='select'||!st.editable)){
    const was=st.pick;
    st.pick=hit.kind==='port'?{t:'port',i:hit.i}:{t:'prim',i:hit.i};
    if(!st.editable){draw();return}
    const sp=st.pick.t==='prim'?prims()[st.pick.i]:null;
    // click on curve of already selected tube -> insert bend point
    if(sp&&sp.kind==='tube'&&hit.curve&&was&&was.i===st.pick.i&&(was.t==='prim'||was.t==='bend')){
     const ctrl=TgaModel3dGeom.tubeControlPoints(sp,st.e.install.ports,pipeLen(st.e));
     let bestIdx=0,bestD=1e9,bestDepth=0;
     for(let s=0;s<ctrl.length-1;s++){
      const a=TgaModel3dGeom.projectPt(ctrl[s],vd),b=TgaModel3dGeom.projectPt(ctrl[s+1],vd);
      const sd=segDist(u0,v0,a,b);
      if(sd.d<bestD){bestD=sd.d;bestIdx=s;bestDepth=a[2]+sd.t*(b[2]-a[2])}
     }
     const insAt=sp.from?bestIdx:bestIdx+1;
     const p3=TgaModel3dGeom.unprojectDelta(u0,v0,vd).map((val,k)=>r4(val+vd.d[k]*bestDepth));
     pushUndo();sp.points=sp.points||[];sp.points.splice(Math.max(0,Math.min(sp.points.length,insAt)),0,p3);
     st.pick={t:'bend',i:st.pick.i,j:Math.max(0,Math.min(sp.points.length-1,insAt))};
     const orig=captureSel();
     runDrag(svg,vd,ev,(cu,cv)=>applyDelta3d(TgaModel3dGeom.unprojectDelta(cu-u0,cv-v0,vd),orig));
     draw();return;
    }
    const orig=captureSel();pushUndo();
    runDrag(svg,vd,ev,(cu,cv)=>applyDelta3d(TgaModel3dGeom.unprojectDelta(cu-u0,cv-v0,vd),orig));
    draw();return;
   }
   if(!st.editable||st.tool==='select'){st.pick=null;draw();return}
   // create new port or primitive
   createWithDrag(svg,vd,u0,v0);
  });
 }

 function applyHandleDrag(sp,orig,hd,vd,cu,cv){
  const minS=0.001;
  if(hd.type==='boxCorner'){
   const uI=hd.uAx.idx,vI=hd.vAx.idx,uS=hd.uAx.sign,vS=hd.vAx.sign;
   const oCu=orig.pos[uI]*uS,oCv=orig.pos[vI]*vS,oHu=orig.size[uI]/2,oHv=orig.size[vI]/2;
   const oppU=oCu-hd.su*oHu,oppV=oCv-hd.sv*oHv;
   const nSu=Math.max(minS,r4((cu-oppU)*hd.su)),nSv=Math.max(minS,r4((cv-oppV)*hd.sv));
   sp.size[uI]=nSu;sp.size[vI]=nSv;
   sp.pos[uI]=r4((oppU+hd.su*nSu/2)*uS);sp.pos[vI]=r4((oppV+hd.sv*nSv/2)*vS);
   return;
  }
  const [pcu,pcv]=TgaModel3dGeom.projectPt(orig.pos||[0,0,0],vd);
  if(hd.type==='radius'){sp.r=Math.max(minS,r4(Math.hypot(cu-pcu,cv-pcv)));return}
  if(hd.type==='rOuter'){
   const rO=Math.max(minS*2,r4(Math.hypot(cu-pcu,cv-pcv)));
   sp.r_outer=rO;if((sp.r_inner||0)>=rO-minS)sp.r_inner=Math.max(0,r4(rO-minS));return;
  }
  if(hd.type==='rInner'){
   const maxIn=Math.max(0,(sp.r_outer||0.03)-minS);
   sp.r_inner=Math.max(0,Math.min(maxIn,r4(Math.hypot(cu-pcu,cv-pcv))));return;
  }
  if(hd.type==='rBot'){const v=Math.max(0,r4(Math.abs(hd.cursor==='ew-resize'?cu-pcu:cv-pcv)));sp.r_bottom=(v+(sp.r_top||0))<minS?minS:v;return}
  if(hd.type==='rTop'){const v=Math.max(0,r4(Math.abs(hd.cursor==='ew-resize'?cu-pcu:cv-pcv)));sp.r_top=(v+(sp.r_bottom||0))<minS?minS:v;return}
  if(hd.type==='lenEnd'){
   const isU=hd.axisInView==='u',ax=isU?hd.uAx:hd.vAx,cur=isU?cu:cv,oC=orig.pos[hd.pAx]*ax.sign,oH=(orig.h||0.04)/2;
   const opp=oC-hd.side*ax.sign*oH,dir=hd.side*ax.sign;
   const nH=Math.max(minS,r4((cur-opp)*dir));
   sp.h=nH;sp.pos[hd.pAx]=r4((opp+dir*nH/2)*ax.sign);
  }
 }

 function createWithDrag(svg,vd,u0,v0){
  const uAx=axisInfo(vd.u),vAx=axisInfo(vd.v),dAx=axisInfo(vd.d);
  const basePos=TgaModel3dGeom.unprojectDelta(u0,v0,vd).map(r4);
  pushUndo();
  if(st.tool==='port'){
   const ps=st.e.install.ports;let n=ps.length+1;while(ps.some(p=>p.id==='p'+n))n++;
   ps.push({id:'p'+n,pos:basePos,dir:vd.d.slice(),line:st.e.install.trade==='electrical'?'conduit':'ht',dn:20,gender:'socket'});
   st.pick={t:'port',i:ps.length-1};changed();draw();return;
  }
  const id=nextId(),axChar=AX_NAME[dAx.idx];
  const common={id,kind:st.tool,name:TgaModel3dGeom.PRIMITIVE_LABELS[st.tool]||st.tool,pos:basePos,rot:[0,0,0],color:'#9EA3A8',stroke:'#455A64',pattern:'solid',material:'plastic'};
  let p;
  if(st.tool==='box')p=Object.assign(common,{size:[0.02,0.02,0.02]});
  else if(st.tool==='cylinder')p=Object.assign(common,{axis:axChar,r:0.015,h:0.04,arc_start:0,arc_angle:360,cut_start:0,cut_end:0});
  else if(st.tool==='cone')p=Object.assign(common,{axis:axChar,r_bottom:0.02,r_top:0.008,h:0.04,arc_start:0,arc_angle:360});
  else if(st.tool==='ring')p=Object.assign(common,{axis:axChar,profile:'flat',r_outer:0.025,r_inner:0.015,h:0.012,arc_start:0,arc_angle:360});
  else if(st.tool==='sphere')p=Object.assign(common,{r:0.02,phi_start:0,phi_length:360,theta_start:0,theta_length:180});
  else if(st.tool==='prism')p=Object.assign(common,{axis:axChar,sides:6,r:0.02,h:0.02});
  else if(st.tool==='text')p=Object.assign(common,{face:vd.id,text:'Text',font_size:0.018,color:'#111827'});
  else if(st.tool==='tube'){p={id,kind:'tube',name:'Rohr/Kabel',points:[basePos,basePos.slice()],r:0.006,smooth:true,closed:false,color:'#D84315',stroke:'#7F230A',pattern:'solid',material:'plastic'}}
  prims().push(p);st.pick={t:'prim',i:prims().length-1};
  if(st.tool==='text'){st.tool='select';changed();draw();return}
  runDrag(svg,vd,null,(cu,cv)=>{
   const du=cu-u0,dv=cv-v0,rad=Math.max(0.003,r4(Math.hypot(du,dv)));
   if(p.kind==='box'){
    const su=Math.max(0.002,r4(Math.abs(du))),sv2=Math.max(0.002,r4(Math.abs(dv)));
    p.size[uAx.idx]=su;p.size[vAx.idx]=sv2;p.size[dAx.idx]=Math.max(0.01,r4(Math.min(su,sv2)));
    const mid=TgaModel3dGeom.unprojectDelta((u0+cu)/2,(v0+cv)/2,vd).map(r4);p.pos=mid;
   }else if(p.kind==='cylinder'){p.r=rad;p.h=Math.max(0.01,r4(rad*2))}
   else if(p.kind==='cone'){p.r_bottom=rad;p.r_top=r4(rad*0.35);p.h=Math.max(0.01,r4(rad*2.2))}
   else if(p.kind==='ring'){p.r_outer=rad;p.r_inner=r4(rad*0.6);p.h=Math.max(0.006,r4(rad*0.4))}
   else if(p.kind==='sphere'||p.kind==='prism'){p.r=rad;if(p.kind==='prism')p.h=Math.max(0.008,r4(rad))}
   else if(p.kind==='tube'){p.points[1]=TgaModel3dGeom.unprojectDelta(cu,cv,vd).map(r4)}
  },()=>{st.tool='select'});
 }

 function runDrag(svg,vd,ev0,onMove,onDone){
  st.dragHalf=st.half;let live=!ev0,moved=!ev0;
  const mv=ev=>{
   ev.preventDefault();
   if(!live&&Math.hypot(ev.clientX-ev0.clientX,ev.clientY-ev0.clientY)<3)return;
   live=moved=true;
   const curSvg=st.svgs&&st.svgs[vd.id]?st.svgs[vd.id]:svg;
   const [cu,cv]=svgCoords(curSvg,ev);
   onMove(cu,cv);refreshViewsOnly();
  };
  const up=()=>{
   document.removeEventListener('pointermove',mv);document.removeEventListener('pointerup',up);
   st.dragHalf=null;
   if(moved){changed();if(onDone)onDone()}else st.undo.pop();
   draw();
  };
  document.addEventListener('pointermove',mv);document.addEventListener('pointerup',up);
 }

 // Fast live redraw of the 6 SVGs + 3D preview during drag without rebuilding inspector DOM
 function refreshViewsOnly(){
  if(!st.slots)return;
  TgaModel3dGeom.VIEW_ORDER.forEach(vid=>{
   const slot=st.slots[vid];if(!slot)return;
   slot.textContent='';
   const s=renderOrthoSvg(TgaModel3dGeom.VIEWS[vid]);
   st.svgs[vid]=s;slot.appendChild(s);
  });
  update3d();
 }
 function update3d(){
  if(window.TgaModel3dView&&view3dHost.isConnected){
   TgaModel3dView.update(st.e,st.pick,pipeLen(st.e),{xray:st.xray});
  }
 }

 // --- inspector & element list -------------------------------------------------------------------------------------
 function numMm(obj,k,label,minMm,after){
  const i=inp(mm(obj[k]),{size:6,disabled:st.editable?null:'disabled'});
  i.onchange=()=>{const v=fromMm(i.value);if(v==null)return;const val=minMm!=null?Math.max(minMm/1000,v):v;pushUndo();obj[k]=r4(val);if(after)after();changed();draw()};
  return field(label+' (mm)',i);
 }
 function numRaw(obj,k,label,minV,maxV,step,unitLbl){
  const i=inp(obj[k]==null?'':String(obj[k]).replace('.',','),{size:6,disabled:st.editable?null:'disabled'});
  i.onchange=()=>{const t=i.value.trim().replace(',','.');if(t==='')return;let v=+t;if(isNaN(v))return;
   if(minV!=null)v=Math.max(minV,v);if(maxV!=null)v=Math.min(maxV,v);pushUndo();obj[k]=Math.round(v*1000)/1000;changed();draw()};
  return field(label+(unitLbl?' ('+unitLbl+')':''),i);
 }
 function vec3Mm(arr,labels,label,minMm,onSet){
  const sp=h('span',{style:'display:inline-flex;gap:3px;align-items:center;flex-wrap:wrap'});
  labels.forEach((lb,j)=>{
   const i=inp(mm(arr[j]),{size:5,disabled:st.editable?null:'disabled'});
   i.onchange=()=>{const v=fromMm(i.value);if(v==null)return;const val=minMm!=null?Math.max(minMm/1000,v):v;pushUndo();const n=arr.slice();n[j]=r4(val);onSet(n);changed();draw()};
   sp.append(h('span',{class:'note',text:lb}),i);
  });
  return field(label+' (mm)',sp);
 }
 function vec3Deg(arr,label,onSet){
  const sp=h('span',{style:'display:inline-flex;gap:3px;align-items:center;flex-wrap:wrap'});
  ['rx','ry','rz'].forEach((lb,j)=>{
   const i=inp(String(arr[j]||0),{size:4,disabled:st.editable?null:'disabled'});
   i.onchange=()=>{const v=+i.value.trim().replace(',','.');if(isNaN(v))return;pushUndo();const n=arr.slice();n[j]=Math.round(v*10)/10;onSet(n);changed();draw()};
   sp.append(h('span',{class:'note',text:lb}),i);
  });
  return field(label+' (°)',sp);
 }
 function pickOpt(obj,k,label,map,cast,after){
  const s=sel(Object.entries(map),obj[k]==null?'':String(obj[k]));s.disabled=!st.editable;
  s.onchange=()=>{pushUndo();if(s.value==='')delete obj[k];else obj[k]=cast?cast(s.value):s.value;if(after)after(obj[k]);changed();draw()};
  return field(label,s);
 }
 function colorIn(obj,k,label,def){
  const wrap=h('span',{style:'display:inline-flex;gap:4px;align-items:center'});
  const c=h('input',{type:'color',value:obj[k]||def||'#9EA3A8',disabled:st.editable?null:'disabled',style:'width:32px;height:24px;padding:0;border:1px solid #bbb'});
  const tx=inp(obj[k]||def||'#9EA3A8',{size:7,disabled:st.editable?null:'disabled'});
  const apply=v=>{if(!/^#[0-9A-Fa-f]{6}$/.test(v))return;pushUndo();obj[k]=v.toUpperCase();changed();draw()};
  c.onchange=()=>apply(c.value);tx.onchange=()=>apply(tx.value.trim());
  wrap.append(c,tx);return field(label,wrap);
 }

 function buildElementList(){
  const wrap=h('div',{class:'m3d-elist'});
  const t=h('table',{});wrap.appendChild(t);
  const addRow=(pk,label,info,canMove)=>{
   const on=Boolean(st.pick&&((pk.t==='port'&&st.pick.t==='port')||(pk.t==='prim'&&st.pick.t!=='port'))&&st.pick.i===pk.i);
   const pickMe=()=>{st.pick=pk;st.tubeFrom=null;draw()};
   const acts=h('td',{style:'white-space:nowrap;text-align:right'});
   if(st.editable&&pk.t==='prim'){
    acts.append(
     h('button',{class:'btn2 m3d-xs',title:'Duplizieren',text:'⧉',onclick:ev=>{ev.stopPropagation();duplicatePrim(pk.i)}}),
     h('button',{class:'btn2 m3d-xs',title:'An X spiegeln',text:'⇄X',onclick:ev=>{ev.stopPropagation();mirrorPrim(pk.i,0)}}),
     h('button',{class:'btn2 m3d-xs',title:'Löschen',text:'✕',onclick:ev=>{ev.stopPropagation();st.pick=pk;removeSelected()}})
    );
   }else if(st.editable&&pk.t==='port'){
    acts.appendChild(h('button',{class:'btn2 m3d-xs',title:'Löschen',disabled:st.e.install.ports.length<2?'disabled':null,text:'✕',onclick:ev=>{ev.stopPropagation();st.pick=pk;removeSelected()}}));
   }
   t.appendChild(h('tr',{class:on?'on':null,onclick:pickMe},h('td',{text:label}),h('td',{class:'note',text:info}),acts));
  };
  prims().forEach((p,i)=>{
   const lb=(p.name||TgaModel3dGeom.PRIMITIVE_LABELS[p.kind]||p.kind);
   const info=p.kind==='box'?p.size.map(mm).join('×')+' mm':p.kind==='tube'?((p.from||'')+(p.from&&p.to?'→':'')+(p.to||'')+' '+(p.points||[]).length+' Pkt'):TgaModel3dGeom.PRIMITIVE_LABELS[p.kind];
   addRow({t:'prim',i},lb,info,true);
  });
  (st.e.install.ports||[]).forEach((q,i)=>addRow({t:'port',i},'Anschluss '+q.id,q.pos.map(mm).join(' / ')+' mm',false));
  if(!t.children.length)t.appendChild(h('tr',{},h('td',{class:'note',text:'Noch keine 3D-Elemente – Werkzeug oben wählen und in einer Ansicht aufziehen.'})));
  return h('div',{},h('div',{class:'m3d-sec-head'},h('b',{text:'Elemente ('+prims().length+' + '+(st.e.install.ports||[]).length+' Ports)'})),wrap);
 }

 function buildInspector(box){
  box.textContent='';
  box.appendChild(buildElementList());
  const pk=st.pick;
  if(!pk){box.appendChild(h('p',{class:'note',text:'Element oder Anschluss in einer Ansicht (oder im 3D-View) anklicken.'}));return}
  if(pk.t==='port'){
   const q=st.e.install.ports[pk.i];if(!q){st.pick=null;return}
   const dirKey=(q.dir||[0,1,0]).join(','),dirs=Object.assign({},DIRS);
   if(!dirs[dirKey])dirs[dirKey]='frei ('+(q.dir||[0,1,0]).map(v=>Math.round(v*100)/100).join(', ')+')';
   const idIn=inp(q.id,{size:6,disabled:st.editable?null:'disabled'});
   idIn.onchange=()=>{if(!idIn.value.trim())return;pushUndo();q.id=idIn.value.trim();changed();draw()};
   const dnIn=inp(q.dn,{size:5,disabled:st.editable?null:'disabled'});
   dnIn.onchange=()=>{const v=+dnIn.value.replace(',','.');if(v>0){pushUndo();q.dn=v;changed();draw()}};
   const lblIn=inp(q.label||'',{disabled:st.editable?null:'disabled'});
   lblIn.onchange=()=>{pushUndo();if(lblIn.value)q.label=lblIn.value;else delete q.label;changed();draw()};
   box.append(
    h('h4',{text:'Anschlusspunkt '+q.id}),
    field('ID',idIn),
    vec3Mm(q.pos,['x','y','w'],'Lage',null,n=>{q.pos=n}),
    pickOpt(q,'dir','Richtung',dirs,v=>v.split(',').map(Number)),
    pickOpt(q,'angle','Winkel',ANGLE),
    pickOpt(q,'line','Leitungssystem',LINES),
    field('DN / Adern',dnIn),
    pickOpt(q,'gender','Art',GEND),
    pickOpt(q,'flow','Fluss',{'':'–',in:'rein',out:'raus',none:'keiner'}),
    field('Bezeichnung',lblIn)
   );
   return;
  }
  const p=prims()[pk.i];if(!p){st.pick=null;return}
  const nameIn=inp(p.name||'',{disabled:st.editable?null:'disabled'});
  nameIn.onchange=()=>{pushUndo();if(nameIn.value)p.name=nameIn.value;else delete p.name;changed();draw()};
  box.append(h('h4',{text:(TgaModel3dGeom.PRIMITIVE_LABELS[p.kind]||p.kind)+' ('+(p.id||'')+')'}),field('Name',nameIn));
  if(p.kind!=='tube'){
   box.append(vec3Mm(p.pos||[0,0,0],['x','y','w'],'Position',null,n=>{p.pos=n}));
   box.append(vec3Deg(p.rot||[0,0,0],'Rotation',n=>{p.rot=n}));
  }
  if(p.kind==='box'){
   box.append(vec3Mm(p.size||[0.05,0.05,0.04],['B','H','T'],'Größe',1,n=>{p.size=n}));
  }else if(p.kind==='cylinder'){
   box.append(pickOpt(p,'axis','Achse',AXES),numMm(p,'r','Radius',1),numMm(p,'h','Höhe/Länge',1),
    numRaw(p,'arc_start','Sektor Start',-360,360,5,'°'),numRaw(p,'arc_angle','Sektor Winkel',1,360,5,'°'),
    numRaw(p,'cut_start','Schnitt Anfang',-60,60,5,'°'),numRaw(p,'cut_end','Schnitt Ende',-60,60,5,'°'));
  }else if(p.kind==='cone'){
   box.append(pickOpt(p,'axis','Achse',AXES),numMm(p,'r_bottom','Radius unten',0),numMm(p,'r_top','Radius oben',0),
    numMm(p,'h','Höhe',1),numRaw(p,'arc_start','Sektor Start',-360,360,5,'°'),numRaw(p,'arc_angle','Sektor Winkel',1,360,5,'°'));
  }else if(p.kind==='ring'){
   box.append(...[pickOpt(p,'axis','Achse',AXES),pickOpt(p,'profile','Querschnitt',{flat:'Flach (Hohlzylinder)',round:'Rund (Torus)'}),
    numMm(p,'r_outer','Radius außen',2,()=>{if((p.r_inner||0)>=p.r_outer-0.001)p.r_inner=Math.max(0,r4(p.r_outer-0.001))}),
    numMm(p,'r_inner','Radius innen',0,()=>{if(p.r_inner>=p.r_outer-0.001)p.r_inner=Math.max(0,r4(p.r_outer-0.001))}),
    (p.profile||'flat')==='flat'?numMm(p,'h','Dicke / Höhe',1):null,
    numRaw(p,'arc_start','Teilring Start',-360,360,5,'°'),numRaw(p,'arc_angle','Teilring Winkel',1,360,5,'°')].filter(Boolean));
  }else if(p.kind==='sphere'){
   box.append(numMm(p,'r','Radius',1),numRaw(p,'phi_start','Phi Start',-360,360,5,'°'),numRaw(p,'phi_length','Phi Winkel',1,360,5,'°'),
    numRaw(p,'theta_start','Theta Start',0,179,5,'°'),numRaw(p,'theta_length','Theta Winkel',1,180,5,'°'));
  }else if(p.kind==='prism'){
   box.append(pickOpt(p,'axis','Achse',AXES),numMm(p,'h','Höhe / Länge',1));
   const isPoly=Array.isArray(p.polygon);
   if(!isPoly)box.append(numRaw(p,'sides','Ecken (3–24)',3,24,1,''),numMm(p,'r','Umkreis-Radius',1));
   else{
    const txt=h('textarea',{rows:3,style:'width:100%;font-family:Consolas,monospace;font-size:11px',disabled:st.editable?null:'disabled'});
    txt.value=(p.polygon||[]).map(q=>mm(q[0])+'; '+mm(q[1])).join('\n');
    txt.onchange=()=>{const pts=txt.value.split('\n').map(l=>l.split(/[; ]+/).map(fromMm).filter(v=>v!=null)).filter(q=>q.length>=2).map(q=>[r4(q[0]),r4(q[1])]);
     if(pts.length>=3){pushUndo();p.polygon=pts;changed();draw()}};
    box.append(field('Polygon u;v (mm)',txt));
   }
   if(st.editable)box.append(h('button',{class:'btn2',style:'margin:4px 0',text:isPoly?'Auf reguläres n-Eck wechseln':'Als freies Polygon bearbeiten',onclick:()=>{
    pushUndo();
    if(isPoly){delete p.polygon;p.sides=6;p.r=0.02}
    else{const s=p.sides||6,r=p.r||0.02;p.polygon=Array.from({length:s},(_,k)=>[r4(r*Math.cos(k/s*Math.PI*2)),r4(r*Math.sin(k/s*Math.PI*2))])}
    changed();draw();
   }}));
  }else if(p.kind==='tube'){
   const ids=Object.assign({'':'– frei –'},Object.fromEntries((st.e.install.ports||[]).map(q=>[q.id,q.id])));
   const sm=h('input',{type:'checkbox',disabled:st.editable?null:'disabled'});sm.checked=p.smooth!==false;
   sm.onchange=()=>{pushUndo();p.smooth=sm.checked;changed();draw()};
   const cl=h('input',{type:'checkbox',disabled:st.editable?null:'disabled'});cl.checked=Boolean(p.closed);
   cl.onchange=()=>{pushUndo();p.closed=cl.checked;changed();draw()};
   box.append(pickOpt(p,'from','Von Anschluss',ids),pickOpt(p,'to','Nach Anschluss',ids),numMm(p,'r','Rohr-Radius',0.5),
    field('Glatt (Kurve)',sm),field('Geschlossen',cl));
   if(pk.t==='bend'&&p.points&&p.points[pk.j]){
    box.append(vec3Mm(p.points[pk.j],['x','y','w'],'Biegepunkt '+(pk.j+1),null,n=>{p.points[pk.j]=n}));
   }else if((p.points||[]).length){
    p.points.forEach((pt,j)=>box.append(vec3Mm(pt,['x','y','w'],'Punkt '+(j+1),null,n=>{p.points[j]=n})));
   }
   if(st.editable)box.append(h('button',{class:'btn2',text:'+ Stützpunkt',onclick:()=>{
    pushUndo();p.points=p.points||[];const last=p.points[p.points.length-1]||[0,0,0];
    p.points.push([r4(last[0]+0.02),r4(last[1]),r4(last[2])]);st.pick={t:'bend',i:pk.i,j:p.points.length-1};changed();draw();
   }}));
  }else if(p.kind==='text'){
   const tx=inp(p.text||'',{disabled:st.editable?null:'disabled'});
   tx.onchange=()=>{if(!tx.value.trim())return;pushUndo();p.text=tx.value;changed();draw()};
   box.append(field('Text',tx),numMm(p,'font_size','Schrifthöhe',2),pickOpt(p,'face','Ausrichtung',FACES));
  }
  // appearance: color, pattern, material
  const matMap=Object.fromEntries(Object.entries(TgaModel3dGeom.MATERIAL_PRESETS).map(([k,v])=>[k,v.label]));
  box.append(...[
   h('h4',{text:'Farbe, Muster & Material'}),
   colorIn(p,'color','Grundfarbe','#9EA3A8'),
   p.kind!=='text'?colorIn(p,'stroke','Kantenfarbe','#455A64'):null,
   p.kind!=='text'?pickOpt(p,'pattern','Muster',TgaModel3dGeom.PATTERNS):null,
   p.kind!=='text'&&p.pattern&&p.pattern!=='solid'?colorIn(p,'pattern_color','Musterfarbe','#455A64'):null,
   p.kind!=='text'&&p.pattern&&p.pattern!=='solid'?numRaw(p,'pattern_scale','Muster-Skala',0.2,10,0.2,''):null,
   p.kind!=='text'&&p.pattern&&p.pattern!=='solid'?numRaw(p,'pattern_angle','Muster-Winkel',-180,180,15,'°'):null,
   p.kind!=='text'?pickOpt(p,'material','Material-Preset',matMap,null,v=>{
    const pr=TgaModel3dGeom.MATERIAL_PRESETS[v];
    if(pr&&v!=='custom'){p.metalness=pr.metalness;p.roughness=pr.roughness;p.opacity=pr.opacity}
   }):null,
   p.kind!=='text'?numRaw(p,'metalness','Metall (0–1)',0,1,0.05,''):null,
   p.kind!=='text'?numRaw(p,'roughness','Rauheit (0–1)',0,1,0.05,''):null,
   p.kind!=='text'?numRaw(p,'opacity','Deckkraft (0–1)',0.05,1,0.05,''):null
  ].filter(Boolean));
  if(st.editable){
   const act=h('div',{style:'display:flex;gap:4px;flex-wrap:wrap;margin-top:8px'},
    h('button',{class:'btn2',text:'Duplizieren',onclick:()=>duplicatePrim(pk.i)}),
    h('button',{class:'btn2',text:'Spiegeln X',onclick:()=>mirrorPrim(pk.i,0)}),
    h('button',{class:'btn2',text:'Spiegeln Y',onclick:()=>mirrorPrim(pk.i,1)}),
    h('button',{class:'btn2',text:'Spiegeln W',onclick:()=>mirrorPrim(pk.i,2)}),
    h('button',{class:'btn2 btn-danger-outline',text:'Löschen',onclick:removeSelected})
   );
   box.appendChild(act);
  }
 }

 // --- full editor render -------------------------------------------------------------------------------------------
 function draw(){
  const {box,e,editable}=st;if(!box)return;
  box.textContent='';
  const m3=model();
  const wrap=h('div',{class:'m3d-wrap'+(st.fullscreen?' m3d-full':'')});

  // toolbar
  const bar=h('div',{class:'m3d-bar'});
  if(editable){
   Object.entries(TOOLS).forEach(([k,l])=>bar.appendChild(h('button',{
    class:'btn2'+(st.tool===k?' on':''),text:l,
    onclick:()=>{st.tool=k;st.tubeFrom=null;draw()}
   })));
   bar.append(
    h('span',{class:'m3d-sep'}),
    h('button',{class:'btn2',title:'Rückgängig (Strg+Z)',disabled:!st.undo.length?'disabled':null,text:'↶',onclick:undo}),
    h('button',{class:'btn2',title:'Wiederherstellen (Strg+Y)',disabled:!st.redo.length?'disabled':null,text:'↷',onclick:redo})
   );
  }
  const actChk=h('input',{type:'checkbox',disabled:editable?null:'disabled'});
  actChk.checked=m3.active!==false;
  actChk.onchange=()=>{pushUndo();m3.active=actChk.checked;changed();draw()};
  bar.append(
   h('span',{class:'m3d-sep'}),
   h('label',{class:'m3d-chk',title:'Wenn aktiv, nutzen /haus3d und /waende (2D+3D) dieses 3D-Modell'},actChk,' 3D aktiv'),
   h('button',{class:'btn2'+(st.xray?' on':''),text:'X-Ray',title:'Durchsicht-Modus für verdeckte Elemente & Ports',onclick:()=>{st.xray=!st.xray;draw()}}),
   h('button',{class:'btn2'+(st.fullscreen?' on':''),text:st.fullscreen?'✕ Vollbild schließen':'⛶ Vollbild',onclick:()=>{st.fullscreen=!st.fullscreen;draw();if(window.TgaModel3dView)setTimeout(TgaModel3dView.resize,30)}})
  );
  wrap.appendChild(bar);

  // main area: 4x3 cube-net grid + right inspector
  const body=h('div',{class:'m3d-body'});
  const gridCls='m3d-grid'+(st.expand3d?' m3d-3d-exp':'')+(st.focusView?' m3d-focus':'');
  const grid=h('div',{class:gridCls});
  st.slots={};st.svgs={};

  // (1,1) legend & cursor coordinates
  const coordLbl=h('div',{class:'m3d-coords',text:'Maus über Ansicht bewegen'});
  st.coordLbl=coordLbl;
  grid.appendChild(h('div',{class:'m3d-cell m3d-info',style:'grid-column:1;grid-row:1'},
   h('b',{text:'6-Ansichten-Netz'}),
   h('div',{class:'m3d-axes-leg'},
    h('span',{style:'color:#C62828',text:'X Breite'}),' · ',
    h('span',{style:'color:#2E7D32',text:'Y Höhe'}),' · ',
    h('span',{style:'color:#1C69D4',text:'W Tiefe'})
   ),
   coordLbl,
   h('div',{class:'note',style:'font-size:11px',text:'Doppelklick auf Titel = Einzelansicht · Mausrad = Zoom'})
  ));

  // (3-4,1) quick controls
  const snapSel=sel([['0.001','1 mm'],['0.002','2 mm'],['0.005','5 mm'],['0.01','10 mm']],String(st.snap));
  snapSel.onchange=()=>{st.snap=+snapSel.value};
  const ctrlBox=h('div',{class:'m3d-cell m3d-ctrl',style:'grid-column:3 / span 2;grid-row:1'},
   h('div',{style:'display:flex;gap:4px;flex-wrap:wrap;align-items:center'},
    h('button',{class:'btn2 m3d-xs',text:'Zoom +',onclick:()=>{st.half=Math.max(0.015,(st.half||0.12)*0.8);refreshViewsOnly()}}),
    h('button',{class:'btn2 m3d-xs',text:'Zoom −',onclick:()=>{st.half=Math.min(4.0,(st.half||0.12)*1.25);refreshViewsOnly()}}),
    h('button',{class:'btn2 m3d-xs',text:'Einpassen',onclick:()=>{fitZoom();refreshViewsOnly()}}),
    h('span',{class:'note',style:'font-size:11px',text:'Raster'}),snapSel,
    editable?h('button',{class:'btn2 m3d-xs',text:'B×H×T aus 3D',title:'Körpermaße install.size automatisch aus dem 3D-Modell berechnen',onclick:autoSize}):null,
    editable&&((e.install.layout||{}).shapes||[]).length?h('button',{class:'btn2 m3d-xs',text:'Aus 2D übernehmen',onclick:importLegacy}):null
   ),
   h('div',{class:'note',style:'font-size:11px;margin-top:4px'},
    st.tool==='tube'&&st.tubeFrom?'Rohr/Kabel: zweiten Anschlusspunkt anklicken (Esc = Abbruch)':
    editable?'Ziehen = zeichnen / verschieben · Ecken ziehen = Größe · Pfeile = Raster (Shift ×10) · Entf = löschen · Strg+Z/Y':'Schreibgeschützt (oben „Bearbeiten“ klicken zum Ändern)')
  );
  grid.appendChild(ctrlBox);

  // 6 orthographic views
  TgaModel3dGeom.VIEW_ORDER.forEach(vid=>{
   const vd=TgaModel3dGeom.VIEWS[vid];
   const focused=st.focusView===vid;
   const cell=h('div',{
    class:'m3d-cell m3d-view'+(focused?' m3d-focused':'')+(st.activeView===vid?' m3d-act':''),
    style:focused?null:('grid-column:'+vd.col+';grid-row:'+vd.row)
   });
   const head=h('div',{class:'m3d-vhead',title:'Doppelklick zum Vergrößern / Zurück',ondblclick:()=>{st.focusView=focused?null:vid;draw()}},
    h('b',{text:vd.label}),
    h('span',{class:'note',text:vd.uLbl+' / '+vd.vLbl}),
    focused?h('button',{class:'btn2 m3d-xs',style:'margin-left:auto',text:'← Alle 6 Ansichten',onclick:ev=>{ev.stopPropagation();st.focusView=null;draw()}}):null
   );
   const slot=h('div',{class:'m3d-vslot'});
   const svg=renderOrthoSvg(vd);
   st.slots[vid]=slot;st.svgs[vid]=svg;
   slot.appendChild(svg);
   cell.append(head,slot);
   grid.appendChild(cell);
  });

  // (1,3) body size B x H x T
  const size=e.install.size||[],szSpan=h('span',{style:'display:inline-flex;gap:3px;align-items:center;flex-wrap:wrap'});
  ['B','H','T'].forEach((l,j)=>{
   const i=inp(mm(size[j]),{size:4,disabled:editable?null:'disabled'});
   i.onchange=()=>{const v=fromMm(i.value);if(!(v>0))return;pushUndo();const s=(e.install.size||[0.05,0.05,0.03]).slice();s[j]=r4(v);e.install.size=s;changed();draw()};
   szSpan.append(h('span',{class:'note',text:l}),i);
  });
  grid.appendChild(h('div',{class:'m3d-cell m3d-size',style:'grid-column:1;grid-row:3'},
   h('b',{text:'Körper B×H×T (mm)'}),szSpan,
   h('div',{class:'note',style:'font-size:11px;margin-top:4px',text:prims().length+' Primitive · '+(e.install.ports||[]).length+' Anschlüsse'})
  ));

  // (3-4,3) expandable 3D view
  const c3d=h('div',{class:'m3d-cell m3d-3d'+(st.expand3d?' m3d-3d-big':''),style:st.expand3d?null:'grid-column:3 / span 2;grid-row:3'});
  const h3d=h('div',{class:'m3d-vhead'},
   h('b',{text:'3D-Ansicht'}),
   h('span',{style:'margin-left:auto;display:inline-flex;gap:3px;flex-wrap:wrap'},
    ...[['iso','Iso'],['front','Vorne'],['top','Oben'],['right','Rechts']].map(([k,l])=>
     h('button',{class:'btn2 m3d-xs',text:l,onclick:()=>{if(window.TgaModel3dView)TgaModel3dView.setPreset(k)}})),
    h('button',{class:'btn2 m3d-xs'+(st.expand3d?' on':''),text:st.expand3d?'⤡ Verkleinern':'⤢ Vergrößern',onclick:()=>{
     st.expand3d=!st.expand3d;st.focusView=null;draw();if(window.TgaModel3dView)setTimeout(TgaModel3dView.resize,30);
    }})
   )
  );
  c3d.append(h3d,view3dHost);
  grid.appendChild(c3d);

  const insp=h('div',{class:'m3d-insp'});
  buildInspector(insp);
  body.append(grid,insp);
  wrap.appendChild(body);
  box.appendChild(wrap);

  if(window.TgaModel3dView){
   TgaModel3dView.mount(view3dHost,pk=>{st.pick=pk;draw()});
   TgaModel3dView.update(e,st.pick,pipeLen(e),{xray:st.xray});
  }
 }

 function render(box,e,editable,onChange,elements){
  const same=Boolean(st.e&&e&&st.e.id===e.id);
  st={
   box,e,editable,onChange:onChange||(()=>{}),elements:elements||{},active:true,
   tool:'select',pick:same?st.pick:null,tubeFrom:null,activeView:same?st.activeView:'front',
   snap:st.snap||0.001,xray:same?st.xray:false,expand3d:same?st.expand3d:false,
   focusView:same?st.focusView:null,fullscreen:same?st.fullscreen:false,
   half:same?st.half:null,pan:same?st.pan:null,undo:same?st.undo:[],redo:same?st.redo:[]
  };
  bindKeys();
  if(!same){if(window.TgaModel3dView)TgaModel3dView.resetComponent();fitZoom()}
  draw();
 }
 function deactivate(){st.active=false}
 function onViewReady(){
  if(st.active&&st.e&&view3dHost.isConnected&&window.TgaModel3dView){
   TgaModel3dView.mount(view3dHost,pk=>{st.pick=pk;draw()});
   TgaModel3dView.update(st.e,st.pick,pipeLen(st.e),{xray:st.xray});
  }
 }
 return {render,deactivate,onViewReady};
})();
