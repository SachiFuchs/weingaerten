// /haus3d: three.js scene of the house  walls, floors, roof, stairs, coverings, heating and the other TGA layers, tooltips.
import * as THREE from 'three';
const H=JSON.parse(document.getElementById('house').textContent);
const SMART_RAW=JSON.parse((document.getElementById('smarttga')||{}).textContent||'{}');
const SMART_TGA=new Set(Array.isArray(SMART_RAW)?SMART_RAW:(SMART_RAW.tga_ids||[]));
let PART_LINKS=(!Array.isArray(SMART_RAW)&&SMART_RAW.part_links)?SMART_RAW.part_links:{};
const box=document.getElementById('scene3d');
const hk='weingaerten.scene3d.height';
box.style.height=(localStorage.getItem(hk)||Math.max(320,Math.round(innerHeight*0.6)))+'px';
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.shadowMap.enabled=true;renderer.shadowMap.autoUpdate=false;renderer.localClippingEnabled=true;
renderer.setPixelRatio(Math.min(devicePixelRatio,2));box.appendChild(renderer.domElement);
const labels=document.createElement('div');labels.style.cssText='position:absolute;inset:0;pointer-events:none';box.appendChild(labels);
const scene=new THREE.Scene();scene.background=new THREE.Color('#EEF2F6');
const bb=H.bbox||[0,0,10,10];const cx=(bb[0]+bb[2])/2,cz=(bb[1]+bb[3])/2;
const st=(H.storeys||[])[0]||{walls:[],rooms:[],elevation:0,height:2.75};
// every storey is drawn (checkbox per storey); walls, structure and ceilings carry absolute z, floors their storey elevation
const ALL=H.storeys||[];const allOf=k=>ALL.flatMap(s=>(s[k]||[]).map(e=>Object.assign(e,{_sid:s.id})));
const WALLS=allOf('walls'),STRUCT=allOf('structure'),CEILS=allOf('ceilings');
const ROOF=ALL.flatMap(s=>s.roof_structure?s.roof_structure.members.map(m=>Object.assign(m,{_sid:s.id,_est:s.roof_structure.estimated})):[]);
// roof covering: per storey its faces (layers between bottom and top plane) with holes for the openings
const COVER=ALL.filter(s=>s.roof_covering).map(s=>Object.assign(s.roof_covering,{_sid:s.id,_axis:s.roof&&s.roof.ridge_direction==='west_east'?1:0}));
const planXY=(c,a,b)=>c._axis===0?[a,b]:[b,a];
const rectOf=(c,o)=>[planXY(c,o.across[0],o.along[0]),planXY(c,o.across[1],o.along[0]),planXY(c,o.across[1],o.along[1]),planXY(c,o.across[0],o.along[1])];
const zAt=(pl,pts,f)=>f(...pts.map(p=>pl[0]*p[0]+pl[1]*p[1]+pl[2]));
const STAIRS=ALL.flatMap(s=>(s.stairs||[]).flatMap(t=>t.parts.map(p=>Object.assign(p,{_sid:s.id,_stair:t}))));
// light wells in front of basement windows: concrete parts and the grating as prisms
const WELLS=ALL.flatMap(s=>(s.light_wells||[]).flatMap(w=>w.parts.map(p=>Object.assign(p,{_sid:s.id,_well:w}))));
const FACADE=ALL.filter(s=>s.facade).flatMap(s=>s.facade.parts.map(p=>Object.assign(p,{_sid:s.id,_f:s.facade})));
// interior linings (Innendämmung) in front of wall faces: one prism per layer and piece
const LININGS=ALL.flatMap(s=>(s.linings||[]).flatMap(l=>l.parts.map(p=>Object.assign(p,{_sid:s.id,_lin:l}))));
// walls clad with boards: their outer layers up to the board layer are drawn as the board rows instead of slabs
const CLAD=new Map(FACADE.map(p=>[p._sid+'/'+p.wall,p.layer||0]));
// facade component per clad wall (Bauteil link in the tooltip of its wall layers)
const WALL_COMP=new Map(FACADE.filter(p=>p.component||p._f.component).map(p=>[p._sid+'/'+p.wall,p.component||p._f.component]));
// floor build-ups (layers per room rect) and floor heating (pipes as lines in the heated layer)
const FLOORS=allOf('floors');const HEAT=ALL.filter(s=>s.heating).map(s=>Object.assign(s.heating,{_sid:s.id}));
// every heating pipe is drawn in one orange, whatever the circuit
const PIPE_COLOR='#E64A19',PIPE_RETURN_COLOR='#A67982';
const floorOf=(s,name)=>(s.floors||[]).find(f=>f.rooms.some(x=>x.name===name));
const storeyBox=id=>document.getElementById('geschoss3d-'+id);
const shown=id=>{const b=storeyBox(id);return !b||b.checked};
const span=Math.max(bb[2]-bb[0],bb[3]-bb[1]);
const camera=new THREE.PerspectiveCamera(45,1,0.05,500);
const homeTarget=new THREE.Vector3(cx,st.elevation+st.height/2,cz);
const dist=span*1.6+4;const pol=35*Math.PI/180;
const homePos=new THREE.Vector3(cx+dist*Math.sin(pol)*0.7071,homeTarget.y+dist*Math.cos(pol),cz+dist*Math.sin(pol)*0.7071);
let defaultViewpoint=null;
try{const dvEl=document.getElementById('defaultviewpoint');const dv=dvEl?JSON.parse(dvEl.textContent||'null'):null;
 if(dv&&Array.isArray(dv.pos)&&dv.pos.length===3&&Array.isArray(dv.focus)&&dv.focus.length===3)defaultViewpoint=dv}catch(_){defaultViewpoint=null}
camera.rotation.order='YXZ';
const v=new THREE.Vector3();
let viewW=0,viewH=0,rafId=0,dragging=false;
function updateLabels(){if(!beschr.checked||!viewW||!viewH)return;
 floors.forEach(r=>{if(!r._mesh.visible){r._label.style.display='none';return}
  v.copy(r._pos).project(camera);const vis=v.z<1;r._label.style.display=vis?'block':'none';
  if(vis){r._label.style.left=((v.x+1)/2*viewW)+'px';r._label.style.top=((1-v.y)/2*viewH)+'px'}})}
function renderFrame(){rafId=0;renderer.render(scene,camera);updateLabels();if(typeof PhotoPanel3d!=='undefined'&&PhotoPanel3d.onCameraMoved)PhotoPanel3d.onCameraMoved()}
function requestRender(){if(!rafId)rafId=requestAnimationFrame(renderFrame)}
// Bottom-right mouse-action HUD symbol (display only): shows the active button mode, turns/tilts the head and highlights the moved direction/wheel
// modes: 1 = left (look around, wheel = tilt head), 2 = right (move, wheel = down/up), 3 = both (orbit around the ★ pivot), 'z' = wheel only (zoom)
function createMouseHud(container){
 const NS='http://www.w3.org/2000/svg';
 const se=(tag,attrs,parent)=>{const el=document.createElementNS(NS,tag);
  for(const k in attrs)el.setAttribute(k,attrs[k]);if(parent)parent.appendChild(el);return el};
 const root=document.createElement('div');root.id='hud3d';root.setAttribute('aria-hidden','true');
 const svg=se('svg',{viewBox:'0 0 110 128'},root);
 const lbl=document.createElement('div');lbl.className='hudlbl';root.appendChild(lbl);container.appendChild(root);
 const btnL=se('path',{d:'M 55,6 A 20,20 0 0,0 35,26 L 35,40 L 55,40 Z',fill:'#fff',stroke:'#222','stroke-width':'2.2'},svg);
 const btnR=se('path',{d:'M 55,6 A 20,20 0 0,1 75,26 L 75,40 L 55,40 Z',fill:'#fff',stroke:'#222','stroke-width':'2.2'},svg);
 const wheelEl=se('rect',{class:'wheel',x:51,y:13,width:8,height:17,rx:3.5,fill:'#4472C4',stroke:'#222','stroke-width':'1.4'},svg);
 const person=(p,cx,cy,s=1)=>{
  se('circle',{cx,cy:cy-11*s,r:6.5*s,fill:'#4472C4',stroke:'#2B4C8C','stroke-width':'1.2'},p);
  se('circle',{cx:cx-2.2*s,cy:cy-12*s,r:0.9*s,fill:'#fff'},p);
  se('circle',{cx:cx+2.2*s,cy:cy-12*s,r:0.9*s,fill:'#fff'},p);
  se('path',{d:`M ${cx-2.4*s},${cy-9.2*s} Q ${cx},${cy-7.2*s} ${cx+2.4*s},${cy-9.2*s}`,fill:'none',stroke:'#fff','stroke-width':'0.9','stroke-linecap':'round'},p);
  se('path',{d:`M ${cx-9.5*s},${cy+10*s} L ${cx-9.5*s},${cy+1*s} Q ${cx-9.5*s},${cy-4*s} ${cx},${cy-4*s} Q ${cx+9.5*s},${cy-4*s} ${cx+9.5*s},${cy+1*s} L ${cx+9.5*s},${cy+10*s} Z`,fill:'#4472C4',stroke:'#2B4C8C','stroke-width':'1.2'},p)};
 const head=(g,x2,y2,ux,uy,hl,hw,col)=>{const bx=x2-ux*hl,by=y2-uy*hl;
  se('polygon',{class:'head',points:`${x2},${y2} ${bx-uy*hw},${by+ux*hw} ${bx+uy*hw},${by-ux*hw}`,fill:col,stroke:col,'stroke-width':'0.6'},g);return [bx,by]};
 const arrow=(p,dir,x1,y1,x2,y2,w=2.8,col='#ED7D31')=>{
  const g=se('g',{class:'arr','data-dir':dir},p);
  const dx=x2-x1,dy=y2-y1,len=Math.hypot(dx,dy)||1;
  const [bx,by]=head(g,x2,y2,dx/len,dy/len,6.5,4.2,col);
  se('line',{class:'shaft',x1,y1,x2:bx,y2:by,stroke:col,'stroke-width':w,'stroke-linecap':'round'},g);
  return g};
 // quadratic curved arrow; the head follows the tangent at the end point
 const qarrow=(p,dir,x1,y1,qx,qy,x2,y2,col='#E5A800')=>{
  const g=se('g',{class:'arr','data-dir':dir},p);
  se('path',{class:'shaft',d:`M ${x1},${y1} Q ${qx},${qy} ${x2},${y2}`,fill:'none',stroke:col,'stroke-width':'2.6','stroke-linecap':'round'},g);
  const tx=x2-qx,ty=y2-qy,tl=Math.hypot(tx,ty)||1;head(g,x2,y2,tx/tl,ty/tl,6,3.8,col);
  return g};
 const curved=(p,dir,d,tx,ty,ux,uy,col='#E5A800')=>{
  const g=se('g',{class:'arr','data-dir':dir},p);
  se('path',{class:'shaft',d,fill:'none',stroke:col,'stroke-width':'2.6','stroke-linecap':'round'},g);
  head(g,tx,ty,ux,uy,6,3.8,col);return g};
 const WHEEL_COL='#8E44AD';
 // 1: look around: front view of the head (turns with the view, tilts with the roll angle)
 const gL=se('g',{},svg);
 se('line',{x1:26,y1:92,x2:84,y2:92,stroke:'#94a3b8','stroke-width':'1','stroke-dasharray':'2 2'},gL);
 const headG=se('g',{class:'head3d'},gL);
 se('ellipse',{cx:41.6,cy:92,rx:2.2,ry:3.6,fill:'#4472C4',stroke:'#2B4C8C','stroke-width':'1'},headG);
 se('ellipse',{cx:68.4,cy:92,rx:2.2,ry:3.6,fill:'#4472C4',stroke:'#2B4C8C','stroke-width':'1'},headG);
 se('circle',{cx:55,cy:92,r:13,fill:'#4472C4',stroke:'#2B4C8C','stroke-width':'1.4'},headG);
 const face=se('g',{class:'face3d'},headG);
 [50.5,59.5].forEach(x=>{se('circle',{cx:x,cy:89,r:2.4,fill:'#fff'},face);se('circle',{cx:x,cy:89,r:1.1,fill:'#1e293b'},face)});
 se('path',{d:'M 55,90.5 L 53.8,95 L 56.2,95',fill:'none',stroke:'#fff','stroke-width':'1','stroke-linecap':'round','stroke-linejoin':'round'},face);
 se('path',{d:'M 51,98.8 Q 55,101.4 59,98.8',fill:'none',stroke:'#fff','stroke-width':'1','stroke-linecap':'round'},face);
 qarrow(gL,'left',41,104,28,107,16,98);qarrow(gL,'right',69,104,82,107,94,98);
 arrow(gL,'up',55,77,55,56,2.8,'#E5A800');arrow(gL,'down',55,107,55,126,2.8,'#E5A800');
 qarrow(gL,'roll-l',49,73,36,72,33,86,WHEEL_COL);qarrow(gL,'roll-r',61,73,74,72,77,86,WHEEL_COL);
 // 2: move: person with floor arrows (forward/back/left/right) and wheel arrows (up/down)
 const gM=se('g',{},svg);person(gM,55,86,1);
 arrow(gM,'up',55,65,55,49,2.8,WHEEL_COL);arrow(gM,'down',55,101,55,121,2.8,WHEEL_COL);
 arrow(gM,'left',41,86,19,86);arrow(gM,'right',69,86,91,86);
 arrow(gM,'fwd',62,80,84,58);arrow(gM,'back',48,92,26,114);
 // 3: orbit around the pivot (★) on a constant radius
 const gO=se('g',{},svg);person(gO,55,112,0.6);
 se('rect',{x:61,y:60,width:3.5,height:6,fill:'#1e293b'},gO);
 se('rect',{x:46,y:70,width:18,height:14,fill:'#1e293b'},gO);
 se('path',{d:'M 42,71 L 55,59 L 68,71',fill:'none',stroke:'#1e293b','stroke-width':'3','stroke-linecap':'round','stroke-linejoin':'round'},gO);
 se('text',{x:55,y:82,'text-anchor':'middle','font-size':'13',fill:'#FFC400',stroke:'#7a5a00','stroke-width':'0.5'},gO).textContent='★';
 curved(gO,'left','M 36,105 C 12,102 12,68 35,66',35,66,0.95,-0.15);
 curved(gO,'right','M 74,105 C 98,102 98,68 75,66',75,66,-0.95,-0.15);
 curved(gO,'up','M 43,63 C 41,50 47,44 55,44',55,44,1,0);
 curved(gO,'down','M 58,44 C 66,44 71,51 69,62',69,62,-0.2,0.98);
 // z: wheel without button: optical zoom
 const gZ=se('g',{},svg);person(gZ,55,96,1);
 const zi=arrow(gZ,'zoom-in',73,72,93,53,3.8,'#E5A800');
 se('text',{x:92,y:70,'font-size':'13','font-weight':'bold',fill:'#C68A00'},zi).textContent='+';
 const zo=arrow(gZ,'zoom-out',37,72,17,53,3.8,'#E5A800');
 se('text',{x:10,y:70,'font-size':'13','font-weight':'bold',fill:'#C68A00'},zo).textContent='−';
 const layers={1:gL,2:gM,3:gO,z:gZ};
 const labelsText={1:'Umschauen',2:'Bewegen',3:'Umkreisen ★',z:'Zoom'};
 let curLayer=gL,hiTimer=0,hideTimer=0,faceTimer=0;
 const clearHi=()=>{svg.querySelectorAll('.arr.hi').forEach(x=>x.classList.remove('hi'));wheelEl.classList.remove('hi')};
 function show(mode){
  clearTimeout(hideTimer);hideTimer=0;
  btnL.setAttribute('fill',(mode===1||mode===3)?'#3a3a3a':'#ffffff');
  btnR.setAttribute('fill',(mode===2||mode===3)?'#3a3a3a':'#ffffff');
  Object.values(layers).forEach(g=>g.style.display='none');
  curLayer=layers[mode]||gL;curLayer.style.display='';
  lbl.textContent=labelsText[mode]||'';
  root.classList.add('on')}
 function pulse(dirs,useWheel,autoHideMs){
  clearTimeout(hiTimer);clearTimeout(hideTimer);clearHi();
  (dirs||[]).forEach(d=>{const el=curLayer.querySelector('.arr[data-dir="'+d+'"]');if(el)el.classList.add('hi')});
  if(useWheel)wheelEl.classList.add('hi');
  hiTimer=setTimeout(clearHi,useWheel?260:180);
  if(autoHideMs)hideTimer=setTimeout(hide,autoHideMs)}
 // head tilt = current roll angle (positive roll = head tilted to the left)
 function setRoll(r){headG.setAttribute('transform','rotate('+(-r*180/Math.PI).toFixed(1)+' 55 92)')}
 // eyes/nose shift briefly in the direction the view turns (right/down = +x/+y)
 function look(dx,dy){const c=v=>Math.max(-3,Math.min(3,v));
  face.setAttribute('transform','translate('+c(dx*0.5).toFixed(1)+' '+c(dy*0.5).toFixed(1)+')');
  clearTimeout(faceTimer);faceTimer=setTimeout(()=>face.removeAttribute('transform'),220)}
 function hide(){clearTimeout(hiTimer);clearTimeout(hideTimer);hiTimer=0;hideTimer=0;clearHi();root.classList.remove('on')}
 hide();
 return {show,pulse,hide,setRoll,look}}
