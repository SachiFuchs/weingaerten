// TGA runs, fittings, penetrations and terminals (waste_water, water_supply, electrical) on /waende:
// 2D wall elevation (TgaWall.draw) and 3D preview filtering (TgaWall.near3d).
window.TgaWall=(()=>{
 const FRONT=0.30,PEN_COLOR='#E5332A',BOX_COLOR='#9EA3A8';
 const FIT_DE={bend:'Bogen',branch:'Abzweig',adapter:'Übergang',plug:'Stopfen'};
 const LINE_DE={ht:'HT',kg:'KG'};
 const faceOf=w=>w.category==='exterior_wall'?(view==='outside'?'outside':'inside'):(view==='outside'?'left':'right');
 const unit2=w=>{const dx=w.end[0]-w.start[0],dy=w.end[1]-w.start[1],l=Math.hypot(dx,dy);return [dx/l,dy/l]};
 function faceT(w,f){const s=w.start,n=w.normal_in,ts=w.footprint.map(p=>(p[0]-s[0])*n[0]+(p[1]-s[1])*n[1]);
  return ['outside','left'].includes(f)?[Math.min(...ts),-1]:[Math.max(...ts),1]}
 function proj(w,f,P){const s=w.start,d=unit2(w),n=w.normal_in,[t,sg]=faceT(w,f);
  return [(P[0]-s[0])*d[0]+(P[1]-s[1])*d[1],P[2]-w.z0,((P[0]-s[0])*n[0]+(P[1]-s[1])*n[1]-t)*sg]}
 function unproj(w,f,v){const s=w.start,d=unit2(w),n=w.normal_in,[t,sg]=faceT(w,f);
  return [s[0]+d[0]*v[0]+n[0]*(t+sg*v[2]),s[1]+d[1]*v[0]+n[1]*(t+sg*v[2]),w.z0+v[1]]}
 // 3D Liang-Barsky slab clip against [[uMin,uMax],[zMin,zMax],[depMin,depMax]]
 function clipSeg(a,b,bounds){let t0=0,t1=1;
  for(let i=0;i<3;i++){const [lo,hi]=bounds[i],d=b[i]-a[i];
   if(Math.abs(d)<1e-9){if(a[i]<lo-1e-6||a[i]>hi+1e-6)return null}
   else{let ta=(lo-a[i])/d,tb=(hi-a[i])/d;if(ta>tb)[ta,tb]=[tb,ta];t0=Math.max(t0,ta);t1=Math.min(t1,tb);if(t0>t1+1e-6)return null}}
  if(t0>t1)t0=t1=(t0+t1)/2;
  return [[0,1,2].map(i=>a[i]+(b[i]-a[i])*t0),[0,1,2].map(i=>a[i]+(b[i]-a[i])*t1)]}
 const inBox=(v,bounds,eps=1e-3)=>[0,1,2].every(i=>v[i]>=bounds[i][0]-eps&&v[i]<=bounds[i][1]+eps);
 const depthText=(d0,d1)=>{const d=(d0+d1)/2;return d>=0?'vor der Wand ('+num(cmv(d))+' cm)':'in der Wand ('+num(cmv(-d))+' cm tief)'};
 const est=x=>x?' (geschätzt)':'';
 function tipOn(el,lines){const clean=lines.filter(Boolean);el.addEventListener('pointermove',ev=>showTip(ev,clean));el.addEventListener('pointerleave',hideTip)}
 function drawPipe(g,w,p0,p1,r,color,outline,lines){
  const x0=sx(w,p0[0]),y0=sz(w,p0[1]),x1=sx(w,p1[0]),y1=sz(w,p1[1]);
  const inside=p0[2]<-1e-3&&p1[2]<-1e-3;
  if(Math.hypot(x1-x0,y1-y0)<1){
   const c=sv('circle',{cx:x0,cy:y0,r:r/2,fill:color,stroke:outline,'stroke-width':1,'stroke-dasharray':inside?'3 2':'none'});
   tipOn(c,lines);g.appendChild(c);return}
  const l0=sv('line',{x1:x0,y1:y0,x2:x1,y2:y1,stroke:outline,'stroke-width':r+2,'stroke-linecap':'round','stroke-dasharray':inside?'6 3':'none'});
  const l1=sv('line',{x1:x0,y1:y0,x2:x1,y2:y1,stroke:color,'stroke-width':r,'stroke-linecap':'round','stroke-opacity':inside?.55:1});
  tipOn(l0,lines);tipOn(l1,lines);g.appendChild(l0);g.appendChild(l1)}
 function drawPen(g,w,f,pen,wallRef){if(pen.kind!=='through'||pen.element!==wallRef||!pen.position)return;
  const v=proj(w,f,pen.position),c=sv('circle',{cx:sx(w,v[0]),cy:sz(w,v[1]),r:Math.max(5,(pen.core_drill||0.07)/2*S),fill:'none',stroke:PEN_COLOR,'stroke-width':2});
  tipOn(c,['Durchbruch '+(pen.element_name||pen.element)+est(pen.estimated),pen.run_name||pen.run,'Kernbohrung Ø '+num(cmv(pen.core_drill||0.07))+' cm']);g.appendChild(c)}
 function draw(w){const f=faceOf(w),[fa,fb]=faceRange(w,view),bounds=[[fa,fb],[0,w.height],[-w.thickness,FRONT]],wallRef='wall:'+ST.id+'/'+w.id;
  const g=sv('g',{class:'tga-wall'});
  const ww=H.waste_water;
  if(ww){
   (ww.runs||[]).forEach(run=>{const r=Math.max(3,(run.outer_diameter||0.05)*S);
    (run.segments||[]).forEach(seg=>{const cl=clipSeg(proj(w,f,seg.from),proj(w,f,seg.to),bounds);if(!cl)return;
     const sl=seg.slope==null?'senkrecht':num((seg.slope*100).toFixed(1))+' %';
     drawPipe(g,w,cl[0],cl[1],r,run.color||'#9AA0A6','#555',[
      (run.name||run.id)+est(run.estimated),run.component_name||run.component,
      (LINE_DE[run.line]||(run.line||'').toUpperCase())+' DN '+run.dn+', Ø '+num(cmv(run.outer_diameter||0.05))+' cm',
      'Abschnitt '+num((seg.length||0).toFixed(2))+' m, Gefälle '+sl,depthText(cl[0][2],cl[1][2])])})});
   (ww.parts||[]).forEach(p=>{if(!p.position)return;const v=proj(w,f,p.position);if(!inBox(v,bounds,0.01))return;
    const run=(ww.runs||[]).find(x=>x.id===p.run),r=Math.max(3,(p.outer_diameter||0.05)*S*0.65);
    const c=sv('circle',{cx:sx(w,v[0]),cy:sz(w,v[1]),r,fill:p.estimated?'#E0A030':(run?run.color:'#888'),stroke:'#444','stroke-width':1});
    tipOn(c,[(FIT_DE[p.fitting_type]||p.fitting_type||'Formteil')+': '+(p.name||p.component)+est(p.estimated),p.run_name||p.run,p.angle!=null?'Winkel '+p.angle+'°':null]);
    g.appendChild(c)});
   (ww.penetrations||[]).forEach(p=>drawPen(g,w,f,p,wallRef));
   (ww.terminals||[]).forEach(t=>{if(!t.position||(t.wall&&t.wall!==w.id))return;const v=proj(w,f,t.position);if(!inBox(v,bounds,0.005))return;
    const c=sv('circle',{cx:sx(w,v[0]),cy:sz(w,v[1]),r:Math.max(5,0.045*S),fill:'#2B6CB0',stroke:'#fff','stroke-width':1.5});
    tipOn(c,[(t.name||t.id)+est(t.estimated),t.component_name||t.component,'Höhe '+num(cmv(v[1]))+' cm',depthText(v[2],v[2])]);g.appendChild(c)})}
  const tw=H.water_supply;
  if(tw){
   (tw.runs||[]).forEach(run=>{const r=Math.max(2.5,(run.outer_diameter||0.02)*S);
    (run.segments||[]).forEach(seg=>{const cl=clipSeg(proj(w,f,seg.from),proj(w,f,seg.to),bounds);if(!cl)return;
     drawPipe(g,w,cl[0],cl[1],r,run.color||'#3E8E41','#444',[
      (run.name||run.id)+est(run.estimated),(run.medium_name||'')+' PPR DN '+run.dn,run.component_name||run.component,
      'Leitung gesamt '+num((run.length||0).toFixed(2))+' m',depthText(cl[0][2],cl[1][2])])})});
   (tw.penetrations||[]).forEach(p=>drawPen(g,w,f,p,wallRef));
   (tw.terminals||[]).forEach(t=>{if(!t.position||(t.wall&&t.wall!==w.id))return;const v=proj(w,f,t.position);if(!inBox(v,bounds,0.005))return;
    const run=(tw.runs||[]).find(x=>x.to===t.ref||x.from===t.ref),col=run?run.color:'#3E8E41';
    const cx=sx(w,v[0]),cy=sz(w,v[1]),lines=[(t.name||t.id)+est(t.estimated),t.component_name||t.component,'Höhe '+num(cmv(v[1]))+' cm',depthText(v[2],v[2])];
    if(t.terminal_type==='wall_plate'){
     const c=sv('circle',{cx,cy,r:Math.max(5,0.03*S),fill:col,stroke:'#fff','stroke-width':1.5}),dot=sv('circle',{cx,cy,r:Math.max(1.5,0.008*S),fill:'#fff','pointer-events':'none'});
     tipOn(c,lines);g.appendChild(c);g.appendChild(dot)}
    else{const c=sv('circle',{cx,cy,r:Math.max(4,0.02*S),fill:col,stroke:'#fff','stroke-width':1});tipOn(c,lines);g.appendChild(c)}})}
  const el=H.electrical;
  if(el){
   (el.runs||[]).forEach(run=>{const rc=Math.max(4,(run.outer_diameter||0.02)*S),rk=Math.max(2,(run.cable_diameter||0.01)*S),col=run.color||'#E53935',ccol=run.conduit_color||'#B8BDC2';
    (run.segments||[]).forEach(seg=>{const cl=clipSeg(proj(w,f,seg.from),proj(w,f,seg.to),bounds);if(!cl)return;
     const x0=sx(w,cl[0][0]),y0=sz(w,cl[0][1]),x1=sx(w,cl[1][0]),y1=sz(w,cl[1][1]),inside=cl[0][2]<-1e-3&&cl[1][2]<-1e-3;
     const lines=[(run.name||run.id)+est(run.estimated),(run.label||'')+(run.conduit?' im Schutzrohr '+(run.conduit.size||''):''),
      'Rohr '+num((run.length||0).toFixed(2))+' m, Kabel '+num((run.cable_length||0).toFixed(2))+' m',depthText(cl[0][2],cl[1][2])];
     if(Math.hypot(x1-x0,y1-y0)<1){
      if(run.conduit){const o=sv('circle',{cx:x0,cy:y0,r:rc/2,fill:ccol,'fill-opacity':.7,stroke:'#555','stroke-width':1});tipOn(o,lines);g.appendChild(o)}
      const k=sv('circle',{cx:x0,cy:y0,r:rk/2,fill:col});tipOn(k,lines);g.appendChild(k);return}
     if(run.conduit){const o=sv('line',{x1:x0,y1:y0,x2:x1,y2:y1,stroke:ccol,'stroke-width':rc,'stroke-linecap':'round','stroke-opacity':inside?.45:.75});tipOn(o,lines);g.appendChild(o)}
     const k=sv('line',{x1:x0,y1:y0,x2:x1,y2:y1,stroke:col,'stroke-width':rk,'stroke-linecap':'round','stroke-dasharray':inside?'6 3':'none','stroke-opacity':inside?.65:1});
     tipOn(k,lines);g.appendChild(k)})});
   (el.penetrations||[]).forEach(p=>drawPen(g,w,f,p,wallRef));
   (el.terminals||[]).forEach(t=>{if(!t.position||(t.wall&&t.wall!==w.id))return;const v=proj(w,f,t.position);if(!inBox(v,bounds,0.005))return;
    const m=(t.size||'').match(/^(\d+)x(\d+)/),bw=m?+m[1]/1000:0.085,bh=m?+m[2]/1000:0.085;
    const rw=Math.max(8,bw*S),rh=Math.max(8,bh*S),inside=v[2]<-1e-3;
    const rc=sv('rect',{x:sx(w,v[0])-rw/2,y:sz(w,v[1])-rh/2,width:rw,height:rh,fill:BOX_COLOR,stroke:'#444','stroke-width':1.2,'stroke-dasharray':inside?'4 2':'none'});
    tipOn(rc,[(t.name||t.id)+est(t.estimated),t.component_name||t.component,'Höhe '+num(cmv(v[1]))+' cm',depthText(v[2],v[2])]);g.appendChild(rc)})}
  if(g.childNodes.length)svg.appendChild(g)}
 function near3d(w){const f=faceOf(w),us=Object.values(w.u_range||{}).flat();
  const bounds=[[Math.min(...us),Math.max(...us)],[0,w.height],[-w.thickness-FRONT,FRONT]],wallRef='wall:'+ST.id+'/'+w.id,out={};
  ['waste_water','water_supply','electrical'].forEach(k=>{const b=H[k];if(!b)return;
   const runs=(b.runs||[]).map(r=>{const segs=[];
    (r.segments||[]).forEach(s=>{const cl=clipSeg(proj(w,f,s.from),proj(w,f,s.to),bounds);
     if(cl)segs.push(Object.assign({},s,{from:unproj(w,f,cl[0]),to:unproj(w,f,cl[1])}))});
    if(!segs.length)return null;
    const copy=Object.assign({},r,{segments:segs});
    if(k==='electrical'&&r.open_end&&!(r.points&&r.points[0]&&inBox(proj(w,f,r.points[0]),bounds,0.02)))copy.open_end=null;
    return copy}).filter(Boolean);
   const parts=(b.parts||[]).filter(p=>p.position&&inBox(proj(w,f,p.position),bounds,0.02));
   const penetrations=(b.penetrations||[]).filter(p=>p.kind==='through'&&p.element===wallRef);
   const terminals=(b.terminals||[]).filter(t=>t.position&&(!t.wall||t.wall===w.id)&&inBox(proj(w,f,t.position),bounds,0.02));
   out[k]={runs,parts,penetrations,terminals}});
  return out}
 return {draw,near3d}})();
