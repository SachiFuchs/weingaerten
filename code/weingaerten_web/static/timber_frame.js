// /waende: interactive timber-frame draft editor, SVG overlay, magnet snapping, connectors and 3D preview toggle.
(function(root){
 const CUTS=[['square','Rechtwinklig'],['flush','Schmiegschnitt (bündig)'],['miter','Gehrung'],['bevel','Schrägschnitt']];
 const STATUS_COL={green:'#2E7D32',blue:'#1565C0',red:'#C62828'};
 const KIND_LABEL={end_joint:'Balkenanschluss',corner_joint:'Eckverbindung',extension_joint:'Balkenverlängerung',
  half_lap:'Überblattung',wall_edge:'Wandanschluss',free_end:'Freies Ende',invalid:'Unzulässige Verbindung'};
 function round4(v){return Math.round(v*10000)/10000}
 function cmToM(v){return round4((+v||0)/100)}
 function mToCm(v){return Math.round((+v||0)*1000)/10}
 function beamPolyLocal(b,stock){
  if(!stock)return null;
  const dx=b.end[0]-b.start[0],dz=b.end[1]-b.start[1],len=Math.hypot(dx,dz);
  if(len<1e-4)return null;
  const w=b.rotated?stock.height:stock.width,half=w/2,ux=dx/len,uz=dz/len,nx=-uz,nz=ux;
  const endPts=(pt,cut,sign)=>{const ang=(cut&&cut.kind==='bevel')?(+cut.angle||0)*Math.PI/180:0;
   const sh=Math.tan(ang)*half*sign;
   return [[pt[0]+nx*half+ux*sh,pt[1]+nz*half+uz*sh],[pt[0]-nx*half-ux*sh,pt[1]-nz*half-uz*sh]]};
  const [sl,sr]=endPts(b.start,b.start_cut,-1),[el,er]=endPts(b.end,b.end_cut,1);
  return [sr,er,el,sl];
 }
 function buildWallUpsert(w,draft,active){
  const out={id:w.id,assembly:w.assembly,start:w.start,end:w.end,reference:w.reference};
  if(w.name!=null)out.name=w.name;
  if(w.outside!=null)out.outside=w.outside;
  if(w.shape)out.shape=w.shape;
  if(w.free_ends&&w.free_ends.length)out.free_ends=w.free_ends;
  if(w.height!=null&&w.height!==ST.height&&(!w.shape||w.shape.kind!=='roof'))out.height=w.height;
  out.timber_frame_draft=draft;
  out.timber_frame_active=!!active;
  return out;
 }
 const Helpers={round4,cmToM,mToCm,beamPolyLocal,CUTS,STATUS_COL,KIND_LABEL};
 if(typeof module!=='undefined'&&module.exports){module.exports=Helpers;return}

 root.TimberFrameUI=(()=>{
  let on=false,draft=null,origStr='',selBeam=null,tool='select',show3d=false,magnet=true;
  let tfDrag=null,curWallId=null,snapGuides=[],lastLive=null,connMenu=null;
  let defaultBeamMat='',defaultInfillMat='';
  const bar=document.getElementById('tfbar'),panel=document.getElementById('tfpanel'),
   errBox=document.getElementById('tferr'),tbl=document.getElementById('tftable');
  const Geo=()=>window.TimberFrameGeo;
  const timberMats=()=>Object.keys(D.elements).filter(r=>r.startsWith('material:')&&el(r).timber_stock)
   .sort((a,b)=>(el(a).name||a).localeCompare(el(b).name||b));
  const allMats=()=>Object.keys(D.elements).filter(r=>r.startsWith('material:'))
   .sort((a,b)=>(el(a).name||a).localeCompare(el(b).name||b));
  const dirty=()=>on&&JSON.stringify(draft)!==origStr;
  const competingActive=()=>editing||(window.LiningUI&&LiningUI.dirty())||(window.InstallUI&&InstallUI.on());
  const beamWidthOf=b=>{const st=(el(b.material)||{}).timber_stock;return st?(b.rotated?+st.height:+st.width):0.1};
  const closeMenu=()=>{if(connMenu){connMenu.remove();connMenu=null}};

  function setConnector(id,val){
   if(!draft)return;
   if(!draft.connectors)draft.connectors={};
   draft.connectors[id]=val;
   closeMenu();draw();
  }
  function openConnMenu(ev,marker){
   closeMenu();
   if(!on||marker.status!=='green'||!Geo())return;
   const menu=h('div',{class:'instmenu',style:'position:fixed;left:'+(ev.clientX+8)+'px;top:'+(ev.clientY+8)+'px;min-width:160px'});
   const title=(KIND_LABEL[marker.kind]||marker.kind)+(marker.angle!=null?' ('+marker.angle+'°)':'');
   menu.appendChild(h('div',{text:title,style:'padding:4px 10px;font-weight:bold;border-bottom:1px solid #eee;font-size:.85em;color:#555'}));
   Geo().CONNECTORS.forEach(([k,lbl])=>{
    const item=h('div',{class:'institem',text:(marker.connector===k?'✓ ':'  ')+lbl,
     style:marker.connector===k?'font-weight:bold;color:#1C69D4':''});
    item.onclick=e=>{e.stopPropagation();setConnector(marker.id,k)};
    menu.appendChild(item);
   });
   document.body.appendChild(menu);connMenu=menu;
  }
  document.addEventListener('pointerdown',ev=>{if(connMenu&&!connMenu.contains(ev.target))closeMenu()});

  function newDraftFor(w){
   const coreIdx=(w.layers||[]).reduce((best,l,i,a)=>l.thickness>(a[best]?.thickness||0)?i:best,0);
   const mats=allMats(),defMat=(w.layers&&w.layers[coreIdx]&&w.layers[coreIdx].material)||mats[0]||'';
   return {layer:coreIdx,default_material:defMat,visible_first:true,visible_last:false,beams:[],infill:[],connectors:{}};
  }
  function startEdit(w){
   if(competingActive()){alert('Bitte zuerst den aktiven Bearbeitungsmodus (Öffnungen / Innendämmung / Installation) beenden.');return}
   const tm=timberMats();if(!tm.length){errBox.textContent='Kein Material mit Balkenmaßen (timber_stock) im Katalog vorhanden.';return}
   defaultBeamMat=defaultBeamMat||tm[0];
   defaultInfillMat=defaultInfillMat||allMats()[0]||'';
   draft=w.timber_frame_draft?JSON.parse(JSON.stringify(w.timber_frame_draft)):newDraftFor(w);
   if(!draft.connectors)draft.connectors={};
   origStr=JSON.stringify(draft);selBeam=null;tool='select';on=true;curWallId=w.id;errBox.textContent='';closeMenu();
   draw();
  }
  function stopEdit(){on=false;draft=null;origStr='';selBeam=null;tool='select';tfDrag=null;snapGuides=[];lastLive=null;closeMenu();
   panel.style.display='none';panel.textContent='';draw()}
  function cancelEdit(){if(dirty()&&!confirm('Änderungen am Fachwerk verwerfen?'))return;stopEdit()}
  function reset(){if(dirty()&&!confirm('Ungespeicherte Fachwerk-Änderungen verwerfen?'))return false;
   on=false;draft=null;origStr='';selBeam=null;tool='select';tfDrag=null;snapGuides=[];lastLive=null;show3d=false;closeMenu();
   if(panel){panel.style.display='none';panel.textContent=''}if(errBox)errBox.textContent='';return true}

  function saveWall(w,nextDraft,nextActive,toastMsg){
   errBox.textContent='';closeMenu();
   const payload={storey:ST.id,upsert:[buildWallUpsert(w,nextDraft,nextActive)]};
   post('/api/walls/save',payload).then(({ok,j})=>{
    if(!ok||j.error){errBox.textContent='';(j.errors||[j.error||'Speichern fehlgeschlagen']).forEach(t=>errBox.appendChild(h('div',{text:t})));return}
    on=false;draft=null;origStr='';selBeam=null;tool='select';snapGuides=[];lastLive=null;panel.style.display='none';
    reload(false,toastMsg);
   }).catch(e=>{errBox.textContent=String(e)});
  }

  function addBeamDefault(w){
   if(!draft)return;const tm=timberMats();const mat=defaultBeamMat||tm[0];if(!mat)return;
   const [fa,fb]=faceRange(w,view),mid=round4((fa+fb)/2),ids=new Set(draft.beams.map(b=>b.id));
   let n=1;while(ids.has('b-'+n))n++;
   const b={id:'b-'+n,material:mat,start:[mid,0.1],end:[mid,round4(Math.max(0.5,w.height-0.1))]};
   draft.beams.push(b);selBeam=b.id;draw();
  }
  function svgToUz(ev,w){
   const r=svg.getBoundingClientRect(),vb=svg.viewBox.baseVal;
   const px=(ev.clientX-r.left)*(vb.width/Math.max(1,r.width)),py=(ev.clientY-r.top)*(vb.height/Math.max(1,r.height));
   const [fa,fb]=faceRange(w,view),m=mirrorOf(w,view);
   const u=m?(fb-(px-PADL)/S):(fa+(px-PADL)/S),z=w.height-(py-PADT)/S;
   return [round4(u),round4(z)];
  }
  function truncMat(matId){
   const s=(el(matId).name||matId||'').trim();
   return s.length>80?s.slice(0,79)+'…':s;
  }
  function beamForMarker(m,beams){
   const list=beams||(on&&draft&&draft.beams)||[];
   const bid=m.beam_id||(selBeam&&m.beams&&m.beams.includes(selBeam)?selBeam:(m.beams&&m.beams[0]));
   return bid?list.find(x=>x.id===bid):null;
  }
  function markerTip(m,beams){
   const lines=[KIND_LABEL[m.kind]||m.kind];
   if(m.edge)lines[0]+=' ('+m.edge+')';
   if(m.beams&&m.beams.length)lines.push('Balken: '+m.beams.join(' ↔ '));
   const b=beamForMarker(m,beams);
   if(b){
    const len=Math.hypot(b.end[0]-b.start[0],b.end[1]-b.start[1]);
    lines.push('Länge: '+cmf(len));
   }
   if(m.point&&m.point.length>=2){
    lines.push('X: '+cmf(m.point[0])+' · Y: '+cmf(m.point[1]));
   }
   if(b&&b.material)lines.push('Material: '+truncMat(b.material));
   if(m.angle!=null)lines.push('Winkel: '+m.angle+'°');
   if(m.connector&&Geo())lines.push('Verbindungstyp: '+Geo().connectorLabel(m.connector));
   if(m.reason)lines.push(m.reason);
   if(on&&m.status==='green')lines.push('Klick: Verbindungstyp ändern');
   return lines;
  }
  function showActiveMarkerTip(ev,b,slot){
   if(!b||!slot)return;
   const markers=(lastLive&&lastLive.markers)||[];
   const m=markers.find(x=>x.beam_id===b.id&&x.slot===slot)||{
    id:'drag:'+b.id+':'+slot,beam_id:b.id,slot,beams:[b.id],point:b[slot],status:'blue',kind:'free_end'
   };
   showTip(ev,markerTip(m,draft&&draft.beams));
  }

  function drawLayer(w,pts){
   if(!w)return;
   if(curWallId&&curWallId!==w.id&&on)stopEdit();
   curWallId=w.id;
   const preview=w.timber_frame_preview,active=!!w.timber_frame_active;
   if(!on&&!preview&&!active){lastLive=null;return}
   lastLive=on&&Geo()?Geo().analyzeDraft(w,draft,opsOf(w),joins(w),D.elements):null;
   const g=sv('g',{class:'tf-layer'});
   if(preview&&preview.cells&&!on){
    preview.cells.forEach(c=>{const fill=col(c.material);(c.polygons||[]).forEach(poly=>{
     g.appendChild(sv('polygon',{points:poly.map(p=>sx(w,p[0]).toFixed(1)+','+sz(w,p[1]).toFixed(1)).join(' '),
      fill,opacity:active?0.45:0.25,stroke:'#888','stroke-width':0.6}))})});
   }
   const liveMap=new Map(((lastLive&&lastLive.beams)||[]).map(b=>[b.id,b]));
   const beams=on?(draft.beams||[]):((preview&&preview.beams)||[]);
   beams.forEach(b=>{
    const stock=(el(b.material)||{}).timber_stock;
    const lb=liveMap.get(b.id);
    const poly=on?((lb&&lb.poly)||beamPolyLocal(b,stock)):(b.polygon||beamPolyLocal(b,stock));
    if(!poly||poly.length<3)return;
    const isSel=on&&selBeam===b.id;
    const hasErr=on&&lastLive&&lastLive.beamErrors&&lastLive.beamErrors[b.id]&&lastLive.beamErrors[b.id].length;
    const bg=sv('g',{'data-beam':b.id,style:on?'cursor:move':'cursor:default'});
    bg.appendChild(sv('polygon',{points:poly.map(p=>sx(w,p[0]).toFixed(1)+','+sz(w,p[1]).toFixed(1)).join(' '),
     fill:col(b.material),opacity:on?0.85:(active?0.9:0.7),
     stroke:isSel?'#1C69D4':(hasErr?'#C62828':'#4E342E'),'stroke-width':isSel?2.2:(hasErr?1.8:1)}));
    if(on){
     bg.addEventListener('pointerdown',ev=>{if(tool==='infill')return;ev.stopPropagation();ev.preventDefault();closeMenu();
      selBeam=b.id;const p0=svgToUz(ev,w);tfDrag={kind:'move',b,u0:p0[0],z0:p0[1],s0:[...b.start],e0:[...b.end],moved:false};cap(ev);draw()});
    }
    g.appendChild(bg);
   });
   const extJoints=(on?((lastLive&&lastLive.joints)||[]):((preview&&preview.joints)||[]))
    .filter(j=>j.kind==='extension_joint'&&j.lap_polygon&&j.lap_polygon.length>=3);
   extJoints.forEach(j=>{
    g.appendChild(sv('polygon',{points:j.lap_polygon.map(p=>sx(w,p[0]).toFixed(1)+','+sz(w,p[1]).toFixed(1)).join(' '),
     fill:'rgba(78,52,46,0.16)',stroke:'#4E342E','stroke-width':1,'stroke-dasharray':'3 2',style:'pointer-events:none'}));
   });
   if(on&&snapGuides.length){
    snapGuides.forEach(([a,b])=>{
     g.appendChild(sv('line',{x1:sx(w,a[0]),y1:sz(w,a[1]),x2:sx(w,b[0]),y2:sz(w,b[1]),
      stroke:'#1C69D4','stroke-width':1,'stroke-dasharray':'4 3',opacity:0.75}));
    });
   }
   const markers=on?((lastLive&&lastLive.markers)||[]):((preview&&preview.markers)||[]);
   markers.forEach(m=>{
    const fill=STATUS_COL[m.status]||'#666';
    const isSelEnd=on&&m.beam_id&&m.beam_id===selBeam&&m.slot;
    const c=sv('circle',{cx:sx(w,m.point[0]),cy:sz(w,m.point[1]),r:isSelEnd?7:5.5,
     fill,stroke:isSelEnd?'#1C69D4':'#fff','stroke-width':isSelEnd?2.2:1.8,
     'data-marker':m.id,'data-status':m.status,
     style:on&&(m.slot||m.status==='green')?'cursor:pointer':'cursor:default'});
    c.addEventListener('pointermove',ev=>{if(tfDrag)return;showTip(ev,markerTip(m,beams))});
    c.addEventListener('pointerleave',hideTip);
    if(on){
     if(m.beam_id&&m.slot){
      const bm=(draft.beams||[]).find(x=>x.id===m.beam_id);
      if(bm){
       c.addEventListener('pointerdown',ev=>{ev.stopPropagation();ev.preventDefault();closeMenu();
        selBeam=bm.id;tfDrag={kind:m.slot,b:bm,sx0:ev.clientX,sy0:ev.clientY,moved:false,marker:m};cap(ev);draw()});
      }
     }else if(m.status==='green'){
      c.addEventListener('pointerdown',ev=>{ev.stopPropagation();ev.preventDefault();openConnMenu(ev,m)});
     }
    }
    g.appendChild(c);
   });
   if(on&&(draft.infill||[]).length){
    draft.infill.forEach((inf,idx)=>{
     const c=sv('circle',{cx:sx(w,inf.point[0]),cy:sz(w,inf.point[1]),r:5,fill:col(inf.material),stroke:'#1C69D4','stroke-width':1.5,style:'cursor:pointer'});
     c.addEventListener('click',ev=>{ev.stopPropagation();if(confirm('Gefachzuweisung entfernen?')){draft.infill.splice(idx,1);draw()}});
     g.appendChild(c);
    });
   }
   if(on&&(tool==='beam'||tool==='infill')){
    const hit=sv('rect',{x:PADL,y:PADT,width:Math.max(1,(faceRange(w,view)[1]-faceRange(w,view)[0])*S),height:Math.max(1,w.height*S),fill:'transparent',style:'cursor:crosshair'});
    hit.addEventListener('pointerdown',ev=>{ev.stopPropagation();ev.preventDefault();closeMenu();
     let p=svgToUz(ev,w);
     if(tool==='infill'){if(!defaultInfillMat)return;draft.infill.push({id:'g-'+(draft.infill.length+1),point:p,material:defaultInfillMat});tool='select';draw();return}
     const tm=timberMats(),mat=defaultBeamMat||tm[0];if(!mat)return;
     const st=(el(mat)||{}).timber_stock,bw=st?+st.width:0.1;
     if(Geo()){const sn=Geo().snapPoint(p,{w,beams:(lastLive&&lastLive.beams)||[],selfId:null,beamWidth:bw,joinsList:joins(w),scalePx:S,enabled:magnet,altKey:ev.altKey});p=sn.point}
     const ids=new Set(draft.beams.map(x=>x.id));let n=1;while(ids.has('b-'+n))n++;
     const nb={id:'b-'+n,material:mat,start:p,end:[round4(p[0]+0.5),p[1]]};
     draft.beams.push(nb);selBeam=nb.id;tfDrag={kind:'end',b:nb,sx0:ev.clientX,sy0:ev.clientY,moved:true};tool='select';cap(ev);draw();showActiveMarkerTip(ev,nb,'end')});
    g.appendChild(hit);
   }
   svg.appendChild(g);
  }

  svg.addEventListener('pointermove',ev=>{if(!tfDrag||!on)return;const w=wall();if(!w)return;
   if(!tfDrag.moved&&tfDrag.sx0!=null&&Math.hypot(ev.clientX-tfDrag.sx0,ev.clientY-tfDrag.sy0)<4)return;
   tfDrag.moved=true;hideTip();
   const p=svgToUz(ev,w),bw=beamWidthOf(tfDrag.b);
   if(tfDrag.kind==='move'){
    const du=p[0]-tfDrag.u0,dz=p[1]-tfDrag.z0;
    if(Geo()){
     const sm=Geo().snapMove(tfDrag.s0,tfDrag.e0,du,dz,{w,beamWidth:bw,joinsList:joins(w),scalePx:S,enabled:magnet,altKey:ev.altKey});
     tfDrag.b.start=sm.start;tfDrag.b.end=sm.end;snapGuides=sm.guides;
    }else{
     tfDrag.b.start=[round4(tfDrag.s0[0]+du),round4(tfDrag.s0[1]+dz)];
     tfDrag.b.end=[round4(tfDrag.e0[0]+du),round4(tfDrag.e0[1]+dz)];
    }
   }else{
    const anchor=tfDrag.kind==='start'?tfDrag.b.end:tfDrag.b.start;
    if(Geo()){
     const sn=Geo().snapPoint(p,{w,beams:(lastLive&&lastLive.beams)||[],selfId:tfDrag.b.id,anchor,beamWidth:bw,
      joinsList:joins(w),scalePx:S,enabled:magnet,altKey:ev.altKey});
     tfDrag.b[tfDrag.kind]=sn.point;snapGuides=sn.guides;
    }else{tfDrag.b[tfDrag.kind]=p}
   }
   draw();
   if(tfDrag.kind==='start'||tfDrag.kind==='end')showActiveMarkerTip(ev,tfDrag.b,tfDrag.kind);
  });
  svg.addEventListener('pointerup',ev=>{
   if(tfDrag&&!tfDrag.moved&&tfDrag.marker&&tfDrag.marker.status==='green')openConnMenu(ev,tfDrag.marker);
   if(tfDrag&&tfDrag.moved)hideTip();
   tfDrag=null;if(snapGuides.length){snapGuides=[];draw()}
  });

  function buildBar(w){
   if(!bar)return;bar.textContent='';
   const prev=w.timber_frame_preview,active=!!w.timber_frame_active;
   if(!on){
    const pill=active?h('span',{class:'pill',text:'Fachwerk aktiv',style:'background:#2E7D32;color:#fff'})
     :(w.timber_frame_draft?h('span',{class:'pill',text:'Entwurf gespeichert'}):h('span',{class:'note',text:'Kein Fachwerkentwurf'}));
    const editBtn=h('button',{class:'btn2',text:w.timber_frame_draft?'Fachwerk bearbeiten':'Fachwerk-Entwurf anlegen',onclick:()=>startEdit(w)});
    bar.append(pill,' ',editBtn);
    if(w.timber_frame_draft&&prev&&prev.valid&&!active){
     const chk=h('input',{type:'checkbox',id:'tf3dchk'});chk.checked=show3d;
     chk.onchange=()=>{show3d=chk.checked;draw()};
     bar.append(' ',h('label',{style:'margin-left:.5rem'},chk,' 3D-Vorschau'));
    }
    if(w.timber_frame_draft&&!active){
     const canAct=!!(prev&&prev.valid&&(prev.beams||[]).length>0);
     bar.append(' ',h('button',{class:'btn',text:'Fachwerk aktivieren',disabled:canAct?null:'disabled',
      title:canAct?'Speichert Fachwerk als aktive Wandkonstruktion':'Erfordert konfliktfreien Entwurf mit mindestens einem Balken',
      onclick:()=>saveWall(w,w.timber_frame_draft,true,'Fachwerk aktiviert')}));
    }
    errBox.textContent='';
    const errs=[...((prev&&prev.issues)||[]),...((w.timber_frame_construction&&w.timber_frame_construction.errors)||[])];
    [...new Set(errs)].forEach(t=>errBox.appendChild(h('div',{text:'Fehler: '+t})));
    return;
   }
   const tm=timberMats(),am=allMats();
   const layerSel=sel((w.layers||[]).map((l,i)=>[String(i),'Schicht '+(i+1)+': '+(el(l.material).name||l.material)+' ('+cmf(l.thickness)+')']),String(draft.layer));
   layerSel.onchange=()=>{draft.layer=+layerSel.value;draw()};
   const defSel=sel(am.map(r=>[r,el(r).name||r]),draft.default_material);defSel.onchange=()=>{draft.default_material=defSel.value;draw()};
   const vf=h('input',{type:'checkbox'});vf.checked=!!draft.visible_first;vf.onchange=()=>{draft.visible_first=vf.checked;draw()};
   const vl=h('input',{type:'checkbox'});vl.checked=!!draft.visible_last;vl.onchange=()=>{draft.visible_last=vl.checked;draw()};
   const bmSel=sel(tm.map(r=>[r,el(r).name||r]),defaultBeamMat||tm[0]);bmSel.onchange=()=>{defaultBeamMat=bmSel.value};
   const infSel=sel(am.map(r=>[r,el(r).name||r]),defaultInfillMat||am[0]);infSel.onchange=()=>{defaultInfillMat=infSel.value};
   const canSave=!!((draft.beams||[]).length>0&&(!Geo()||(lastLive&&lastLive.valid)));
   const row1=h('div',{style:'display:flex;gap:.4rem;flex-wrap:wrap;align-items:center;margin-bottom:.4rem'},
    h('button',{class:'btn',text:'Fachwerk speichern',disabled:canSave?null:'disabled',
     title:canSave?'Speichert Fachwerk als aktive Wandkonstruktion':'Erfordert konfliktfreien Entwurf mit mindestens einem Balken',
     onclick:()=>saveWall(w,draft,true,'Fachwerk gespeichert')}),
    h('button',{class:'btn2',text:'Abbrechen',onclick:cancelEdit}),
    h('button',{class:'btn2'+(tool==='beam'?' on':''),text:'+ Balken zeichnen',onclick:()=>{tool=tool==='beam'?'select':'beam';draw()}}),
    h('button',{class:'btn2',text:'+ Balken (Mitte)',onclick:()=>addBeamDefault(w)}),
    h('button',{class:'btn2'+(tool==='infill'?' on':''),text:'Gefach zuweisen',onclick:()=>{tool=tool==='infill'?'select':'infill';draw()}}),
    h('button',{class:'btn2'+(magnet?' on':''),text:'Magnet'+(magnet?' aktiv':' aus'),
     title:'Fangfunktion für Wandränder, Balken und 0°/45°/90° (Alt zum vorübergehenden Deaktivieren)',
     onclick:()=>{magnet=!magnet;draw()}}),
    w.timber_frame_draft?h('button',{class:'btn2',text:'Entwurf löschen',onclick:()=>{if(confirm('Fachwerkentwurf löschen?'))saveWall(w,null,false,'Fachwerkentwurf gelöscht')}}):null);
   const row2=h('div',{style:'display:flex;gap:.6rem;flex-wrap:wrap;align-items:center'},
    h('label',{},'Kernschicht ',layerSel),h('label',{},'Standard-Gefach ',defSel),
    h('label',{},vf,' 1. Seite sichtbar'),h('label',{},vl,' letzte Seite sichtbar'),
    h('label',{},'Balken ',bmSel),h('label',{},'Gefach-Klick ',infSel));
   bar.append(row1,row2);
   errBox.textContent='';
   [...new Set((lastLive&&lastLive.issues)||[])].forEach(t=>errBox.appendChild(h('div',{text:'Hinweis: '+t})));
  }

  function buildPanel(w){
   if(!panel)return;panel.textContent='';
   const b=on&&selBeam?(draft.beams||[]).find(x=>x.id===selBeam):null;
   panel.style.display=b?'block':'none';if(!b)return;
   const tm=timberMats(),ms=sel(tm.map(r=>[r,el(r).name||r]),b.material);ms.onchange=()=>{b.material=ms.value;draw()};
   const su=inp(mToCm(b.start[0]),{type:'number',step:'1',style:'width:80px'}),sz_=inp(mToCm(b.start[1]),{type:'number',step:'1',style:'width:80px'});
   const eu=inp(mToCm(b.end[0]),{type:'number',step:'1',style:'width:80px'}),ez=inp(mToCm(b.end[1]),{type:'number',step:'1',style:'width:80px'});
   su.onchange=()=>{b.start[0]=cmToM(su.value);draw()};sz_.onchange=()=>{b.start[1]=cmToM(sz_.value);draw()};
   eu.onchange=()=>{b.end[0]=cmToM(eu.value);draw()};ez.onchange=()=>{b.end[1]=cmToM(ez.value);draw()};
   const rot=h('input',{type:'checkbox'});rot.checked=!!b.rotated;rot.onchange=()=>{b.rotated=rot.checked;draw()};
   const cutBox=(slot,label)=>{const cur=b[slot]||{kind:'square',angle:0};
    const ks=sel(CUTS,cur.kind||'square'),ang=inp(cur.angle||0,{type:'number',step:'1',min:'-60',max:'60',style:'width:65px'});
    const sync=()=>{ang.style.display=ks.value==='bevel'?'':'none'};
    ks.onchange=()=>{if(ks.value==='square')delete b[slot];else b[slot]=ks.value==='bevel'?{kind:'bevel',angle:+ang.value||0}:{kind:ks.value};sync();draw()};
    ang.onchange=()=>{b[slot]={kind:'bevel',angle:+ang.value||0};draw()};sync();
    return field(label,h('span',{style:'display:flex;gap:6px;align-items:center'},ks,ang))};
   const myMarkers=((lastLive&&lastLive.markers)||[]).filter(m=>m.beam_id===b.id||(m.beams&&m.beams.includes(b.id)&&!m.beam_id));
   const connList=h('div',{style:'display:flex;flex-direction:column;gap:4px'});
   myMarkers.forEach(m=>{
    const dotEl=h('span',{style:'display:inline-block;width:10px;height:10px;border-radius:50%;background:'+(STATUS_COL[m.status]||'#666')});
    const lbl=m.slot?(m.slot==='start'?'Start':'Ende'):'Überblattung';
    const other=(m.beams||[]).filter(id=>id!==b.id).join(', ');
    const info=lbl+': '+(KIND_LABEL[m.kind]||m.kind)+(other?' mit '+other:'')+(m.edge?' ('+m.edge+')':'')+(m.angle!=null?' · '+m.angle+'°':'');
    const row=h('div',{style:'display:flex;gap:6px;align-items:center;font-size:.9em'},dotEl,h('span',{text:info}));
    if(m.status==='green'&&Geo()){
     const cs=sel(Geo().CONNECTORS,m.connector||'zapfen');
     cs.onchange=()=>setConnector(m.id,cs.value);
     row.appendChild(cs);
    }else if(m.status==='red'&&m.reason){
     row.appendChild(h('span',{text:'– '+m.reason,style:'color:#C62828'}));
    }
    connList.appendChild(row);
   });
   const del=h('button',{class:'btn2',text:'Balken löschen',onclick:()=>{draft.beams=draft.beams.filter(x=>x!==b);selBeam=null;draw()}});
   panel.append(h('h4',{text:'Balken '+b.id,style:'margin-top:0'}),field('Material',ms),
    field('Start (u / z cm)',h('span',{style:'display:flex;gap:6px'},su,sz_)),
    field('Ende (u / z cm)',h('span',{style:'display:flex;gap:6px'},eu,ez)),
    field('Querschnitt gedreht',rot),cutBox('start_cut','Start-Schnitt'),cutBox('end_cut','Ende-Schnitt'),
    myMarkers.length?field('Verbindungspunkte',connList):null,del);
  }

  function buildTable(w){
   if(!tbl)return;tbl.textContent='';
   const beams=on?(draft.beams||[]):((w.timber_frame_draft&&w.timber_frame_draft.beams)||[]);
   if(!beams.length)return;
   const markers=on?((lastLive&&lastLive.markers)||[]):((w.timber_frame_preview&&w.timber_frame_preview.markers)||[]);
   tbl.appendChild(h('tr',{},['Id','Material','Start (cm)','Ende (cm)','Gedreht','Schnitte','Verbindungen'].map(x=>h('th',{text:x}))));
   beams.forEach(b=>{
    const cuts=[(b.start_cut&&b.start_cut.kind)||'square',(b.end_cut&&b.end_cut.kind)||'square'].join(' / ');
    const bm=markers.filter(m=>m.beam_id===b.id||(m.beams&&m.beams.includes(b.id)&&!m.beam_id));
    const redCnt=bm.filter(m=>m.status==='red').length;
    const grn=bm.filter(m=>m.status==='green').map(m=>Geo()?Geo().connectorLabel(m.connector):m.connector);
    const connTxt=redCnt?(redCnt+'× unzulässig'):(grn.length?grn.join(', '):'–');
    const tr=h('tr',{style:'cursor:pointer'+(on&&selBeam===b.id?';background:#F2F7FD':'')},
     h('td',{text:b.id}),h('td',{text:el(b.material).name||b.material}),
     h('td',{text:mToCm(b.start[0])+' / '+mToCm(b.start[1])}),h('td',{text:mToCm(b.end[0])+' / '+mToCm(b.end[1])}),
     h('td',{text:b.rotated?'ja':'nein'}),h('td',{text:cuts}),
     h('td',{text:connTxt,style:redCnt?'color:#C62828':''}));
    tr.onclick=()=>{if(on){selBeam=b.id;draw()}};tbl.appendChild(tr);
   });
  }

  function after(w){if(!w)return;buildBar(w);buildPanel(w);buildTable(w)}
  return {draw:drawLayer,after,reset,dirty,startEdit,on:()=>on,preview3d:()=>show3d,_test:Helpers};
 })();
})(typeof window!=='undefined'?window:globalThis);