// Custom camera controller:
// - Right button (2): move forward/back (mouse forward/back, horizontal) and right/left; wheel forward/back = down/up
// - Left button (1): look around: mouse right/left = turn right/left, mouse forward/back = look down/up; wheel forward/back = tilt head left/right
// - Left + Right (3): orbit on a constant radius around the pivot (centre of the marked room/part, else the model point in the screen centre), shown as ★
// - Left double-click: level the horizon (pitch = roll = 0) if the clicked object has no own double-click action
// - Right double-click: eye height 1.60 m above the floor of the storey the camera is in
// - No button + wheel: optical zoom (+ / -)
function createCameraController(cam,el){
 const hud=createMouseHud(box);
 const star=document.createElement('div');star.id='star3d';star.setAttribute('aria-hidden','true');star.textContent='★';box.appendChild(star);
 const LOOK_SPEED=0.005,ORBIT_SPEED=0.006,LIFT_STEP=0.25,ROLL_STEP=3*Math.PI/180,MAX_ROLL=60*Math.PI/180,EYE_HEIGHT=1.6;
 const ZOOM_STEP=1.1,MIN_ZOOM=0.5,MAX_ZOOM=8.0;
 const MAX_PITCH=85*Math.PI/180,MIN_PHI=5*Math.PI/180,UP=new THREE.Vector3(0,1,0);
 const focus=homeTarget.clone(),pivot=new THREE.Vector3();
 let yaw=0,pitch=0,roll=0,orbitDist=dist,pivotProvider=null;
 let btnMask=0,activeMode=0,lastPos=null,chordLock=false;
 let rightDown=null,lastRightClick=null;
 const syncOrientation=()=>{cam.rotation.set(pitch,yaw,roll,'YXZ');hud.setRoll(roll)};
 const viewDir=()=>{const d=new THREE.Vector3();cam.getWorldDirection(d);return d};
 const updateFocusFromView=()=>{focus.copy(cam.position).addScaledVector(viewDir(),orbitDist)};
 function levelHorizon(){pitch=0;roll=0;syncOrientation();updateFocusFromView();requestRender()}
 // the storey the camera is in = the highest storey whose floor (elevation) is not above the camera
 function eyeLevel(){
  const sts=ALL.filter(s=>typeof s.elevation==='number').sort((a,b)=>a.elevation-b.elevation);if(!sts.length)return;
  const s=sts.filter(x=>x.elevation<=cam.position.y+0.05).pop()||sts[0];
  const dy=s.elevation+EYE_HEIGHT-cam.position.y;cam.position.y+=dy;focus.y+=dy;requestRender();
  showCopyToast('Augenhöhe 1,60 m über Boden '+(s.name||s.id))}
 function aimAt(pos,tgt){
  cam.position.copy(pos);focus.copy(tgt);
  orbitDist=Math.max(0.5,tgt.distanceTo(pos));
  const dir=tgt.clone().sub(pos).normalize();
  pitch=THREE.MathUtils.clamp(Math.asin(THREE.MathUtils.clamp(dir.y,-1,1)),-MAX_PITCH,MAX_PITCH);
  yaw=Math.atan2(-dir.x,-dir.z);roll=0;syncOrientation();requestRender()}
 function setView(posArr,focusArr,zoomVal){
  cam.zoom=THREE.MathUtils.clamp(Number(zoomVal)||1,MIN_ZOOM,MAX_ZOOM);
  cam.updateProjectionMatrix();
  aimAt(new THREE.Vector3(posArr[0],posArr[1],posArr[2]),new THREE.Vector3(focusArr[0],focusArr[1],focusArr[2]))}
 function getView(){return {pos:[cam.position.x,cam.position.y,cam.position.z],focus:[focus.x,focus.y,focus.z],zoom:cam.zoom}}
 function resetView(){
  if(defaultViewpoint){setView(defaultViewpoint.pos,defaultViewpoint.focus,defaultViewpoint.zoom);return}
  cam.zoom=1;cam.updateProjectionMatrix();aimAt(homePos,homeTarget)}
 function setPivotProvider(fn){pivotProvider=typeof fn==='function'?fn:null}
 // ★ marker: DOM overlay at the projected pivot
 function placeStar(){cam.updateMatrixWorld();const p=pivot.clone().project(cam);
  const vis=p.z<1&&Math.abs(p.x)<=1.1&&Math.abs(p.y)<=1.1;
  star.style.left=((p.x+1)/2*viewW)+'px';star.style.top=((1-p.y)/2*viewH)+'px';star.classList.toggle('on',vis)}
 function startOrbit(){
  let p=null;try{p=pivotProvider&&pivotProvider()}catch(_){p=null}
  if(p)pivot.copy(p);else pivot.copy(cam.position).addScaledVector(viewDir(),orbitDist);
  orbitDist=Math.max(0.5,cam.position.distanceTo(pivot));placeStar()}
 const stopOrbit=()=>star.classList.remove('on');
 function setMode(m){if(m===activeMode)return;if(activeMode===3)stopOrbit();activeMode=m;if(m===3)startOrbit()}
 // turntable: camera position AND view direction rotate together around the pivot (no jump if the pivot is off-centre)
 function orbitStep(dx,dy){
  const off=cam.position.clone().sub(pivot);
  const a=dx*ORBIT_SPEED;off.applyAxisAngle(UP,a);yaw+=a;
  const b=dy*ORBIT_SPEED;
  if(b){
   const R=new THREE.Vector3(Math.cos(yaw),0,-Math.sin(yaw));const o2=off.clone().applyAxisAngle(R,b);
   const phiOf=o=>Math.acos(THREE.MathUtils.clamp(o.y/(o.length()||1),-1,1));
   const phi0=phiOf(off),phi=phiOf(o2),p2=pitch+b;
   const baseMaxPhi=(typeof below!=='undefined'&&below.some(st=>shown(st.id))?175:85)*Math.PI/180;
   if(phi>=Math.min(MIN_PHI,phi0)&&phi<=Math.max(baseMaxPhi,phi0)&&Math.abs(p2)<=MAX_PITCH){off.copy(o2);pitch=p2}}
  cam.position.copy(pivot).add(off);syncOrientation();updateFocusFromView();placeStar();requestRender()}
 const clearDrag=()=>{if(activeMode===3)stopOrbit();btnMask=0;activeMode=0;chordLock=false;lastPos=null;dragging=false;hud.hide()};
 el.addEventListener('contextmenu',e=>e.preventDefault());
 el.addEventListener('pointerdown',e=>{
  const mask=(typeof e.buttons==='number'&&e.buttons)?(e.buttons&3):(e.button===0?1:(e.button===2?2:0));
  if(!mask)return;
  if(e.button===2&&mask===2){
   if(lastRightClick&&(e.timeStamp-lastRightClick.t)<=400&&Math.hypot(e.clientX-lastRightClick.x,e.clientY-lastRightClick.y)<=12){
    lastRightClick=null;rightDown=null;eyeLevel()}
   else rightDown={x:e.clientX,y:e.clientY,moved:false}}
  else{rightDown=null;lastRightClick=null}
  btnMask=mask;chordLock=false;lastPos=[e.clientX,e.clientY];dragging=true;setMode(mask);hud.show(mask);
  try{el.setPointerCapture(e.pointerId)}catch(_){}});
 el.addEventListener('mousedown',e=>{
  const mask=(typeof e.buttons==='number')?(e.buttons&3):btnMask;
  btnMask=mask;
  if(mask===3){rightDown=null;lastRightClick=null;chordLock=false;lastPos=[e.clientX,e.clientY];dragging=true;setMode(3);hud.show(3)}});
 addEventListener('mouseup',e=>{
  const next=(typeof e.buttons==='number')?(e.buttons&3):0;
  if(activeMode===3&&(next===1||next===2)){chordLock=true;lastPos=[e.clientX,e.clientY];hud.pulse([],false)}
  btnMask=next;
  if(next===0)clearDrag();else{setMode(next);hud.show(next)}});
 el.addEventListener('pointermove',e=>{
  const b=(typeof e.buttons==='number')?(e.buttons&3):btnMask;
  if(!b){if(dragging||btnMask)clearDrag();return}
  if(b!==btnMask){
   if(activeMode===3&&(b===1||b===2))chordLock=true;
   else if(b===3)chordLock=false;
   btnMask=b;setMode(b);lastPos=[e.clientX,e.clientY];dragging=true;hud.show(b);return}
  if(chordLock){lastPos=[e.clientX,e.clientY];return}
  if(!lastPos){lastPos=[e.clientX,e.clientY];return}
  const dx=e.clientX-lastPos[0],dy=e.clientY-lastPos[1];lastPos=[e.clientX,e.clientY];
  if(!dx&&!dy)return;
  if(rightDown&&Math.hypot(e.clientX-rightDown.x,e.clientY-rightDown.y)>6)rightDown.moved=true;
  dragging=true;
  const sx=Math.abs(dx)>=1&&Math.abs(dx)>=Math.abs(dy)*0.4?(dx>0?1:-1):0;
  const sy=Math.abs(dy)>=1&&Math.abs(dy)>=Math.abs(dx)*0.4?(dy<0?-1:1):0;
  const dirs=[];if(sx)dirs.push(sx>0?'right':'left');
  if(b===2){
   if(sy)dirs.push(sy<0?'fwd':'back');
   const d=THREE.MathUtils.clamp(orbitDist,2,40);
   const movePerPx=(2*d*Math.tan(cam.fov*Math.PI/360))/(Math.max(viewH,1)*cam.zoom);
   const fx=-Math.sin(yaw),fz=-Math.cos(yaw),rx=Math.cos(yaw),rz=-Math.sin(yaw);
   const mv=new THREE.Vector3((rx*dx-fx*dy)*movePerPx,0,(rz*dx-fz*dy)*movePerPx);
   cam.position.add(mv);focus.add(mv);requestRender()}
  else if(b===1){
   if(sy)dirs.push(sy<0?'down':'up');
   const sp=LOOK_SPEED/cam.zoom;
   yaw-=dx*sp;pitch=THREE.MathUtils.clamp(pitch+dy*sp,-MAX_PITCH,MAX_PITCH);
   hud.look(dx,-dy);syncOrientation();updateFocusFromView();requestRender()}
  else if(b===3){
   if(sy)dirs.push(sy<0?'up':'down');
   orbitStep(dx,dy)}
  if(dirs.length)hud.pulse(dirs,false)});
 const endPointer=e=>{
  const next=(typeof e.buttons==='number'&&e.type==='pointerup')?(e.buttons&3):0;
  if(e.type==='pointerup'&&e.button===2&&next===0&&rightDown&&!rightDown.moved&&activeMode===2&&!chordLock){
   lastRightClick={t:e.timeStamp,x:e.clientX,y:e.clientY}}
  if(next===0){rightDown=null;clearDrag();try{el.releasePointerCapture(e.pointerId)}catch(_){}}
  else{rightDown=null;if(activeMode===3&&(next===1||next===2)){chordLock=true;hud.pulse([],false)}btnMask=next;setMode(next);lastPos=[e.clientX,e.clientY];hud.show(next)}};
 el.addEventListener('pointerup',endPointer);
 el.addEventListener('pointercancel',endPointer);
 addEventListener('blur',()=>{rightDown=null;lastRightClick=null;clearDrag()});
 el.addEventListener('wheel',e=>{
  e.preventDefault();if(!e.deltaY)return;
  const b=((typeof e.buttons==='number')?(e.buttons&3):0)||btnMask;
  const fwd=e.deltaY<0;
  if(b===3)return;
  if(b===2){
   rightDown=null;lastRightClick=null;
   hud.show(2);hud.pulse([fwd?'down':'up'],true);
   const dy=fwd?-LIFT_STEP:LIFT_STEP;cam.position.y+=dy;focus.y+=dy;requestRender();return}
  if(b===1){
   hud.show(1);hud.pulse([fwd?'roll-l':'roll-r'],true);
   roll=THREE.MathUtils.clamp(roll+(fwd?ROLL_STEP:-ROLL_STEP),-MAX_ROLL,MAX_ROLL);
   syncOrientation();requestRender();return}
  hud.show('z');hud.pulse([fwd?'zoom-in':'zoom-out'],true,500);
  const f=fwd?ZOOM_STEP:1/ZOOM_STEP;
  cam.zoom=THREE.MathUtils.clamp(cam.zoom*f,MIN_ZOOM,MAX_ZOOM);
  cam.updateProjectionMatrix();requestRender()},{passive:false});
 return {aimAt,resetView,getView,setView,levelHorizon,eyeLevel,setPivotProvider}}
