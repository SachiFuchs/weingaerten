// /waende & /raeume workbench layout: resizable splitters with localStorage persistence.
const WaendeLayout=(()=>{
 const $=id=>document.getElementById(id);
 const clamp=(v,lo,hi)=>Math.max(lo,Math.min(v,Math.max(lo,hi)));
 // one pane size: el gets width/height from localStorage key (default d), limits from lim() = [min, max]
 function pane(bar,el,pre,key,prop,d,lim,value){
  if(!bar||!el)return ()=>{};
  const set=v=>{const [lo,hi]=lim();el.style[prop]=Math.round(clamp(v,lo,hi))+'px'};
  set(+localStorage.getItem(pre+key)||d);
  KatLayout.drag(bar,e=>set(value(e)),()=>localStorage.setItem(pre+key,String(parseInt(el.style[prop]))));
  return ()=>set(parseInt(el.style[prop]))}
 function init(prefix='weingaerten.waende.'){
  const grid=$('katgrid'),side=$('katside'),main=$('katmain'),right=$('wright'),bottom=$('wbottom');
  const pal=$('wpalbox'),sec=$('wsecbox'),vp=$('wview2d');
  const nav=document.querySelector('nav'),panes=[];
  if(nav&&!$('navsplit')){const bar=document.createElement('div');bar.id='navsplit';bar.title='Breite ändern';nav.after(bar);
   panes.push(pane(bar,nav,prefix,'nav','width',200,()=>[120,320],e=>e.clientX-nav.getBoundingClientRect().left))}
  panes.push(pane($('katsplit'),side,prefix,'side','width',260,()=>[180,grid.clientWidth*0.38],e=>e.clientX-grid.getBoundingClientRect().left));
  panes.push(pane($('wrsplit'),right,prefix,'right','width',330,()=>[240,grid.clientWidth*0.42],e=>grid.getBoundingClientRect().right-e.clientX));
  panes.push(pane($('wcsplit'),bottom,prefix,'bottom','height',230,()=>[120,main.clientHeight*0.7],e=>main.getBoundingClientRect().bottom-e.clientY));
  if(pal&&right)panes.push(pane($('prevsplit'),pal,prefix,'palette','height',250,()=>[110,right.clientHeight*0.65],e=>e.clientY-right.getBoundingClientRect().top));
  if(sec&&vp)panes.push(pane($('secsplit'),sec,prefix,'section','height',136,()=>[74,vp.clientHeight*0.55],e=>vp.getBoundingClientRect().bottom-e.clientY));
  window.addEventListener('resize',()=>panes.forEach(f=>f()))}
 return {init}})();
