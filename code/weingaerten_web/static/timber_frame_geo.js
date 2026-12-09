// Live 2D geometry, joint/connector analysis, validation and magnet snapping for /waende timber-frame editor.
(function(root){
 const EPS=1e-8,MIN_ANG=30.0,EXT_MIN_ANG=178.0,EXT_OFF_TOL=0.005,MIN_OV_LEN=0.02,CONTACT_TOL=0.002,EDGE_ANG_TOL=1.0,EDGE_DIST_TOL=0.005;
 const CONNECTORS=[['zapfen','Zapfen'],['schraube','Schraube'],['konstruktionsschraube','Konstruktionsschrauben'],['gewindestange','Gewindestange'],['gerades_blatt','Gerades Blatt']];
 const VALID_CONN=new Set(CONNECTORS.map(c=>c[0]));
 const DEF_END='zapfen',DEF_CORNER='konstruktionsschraube',DEF_EXT='gerades_blatt',DEF_LAP='gewindestange',DEF_EDGE='schraube';
 const connectorLabel=k=>(CONNECTORS.find(c=>c[0]===k)||[k,k])[1];
 const r4=v=>Math.round(v*10000)/10000;
 const sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],add=(a,b)=>[a[0]+b[0],a[1]+b[1]],sc=(v,k)=>[v[0]*k,v[1]*k];
 const dot=(a,b)=>a[0]*b[0]+a[1]*b[1],cross=(a,b)=>a[0]*b[1]-a[1]*b[0],len=v=>Math.hypot(v[0],v[1]);

 function signedArea(p){let s=0;for(let i=0;i<p.length;i++){const a=p[i],b=p[(i+1)%p.length];s+=a[0]*b[1]-b[0]*a[1]}return s/2}
 function ccw(p){return signedArea(p)>=0?p.slice():p.slice().reverse()}
 function polyArea(p){return p&&p.length>=3?Math.abs(signedArea(p)):0}
 function centroid(p){
  if(!p||!p.length)return [0,0];let a2=0,cx=0,cy=0;
  for(let i=0;i<p.length;i++){const a=p[i],b=p[(i+1)%p.length],c=a[0]*b[1]-b[0]*a[1];a2+=c;cx+=(a[0]+b[0])*c;cy+=(a[1]+b[1])*c}
  if(Math.abs(a2)<=1e-12)return [p.reduce((s,q)=>s+q[0],0)/p.length,p.reduce((s,q)=>s+q[1],0)/p.length];
  return [cx/(3*a2),cy/(3*a2)];
 }
 function intersectLines(p,dp,q,dq){
  const d=cross(dp,dq);if(Math.abs(d)<1e-12)return null;
  const t=cross(sub(q,p),dq)/d;return add(p,sc(dp,t));
 }
 function clipHalfPlane(poly,origin,normal){
  const out=[],n=poly.length;
  const side=p=>dot(sub(p,origin),normal);
  const lerp=(a,b,sa,sb)=>add(a,sc(sub(b,a),sa/(sa-sb)));
  for(let i=0;i<n;i++){
   const cur=poly[i],prev=poly[(i+n-1)%n],scur=side(cur),sprev=side(prev);
   if(scur>=0){if(sprev<0)out.push(lerp(prev,cur,sprev,scur));out.push(cur)}
   else if(sprev>=0)out.push(lerp(prev,cur,sprev,scur));
  }
  return out;
 }
 function clipPoly(subject,clip){
  let out=subject.slice();
  for(let i=0;i<clip.length;i++){
   const a=clip[i],b=clip[(i+1)%clip.length],pts=out;out=[];if(!pts.length)break;
   const edge=sub(b,a),ins=p=>cross(edge,sub(p,a))>=-1e-12;
   for(let j=0;j<pts.length;j++){
    const cur=pts[j],prev=pts[(j+pts.length-1)%pts.length];
    if(ins(cur)){if(!ins(prev)){const c=intersectLines(prev,sub(cur,prev),a,edge);if(c)out.push(c)}out.push(cur)}
    else if(ins(prev)){const c=intersectLines(prev,sub(cur,prev),a,edge);if(c)out.push(c)}
   }
  }
  return out;
 }
 function containsPt(pt,poly){
  let ins=false;
  for(let i=0;i<poly.length;i++){
   const a=poly[i],b=poly[(i+poly.length-1)%poly.length];
   if((a[1]>pt[1])!==(b[1]>pt[1])){const x=a[0]+(pt[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]);if(x>pt[0])ins=!ins}
  }
  return ins;
 }
 function containsOrTouches(pt,poly,tol){
  if(!poly||poly.length<3)return false;
  if(containsPt(pt,poly))return true;
  for(let i=0;i<poly.length;i++){
   const a=poly[i],b=poly[(i+1)%poly.length],e=sub(b,a),l2=dot(e,e);
   const t=l2===0?0:Math.max(0,Math.min(1,dot(sub(pt,a),e)/l2));
   if(len(sub(pt,add(a,sc(e,t))))<=tol)return true;
  }
  return false;
 }
 function angleDeg(da,db){return Math.acos(Math.min(1,Math.abs(dot(da,db))))*180/Math.PI}
 function openingAngleDeg(a,b,ea,eb){
  const da=ea==='start'?a.dir:[-a.dir[0],-a.dir[1]],db=eb==='start'?b.dir:[-b.dir[0],-b.dir[1]];
  return Math.acos(Math.max(-1,Math.min(1,dot(da,db))))*180/Math.PI;
 }
 function rectPoly(u0,u1,z0,z1){return u1<=u0+1e-9||z1<=z0+1e-9?[]:[[u0,z0],[u1,z0],[u1,z1],[u0,z1]]}
 function beamPoly(start,end,width,startCut,endCut){
  const delta=sub(end,start),l=len(delta);if(l<=1e-9||width<=1e-9)return [];
  const d=[delta[0]/l,delta[1]/l],n=[-d[1],d[0]],half=width/2;
  const endPts=(o,cut,sign)=>{const ang=(cut&&cut.kind==='bevel')?(+cut.angle||0)*Math.PI/180:0;
   const sh=Math.tan(ang)*half*sign;
   return [add(add(o,sc(n,half)),sc(d,sh)),add(add(o,sc(n,-half)),sc(d,-sh))]};
  const [sl,sr]=endPts(start,startCut,-1),[el,er]=endPts(end,endCut,1);
  const poly=ccw([sr,er,el,sl]);return polyArea(poly)>EPS?poly:[];
 }
 function coreURange(w){
  const r=w.u_range||{};const vals=[...(r.outside||r.left||[0,w.length||1]),...(r.inside||r.right||r.outside||r.left||[0,w.length||1])];
  return [Math.min(...vals),Math.max(...vals)];
 }
 function wallParts(w){
  const [uMin,uMax]=coreURange(w);
  const prof=(w.profile&&w.profile.length>=2?w.profile:[[uMin,w.height],[uMax,w.height]]).filter(p=>p[0]>=uMin-1e-6&&p[0]<=uMax+1e-6);
  const out=[];
  for(let i=0;i<prof.length-1;i++){
   const a=prof[i],b=prof[i+1];if(b[0]-a[0]<=1e-6)continue;
   const p=ccw([[a[0],0],[b[0],0],b,a]);if(polyArea(p)>EPS)out.push(p);
  }
  return out;
 }
 function cornerZones(w,joinsList){
  const [uMin,uMax]=coreURange(w),seen=new Set(),out=[];
  (joinsList||[]).filter(q=>q.corner).forEach(q=>{
   const key=q.id+':'+r4(q.u0)+':'+r4(q.u1);if(seen.has(key))return;seen.add(key);
   const u0=Math.max(q.u0,uMin),u1=Math.min(q.u1,uMax),zt=Math.min(q.zt,w.height);
   const poly=rectPoly(u0,u1,q.zb||0,zt);if(poly.length)out.push({id:q.id,name:q.name||q.id,poly,u0,u1,zb:q.zb||0,zt});
  });
  return out;
 }
 function wallEdges(w,corners){
  const [uMin,uMax]=coreURange(w);
  const prof=(w.profile&&w.profile.length>=2?w.profile:[[uMin,w.height],[uMax,w.height]]).filter(p=>p[0]>=uMin-1e-6&&p[0]<=uMax+1e-6);
  const edges=[{label:'Boden',a:[uMin,0],b:[uMax,0]}];
  for(let i=0;i<prof.length-1;i++){if(len(sub(prof[i+1],prof[i]))>1e-6)edges.push({label:'Wandkante oben',a:prof[i],b:prof[i+1]})}
  const zl=prof.length?prof[0][1]:w.height,zr=prof.length?prof[prof.length-1][1]:w.height;
  edges.push({label:'Wandkante links',a:[uMin,0],b:[uMin,zl]});
  edges.push({label:'Wandkante rechts',a:[uMax,0],b:[uMax,zr]});
  const mid=(uMin+uMax)/2;
  (corners||[]).forEach(c=>{
   const eu=(c.u0+c.u1)/2<mid?c.u1:c.u0;
   if(eu>uMin+1e-3&&eu<uMax-1e-3)edges.push({label:'Wandanschluss '+c.name,a:[eu,0],b:[eu,c.zt]});
  });
  return edges;
 }
 function segHit(a0,a1,b0,b1){
  const da=sub(a1,a0),db=sub(b1,b0),den=cross(da,db);if(Math.abs(den)<1e-12)return null;
  const df=sub(b0,a0),ta=cross(df,db)/den,tb=cross(df,da)/den,la=len(da),lb=len(db);
  const tola=CONTACT_TOL/Math.max(la,1e-6),tolb=CONTACT_TOL/Math.max(lb,1e-6);
  if(ta>=-tola&&ta<=1+tola&&tb>=-tolb&&tb<=1+tolb)return add(a0,sc(da,ta));
  return null;
 }
 function resolveConn(map,key,def){const v=map&&map[key];return VALID_CONN.has(v)?v:def}

 function analyzeDraft(w,draft,ops,joinsList,elements){
  const parts=wallParts(w),corners=cornerZones(w,joinsList),edges=wallEdges(w,corners);
  const opRects=(ops||[]).map(o=>{
   const c=(elements&&elements[o.component])||{},p=c.params||{},j=o.joint==null?0.01:o.joint;
   return {id:o.id,poly:rectPoly(o.offset,o.offset+(+p.width||0)+2*j,o.sill,o.sill+(+p.height||0)+2*j)};
  }).filter(x=>x.poly.length);
  const coreLayer=(w.layers||[])[draft&&draft.layer!=null?draft.layer:0]||{};
  const layerThick=+(coreLayer.thickness||0);
  const connMap=(draft&&draft.connectors)||{};
  const issues=[],beamErrors={},beams=[];
  const addErr=(bid,msg)=>{issues.push(msg);(beamErrors[bid]=beamErrors[bid]||[]).push(msg)};

  ((draft&&draft.beams)||[]).forEach(raw=>{
   const mat=(elements&&elements[raw.material])||{},stock=mat.timber_stock;if(!stock)return;
   const start=[+raw.start[0],+raw.start[1]],end=[+raw.end[0],+raw.end[1]],delta=sub(end,start),l=len(delta);
   if(l<=1e-4){addErr(raw.id,'Balken '+raw.id+' hat Länge 0');return}
   const width=raw.rotated?+stock.height:+stock.width,depth=raw.rotated?+stock.width:+stock.height;
   if(l>+stock.length+1e-4)addErr(raw.id,'Balken '+raw.id+' überschreitet Lieferlänge');
   if(layerThick>0&&depth>layerThick+1e-4)addErr(raw.id,'Balken '+raw.id+' ist tiefer als die Kernschicht');
   const poly=beamPoly(start,end,width,raw.start_cut,raw.end_cut);
   if(!poly.length)return;
   beams.push({id:raw.id,material:raw.material,start,end,length:l,dir:[delta[0]/l,delta[1]/l],
    width,depth,rotated:!!raw.rotated,start_cut:raw.start_cut,end_cut:raw.end_cut,poly});
  });

  const clips={},exts={},joints=[],halfLaps=[],invalidPts=[],pendingLaps=[];
  beams.forEach(b=>{clips[b.id]=[];exts[b.id]={start:0,end:0}});
  const planFlush=(ending,host,slot,ang)=>{
   const far=slot==='start'?ending.end:ending.start,hn=[-host.dir[1],host.dir[0]];
   const side=dot(sub(far,host.start),hn),n=side>=0?hn:[-hn[0],-hn[1]];
   const o=add(host.start,sc(n,host.width/2)),sa=Math.max(0.25,Math.sin(ang*Math.PI/180));
   exts[ending.id][slot]=Math.max(exts[ending.id][slot],ending.width/sa+host.width);
   clips[ending.id].push([o,n]);
  };
  const addEnd=(ending,host,slot,ang)=>{
   const ck=(ending[slot+'_cut']&&ending[slot+'_cut'].kind)||'square';
   if(ck==='flush'||ck==='square')planFlush(ending,host,slot,ang);
   const jid='end:'+ending.id+':'+slot;
   joints.push({id:jid,kind:'end_joint',beams:[ending.id,host.id],beam_id:ending.id,slot,cut:ck,
    connector:resolveConn(connMap,jid,DEF_END),angle:Math.round(ang*100)/100,point:[r4(ending[slot][0]),r4(ending[slot][1])]});
  };
  for(let i=0;i<beams.length;i++){
   for(let j=i+1;j<beams.length;j++){
    const a=beams[i],b=beams[j],ang=angleDeg(a.dir,b.dir);
    const ae=['start','end'].filter(s=>containsOrTouches(a[s],b.poly,CONTACT_TOL));
    const be=['start','end'].filter(s=>containsOrTouches(b[s],a.poly,CONTACT_TOL));
    if(ae.length||be.length){
     if(ae.length===1&&be.length===1){
      const ea=ae[0],eb=be[0],opAng=openingAngleDeg(a,b,ea,eb);
      const isExt=opAng>=EXT_MIN_ANG-1e-6&&Math.abs(cross(a.dir,sub(b[eb],a[ea])))<=EXT_OFF_TOL;
      if(isExt){
       const pa=a[ea],pb=b[eb],minW=Math.min(a.width,b.width),ov=clipPoly(a.poly,b.poly),ovLen=polyArea(ov)/Math.max(minW,1e-6);
       let lapPoly,lapPt,lapLen;
       if(ovLen>=MIN_OV_LEN&&ov.length>=3){
        lapPoly=ccw(ov);lapPt=centroid(lapPoly);lapLen=ovLen;
       }else{
        const mid=[(pa[0]+pb[0])/2,(pa[1]+pb[1])/2];
        lapLen=Math.min(2*minW,0.4*Math.min(a.length,b.length));const halfL=lapLen/2;
        const eda=ea==='start'?[-a.dir[0],-a.dir[1]]:a.dir,edb=eb==='start'?[-b.dir[0],-b.dir[1]]:b.dir;
        const eaT=add(mid,sc(eda,halfL)),ebT=add(mid,sc(edb,halfL));
        exts[a.id][ea]=Math.max(exts[a.id][ea],Math.max(0,dot(sub(eaT,pa),eda)));
        exts[b.id][eb]=Math.max(exts[b.id][eb],Math.max(0,dot(sub(ebT,pb),edb)));
        lapPoly=beamPoly(add(mid,sc(eda,-halfL)),add(mid,sc(eda,halfL)),minW,null,null);lapPt=mid;
       }
       const ids=[a.id,b.id].sort(),jid='ext:'+ids[0]+':'+ids[1];
       joints.push({id:jid,kind:'extension_joint',beams:[a.id,b.id],slots:{[a.id]:ea,[b.id]:eb},
        connector:resolveConn(connMap,jid,DEF_EXT),angle:Math.round(opAng*100)/100,
        point:[r4(lapPt[0]),r4(lapPt[1])],lap_polygon:lapPoly,lap_length:r4(lapLen)});
       continue;
      }
      if(opAng<MIN_ANG-1e-6||opAng>=EXT_MIN_ANG-1e-6){
       const r=opAng>=EXT_MIN_ANG-1e-6
        ?'Versetzter Parallelstoß zwischen Balken '+a.id+' und '+b.id
        :'Anschlusswinkel unter 30° zwischen Balken '+a.id+' und '+b.id+' ('+opAng.toFixed(1)+'°)';
       issues.push(r);
       [[a,ea],[b,eb]].forEach(([bm,s])=>invalidPts.push({beam_id:bm.id,slot:s,beams:[a.id,b.id],
        point:[r4(bm[s][0]),r4(bm[s][1])],angle:Math.round(opAng*100)/100,reason:r}));
       continue;
      }
      const hit=intersectLines(a.start,a.dir,b.start,b.dir)||[(a[ea][0]+b[eb][0])/2,(a[ea][1]+b[eb][1])/2];
      const ca=(a[ea+'_cut']&&a[ea+'_cut'].kind)||'square',cb=(b[eb+'_cut']&&b[eb+'_cut'].kind)||'square';
      const acute=Math.min(opAng,180-opAng);
      if(cb==='flush'&&ca!=='miter')planFlush(b,a,eb,acute);
      else if(ca==='flush'&&cb!=='miter')planFlush(a,b,ea,acute);
      else if(ca!=='bevel'&&cb!=='bevel'){
       const da=ea==='start'?a.dir:[-a.dir[0],-a.dir[1]],db=eb==='start'?b.dir:[-b.dir[0],-b.dir[1]];
       const bis=add(da,db),bl=len(bis);
       if(bl>1e-9){const ub=[bis[0]/bl,bis[1]/bl];let na=[-ub[1],ub[0]];if(dot(da,na)<0)na=[-na[0],-na[1]];
        const hs=Math.max(0.25,Math.sin(opAng*Math.PI/360)),reach=(a.width+b.width)/hs;
        exts[a.id][ea]=Math.max(exts[a.id][ea],len(sub(hit,a[ea]))+reach);
        exts[b.id][eb]=Math.max(exts[b.id][eb],len(sub(hit,b[eb]))+reach);
        clips[a.id].push([hit,na]);clips[b.id].push([hit,[-na[0],-na[1]]])}
      }
      const jid='end:'+a.id+':'+ea;
      joints.push({id:jid,kind:'corner_joint',beams:[a.id,b.id],slots:{[a.id]:ea,[b.id]:eb},
       connector:resolveConn(connMap,jid,DEF_CORNER),angle:Math.round(opAng*100)/100,point:[r4(hit[0]),r4(hit[1])]});
      continue;
     }
     if(ang<MIN_ANG-1e-6){
      const r='Anschlusswinkel unter 30° zwischen Balken '+a.id+' und '+b.id+' ('+ang.toFixed(1)+'°)';
      issues.push(r);
      [[a,ae],[b,be]].forEach(([bm,sl])=>sl.forEach(s=>invalidPts.push({beam_id:bm.id,slot:s,beams:[a.id,b.id],
       point:[r4(bm[s][0]),r4(bm[s][1])],angle:Math.round(ang*100)/100,reason:r})));
      continue;
     }
     if(ae.length)ae.forEach(s=>addEnd(a,b,s,ang));else be.forEach(s=>addEnd(b,a,s,ang));
     continue;
    }
    const hit=segHit(a.start,a.end,b.start,b.end);
    if(hit){
     if(ang<MIN_ANG-1e-6){
      const r='Überblattungswinkel unter 30° zwischen Balken '+a.id+' und '+b.id+' ('+ang.toFixed(1)+'°)';
      issues.push(r);invalidPts.push({beams:[a.id,b.id],point:[r4(hit[0]),r4(hit[1])],angle:Math.round(ang*100)/100,reason:r});
     }else pendingLaps.push([a,b,ang,hit]);
     continue;
    }
    const ov=clipPoly(a.poly,b.poly);
    if(polyArea(ov)>1e-6){
     const c=centroid(ov),r=(ang<MIN_ANG-1e-6?'Balken überlappen bei Winkel unter 30°: ':'Balken überlappen ohne gültige Verbindung: ')+a.id+' und '+b.id;
     issues.push(r);invalidPts.push({beams:[a.id,b.id],point:[r4(c[0]),r4(c[1])],angle:Math.round(ang*100)/100,reason:r});
    }
   }
  }
  beams.forEach(b=>{
   const es=exts[b.id].start,ee=exts[b.id].end;
   if(!clips[b.id].length&&es<=0&&ee<=0)return;
   const st=es>0?add(b.start,sc(b.dir,-es)):b.start,en=ee>0?add(b.end,sc(b.dir,ee)):b.end;
   let p=beamPoly(st,en,b.width,es>0?null:b.start_cut,ee>0?null:b.end_cut);
   clips[b.id].forEach(([o,n])=>{p=clipHalfPlane(p,o,n)});
   if(p.length>=3&&polyArea(p)>EPS)b.poly=ccw(p);
  });
  pendingLaps.forEach(([a,b,ang,pt])=>{
   const ov=clipPoly(a.poly,b.poly);if(polyArea(ov)<=EPS)return;
   const ids=[a.id,b.id].sort(),hid='cross:'+ids[0]+':'+ids[1];
   halfLaps.push({id:hid,kind:'half_lap',beams:[a.id,b.id],connector:resolveConn(connMap,hid,DEF_LAP),
    angle:Math.round(ang*100)/100,point:[r4(pt[0]),r4(pt[1])],polygon:ccw(ov)});
  });
  beams.forEach(b=>{
   const inside=parts.reduce((s,pt)=>s+polyArea(clipPoly(b.poly,pt)),0);
   if(polyArea(b.poly)-inside>1e-4)addErr(b.id,'Balken '+b.id+' ragt über Wand oder Dachprofil hinaus');
   opRects.forEach(op=>{if(polyArea(clipPoly(b.poly,op.poly))>1e-4)addErr(b.id,'Balken '+b.id+' kollidiert mit Öffnung '+op.id)});
   corners.forEach(c=>{if(polyArea(clipPoly(b.poly,c.poly))>1e-4)addErr(b.id,'Balken '+b.id+' liegt im Eck-/Anschlussbereich von '+c.name)});
  });

  const edgeJoints=[];
  beams.forEach(b=>{
   const half=b.width/2;let matched=null;
   for(const e of edges){
    const ev=sub(e.b,e.a),el_=len(ev);if(el_<=1e-6)continue;
    const ed=[ev[0]/el_,ev[1]/el_];if(angleDeg(b.dir,ed)>EDGE_ANG_TOL)continue;
    const dist=Math.abs(cross(ed,sub(b.start,e.a)));if(Math.abs(dist-half)>EDGE_DIST_TOL)continue;
    const s0=dot(sub(b.start,e.a),ed),s1=dot(sub(b.end,e.a),ed);
    if(Math.max(s0,s1)>=-0.02&&Math.min(s0,s1)<=el_+0.02){matched=e.label;break}
   }
   if(!matched)return;
   ['start','end'].forEach(slot=>{
    const jid='edge:'+b.id+':'+slot;
    edgeJoints.push({id:jid,kind:'wall_edge',beams:[b.id],beam_id:b.id,slot,edge:matched,
     connector:resolveConn(connMap,jid,DEF_EDGE),point:[r4(b[slot][0]),r4(b[slot][1])]});
   });
  });

  const endMap={},edgeMap={},badSlot={},extraBad=[];
  joints.forEach(j=>{if(j.kind==='corner_joint'||j.kind==='extension_joint'){Object.entries(j.slots||{}).forEach(([bid,sl])=>{endMap[bid+':'+sl]=j})}else if(j.beam_id&&j.slot)endMap[j.beam_id+':'+j.slot]=j});
  edgeJoints.forEach(e=>{edgeMap[e.beam_id+':'+e.slot]=e});
  invalidPts.forEach(inv=>{if(inv.beam_id&&inv.slot)badSlot[inv.beam_id+':'+inv.slot]=inv;else extraBad.push(inv)});
  const markers=[];
  beams.forEach(b=>{
   const errs=beamErrors[b.id]||[];
   ['start','end'].forEach(slot=>{
    const key=b.id+':'+slot,pt=[r4(b[slot][0]),r4(b[slot][1])];
    if(badSlot[key])markers.push({id:'bad:'+key,beam_id:b.id,slot,beams:badSlot[key].beams,point:pt,status:'red',kind:'invalid',reason:badSlot[key].reason});
    else if(errs.length)markers.push({id:'bad:'+key,beam_id:b.id,slot,beams:[b.id],point:pt,status:'red',kind:'invalid',reason:errs[0]});
    else if(endMap[key]){const j=endMap[key];markers.push({id:j.id,beam_id:b.id,slot,beams:j.beams,point:pt,status:'green',kind:j.kind,connector:j.connector,angle:j.angle})}
    else if(edgeMap[key]){const e=edgeMap[key];markers.push({id:e.id,beam_id:b.id,slot,beams:[b.id],point:pt,status:'green',kind:'wall_edge',connector:e.connector,edge:e.edge})}
    else markers.push({id:'free:'+key,beam_id:b.id,slot,beams:[b.id],point:pt,status:'blue',kind:'free_end'});
   });
  });
  halfLaps.forEach(h=>markers.push({id:h.id,beams:h.beams,point:h.point,status:'green',kind:'half_lap',connector:h.connector,angle:h.angle}));
  extraBad.forEach((inv,idx)=>markers.push({id:'bad:x:'+idx,beams:inv.beams,point:inv.point,status:'red',kind:'invalid',reason:inv.reason,angle:inv.angle}));
  return {beams,joints:[...joints,...edgeJoints],half_laps:halfLaps,markers,issues,beamErrors,valid:issues.length===0};
 }

 function projectToSeg(pt,a,b){
  const e=sub(b,a),l2=dot(e,e);if(l2<=1e-12)return {pt:a,dist:len(sub(pt,a)),t:0};
  const t=Math.max(0,Math.min(1,dot(sub(pt,a),e)/l2)),p=add(a,sc(e,t));
  return {pt:p,dist:len(sub(pt,p)),t};
 }
 function snapPoint(rawUz,ctx){
  const base=[r4(rawUz[0]),r4(rawUz[1])];
  if(!ctx||!ctx.enabled||ctx.altKey)return {point:base,snapped:false,guides:[]};
  const tol=Math.max(0.025,Math.min(0.15,14/Math.max(10,ctx.scalePx||100)));
  let p=[base[0],base[1]];const guides=[];let snapped=false;
  const others=(ctx.beams||[]).filter(b=>b.id!==ctx.selfId);
  if(ctx.anchor){
   const dv=sub(p,ctx.anchor),dl=len(dv);
   if(dl>0.03){
    let extSnapped=false;
    for(const b of others){
     const bd=sub(b.end,b.start),bl=len(bd);if(bl<=1e-6)continue;
     const u=[bd[0]/bl,bd[1]/bl];
     let ed=null;
     if(len(sub(ctx.anchor,b.end))<=CONTACT_TOL)ed=u;
     else if(len(sub(ctx.anchor,b.start))<=CONTACT_TOL)ed=[-u[0],-u[1]];
     if(ed){
      const cosA=dot([dv[0]/dl,dv[1]/dl],ed);
      if(cosA>=Math.cos(4.0*Math.PI/180)){
       p=add(ctx.anchor,sc(ed,dl));snapped=true;extSnapped=true;guides.push([ctx.anchor,p]);break;
      }
     }
    }
    if(!extSnapped){
     const ang=Math.atan2(dv[1],dv[0])*180/Math.PI,nearest=Math.round(ang/45)*45;
     if(Math.abs(ang-nearest)<=4.0){
      const rad=nearest*Math.PI/180;p=[ctx.anchor[0]+Math.cos(rad)*dl,ctx.anchor[1]+Math.sin(rad)*dl];snapped=true;
     }
    }
   }
  }
  let bestPt=null,bestD=tol;
  others.forEach(b=>{[b.start,b.end].forEach(ep=>{const d=len(sub(p,ep));if(d<bestD){bestD=d;bestPt=ep}})});
  if(bestPt)return {point:[r4(bestPt[0]),r4(bestPt[1])],snapped:true,guides:[]};

  const lines=[];const half=(ctx.beamWidth||0.1)/2;
  others.forEach(b=>{
   const dv=sub(b.end,b.start),bl=len(dv);if(bl<=1e-6)return;
   const d=[dv[0]/bl,dv[1]/bl],n=[-d[1],d[0]],bh=(b.width||0.1)/2;
   lines.push({a:b.start,b:b.end,prio:1});
   lines.push({a:add(b.start,sc(n,bh)),b:add(b.end,sc(n,bh)),prio:2});
   lines.push({a:add(b.start,sc(n,-bh)),b:add(b.end,sc(n,-bh)),prio:2});
  });
  const corners=cornerZones(ctx.w,ctx.joinsList),edges=wallEdges(ctx.w,corners);
  edges.forEach(e=>{
   const ev=sub(e.b,e.a),el_=len(ev);if(el_<=1e-6)return;
   const ed=[ev[0]/el_,ev[1]/el_],en=[-ed[1],ed[0]];
   lines.push({a:add(e.a,sc(en,half)),b:add(e.b,sc(en,half)),prio:1});
   lines.push({a:add(e.a,sc(en,-half)),b:add(e.b,sc(en,-half)),prio:1});
   lines.push({a:e.a,b:e.b,prio:3});
  });
  let hits=lines.map(ln=>({ln,pr:projectToSeg(p,ln.a,ln.b)})).filter(x=>x.pr.dist<=tol);
  hits.sort((x,y)=>(x.pr.dist+x.ln.prio*0.003)-(y.pr.dist+y.ln.prio*0.003));
  if(hits.length){
   const h1=hits[0];p=h1.pr.pt;snapped=true;guides.push([h1.ln.a,h1.ln.b]);
   const d1=sub(h1.ln.b,h1.ln.a),l1=len(d1),u1=[d1[0]/l1,d1[1]/l1];
   const h2=hits.slice(1).find(x=>{const d2=sub(x.ln.b,x.ln.a),l2=len(d2);return l2>1e-6&&angleDeg(u1,[d2[0]/l2,d2[1]/l2])>15});
   if(h2){
    const ip=intersectLines(h1.ln.a,sub(h1.ln.b,h1.ln.a),h2.ln.a,sub(h2.ln.b,h2.ln.a));
    if(ip&&len(sub(ip,base))<=tol*1.5){p=ip;guides.push([h2.ln.a,h2.ln.b])}
   }
  }
  return {point:[r4(p[0]),r4(p[1])],snapped,guides};
 }
 function snapMove(s0,e0,du,dz,ctx){
  const ns=[r4(s0[0]+du),r4(s0[1]+dz)],ne=[r4(e0[0]+du),r4(e0[1]+dz)];
  if(!ctx||!ctx.enabled||ctx.altKey)return {start:ns,end:ne,guides:[]};
  const tol=Math.max(0.025,Math.min(0.15,14/Math.max(10,ctx.scalePx||100)));
  const dv=sub(ne,ns),bl=len(dv);if(bl<=1e-6)return {start:ns,end:ne,guides:[]};
  const bd=[dv[0]/bl,dv[1]/bl],half=(ctx.beamWidth||0.1)/2;
  const corners=cornerZones(ctx.w,ctx.joinsList),edges=wallEdges(ctx.w,corners);
  let bestShift=null,bestD=tol,guide=null;
  edges.forEach(e=>{
   const ev=sub(e.b,e.a),el_=len(ev);if(el_<=1e-6)return;
   const ed=[ev[0]/el_,ev[1]/el_],en=[-ed[1],ed[0]];
   if(angleDeg(bd,ed)>EDGE_ANG_TOL)return;
   const signed=cross(ed,sub(ns,e.a));
   for(const target of [half,-half]){
    const err=target-signed;
    if(Math.abs(err)<bestD){bestD=Math.abs(err);bestShift=sc(en,err);guide=[e.a,e.b]}
   }
  });
  if(bestShift)return {start:[r4(ns[0]+bestShift[0]),r4(ns[1]+bestShift[1])],end:[r4(ne[0]+bestShift[0]),r4(ne[1]+bestShift[1])],guides:[guide]};
  return {start:ns,end:ne,guides:[]};
 }

 const Geo={CONNECTORS,connectorLabel,beamPoly,clipPoly,clipHalfPlane,polyArea,containsOrTouches,
  wallParts,cornerZones,wallEdges,analyzeDraft,snapPoint,snapMove};
 if(typeof module!=='undefined'&&module.exports){module.exports=Geo}
 else{root.TimberFrameGeo=Geo}
})(typeof window!=='undefined'?window:globalThis);
