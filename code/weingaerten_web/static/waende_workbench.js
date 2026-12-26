// /waende 3-column workbench controller: viewport tabs (2D/3D), numbered cross-section with red dotted cut line,
// interactive measuring tape (distance + angle + snap), bottom object-list tabs, contextual palette and detail inspector.
window.WaendeWB=(()=>{
 const $=id=>document.getElementById(id);
 const TABS_KEY='weingaerten.waende.tab';
 let activeTab=localStorage.getItem(TABS_KEY)||'basis';
 let vpTab='2d',secMode='H',secXCm=150,secZCm=120,hoverLayer=-1,dragCut=null;
 let measureOn=false,mA=null,mB=null,mHover=null;
 let tgaTrade='',tgaQuery='';
 const wsvg=$('wallsvg'),secSvg=$('wsecsvg'),secTabWrap=$('wsectabwrap');
 const matName=r=>(el(r).name||r||'–');
 const matColor=r=>((el(r).appearance||{}).color)||'#cccccc';
 const wallLenCm=w=>Math.round((w.length||Math.hypot(w.end[0]-w.start[0],w.end[1]-w.start[1]))*100);
 const wallHeightCm=w=>Math.round((w.height||2.5)*100);

 // --- Viewport tabs (2D-Ansicht | 3D-Vorschau View-only) -------------------------------------------------
 document.querySelectorAll('[data-wvp]').forEach(btn=>{
  btn.onclick=()=>{
   vpTab=btn.dataset.wvp;
   document.querySelectorAll('[data-wvp]').forEach(b=>b.classList.toggle('on',b.dataset.wvp===vpTab));
   $('wview2d').style.display=vpTab==='2d'?'flex':'none';
   $('wview3d').style.display=vpTab==='3d'?'flex':'none';
   $('wvp2dctrl').style.display=vpTab==='2d'?'flex':'none';
   if(vpTab==='3d')window.dispatchEvent(new Event('resize'));
  };
 });

 // --- Dimensions toggle (☑ Maße) ------------------------------------------------------------------------
 const dimBox=$('wshowdims');
 if(dimBox)dimBox.onchange=()=>{wsvg.classList.toggle('wb-nodims',!dimBox.checked)};

 // --- Measuring tape (📏 Maßband: Klick A -> Live -> Klick B, d, ∠, Δx, Δz, Snap, Shift=H/V) ------------
 const mBtn=$('wmeasure');
 function toggleMeasure(force){
  measureOn=typeof force==='boolean'?force:!measureOn;
  if(!measureOn){mA=null;mB=null;mHover=null}
  else {mA=null;mB=null;toast('Maßband aktiv: Klick A → Klick B (Shift = H/V, Esc = Ende)')}
  if(mBtn)mBtn.classList.toggle('on',measureOn);
  wsvg.style.cursor=measureOn?'crosshair':'';
  drawOverlays(wall());
 }
 if(mBtn)mBtn.onclick=()=>toggleMeasure();
 document.addEventListener('keydown',ev=>{
  if(['INPUT','SELECT','TEXTAREA'].includes(document.activeElement.tagName))return;
  if(ev.key==='Escape'&&measureOn)toggleMeasure(false);
  if((ev.key==='m'||ev.key==='M')&&vpTab==='2d')toggleMeasure();
 });
 function svgToWallM(w,ev){
  const pt=wsvg.createSVGPoint();pt.x=ev.clientX;pt.y=ev.clientY;
  const p=pt.matrixTransform(wsvg.getScreenCTM().inverse());
  const [fa,fb]=faceRange(w,view),m=mirrorOf(w,view);
  const u=m?(fb-(p.x-PADL)/S):(fa+(p.x-PADL)/S);
  const z=(PADT+(w.height||2.5)*S-p.y)/S;
  return {u,z};
 }
 function snapWallPoint(w,u,z,shift){
  const [fa,fb]=faceRange(w,view),H0=w.height||2.5;
  const pts=[[fa,0],[fb,0],[fa,H0],[fb,H0]];
  (opsOf(w)||[]).forEach(o=>{const r=rough(o);pts.push([r.u0,r.zb],[r.u1,r.zb],[r.u0,r.zt],[r.u1,r.zt])});
  const parts=((H.installation||{}).parts||[]).filter(p=>p.host&&p.host.wall===w.id);
  parts.forEach(p=>pts.push([p.u,p.z]));
  let best=null,bestD=0.12;
  pts.forEach(([px,pz])=>{const d=Math.hypot(px-u,pz-z);if(d<bestD){bestD=d;best=[px,pz]}});
  let su=best?best[0]:Math.round(u*100)/100,sz0=best?best[1]:Math.round(z*100)/100,snapped=!!best;
  if(shift&&mA&&!mB){
   if(Math.abs(su-mA.u)>=Math.abs(sz0-mA.z))sz0=mA.z; else su=mA.u;
  }
  return {u:Math.max(fa,Math.min(fb,su)),z:Math.max(0,Math.min(H0,sz0)),snapped};
 }

 // --- Cross-section controls & dragging red dotted cut lines + intersection point (x, z) -----------------
 const secH=$('wsech'),secV=$('wsecv'),secP=$('wsecp'),secXInp=$('wsecx'),secZInp=$('wsecz');
 if(secH)secH.onclick=()=>{secMode='H';const w=wall();renderSection(w);drawOverlays(w)};
 if(secV)secV.onclick=()=>{secMode='V';const w=wall();renderSection(w);drawOverlays(w)};
 if(secP)secP.onclick=()=>{secMode='P';const w=wall();renderSection(w);drawOverlays(w)};
 if(secXInp)secXInp.oninput=()=>{secXCm=Math.max(0,Number(secXInp.value)||0);const w=wall();renderSection(w);drawOverlays(w)};
 if(secZInp)secZInp.oninput=()=>{secZCm=Math.max(0,Number(secZInp.value)||0);const w=wall();renderSection(w);drawOverlays(w)};

 wsvg.addEventListener('pointerdown',ev=>{
  const w=wall();if(!w)return;
  if(measureOn&&ev.button===0){
   ev.stopPropagation();ev.preventDefault();
   const raw=svgToWallM(w,ev),pt=snapWallPoint(w,raw.u,raw.z,ev.shiftKey);
   if(!mA||mB){mA=pt;mB=null}else{mB=pt}
   drawOverlays(w);return;
  }
  if(ev.target.closest('#wb-cutpt')){ev.stopPropagation();ev.preventDefault();dragCut='both';return}
  if(ev.target.closest('#wb-cuth')){ev.stopPropagation();ev.preventDefault();secMode='H';dragCut='H';renderSection(w);drawOverlays(w);return}
  if(ev.target.closest('#wb-cutv')){ev.stopPropagation();ev.preventDefault();secMode='V';dragCut='V';renderSection(w);drawOverlays(w);return}
 },true);
 window.addEventListener('pointermove',ev=>{
  const w=wall();if(!w)return;
  if(dragCut){
   const raw=svgToWallM(w,ev),[fa,fb]=faceRange(w,view);
   if(dragCut==='H'||dragCut==='both')secZCm=Math.round(Math.max(0,Math.min(wallHeightCm(w),raw.z*100)));
   if(dragCut==='V'||dragCut==='both')secXCm=Math.round(Math.max(0,Math.min((fb-fa)*100,(raw.u-fa)*100)));
   renderSection(w);drawOverlays(w);return;
  }
  if(measureOn&&ev.target&&wsvg.contains(ev.target)){
   const raw=svgToWallM(w,ev);mHover=snapWallPoint(w,raw.u,raw.z,ev.shiftKey);drawOverlays(w);
  }
 });
 window.addEventListener('pointerup',()=>{dragCut=null});

 function drawOverlays(w){
  if(!w)return;
  const old=wsvg.querySelector('#wb-overlay');if(old)old.remove();
  const g=sv('g',{id:'wb-overlay'});
  const [fa,fb]=faceRange(w,view),H0=w.height||2.5;
  const xL=Math.min(sx(w,fa),sx(w,fb)),xR=Math.max(sx(w,fa),sx(w,fb));
  const yT=sz(w,H0),yB=sz(w,0);
  const clampedZ=Math.max(0,Math.min(H0,secZCm/100));
  const clampedU=fa+Math.max(0,Math.min(fb-fa,secXCm/100));
  const cy=sz(w,clampedZ),cx=sx(w,clampedU);
  // Horizontal cut line (active = solid red dotted, secondary = shaded red dotted)
  const hAct=secMode==='H'||secMode==='P',vAct=secMode==='V'||secMode==='P',pAct=secMode==='P';
  const hg=sv('g',{id:'wb-cuth',style:'cursor:ns-resize',opacity:hAct?1:0.35});
  hg.appendChild(sv('line',{x1:xL-12,y1:cy,x2:xR+12,y2:cy,stroke:'#D32F2F','stroke-width':hAct?2:1.5,'stroke-dasharray':'2 5','stroke-linecap':'round'}));
  hg.appendChild(sv('rect',{x:xR+4,y:cy-8,width:40,height:16,rx:3,fill:'#D32F2F'}));
  const ht=sv('text',{x:xR+24,y:cy+3,'text-anchor':'middle','font-size':9,fill:'#fff'});ht.textContent='z='+secZCm;hg.appendChild(ht);
  g.appendChild(hg);
  // Vertical cut line (active = solid red dotted, secondary = shaded red dotted)
  const vg=sv('g',{id:'wb-cutv',style:'cursor:ew-resize',opacity:vAct?1:0.35});
  vg.appendChild(sv('line',{x1:cx,y1:yT-8,x2:cx,y2:yB+14,stroke:'#D32F2F','stroke-width':vAct?2:1.5,'stroke-dasharray':'2 5','stroke-linecap':'round'}));
  vg.appendChild(sv('rect',{x:cx-21,y:yB+4,width:42,height:16,rx:3,fill:'#D32F2F'}));
  const vt=sv('text',{x:cx,y:yB+15,'text-anchor':'middle','font-size':9,fill:'#fff'});vt.textContent='x='+secXCm;vg.appendChild(vt);
  g.appendChild(vg);
  // Intersection point marker (x, z) – draggable in both directions!
  const pg=sv('g',{id:'wb-cutpt',style:'cursor:move'});
  pg.appendChild(sv('circle',{cx,cy,r:pAct?7.5:6.5,fill:pAct?'rgba(211,47,47,0.22)':'rgba(211,47,47,0.14)',stroke:'#D32F2F','stroke-width':pAct?2.2:1.8}));
  pg.appendChild(sv('circle',{cx,cy,r:pAct?2.8:2.2,fill:'#D32F2F'}));
  g.appendChild(pg);
  // Measuring tape overlay (#7C3AED)
  if(measureOn||(mA&&mB)){
   if(measureOn&&mHover&&mHover.snapped){
    const hx=sx(w,mHover.u),hy=sz(w,mHover.z);
    g.appendChild(sv('circle',{cx:hx,cy:hy,r:6,fill:'none',stroke:'#7C3AED','stroke-width':2,'pointer-events':'none'}));
   }
   const pB=mB||mHover;
   if(mA){
    const ax=sx(w,mA.u),ay=sz(w,mA.z);
    g.appendChild(sv('circle',{cx:ax,cy:ay,r:4,fill:'#7C3AED',stroke:'#fff','stroke-width':1.2,'pointer-events':'none'}));
    if(pB){
     const bx=sx(w,pB.u),by=sz(w,pB.z);
     const dx=Math.abs(pB.u-mA.u)*100,dz=Math.abs(pB.z-mA.z)*100,d=Math.hypot(dx,dz);
     const ang=d>0.05?(Math.atan2(dz,dx)*180/Math.PI):0;
     const mx=(ax+bx)/2,my=(ay+by)/2;
     const lbl='d='+num(d.toFixed(1))+' cm · ∠ '+num(ang.toFixed(1))+'° (Δx '+Math.round(dx)+' · Δz '+Math.round(dz)+')';
     const lw=Math.max(180,lbl.length*5.6);
     g.appendChild(sv('line',{x1:ax,y1:ay,x2:bx,y2:ay,stroke:'#7C3AED','stroke-width':1,'stroke-dasharray':'3 3',opacity:0.65,'pointer-events':'none'}));
     g.appendChild(sv('line',{x1:bx,y1:ay,x2:bx,y2:by,stroke:'#7C3AED','stroke-width':1,'stroke-dasharray':'3 3',opacity:0.65,'pointer-events':'none'}));
     g.appendChild(sv('line',{x1:ax,y1:ay,x2:bx,y2:by,stroke:'#7C3AED','stroke-width':2.2,'pointer-events':'none'}));
     g.appendChild(sv('circle',{cx:bx,cy:by,r:4,fill:'#7C3AED',stroke:'#fff','stroke-width':1.2,'pointer-events':'none'}));
     g.appendChild(sv('rect',{x:mx-lw/2,y:my-20,width:lw,height:17,rx:3,fill:'#7C3AED','pointer-events':'none'}));
     const lt=sv('text',{x:mx,y:my-8,'text-anchor':'middle','font-size':9.5,'font-weight':'600',fill:'#fff','pointer-events':'none'});
     lt.textContent=lbl;g.appendChild(lt);
    }
   }
  }
  wsvg.appendChild(g);
 }

 // --- Wall heating panels (Naturbo) on this wall ---------------------------------------------------------
 function heatingPartsOnWall(w){
  const parts=((H.installation||{}).parts||[]).filter(p=>p.host&&p.host.wall===w.id);
  const catMap=Object.fromEntries(((H.installation||{}).catalog||[]).map(c=>[c.ref,c]));
  return parts.filter(p=>{const c=catMap[p.component]||{};return c.trade==='heating'&&c.shape==='panel'}).map(p=>({p,c:catMap[p.component]||{}}));
 }

 // --- Cross-Section geometry & layer stack helpers --------------------------------------------------------
 function wallCutCoords(w){
  const [fa,fb]=faceRange(w,view),H0=w.height||2.5;
  const uM=fa+Math.max(0,Math.min(fb-fa,secXCm/100));
  const zM=Math.max(0,Math.min(H0,secZCm/100));
  return {fa,fb,faceLen:Math.max(0.01,fb-fa),H0,uM,zM};
 }
 function wallTopAt(w,u){
  return typeof topAt==='function'?Math.max(0.05,topAt(w,u)):(w.height||2.5);
 }
 function baseWallLayers(w){
  const asmLayers=(el(w.assembly).layers)||[];
  return (w.layers||[]).map((l,idx)=>{
   const cm=Math.round((l.thickness||0)*1000)/10;
   const isLb=!!(asmLayers[idx]&&asmLayers[idx].load_bearing);
   const art=w.timber_frame_active&&idx===Math.floor((w.layers||[]).length/2)?'Fachwerk / Tragwerk':(isLb?'Tragend':(cm>=10?'Tragwerk / Kern':'Schicht'));
   return {key:'base:'+idx+':'+(l.material||''),name:matName(l.material),cm,art,col:matColor(l.material)};
  });
 }
 function wallExtras(w){
  const [fa,fb]=faceRange(w,view),H0=w.height||2.5,out=[];
  (ST.facades||[]).filter(f=>f.wall===w.id).forEach((f,fi)=>{
   out.push({
    kind:'facade',side:'outside',
    u0:f.u0!=null?f.u0:fa,u1:f.u1!=null?f.u1:fb,z0:f.z0!=null?f.z0:0,z1:f.z1!=null?f.z1:H0,
    layers:[{key:'fac:'+(f.id||fi),name:f.name||matName(f.assembly||f.material),cm:Math.round((f.thickness||0.025)*1000)/10,art:'Fassade',col:'#FDE68A'}]
   });
  });
  (ST.linings||[]).filter(l=>l.wall===w.id).forEach(l=>{
   const side=l.face==='left'?'outside':'inside';
   const raw=(el(l.assembly).layers||[]).map((ll,li)=>({
    key:'lin:'+l.assembly+':'+li+':'+(ll.material||''),
    name:matName(ll.material),cm:Math.round((ll.thickness||0)*1000)/10,art:'Innendämmung',col:matColor(ll.material)
   }));
   out.push({
    kind:'lining',side,
    u0:l.u0,u1:l.u1,z0:l.z0||0,z1:l.z1!=null?l.z1:H0,
    layers:side==='outside'?raw.slice().reverse():raw
   });
  });
  heatingPartsOnWall(w).forEach(({p,c})=>{
   const wRaw=(c.size&&c.size[0])||0.625,hRaw=(c.size&&c.size[1])||1.05,dP=(c.size&&c.size[2])||0.07;
   const ang=(((p.rot||{}).plane)||0)*Math.PI/180,ca=Math.abs(Math.cos(ang)),sa=Math.abs(Math.sin(ang));
   const wP=wRaw*ca+hRaw*sa,hP=wRaw*sa+hRaw*ca;
   const side=(p.host&&p.host.face==='left')?'outside':'inside';
   const raw=[];
   const adhMat=c.materials&&c.materials.adhesive;
   const adhM=Number(c.adhesive_thickness)||0;
   if(adhMat&&adhM>0){
    raw.push({key:'nb-adh:'+adhMat,name:matName(adhMat),cm:Math.round(adhM*1000)/10,art:'Innendämmung / Wandheizung',col:matColor(adhMat)});
   }
   raw.push({key:'nb:'+(p.component||'panel'),name:c.name||'Naturbo Wandheizung',cm:Math.round(dP*1000)/10,art:'Innendämmung / Wandheizung',col:'#FECACA'});
   out.push({
    kind:'heating',side,
    u0:p.u-wP/2,u1:p.u+wP/2,z0:p.z-hP/2,z1:p.z+hP/2,
    layers:side==='outside'?raw.slice().reverse():raw
   });
  });
  return out;
 }
 function layersAt(w,uM,zM,checkOpening=true,extras=null,base=null){
  if(checkOpening){
   const hitOp=(opsOf(w)||[]).find(o=>{const r=rough(o);return uM>=r.u0&&uM<=r.u1&&zM>=r.zb&&zM<=r.zt});
   if(hitOp)return {
    opening:hitOp,outsideLayers:[],baseLayers:[],insideLayers:[],
    layers:[{key:'op:'+hitOp.id,name:'Öffnung: '+matName(hitOp.component),cm:Math.round((w.thickness||0)*1000)/10,art:'Öffnung ('+hitOp.id+')',col:'#DDF0FF'}]
   };
  }
  const ex=extras||wallExtras(w),bLayers=base||baseWallLayers(w);
  const hit=(side,kind)=>ex.filter(e=>e.side===side&&e.kind===kind&&uM>=e.u0-1e-4&&uM<=e.u1+1e-4&&zM>=e.z0-1e-4&&zM<=e.z1+1e-4);
  const outsideLayers=[];
  hit('outside','facade').forEach(e=>outsideLayers.push(...e.layers));
  const outHeat=hit('outside','heating');
  if(outHeat.length)outsideLayers.push(...outHeat[0].layers);
  else hit('outside','lining').forEach(e=>outsideLayers.push(...e.layers));
  const insideLayers=[];
  const inHeat=hit('inside','heating');
  if(inHeat.length)insideLayers.push(...inHeat[0].layers);
  else hit('inside','lining').forEach(e=>insideLayers.push(...e.layers));
  return {opening:null,outsideLayers,baseLayers:bLayers,insideLayers,layers:[...outsideLayers,...bLayers,...insideLayers]};
 }
 function uniqSorted(vals,lo,hi){
  const list=vals.map(v=>Math.max(lo,Math.min(hi,v))).sort((a,b)=>a-b);
  const res=[];
  list.forEach(v=>{if(!res.length||v-res[res.length-1]>1e-4)res.push(v)});
  return res;
 }
 function layerPxSizes(layers,pxPerCm,minPx){
  return layers.map(l=>Math.max(minPx,(l.cm||0)*pxPerCm));
 }
 function sumArr(a){return a.reduce((s,v)=>s+v,0)}
 function addSvgTitle(elSvg,text){
  const t=sv('title',{});t.textContent=text;elSvg.appendChild(t);
 }
 function spreadPositions(targets,minGap){
  const pos=targets.slice();
  for(let i=1;i<pos.length;i++)if(pos[i]-pos[i-1]<minGap)pos[i]=pos[i-1]+minGap;
  if(pos.length>1){
   const shift=(targets[0]+targets[targets.length-1])/2-(pos[0]+pos[pos.length-1])/2;
   for(let i=0;i<pos.length;i++)pos[i]+=shift;
  }
  return pos;
 }

 function renderHorizontalSection(w,coords,pointInfo,extras,base){
  secSvg.setAttribute('viewBox','0 0 380 122');
  const {fa,fb,faceLen,uM,zM}=coords,mir=mirrorOf(w,view);
  const ox=42,rw=290,yTop=10,maxThick=78;
  const xOfU=u=>ox+((mir?(fb-u):(u-fa))/faceLen)*rw;
  const [lblOut,lblIn]=w.category==='exterior_wall'?['Außen','Innen']:['Links','Rechts'];
  const cutPts=[fa,fb];
  extras.forEach(e=>{if(zM>=e.z0-1e-4&&zM<=e.z1+1e-4)cutPts.push(e.u0,e.u1)});
  const us=uniqSorted(cutPts,fa,fb);
  const segs=[];
  for(let i=0;i<us.length-1;i++){
   const u0=us[i],u1=us[i+1],um=(u0+u1)/2;
   const st=layersAt(w,um,zM,false,extras,base);
   segs.push({u0,u1,um,st,totCm:sumArr(st.layers.map(l=>l.cm))});
  }
  const maxCm=Math.max(1,...segs.map(s=>s.totCm));
  const pxPerCm=maxThick/maxCm,minPx=5.5;
  const baseRaw=layerPxSizes(base,pxPerCm,minPx);
  const maxOutRaw=Math.max(0,...segs.map(s=>sumArr(layerPxSizes(s.st.outsideLayers,pxPerCm,minPx))));
  const maxInRaw=Math.max(0,...segs.map(s=>sumArr(layerPxSizes(s.st.insideLayers,pxPerCm,minPx))));
  const rawSum=maxOutRaw+sumArr(baseRaw)+maxInRaw||1;
  const k=rawSum>maxThick?maxThick/rawSum:1;
  const basePx=baseRaw.map(v=>v*k),baseY0=yTop+maxOutRaw*k,baseY1=baseY0+sumArr(basePx);
  const ptIdxMap=new Map();
  if(!pointInfo.opening)pointInfo.layers.forEach((l,idx)=>{if(!ptIdxMap.has(l.key))ptIdxMap.set(l.key,idx)});
  const hoveredKey=hoverLayer>=0&&pointInfo.layers[hoverLayer]?pointInfo.layers[hoverLayer].key:null;
  // Draw each horizontal segment with its own outside/base/inside layers
  const segBounds=[];
  segs.forEach(seg=>{
   const x0=Math.min(xOfU(seg.u0),xOfU(seg.u1)),x1=Math.max(xOfU(seg.u0),xOfU(seg.u1)),sw=Math.max(1,x1-x0);
   const outPx=layerPxSizes(seg.st.outsideLayers,pxPerCm,minPx).map(v=>v*k);
   const inPx=layerPxSizes(seg.st.insideLayers,pxPerCm,minPx).map(v=>v*k);
   const drawStack=(list,sizes,startY)=>{
    let cy=startY;
    list.forEach((l,i)=>{
     const lh=sizes[i],hl=hoveredKey!==null&&l.key===hoveredKey;
     const g=sv('g',{style:'cursor:pointer'});
     g.appendChild(sv('rect',{x:x0,y:cy,width:sw,height:lh,fill:l.col,stroke:hl?'#1C69D4':'#666','stroke-width':hl?1.8:0.65}));
     addSvgTitle(g,l.name+' ('+num(l.cm.toFixed(1))+' cm) – '+l.art+' · Klick setzt Schnittpunkt');
     const pIdx=ptIdxMap.has(l.key)?ptIdxMap.get(l.key):-1;
     g.onmouseenter=()=>{if(pIdx>=0&&hoverLayer!==pIdx){hoverLayer=pIdx;renderSection(w)}};
     g.onmouseleave=()=>{if(hoverLayer>=0){hoverLayer=-1;renderSection(w)}};
     g.onclick=()=>{secXCm=Math.round((seg.um-fa)*100);renderSection(w);drawOverlays(w)};
     secSvg.appendChild(g);cy+=lh;
    });
    return cy;
   };
   const segY0=baseY0-sumArr(outPx);
   drawStack(seg.st.outsideLayers,outPx,segY0);
   drawStack(seg.st.baseLayers,basePx,baseY0);
   const segY1=drawStack(seg.st.insideLayers,inPx,baseY1);
   segBounds.push({u0:seg.u0,u1:seg.u1,y0:segY0,y1:segY1});
  });
  // Side labels
  const overallBot=Math.max(baseY1,...segBounds.map(b=>b.y1));
  secSvg.appendChild(Object.assign(sv('text',{x:4,y:yTop+10,'font-size':9.5,fill:'#666'}),{textContent:lblOut}));
  secSvg.appendChild(Object.assign(sv('text',{x:4,y:overallBot-1,'font-size':9.5,fill:'#666'}),{textContent:lblIn}));
  // Openings cutting through z = zM
  (opsOf(w)||[]).forEach(o=>{const r=rough(o);if(zM>=r.zb&&zM<=r.zt){
   const x0=Math.min(xOfU(r.u0),xOfU(r.u1)),x1=Math.max(xOfU(r.u0),xOfU(r.u1)),ow=Math.max(4,x1-x0);
   const hitSegs=segBounds.filter(b=>b.u1>r.u0+1e-4&&b.u0<r.u1-1e-4);
   const oy0=hitSegs.length?Math.min(...hitSegs.map(b=>b.y0)):baseY0;
   const oy1=hitSegs.length?Math.max(...hitSegs.map(b=>b.y1)):baseY1;
   secSvg.appendChild(sv('rect',{x:x0,y:oy0-1,width:ow,height:oy1-oy0+2,fill:'#fff',stroke:'#1C69D4','stroke-width':1}));
   secSvg.appendChild(sv('line',{x1:x0,y1:oy0+(oy1-oy0)/2,x2:x0+ow,y2:oy0+(oy1-oy0)/2,stroke:'#1C69D4','stroke-width':2}));
  }});
  // Layer number badges on the right for the layers present at the intersection point (x, z)
  if(!pointInfo.opening){
   const ptOutPx=layerPxSizes(pointInfo.outsideLayers,pxPerCm,minPx).map(v=>v*k);
   const ptInPx=layerPxSizes(pointInfo.insideLayers,pxPerCm,minPx).map(v=>v*k);
   const allSizes=[...ptOutPx,...basePx,...ptInPx];
   let curY=baseY0-sumArr(ptOutPx);
   const mids=allSizes.map(lh=>{const m=curY+lh/2;curY+=lh;return m});
   const badgeYs=spreadPositions(mids,11.5);
   pointInfo.layers.forEach((l,i)=>{
    const hl=hoverLayer===i,by=badgeYs[i],my=mids[i];
    const g=sv('g',{style:'cursor:pointer'});
    if(Math.abs(by-my)>1.5)g.appendChild(sv('line',{x1:ox+rw+1,y1:my,x2:ox+rw+9,y2:by,stroke:hl?'#1C69D4':'#aaa','stroke-width':0.8}));
    g.appendChild(sv('circle',{cx:ox+rw+15,cy:by,r:5.2,fill:hl?'#1C69D4':'#F2F2F2',stroke:hl?'#1C69D4':'#888','stroke-width':0.9}));
    const t=sv('text',{x:ox+rw+15,y:by+2.8,'text-anchor':'middle','font-size':8,'font-weight':'600',fill:hl?'#fff':'#333'});t.textContent=i+1;g.appendChild(t);
    g.onmouseenter=()=>{hoverLayer=i;renderSection(w)};g.onmouseleave=()=>{hoverLayer=-1;renderSection(w)};
    secSvg.appendChild(g);
   });
  }
  // Red dotted vertical marker for current intersection x
  const px=xOfU(uM);
  secSvg.appendChild(sv('line',{x1:px,y1:yTop-4,x2:px,y2:overallBot+4,stroke:'#D32F2F','stroke-width':1.5,'stroke-dasharray':'2 3'}));
  const minCm=Math.min(...segs.map(s=>s.totCm)),maxSegCm=Math.max(...segs.map(s=>s.totCm));
  const ptTot=sumArr(pointInfo.layers.map(l=>l.cm));
  const rangeTxt=Math.abs(maxSegCm-minCm)>0.05?(' · Wand '+num(minCm.toFixed(1))+'–'+num(maxSegCm.toFixed(1))+' cm'):'';
  const cap=sv('text',{x:ox+rw/2,y:overallBot+17,'text-anchor':'middle','font-size':9.5,fill:'#555'});
  cap.textContent='Horizontalschnitt z = '+secZCm+' cm (Punkt x = '+secXCm+' cm: '+num(ptTot.toFixed(1))+' cm)'+rangeTxt;
  secSvg.appendChild(cap);
 }

 function renderVerticalSection(w,coords,pointInfo,extras,base){
  secSvg.setAttribute('viewBox','0 0 380 152');
  const {uM,zM}=coords,wallH=wallTopAt(w,uM);
  const yTop=20,yBot=124,availH=yBot-yTop,cx=190,maxThick=148;
  const yOfZ=z=>yBot-(Math.max(0,Math.min(wallH,z))/wallH)*availH;
  const [lblOut,lblIn]=w.category==='exterior_wall'?['Außen','Innen']:['Links','Rechts'];
  const cutPts=[0,wallH];
  extras.forEach(e=>{if(uM>=e.u0-1e-4&&uM<=e.u1+1e-4)cutPts.push(e.z0,e.z1)});
  const zs=uniqSorted(cutPts,0,wallH);
  const segs=[];
  for(let i=0;i<zs.length-1;i++){
   const z0=zs[i],z1=zs[i+1],zm=(z0+z1)/2;
   const st=layersAt(w,uM,zm,false,extras,base);
   segs.push({z0,z1,zm,st,totCm:sumArr(st.layers.map(l=>l.cm))});
  }
  const maxCm=Math.max(1,...segs.map(s=>s.totCm));
  const pxPerCm=maxThick/maxCm,minPx=8;
  const baseRaw=layerPxSizes(base,pxPerCm,minPx);
  const maxOutRaw=Math.max(0,...segs.map(s=>sumArr(layerPxSizes(s.st.outsideLayers,pxPerCm,minPx))));
  const maxInRaw=Math.max(0,...segs.map(s=>sumArr(layerPxSizes(s.st.insideLayers,pxPerCm,minPx))));
  const rawSum=maxOutRaw+sumArr(baseRaw)+maxInRaw||1;
  const k=rawSum>maxThick?maxThick/rawSum:1;
  const basePx=baseRaw.map(v=>v*k),totalDrawW=rawSum*k;
  const leftEdge=cx-totalDrawW/2,baseX0=leftEdge+maxOutRaw*k,baseX1=baseX0+sumArr(basePx);
  const ptIdxMap=new Map();
  if(!pointInfo.opening)pointInfo.layers.forEach((l,idx)=>{if(!ptIdxMap.has(l.key))ptIdxMap.set(l.key,idx)});
  const hoveredKey=hoverLayer>=0&&pointInfo.layers[hoverLayer]?pointInfo.layers[hoverLayer].key:null;
  // Floor baseline and height scale on the left
  secSvg.appendChild(sv('line',{x1:leftEdge-24,y1:yBot,x2:leftEdge+totalDrawW+24,y2:yBot,stroke:'#333','stroke-width':1.8}));
  secSvg.appendChild(sv('line',{x1:leftEdge-24,y1:yTop,x2:leftEdge-24,y2:yBot,stroke:'#bbb','stroke-width':1}));
  secSvg.appendChild(sv('line',{x1:leftEdge-28,y1:yTop,x2:leftEdge-20,y2:yTop,stroke:'#bbb','stroke-width':1}));
  secSvg.appendChild(sv('line',{x1:leftEdge-28,y1:yBot,x2:leftEdge-20,y2:yBot,stroke:'#bbb','stroke-width':1}));
  secSvg.appendChild(Object.assign(sv('text',{x:leftEdge-31,y:yTop+3,'text-anchor':'end','font-size':8.5,fill:'#666'}),{textContent:Math.round(wallH*100)+' cm'}));
  secSvg.appendChild(Object.assign(sv('text',{x:leftEdge-31,y:yBot+3,'text-anchor':'end','font-size':8.5,fill:'#666'}),{textContent:'0 cm'}));
  secSvg.appendChild(Object.assign(sv('text',{x:leftEdge-31,y:(yTop+yBot)/2+3,'text-anchor':'end','font-size':9.5,fill:'#555'}),{textContent:lblOut}));
  secSvg.appendChild(Object.assign(sv('text',{x:leftEdge+totalDrawW+28,y:(yTop+yBot)/2+3,'text-anchor':'start','font-size':9.5,fill:'#555'}),{textContent:lblIn}));
  // Draw vertical segments from bottom (z0) to top (z1)
  const segBounds=[];
  segs.forEach(seg=>{
   const y1=yOfZ(seg.z0),y0=yOfZ(seg.z1),sh=Math.max(1,y1-y0);
   const outPx=layerPxSizes(seg.st.outsideLayers,pxPerCm,minPx).map(v=>v*k);
   const inPx=layerPxSizes(seg.st.insideLayers,pxPerCm,minPx).map(v=>v*k);
   const drawStack=(list,sizes,startX)=>{
    let curX=startX;
    list.forEach((l,i)=>{
     const lw=sizes[i],hl=hoveredKey!==null&&l.key===hoveredKey;
     const g=sv('g',{style:'cursor:pointer'});
     g.appendChild(sv('rect',{x:curX,y:y0,width:lw,height:sh,fill:l.col,stroke:hl?'#1C69D4':'#666','stroke-width':hl?1.8:0.65}));
     addSvgTitle(g,l.name+' ('+num(l.cm.toFixed(1))+' cm) – '+l.art+' · Klick setzt Höhe z');
     const pIdx=ptIdxMap.has(l.key)?ptIdxMap.get(l.key):-1;
     g.onmouseenter=()=>{if(pIdx>=0&&hoverLayer!==pIdx){hoverLayer=pIdx;renderSection(w)}};
     g.onmouseleave=()=>{if(hoverLayer>=0){hoverLayer=-1;renderSection(w)}};
     g.onclick=()=>{secZCm=Math.round(seg.zm*100);renderSection(w);drawOverlays(w)};
     secSvg.appendChild(g);curX+=lw;
    });
    return curX;
   };
   const segX0=baseX0-sumArr(outPx);
   drawStack(seg.st.outsideLayers,outPx,segX0);
   drawStack(seg.st.baseLayers,basePx,baseX0);
   const segX1=drawStack(seg.st.insideLayers,inPx,baseX1);
   segBounds.push({z0:seg.z0,z1:seg.z1,x0:segX0,x1:segX1});
  });
  // Openings at x = uM (sill zb to lintel zt)
  (opsOf(w)||[]).forEach(o=>{const r=rough(o);if(uM>=r.u0&&uM<=r.u1){
   const oy0=yOfZ(Math.min(wallH,r.zt)),oy1=yOfZ(Math.max(0,r.zb)),oh=Math.max(4,oy1-oy0);
   const hitSegs=segBounds.filter(b=>b.z1>r.zb+1e-4&&b.z0<r.zt-1e-4);
   const ox0=hitSegs.length?Math.min(...hitSegs.map(b=>b.x0)):baseX0;
   const ox1=hitSegs.length?Math.max(...hitSegs.map(b=>b.x1)):baseX1;
   secSvg.appendChild(sv('rect',{x:ox0-1,y:oy0,width:ox1-ox0+2,height:oh,fill:'#fff',stroke:'#1C69D4','stroke-width':1}));
   secSvg.appendChild(sv('line',{x1:ox0+(ox1-ox0)/2,y1:oy0,x2:ox0+(ox1-ox0)/2,y2:oy0+oh,stroke:'#1C69D4','stroke-width':2}));
  }});
  // Layer number badges above the vertical columns for the layers at intersection point (x, z)
  if(!pointInfo.opening){
   const ptOutPx=layerPxSizes(pointInfo.outsideLayers,pxPerCm,minPx).map(v=>v*k);
   const ptInPx=layerPxSizes(pointInfo.insideLayers,pxPerCm,minPx).map(v=>v*k);
   const allSizes=[...ptOutPx,...basePx,...ptInPx];
   let curX=baseX0-sumArr(ptOutPx);
   const mids=allSizes.map(lw=>{const m=curX+lw/2;curX+=lw;return m});
   const badgeXs=spreadPositions(mids,11.5);
   pointInfo.layers.forEach((l,i)=>{
    const hl=hoverLayer===i,bx=badgeXs[i],mx=mids[i];
    const g=sv('g',{style:'cursor:pointer'});
    if(Math.abs(bx-mx)>1.5)g.appendChild(sv('line',{x1:mx,y1:yTop-1,x2:bx,y2:yTop-5,stroke:hl?'#1C69D4':'#aaa','stroke-width':0.8}));
    g.appendChild(sv('circle',{cx:bx,cy:yTop-10,r:5.2,fill:hl?'#1C69D4':'#F2F2F2',stroke:hl?'#1C69D4':'#888','stroke-width':0.9}));
    const t=sv('text',{x:bx,y:yTop-7.2,'text-anchor':'middle','font-size':8,'font-weight':'600',fill:hl?'#fff':'#333'});t.textContent=i+1;g.appendChild(t);
    g.onmouseenter=()=>{hoverLayer=i;renderSection(w)};g.onmouseleave=()=>{hoverLayer=-1;renderSection(w)};
    secSvg.appendChild(g);
   });
  }
  // Red dotted horizontal marker for current intersection z
  const py=yOfZ(zM);
  secSvg.appendChild(sv('line',{x1:leftEdge-12,y1:py,x2:leftEdge+totalDrawW+14,y2:py,stroke:'#D32F2F','stroke-width':1.5,'stroke-dasharray':'2 3'}));
  const zt=sv('text',{x:leftEdge+totalDrawW+18,y:py+3,'font-size':8.5,'font-weight':'600',fill:'#D32F2F'});
  zt.textContent='z='+secZCm;secSvg.appendChild(zt);
  const ptTot=sumArr(pointInfo.layers.map(l=>l.cm));
  const cap=sv('text',{x:190,y:144,'text-anchor':'middle','font-size':9.5,fill:'#555'});
  cap.textContent='Vertikalschnitt x = '+secXCm+' cm (Punkt z = '+secZCm+' cm: '+num(ptTot.toFixed(1))+' cm) · Höhe '+Math.round(wallH*100)+' cm';
  secSvg.appendChild(cap);
 }

 function renderPointSection(w,pointInfo){
  secSvg.setAttribute('viewBox','0 0 380 112');
  const layers=pointInfo.layers,total=sumArr(layers.map(l=>l.cm))||1;
  const [lblOut,lblIn]=w.category==='exterior_wall'?['Außen','Innen']:['Links','Rechts'];
  const ox=54,totW=270,y0=22,rh=56;
  secSvg.appendChild(Object.assign(sv('text',{x:26,y:y0+rh/2+3,'text-anchor':'middle','font-size':9.5,fill:'#555'}),{textContent:lblOut}));
  secSvg.appendChild(Object.assign(sv('text',{x:ox+totW+28,y:y0+rh/2+3,'text-anchor':'middle','font-size':9.5,fill:'#555'}),{textContent:lblIn}));
  const rawWs=layers.map(l=>Math.max(20,(l.cm/total)*totW));
  const sumW=sumArr(rawWs),kW=totW/sumW;
  let curX=ox;
  layers.forEach((l,i)=>{
   const lw=rawWs[i]*kW,hl=hoverLayer===i;
   const g=sv('g',{style:'cursor:pointer'});
   g.appendChild(sv('rect',{x:curX,y:y0,width:lw,height:rh,fill:l.col,stroke:hl?'#1C69D4':'#666','stroke-width':hl?2:0.9}));
   addSvgTitle(g,l.name+' ('+num(l.cm.toFixed(1))+' cm) – '+l.art);
   g.appendChild(sv('circle',{cx:curX+lw/2,cy:y0-10,r:6,fill:hl?'#1C69D4':'#F2F2F2',stroke:hl?'#1C69D4':'#888','stroke-width':0.9}));
   const t=sv('text',{x:curX+lw/2,y:y0-7,'text-anchor':'middle','font-size':8.5,'font-weight':'600',fill:hl?'#fff':'#333'});t.textContent=i+1;g.appendChild(t);
   const v=sv('text',{x:curX+lw/2,y:y0+rh/2+3,'text-anchor':'middle','font-size':8.5,fill:'#222'});v.textContent=num(l.cm.toFixed(1));g.appendChild(v);
   g.onmouseenter=()=>{hoverLayer=i;renderSection(w)};g.onmouseleave=()=>{hoverLayer=-1;renderSection(w)};
   secSvg.appendChild(g);curX+=lw;
  });
  const cap=sv('text',{x:ox+totW/2,y:y0+rh+18,'text-anchor':'middle','font-size':9.5,fill:'#555'});
  cap.textContent='Schichtaufbau am Schnittpunkt (x = '+secXCm+' / z = '+secZCm+' cm) · Gesamt '+num(total.toFixed(1))+' cm';
  secSvg.appendChild(cap);
 }

 function renderSection(w){
  if(!w||!secSvg||!secTabWrap)return;
  if(secH)secH.classList.toggle('on',secMode==='H');
  if(secV)secV.classList.toggle('on',secMode==='V');
  if(secP)secP.classList.toggle('on',secMode==='P');
  if(secXInp&&document.activeElement!==secXInp)secXInp.value=secXCm;
  if(secZInp&&document.activeElement!==secZInp)secZInp.value=secZCm;
  const coords=wallCutCoords(w),extras=wallExtras(w),base=baseWallLayers(w);
  const info=layersAt(w,coords.uM,coords.zM,true,extras,base);
  const layers=info.layers,total=sumArr(layers.map(l=>l.cm))||1;
  secSvg.textContent='';
  if(secMode==='H')renderHorizontalSection(w,coords,info,extras,base);
  else if(secMode==='V')renderVerticalSection(w,coords,info,extras,base);
  else renderPointSection(w,info);
  // Layer legend table for exact intersection point (x, z)
  secTabWrap.textContent='';
  const tbl=h('table',{class:'wb-sectab'});
  tbl.appendChild(h('thead',{},h('tr',{},[h('th',{class:'n',text:'Nr.'}),h('th',{text:'Aufbau bei ('+secXCm+' / '+secZCm+' cm)'}),h('th',{class:'n',text:'Dicke'}),h('th',{text:'Art'})])));
  const tb=h('tbody',{});
  layers.forEach((l,i)=>{
   const tr=h('tr',{class:hoverLayer===i?'hl':''},
    h('td',{class:'n'},h('b',{text:String(i+1)})),
    h('td',{},h('span',{class:'wb-lsw',style:'background:'+l.col}),l.name),
    h('td',{class:'n',text:num(l.cm.toFixed(1))+' cm'}),
    h('td',{text:l.art}));
   tr.onmouseenter=()=>{hoverLayer=i;renderSection(w)};tr.onmouseleave=()=>{hoverLayer=-1;renderSection(w)};
   tb.appendChild(tr);
  });
  tb.appendChild(h('tr',{class:'sum'},h('td',{}),h('td',{text:'Gesamtstärke'}),h('td',{class:'n',text:num(total.toFixed(1))+' cm'}),h('td',{text:info.opening?'Öffnung':(layers.length+' Schichten')})));
  tbl.appendChild(tb);secTabWrap.appendChild(tbl);
 }

 // --- Bottom Object-List Tabs ----------------------------------------------------------------------------
 function setTab(id){
  activeTab=id;localStorage.setItem(TABS_KEY,id);
  document.querySelectorAll('#wtabs .wb-tab').forEach(b=>b.classList.toggle('on',b.dataset.wtab===id));
  document.querySelectorAll('.wb-pane').forEach(p=>p.classList.toggle('on',p.id==='wtab-'+id));
  syncRightColumn(wall());
 }

 function renderTabs(w){
  const isExt=w.category==='exterior_wall';
  if(activeTab==='facade'&&!isExt)activeTab='basis';
  const ops=(opsOf(w)||[]).length;
  const facs=(ST.facades||[]).filter(f=>f.wall===w.id).length;
  const lins=(ST.linings||[]).filter(l=>l.wall===w.id).length;
  const tgas=((H.installation||{}).parts||[]).filter(p=>p.host&&p.host.wall===w.id).length;
  const isTf=!!w.timber_frame_active;
  const tfCnt=isTf?((w.timber_frame_draft&&w.timber_frame_draft.beams)||[]).length:(w.layers||[]).length;
  const photos=wallPhotos(w).length;
  const defs=[
   ['basis','Basis',null,false],
   ['openings','Öffnungen',ops,false],
   ['facade','Fassade',facs,!isExt],
   ['linings','Innendämmung',lins,false],
   ['tga','TGA / Einbauteile',tgas,false],
   ['construction',isTf?'Konstruktion: Fachwerk':'Konstruktion: Ziegelwand',tfCnt,false],
   ['photos','Fotos',photos,false]
  ];
  const bar=$('wtabs');bar.textContent='';
  defs.forEach(([k,lbl,cnt,dis])=>{
   const b=h('button',{type:'button',class:'wb-tab'+(activeTab===k?' on':''),'data-wtab':k,disabled:dis?'disabled':null,title:dis?'Nur bei Außenwänden':''},lbl);
   if(cnt!==null)b.appendChild(h('span',{class:'wb-cnt',text:String(cnt)}));
   b.onclick=()=>setTab(k);bar.appendChild(b);
  });
  document.querySelectorAll('.wb-pane').forEach(p=>p.classList.toggle('on',p.id==='wtab-'+activeTab));
 }

 function renderBasis(w){
  const box=$('wtab-basis');if(!box)return;box.textContent='';
  const tbar=h('div',{class:'wb-tbar'},
   h('button',{class:'btn',type:'button',text:'Bearbeiten',onclick:()=>openBasisEdit(w)}),
   h('button',{class:'btn2',type:'button',text:'In Grundriss anzeigen',onclick:()=>PlanNav.go('/grundriss?storey='+encodeURIComponent(ST.id),'Wände: '+(w.name||w.id))}));
  box.appendChild(tbar);
  const gross=(w.length||0)*(w.height||0);
  const opA=(opsOf(w)||[]).reduce((s,o)=>{const r=rough(o);return s+(r.u1-r.u0)*(r.zt-r.zb)},0);
  const rooms=(ST.rooms||[]).filter(r=>(r.faces||[]).some(f=>f.wall===w.id));
  const neigh=new Map();joins(w).forEach(q=>neigh.set(q.id,q.name));
  const isRoof=w.shape&&w.shape.kind==='roof';
  const hTxt=isRoof?wallHeightCm(w)+' cm (Dachprofil)':(w.height<ST.height-1e-4?wallHeightCm(w)+' cm (Teilwand)':wallHeightCm(w)+' cm (Geschosshöhe)');
  const card1=h('div',{class:'wb-bcard'},h('h4',{text:'Basisdaten & Maße'}),
   h('div',{class:'wb-bkv'},
    h('span',{text:'Bezeichnung'}),h('b',{text:w.name||w.id}),
    h('span',{text:'Typ / Geschoss'}),h('span',{text:(w.category==='exterior_wall'?'Außenwand':'Innenwand')+' · '+(ST.name||ST.id)}),
    h('span',{text:'Aufbau'}),h('span',{text:matName(w.assembly)}),
    h('span',{text:'Konstruktion'}),h('span',{text:w.timber_frame_active?'Fachwerk':'Ziegel / Massivwand'}),
    h('span',{text:'Länge / Dicke'}),h('span',{text:wallLenCm(w)+' cm · '+Math.round((w.thickness||0)*100)+' cm'}),
    h('span',{text:'Höhe'}),h('span',{text:hTxt}),
    h('span',{text:'Brutto / Netto'}),h('span',{text:num(gross.toFixed(2))+' m² / '+num(Math.max(0,gross-opA).toFixed(2))+' m²'})
   ));
  const chips=h('div',{class:'wb-chips'});
  [...neigh].forEach(([id,n])=>chips.appendChild(h('button',{class:'btn2',type:'button',text:'Wand: '+n,onclick:()=>jumpWall(id)})));
  rooms.forEach(r=>chips.appendChild(h('button',{class:'btn2',type:'button',text:'Zimmer: '+(r.number?r.number+' ':'')+r.name,
   onclick:()=>PlanNav.go('/raeume?storey='+encodeURIComponent(ST.id)+'#'+encodeURIComponent(r.id),'Wände: '+(w.name||w.id))})));
  chips.appendChild(h('button',{class:'btn2',type:'button',text:'⊞ In Grundriss anzeigen',onclick:()=>PlanNav.go('/grundriss?storey='+encodeURIComponent(ST.id),'Wände: '+(w.name||w.id))}));
  const card2=h('div',{class:'wb-bcard'},h('h4',{text:'Anschlüsse & Navigation'}),chips);
  box.appendChild(h('div',{class:'wb-basis'},card1,card2));
 }

 function openBasisEdit(w){
  const bp=$('wbasispanel');if(!bp||!w)return;
  bp.textContent='';bp.style.display='block';
  const isRoof=w.shape&&w.shape.kind==='roof';
  const stHCm=Math.round((ST.height||w.height||2.5)*100);
  const isPartial=!isRoof&&w.height<(ST.height||w.height)-1e-4;
  const nameIn=inp(w.name||'');
  const hMode=sel([['storey','Geschosshöhe ('+stHCm+' cm)'],['partial','Teilwand (abweichende Höhe)']],isPartial?'partial':'storey');
  const hIn=inp(String(wallHeightCm(w)),{type:'number',step:'1',min:'10',max:String(stHCm)});
  const hWrap=field('Teilwand-Höhe cm',hIn,'max. Geschosshöhe '+stHCm+' cm');
  const syncH=()=>{hWrap.style.display=(!isRoof&&hMode.value==='partial')?'grid':'none'};
  hMode.onchange=syncH;syncH();
  const err=h('div',{style:'color:#C62828;margin:.4rem 0'});
  const close=()=>{bp.style.display='none';bp.textContent='';syncRightColumn(wall())};
  const save=()=>{
   err.textContent='';
   const out={id:w.id,assembly:w.assembly,start:w.start,end:w.end,reference:w.reference};
   out.name=nameIn.value.trim()||w.id;
   if(w.outside!=null)out.outside=w.outside;
   if(w.shape)out.shape=w.shape;
   if(w.free_ends&&w.free_ends.length)out.free_ends=w.free_ends;
   if(w.timber_frame_draft!=null)out.timber_frame_draft=w.timber_frame_draft;
   if(w.timber_frame_active!=null)out.timber_frame_active=w.timber_frame_active;
   if(!isRoof&&hMode.value==='partial'){
    const hv=Math.round((+hIn.value||0)*10)/10;
    if(!(hv>=10&&hv<=stHCm)){err.textContent='Höhe muss zwischen 10 und '+stHCm+' cm liegen.';return}
    if(hv<stHCm)out.height=Math.round(hv*100)/10000;
   }
   post('/api/walls/save',{storey:ST.id,upsert:[out]}).then(({ok,j})=>{
    if(!ok||j.error){err.textContent=(j.errors||[j.error||'Speichern fehlgeschlagen']).join(' · ');return}
    close();reload(true,'Wand-Basisdaten gespeichert');
   });
  };
  bp.append(h('h3',{text:'Wand-Basis bearbeiten',style:'margin-top:0'}),
   field('Bezeichnung',nameIn),
   isRoof?field('Höhe',h('span',{class:'note',text:wallHeightCm(w)+' cm – folgt Dachprofil (read-only)'})):field('Wandhöhe',hMode),
   isRoof?h('span',{}):hWrap,
   err,
   h('div',{style:'display:flex;gap:.5rem;margin-top:.6rem'},
    h('button',{class:'btn',type:'button',text:'Speichern',onclick:save}),
    h('button',{class:'btn2',type:'button',text:'Abbrechen',onclick:close})));
  syncRightColumn(w);
 }

 function renderFacade(w){
  const box=$('wfactable');if(!box)return;box.textContent='';
  const facs=(ST.facades||[]).filter(f=>f.wall===w.id);
  if(!facs.length){box.appendChild(h('p',{class:'note',text:'Keine gesonderte Fassadenbekleidung auf dieser Wand hinterlegt.'}));return}
  const tbl=h('table',{},h('tr',{},['Id','Bezeichnung','Aufbau','Fläche m²'].map(x=>h('th',{text:x}))));
  facs.forEach(f=>tbl.appendChild(h('tr',{},h('td',{text:f.id||'–'}),h('td',{text:f.name||'–'}),h('td',{text:matName(f.assembly||f.material)}),h('td',{class:'n',text:f.area!=null?num(f.area.toFixed(2)):'–'}))));
  box.appendChild(tbl);
 }

 function renderNaturboBanner(w){
  const box=$('wnbbanner');if(!box)return;box.textContent='';
  const nb=heatingPartsOnWall(w);if(!nb.length)return;
  const area=nb.reduce((s,{c})=>s+((c.size&&c.size[0])||0)*((c.size&&c.size[1])||0),0);
  box.appendChild(h('div',{class:'wb-nb-banner'},
   h('span',{},h('b',{text:'Aktive Dämmplatten (Wandheizung): '}),nb.length+' Naturbo-Platten ('+num(area.toFixed(2))+' m²) – im Wandquerschnitt als Dämmschicht berücksichtigt.'),
   h('button',{class:'btn2',type:'button',style:'margin-left:auto',text:'In TGA → Heizung öffnen',onclick:()=>{tgaTrade='heating';setTab('tga');applyTgaFilter()}})));
 }

 function renderTgaFilterBar(){
  const bar=$('wtgafilters');if(!bar||bar.dataset.ready)return;bar.dataset.ready='1';
  const selT=h('select',{onchange:e=>{tgaTrade=e.target.value;applyTgaFilter()}},
   h('option',{value:'',text:'Alle Gewerke'}),h('option',{value:'electrical',text:'Elektro'}),
   h('option',{value:'waste_water',text:'Abwasser'}),h('option',{value:'water_supply',text:'Zuwasser'}),h('option',{value:'heating',text:'Heizung'}));
  const inpQ=h('input',{type:'search',placeholder:'TGA-Liste filtern …',oninput:e=>{tgaQuery=e.target.value.trim().toLowerCase();applyTgaFilter()}});
  bar.append(selT,inpQ);bar._sel=selT;
 }
 function applyTgaFilter(){
  const bar=$('wtgafilters');if(bar&&bar._sel)bar._sel.value=tgaTrade;
  const rows=document.querySelectorAll('#insttable tr');
  rows.forEach((tr,i)=>{if(i===0)return;const txt=tr.textContent.toLowerCase();
   const trMap={electrical:'elektr',waste_water:'abwasser',water_supply:'zuwasser',heating:'heiz'};
   const okT=!tgaTrade||txt.includes(trMap[tgaTrade]||tgaTrade);
   const okQ=!tgaQuery||txt.includes(tgaQuery);
   tr.style.display=(okT&&okQ)?'':'none';
  });
 }

 function renderConstructionBar(w){
  const bar=$('wconstbar'),brick=$('wbricksec'),tfSec=$('tfsection');if(!bar)return;bar.textContent='';
  const isTf=!!w.timber_frame_active;
  const tfEditing=!!(window.TimberFrameUI&&TimberFrameUI.on());
  const showTf=isTf||tfEditing||!!w.timber_frame_draft;
  if(tfSec)tfSec.style.display=showTf?'':'none';
  if(brick){brick.textContent='';brick.style.display=(isTf||tfEditing)?'none':'block'}
  // Assembly selector: Ziegelwand filters exterior_wall/interior_wall; Fachwerk filters category 'timber_frame'
  const asms=Object.keys(D.elements).filter(r=>{
   if(!r.startsWith('assembly:'))return false;
   const cat=el(r).category;
   return isTf?(cat==='timber_frame'):(cat===w.category);
  }).sort((a,b)=>matName(a).localeCompare(matName(b)));
  if(w.assembly&&!asms.includes(w.assembly))asms.unshift(w.assembly);
  const asmSel=sel(asms.length?asms.map(r=>[r,matName(r)]):[['','(kein Aufbau der Kategorie vorhanden)']],w.assembly||'');
  const applyBtn=h('button',{class:'btn',type:'button',text:'Aufbau übernehmen',disabled:'disabled'});
  asmSel.onchange=()=>{applyBtn.disabled=!asmSel.value||asmSel.value===w.assembly};
  applyBtn.onclick=()=>{
   const out={id:w.id,assembly:asmSel.value,start:w.start,end:w.end,reference:w.reference};
   if(w.name!=null)out.name=w.name;if(w.outside!=null)out.outside=w.outside;if(w.shape)out.shape=w.shape;
   if(w.free_ends&&w.free_ends.length)out.free_ends=w.free_ends;
   if(w.height!=null&&w.height<ST.height-1e-4&&(!w.shape||w.shape.kind!=='roof'))out.height=w.height;
   if(w.timber_frame_draft!=null)out.timber_frame_draft=w.timber_frame_draft;
   if(w.timber_frame_active!=null)out.timber_frame_active=w.timber_frame_active;
   post('/api/walls/save',{storey:ST.id,upsert:[out]}).then(({ok,j})=>{
    if(!ok||j.error){alert((j.errors||[j.error||'Speichern fehlgeschlagen']).join('\n'));return}
    reload(true,'Wandaufbau gespeichert');
   });
  };
  const newAsmBtn=h('button',{class:'btn2',type:'button',text:'+ Neuen Aufbau anlegen',
   onclick:()=>PlanNav.go('/katalog/aufbauten','Wände: '+(w.name||w.id))});
  const openKatBtn=h('button',{class:'btn2',type:'button',text:'Aufbau im Katalog öffnen',
   onclick:()=>PlanNav.go('/katalog/aufbauten#'+encodeURIComponent(w.assembly||''),'Wände: '+(w.name||w.id))});
  const switchBtn=h('button',{class:'btn2',type:'button',style:'margin-left:auto',text:'Auf '+(isTf?'Ziegelwand':'Fachwerk')+' wechseln …',onclick:()=>{
   if(!isTf){
    const prev=w.timber_frame_preview;
    const canActivate=!!(w.timber_frame_draft&&prev&&prev.valid&&(prev.beams||[]).length>0);
    if(!canActivate){
     if(tfSec)tfSec.style.display='';
     if(window.TimberFrameUI&&TimberFrameUI.startEdit)TimberFrameUI.startEdit(w);
     return;
    }
   }
   const target=isTf?'Ziegelwand / Massivwand':'Fachwerk';
   if(!confirm('Bauart für '+(w.name||w.id)+' auf „'+target+'“ umstellen?'+(isTf?' Der Fachwerkentwurf wird dabei zurückgesetzt.':'')))return;
   const out={id:w.id,assembly:w.assembly,start:w.start,end:w.end,reference:w.reference,timber_frame_active:!isTf,timber_frame_draft:isTf?null:w.timber_frame_draft};
   if(w.name!=null)out.name=w.name;if(w.outside!=null)out.outside=w.outside;if(w.shape)out.shape=w.shape;
   if(w.free_ends&&w.free_ends.length)out.free_ends=w.free_ends;
   if(w.height!=null&&w.height<ST.height-1e-4&&(!w.shape||w.shape.kind!=='roof'))out.height=w.height;
   post('/api/walls/save',{storey:ST.id,upsert:[out]}).then(({ok,j})=>{
    if(!ok||j.error){alert((j.errors||[j.error||'Fehler beim Umstellen']).join('\n'));return}
    reload(true,'Bauart auf '+target+' umgestellt');
   });
  }});
  bar.append(h('label',{},isTf?'Fachwerk-Aufbau ':'Wandaufbau ',asmSel),applyBtn,newAsmBtn,openKatBtn);
  if(!tfEditing)bar.append(switchBtn);

  if(!isTf&&!tfEditing&&brick){
   const tbl=h('table',{},h('tr',{},[h('th',{class:'n',text:'Nr.'}),h('th',{text:'Schicht / Material (Außen → Innen)'}),h('th',{class:'n',text:'Dicke cm'})]));
   let tot=0;
   (w.layers||[]).forEach((l,i)=>{
    const cm=Math.round((l.thickness||0)*1000)/10;tot+=cm;
    tbl.appendChild(h('tr',{},h('td',{class:'n',text:String(i+1)}),
     h('td',{},h('span',{class:'wb-lsw',style:'background:'+matColor(l.material)}),matName(l.material)),
     h('td',{class:'n',text:num(cm.toFixed(1))})));
   });
   tbl.appendChild(h('tr',{class:'sum'},h('td',{}),h('td',{text:'Gesamtstärke Aufbau'}),h('td',{class:'n',text:num(tot.toFixed(1))})));
   brick.appendChild(tbl);
  }
 }

 function wallPhotos(w){
  const all=D.photos||[],rooms=new Set((ST.rooms||[]).filter(r=>(r.faces||[]).some(f=>f.wall===w.id)).map(r=>r.id));
  return all.filter(p=>(p.walls||[]).includes(w.id)||(p.rooms||[]).some(r=>rooms.has(r)));
 }
 function renderPhotos(w){
  const box=$('wphotos');if(!box)return;box.textContent='';
  const list=wallPhotos(w);
  if(!list.length){box.appendChild(h('p',{class:'note',text:'Keine Fotos für diese Wand oder angrenzende Räume verknüpft.'}));return}
  const grid=h('div',{class:'wb-photos'});
  list.forEach(p=>grid.appendChild(h('img',{src:'/house-photo/'+encodeURIComponent(p.file),alt:p.title||p.file,title:(p.title||p.file)+(p.note?' – '+p.note:''),
   onclick:()=>window.open('/house-photo/'+encodeURIComponent(p.file),'_blank')})));
  box.appendChild(grid);
 }

 // --- Right Column: Contextual Palette + Detail Inspector ------------------------------------------------
 function anyPanelVisible(){
  return ['wbasispanel','oppanel','linpanel','tfpanel','instpanel'].some(id=>{const e=$(id);return e&&e.style.display!=='none'&&e.childNodes.length>0});
 }
 function isAnyEditActive(){
  return editing||(window.LiningUI&&LiningUI.dirty())||(window.TimberFrameUI&&TimberFrameUI.on())||(window.InstallUI&&InstallUI.on());
 }
 function syncRightColumn(w){
  if(!w)return;
  const palBox=$('wpalbox'),psplit=$('prevsplit'),instPal=$('instpal'),palCtx=$('wpalctx');
  const showPal=isAnyEditActive()||(activeTab==='tga'&&instPal&&instPal.childNodes.length>0);
  palBox.classList.toggle('on',showPal);
  psplit.classList.toggle('wb-hide',!showPal);
  const inTga=activeTab==='tga'||(window.InstallUI&&InstallUI.on());
  if(instPal)instPal.style.display=inTga?'block':'none';
  if(palCtx){
   palCtx.style.display=inTga?'none':'block';palCtx.textContent='';
   if(!inTga){
    $('wpaltitle').textContent=activeTab==='openings'?'Öffnungs-Aktionen':(activeTab==='linings'?'Innendämmung':(activeTab==='construction'?'Konstruktion':'Objektauswahl'));
    if(activeTab==='openings')palCtx.appendChild(h('button',{class:'btn2',type:'button',text:'+ Neue Öffnung',onclick:()=>$('opnew').click()}));
    else palCtx.appendChild(h('p',{class:'note',text:'Nutze die Aktionsleiste im aktiven Tab oder wähle ein Element zum Bearbeiten.'}));
   } else $('wpaltitle').textContent='TGA-Objektauswahl (Tree)';
  }
  const hasEditPanel=anyPanelVisible();
  const base=$('winspbase');
  if(base){
   base.style.display=hasEditPanel?'none':'block';
   if(!hasEditPanel){
    $('winsptitle').textContent='Wand-Basisdaten';$('winsptype').textContent=w.id;
    base.textContent='';
    base.appendChild(h('div',{class:'wb-bkv'},
     h('span',{text:'Name'}),h('b',{text:w.name||w.id}),
     h('span',{text:'Typ'}),h('span',{text:w.category==='exterior_wall'?'Außenwand':'Innenwand'}),
     h('span',{text:'Geschoss'}),h('span',{text:ST.name||ST.id}),
     h('span',{text:'Bauart'}),h('span',{text:w.timber_frame_active?'Fachwerk':'Ziegel / Massiv'}),
     h('span',{text:'Länge'}),h('span',{text:wallLenCm(w)+' cm'}),
     h('span',{text:'Höhe'}),h('span',{text:wallHeightCm(w)+' cm'}),
     h('span',{text:'Dicke'}),h('span',{text:Math.round((w.thickness||0)*100)+' cm'}),
     h('span',{text:'Aufbau'}),h('span',{text:matName(w.assembly)})
    ));
    base.appendChild(h('p',{class:'note',style:'margin-top:8px',text:'Klicke auf eine Öffnung, Dämmung, Fachwerk-Balken oder TGA-Objekt, um alle Attribute hier zu bearbeiten.'}));
   } else {
    $('winsptitle').textContent='Element bearbeiten';$('winsptype').textContent=activeTab.toUpperCase();
   }
  }
 }

 // Observe edit panels so inspector updates immediately when any legacy editor opens/closes its panel
 const obs=new MutationObserver(()=>{const w=wall();if(w)syncRightColumn(w)});
 ['wbasispanel','oppanel','linpanel','tfpanel','instpanel'].forEach(id=>{const e=$(id);if(e)obs.observe(e,{attributes:true,childList:true})});

 function after(w){
  if(!w)return;
  renderTgaFilterBar();renderTabs(w);renderBasis(w);renderFacade(w);renderNaturboBanner(w);
  renderConstructionBar(w);renderPhotos(w);applyTgaFilter();
  renderSection(w);drawOverlays(w);syncRightColumn(w);
 }
 return {after,setTab}})();
if(typeof wall==='function'&&wall())WaendeWB.after(wall());
