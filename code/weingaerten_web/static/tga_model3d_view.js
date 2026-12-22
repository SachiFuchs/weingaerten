// /katalog/tga: interactive Three.js 3D preview for `install.layout.model3d` (mounted inside the 6-view editor, expandable).
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/OrbitControls.js';

const renderer=new THREE.WebGLRenderer({antialias:true});
renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
renderer.domElement.style.display='block';
renderer.domElement.style.width='100%';
renderer.domElement.style.height='100%';

const scene=new THREE.Scene();
scene.background=new THREE.Color('#EEF2F6');
const amb=new THREE.AmbientLight(0xffffff,0.75);scene.add(amb);
const key=new THREE.DirectionalLight(0xffffff,0.85);key.position.set(2.5,4,3.5);scene.add(key);
const rim=new THREE.DirectionalLight(0xdbeafe,0.4);rim.position.set(-3,-2,-2.5);scene.add(rim);
const lampLight=new THREE.PointLight('#FFD27D',0,1.2,1.5);lampLight.visible=false;scene.add(lampLight);

const camera=new THREE.PerspectiveCamera(38,1,0.002,50);
const controls=new OrbitControls(camera,renderer.domElement);
controls.enableDamping=false;

let content=new THREE.Group();scene.add(content);
let pickMeshes=[],mountedEl=null,ro=null,onPickCb=null,lastCompId=null,lastBounds=null,downPt=null,rafId=0,pendingArgs=null,modelGroup=null,cleanPreviewMode=false;
const ray=new THREE.Raycaster(),ptr=new THREE.Vector2();

const renderNow=()=>renderer.render(scene,camera);
controls.addEventListener('change',renderNow);

function resize(){
 if(!mountedEl||!mountedEl.isConnected)return;
 const w=Math.max(120,mountedEl.clientWidth),h=Math.max(100,mountedEl.clientHeight);
 renderer.setSize(w,h,false);
 camera.aspect=w/h;camera.updateProjectionMatrix();
 renderNow();
}

function fitCamera(b,preset){
 const cx=(b.x0+b.x1)/2,cy=(b.y0+b.y1)/2,cw=(b.w0+b.w1)/2;
 const span=Math.max(0.05,b.x1-b.x0,b.y1-b.y0,b.w1-b.w0);
 const dist=span*2.15;
 const dirs={
  iso:[0.85,0.65,1.05],front:[0,0,1],back:[0,0,-1],
  top:[0,1,0.001],bottom:[0,-1,0.001],right:[1,0,0],left:[-1,0,0]
 };
 const d=dirs[preset||'iso']||dirs.iso;
 const len=Math.hypot(d[0],d[1],d[2])||1;
 controls.target.set(cx,cy,cw);
 camera.position.set(cx+(d[0]/len)*dist,cy+(d[1]/len)*dist,cw+(d[2]/len)*dist);
 camera.near=Math.max(0.001,dist/500);
 camera.far=Math.max(10,dist*40);
 camera.updateProjectionMatrix();
 controls.update();
 renderNow();
}

function applyPreviewLight(lightState){
 if(!modelGroup||!window.TgaModel3dGeom)return;
 TgaModel3dGeom.applyLightState(THREE,modelGroup,lightState||null);
 if(cleanPreviewMode&&lightState&&lightState.on){
  const hex=TgaModel3dGeom.resolveLightHex(lightState);
  const bri=Math.max(0.05,Math.min(1,(lightState.brightness!=null?Number(lightState.brightness):100)/100));
  scene.background.set('#18202C');
  amb.intensity=0.22;key.intensity=0.28;rim.intensity=0.18;
  lampLight.color.set(hex);lampLight.intensity=0.35+bri*1.8;lampLight.position.set(0,-0.02,0.06);lampLight.visible=true;
 }else if(cleanPreviewMode){
  scene.background.set('#263040');
  amb.intensity=0.45;key.intensity=0.55;rim.intensity=0.3;
  lampLight.visible=false;lampLight.intensity=0;
 }else{
  scene.background.set('#EEF2F6');
  amb.intensity=0.75;key.intensity=0.85;rim.intensity=0.4;
  lampLight.visible=false;lampLight.intensity=0;
 }
 renderNow();
}