const camCtrl=createCameraController(camera,renderer.domElement);
const hemi=new THREE.HemisphereLight('#FFFFFF','#B9C4AE',0.9);scene.add(hemi);
const sun=new THREE.DirectionalLight('#FFFFFF',1.4);
sun.position.set(cx-span,span*1.2,cz+span);sun.target.position.set(cx,0,cz);scene.add(sun.target);
sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);const sc=sun.shadow.camera;sc.left=sc.bottom=-span*1.2;sc.right=sc.top=span*1.2;sc.far=span*5;scene.add(sun);
const M=H.materials||{};const col=r=>(M[r]&&M[r].appearance&&M[r].appearance.color)||'#cccccc';
const rough=r=>(M[r]&&M[r].appearance&&M[r].appearance.roughness!=null)?M[r].appearance.roughness:0.9;
const texSpec=r=>{const t=M[r]&&M[r].appearance&&M[r].appearance.texture;return (t&&t.photo&&t.width>0&&t.height>0)?t:null};
const texUrl=r=>{const t=texSpec(r);return t?'/catalog-photo/'+encodeURIComponent(r.replace(/^material:/,''))+'/'+encodeURIComponent(t.photo):null};
const texLoader=new THREE.TextureLoader(),texCache=new Map();
function texOf(r){const url=texUrl(r);if(!url)return null;if(texCache.has(url))return texCache.get(url);
 const t=texSpec(r);const tx=texLoader.load(url,()=>requestRender());
 tx.wrapS=tx.wrapT=THREE.RepeatWrapping;tx.colorSpace=THREE.SRGBColorSpace;
 tx.repeat.set(1/t.width,1/t.height);tx.anisotropy=renderer.capabilities.getMaxAnisotropy();
 texCache.set(url,tx);return tx}
const mname=r=>(M[r]&&M[r].name)||r||'–';
const cmf=t=>{let s=(t*100).toFixed(2).replace(/0+$/,'').replace(/\.$/,'');return s.replace('.',',')+' cm'};
const F=H.foundation;const groundY=F&&F.site&&F.site.gok!=null?F.site.gok-0.01:(F&&F.layers&&F.layers.length?Math.min(...F.layers.map(l=>l.z0))-0.01:-0.3);
const g=new THREE.Mesh(new THREE.PlaneGeometry(span*8,span*8),new THREE.MeshStandardMaterial({color:'#DDE8D0',roughness:1}));
g.rotation.x=-Math.PI/2;g.position.set(cx,groundY,cz);g.receiveShadow=true;scene.add(g);
// a shown storey below the foundation top (basement) is seen through a transparent ground
const below=ALL.filter(s=>s.elevation<(F?F.top:0)-1e-6);
// the foundation slab (ceiling of the basement) is hidden when no storey on top of it is shown
const foundMeshes=[];const above=ALL.filter(s=>!below.includes(s));
function updateGround(){const see=below.some(s=>shown(s.id));const fv=!below.length||above.some(s=>shown(s.id));const lbOnly=!!(tragend&&tragend.checked);foundMeshes.forEach(m=>m.visible=fv&&(!lbOnly||isLoadBearing(m.userData.l.material))&&matShown(m.userData.l.material));g.material.transparent=see;g.material.opacity=see?0.35:1;g.material.depthWrite=!see;g.material.needsUpdate=true}
const pick=[];
if(F){if(F.zoned){(F.zones||[]).forEach(z=>{if(z.storey_floor_ref)return;(z.layers||[]).forEach(l=>{const m=new THREE.Mesh(prism(z.polygon,l.z0,l.z1-l.z0,null,null,z.cutouts),
 new THREE.MeshStandardMaterial({color:col(l.material),roughness:rough(l.material)}));
 m.receiveShadow=true;m.userData={kind:'found',l,zone:z};scene.add(m);pick.push(m);foundMeshes.push(m)})});
 (F.footings||[]).forEach(ft=>{const m=new THREE.Mesh(prism(ft.polygon,ft.z_bottom,ft.z_top-ft.z_bottom),
  new THREE.MeshStandardMaterial({color:col(ft.material),roughness:rough(ft.material)}));
  m.receiveShadow=true;m.userData={kind:'found',l:{material:ft.material,thickness:ft.height},footing:ft};
  m.add(new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry),new THREE.LineBasicMaterial({color:0x333333,transparent:true,opacity:0.35})));
  scene.add(m);pick.push(m);foundMeshes.push(m)})}
 else{const fp=F.polygon||(()=>{const [x,y,w,h]=F.rect;return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]})();F.layers.forEach(l=>{const m=new THREE.Mesh(prism(fp,l.z0,l.z1-l.z0,null,null,F.cutouts),
  new THREE.MeshStandardMaterial({color:col(l.material),roughness:rough(l.material)}));
  m.receiveShadow=true;m.userData={kind:'found',l};scene.add(m);pick.push(m);foundMeshes.push(m)})}}
const floors=ALL.flatMap(s=>[...(s.rooms||[]),...(s.outdoor_areas||[])].map(r=>{const fl=floorOf(s,r.name);
 return Object.assign(r,{_z:r.polygon?r.floor_top:(fl?fl.z_top:s.elevation),_sid:s.id,_fl:fl,_heated:!!(s.heating&&(s.floors||[]).some(f=>f.id===s.heating.floor&&f.rooms.some(x=>x.name===r.name)))})}));
// rooms are polygons: plane = the polygon, label in its largest rect (inside L-shaped rooms)
floors.forEach(r=>{const pl=r.polygon||(()=>{const [x,y,w,h]=r.rect;return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]})();
 const [x,y,w,h]=r.rects?r.rects.reduce((a,b)=>b[2]*b[3]>a[2]*a[3]?b:a):r.rect;
 const flCut=r._fl&&r._fl.cutouts&&r._fl.cutouts.length&&r.rects?Room3d.minus(r.rects,r._fl.cutouts):null;
 const mat=new THREE.MeshStandardMaterial({color:'#E9DCC3',roughness:0.8});
 let m;
 if(flCut){m=new THREE.Group();flCut.forEach(([rx,ry,rw,rh])=>{const c=new THREE.Mesh(prism([[rx,ry],[rx+rw,ry],[rx+rw,ry+rh],[rx,ry+rh]],r._z+0.001,0.002),mat);
   c.receiveShadow=true;c.userData={kind:'room',r};m.add(c);pick.push(c)})}
 else{m=new THREE.Mesh(prism(pl,r._z+0.001,0.002),mat);m.receiveShadow=true;m.userData={kind:'room',r};pick.push(m)}
 r._mesh=m;scene.add(m);
 const d=document.createElement('div');d.style.cssText='position:absolute;transform:translate(-50%,-50%);font-size:12px;background:rgba(255,255,255,.75);padding:2px 6px;border-radius:3px;white-space:nowrap';
 const b=document.createElement('b');b.textContent=(r.number?r.number+' ':'')+r.name;d.appendChild(b);d.appendChild(document.createTextNode(' '+r.area.toFixed(2).replace('.',',')+' m²'));
 labels.appendChild(d);r._label=d;r._pos=new THREE.Vector3(x+w/2,r._z+0.05,y+h/2)});
// labels toggle (Beschriftungen): shows / hides all room and outdoor labels
const beschr=document.getElementById('beschr3d');beschr.checked=localStorage.getItem('weingaerten.beschriftung')!=='0';
const applyBeschr=()=>{labels.style.display=beschr.checked?'block':'none';localStorage.setItem('weingaerten.beschriftung',beschr.checked?'1':'0');if(beschr.checked)updateLabels()};
beschr.addEventListener('change',applyBeschr);applyBeschr();
const moebel=document.getElementById('moebel3d');if(moebel){moebel.checked=localStorage.getItem('weingaerten.moebel')!=='0';moebel.addEventListener('change',()=>{localStorage.setItem('weingaerten.moebel',moebel.checked?'1':'0')})}
function prism(pts,z0,h,plane,bottom,holes){const s=new THREE.Shape();pts.forEach((p,i)=>i?s.lineTo(p[0],-p[1]):s.moveTo(p[0],-p[1]));s.closePath();
 (holes||[]).forEach(hp=>{const hl=new THREE.Path();hp.forEach((p,i)=>i?hl.lineTo(p[0],-p[1]):hl.moveTo(p[0],-p[1]));hl.closePath();s.holes.push(hl)});
 const geo=new THREE.ExtrudeGeometry(s,{depth:h,bevelEnabled:false});geo.rotateX(-Math.PI/2);geo.translate(0,z0,0);
 // sloped top / bottom (roof wall, rafter): move the top / bottom vertices onto the plane z = a*x + b*y + c (three.js y = height, z = plan y)
 if(plane||bottom){const pos=geo.attributes.position;for(let i=0;i<pos.count;i++){const y=pos.getY(i),pl=y>z0+h-1e-6?plane:(y<z0+1e-6?bottom:null);
  if(pl)pos.setY(i,pl[0]*pos.getX(i)+pl[1]*pos.getZ(i)+pl[2])}
  pos.needsUpdate=true;geo.computeVertexNormals()}
 return geo}
