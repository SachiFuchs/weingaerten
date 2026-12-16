// Materials catalog filters: searchable combobox dropdowns for category, supplier, and suitability with cross-filtering.
const KatMat=(()=>{
const NONE='__none__';
let state=null;

// Return unique supplier refs (company:...) from product.offers and linked documents.
function suppliersOf(ref,e){
 const out=new Set();
 (((e||{}).product||{}).offers||[]).forEach(o=>{if(o&&o.supplier)out.add(o.supplier)});
 ((D.usage||{})[ref]||[]).forEach(u=>{if(u.startsWith('document:')){const s=el(u).supplier;if(s)out.add(s)}});
 return [...out];
}

// Return normalized structured suitability tags from properties.suitable_for (array values only).
function suitabilityOf(e){
 const v=(((e||{}).properties||{}).suitable_for||{}).value;
 if(!Array.isArray(v))return [];
 const out=[];
 v.forEach(x=>{const s=typeof x==='string'?x.trim():'';if(s&&!out.includes(s))out.push(s)});
 return out;
}

// Match space-separated query words against haystack, supporting umlauts via slugify.
function matchText(haystack,needle){
 const words=String(needle||'').trim().toLowerCase().split(/\s+/).filter(Boolean);
 if(!words.length)return true;
 const low=String(haystack||'').toLowerCase(),slug=slugify(String(haystack||''));
 return words.every(w=>{if(low.includes(w))return true;const sw=slugify(w);return sw&&slug.includes(sw)});
}

// Build a searchable combobox filter widget with dropdown list, keyboard navigation and clear button.
function comboBox(cfg){
 const listId=cfg.id+'-list';
 const input=h('input',{id:cfg.id,type:'text',placeholder:cfg.placeholder,title:cfg.title,
  autocomplete:'off',role:'combobox','aria-autocomplete':'list','aria-expanded':'false','aria-controls':listId});
 const clearBtn=h('button',{type:'button',class:'katcombo-clear',text:'×',title:'Filter zurücksetzen',
  'aria-label':cfg.title+' zurücksetzen'});
 const dropBtn=h('button',{type:'button',class:'katcombo-btn',tabindex:'-1',text:'▾',title:'Vorschlagsliste öffnen',
  'aria-label':cfg.title+' anzeigen'});
 const pop=h('div',{id:listId,class:'katcombo-list',role:'listbox',tabindex:'-1'});
 const wrap=h('div',{class:'katcombo'},input,clearBtn,dropBtn,pop);
 // query===null means no active typing, so re-opening shows all options while keeping the current value
 let selectedValue='',selectedLabel='',query=null,open=false,activeIdx=-1,rendered=[],justFocused=false;

 // Sync active visual state on the combobox wrapper.
 function syncState(){
  wrap.classList.toggle('on',!!(selectedValue||input.value.trim()));
 }

 // Position the dropdown within the viewport so long company names do not clip on the right.
 function positionPop(){
  pop.style.left='0';pop.style.right='auto';
  if(wrap.getBoundingClientRect().left+pop.offsetWidth>window.innerWidth-8){
   pop.style.left='auto';pop.style.right='0';
  }
 }

 // Close the suggestion dropdown.
 function closeList(){
  if(!open)return;
  open=false;
  pop.classList.remove('open');
  input.setAttribute('aria-expanded','false');
 }

 // Commit a selected option (or empty option for "all") and notify the filter callback.
 function pick(opt){
  selectedValue=opt.value;
  selectedLabel=opt.value?opt.label:'';
  query=null;
  input.value=selectedLabel;
  syncState();
  closeList();
  cfg.onChange();
 }

 // Clear the filter back to "all".
 function clear(){
  const had=!!(selectedValue||(query&&query.trim())||input.value);
  selectedValue='';selectedLabel='';query=null;input.value='';
  syncState();
  closeList();
  if(had)cfg.onChange();
 }

 // Render matching suggestion items into the listbox.
 function renderList(){
  pop.textContent='';
  const data=cfg.getOptions(),q=query===null?'':query.trim();
  const items=q?data.items.filter(it=>matchText(it.search||it.label,q)):data.items.slice();
  rendered=[];
  if(!q)rendered.push({value:'',label:cfg.allLabel,count:data.total,isAll:true});
  items.forEach(it=>rendered.push(it));
  if(!rendered.length){
   activeIdx=-1;
   pop.appendChild(h('div',{class:'katcombo-empty',text:'Keine Treffer'}));
   return;
  }
  if(q){
   activeIdx=0;
  }else{
   const si=rendered.findIndex(it=>it.value===selectedValue);
   activeIdx=si>=0?si:0;
  }
  rendered.forEach((it,i)=>{
   const cls='katcombo-opt'+(it.isAll?' all':'')+(it.isNone?' none':'')+(it.value===selectedValue?' sel':'')+(i===activeIdx?' act':'');
   const opt=h('div',{class:cls,role:'option','aria-selected':it.value===selectedValue?'true':'false'},
    h('span',{class:'katcombo-lbl',text:it.label}),
    h('span',{class:'katcombo-cnt',text:String(it.count)}));
   opt.addEventListener('mousedown',ev=>ev.preventDefault());
   opt.addEventListener('click',()=>pick(it));
   pop.appendChild(opt);
  });
 }

 // Open the suggestion dropdown and ensure the active item is visible.
 function openList(){
  renderList();
  open=true;
  pop.classList.add('open');
  input.setAttribute('aria-expanded','true');
  positionPop();
  const act=pop.querySelector('.katcombo-opt.act');
  if(act)act.scrollIntoView({block:'nearest'});
 }

 // Move keyboard highlight cyclically through the rendered options.
 function moveActive(delta){
  if(!open)openList();
  if(!rendered.length)return;
  activeIdx=(activeIdx+delta+rendered.length)%rendered.length;
  const opts=pop.querySelectorAll('.katcombo-opt');
  opts.forEach((n,i)=>n.classList.toggle('act',i===activeIdx));
  if(opts[activeIdx])opts[activeIdx].scrollIntoView({block:'nearest'});
 }

 input.addEventListener('mousedown',()=>{
  if(document.activeElement!==input)justFocused=true;
 });
 input.addEventListener('focus',()=>{
  if(input.value)input.select();
  if(!open)openList();
 });
 input.addEventListener('mouseup',ev=>{
  if(justFocused){ev.preventDefault();justFocused=false}
 });
 input.addEventListener('click',()=>{
  if(!open)openList();
 });
 input.addEventListener('input',()=>{
  justFocused=false;
  query=input.value;
  selectedValue='';selectedLabel='';
  syncState();
  openList();
  cfg.onChange();
 });

 dropBtn.addEventListener('mousedown',ev=>{
  ev.preventDefault();
  if(open)closeList();
  else{input.focus();if(!open)openList()}
 });
 clearBtn.addEventListener('mousedown',ev=>{ev.preventDefault();ev.stopPropagation()});
 clearBtn.addEventListener('click',ev=>{ev.stopPropagation();clear()});

 wrap.addEventListener('keydown',ev=>{
  if(ev.key==='ArrowDown'){ev.preventDefault();moveActive(1)}
  else if(ev.key==='ArrowUp'){ev.preventDefault();moveActive(-1)}
  else if(ev.key==='Enter'){
   if(open){
    ev.preventDefault();
    if(rendered.length){
     const idx=activeIdx>=0?activeIdx:(query&&query.trim()?0:-1);
     if(idx>=0)pick(rendered[idx]);
     else closeList();
    }else closeList();
   }
  }else if(ev.key==='Escape'){
   ev.preventDefault();
   if(open)closeList();
   else if(input.value)clear();
  }
 });

 wrap.addEventListener('focusout',ev=>{
  if(ev.relatedTarget&&wrap.contains(ev.relatedTarget))return;
  if(query!==null){
   const q=query.trim();
   if(!q){
    query=null;input.value='';
   }else{
    const exact=cfg.getOptions().items.find(it=>it.label.toLowerCase()===q.toLowerCase());
    if(exact){
     selectedValue=exact.value;selectedLabel=exact.label;input.value=exact.label;query=null;
     syncState();closeList();cfg.onChange();return;
    }
   }
  }
  syncState();
  closeList();
 });

 return {wrap,input,value:()=>selectedValue,query:()=>query,clear};
}

// Check whether a material matches the current category filter (exact selection or typed search).
function catMatch(it){
 const v=state.cat.value();
 if(v)return v===NONE?!it.cat:it.cat===v;
 const q=(state.cat.query()||'').trim();
 return q?matchText(it.cat||'ohne Kategorie',q):true;
}

// Check whether a material matches the current supplier filter (exact selection or typed search).
function supMatch(it){
 const v=state.sup.value();
 if(v)return v===NONE?it.sups.length===0:it.sups.includes(v);
 const q=(state.sup.query()||'').trim();
 if(!q)return true;
 return it.sups.length?it.sups.some(r=>matchText((el(r).name||r)+' '+r,q)):matchText('ohne Lieferant',q);
}

// Check whether a material matches the current Bestand (existing) filter.
function existingMatch(it){
 const v=state.existing.value;
 if(v==='yes')return !!it.existing;
 if(v==='no')return !it.existing;
 return true;
}

// Check whether a material matches the current Tragend (load_bearing) filter.
function loadBearingMatch(it){
 const v=state.loadBearing.value;
 if(v==='yes')return !!it.loadBearing;
 if(v==='no')return !it.loadBearing;
 return true;
}

// Check whether a material matches the current TGA filter.
function tgaMatch(it){
 const v=state.tga.value;
 if(v==='yes')return !!it.hasTga;
 if(v==='no')return !it.hasTga;
 return true;
}

// Check whether a material matches the current suitability filter (exact selection or typed search).
function suitMatch(it){
 const v=state.suit.value();
 if(v)return v===NONE?it.suits.length===0:it.suits.includes(v);
 const q=(state.suit.query()||'').trim();
 if(!q)return true;
 return it.suits.length?it.suits.some(s=>matchText(s,q)):matchText('ohne Eignung',q);
}

// Build sorted category suggestion options with counts across materials matching supplier, Bestand, and suitability filters.
function catOptions(){
 const counts=new Map();let total=0,none=0;
 Object.values(state.info).forEach(it=>{
  if(!supMatch(it)||!existingMatch(it)||!loadBearingMatch(it)||!tgaMatch(it)||!suitMatch(it))return;
  total++;
  if(!it.cat)none++;
  else counts.set(it.cat,(counts.get(it.cat)||0)+1);
 });
 const cur=state.cat.value();
 if(cur&&cur!==NONE&&!counts.has(cur))counts.set(cur,0);
 const items=[...counts.entries()].sort((a,b)=>a[0].localeCompare(b[0],'de'))
  .map(([v,c])=>({value:v,label:v,count:c,search:v}));
 if(none||cur===NONE)items.push({value:NONE,label:'ohne Kategorie',count:none,isNone:true,search:'ohne Kategorie'});
 return {total,items};
}

// Build sorted supplier suggestion options with counts across materials matching category, Bestand, and suitability filters.
function supOptions(){
 const counts=new Map();let total=0,none=0;
 Object.values(state.info).forEach(it=>{
  if(!catMatch(it)||!existingMatch(it)||!loadBearingMatch(it)||!tgaMatch(it)||!suitMatch(it))return;
  total++;
  if(!it.sups.length)none++;
  else it.sups.forEach(s=>counts.set(s,(counts.get(s)||0)+1));
 });
 const cur=state.sup.value();
 if(cur&&cur!==NONE&&!counts.has(cur))counts.set(cur,0);
 const items=[...counts.entries()].map(([r,c])=>{
  const name=el(r).name||r;
  return {value:r,label:name,count:c,search:name+' '+r};
 }).sort((a,b)=>a.label.localeCompare(b.label,'de'));
 if(none||cur===NONE)items.push({value:NONE,label:'ohne Lieferant',count:none,isNone:true,search:'ohne Lieferant'});
 return {total,items};
}

// Build sorted suitability suggestion options with counts across materials matching category, supplier, and Bestand filters.
function suitOptions(){
 const counts=new Map();let total=0,none=0;
 Object.values(state.info).forEach(it=>{
  if(!catMatch(it)||!supMatch(it)||!existingMatch(it)||!loadBearingMatch(it)||!tgaMatch(it))return;
  total++;
  if(!it.suits.length)none++;
  else it.suits.forEach(s=>counts.set(s,(counts.get(s)||0)+1));
 });
 const cur=state.suit.value();
 if(cur&&cur!==NONE&&!counts.has(cur))counts.set(cur,0);
 const order=(EN.material_suitability||[]);
 const rank=s=>{const i=order.indexOf(s);return i>=0?i:order.length};
 const items=[...counts.entries()].sort((a,b)=>rank(a[0])-rank(b[0])||a[0].localeCompare(b[0],'de'))
  .map(([v,c])=>({value:v,label:v,count:c,search:v}));
 if(none||cur===NONE)items.push({value:NONE,label:'ohne Eignung',count:none,isNone:true,search:'ohne Eignung'});
 return {total,items};
}

// Create and append the category, supplier, suitability, and Bestand filters into the catalog toolbar.
function filters(tool,apply){
 const info={};
 Object.keys(D.elements).forEach(r=>{
  if(!r.startsWith('material:'))return;
  const e=el(r);
  const hasTga=((D.usage||{})[r]||[]).some(u=>u.startsWith('tga-component:'));
  info[r]={cat:e.category||'',sups:suppliersOf(r,e),existing:!!e.existing,loadBearing:!!e.load_bearing,hasTga,suits:suitabilityOf(e)};
 });
 state={info,cat:null,sup:null,suit:null,existing:null,loadBearing:null,tga:null};
 state.cat=comboBox({id:'matfilter-category',placeholder:'Alle Kategorien',title:'Kategorie filtern',
  allLabel:'Alle Kategorien',getOptions:catOptions,onChange:apply});
 state.sup=comboBox({id:'matfilter-supplier',placeholder:'Alle Lieferanten',title:'Lieferant filtern',
  allLabel:'Alle Lieferanten',getOptions:supOptions,onChange:apply});
 state.suit=comboBox({id:'matfilter-suitability',placeholder:'Alle Eignungen',title:'Eignung filtern',
  allLabel:'Alle Eignungen',getOptions:suitOptions,onChange:apply});
 const exSel=sel([['','Bestand: Alle'],['yes','Nur Bestand'],['no','Kein Bestand']],'');
 exSel.id='matfilter-existing';
 exSel.title='Bestand filtern';
 exSel.onchange=apply;
 state.existing=exSel;
 const lbSel=sel([['','Tragend: Alle'],['yes','Nur Tragend'],['no','Nicht tragend']],'');
 lbSel.id='matfilter-loadbearing';
 lbSel.title='Tragfähigkeit filtern';
 lbSel.onchange=apply;
 state.loadBearing=lbSel;
 const tgaSel=sel([['','TGA: Alle'],['yes','Nur TGA'],['no','Ohne TGA']],'');
 tgaSel.id='matfilter-tga';
 tgaSel.title='TGA-Verknüpfung filtern';
 tgaSel.onchange=apply;
 state.tga=tgaSel;
 tool.appendChild(h('div',{id:'matfilter',class:'katfilters'},state.cat.wrap,state.sup.wrap,state.suit.wrap,exSel,lbSel,tgaSel));
}

// Return true if the given list row passes the active material category, supplier, suitability, Bestand, Tragend, and TGA filters.
function pass(row){
 if(!state)return true;
 const it=state.info[row.dataset.ref];
 return !it||(catMatch(it)&&supMatch(it)&&existingMatch(it)&&loadBearingMatch(it)&&tgaMatch(it)&&suitMatch(it));
}

return {filters,pass,suppliersOf,suitabilityOf}})();
