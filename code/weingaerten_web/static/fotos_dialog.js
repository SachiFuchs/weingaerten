// /fotos: Assignment and metadata modal dialog (single photo + bulk multi-select mode).
const FotoDialog = (function () {
  const dlg = document.getElementById('foto-dlg');

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function makeChipPicker(container, label, items, initialValues, bulk) {
    const selected = new Set(initialValues || []);
    const byRef = new Map(items.map(i => [i.ref, i]));
    const sec = document.createElement('div');
    sec.className = 'fdlg-sec';

    const head = document.createElement('div');
    head.className = 'fdlg-sec-head';
    const titleEl = document.createElement('strong');
    titleEl.textContent = label;
    head.appendChild(titleEl);

    let modeSel = null;
    if (bulk) {
      modeSel = document.createElement('select');
      modeSel.className = 'fdlg-mode';
      [['keep', 'Unverändert'], ['add', 'Hinzufügen'], ['replace', 'Ersetzen']].forEach(([v, t]) => {
        const o = document.createElement('option'); o.value = v; o.textContent = t; modeSel.appendChild(o);
      });
      head.appendChild(modeSel);
    }
    sec.appendChild(head);

    const chips = document.createElement('div');
    chips.className = 'fdlg-chips';
    sec.appendChild(chips);

    const search = document.createElement('input');
    search.type = 'search';
    search.className = 'fdlg-search';
    search.placeholder = label + ' suchen & auswählen…';
    sec.appendChild(search);

    const list = document.createElement('div');
    list.className = 'fdlg-picklist';
    sec.appendChild(list);

    function autoEnableBulk() {
      if (modeSel && modeSel.value === 'keep') modeSel.value = 'add';
    }

    function renderChips() {
      chips.innerHTML = '';
      if (!selected.size) {
        const em = document.createElement('span');
        em.className = 'fdlg-empty';
        em.textContent = 'Keine Auswahl';
        chips.appendChild(em);
        return;
      }
      selected.forEach(ref => {
        const item = byRef.get(ref);
        const chip = document.createElement('span');
        chip.className = 'fdlg-chip';
        chip.textContent = item ? item.name : ref;
        const x = document.createElement('button');
        x.type = 'button';
        x.textContent = '×';
        x.onclick = () => { selected.delete(ref); autoEnableBulk(); renderChips(); renderList(); };
        chip.appendChild(x);
        chips.appendChild(chip);
      });
    }

    function renderList() {
      const q = (search.value || '').trim().toLowerCase();
      list.innerHTML = '';
      const matches = items.filter(it => !q || it.name.toLowerCase().includes(q)
        || it.ref.toLowerCase().includes(q) || (it.category || '').toLowerCase().includes(q));
      matches.slice(0, 60).forEach(it => {
        const row = document.createElement('label');
        row.className = 'fdlg-pickrow' + (selected.has(it.ref) ? ' on' : '');
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.checked = selected.has(it.ref);
        cb.onchange = () => {
          if (cb.checked) selected.add(it.ref); else selected.delete(it.ref);
          autoEnableBulk();
          renderChips();
          row.classList.toggle('on', cb.checked);
        };
        const txt = document.createElement('span');
        txt.textContent = it.name + (it.category ? ' · ' + it.category : '');
        row.appendChild(cb);
        row.appendChild(txt);
        list.appendChild(row);
      });
      if (matches.length > 60) {
        const more = document.createElement('div');
        more.className = 'fdlg-more';
        more.textContent = '… ' + (matches.length - 60) + ' weitere (Suchbegriff eingeben)';
        list.appendChild(more);
      }
    }

    search.oninput = renderList;
    renderChips();
    renderList();
    container.appendChild(sec);

    return {
      getState() {
        return { mode: modeSel ? modeSel.value : 'replace', values: Array.from(selected) };
      }
    };
  }

  function makeCheckboxGroup(container, label, options, initialValues, bulk) {
    const selected = new Set(initialValues || []);
    const sec = document.createElement('div');
    sec.className = 'fdlg-sec';
    const head = document.createElement('div');
    head.className = 'fdlg-sec-head';
    const titleEl = document.createElement('strong');
    titleEl.textContent = label;
    head.appendChild(titleEl);
    let modeSel = null;
    if (bulk) {
      modeSel = document.createElement('select');
      modeSel.className = 'fdlg-mode';
      [['keep', 'Unverändert'], ['add', 'Hinzufügen'], ['replace', 'Ersetzen']].forEach(([v, t]) => {
        const o = document.createElement('option'); o.value = v; o.textContent = t; modeSel.appendChild(o);
      });
      head.appendChild(modeSel);
    }
    sec.appendChild(head);

    const grid = document.createElement('div');
    grid.className = 'fdlg-cbg';
    options.forEach(opt => {
      const lbl = document.createElement('label');
      lbl.className = 'fdlg-cb';
      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.checked = selected.has(opt.value);
      cb.onchange = () => {
        if (cb.checked) selected.add(opt.value); else selected.delete(opt.value);
        if (modeSel && modeSel.value === 'keep') modeSel.value = 'add';
      };
      lbl.appendChild(cb);
      lbl.appendChild(document.createTextNode(' ' + opt.label));
      grid.appendChild(lbl);
    });
    sec.appendChild(grid);
    container.appendChild(sec);
    return {
      getState() {
        return { mode: modeSel ? modeSel.value : 'replace', values: Array.from(selected) };
      }
    };
  }

  function open(selectedPhotos, data, onSave) {
    if (!dlg || !selectedPhotos.length) return;
    const bulk = selectedPhotos.length > 1;
    const single = bulk ? null : selectedPhotos[0];
    dlg.innerHTML = '';

    const form = document.createElement('form');
    form.className = 'fdlg-form';
    form.method = 'dialog';

    const hdr = document.createElement('div');
    hdr.className = 'fdlg-hdr';
    hdr.innerHTML = '<h2>' + (bulk
      ? (selectedPhotos.length + ' Fotos gemeinsam bearbeiten')
      : ('Foto bearbeiten: ' + esc(single.title || single.file))) + '</h2>'
      + '<button type="button" class="btn2 btn-sm" id="fdlg-close">✕</button>';
    form.appendChild(hdr);

    const body = document.createElement('div');
    body.className = 'fdlg-body';

    // Title, date and comment block
    const metaSec = document.createElement('div');
    metaSec.className = 'fdlg-sec';
    let metaHtml = '';
    if (!bulk) {
      metaHtml += '<div class="fdlg-row2">'
        + '<label>Titel<input type="text" id="fdlg-title" maxlength="160" value="' + esc(single.title || '') + '" placeholder="z. B. Dachrenovierung 2024"></label>'
        + '<label>Aufnahmedatum<input type="text" id="fdlg-date" value="' + esc(single.taken_at || '') + '" placeholder="YYYY-MM-DDTHH:MM:SS"></label>'
        + '</div>';
    } else {
      metaHtml += '<div class="fdlg-bulk-note">Im Mehrfachmodus werden nur Abschnitte geändert, bei denen du <b>Hinzufügen</b>, <b>Anhängen</b> oder <b>Ersetzen</b> wählst.</div>';
    }
    metaHtml += '<div class="fdlg-sec-head"><strong>Kommentar</strong>'
      + (bulk ? '<select id="fdlg-cmode" class="fdlg-mode"><option value="keep">Unverändert</option><option value="append">Anhängen</option><option value="replace">Ersetzen</option></select>' : '')
      + '</div>'
      + '<textarea id="fdlg-comment" rows="3" maxlength="2000" placeholder="z. B. Innendämmung naturbo Wohnzimmer, Stromleitungen vor Verputz…">'
      + esc(single ? (single.comment || '') : '') + '</textarea>';
    metaSec.innerHTML = metaHtml;
    body.appendChild(metaSec);

    const commentEl = metaSec.querySelector('#fdlg-comment');
    const cModeEl = metaSec.querySelector('#fdlg-cmode');
    if (bulk && commentEl && cModeEl) {
      commentEl.oninput = () => { if (cModeEl.value === 'keep' && commentEl.value.trim()) cModeEl.value = 'append'; };
    }

    const roomCtrl = makeCheckboxGroup(body, 'Räume',
      (data.rooms || []).map(r => ({ value: r.key, label: r.label })),
      single ? single.rooms : [], bulk);
    const areaCtrl = makeCheckboxGroup(body, 'Hausbereiche (ohne konkreten Raum)',
      (data.areas || []).map(a => ({ value: a.id, label: a.label })),
      single ? single.areas : [], bulk);
    const tradeCtrl = makeCheckboxGroup(body, 'TGA-Gewerke',
      (data.tga_trades || []).map(t => ({ value: t.id, label: t.label })),
      single ? (single.refs || {}).tga_trades : [], bulk);

    const cat = data.catalog || {};
    const refCtrls = {
      materials: makeChipPicker(body, 'Materialien', cat.materials || [], single ? (single.refs || {}).materials : [], bulk),
      companies: makeChipPicker(body, 'Hersteller / Firmen', cat.companies || [], single ? (single.refs || {}).companies : [], bulk),
      components: makeChipPicker(body, 'Bauteile (Fenster, Türen, …)', cat.components || [], single ? (single.refs || {}).components : [], bulk),
      tga_components: makeChipPicker(body, 'TGA-Katalogbauteile', cat.tga_components || [], single ? (single.refs || {}).tga_components : [], bulk),
      tga_instances: makeChipPicker(body, 'Verbaute TGA-Objekte im Haus', data.tga_instances || [], single ? (single.refs || {}).tga_instances : [], bulk),
      documents: makeChipPicker(body, 'Dokumente / Belege', cat.documents || [], single ? (single.refs || {}).documents : [], bulk),
    };

    form.appendChild(body);

    const errBox = document.createElement('div');
    errBox.className = 'fdlg-err';
    form.appendChild(errBox);

    const foot = document.createElement('div');
    foot.className = 'fdlg-foot';
    foot.innerHTML = '<button type="button" class="btn2" id="fdlg-cancel">Abbrechen</button>'
      + '<button type="submit" class="btn" id="fdlg-ok">Speichern</button>';
    form.appendChild(foot);
    dlg.appendChild(form);

    const close = () => dlg.close();
    hdr.querySelector('#fdlg-close').onclick = close;
    foot.querySelector('#fdlg-cancel').onclick = close;

    form.onsubmit = async e => {
      e.preventDefault();
      errBox.textContent = '';
      const ids = selectedPhotos.map(p => p.id);
      const okBtn = foot.querySelector('#fdlg-ok');
      okBtn.disabled = true;
      try {
        if (!bulk) {
          const payload = {
            ids,
            mode: 'replace',
            comment_mode: 'replace',
            title: form.querySelector('#fdlg-title').value,
            taken_at: form.querySelector('#fdlg-date').value,
            comment: commentEl.value,
            rooms: roomCtrl.getState().values,
            areas: areaCtrl.getState().values,
            refs: {
              tga_trades: tradeCtrl.getState().values,
              materials: refCtrls.materials.getState().values,
              companies: refCtrls.companies.getState().values,
              components: refCtrls.components.getState().values,
              tga_components: refCtrls.tga_components.getState().values,
              tga_instances: refCtrls.tga_instances.getState().values,
              documents: refCtrls.documents.getState().values,
            }
          };
          await onSave([payload]);
        } else {
          // Group bulk operations by mode (add vs replace) so each section respects its own mode selector
          const byMode = { add: { ids, mode: 'add', comment_mode: 'keep', refs: {} }, replace: { ids, mode: 'replace', comment_mode: 'keep', refs: {} } };
          let hasAdd = false, hasRep = false;
          const cMode = cModeEl.value;
          if (cMode !== 'keep') {
            byMode.replace.comment = commentEl.value;
            byMode.replace.comment_mode = cMode;
            hasRep = true;
          }
          const applyField = (st, key, isRef) => {
            if (st.mode === 'keep') return;
            const bucket = byMode[st.mode];
            if (isRef) bucket.refs[key] = st.values; else bucket[key] = st.values;
            if (st.mode === 'add') hasAdd = true; else hasRep = true;
          };
          applyField(roomCtrl.getState(), 'rooms', false);
          applyField(areaCtrl.getState(), 'areas', false);
          applyField(tradeCtrl.getState(), 'tga_trades', true);
          Object.keys(refCtrls).forEach(k => applyField(refCtrls[k].getState(), k, true));
          const calls = [];
          if (hasAdd) calls.push(byMode.add);
          if (hasRep) calls.push(byMode.replace);
          if (!calls.length) { close(); return; }
          await onSave(calls);
        }
        close();
      } catch (err) {
        errBox.textContent = err.message || 'Speichern fehlgeschlagen.';
      } finally {
        okBtn.disabled = false;
      }
    };

    dlg.showModal();
  }

  return { open };
})();