const PART_DE={frame:'Rahmen',mullion:'Pfosten',sash:'Flügel',glass:'Glas',leaf:'Türblatt'};
const STRUCT_DE={beam:'Unterzug',post:'Stütze',chimney:'Kamin'};
let wallGroup=null,hot=null,hotMeshes=[],hoveredMat=null;const opMeshes={};
const transp=document.getElementById('transp3d'),decke=document.getElementById('decke3d');
const tragend=document.getElementById('tragend3d');
if(tragend)tragend.checked=localStorage.getItem('weingaerten.tragend')==='1';
const geplant=document.getElementById('geplant3d');
if(geplant)geplant.checked=localStorage.getItem('weingaerten.geplant')==='1';
const isLoadBearing=r=>!!(M[r]&&M[r].load_bearing);
const isPlanned=(o,r)=>!!((o&&o.planned)||(r&&M[r]&&M[r].planned));
const planOn=()=>!!(geplant&&geplant.checked);
const planShown=(o,r)=>planOn()||!isPlanned(o,r);
transp.checked=localStorage.getItem('weingaerten.transp')==='1';
const stuhl=document.getElementById('dachstuhl3d');
const dach=document.getElementById('dach3d');
const heiz=document.getElementById('heizung3d');if(heiz)heiz.checked=localStorage.getItem('weingaerten.heizung')!=='0';
const partTrade=p=>p.trade==='wall_heating'?'heating':p.trade;
const heizOn=()=>!!(heiz&&heiz.checked);const abw=document.getElementById('abwasser3d');if(abw)abw.checked=localStorage.getItem('weingaerten.abwasser')!=='0';const zuw=document.getElementById('zuwasser3d');if(zuw)zuw.checked=localStorage.getItem('weingaerten.zuwasser')!=='0';const elk=document.getElementById('elektrik3d');if(elk)elk.checked=localStorage.getItem('weingaerten.elektrik')!=='0';
const photoMarker=document.getElementById('photomarker3d');
if(photoMarker)photoMarker.checked=localStorage.getItem('weingaerten.photomarker')!=='0';
const hueLightBox=document.getElementById('huelicht3d');
if(hueLightBox)hueLightBox.checked=localStorage.getItem('weingaerten.huelicht')==='1';
const lightRegistry=new Map();
let liveLights={by_part:{},by_device:{}},huePollTimer=0;
function applyHueLighting(){
 const active=Boolean(hueLightBox&&hueLightBox.checked);
 scene.background.set(active?'#1E2633':'#EEF2F6');
 hemi.intensity=active?0.24:0.9;
 sun.intensity=active?0.28:1.4;
 Parts3d.applyLightStates(THREE,lightRegistry,liveLights.by_part,active);
 requestRender();
}
async function fetchHueLights(){
 try{
  const res=await fetch('/api/smarthome/lights/state',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  if(!res.ok)return;
  const data=await res.json();
  if(data&&typeof data==='object'){
   if(data.part_links)PART_LINKS=data.part_links;
   liveLights={by_part:data.by_part||{},by_device:data.by_device||{}};
   applyHueLighting();
  }
 }catch(_){}
}
function syncHueLightMode(){
 clearInterval(huePollTimer);huePollTimer=0;
 if(hueLightBox&&hueLightBox.checked){
  if(elk&&!elk.checked){elk.checked=true;localStorage.setItem('weingaerten.elektrik','1');buildWalls()}
  applyHueLighting();
  fetchHueLights();
  huePollTimer=setInterval(()=>{if(!document.hidden&&hueLightBox.checked)fetchHueLights()},8000);
 }else{
  applyHueLighting();
 }
}
function handleSmartHomeMsg(msg){
 if(!msg||typeof msg!=='object')return;
 if(msg.type==='smarthome-light-preview'&&msg.device_id){
  const cur=Object.assign({},liveLights.by_device[msg.device_id]||{},msg.state||{});
  liveLights.by_device[msg.device_id]=cur;
  Object.entries(PART_LINKS).forEach(([pid,did])=>{if(did===msg.device_id)liveLights.by_part[pid]=cur});
  applyHueLighting();
 }else if(msg.type==='smarthome-part-links'&&msg.part_links){
  PART_LINKS=msg.part_links;
  const nextByPart={};
  Object.entries(PART_LINKS).forEach(([pid,did])=>{if(liveLights.by_device[did])nextByPart[pid]=liveLights.by_device[did]});
  liveLights.by_part=nextByPart;
  applyHueLighting();
  if(hueLightBox&&hueLightBox.checked)fetchHueLights();
 }
}
if(typeof BroadcastChannel!=='undefined'){
 try{const shChan=new BroadcastChannel('weingaerten_smarthome');shChan.onmessage=ev=>handleSmartHomeMsg(ev.data)}catch(_){}
}
if(hueLightBox)hueLightBox.addEventListener('change',()=>{localStorage.setItem('weingaerten.huelicht',hueLightBox.checked?'1':'0');syncHueLightMode()});
const hiddenMats=new Set((()=>{try{const a=JSON.parse(localStorage.getItem('weingaerten.hiddenMats')||'[]');return Array.isArray(a)?a:[]}catch(_){return []}})());
const matShown=r=>!r||!hiddenMats.has(r);
const saveHiddenMats=()=>{try{localStorage.setItem('weingaerten.hiddenMats',JSON.stringify([...hiddenMats]))}catch(_){}};
let housePhotos=[],housePhotoRefs={},activePhotoId='';
try{const pe=document.getElementById('housephotos');housePhotos=pe?JSON.parse(pe.textContent||'[]'):[]}catch(_){housePhotos=[]}
try{const re=document.getElementById('housephotorefs');housePhotoRefs=re?JSON.parse(re.textContent||'{}'):{}}catch(_){housePhotoRefs={}}
const STOCKWERK_BOXES=[['decke',decke,'weingaerten.decke'],['dachstuhl',stuhl,'weingaerten.dachstuhl'],['dach',dach,'weingaerten.dach']];
STOCKWERK_BOXES.forEach(([,el,lsKey])=>{if(el)el.checked=localStorage.getItem(lsKey)!=='0'});
ALL.forEach(s=>{const b=storeyBox(s.id);if(b)b.checked=localStorage.getItem('weingaerten.geschoss.'+s.id)!=='0'});
function syncTragendControls(){
 const on=!!(tragend&&tragend.checked);
 [dach,heiz,abw,zuw,elk].forEach(el=>{
  if(!el)return;
  if(el.dataset.origDisabled===undefined)el.dataset.origDisabled=el.disabled?'1':'0';
  el.disabled=on||el.dataset.origDisabled==='1';
  if(el.parentElement)el.parentElement.style.opacity=on&&el.dataset.origDisabled!=='1'?'0.45':'';
 });
}
syncTragendControls();
camCtrl.resetView();
let focusHelper=null,focusTimer=0,selectedTga=null;
const focusMatOrig=new Map();
function notifyMengen(msg){
 const df=document.getElementById('detailframe');
 if(df&&df.contentWindow)try{df.contentWindow.postMessage(msg,location.origin)}catch(_){}}
function clearFocusHighlight(keepList){
 clearTimeout(focusTimer);focusTimer=0;selectedTga=null;
 if(focusHelper){scene.remove(focusHelper);if(focusHelper.geometry)focusHelper.geometry.dispose();if(focusHelper.material)focusHelper.material.dispose();focusHelper=null}
 if(focusMatOrig.size){
  focusMatOrig.forEach((orig,mat)=>{
   if(orig.emissive&&mat.emissive){mat.emissive.copy(orig.emissive);mat.emissiveIntensity=orig.emissiveIntensity}
   else if(orig.color&&mat.color){mat.color.copy(orig.color)}});
  focusMatOrig.clear();requestRender()}
 if(!keepList)notifyMengen({type:'mengen-clear-focus'})}
function applyFocusVisual(matches){
 scene.updateMatrixWorld(true);
 const box3=new THREE.Box3();
 matches.forEach(m=>{if(m.visible||m.userData.kind==='room')box3.expandByObject(m)});
 if(box3.isEmpty())matches.forEach(m=>box3.expandByObject(m));
 matches.forEach(m=>{const mat=m.material;if(!mat||focusMatOrig.has(mat))return;
  if(mat.emissive){focusMatOrig.set(mat,{emissive:mat.emissive.clone(),emissiveIntensity:mat.emissiveIntensity});
   mat.emissive.set('#FF6D00');mat.emissiveIntensity=0.55}
  else if(mat.color){focusMatOrig.set(mat,{color:mat.color.clone()});mat.color.set('#FF6D00')}});
 if(!box3.isEmpty()){focusHelper=new THREE.Box3Helper(box3,0xFF6D00);scene.add(focusHelper)}
 requestRender();
 return box3}
const lg=document.getElementById('legend3d');
const MAT_OF={layer:u=>u.l.material,timber:u=>u.part.material,part:u=>u.p.material,reveal:u=>u.rv.material,end_cap:u=>u.ec.material,found:u=>u.l.material,ceil:u=>u.l.material,
 joist:u=>(u.b&&u.b.material)||u.j.material,ceil_conc:u=>u.ca.material,ceil_girder:u=>u.g.material,ceil_infill:u=>u.mat,
 roofm:u=>u.r.material,roofc:u=>u.l.material,stair:u=>u.p.material,well:u=>u.p.material,floor:u=>u.l.material,struct:u=>u.s.material,lining:u=>u.p.material,facade:u=>u.p._f.material,...Room3d.MAT_OF,...Railing3d.MAT_OF};
const COMP_OF={...Waste3d.COMP_OF,...Water3d.COMP_OF,...Electric3d.COMP_OF,...Parts3d.COMP_OF,...WallHeat3d.COMP_OF};
const materialOf=u=>u?(MAT_OF[u.kind]?MAT_OF[u.kind](u):COMP_OF[u.kind]&&((u.r||u.p||u.t||{}).material))||null:null;
function applyMaterialVisibility(){
 updateGround();
 if(wallGroup){
  wallGroup.children.forEach(o=>{
   const mat=materialOf(o.userData);
   if(mat)o.visible=matShown(mat);
  });
 }
 renderer.shadowMap.needsUpdate=true;
 requestRender();
}
function renderLegend(){
 if(!lg)return;
 lg.textContent='';
 const lbOnly=!!(tragend&&tragend.checked);
 const ln=document.createElement('p');ln.className='note';
 ln.textContent='Farbfeld = Darstellungsfarbe in der 3D-Ansicht'+(lbOnly?' (nur tragende Materialien)':'');
 lg.appendChild(ln);
 const order=[];
 if(st.walls[0])st.walls[0].layers.forEach(l=>{if(!order.includes(l.material)&&(!lbOnly||isLoadBearing(l.material))&&planShown(null,l.material))order.push(l.material)});
 Object.keys(M).sort((a,b)=>mname(a).localeCompare(mname(b))).forEach(k=>{if(!order.includes(k)&&(!lbOnly||isLoadBearing(k))&&planShown(null,k))order.push(k)});
 const t=document.createElement('table');const hr=t.insertRow();['','','Material','Kategorie'].forEach(x=>{const th=document.createElement('th');th.textContent=x;hr.appendChild(th)});
 order.forEach(k=>{const tr=t.insertRow();
  const cb=document.createElement('input');cb.type='checkbox';cb.checked=matShown(k);cb.title='Material ein-/ausblenden';
  tr.style.opacity=cb.checked?'':'0.45';
  cb.onchange=()=>{if(cb.checked)hiddenMats.delete(k);else hiddenMats.add(k);tr.style.opacity=cb.checked?'':'0.45';saveHiddenMats();applyMaterialVisibility()};
  tr.insertCell().appendChild(cb);
  const s=document.createElement('span');s.className='sw';const tu=texUrl(k);
  if(tu){s.style.backgroundImage='url("'+tu+'")';s.style.backgroundSize='cover'}s.style.backgroundColor=col(k);tr.insertCell().appendChild(s);
  tr.insertCell().textContent=mname(k);tr.insertCell().textContent=(M[k]&&M[k].category)||''});lg.appendChild(t);
}
function buildWalls(keepList){clearFocusHighlight(keepList);lightRegistry.clear();hot=null;hotMeshes=[];hoveredMat=null;if(wallGroup){scene.remove(wallGroup);wallGroup.traverse(o=>{if(o.geometry)o.geometry.dispose();
  if(o.material){if(Array.isArray(o.material))o.material.forEach(m=>m.dispose());else o.material.dispose()}});
 for(let i=pick.length-1;i>=0;i--)if(['layer','timber','part','reveal','end_cap','ceil','joist','ceil_conc','ceil_girder','ceil_infill','struct','roofm','roofc','roofo','stair','well','facade','lining','floor','pipe','manifold',...Waste3d.KINDS,...Water3d.KINDS,...Electric3d.KINDS,...Parts3d.KINDS,...Room3d.KINDS,...WallHeat3d.KINDS,...Railing3d.KINDS,...Photos3d.KINDS].includes(pick[i].userData.kind))pick.splice(i,1)}
 for(const k in opMeshes)delete opMeshes[k];updateGround();
 const lbOnly=!!(tragend&&tragend.checked);
 floors.forEach(r=>{const vis=!lbOnly&&shown(r._sid)&&!(heizOn()&&r._heated);r._mesh.visible=vis;
 if(r._mesh.isGroup)r._mesh.children.forEach(c=>{c.visible=vis})});
 wallGroup=new THREE.Group();const op=transp.checked;
 WALLS.filter(w=>shown(w._sid)&&planShown(w)).forEach(w=>{const nL=w.layers.length;
  w.layers.forEach((l,i)=>{
   if(!planShown(l,l.material))return;
   if(lbOnly){if(!isLoadBearing(l.material))return}
   else if(CLAD.has(w._sid+'/'+w.id)&&i<=CLAD.get(w._sid+'/'+w.id))return;
   (l.pieces||[]).forEach(pc=>{const z1=pc.z1,tp=pc.top_plane;
   const tx=texOf(l.material);
   const mat=new THREE.MeshStandardMaterial({color:tx?'#ffffff':col(l.material),map:tx||null,roughness:rough(l.material),metalness:0,transparent:op,opacity:op?0.3:1});
   const m=new THREE.Mesh(prism(pc.footprint,pc.z0,z1-pc.z0,tp),mat);m.castShadow=!op;m.receiveShadow=true;
   m.userData={kind:'layer',w,l,i,n:nL};wallGroup.add(m);pick.push(m);
   if(lbOnly||i===0||i===nL-1){m.add(new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry),
    new THREE.LineBasicMaterial({color:'#333333',transparent:true,opacity:0.35})))}})});
   const tfCon=w.timber_frame_active&&w.timber_frame_construction&&w.timber_frame_construction.valid?w.timber_frame_construction:null;
   (tfCon?tfCon.solid_parts||[]:[]).forEach(tp=>{
    if(lbOnly&&(tp.kind!=='beam'||!isLoadBearing(tp.material)))return;
    const fr=tp.front||[],bk=tp.back||[],n=fr.length;if(n<3||bk.length!==n)return;
    const pos=[],push=p=>pos.push(p[0],p[2],p[1]);
    for(let i=1;i<n-1;i++){push(fr[0]);push(fr[i]);push(fr[i+1]);push(bk[0]);push(bk[i+1]);push(bk[i])}
    for(let i=0;i<n;i++){const j=(i+1)%n;push(fr[i]);push(bk[i]);push(bk[j]);push(fr[i]);push(bk[j]);push(fr[j])}
    const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));geo.computeVertexNormals();
    const mat=new THREE.MeshStandardMaterial({color:col(tp.material),roughness:rough(tp.material),metalness:0,transparent:op,opacity:op?0.3:1,side:THREE.DoubleSide});
    const m=new THREE.Mesh(geo,mat);m.castShadow=!op;m.receiveShadow=true;
    m.userData={kind:'timber',w,part:tp};wallGroup.add(m);pick.push(m);
    m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo),new THREE.LineBasicMaterial({color:'#333333',transparent:true,opacity:0.35})))});
  if(!lbOnly){
   const quadMesh=(q,matRef,data)=>{const geo=new THREE.BufferGeometry();const p=q.map(v=>[v[0],v[2],v[1]]);
    geo.setAttribute('position',new THREE.Float32BufferAttribute([...p[0],...p[1],...p[2],...p[0],...p[2],...p[3]],3));geo.computeVertexNormals();
    const m=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({color:col(matRef),side:THREE.DoubleSide,roughness:rough(matRef),polygonOffset:true,polygonOffsetFactor:-1}));
    m.userData=data;wallGroup.add(m);pick.push(m)};
   (w.end_caps||[]).forEach(ec=>ec.quads.forEach(q=>quadMesh(q,ec.material,{kind:'end_cap',w,ec})));
   (w.openings||[]).forEach(o=>{opMeshes[o.id]=[];
    (o.reveals||[]).forEach(rv=>rv.quads.forEach(q=>quadMesh(q,rv.material,{kind:'reveal',w,o,rv})));
    (o.parts||[]).forEach(p=>{const glass=p.kind==='glass';
     const mat=new THREE.MeshStandardMaterial({color:col(p.material),roughness:rough(p.material),metalness:glass?0.1:0,transparent:glass,opacity:glass?0.35:1});
     const m=new THREE.Mesh(new THREE.BoxGeometry(Math.max(p.size[0],1e-4),Math.max(p.size[2],1e-4),Math.max(p.size[1],1e-4)),mat);
     m.position.set(p.center[0],p.center[2],p.center[1]);m.rotation.y=-p.direction*Math.PI/180;m.castShadow=!glass;
     m.userData={kind:'part',w,o,p};wallGroup.add(m);pick.push(m);opMeshes[o.id].push(m)})})}
 });
 STRUCT.filter(s=>shown(s._sid)&&planShown(s,s.material)&&(!lbOnly||isLoadBearing(s.material))).forEach(s=>{const z1=s.z1;
  const m=new THREE.Mesh(prism(s.footprint,s.z0,z1-s.z0),new THREE.MeshStandardMaterial({color:s.color||col(s.material),roughness:rough(s.material),transparent:op,opacity:op?0.3:1}));
  m.castShadow=!op;m.receiveShadow=true;m.userData={kind:'struct',s};wallGroup.add(m);pick.push(m)});
 if(decke.checked)CEILS.filter(c=>shown(c._sid)).forEach(c=>{
  const rectPoly=r=>[[r[0],r[1]],[r[0]+r[2],r[1]],[r[0]+r[2],r[1]+r[3]],[r[0],r[1]+r[3]]];
  if(!lbOnly||!c.joists)c.layers.forEach((l,i)=>{if(lbOnly&&!isLoadBearing(l.material))return;
   const mat3=()=>new THREE.MeshStandardMaterial({color:col(l.material),roughness:rough(l.material),transparent:op,opacity:op?0.3:1});
   if(l.slices&&l.slices.length){l.slices.forEach(sl=>{(sl.rects||[]).forEach(r=>{
    const m=new THREE.Mesh(prism(rectPoly(r),sl.z0,sl.z1-sl.z0),mat3());
    m.receiveShadow=true;m.castShadow=!op;m.userData={kind:'ceil',c,l,i,n:c.layers.length};wallGroup.add(m);pick.push(m)})});
   }else{const holes=Room3d.slabHoles([...(c.cutouts||[]),...(c.openings||[]).map(o=>o.polygon)],c.polygon);
    const m=new THREE.Mesh(prism(c.polygon,l.z0,l.z1-l.z0,null,null,holes),mat3());
    m.receiveShadow=true;m.castShadow=!op;m.userData={kind:'ceil',c,l,i,n:c.layers.length};wallGroup.add(m);pick.push(m)}});
  const j=c.joists;if(j)j.beams.forEach((b,i)=>{const bm=b.material||j.material;if(lbOnly&&!isLoadBearing(bm))return;
   const bz0=b.z0!=null?b.z0:j.z0,bz1=b.z1!=null?b.z1:j.z1;
   const m=new THREE.Mesh(prism(b.polygon,bz0,bz1-bz0),new THREE.MeshStandardMaterial({color:col(bm),roughness:rough(bm),transparent:op,opacity:op?0.3:1}));
   m.castShadow=!op;m.receiveShadow=true;m.userData={kind:'joist',c,j,b,i};wallGroup.add(m);pick.push(m)});
  (c.concrete_areas||[]).forEach(ca=>{if(lbOnly&&!isLoadBearing(ca.material))return;(ca.rects||[]).forEach(r=>{
   const m=new THREE.Mesh(prism(rectPoly(r),ca.z0,ca.z1-ca.z0),new THREE.MeshStandardMaterial({color:col(ca.material),roughness:rough(ca.material),transparent:op,opacity:op?0.3:1}));
   m.castShadow=!op;m.receiveShadow=true;m.userData={kind:'ceil_conc',c,ca};wallGroup.add(m);pick.push(m)})});
  (c.girders||[]).forEach(g=>{if(lbOnly&&!isLoadBearing(g.material))return;
   const m=new THREE.Mesh(prism(g.footprint,g.z0,g.z1-g.z0),new THREE.MeshStandardMaterial({color:g.color||col(g.material),roughness:rough(g.material),transparent:op,opacity:op?0.3:1}));
   m.castShadow=!op;m.receiveShadow=true;m.userData={kind:'ceil_girder',c,g};wallGroup.add(m);pick.push(m)});
  if(!lbOnly)(c.infill||[]).forEach(inf=>{(inf.rects||[]).forEach(r=>{const rp=rectPoly(r);
   const mb=new THREE.Mesh(prism(rp,inf.z0,inf.board_thickness),new THREE.MeshStandardMaterial({color:col(inf.boards),roughness:rough(inf.boards),transparent:op,opacity:op?0.3:1}));
   mb.castShadow=!op;mb.receiveShadow=true;mb.userData={kind:'ceil_infill',c,inf,part:'Einschubbretter',mat:inf.boards};wallGroup.add(mb);pick.push(mb);
   const mf=new THREE.Mesh(prism(rp,inf.z0+inf.board_thickness,inf.thickness),new THREE.MeshStandardMaterial({color:col(inf.fill),roughness:rough(inf.fill),transparent:op,opacity:op?0.3:1}));
   mf.castShadow=!op;mf.receiveShadow=true;mf.userData={kind:'ceil_infill',c,inf,part:'Schüttung',mat:inf.fill};wallGroup.add(mf);pick.push(mf)})})});
 if(stuhl&&stuhl.checked)ROOF.filter(r=>shown(r._sid)&&(!lbOnly||isLoadBearing(r.material))).forEach(r=>{
  const geo=prism(r.footprint,r.z0,r.z1-r.z0,r.top_plane,r.bottom_plane);
  const m=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({color:col(r.material),roughness:rough(r.material),transparent:op,opacity:op?0.3:1}));
  m.castShadow=!op;m.receiveShadow=true;m.userData={kind:'roofm',r};wallGroup.add(m);pick.push(m);
  m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo),new THREE.LineBasicMaterial({color:'#333333',transparent:true,opacity:0.35})))});
 if(!lbOnly){
  if(dach&&dach.checked)COVER.filter(c=>shown(c._sid)).forEach(c=>{
   c.faces.forEach(f=>{const holes=c.openings.filter(o=>o.slope===f.id).map(o=>rectOf(c,o));
    f.layers.forEach((l,i)=>{const z0=zAt(l.bottom_plane,f.polygon,Math.min),z1=zAt(l.top_plane,f.polygon,Math.max);
     const geo=prism(f.polygon,z0,z1-z0,l.top_plane,l.bottom_plane,holes);
     const tx=texOf(l.material);
     const m=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({color:tx?'#ffffff':col(l.material),map:tx||null,roughness:rough(l.material),transparent:op,opacity:op?0.3:1}));
     m.castShadow=!op;m.receiveShadow=true;m.userData={kind:'roofc',c,f,l,i,n:f.layers.length};wallGroup.add(m);pick.push(m);
     if(i===0)m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo),new THREE.LineBasicMaterial({color:'#333333',transparent:true,opacity:0.35})))})});
   c.openings.forEach(o=>{const pts=rectOf(c,o),f=c.faces.find(x=>x.id===o.slope);let geo,mat;
    if(o.kind==='chimney'){geo=prism(pts,o.z0,o.z1-o.z0);mat=new THREE.MeshStandardMaterial({color:'#9B4A3A',roughness:0.9})}
    else{const top=f.layers[0].top_plane,base=f.base_plane;const z0=zAt(base,pts,Math.min),z1=zAt(top,pts,Math.max)+0.02;
     geo=prism(pts,z0,z1-z0,[top[0],top[1],top[2]+0.02],base);mat=new THREE.MeshStandardMaterial({color:col('material:glass'),roughness:0.1,metalness:0.1,transparent:true,opacity:0.45})}
    const m=new THREE.Mesh(geo,mat);m.userData={kind:'roofo',c,o};wallGroup.add(m);pick.push(m)})});
  STAIRS.filter(p=>shown(p._sid)&&planShown(p,p.material)).forEach(p=>{const geo=prism(p.footprint,p.z0,p.z1-p.z0,p.top_plane,p.bottom_plane);
   const m=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({color:p.color||col(p.material),roughness:rough(p.material),transparent:op,opacity:op?0.3:1}));
   m.castShadow=!op;m.receiveShadow=true;m.userData={kind:'stair',p};wallGroup.add(m);pick.push(m);
   m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo),new THREE.LineBasicMaterial({color:'#333333',transparent:true,opacity:0.3})))});
  WELLS.filter(p=>shown(p._sid)&&planShown(p,p.material)).forEach(p=>{const grate=p.kind==='grating';const geo=prism(p.footprint,p.z0,p.z1-p.z0);
   const m=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({color:p.color||col(p.material),roughness:rough(p.material),metalness:grate?0.4:0,transparent:op||grate,opacity:op?0.3:(grate?0.6:1)}));
   m.castShadow=!op&&!grate;m.receiveShadow=true;m.userData={kind:'well',p};wallGroup.add(m);pick.push(m);
   m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo),new THREE.LineBasicMaterial({color:'#333333',transparent:true,opacity:0.3})))});
  FACADE.filter(p=>shown(p._sid)&&planShown(p,p.material)).forEach(p=>{const geo=prism(p.footprint,p.z0,p.z1-p.z0,p.top_plane);
   const m=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({color:p.color||col(p.material),roughness:0.75,transparent:op,opacity:op?0.3:1}));
   m.castShadow=!op;m.receiveShadow=true;m.userData={kind:'facade',p};wallGroup.add(m);pick.push(m);
   m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo),new THREE.LineBasicMaterial({color:'#2E3A4A',transparent:true,opacity:0.35})))});
  LININGS.filter(p=>shown(p._sid)&&planShown(p,p.material)).forEach(p=>{const geo=prism(p.footprint,p.z0,p.z1-p.z0,p.top_plane);
   const m=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({color:p.color||col(p.material),roughness:rough(p.material),transparent:op,opacity:op?0.3:1}));
   m.castShadow=!op;m.receiveShadow=true;m.userData={kind:'lining',p};wallGroup.add(m);pick.push(m);
   if(p.layer===p._lin.layers.length-1)m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo),new THREE.LineBasicMaterial({color:'#333333',transparent:true,opacity:0.3})))});
  const pOpts={transparent:op,shown,tradeOf:partTrade,showPlanned:planOn(),lightRegistry};
  buildFloors(op);if(heizOn()){buildHeating();WallHeat3d.build(THREE,wallGroup,pick,ALL,shown);Parts3d.build(THREE,wallGroup,pick,H.installation,'heating',pOpts)}if(abw&&abw.checked){Waste3d.build(THREE,wallGroup,pick,H.waste_water,pOpts);Parts3d.build(THREE,wallGroup,pick,H.installation,'waste_water',pOpts)}if(zuw&&zuw.checked){Water3d.build(THREE,wallGroup,pick,H.water_supply,pOpts);Parts3d.build(THREE,wallGroup,pick,H.installation,'water_supply',pOpts)}if(elk&&elk.checked){Electric3d.build(THREE,wallGroup,pick,H.electrical,pOpts);Parts3d.build(THREE,wallGroup,pick,H.installation,'electrical',pOpts)}
  Railing3d.build(THREE,wallGroup,pick,ALL,prism,shown,{col,mname,transparent:op});
  Room3d.build(THREE,wallGroup,pick,H,prism,shown,{col,rough,texOf,transparent:op,coverings:true});
 }
 Photos3d.build(THREE,wallGroup,pick,housePhotos,activePhotoId,!!(photoMarker&&photoMarker.checked));
 scene.add(wallGroup);renderLegend();applyMaterialVisibility();applyHueLighting()}