function buildScene(element,pick,pipeLen,opts){
 scene.remove(content);
 content=new THREE.Group();
 scene.add(content);
 pickMeshes=[];
 modelGroup=null;
 const inst=element&&element.install;if(!inst)return;
 const m3=(inst.layout||{}).model3d||{version:1,primitives:[]};
 const ports=inst.ports||[],o=opts||{};
 cleanPreviewMode=Boolean(o.cleanPreview);
 const selPrim=pick&&(pick.t==='prim'||pick.t==='bend')?pick.i:-1;
 const selPort=pick&&pick.t==='port'?pick.i:-1;

 // model3d primitives
 if(window.TgaModel3dGeom){
  const grp=TgaModel3dGeom.buildThreeGroup(THREE,m3,ports,{selectedIndex:selPrim,pipeLen,transparent:Boolean(o.xray),lightState:o.lightState||null});
  grp.children.forEach(m=>{if(m.isMesh)pickMeshes.push(m)});
  modelGroup=grp;
  content.add(grp);
 }
 const sz=inst.size;
 const b=window.TgaModel3dGeom?TgaModel3dGeom.computeBounds(m3,ports,sz,pipeLen):{x0:-0.05,x1:0.05,y0:-0.05,y1:0.05,w0:-0.05,w1:0.05};
 lastBounds=b;
 if(!cleanPreviewMode){
  // subtle bounding box for install.size
  if(Array.isArray(sz)&&sz.length===3){
   const bg=new THREE.EdgesGeometry(new THREE.BoxGeometry(sz[0],sz[1],sz[2]));
   const bm=new THREE.LineSegments(bg,new THREE.LineBasicMaterial({color:'#90A4AE',transparent:true,opacity:0.45}));
   if(inst.shape==='box')bm.position.set(0,0,-sz[2]/2);
   content.add(bm);
  }
  // 3D ports (spheres + outward direction arrows)
  const span=Math.max(0.05,b.x1-b.x0,b.y1-b.y0,b.w1-b.w0);
  const pr=Math.max(0.0025,Math.min(0.012,span*0.032)),arrLen=Math.max(0.012,span*0.16);
  ports.forEach((q,i)=>{
   const px=q.pos[0]+(q.at_length?(pipeLen||0):0),py=q.pos[1],pw=q.pos[2];
   const col=selPort===i?'#1C69D4':'#C62828';
   const sp=new THREE.Mesh(new THREE.SphereGeometry(pr,12,10),new THREE.MeshStandardMaterial({color:col,roughness:0.35}));
   sp.position.set(px,py,pw);sp.userData={portIndex:i};
   content.add(sp);pickMeshes.push(sp);
   if(Array.isArray(q.dir)&&q.dir.length===3){
    const dir=new THREE.Vector3(q.dir[0],q.dir[1],q.dir[2]);
    if(dir.lengthSq()>1e-6)content.add(new THREE.ArrowHelper(dir.normalize(),new THREE.Vector3(px,py,pw),arrLen,col,arrLen*0.32,arrLen*0.2));
   }
  });
  // origin axes triad (X red, Y green, W blue)
  const axLen=Math.max(0.025,span*0.35);
  content.add(
   new THREE.ArrowHelper(new THREE.Vector3(1,0,0),new THREE.Vector3(0,0,0),axLen,'#E53935',axLen*0.2,axLen*0.12),
   new THREE.ArrowHelper(new THREE.Vector3(0,1,0),new THREE.Vector3(0,0,0),axLen,'#2E7D32',axLen*0.2,axLen*0.12),
   new THREE.ArrowHelper(new THREE.Vector3(0,0,1),new THREE.Vector3(0,0,0),axLen,'#1C69D4',axLen*0.2,axLen*0.12)
  );
  // subtle ground grid at bottom of bounds
  const gridSize=Math.max(0.2,Math.ceil(span*20)/10);
  const grid=new THREE.GridHelper(gridSize,10,'#CBD5E1','#E2E8F0');
  grid.position.set((b.x0+b.x1)/2,b.y0-0.001,(b.w0+b.w1)/2);
  content.add(grid);
 }
 applyPreviewLight(o.lightState||null);
 if(lastCompId!==element.id){lastCompId=element.id;fitCamera(b,'iso')}
 else renderNow();
}

renderer.domElement.addEventListener('pointerdown',ev=>{downPt=[ev.clientX,ev.clientY]});
renderer.domElement.addEventListener('pointerup',ev=>{
 if(!downPt||!onPickCb)return;
 if(Math.hypot(ev.clientX-downPt[0],ev.clientY-downPt[1])>4)return;
 const r=renderer.domElement.getBoundingClientRect();if(!r.width||!r.height)return;
 ptr.x=((ev.clientX-r.left)/r.width)*2-1;
 ptr.y=-((ev.clientY-r.top)/r.height)*2+1;
 ray.setFromCamera(ptr,camera);
 const hits=ray.intersectObjects(pickMeshes,false);
 if(!hits.length)return;
 const u=hits[0].object.userData||{};
 if(u.portIndex!=null)onPickCb({t:'port',i:u.portIndex});
 else if(u.primIndex!=null)onPickCb({t:'prim',i:u.primIndex});
});

window.TgaModel3dView={
 mount(container,onPick){
  onPickCb=onPick||null;
  if(mountedEl!==container){
   if(ro)ro.disconnect();
   mountedEl=container;
   if(container){
    container.textContent='';
    container.appendChild(renderer.domElement);
    ro=new ResizeObserver(()=>resize());
    ro.observe(container);
    resize();
   }
  }else resize();
 },
 update(element,pick,pipeLen,opts){
  pendingArgs=[element,pick,pipeLen,opts];
  if(rafId)return;
  rafId=requestAnimationFrame(()=>{rafId=0;if(pendingArgs)buildScene(...pendingArgs)});
 },
 setPreset(name){if(lastBounds)fitCamera(lastBounds,name==='reset'?'iso':name)},
 setLightState(lightState){applyPreviewLight(lightState)},
 resetComponent(){lastCompId=null},
 resize
};
if(window.KatTgaDraw3d&&window.KatTgaDraw3d.onViewReady)window.KatTgaDraw3d.onViewReady();
window.dispatchEvent(new CustomEvent('tga-view-ready'));
