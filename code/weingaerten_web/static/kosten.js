// Interactive cost pivot table for /kosten: filter (Rechnungen/Angebote), X-axis (Lieferanten/Kategorien), Y-axis (Jahr), totals & drilldown.
(function(){
 const dataEl=document.getElementById('kostendata');
 if(!dataEl)return;
 const D=JSON.parse(dataEl.textContent);
 const RECORDS=D.records||[];

 const btnInvoice=document.getElementById('kosten-flt-invoice');
 const btnQuote=document.getElementById('kosten-flt-quote');
 const btnSupplier=document.getElementById('kosten-x-supplier');
 const btnCategory=document.getElementById('kosten-x-category');
 const sortSel=document.getElementById('kosten-sort');
 const summaryEl=document.getElementById('kosten-summary');
 const tableEl=document.getElementById('kosten-pivot');
 const detailEl=document.getElementById('kosten-detail');

 let docFilter='invoice';
 let xAxis='supplier';
 let activeCell=null;

 const eurFmt=new Intl.NumberFormat('de-DE',{minimumFractionDigits:2,maximumFractionDigits:2});
 function fmtEur(v){return eurFmt.format(v)+' €'}
 function fmtDate(d){return d?d.split('-').reverse().join('.'):'–'}

 function filteredRecords(){
  return RECORDS.filter(r=>r.filter_group===docFilter);
 }

 function buildPivot(rows){
  const colTotals=new Map();
  const rowTotals=new Map();
  const cells=new Map();
  let grandTotal=0;

  rows.forEach(r=>{
   const y=r.year;
   const x=xAxis==='supplier'?r.supplier:r.category;
   const amt=Number(r.amount)||0;
   colTotals.set(x,(colTotals.get(x)||0)+amt);
   rowTotals.set(y,(rowTotals.get(y)||0)+amt);
   const key=y+'\u0000'+x;
   let bucket=cells.get(key);
   if(!bucket){bucket={sum:0,items:[]};cells.set(key,bucket)}
   bucket.sum+=amt;
   bucket.items.push(r);
   grandTotal+=amt;
  });

  const years=[...rowTotals.keys()].sort((a,b)=>{
   if(a==='Unbekannt')return 1;
   if(b==='Unbekannt')return -1;
   return a.localeCompare(b);
  });

  const cols=[...colTotals.keys()].sort((a,b)=>{
   if(sortSel.value==='name')return a.localeCompare(b,'de');
   const diff=(colTotals.get(b)||0)-(colTotals.get(a)||0);
   return Math.abs(diff)>0.005?diff:a.localeCompare(b,'de');
  });

  return {years,cols,colTotals,rowTotals,cells,grandTotal};
 }

 function renderDetail(title,items){
  detailEl.textContent='';
  if(!items||!items.length)return;
  const total=items.reduce((acc,r)=>acc+(Number(r.amount)||0),0);
  const closeBtn=h('button',{type:'button',class:'btn2 btn-sm',text:'Schließen',onclick:()=>{activeCell=null;detailEl.textContent='';clearSelected()}});
  const head=h('div',{class:'kosten-detail-head'},
   h('h3',{text:title+' ('+items.length+' Belege, '+fmtEur(total)+')'}),closeBtn);
  const tbody=h('tbody',{},items.map(r=>h('tr',{},
   h('td',{text:fmtDate(r.date)}),
   h('td',{},h('span',{class:'pill',text:r.doc_type_label})),
   h('td',{},h('a',{href:'/katalog/dokumente#'+r.ref,text:r.name})),
   h('td',{text:r.supplier}),
   h('td',{text:r.category}),
   h('td',{class:'n',text:fmtEur(r.amount)}))));
  const tbl=h('table',{},
   h('thead',{},h('tr',{},
    h('th',{text:'Datum'}),h('th',{text:'Typ'}),h('th',{text:'Beleg'}),
    h('th',{text:'Lieferant'}),h('th',{text:'Kategorie'}),h('th',{class:'n',text:'Brutto'}))),
   tbody);
  detailEl.append(head,tbl);
 }

 function clearSelected(){
  tableEl.querySelectorAll('.kosten-sel').forEach(td=>td.classList.remove('kosten-sel'));
 }

 function render(){
  btnInvoice.classList.toggle('on',docFilter==='invoice');
  btnQuote.classList.toggle('on',docFilter==='quote');
  btnSupplier.classList.toggle('on',xAxis==='supplier');
  btnCategory.classList.toggle('on',xAxis==='category');

  const rows=filteredRecords();
  const pivot=buildPivot(rows);
  activeCell=null;
  detailEl.textContent='';
  tableEl.textContent='';

  summaryEl.textContent=rows.length+' Belege · '+pivot.years.length+' Jahre · '+pivot.cols.length+' '+(xAxis==='supplier'?'Lieferanten':'Kategorien')+' · Gesamt: '+fmtEur(pivot.grandTotal);

  if(!rows.length){
   tableEl.appendChild(h('tbody',{},h('tr',{},h('td',{class:'note',text:'Keine Belege für die aktuelle Filterauswahl.'}))));
   return;
  }

  const xLabel=xAxis==='supplier'?'Jahr \\ Lieferant':'Jahr \\ Kategorie';
  const headRow=h('tr',{},
   h('th',{class:'kosten-sticky-l',text:xLabel}),
   ...pivot.cols.map(col=>h('th',{class:'n kosten-col',title:col},h('span',{class:'kosten-col-lbl',text:col}))),
   h('th',{class:'n kosten-sticky-r kosten-tot-col',text:'Gesamt'}));
  tableEl.appendChild(h('thead',{},headRow));

  const tbody=h('tbody',{});
  pivot.years.forEach(year=>{
   const tr=h('tr',{},h('th',{class:'kosten-sticky-l kosten-year',text:year}));
   pivot.cols.forEach(col=>{
    const bucket=pivot.cells.get(year+'\u0000'+col);
    if(!bucket){
     tr.appendChild(h('td',{class:'n kosten-zero',text:'–'}));
     return;
    }
    const td=h('td',{class:'n kosten-val',title:bucket.items.length+' Belege – klicken für Details',text:fmtEur(bucket.sum)});
    td.onclick=()=>{
     clearSelected();
     td.classList.add('kosten-sel');
     activeCell=year+':'+col;
     renderDetail(year+' · '+col,bucket.items);
    };
    tr.appendChild(td);
   });
   const rowItems=rows.filter(r=>r.year===year);
   const totTd=h('td',{class:'n kosten-sticky-r kosten-tot-col kosten-val',title:rowItems.length+' Belege in '+year,text:fmtEur(pivot.rowTotals.get(year)||0)});
   totTd.onclick=()=>{
    clearSelected();
    totTd.classList.add('kosten-sel');
    renderDetail('Jahr '+year+' (alle)',rowItems);
   };
   tr.appendChild(totTd);
   tbody.appendChild(tr);
  });

  const sumRow=h('tr',{class:'sum'},h('td',{class:'kosten-sticky-l',text:'Gesamt'}));
  pivot.cols.forEach(col=>{
   const colItems=rows.filter(r=>(xAxis==='supplier'?r.supplier:r.category)===col);
   const td=h('td',{class:'n kosten-val',title:colItems.length+' Belege für '+col,text:fmtEur(pivot.colTotals.get(col)||0)});
   td.onclick=()=>{
    clearSelected();
    td.classList.add('kosten-sel');
    renderDetail(col+' (alle Jahre)',colItems);
   };
   sumRow.appendChild(td);
  });
  const grandTd=h('td',{class:'n kosten-sticky-r kosten-tot-col kosten-val',title:rows.length+' Belege gesamt',text:fmtEur(pivot.grandTotal)});
  grandTd.onclick=()=>{
   clearSelected();
   grandTd.classList.add('kosten-sel');
   renderDetail('Alle gefilterten Belege',rows);
  };
  sumRow.appendChild(grandTd);
  tbody.appendChild(sumRow);
  tableEl.appendChild(tbody);
 }

 btnInvoice.onclick=()=>{docFilter='invoice';render()};
 btnQuote.onclick=()=>{docFilter='quote';render()};
 btnSupplier.onclick=()=>{xAxis='supplier';render()};
 btnCategory.onclick=()=>{xAxis='category';render()};
 sortSel.onchange=render;
 render();
})();