// with the heating shown, the layers above the pipe level are left out so the pipes can be seen from above
function buildFloors(op){FLOORS.filter(f=>shown(f._sid)&&planShown(f)).forEach(f=>{const heated=f.layers.findIndex(l=>l.heated);
 const cut=heizOn()&&HEAT.some(x=>x._sid===f._sid&&x.floor===f.id)&&heated>=0?heated+1:0;
 f.rooms.forEach(room=>Room3d.minus(room.rects,Room3d.cutoutRects(H,'storey:'+f._sid)).forEach(([x,y,w,h])=>f.layers.forEach((l,i)=>{if(i<cut)return;
  const m=new THREE.Mesh(prism([[x,y],[x+w,y],[x+w,y+h],[x,y+h]],l.z0,l.z1-l.z0),new THREE.MeshStandardMaterial({color:l.color||col(l.material),roughness:rough(l.material),transparent:op,opacity:op?0.3:1}));
  m.receiveShadow=true;m.userData={kind:'floor',f,l,i,n:f.layers.length,room};wallGroup.add(m);pick.push(m)})))})}
function pipeLine(pts,z,color,data){const geo=new THREE.BufferGeometry().setFromPoints(pts.map(p=>new THREE.Vector3(p[0],p.length>2?p[2]:z,p[1])));
 const m=new THREE.Line(geo,new THREE.LineBasicMaterial({color}));m.userData=data;wallGroup.add(m);pick.push(m)}
function buildHeating(){if(!heizOn())return;HEAT.filter(x=>planShown(x)).forEach(x=>{
 const mf=x.manifold,showPipes=shown(x._sid),showMf=showPipes||shown(mf.storey||x._sid);
 if(!showPipes&&!showMf)return;
 const ms=ALL.find(s=>s.id===mf.storey),ceil=ms?ms.elevation+ms.height:x.z;
 x.circuits.forEach(c=>{const color=PIPE_COLOR;
  if(showPipes){pipeLine(c.field,x.z,color,{kind:'pipe',x,c,part:'Verlegefläche'});
   pipeLine(c.feed_supply,x.z,PIPE_COLOR,{kind:'pipe',x,c,part:'Anbindung Vorlauf'});pipeLine(c.feed_return,x.z,PIPE_RETURN_COLOR,{kind:'pipe',x,c,part:'Anbindung Rücklauf'})}
  else{[['Anbindung Vorlauf',c.feed_supply,PIPE_COLOR],['Anbindung Rücklauf',c.feed_return,PIPE_RETURN_COLOR]].forEach(([part,pts,colP])=>{
   if(pts.length>=2&&pts[0].length>2&&pts[1].length>2&&Math.abs(pts[1][2]-pts[0][2])>1e-6)
    pipeLine([pts[0],[pts[0][0],pts[0][1],Math.min(pts[1][2],ceil)]],x.z,colP,{kind:'pipe',x,c,part})})}});
 const hasTgaPart=Boolean(mf.part&&((H.installation&&H.installation.parts)||[]).some(p=>p.id===mf.part&&(!p.storey||shown(p.storey))&&(planOn()||!p.planned)));
 if(!hasTgaPart){
  const [px,py]=mf.position,w=mf.width,d=mf.depth||0.08,h=mf.height||0.45,mz=mf.z!=null?mf.z:x.z;
  const m=new THREE.Mesh(prism([[px-w/2,py-d/2],[px+w/2,py-d/2],[px+w/2,py+d/2],[px-w/2,py+d/2]],mz,h),new THREE.MeshStandardMaterial({color:'#B8BEC6',roughness:0.4,metalness:0.4}));
  m.castShadow=true;m.userData={kind:'manifold',x};wallGroup.add(m);pick.push(m)}})}
buildWalls();
// Named 3D viewpoints ("Standorte") bound to the active HOME
const vpSel=document.getElementById('standort3d'),vpSaveBtn=document.getElementById('savestandort3d'),vpStdBtn=document.getElementById('setstdstandort3d'),vpDelBtn=document.getElementById('delstandort3d');
const vpDlg=document.getElementById('standort-dlg'),vpForm=document.getElementById('standort-form'),vpInput=document.getElementById('standort-name'),vpErr=document.getElementById('standort-err'),vpCancel=document.getElementById('standort-cancel');
let viewpoints=[],vpSaveTimer=0,vpStdTimer=0;
try{const vpEl=document.getElementById('viewpoints');viewpoints=vpEl?JSON.parse(vpEl.textContent||'[]'):[]}catch(_){viewpoints=[]}
function renderStandorte(selectId){
 if(!vpSel)return;
 const prev=selectId!==undefined?selectId:vpSel.value;
 vpSel.innerHTML='';
 const defOpt=document.createElement('option');defOpt.value='';defOpt.textContent=viewpoints.length?'– Standort wählen –':'– keine Standorte –';vpSel.appendChild(defOpt);
 viewpoints.forEach(vp=>{const o=document.createElement('option');o.value=vp.id;o.textContent=vp.name;vpSel.appendChild(o)});
 vpSel.value=viewpoints.some(v=>v.id===prev)?prev:'';
 if(vpDelBtn)vpDelBtn.disabled=!vpSel.value;
}
async function postViewpointApi(url,payload){
 const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
 const data=await r.json().catch(()=>({error:'Ungültige Serverantwort'}));
 if(!r.ok)throw new Error(data.error||('HTTP '+r.status));
 return data;
}
if(vpSel)vpSel.onchange=()=>{
 if(vpDelBtn)vpDelBtn.disabled=!vpSel.value;
 const vp=viewpoints.find(v=>v.id===vpSel.value);
 if(vp)camCtrl.setView(vp.pos,vp.focus,vp.zoom);
};
if(vpSaveBtn&&vpDlg&&vpForm&&vpInput)vpSaveBtn.onclick=()=>{
 const cur=viewpoints.find(v=>v.id===(vpSel&&vpSel.value));
 vpInput.value=cur?cur.name:'';
 if(vpErr)vpErr.textContent='';
 vpDlg.showModal();
 vpInput.focus();vpInput.select();
};
if(vpCancel&&vpDlg)vpCancel.onclick=()=>vpDlg.close();
if(vpForm)vpForm.onsubmit=async e=>{
 e.preventDefault();
 const name=(vpInput.value||'').trim();
 if(!name){if(vpErr)vpErr.textContent='Bitte einen Namen eingeben.';vpInput.focus();return}
 const dup=viewpoints.find(v=>v.name.toLowerCase()===name.toLowerCase());
 if(dup&&!confirm('Standort „'+dup.name+'“ existiert bereits. Überschreiben?'))return;
 const v=camCtrl.getView();
 try{
  const res=await postViewpointApi('/api/viewpoints/save',{name,pos:v.pos,focus:v.focus,zoom:v.zoom});
  viewpoints=res.viewpoints||[];
  renderStandorte(res.viewpoint?res.viewpoint.id:'');
  if(typeof PhotoPanel3d!=='undefined')PhotoPanel3d.setViewpoints(viewpoints);
  vpDlg.close();
  if(vpSaveBtn){clearTimeout(vpSaveTimer);vpSaveBtn.classList.add('saved');vpSaveBtn.textContent='Gespeichert \u2713';
   vpSaveTimer=setTimeout(()=>{vpSaveBtn.textContent='Speichern\u2026';vpSaveBtn.classList.remove('saved')},1500)}
 }catch(err){if(vpErr)vpErr.textContent=err.message||'Speichern fehlgeschlagen.'}
};
if(vpStdBtn)vpStdBtn.onclick=async()=>{
 const v=camCtrl.getView();
 try{
  const res=await postViewpointApi('/api/viewpoints/set_default',{pos:v.pos,focus:v.focus,zoom:v.zoom});
  defaultViewpoint=res.default||v;
  clearTimeout(vpStdTimer);vpStdBtn.classList.add('saved');vpStdBtn.textContent='Standard \u2713';
  vpStdTimer=setTimeout(()=>{vpStdBtn.textContent='Als Standard';vpStdBtn.classList.remove('saved')},1500);
  showCopyToast('Aktuelle Position als Standard gespeichert');
 }catch(err){alert(err.message||'Speichern als Standard fehlgeschlagen.')}
};
if(vpDelBtn&&vpSel)vpDelBtn.onclick=async()=>{
 const vp=viewpoints.find(v=>v.id===vpSel.value);
 if(!vp)return;
 if(!confirm('Standort „'+vp.name+'“ wirklich löschen?'))return;
 try{
  const res=await postViewpointApi('/api/viewpoints/delete',{id:vp.id});
  viewpoints=res.viewpoints||[];
  renderStandorte('');
  if(typeof PhotoPanel3d!=='undefined')PhotoPanel3d.setViewpoints(viewpoints);
 }catch(err){alert(err.message||'Löschen fehlgeschlagen.')}
};
renderStandorte('');
const copyToast=document.createElement('div');copyToast.id='copytoast3d';copyToast.setAttribute('aria-live','polite');box.appendChild(copyToast);
let copyToastTimer=0;
function showCopyToast(text){
 copyToast.textContent=text;copyToast.classList.add('on');
 clearTimeout(copyToastTimer);copyToastTimer=setTimeout(()=>copyToast.classList.remove('on'),1800)}
