// Unified companies & address book (/katalog/firmen): list, search, filters, contacts, documents, usage and editor.
(function(){
 const dataEl=document.getElementById('adrdata');
 if(!dataEl)return;
 const D=JSON.parse(dataEl.textContent);
 const RECORDS=D.records||[];
 const BY_REF=Object.fromEntries(RECORDS.map(r=>[r.ref,r]));
 const ROLE_OPTS=D.role_options||[['supplier','Lieferant'],['manufacturer','Hersteller']];
 const ROLE_DE=Object.fromEntries(ROLE_OPTS);
 const SELK='weingaerten.katalog.sel.firmen';

 const list=document.getElementById('katlist');
 const root=document.getElementById('katdetail');
 const headName=document.getElementById('katname');
 const btnBox=document.getElementById('katbtns');
 const searchIn=document.getElementById('adrsearch');
 const countEl=document.getElementById('adrcount');
 const filtersBox=document.getElementById('adrfilters');
 const newBtn=document.getElementById('adrnew');

 let curRef=null,editing=null;

 const eur=(v,c)=>typeof v==='number'?v.toFixed(2).replace('.',',').replace(/\B(?=(\d{3})+(?!\d))/g,'.')+' '+((c||'EUR')==='EUR'?'€':c):'–';
 const fmtDate=d=>d?d.split('-').reverse().join('.'):'–';
 const normUrl=u=>{const s=String(u||'').trim();if(!s)return '';return /^https?:\/\//i.test(s)?s:'https://'+s};

 function matchName(rec,q){
  const words=String(q||'').trim().toLowerCase().split(/\s+/).filter(Boolean);
  if(!words.length)return true;
  const cText=(rec.contacts||[]).map(c=>[c.name,c.role,c.email].join(' ')).join(' ');
  const raw=[rec.name,rec.contact,cText,rec.id].join(' ');
  const low=raw.toLowerCase(),sl=slugify(raw);
  return words.every(w=>{if(low.includes(w))return true;const sw=slugify(w);return sw&&sl.includes(sw)});
 }

 function kv(rows){
  const dl=h('dl',{style:'display:grid;grid-template-columns:max-content 1fr;gap:4px 16px'});
  rows.filter(Boolean).forEach(([k,v])=>dl.append(h('dt',{text:k,style:'color:#666'}),h('dd',{style:'margin:0'},v instanceof Node?v:String(v==null||v===''?'–':v))));
  return dl;
 }

 function table(head,rows){
  const t=h('table',{});
  t.appendChild(h('tr',{},head.map(x=>h('th',{text:x}))));
  rows.forEach(r=>t.appendChild(h('tr',{},r.map(x=>h('td',{},x instanceof Node?x:String(x==null||x===''?'–':x))))));
  return t;
 }

 function rolePill(r){
  return h('span',{class:'pill adr-role adr-role-'+r,text:ROLE_DE[r]||r});
 }

 function multilineNode(text){
  const parts=String(text||'').split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
  if(!parts.length)return '–';
  const span=h('span',{});
  parts.forEach((p,i)=>{if(i)span.appendChild(h('br',{}));span.append(p)});
  return span;
 }

 function phoneNode(phone){
  const parts=String(phone||'').split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
  if(!parts.length)return '–';
  const span=h('span',{});
  parts.forEach((p,i)=>{
   if(i)span.appendChild(h('br',{}));
   const digits=p.replace(/^[^+\d(]+/,'').replace(/[^\d+]/g,'');
   if(digits.length>=6&&!p.includes('Mobil:')&&!p.includes('Tel:')){
    span.appendChild(h('a',{href:'tel:'+digits,text:p}));
   }else span.append(p);
  });
  return span;
 }

 function emailNode(email){
  const s=String(email||'').trim();
  if(!s)return '–';
  return s.includes('@')?h('a',{href:'mailto:'+s,text:s}):s;
 }

 function webNode(web){
  const u=normUrl(web);
  if(!u)return '–';
  return h('a',{href:u,target:'_blank',rel:'noopener',text:web});
 }

 function done(msg,ref){
  sessionStorage.setItem('weingaerten.toast',msg);
  if(ref){localStorage.setItem(SELK,ref);history.replaceState(null,'','#'+encodeURIComponent(ref))}
  else{localStorage.removeItem(SELK);history.replaceState(null,'',location.pathname+location.search)}
  location.reload();
 }

 function errBox(card){
  let b=card.querySelector('.kerr');
  if(!b){b=h('div',{class:'kerr bad',style:'margin:.5rem 0'});card.querySelector('.kbody').prepend(b)}
  b.textContent='';
  return b;
 }

 function showErrors(card,j){
  const b=errBox(card);
  b.appendChild(h('b',{text:'Nicht gespeichert'}));
  const ul=h('ul',{});
  (j.errors||[j.error]).forEach(t=>ul.appendChild(h('li',{text:t})));
  b.appendChild(ul);
 }

 function mayLeave(){return !(editing&&editing.dirty)||confirm('Änderungen verwerfen?')}
 function mark(){list.querySelectorAll('.katrow').forEach(r=>r.classList.toggle('on',r.dataset.ref===curRef))}

 function empty(){
  root.textContent='';headName.textContent='';btnBox.style.display='none';KatLayout.photos(null);
  root.appendChild(h('p',{class:'note',text:'Firma links auswählen'}));
 }

 function card(ref,rec,isNew){
  root.textContent='';
  const c=h('div',{class:'kdet','data-ref':ref});
  c.appendChild(h('div',{class:'kbody'}));
  root.appendChild(c);
  headName.textContent=isNew?'Neue Firma':rec.name;
  KatLayout.photos(isNew?null:rec);
  if(isNew)edit(c,rec,true);else view(c,rec);
  return c;
 }

 function select(ref,force){
  if(!force&&!mayLeave())return false;
  editing=null;
  if(!ref||!BY_REF[ref]){curRef=null;mark();empty();return true}
  curRef=ref;
  localStorage.setItem(SELK,ref);
  history.replaceState(null,'','#'+encodeURIComponent(ref));
  mark();
  card(ref,BY_REF[ref],false);
  const row=list.querySelector('.katrow.on');
  if(row)row.scrollIntoView({block:'nearest'});
  return true;
 }

 function view(c,rec){
  const body=c.querySelector('.kbody');
  body.textContent='';
  const roleBox=h('span',{class:'mat-tags'},...(rec.roles||[]).map(rolePill));
  body.append(kv([
   ['Name',rec.name],
   ['Funktionen',rec.roles&&rec.roles.length?roleBox:'–'],
   (!rec.contacts||!rec.contacts.length)&&rec.contact?['Ansprechpartner',rec.contact]:null,
   ['Tätigkeit / Beschreibung',rec.description||'–'],
   ['Adresse',multilineNode(rec.address)],
   ['Telefon',phoneNode(rec.phone)],
   ['E-Mail',emailNode(rec.email)],
   ['Internet',webNode(rec.web)],
   ['Referenz',rec.ref],
   ['Datei',rec.file||'–'],
  ]));

  const contacts=rec.contacts||[];
  if(contacts.length){
   body.appendChild(h('h4',{text:'Ansprechpartner ('+contacts.length+')'}));
   body.appendChild(table(
    ['Name','Funktion','Telefon','E-Mail','Notiz'],
    contacts.map(ct=>[ct.name,ct.role||'–',phoneNode(ct.phone),emailNode(ct.email),ct.notes||'–'])
   ));
  }

  const docs=rec.documents||[];
  body.appendChild(h('h4',{text:'Dokumente ('+docs.length+')'}));
  if(docs.length){
   body.appendChild(table(
    ['Datum','Typ','Beleg','Nummer','Brutto','PDF'],
    docs.map(d=>[
     fmtDate(d.date),
     h('span',{class:'pill',text:d.doc_type_label||d.doc_type}),
     h('a',{href:'/katalog/dokumente#'+encodeURIComponent(d.ref),text:d.name}),
     d.number||'–',
     eur(d.total_gross,d.currency),
     d.pdf?h('a',{href:'/'+encodeURI(d.pdf),target:'_blank',rel:'noopener',text:'PDF'}):'–',
    ])
   ));
  }else{
   body.appendChild(h('p',{class:'note',text:'Keine Dokumente mit dieser Firma verknüpft.'}));
  }

  const used=[...new Set((D.usage||{})[rec.ref]||[])];
  const nonDocUsed=used.filter(u=>!u.startsWith('document:'));
  if(nonDocUsed.length){
   const ulinks=D.usage_links||{};
   body.appendChild(h('h4',{text:'Verwendung im Katalog ('+nonDocUsed.length+')'}));
   const ul=h('ul',{style:'margin:.3rem 0;padding-left:1.2rem'});
   nonDocUsed.forEach(u=>{
    const info=ulinks[u];
    ul.appendChild(h('li',{},info?h('a',{href:info.url,text:info.label}):u));
   });
   body.appendChild(ul);
  }
  const del=h('button',{class:'btn2',text:'Löschen',onclick:()=>{
   if(!confirm('„'+rec.name+'“ ('+rec.ref+') löschen? Die Datei wird entfernt.'))return;
   post('/api/element/delete',{ref:rec.ref}).then(({ok,j})=>{
    if(ok)done('Gelöscht: '+rec.name);
    else errBox(c).textContent=j.error||'Löschen fehlgeschlagen';
   });
  }});
  if(used.length){del.disabled=true;del.title='Wird verwendet ('+used.length+' Verweise) – erst die Verwendung entfernen'}
  btnBox.textContent='';
  btnBox.style.display='';
  btnBox.append(
   h('button',{class:'btn',id:'adredit',text:'Bearbeiten',onclick:()=>edit(c,rec,false)}),
   del
  );
 }

 function edit(c,rec,isNew){
  editing={card:c,dirty:false,isNew};
  btnBox.style.display='none';
  const body=c.querySelector('.kbody');
  body.textContent='';
  const form=h('div',{class:'kform'});
  body.appendChild(form);
  form.addEventListener('input',()=>{if(editing)editing.dirty=true});

  const nameI=inp(rec.name||'');
  const idI=inp(rec.id||'',{pattern:'[a-z0-9]+(-[a-z0-9]+)*'});
  let idTouched=!isNew||!!rec.id;
  if(isNew){
   idI.oninput=()=>idTouched=true;
   nameI.addEventListener('input',()=>{if(!idTouched)idI.value=slugify(nameI.value)});
   form.appendChild(field('id',idI,'nur a–z, 0–9 und -'));
  }
  form.appendChild(field('Name',nameI));

  const roles=new Set(rec.roles||['supplier']);
  const rbox=h('div',{class:'mat-opt-list'});
  const rm=h('small',{style:'color:#C62828'});
  ROLE_OPTS.forEach(([k,lbl])=>{
   const cb=h('input',{type:'checkbox'});
   cb.checked=roles.has(k);
   const chip=h('label',{class:'mat-opt-chip'+(cb.checked?' on':'')},cb,lbl);
   cb.onchange=()=>{
    if(cb.checked)roles.add(k);else roles.delete(k);
    chip.classList.toggle('on',cb.checked);
    if(editing)editing.dirty=true;
   };
   rbox.appendChild(chip);
  });
  const roleHint=(rec.doc_count>0)?'Mehrfachauswahl möglich – „Lieferant“ wird für verknüpfte Dokumente benötigt':'Mehrfachauswahl möglich';
  const contactI=inp(rec.contact||'');
  const descI=inp(rec.description||'');
  const adrI=h('textarea',{rows:3,style:'width:100%;max-width:460px;font:inherit;padding:4px 6px;border:1px solid #bbb'});
  adrI.value=rec.address||'';
  const phoneI=inp(rec.phone||'');
  const emailI=inp(rec.email||'',{type:'email'});
  const webI=inp(rec.web||'');

  form.append(
   field('Funktionen',rbox,roleHint),rm,
   field('Ansprechpartner (Kurzfeld)',contactI,'Optionales Einzel-Feld; für mehrere Kontakte Liste unten nutzen'),
   field('Tätigkeit / Beschreibung',descI),
   field('Adresse',adrI,'Straße, PLZ Ort (mehrzeilig möglich)'),
   field('Telefon',phoneI),
   field('E-Mail',emailI),
   field('Internet / Web',webI)
  );

  // Dynamic list of structured contacts
  const contactsBox=h('div',{style:'display:flex;flex-direction:column;gap:6px'});
  const contactErr=h('small',{style:'color:#C62828'});
  const contactRows=[];
  function addContactRow(ct){
   const item=ct||{};
   const rName=inp(item.name||'',{placeholder:'Name *'});
   const rRole=inp(item.role||'',{placeholder:'Funktion'});
   const rPhone=inp(item.phone||'',{placeholder:'Telefon'});
   const rEmail=inp(item.email||'',{type:'email',placeholder:'E-Mail'});
   const rNotes=inp(item.notes||'',{placeholder:'Notiz'});
   const rowEl=h('div',{style:'display:grid;grid-template-columns:1.2fr 1fr 1fr 1.2fr 1fr auto;gap:4px;align-items:center'});
   const entry={rowEl,rName,rRole,rPhone,rEmail,rNotes};
   const rmBtn=h('button',{type:'button',class:'btn2',text:'×',title:'Kontakt entfernen',onclick:()=>{
    const idx=contactRows.indexOf(entry);
    if(idx>=0)contactRows.splice(idx,1);
    rowEl.remove();
    if(editing)editing.dirty=true;
   }});
   rowEl.append(rName,rRole,rPhone,rEmail,rNotes,rmBtn);
   contactRows.push(entry);
   contactsBox.appendChild(rowEl);
  }
  (rec.contacts||[]).forEach(addContactRow);
  const addCtBtn=h('button',{type:'button',class:'btn2',text:'+ Kontakt',style:'margin-top:4px;align-self:flex-start',onclick:()=>{
   addContactRow({});
   if(editing)editing.dirty=true;
  }});
  form.append(field('Ansprechpartner (Liste)',h('div',{},contactsBox,addCtBtn,contactErr),'Mehrere Ansprechpartner mit eigener Funktion, Telefon & E-Mail'));

  const req=i=>msg(i,i.value.trim()?'':'Pflichtfeld');
  const save=h('button',{class:'btn',text:'Speichern',onclick:()=>{
   let ok=req(nameI);
   rm.textContent='';
   contactErr.textContent='';
   if(!roles.size){rm.textContent='Mindestens eine Funktion auswählen';ok=0}
   else if(rec.doc_count>0&&!roles.has('supplier')){
    rm.textContent='Funktion „Lieferant“ muss aktiv bleiben, solange Dokumente verknüpft sind';ok=0;
   }
   const id=isNew?idI.value.trim():rec.id;
   if(isNew&&!msg(idI,/^[a-z0-9]+(-[a-z0-9]+)*$/.test(id)?'':'nur a–z, 0–9 und -'))ok=0;

   const cleanedContacts=[];
   for(const entry of contactRows){
    const ctName=entry.rName.value.trim();
    const ctRole=entry.rRole.value.trim();
    const ctPhone=entry.rPhone.value.trim();
    const ctEmail=entry.rEmail.value.trim();
    const ctNotes=entry.rNotes.value.trim();
    if(!ctName&&!ctRole&&!ctPhone&&!ctEmail&&!ctNotes)continue;
    if(!ctName){contactErr.textContent='Jeder ausgefüllte Kontakt benötigt einen Namen';ok=0;break}
    const obj={name:ctName};
    if(ctRole)obj.role=ctRole;
    if(ctPhone)obj.phone=ctPhone;
    if(ctEmail)obj.email=ctEmail;
    if(ctNotes)obj.notes=ctNotes;
    cleanedContacts.push(obj);
   }
   if(!ok)return;

   const out={
    id,
    name:nameI.value.trim(),
    roles:ROLE_OPTS.map(x=>x[0]).filter(k=>roles.has(k)),
   };
   if(rec.photos&&rec.photos.length)out.photos=rec.photos.slice();
   [['contact',contactI],['description',descI],['address',adrI],['phone',phoneI],['email',emailI],['web',webI]]
    .forEach(([k,elIn])=>{const v=elIn.value.trim();if(v)out[k]=v});
   if(cleanedContacts.length)out.contacts=cleanedContacts;

   const ref='company:'+id;
   post('/api/element/save',{ref,element:out,create:isNew}).then(({ok:saved,j})=>{
    if(saved){editing=null;done('Gespeichert: '+out.name,ref)}
    else showErrors(c,j);
   });
  }});

  const cancel=h('button',{class:'btn2',text:'Abbrechen',onclick:()=>{
   if(!mayLeave())return;
   editing=null;
   if(isNew)select(curRef,true);else view(c,rec);
  }});
  form.appendChild(h('div',{style:'display:flex;gap:.5rem;margin-top:1rem'},save,cancel));
  nameI.focus();
 }

 // Filter dropdowns: Funktion + Beleg-/Adress-Status
 const roleCounts=new Map();
 RECORDS.forEach(r=>(r.roles||[]).forEach(k=>roleCounts.set(k,(roleCounts.get(k)||0)+1)));
 const roleSel=h('select',{id:'adrfilter-role',title:'Nach Funktion filtern'});
 roleSel.appendChild(h('option',{value:'',text:'Alle Funktionen ('+RECORDS.length+')'}));
 ROLE_OPTS.forEach(([k,lbl])=>{
  const cnt=roleCounts.get(k)||0;
  roleSel.appendChild(h('option',{value:k,text:lbl+' ('+cnt+')'}));
 });

 const scopeSel=h('select',{id:'adrfilter-scope',title:'Nach Kontakt, Dokumenten oder Adresse filtern'});
 [['','Alle Einträge'],['with_contact','Mit Kontakt/Adresse'],['with_docs','Mit Dokumenten'],['no_docs','Ohne Dokumente'],['with_addr','Mit Adresse'],['no_addr','Ohne Adresse']]
  .forEach(([v,t])=>scopeSel.appendChild(h('option',{value:v,text:t})));
 filtersBox.append(roleSel,scopeSel);

 function buildRow(rec){
  const row=h('div',{class:'katrow','data-ref':rec.ref});
  const docTxt=rec.doc_count===1?'1 Dok.':rec.doc_count+' Dok.';
  const ctFirst=(rec.contacts&&rec.contacts.length)?rec.contacts[0].name:rec.contact;
  const loc=rec.address?rec.address.split(/\r?\n/).slice(-1)[0]:ctFirst;
  row.append(
   h('b',{text:rec.name}),
   ...(rec.roles||[]).map(rolePill),
   loc?h('span',{class:'note',text:loc}):'',
   h('span',{class:'note',style:'margin-left:auto;flex:none',text:docTxt})
  );
  row.onclick=()=>select(rec.ref);
  return row;
 }

 function renderList(){
  list.textContent='';
  if(!RECORDS.length){
   list.appendChild(h('p',{class:'note',text:'Noch keine Firmen vorhanden.'}));
  }else{
   RECORDS.forEach(rec=>list.appendChild(buildRow(rec)));
  }
  applyFilter();
 }

 function applyFilter(){
  const q=searchIn.value.trim();
  const role=roleSel.value;
  const scope=scopeSel.value;
  const rows=[...list.querySelectorAll('.katrow')];
  let shown=0;
  rows.forEach(row=>{
   const rec=BY_REF[row.dataset.ref];
   let ok=matchName(rec,q);
   if(ok&&role)ok=(rec.roles||[]).includes(role);
   if(ok&&scope==='with_contact')ok=!!rec.has_contact;
   else if(ok&&scope==='with_docs')ok=rec.doc_count>0;
   else if(ok&&scope==='no_docs')ok=rec.doc_count===0;
   else if(ok&&scope==='with_addr')ok=rec.has_address;
   else if(ok&&scope==='no_addr')ok=!rec.has_address;
   row.style.display=ok?'':'none';
   if(ok)shown++;
  });
  countEl.textContent=(shown<rows.length?shown+' von ':'')+rows.length+' Firmen';
 }

 newBtn.onclick=()=>{
  if(!mayLeave())return;
  editing=null;
  const keep=curRef;curRef=null;mark();curRef=keep;
  card('company:neu-'+Date.now(),{id:'',name:'',roles:['craftsman'],contacts:[],documents:[],doc_count:0},true);
 };

 searchIn.oninput=applyFilter;
 roleSel.onchange=applyFilter;
 scopeSel.onchange=applyFilter;

 list.addEventListener('keydown',ev=>{
  if(ev.key!=='ArrowDown'&&ev.key!=='ArrowUp')return;
  ev.preventDefault();
  const rows=[...list.querySelectorAll('.katrow')].filter(r=>r.style.display!=='none');
  if(!rows.length)return;
  const i=rows.findIndex(r=>r.dataset.ref===curRef);
  const j=i<0?0:Math.max(0,Math.min(rows.length-1,i+(ev.key==='ArrowDown'?1:-1)));
  select(rows[j].dataset.ref);
 });

 KatLayout.init('firmen');
 renderList();
 const tm=sessionStorage.getItem('weingaerten.toast');
 if(tm){sessionStorage.removeItem('weingaerten.toast');toast(tm)}
 {
  const hr=location.hash?decodeURIComponent(location.hash.slice(1)):'';
  select(BY_REF[hr]?hr:localStorage.getItem(SELK),true);
 }
 window.addEventListener('hashchange',()=>{
  const hr=decodeURIComponent(location.hash.slice(1));
  if(BY_REF[hr]&&hr!==curRef)select(hr);
 });
 window.addEventListener('beforeunload',ev=>{if(editing&&editing.dirty){ev.preventDefault();ev.returnValue=''}});
})();
