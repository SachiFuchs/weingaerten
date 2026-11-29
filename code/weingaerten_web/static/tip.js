// Floating tooltip of all pages: showTip(event, lines, colour), hideTip(event) and optional clickable tipLink(label, url, onClick).
const TipLive=(()=>{let frozen=false,timer=0,el=null;
 const T=()=>{if(!el){el=document.getElementById('tip');if(el)el.addEventListener('pointerleave',()=>{if(frozen)idle()})}return el};
 const inTip=n=>!!(n&&T()&&T().contains(n));
 function unfreeze(){clearTimeout(timer);frozen=false;const t=T();if(t)t.classList.remove('live')}
 function idle(){unfreeze();const t=T();if(t)t.style.display='none'}
 function held(e){if(!frozen)return false;if(e&&inTip(e.target))return true;if(!e||e.clientX==null)return false;
  const r=T().getBoundingClientRect(),dx=Math.max(r.left-e.clientX,0,e.clientX-r.right),dy=Math.max(r.top-e.clientY,0,e.clientY-r.bottom);
  if(Math.hypot(dx,dy)<=40)return true;unfreeze();return false}
 function link(label,url,onClick){const t=T();if(!t)return;let d=t.querySelector('.tiplinks');
  if(!d){d=document.createElement('div');d.className='tiplinks';t.appendChild(d)}
  const a=document.createElement('a');a.textContent=label;a.href=url;
  a.addEventListener('click',ev=>{idle();if(onClick)onClick(ev)});d.appendChild(a);
  clearTimeout(timer);timer=setTimeout(()=>{if(t.style.display==='block'){frozen=true;t.classList.add('live')}},300)}
 addEventListener('keydown',e=>{if(frozen&&e.key==='Escape')idle()});
 document.addEventListener('pointermove',e=>{if(frozen&&!inTip(e.target)&&!held(e))idle()});
 document.addEventListener('pointerdown',e=>{if(frozen&&!inTip(e.target))idle()});
 return {unfreeze,idle,held,inTip,link}})();
function showTip(e,lines,color){if(TipLive.held(e))return false;TipLive.unfreeze();const tip=document.getElementById('tip');tip.textContent='';
 lines.forEach((l,i)=>{const el=document.createElement(i==0?'b':'div');el.textContent=l;tip.appendChild(el)});
 if(color){const s=document.createElement('span');s.className='sw';s.style.background=color;tip.appendChild(s)}
 tip.style.display='block';tip.style.left=(e.clientX+14)+'px';tip.style.top=(e.clientY+14)+'px';return true}
function hideTip(e){if(e&&(TipLive.inTip(e.relatedTarget)||TipLive.held(e)))return;TipLive.idle()}
function tipLink(label,url,onClick){TipLive.link(label,url,onClick)}