function copyText(text){
 if(navigator.clipboard&&navigator.clipboard.writeText)return navigator.clipboard.writeText(text).catch(()=>fallbackCopy(text));
 return fallbackCopy(text)}
function fallbackCopy(text){
 const ta=document.createElement('textarea');ta.value=text;ta.style.cssText='position:fixed;opacity:0;pointer-events:none';
 document.body.appendChild(ta);ta.select();try{document.execCommand('copy')}finally{ta.remove()}
 return Promise.resolve()}
addEventListener('keydown',e=>{
 const t=(e.target&&e.target.tagName)||'';if(t==='INPUT'||t==='TEXTAREA'||t==='SELECT')return;
 if((e.ctrlKey||e.metaKey)&&!e.altKey&&e.key.toLowerCase()==='c'){
  const sel=window.getSelection?String(window.getSelection()):'';
  if(sel||!hoveredMat)return;
  e.preventDefault();
  copyText(hoveredMat).then(()=>showCopyToast('Kopiert: '+hoveredMat));
  return}
 if(e.ctrlKey||e.metaKey||e.altKey)return;
 if(e.key==='Escape'){clearFocusHighlight();return}
 if(e.key==='Home'||e.key==='r'||e.key==='R'){e.preventDefault();camCtrl.resetView()}});
ALL.forEach(s=>{const b=storeyBox(s.id);if(b)b.onchange=()=>{localStorage.setItem('weingaerten.geschoss.'+s.id,b.checked?'1':'0');buildWalls()}});
if(tragend)tragend.onchange=()=>{localStorage.setItem('weingaerten.tragend',tragend.checked?'1':'0');syncTragendControls();buildWalls()};
if(geplant)geplant.onchange=()=>{localStorage.setItem('weingaerten.geplant',geplant.checked?'1':'0');buildWalls()};
transp.onchange=()=>{localStorage.setItem('weingaerten.transp',transp.checked?'1':'0');buildWalls()};
decke.onchange=()=>{localStorage.setItem('weingaerten.decke',decke.checked?'1':'0');buildWalls()};
if(stuhl)stuhl.onchange=()=>{localStorage.setItem('weingaerten.dachstuhl',stuhl.checked?'1':'0');buildWalls()};
if(dach)dach.onchange=()=>{localStorage.setItem('weingaerten.dach',dach.checked?'1':'0');buildWalls()};
if(heiz)heiz.onchange=()=>{localStorage.setItem('weingaerten.heizung',heiz.checked?'1':'0');buildWalls()};if(abw)abw.onchange=()=>{localStorage.setItem('weingaerten.abwasser',abw.checked?'1':'0');buildWalls()};if(zuw)zuw.onchange=()=>{localStorage.setItem('weingaerten.zuwasser',zuw.checked?'1':'0');buildWalls()};if(elk)elk.onchange=()=>{localStorage.setItem('weingaerten.elektrik',elk.checked?'1':'0');buildWalls()};
if(photoMarker)photoMarker.onchange=()=>{localStorage.setItem('weingaerten.photomarker',photoMarker.checked?'1':'0');buildWalls()};
function getLayerState(){
 const storeys={};ALL.forEach(s=>{const b=storeyBox(s.id);if(b)storeys[s.id]=b.checked});
 const technik={};[['heizung',heiz],['abwasser',abw],['zuwasser',zuw],['elektrik',elk]].forEach(([k,el])=>{if(el&&!el.disabled)technik[k]=el.checked});
 return {storeys,decke:!!(decke&&decke.checked),dachstuhl:!!(stuhl&&stuhl.checked),dach:!!(dach&&dach.checked),
  transp:!!(transp&&transp.checked),tragend:!!(tragend&&tragend.checked),geplant:!!(geplant&&geplant.checked),technik}}
function applyLayerState(layers){
 if(!layers||typeof layers!=='object')return;
 if(layers.storeys)ALL.forEach(s=>{const b=storeyBox(s.id);if(b&&typeof layers.storeys[s.id]==='boolean'){b.checked=layers.storeys[s.id];localStorage.setItem('weingaerten.geschoss.'+s.id,b.checked?'1':'0')}});
 [['decke',decke,'weingaerten.decke'],['dachstuhl',stuhl,'weingaerten.dachstuhl'],['dach',dach,'weingaerten.dach'],['transp',transp,'weingaerten.transp'],['tragend',tragend,'weingaerten.tragend'],['geplant',geplant,'weingaerten.geplant']].forEach(([k,el,ls])=>{
  if(el&&!el.disabled&&typeof layers[k]==='boolean'){el.checked=layers[k];localStorage.setItem(ls,el.checked?'1':'0')}});
 if(layers.technik){
  const hzVal=typeof layers.technik.heizung==='boolean'?layers.technik.heizung:layers.technik.wandheizung;
  if(heiz&&!heiz.disabled&&typeof hzVal==='boolean'){heiz.checked=hzVal;localStorage.setItem('weingaerten.heizung',heiz.checked?'1':'0')}
  [['abwasser',abw,'weingaerten.abwasser'],['zuwasser',zuw,'weingaerten.zuwasser'],['elektrik',elk,'weingaerten.elektrik']].forEach(([k,el,ls])=>{
   if(el&&!el.disabled&&typeof layers.technik[k]==='boolean'){el.checked=layers.technik[k];localStorage.setItem(ls,el.checked?'1':'0')}})}
 syncTragendControls();buildWalls()}
function flyToRoom(roomKey){
 const m=/^storey:([^/]+)\/(.+)$/.exec(roomKey||'');if(!m)return false;
 const stObj=ALL.find(s=>s.id===m[1]);if(!stObj)return false;
 const rm=(stObj.rooms||[]).find(r=>r.id===m[2]);if(!rm)return false;
 const b=storeyBox(stObj.id);if(b&&!b.checked){b.checked=true;localStorage.setItem('weingaerten.geschoss.'+stObj.id,'1');buildWalls()}
 const [rx,ry,rw,rh]=rm.rects&&rm.rects.length?rm.rects.reduce((a,c)=>c[2]*c[3]>a[2]*a[3]?c:a):(rm.rect||[0,0,2,2]);
 const eyeZ=(stObj.elevation||0)+1.55;
 const cxR=rx+rw/2,cyR=ry+rh/2;
 camCtrl.setView([rx+Math.min(0.45,rw*0.2),eyeZ,ry+Math.min(0.45,rh*0.2)],[cxR,eyeZ-0.15,cyR],1.0);
 return true}
const _photoFrustum=new THREE.Frustum(),_photoProjMat=new THREE.Matrix4(),_photoPosVec=new THREE.Vector3();
function isPhotoMarkerVisible(p){
 const c=p&&p.camera;
 if(!c||!Array.isArray(c.pos)||!Array.isArray(c.focus))return false;
 camera.updateMatrixWorld();
 _photoProjMat.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
 _photoFrustum.setFromProjectionMatrix(_photoProjMat);
 _photoPosVec.set(c.pos[0],c.pos[1],c.pos[2]);
 return _photoFrustum.containsPoint(_photoPosVec)}
if(typeof PhotoPanel3d!=='undefined')PhotoPanel3d.init({
 photos:housePhotos,refs:housePhotoRefs,viewpoints,
 hooks:{getView:()=>camCtrl.getView(),setView:(pos,foc,zm)=>camCtrl.setView(pos,foc,zm),
  getLayerState,applyLayerState,flyToRoom,toast:showCopyToast,isPhotoVisible:isPhotoMarkerVisible,
  onPhotosChanged:(list,aid)=>{housePhotos=list||[];activePhotoId=aid||'';buildWalls()}}});
const asm=H.assemblies||{};
const ray=new THREE.Raycaster(),mouse=new THREE.Vector2();ray.params.Line.threshold=0.02;
let pickRaf=0,pendingMove=null;
function cancelPick(){if(pickRaf){cancelAnimationFrame(pickRaf);pickRaf=0}pendingMove=null}
function activeSubOf(u){
 if(!u||u.kind!=='ip_part'||!u.p||!selectedTga||selectedTga.partId!==u.p.id||!u.assemblyPart)return null;
 return Parts3d.subInfo(u.p,u.assemblyPart)}
function tgaSubMeshes(partId,subId){
 return pick.filter(m=>m.visible&&m.userData.kind==='ip_part'&&m.userData.p&&m.userData.p.id===partId&&(!subId||m.userData.assemblyPart===subId))}
function tgaHasSubElements(partId){
 return pick.some(m=>m.visible&&m.userData.kind==='ip_part'&&m.userData.p&&m.userData.p.id===partId&&m.userData.assemblyPart&&Parts3d.subInfo(m.userData.p,m.userData.assemblyPart))}
function subLinksOf(u,sub){
 const links=[],enc=encodeURIComponent,p=u.p;
 if(sub.isMain){
  if(p&&p.component)links.push(['TGA','/katalog/tga?embed=1#'+enc(p.component)]);
  return links;
 }
 if(sub.kind==='material'&&sub.ref){
  links.push(['Material','/katalog/materialien?embed=1#'+enc(sub.ref)]);
 }else if(sub.ref){
  links.push(['TGA','/katalog/tga?embed=1#'+enc(sub.ref)]);
  const cid=String(sub.ref).replace(/^tga-component:/,'');
  if(SMART_TGA.has(cid))links.push(['Smart','/smarthome/geraete?embed=1&tga='+enc(cid)+'#'+enc(cid)]);
 }
 if(p&&p.component)links.push(['Baugruppe','/katalog/tga?embed=1#'+enc(p.component)]);
 return links}
function handleTgaClick(e,obj,hitPoint){
 const u=obj.userData,p=u.p;
 const isSamePart=Boolean(selectedTga&&selectedTga.partId===p.id);
 const sub=isSamePart&&u.assemblyPart?Parts3d.subInfo(p,u.assemblyPart):null;
 unhot();
 clearFocusHighlight(true);
 if(sub){
  selectedTga={partId:p.id,subId:sub.id};
  applyFocusVisual(tgaSubMeshes(p.id,sub.id));
  const t=Parts3d.subTip(u,sub);
  showTip(e,t[0],t[1]);
  Detail3d.live(subLinksOf(u,sub));
  showCopyToast('Markiert: '+(sub.name||sub.id)+' ('+sub.id+')');
 }else{
  selectedTga={partId:p.id,subId:null};
  applyFocusVisual(tgaSubMeshes(p.id,null));
  const t=Parts3d.tip(u);
  showTip(e,t[0],t[1]);
  Detail3d.live(linksOf(u,hitPoint));
  const hasSub=tgaHasSubElements(p.id);
  showCopyToast('Markiert: '+(p.component_name||p.id)+(hasSub?' – erneut klicken für Unterelement':''));
 }}
// Highlight the whole component/run when hovering one segment of a multi-mesh pipe, cable, or TGA part
function hoverGroupOf(o){
 if(!o||!o.userData)return [];
 const u=o.userData;
 if(u.kind==='room')return [];
 if(u.kind==='ip_part'&&u.p){
  if(activeSubOf(u))return tgaSubMeshes(u.p.id,u.assemblyPart);
  return pick.filter(m=>m.visible&&m.userData.kind==='ip_part'&&m.userData.p&&m.userData.p.id===u.p.id);
 }
 if((u.kind==='ww_pipe'||u.kind==='tw_pipe'||u.kind==='el_cable')&&u.r)return pick.filter(m=>m.visible&&m.userData.kind===u.kind&&m.userData.r&&m.userData.r.id===u.r.id);
 if(u.kind==='wh_link'&&u.k)return pick.filter(m=>m.visible&&m.userData.kind==='wh_link'&&m.userData.k===u.k);
 return [o]}
function unhot(){hoveredMat=null;if(hotMeshes.length){hotMeshes.forEach(m=>{if(!m.material||!m.material.emissive)return;if(focusMatOrig.has(m.material)){m.material.emissive.set('#FF6D00');m.material.emissiveIntensity=0.55}else{m.material.emissive.set('#000000')}});hotMeshes=[];hot=null;requestRender()}else if(hot){hot=null}}
function handleHover(e){if(dragging||e.buttons||Detail3d.held(e))return;const prevHot=hot;const r=renderer.domElement.getBoundingClientRect();
 mouse.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);ray.setFromCamera(mouse,camera);
 const hits=ray.intersectObjects(pick,false).filter(h=>h.object.visible);
 const hit=hits[0]||null;
 const o=hit?hit.object:null;
 const hitPoint=hit?hit.point:null;
 if(hot&&hot!==o)unhot();
 if(!o){hoveredMat=null;Detail3d.idle();return}
 const u=o.userData;
 const sub=activeSubOf(u);
 const isAlreadyMarked=Boolean(selectedTga&&u.kind==='ip_part'&&u.p&&selectedTga.partId===u.p.id&&(selectedTga.subId?selectedTga.subId===u.assemblyPart:!sub));
 if(u.kind!=='room'&&o!==hot&&!isAlreadyMarked){const grp=hoverGroupOf(o).filter(m=>m.material&&m.material.emissive);grp.forEach(m=>{m.material.emissive.set('#1C69D4');m.material.emissiveIntensity=0.35});if(grp.length){hotMeshes=grp;hot=o}}
 if(hot!==prevHot)requestRender();
 hoveredMat=(sub&&sub.kind==='material')?sub.ref:materialOf(u);
 if(u.kind==='layer')showTip(e,[u.w.name||u.w.id,(asm[u.w.assembly]||{}).name||u.w.assembly,'Schicht '+(u.i+1)+'/'+u.n+': '+mname(u.l.material),'Dicke '+cmf(u.l.thickness),wallStatusLine(u.w,hitPoint)].filter(Boolean),col(u.l.material));
 else if(u.kind==='timber')showTip(e,[u.w.name||u.w.id,'Fachwerk: '+(u.part.kind==='beam'?'Balken':'Gefach'),mname(u.part.material),wallStatusLine(u.w,hitPoint)].filter(Boolean),col(u.part.material));
 else if(u.kind==='part')showTip(e,[u.o.name||u.o.component,'Öffnung '+u.o.id+' in '+(u.w.name||u.w.id),(PART_DE[u.p.kind]||u.p.kind)+': '+mname(u.p.material),
  cmf(u.o.params.width).replace(' cm','')+' × '+cmf(u.o.params.height)],col(u.p.material));
 else if(u.kind==='reveal')showTip(e,['Laibung','Öffnung '+u.o.id+' in '+(u.w.name||u.w.id),mname(u.rv.material)],col(u.rv.material));
 else if(u.kind==='end_cap')showTip(e,['Stirnseite Wand',u.w.name||u.w.id,mname(u.ec.material),'Fläche '+u.ec.area.toFixed(2).replace('.',',')+' m²'],col(u.ec.material));
 else if(u.kind==='found'){if(u.footing)showTip(e,[u.footing.name,mname(u.footing.material),'UK '+u.footing.z_bottom.toFixed(2).replace('.',',')+' m, Höhe '+cmf(u.footing.height)],col(u.footing.material));else if(u.zone)showTip(e,[u.zone.name,mname(u.l.material),'Dicke '+cmf(u.l.thickness)+', OK '+u.zone.z_top.toFixed(2).replace('.',',')+' m'],col(u.l.material));else showTip(e,['Bodenplatte',mname(u.l.material),'Dicke '+cmf(u.l.thickness)],col(u.l.material))}
 else if(u.kind==='ceil')showTip(e,[u.c.name||u.c.id,(asm[u.c.assembly]||{}).name||u.c.assembly,'Schicht '+(u.i+1)+'/'+u.n+': '+mname(u.l.material),'Dicke '+cmf(u.l.thickness)+(u.l.direction?(u.l.direction==='south_north'?', Süd-Nord':', West-Ost'):'')],col(u.l.material));
 else if(u.kind==='joist'){const bm=(u.b&&u.b.material)||u.j.material,bw=(u.b&&u.b.width)||u.j.width,bh=(u.b&&u.b.height)||u.j.height;showTip(e,['Deckenbalken '+(u.b&&u.b.id?u.b.id:((u.i+1)+'/'+u.j.count))+(u.j.estimated?' (geschätzt)':''),mname(bm),cmf(bw).replace(' cm','')+' × '+cmf(bh),'Länge '+u.b.length.toFixed(2).replace('.',',')+' m'],col(bm))}
 else if(u.kind==='ceil_conc')showTip(e,['Betondecke: '+(u.ca.name||u.ca.id),mname(u.ca.material),'Dicke '+cmf(u.ca.thickness)+', Fläche '+u.ca.area.toFixed(2).replace('.',',')+' m²'],col(u.ca.material));
 else if(u.kind==='ceil_girder')showTip(e,['Unterzug: '+(u.g.name||u.g.id),mname(u.g.material),cmf(u.g.width).replace(' cm','')+' × '+cmf(u.g.height),'Länge '+u.g.length.toFixed(2).replace('.',',')+' m'],col(u.g.material));
 else if(u.kind==='ceil_infill')showTip(e,['Gefachfüllung · '+u.part,mname(u.mat),'Fläche '+u.inf.area.toFixed(2).replace('.',',')+' m²'],col(u.mat));
 else if(u.kind==='roofm'){const same=ROOF.filter(x=>x._sid===u.r._sid&&x.kind===u.r.kind);
  showTip(e,[u.r.name+' '+(same.indexOf(u.r)+1)+'/'+same.length+(u.r._est?' (geschätzt)':''),mname(u.r.material),cmf(u.r.width).replace(' cm','')+' × '+cmf(u.r.height),'Länge '+u.r.length.toFixed(2).replace('.',',')+' m'],col(u.r.material))}
 else if(u.kind==='roofc')showTip(e,[u.f.name+(u.c.estimated?' (geschätzt)':''),(asm[u.c.assembly]||{}).name||u.c.assembly,'Schicht '+(u.i+1)+'/'+u.n+': '+mname(u.l.material),'Dicke '+cmf(u.l.thickness),'Fläche '+u.f.area_net.toFixed(2).replace('.',',')+' m²'],col(u.l.material));
 else if(u.kind==='roofo')showTip(e,[u.o.name||u.o.id,u.o.kind==='chimney'?'Kamin '+cmf(u.o.size[0]).replace(' cm','')+' × '+cmf(u.o.size[1]):'Dachfenster '+cmf(u.o.size[0]).replace(' cm','')+' × '+cmf(u.o.size[1]),u.o.rafters_cut.length?'Balkenwechsel: '+u.o.rafters_cut.join(', '):'']);
 else if(u.kind==='stair'){const t=u.p._stair;showTip(e,[(t.name||t.id)+(t.estimated?' (geschätzt)':''),u.p.name+' / '+t.counts[u.p.kind],mname(u.p.material)+(u.p.color?', gestrichen':''),'Steigung '+cmf(t.rise)+', Auftritt '+cmf(t.going)],u.p.color||col(u.p.material))}
 else if(u.kind==='facade'){const f=u.p._f,fcn=((H.components||{})[u.p.component||f.component]||{}).name;showTip(e,['Fassade Stülpschalung'+(f.estimated?' (geschätzt)':''),fcn?'Bauteil: '+fcn:'',mname(f.material),'Wand '+u.p.wall+', Reihe '+u.p.row,'Stück '+u.p.length.toFixed(2).replace('.',',')+' m, Brett '+f.board.length.toFixed(1).replace('.',',')+' m × '+cmf(f.board.width)+' × '+cmf(f.board.thickness),'Überlappung '+cmf(f.overlap),wallStatusLine(wallOf(u.p._sid,u.p.wall),hitPoint)].filter(Boolean),u.p.color||col(f.material))}
 else if(u.kind==='lining'){const l=u.p._lin,ly=l.layers[u.p.layer];showTip(e,['Innendämmung '+l.id+' – '+(l.wall_name||l.wall),(asm[l.assembly]||{}).name||l.name||l.assembly,'Schicht '+(u.p.layer+1)+'/'+l.layers.length+': '+mname(u.p.material),'Dicke '+cmf(ly.thickness)+', Fläche '+l.area.toFixed(2).replace('.',',')+' m²',wallStatusLine(wallOf(u.p._sid,u.p.wall),hitPoint)].filter(Boolean),u.p.color||col(u.p.material))}
 else if(u.kind==='well'){const w=u.p._well;showTip(e,[(w.name||w.id)+(w.estimated?' (geschätzt)':''),u.p.name+': '+mname(u.p.material),'lichte Maße '+cmf(w.width).replace(' cm','')+' × '+cmf(w.projection).replace(' cm','')+' × '+cmf(w.depth),'vor Fenster '+w.opening],col(u.p.material))}
 else if(u.kind==='floor')showTip(e,[(u.f.name||u.f.id)+' – '+u.room.name,(asm[u.f.assembly]||{}).name||u.f.assembly,'Schicht '+(u.i+1)+'/'+u.n+': '+mname(u.l.material)+(u.l.heated?' (Rohrebene)':''),'Dicke '+cmf(u.l.thickness)],u.l.color||col(u.l.material));
 else if(u.kind==='pipe')showTip(e,[u.c.name||u.c.id,'Raum '+u.c.room+' – '+u.part,(u.c.pattern==='spiral'?'Schnecke':'Mäander')+', Abstand '+cmf(u.c.spacing)+', Ø '+cmf(u.x.pipe_diameter),'Rohrlänge '+u.c.length.toFixed(1).replace('.',',')+' m'+(u.x.estimated?' (geschätzt)':'')],PIPE_COLOR);
 else if(u.kind==='manifold')showTip(e,[u.x.manifold.name||'Heizkreisverteiler',u.x.name||'',u.x.circuits.length+' Heizkreise, '+u.x.length.toFixed(1).replace('.',',')+' m Rohr'+(u.x.estimated?' (geschätzt)':'')]);else if(Waste3d.KINDS.includes(u.kind)){const t=Waste3d.tip(u);showTip(e,t[0],t[1])}else if(Water3d.KINDS.includes(u.kind)){const t=Water3d.tip(u);showTip(e,t[0],t[1])}else if(Electric3d.KINDS.includes(u.kind)){const t=Electric3d.tip(u);showTip(e,t[0],t[1])}else if(Parts3d.KINDS.includes(u.kind)){const t=sub?Parts3d.subTip(u,sub):Parts3d.tip(u);showTip(e,t[0],t[1])}else if(Room3d.KINDS.includes(u.kind)){const t=Room3d.tip(u);showTip(e,t[0],t[1])}else if(WallHeat3d.KINDS.includes(u.kind)){const t=WallHeat3d.tip(u);showTip(e,t[0],t[1])}else if(Railing3d.KINDS.includes(u.kind)){const t=Railing3d.tip(u);showTip(e,t[0],t[1])}else if(Photos3d.KINDS.includes(u.kind)){const t=Photos3d.tip(u);showTip(e,t[0],t[1])}
 else if(u.kind==='struct')showTip(e,[(STRUCT_DE[u.s.kind]||u.s.kind)+': '+(u.s.name||u.s.id),mname(u.s.material),cmf(u.s.width).replace(' cm','')+' × '+cmf(u.s.kind==='beam'?u.s.height:Math.max(...u.s.footprint.map(p=>p[1]))-Math.min(...u.s.footprint.map(p=>p[1]))),'Länge '+u.s.length.toFixed(2).replace('.',',')+' m'],col(u.s.material));
 else showTip(e,[(u.r.number?u.r.number+' ':'')+u.r.name,u.r.area.toFixed(2).replace('.',',')+' m²'+(u.r.volume?', '+u.r.volume.toFixed(1).replace('.',',')+' m³':''),u.r.usage?u.r.usage+' '+(u.r.usage_name||''):'']);
 Detail3d.live(sub?subLinksOf(u,sub):linksOf(u,hitPoint))}
renderer.domElement.addEventListener('pointermove',e=>{if(dragging||e.buttons)return;pendingMove=e;
 if(!pickRaf)pickRaf=requestAnimationFrame(()=>{pickRaf=0;const ev=pendingMove;pendingMove=null;if(ev)handleHover(ev)})});
renderer.domElement.addEventListener('pointerleave',e=>{cancelPick();if(Detail3d.inTip(e.relatedTarget))return;Detail3d.idle();unhot()});
renderer.domElement.addEventListener('dblclick',e=>{const r=renderer.domElement.getBoundingClientRect();
 mouse.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);ray.setFromCamera(mouse,camera);
 const hit=ray.intersectObjects(pick,false).find(h=>h.object.visible);
 if(hit&&hit.object.userData.kind==='photo_cam'&&typeof PhotoPanel3d!=='undefined'){PhotoPanel3d.showPhotoDetail(hit.object.userData.photo.id,true);return}
 if(hit&&hit.object.userData.kind==='part'&&hit.object.userData.o.component){location.href='/katalog/bauteile#'+encodeURIComponent(hit.object.userData.o.component);return}
 // no own double-click action on the object: level the horizon
 camCtrl.levelHorizon()});
// orbit pivot (both buttons): centre of the marked room/part, else the visible model point in the screen centre (null = in front of the camera)
camCtrl.setPivotProvider(()=>{
 if(focusHelper&&focusHelper.box&&!focusHelper.box.isEmpty())return focusHelper.box.getCenter(new THREE.Vector3());
 mouse.set(0,0);ray.setFromCamera(mouse,camera);
 const hit=ray.intersectObjects(pick,false).find(h=>h.object.visible);
 return hit?hit.point.clone():null});
let clickStart=null;
renderer.domElement.addEventListener('pointerdown',e=>{clickStart=e.button===0?[e.clientX,e.clientY]:null});
renderer.domElement.addEventListener('pointerup',e=>{if(!clickStart||e.button!==0)return;
 const moved=Math.hypot(e.clientX-clickStart[0],e.clientY-clickStart[1]);clickStart=null;if(moved>5)return;
 const r=renderer.domElement.getBoundingClientRect();
 mouse.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);ray.setFromCamera(mouse,camera);
 const hit=ray.intersectObjects(pick,false).find(h=>h.object.visible);
 if(hit&&hit.object.userData.kind==='photo_cam'&&typeof PhotoPanel3d!=='undefined'){PhotoPanel3d.showPhotoDetail(hit.object.userData.photo.id,false);return}
 if(hit&&hit.object.userData.kind==='ip_part'&&hit.object.userData.p){handleTgaClick(e,hit.object,hit.point);return}
 if(selectedTga){unhot();clearFocusHighlight();Detail3d.idle()}});
// links to Wände / Aufbau / Material / Bauteil in the hover tooltip, opened in the detail panel
// the wall an object belongs to (wall layer, opening, facade board, lining, built-in part) and its Aufbau
const wallOf=(sid,id)=>WALLS.find(w=>w._sid===sid&&w.id===id);
function wallPointStatus(w,hitPoint){
 if(!w||!hitPoint||!w.start||!w.end)return null;
 const dx=w.end[0]-w.start[0],dy=w.end[1]-w.start[1],len=Math.hypot(dx,dy);
 if(len<=1e-6)return null;
 const u=((hitPoint.x-w.start[0])*dx+(hitPoint.z-w.start[1])*dy)/len;
 const zLocal=hitPoint.y-(w.z0||0);
 const st=ALL.find(s=>s.id===w._sid);
 const linings=((st&&st.linings)||[]).filter(l=>l.wall===w.id&&u>=l.u0-1e-3&&u<=l.u1+1e-3&&zLocal>=l.z0-1e-3&&zLocal<=l.z1+1e-3);
 return {u,zLocal,linings};
}
function wallStatusLine(w,hitPoint){
 const ps=wallPointStatus(w,hitPoint);
 if(!ps)return '';
 const pos='Punkt u '+Math.round(ps.u*100)+' cm, h '+Math.round(ps.zLocal*100)+' cm';
 if(ps.linings.length){
  const names=[...new Set(ps.linings.map(l=>(asm[l.assembly]||{}).name||l.name||l.assembly))];
  return pos+' – mit Dämmung: '+names.join(', ');
 }
 return pos+' – ohne Dämmung';
}
const asmLink=(label,ref)=>[label,'/katalog/aufbauten?embed=1#'+encodeURIComponent(ref)];
function linksOf(u){const links=[],enc=encodeURIComponent;
 const w=u.w||(u.kind==='facade'||u.kind==='lining'?wallOf(u.p._sid,u.p.wall):null);
 if(u.w)links.push(['Wände','/waende?storey='+enc(u.w._sid)+'&embed=1#'+enc(u.w.id)]);
 if(u.kind==='facade'||u.kind==='lining')links.push(['Wände','/waende?storey='+enc(u.p._sid)+'&embed=1#'+enc(u.p.wall)]);
 if(Parts3d.KINDS.includes(u.kind)&&u.p&&u.p.host&&u.p.host.wall&&u.p.storey)links.push(['Wände','/waende?storey='+enc(u.p.storey)+'&embed=1#'+enc(u.p.host.wall)]);
 const wa=(w&&w.assembly)||(u.kind==='facade'&&u.p._f.assembly);
 if(wa&&(u.kind==='layer'||u.kind==='facade'))links.push(asmLink('Aufbau',wa));
 const m=materialOf(u);if(m)links.push(['Material','/katalog/materialien?embed=1#'+enc(m)]);
 const c=COMP_OF[u.kind]&&COMP_OF[u.kind](u);
 if(c){links.push(['TGA','/katalog/tga?embed=1#'+enc(c)]);
  const cid=String(c).replace(/^tga-component:/,'');
  if(SMART_TGA.has(cid)){
   const linkedDev=(u.p&&u.p.id&&PART_LINKS[u.p.id])||'';
   links.push(['Smart',linkedDev?('/smarthome/geraete?embed=1#'+enc(linkedDev)):('/smarthome/geraete?embed=1&tga='+enc(cid)+'#'+enc(cid))])}}
 if(u.kind==='part'&&u.o.component)links.push(['Bauteil','/katalog/bauteile?embed=1#'+enc(u.o.component)]);
 const fc=u.kind==='facade'&&(u.p.component||u.p._f.component);if(fc)links.push(['Bauteil','/katalog/bauteile?embed=1#'+enc(fc)]);
 // a wall layer of a clad wall: the facade component of that wall
 const wc=u.kind==='layer'&&WALL_COMP.get(u.w._sid+'/'+u.w.id);if(wc)links.push(['Bauteil','/katalog/bauteile?embed=1#'+enc(wc)]);
 return links}
renderer.domElement.addEventListener('pointerdown',()=>{cancelPick();Detail3d.idle()});
function size(){const w=box.clientWidth,h=box.clientHeight;if(!w||!h)return;viewW=w;viewH=h;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix();requestRender()}
new ResizeObserver(()=>{size();localStorage.setItem(hk,box.clientHeight)}).observe(box);size();
function ensureVisibleForWhere(where){
 let changed=false;
 const enable=(el,lsKey)=>{if(el&&!el.disabled&&!el.checked){el.checked=true;if(lsKey)localStorage.setItem(lsKey,'1');changed=true}};
 const clearTragend=()=>{if(tragend&&tragend.checked){tragend.checked=false;localStorage.setItem('weingaerten.tragend','0');syncTragendControls();changed=true}};
 const tradeBox={waste_water:[abw,'weingaerten.abwasser'],water_supply:[zuw,'weingaerten.zuwasser'],
  electrical:[elk,'weingaerten.elektrik'],heating:[heiz,'weingaerten.heizung'],wall_heating:[heiz,'weingaerten.heizung']};
 if(where.startsWith('storey:')){
  const parts=where.slice(7).split('.');const sid=parts[0],p1=parts[1],p2=parts[2];
  enable(storeyBox(sid),'weingaerten.geschoss.'+sid);
  if(p1==='roof_covering'){clearTragend();enable(dach,'weingaerten.dach')}
  else if(p1==='roof_structure')enable(stuhl,'weingaerten.dachstuhl');
  else if(p1==='wall_heating'||p1==='heating'){clearTragend();enable(heiz,'weingaerten.heizung')}
  else if(p1){
   const stObj=ALL.find(s=>s.id===sid);
   if(stObj){
    if((stObj.ceilings||[]).some(c=>c.id===p1))enable(decke,'weingaerten.decke');
    if(p2&&(stObj.linings||[]).some(l=>l.id===p2))clearTragend();
    if(p2&&(stObj.rooms||[]).some(r=>r.id===p1&&(r.coverings||[]).some(c=>c.id===p2)))clearTragend();
    if(p2&&(stObj.walls||[]).some(w=>w.id===p1&&(w.openings||[]).some(o=>o.id===p2)))clearTragend()}}}
 else if(where.startsWith('tga-part:')){
  clearTragend();
  const pid=where.slice(9).split('.')[0];
  const part=((H.installation&&H.installation.parts)||[]).find(p=>p.id===pid);
  if(part){if(part.storey)enable(storeyBox(part.storey),'weingaerten.geschoss.'+part.storey);
   const tb=tradeBox[partTrade(part)];if(tb)enable(tb[0],tb[1])}}
 else if(where.startsWith('tga-run:')||where.startsWith('tga-terminal:')){
  clearTragend();
  const isRun=where.startsWith('tga-run:'),id=where.slice(isRun?8:13).split('.')[0];
  const key=isRun?'runs':'terminals';
  [['waste_water',H.waste_water],['water_supply',H.water_supply],['electrical',H.electrical]].forEach(([tr,blk])=>{
   if(blk&&(blk[key]||[]).some(x=>x.id===id||x.ref===where.split('.')[0])){const tb=tradeBox[tr];if(tb)enable(tb[0],tb[1])}})}
 if(changed)buildWalls(true)}
function findMeshesForWhere(where){
 if(where==='house.foundation'||where.startsWith('house.foundation.'))return pick.filter(m=>m.userData.kind==='found');
 if(where.startsWith('tga-part:')){
  const pid=where.slice(9).split('.')[0];
  return pick.filter(m=>(m.userData.kind==='ip_part'||m.userData.kind==='ip_port')&&m.userData.p&&m.userData.p.id===pid)}
 if(where.startsWith('tga-run:')){
  const rid=where.slice(8).split('.')[0];
  return pick.filter(m=>{const u=m.userData;
   return ((u.kind==='ww_pipe'||u.kind==='tw_pipe'||u.kind==='el_cable'||u.kind==='el_open')&&u.r&&u.r.id===rid)
    ||((u.kind==='ww_part'||u.kind==='tw_part'||u.kind==='el_part')&&u.p&&u.p.run===rid)})}
 if(where.startsWith('tga-terminal:')){
  const tid=where.slice(13).split('.')[0];
  return pick.filter(m=>{const u=m.userData;
   return (u.kind==='ww_term'||u.kind==='tw_term'||u.kind==='el_box')&&u.t&&(u.t.id===tid||u.t.ref==='tga-terminal:'+tid)})}
 if(!where.startsWith('storey:'))return [];
 const parts=where.slice(7).split('.');const sid=parts[0],p1=parts[1],p2=parts[2];
 const stObj=ALL.find(s=>s.id===sid);
 if(!p1){
  return pick.filter(m=>{const u=m.userData;
   return (u.w&&u.w._sid===sid)||(u.r&&u.r._sid===sid)||(u.s&&u.s._sid===sid)||(u.c&&u.c._sid===sid)
    ||(u.p&&u.p._sid===sid)||(u.f&&u.f._sid===sid)})}
 if(p1==='roof_covering'){
  if(p2)return pick.filter(m=>m.userData.kind==='roofo'&&m.userData.c&&m.userData.c._sid===sid&&m.userData.o&&m.userData.o.id===p2);
  return pick.filter(m=>(m.userData.kind==='roofc'||m.userData.kind==='roofo')&&m.userData.c&&m.userData.c._sid===sid)}
 if(p1==='roof_structure')return pick.filter(m=>m.userData.kind==='roofm'&&m.userData.r&&m.userData.r._sid===sid);
 if(p1==='wall_heating'){
  const wh=stObj&&stObj.wall_heating;if(!wh)return [];
  if(p2)return pick.filter(m=>WallHeat3d.KINDS.includes(m.userData.kind)&&m.userData.x===wh&&((m.userData.f&&m.userData.f.id===p2)||(m.userData.c&&m.userData.c.id===p2)));
  return pick.filter(m=>WallHeat3d.KINDS.includes(m.userData.kind)&&m.userData.x===wh)}
 if(p1==='heating'){
  if(p2)return pick.filter(m=>m.userData.kind==='pipe'&&m.userData.x&&m.userData.x._sid===sid&&m.userData.c&&m.userData.c.id===p2);
  return pick.filter(m=>(m.userData.kind==='pipe'||m.userData.kind==='manifold')&&m.userData.x&&m.userData.x._sid===sid)}
 if(p2){
  const m3=pick.filter(m=>{const u=m.userData;
   if((u.kind==='part'||u.kind==='reveal')&&u.w&&u.w._sid===sid&&u.w.id===p1&&u.o&&u.o.id===p2)return true;
   if(u.kind==='lining'&&u.p&&u.p._sid===sid&&u.p._lin&&u.p._lin.id===p2)return true;
   if((u.kind==='cov_floor'||u.kind==='cov_wall')&&u.s&&u.s.id===sid&&u.room&&u.room.id===p1&&u.c&&u.c.id===p2)return true;
   return false});
  if(m3.length)return m3}
 return pick.filter(m=>{const u=m.userData;
  if((u.kind==='layer'||u.kind==='end_cap')&&u.w&&u.w._sid===sid&&u.w.id===p1)return true;
  if(u.kind==='facade'&&u.p&&u.p._sid===sid&&u.p.wall===p1)return true;
  if(u.kind==='room'&&u.r&&u.r._sid===sid&&u.r.id===p1)return true;
  if(u.kind==='floor'&&u.f&&u.f._sid===sid&&(u.f.id===p1||(u.room&&u.room.id===p1)))return true;
  if(u.kind==='stair'&&u.p&&u.p._sid===sid&&u.p._stair&&u.p._stair.id===p1)return true;
  if((u.kind==='ceil'||u.kind==='joist')&&u.c&&u.c._sid===sid&&u.c.id===p1)return true;
  if(u.kind==='struct'&&u.s&&u.s._sid===sid&&u.s.id===p1)return true;
  if(u.kind==='well'&&u.p&&u.p._sid===sid&&u.p._well&&u.p._well.id===p1)return true;
  if(u.kind==='railing'&&u.r&&u.r.id===p1)return true;
  return false})}
function focusWhere(where,fromMengen){
 if(!where)return;
 unhot();
 clearFocusHighlight(true);
 ensureVisibleForWhere(where);
 const matches=findMeshesForWhere(where);
 if(!matches.length){notifyMengen({type:'mengen-clear-focus'});showCopyToast('Element in 3D nicht gefunden: '+where);return}
 const box3=applyFocusVisual(matches);
 if(box3.isEmpty()){showCopyToast('Element in 3D nicht gefunden: '+where);return}
 if(where.startsWith('tga-part:'))selectedTga={partId:where.slice(9).split('.')[0],subId:null};
 const center=box3.getCenter(new THREE.Vector3());
 const bsize=box3.getSize(new THREE.Vector3());
 const rad=Math.max(bsize.length()/2,0.4);
 const d=Math.max(2.4,Math.min(span*1.5,rad*2.6));
 let dx=center.x-cx,dz=center.z-cz;
 const hl=Math.hypot(dx,dz);
 if(hl<0.5){dx=0.7071;dz=0.7071}else{dx/=hl;dz/=hl}
 const camPos=new THREE.Vector3(center.x+dx*d*0.85,center.y+Math.max(0.8,d*0.5),center.z+dz*d*0.85);
 camera.zoom=1;camera.updateProjectionMatrix();
 camCtrl.aimAt(camPos,center);
 showCopyToast('Markiert: '+where);
 requestRender();
 if(!fromMengen)notifyMengen({type:'mengen-highlight',where});
 focusTimer=setTimeout(clearFocusHighlight,30000)}
function openMengenDetail(where){
 if(typeof Detail3d==='undefined')return;
 const df=document.getElementById('detailframe');
 const cur=df&&df.getAttribute('src');
 if(!cur||!cur.startsWith('/mengen?embed=1')){
  Detail3d.open('/mengen?embed=1'+(where?'#focus='+encodeURIComponent(where):''))}}
function handleHash(){
 if(location.hash.startsWith('#photo=')&&typeof PhotoPanel3d!=='undefined'){
  PhotoPanel3d.selectPhoto(decodeURIComponent(location.hash.slice(7)),true);
 }else if(location.hash.startsWith('#focus=')){
  const where=decodeURIComponent(location.hash.slice(7));
  focusWhere(where,false);
  openMengenDetail(where);
 }else if(location.hash){const id=decodeURIComponent(location.hash.slice(1));
  WALLS.forEach(w=>(w.openings||[]).forEach(o=>{if(o.id!==id)return;const um=(o.rough.u0+o.rough.u1)/2,zm=(o.rough.zb+o.rough.zt)/2;
   const d=[Math.cos(w.direction*Math.PI/180),Math.sin(w.direction*Math.PI/180)];const n=w.normal_in;const s=w.reference==='outside_face'?0:(w.reference==='center'?w.thickness/2:w.thickness);
   const px=w.start[0]+d[0]*um+n[0]*(-s),py=w.start[1]+d[1]*um+n[1]*(-s);
   camera.zoom=1;camera.updateProjectionMatrix();
   camCtrl.aimAt(new THREE.Vector3(px-n[0]*4,w.z0+zm+0.8,py-n[1]*4),new THREE.Vector3(px,w.z0+zm,py));
   (opMeshes[id]||[]).forEach(m=>{m.material.emissive.set('#1C69D4');m.material.emissiveIntensity=0.5});requestRender();
   setTimeout(()=>{(opMeshes[id]||[]).forEach(m=>m.material.emissive.set('#000000'));requestRender()},2000)}))}}
handleHash();
addEventListener('hashchange',handleHash);
addEventListener('message',e=>{
 if(e.origin!==location.origin||!e.data||typeof e.data!=='object')return;
 if(e.data.type==='haus3d-focus'&&typeof e.data.where==='string')focusWhere(e.data.where,!!e.data.fromMengen);
 else if(e.data.type==='haus3d-clear-focus')clearFocusHighlight();
 else if(e.data.type==='smarthome-light-preview'||e.data.type==='smarthome-part-links')handleSmartHomeMsg(e.data)});
if(hueLightBox&&hueLightBox.checked)syncHueLightMode();
