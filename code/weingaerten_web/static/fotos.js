// /fotos: Thumbnail grid, multi-select, drag&drop upload with client thumbnails, filters and lightbox.
(function () {
  const DATA = JSON.parse(document.getElementById('fotodata').textContent);
  let photos = DATA.photos || [];
  const selected = new Set();
  let lastClickedIdx = -1;
  let visibleList = [];
  let lightboxIdx = -1;

  const grid = document.getElementById('fotogrid');
  const statusEl = document.getElementById('foto-status');
  const countLbl = document.getElementById('foto-count-lbl');
  const selInfo = document.getElementById('foto-sel-info');
  const selNoneBtn = document.getElementById('foto-sel-none');
  const bulkEditBtn = document.getElementById('foto-bulk-edit');
  const bulkDelBtn = document.getElementById('foto-bulk-del');
  const searchEl = document.getElementById('foto-search');
  const roomSel = document.getElementById('foto-filter-room');
  const yearSel = document.getElementById('foto-filter-year');
  const camSel = document.getElementById('foto-filter-cam');
  const refSel = document.getElementById('foto-filter-ref');
  const sortSel = document.getElementById('foto-sort');
  const sizeRange = document.getElementById('foto-size-range');
  const fileInput = document.getElementById('foto-file-input');
  const dropzone = document.getElementById('foto-dropzone');
  const lightbox = document.getElementById('foto-lightbox');

  const roomLabelMap = new Map((DATA.rooms || []).map(r => [r.key, r.label]));
  const areaLabelMap = new Map((DATA.areas || []).map(a => [a.id, a.label]));
  const tradeLabelMap = new Map((DATA.tga_trades || []).map(t => [t.id, t.label]));
  const refNameMap = new Map();
  const cat = DATA.catalog || {};
  ['materials', 'companies', 'components', 'tga_components', 'documents'].forEach(k => {
    (cat[k] || []).forEach(it => refNameMap.set(it.ref, it.name));
  });
  (DATA.tga_instances || []).forEach(it => refNameMap.set(it.ref, it.name));

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function showStatus(msg, isError) {
    statusEl.textContent = msg || '';
    statusEl.className = 'fotos-status' + (msg ? (isError ? ' err' : ' ok') : '');
  }

  async function postApi(url, payload) {
    const r = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload || {})
    });
    const j = await r.json().catch(() => ({ error: 'Ungültige Serverantwort' }));
    if (!r.ok) throw new Error(j.error || ('HTTP ' + r.status));
    return j;
  }

  function formatDate(iso) {
    if (!iso) return '–';
    const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(iso);
    return m ? (m[3] + '.' + m[2] + '.' + m[1] + (m[4] ? ' ' + m[4] + ':' + m[5] : '')) : iso;
  }

  function refUrl(ref) {
    const enc = encodeURIComponent(ref);
    if (ref.startsWith('material:')) return '/katalog/materialien#' + enc;
    if (ref.startsWith('company:')) return '/katalog/firmen#' + enc;
    if (ref.startsWith('component:')) return '/katalog/bauteile#' + enc;
    if (ref.startsWith('tga-component:')) return '/katalog/tga#' + enc;
    if (ref.startsWith('document:')) return '/katalog/dokumente#' + enc;
    return '';
  }

  // Thumbnail size persistence
  const SIZE_KEY = 'weingaerten.fotos.thumbSize';
  function applyThumbSize(px) {
    const val = Math.max(110, Math.min(360, Number(px) || 190));
    grid.style.setProperty('--thumb-size', val + 'px');
    sizeRange.value = String(val);
    localStorage.setItem(SIZE_KEY, String(val));
    document.querySelectorAll('.sz-btn').forEach(b => b.classList.toggle('on', Number(b.dataset.size) === val));
  }
  applyThumbSize(localStorage.getItem(SIZE_KEY) || 190);
  sizeRange.oninput = () => applyThumbSize(sizeRange.value);
  document.querySelectorAll('.sz-btn').forEach(b => { b.onclick = () => applyThumbSize(b.dataset.size); });

  function populateFilterDropdowns() {
    const curRoom = roomSel.value, curYear = yearSel.value, curRef = refSel.value;
    roomSel.innerHTML = '<option value="">Alle Räume / Bereiche</option>'
      + '<option value="__unassigned__">Ohne Raum / Bereich</option>';
    const ogAreas = document.createElement('optgroup'); ogAreas.label = 'Hausbereiche';
    (DATA.areas || []).forEach(a => {
      const o = document.createElement('option'); o.value = 'area:' + a.id; o.textContent = a.label; ogAreas.appendChild(o);
    });
    roomSel.appendChild(ogAreas);
    const ogRooms = document.createElement('optgroup'); ogRooms.label = 'Räume';
    (DATA.rooms || []).forEach(r => {
      const o = document.createElement('option'); o.value = r.key; o.textContent = r.label; ogRooms.appendChild(o);
    });
    roomSel.appendChild(ogRooms);
    roomSel.value = curRoom;

    const years = Array.from(new Set(photos.map(p => (p.taken_at || '').slice(0, 4)).filter(y => /^\d{4}$/.test(y)))).sort().reverse();
    yearSel.innerHTML = '<option value="">Alle Jahre</option>';
    years.forEach(y => { const o = document.createElement('option'); o.value = y; o.textContent = y; yearSel.appendChild(o); });
    yearSel.value = years.includes(curYear) ? curYear : '';

    const usedRefs = new Set();
    photos.forEach(p => {
      const rf = p.refs || {};
      ['materials', 'companies', 'components', 'tga_components', 'tga_instances', 'documents'].forEach(k => (rf[k] || []).forEach(v => usedRefs.add(v)));
      (rf.tga_trades || []).forEach(t => usedRefs.add('trade:' + t));
    });
    refSel.innerHTML = '<option value="">Alle Verweise</option>';
    Array.from(usedRefs).sort((a, b) => (refNameMap.get(a) || a).localeCompare(refNameMap.get(b) || b)).forEach(r => {
      const o = document.createElement('option');
      o.value = r;
      o.textContent = r.startsWith('trade:') ? ('Gewerk: ' + (tradeLabelMap.get(r.slice(6)) || r.slice(6))) : (refNameMap.get(r) || r);
      refSel.appendChild(o);
    });
    refSel.value = usedRefs.has(curRef) ? curRef : '';
  }

  function filteredPhotos() {
    const q = (searchEl.value || '').trim().toLowerCase();
    const roomF = roomSel.value, yearF = yearSel.value, camF = camSel.value, refF = refSel.value;
    const list = photos.filter(p => {
      if (q) {
        const hay = [p.title, p.comment, p.file, ...(p.rooms || []).map(r => roomLabelMap.get(r) || r),
          ...(p.areas || []).map(a => areaLabelMap.get(a) || a)].join(' ').toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (roomF === '__unassigned__') {
        if ((p.rooms || []).length || (p.areas || []).length) return false;
      } else if (roomF.startsWith('area:')) {
        if (!(p.areas || []).includes(roomF.slice(5))) return false;
      } else if (roomF) {
        if (!(p.rooms || []).includes(roomF)) return false;
      }
      if (yearF && !(p.taken_at || '').startsWith(yearF)) return false;
      if (camF === 'any' && !p.camera) return false;
      if (camF === 'manual' && (!p.camera || p.camera.source !== 'manual')) return false;
      if (camF === 'ai' && (!p.camera || p.camera.source !== 'ai')) return false;
      if (camF === 'none' && p.camera) return false;
      if (refF) {
        const rf = p.refs || {};
        if (refF.startsWith('trade:')) {
          if (!(rf.tga_trades || []).includes(refF.slice(6))) return false;
        } else {
          const all = [].concat(rf.materials || [], rf.companies || [], rf.components || [],
            rf.tga_components || [], rf.tga_instances || [], rf.documents || []);
          if (!all.includes(refF)) return false;
        }
      }
      return true;
    });
    const mode = sortSel.value;
    list.sort((a, b) => {
      if (mode === 'date_asc') return (a.taken_at || '').localeCompare(b.taken_at || '');
      if (mode === 'file_asc') return (a.file || '').localeCompare(b.file || '');
      if (mode === 'added_desc') return (b.added_at || '').localeCompare(a.added_at || '');
      return (b.taken_at || '').localeCompare(a.taken_at || '');
    });
    return list;
  }

  function updateSelBar() {
    const visibleIds = new Set(visibleList.map(p => p.id));
    Array.from(selected).forEach(id => { if (!visibleIds.has(id)) selected.delete(id); });
    if (!selected.size) lastClickedIdx = -1;
    countLbl.textContent = visibleList.length + ' von ' + photos.length + ' Fotos';
    selInfo.textContent = selected.size ? (' · ' + selected.size + ' ausgewählt') : '';
    selNoneBtn.disabled = !selected.size;
    bulkEditBtn.disabled = !selected.size;
    bulkDelBtn.disabled = !selected.size;
  }

  function refCount(p) {
    const rf = p.refs || {};
    return ['materials', 'companies', 'components', 'tga_trades', 'tga_components', 'tga_instances', 'documents']
      .reduce((n, k) => n + (rf[k] || []).length, 0);
  }

  function renderGrid() {
    visibleList = filteredPhotos();
    grid.innerHTML = '';
    if (!visibleList.length) {
      grid.innerHTML = '<div class="foto-empty">Keine Fotos gefunden. Ziehe Bilder hierher oder lege sie in <code>'
        + esc(DATA.photos_dir || 'house/photos/') + '</code> ab.</div>';
      updateSelBar();
      return;
    }
    visibleList.forEach((p, idx) => {
      const card = document.createElement('div');
      card.className = 'foto-card' + (selected.has(p.id) ? ' sel' : '') + (p.missing ? ' missing' : '');
      card.dataset.id = p.id;

      const thumbWrap = document.createElement('div');
      thumbWrap.className = 'foto-thumb-wrap';
      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.className = 'foto-cb';
      cb.checked = selected.has(p.id);
      cb.onclick = e => { e.stopPropagation(); toggleSelect(idx, e.shiftKey, true); };
      thumbWrap.appendChild(cb);

      const camBadge = document.createElement('span');
      camBadge.className = 'foto-cam-badge ' + (p.camera ? (p.camera.source === 'ai' ? 'ai' : 'man') : 'none');
      camBadge.textContent = p.camera ? (p.camera.source === 'ai' ? '3D · KI' : '3D') : 'kein 3D';
      thumbWrap.appendChild(camBadge);

      const zoomBtn = document.createElement('button');
      zoomBtn.type = 'button';
      zoomBtn.className = 'foto-zoom-btn';
      zoomBtn.title = 'Großansicht';
      zoomBtn.textContent = '⤢';
      zoomBtn.onclick = e => { e.stopPropagation(); openLightbox(idx); };
      thumbWrap.appendChild(zoomBtn);

      const img = document.createElement('img');
      img.loading = 'lazy';
      img.decoding = 'async';
      img.alt = p.title || p.file;
      img.src = '/house-photo/' + encodeURIComponent(p.id) + '/thumb' + (p.sha256 ? ('?v=' + p.sha256.slice(0, 8)) : '');
      thumbWrap.appendChild(img);
      card.appendChild(thumbWrap);

      const meta = document.createElement('div');
      meta.className = 'foto-meta';
      const title = document.createElement('div');
      title.className = 'foto-title';
      title.textContent = p.title || p.file.split('/').pop();
      title.title = p.file;
      meta.appendChild(title);

      const sub = document.createElement('div');
      sub.className = 'foto-sub';
      sub.textContent = formatDate(p.taken_at) + (refCount(p) ? ' · ' + refCount(p) + ' Verweise' : '');
      meta.appendChild(sub);

      if (p.comment) {
        const cm = document.createElement('div');
        cm.className = 'foto-comment';
        cm.textContent = p.comment;
        meta.appendChild(cm);
      }

      const tags = document.createElement('div');
      tags.className = 'foto-tags';
      (p.rooms || []).slice(0, 3).forEach(rk => {
        const sp = document.createElement('span');
        sp.className = 'foto-tag room';
        sp.textContent = roomLabelMap.get(rk) || rk;
        tags.appendChild(sp);
      });
      (p.areas || []).slice(0, 2).forEach(ak => {
        const sp = document.createElement('span');
        sp.className = 'foto-tag area';
        sp.textContent = areaLabelMap.get(ak) || ak;
        tags.appendChild(sp);
      });
      if (tags.childNodes.length) meta.appendChild(tags);

      card.appendChild(meta);
      card.onclick = e => toggleSelect(idx, e.shiftKey, e.ctrlKey || e.metaKey);
      card.ondblclick = () => openLightbox(idx);
      grid.appendChild(card);
    });
    updateSelBar();
  }

  function toggleSelect(idx, shiftKey, multiKey) {
    const p = visibleList[idx];
    if (!p) return;
    if (shiftKey && lastClickedIdx >= 0 && lastClickedIdx < visibleList.length) {
      const lo = Math.min(lastClickedIdx, idx), hi = Math.max(lastClickedIdx, idx);
      for (let i = lo; i <= hi; i++) selected.add(visibleList[i].id);
    } else if (multiKey) {
      if (selected.has(p.id)) selected.delete(p.id); else selected.add(p.id);
    } else {
      if (selected.has(p.id) && selected.size === 1) selected.clear();
      else { selected.clear(); selected.add(p.id); }
    }
    lastClickedIdx = idx;
    grid.querySelectorAll('.foto-card').forEach(c => {
      const on = selected.has(c.dataset.id);
      c.classList.toggle('sel', on);
      const cb = c.querySelector('.foto-cb');
      if (cb) cb.checked = on;
    });
    updateSelBar();
  }

  function openLightbox(idx) {
    if (idx < 0 || idx >= visibleList.length) return;
    lightboxIdx = idx;
    const p = visibleList[idx];
    const rf = p.refs || {};
    const refLinks = [];
    ['materials', 'companies', 'components', 'tga_components', 'tga_instances', 'documents'].forEach(k => {
      (rf[k] || []).forEach(r => refLinks.push({ ref: r, name: refNameMap.get(r) || r, url: refUrl(r) }));
    });
    const roomTags = (p.rooms || []).map(r => '<span class="foto-tag room">' + esc(roomLabelMap.get(r) || r) + '</span>').join('')
      + (p.areas || []).map(a => '<span class="foto-tag area">' + esc(areaLabelMap.get(a) || a) + '</span>').join('');
    const tradeTags = (rf.tga_trades || []).map(t => '<span class="foto-tag trade">' + esc(tradeLabelMap.get(t) || t) + '</span>').join('');
    const refHtml = refLinks.map(x => x.url
      ? '<a class="foto-ref-chip" href="' + esc(x.url) + '" target="_blank">' + esc(x.name) + '</a>'
      : '<span class="foto-ref-chip">' + esc(x.name) + '</span>').join('');
    const camTxt = p.camera
      ? ('3D-Kamera gespeichert (' + (p.camera.source === 'ai' ? 'KI-Schätzung' : 'Manuell') + ')')
      : 'Noch keine 3D-Kamera gespeichert';

    lightbox.innerHTML = '<div class="lb-wrap">'
      + '<div class="lb-stage">'
      + '<button type="button" class="lb-nav lb-prev" id="lb-prev" ' + (idx <= 0 ? 'disabled' : '') + '>‹</button>'
      + '<img src="/house-photo/' + encodeURIComponent(p.id) + (p.sha256 ? ('?v=' + p.sha256.slice(0, 8)) : '') + '" alt="' + esc(p.title || p.file) + '">'
      + '<button type="button" class="lb-nav lb-next" id="lb-next" ' + (idx >= visibleList.length - 1 ? 'disabled' : '') + '>›</button>'
      + '</div>'
      + '<aside class="lb-side">'
      + '<div class="lb-top"><strong>' + esc(p.title || p.file.split('/').pop()) + '</strong>'
      + '<button type="button" class="btn2 btn-sm" id="lb-close">✕</button></div>'
      + '<div class="lb-info"><div><b>Datei:</b> <code>' + esc(p.file) + '</code></div>'
      + '<div><b>Aufgenommen:</b> ' + esc(formatDate(p.taken_at)) + '</div>'
      + (p.width ? '<div><b>Auflösung:</b> ' + p.width + ' × ' + p.height + ' px</div>' : '')
      + '<div><b>3D-Status:</b> ' + esc(camTxt) + '</div></div>'
      + (p.comment ? '<div class="lb-comment">' + esc(p.comment).replace(/\n/g, '<br>') + '</div>' : '')
      + (roomTags ? '<div class="lb-block"><b>Räume / Bereiche</b><div class="foto-tags">' + roomTags + '</div></div>' : '')
      + (tradeTags ? '<div class="lb-block"><b>TGA-Gewerke</b><div class="foto-tags">' + tradeTags + '</div></div>' : '')
      + (refHtml ? '<div class="lb-block"><b>Verweise</b><div class="foto-tags">' + refHtml + '</div></div>' : '')
      + '<div class="lb-actions">'
      + '<a class="btn btn-sm" href="/haus3d#photo=' + encodeURIComponent(p.id) + '">Im 3D-Haus zeigen →</a>'
      + '<button type="button" class="btn2 btn-sm" id="lb-edit">Zuordnen / Bearbeiten…</button>'
      + '</div></aside></div>';

    lightbox.querySelector('#lb-close').onclick = () => lightbox.close();
    lightbox.querySelector('#lb-prev').onclick = () => openLightbox(lightboxIdx - 1);
    lightbox.querySelector('#lb-next').onclick = () => openLightbox(lightboxIdx + 1);
    lightbox.querySelector('#lb-edit').onclick = () => {
      lightbox.close();
      openEditDialog([p]);
    };
    if (!lightbox.open) lightbox.showModal();
  }

  addEventListener('keydown', e => {
    if (!lightbox.open) return;
    if (e.key === 'ArrowLeft') openLightbox(lightboxIdx - 1);
    else if (e.key === 'ArrowRight') openLightbox(lightboxIdx + 1);
  });

  function openEditDialog(targetPhotos) {
    FotoDialog.open(targetPhotos, DATA, async calls => {
      let lastRes = null;
      for (const payload of calls) {
        lastRes = await postApi('/api/photos/update', payload);
      }
      if (lastRes && lastRes.photos) {
        photos = lastRes.photos;
        populateFilterDropdowns();
        renderGrid();
        showStatus('Änderungen für ' + targetPhotos.length + ' Foto(s) gespeichert.');
      }
    });
  }

  // Client-side thumbnail generation (480px JPEG) + Base64 upload
  function readAsDataUrl(file) {
    return new Promise((resolve, reject) => {
      const fr = new FileReader();
      fr.onload = () => resolve(String(fr.result || ''));
      fr.onerror = () => reject(new Error('Datei konnte nicht gelesen werden'));
      fr.readAsDataURL(file);
    });
  }

  async function buildClientThumb(file) {
    try {
      const bmp = await createImageBitmap(file, { imageOrientation: 'from-image' });
      const maxDim = 480;
      const scale = Math.min(1, maxDim / Math.max(bmp.width, bmp.height));
      const w = Math.max(1, Math.round(bmp.width * scale));
      const h = Math.max(1, Math.round(bmp.height * scale));
      const c = document.createElement('canvas');
      c.width = w; c.height = h;
      c.getContext('2d').drawImage(bmp, 0, 0, w, h);
      bmp.close();
      return c.toDataURL('image/jpeg', 0.82);
    } catch (_) {
      return '';
    }
  }

  function sanitizeUploadName(name) {
    const base = String(name || '').replace(/\\/g, '/').split('/').pop().trim();
    const dot = base.lastIndexOf('.');
    if (dot <= 0) return base.toLowerCase();
    const stem = base.slice(0, dot).replace(/[^A-Za-z0-9_\-]+/g, '_').replace(/^_+|_+$/g, '') || 'foto';
    return (stem.slice(0, 80) + '.' + base.slice(dot + 1).toLowerCase()).toLowerCase();
  }

  async function sha256Hex(file) {
    if (!crypto || !crypto.subtle) return '';
    try {
      const buf = await file.arrayBuffer();
      const hashBuf = await crypto.subtle.digest('SHA-256', buf);
      return Array.from(new Uint8Array(hashBuf)).map(b => b.toString(16).padStart(2, '0')).join('');
    } catch (_) {
      return '';
    }
  }

  function askDuplicateAction(duplicates, totalCount) {
    return new Promise(resolve => {
      const dlg = document.createElement('dialog');
      dlg.className = 'foto-dlg';
      dlg.style.maxWidth = '500px';
      const itemsHtml = duplicates.slice(0, 8).map(d =>
        '<li><code>' + esc(d.file.name) + '</code>'
        + (d.existing && d.existing.file !== d.file.name ? ' <span style="color:#666">(vorhanden als ' + esc(d.existing.file) + ')</span>' : '')
        + '</li>'
      ).join('') + (duplicates.length > 8 ? '<li>… und ' + (duplicates.length - 8) + ' weitere</li>' : '');
      dlg.innerHTML = '<div class="fdlg-form">'
        + '<div class="fdlg-hdr"><h2>Doppelte Fotos erkannt</h2></div>'
        + '<div class="fdlg-body">'
        + '<p style="margin:0"><strong>' + duplicates.length + '</strong> von ' + totalCount + ' ausgewählten Bildern sind bereits vorhanden:</p>'
        + '<ul style="margin:.4rem 0 .2rem;padding-left:1.3rem;font-size:.88em">' + itemsHtml + '</ul>'
        + '<p style="margin:.3rem 0 0;font-size:.85em;color:#555">Beim <b>Überschreiben</b> werden bestehende Zuordnungen (Räume, Kommentar, Verweise, 3D-Kamera) beibehalten.</p>'
        + '</div>'
        + '<div class="fdlg-foot">'
        + '<button type="button" class="btn2" data-act="cancel">Abbrechen</button>'
        + '<button type="button" class="btn2" data-act="skip">Ignorieren (' + duplicates.length + ')</button>'
        + '<button type="button" class="btn" data-act="overwrite">Überschreiben (' + duplicates.length + ')</button>'
        + '</div></div>';
      document.body.appendChild(dlg);
      const finish = val => { dlg.close(); dlg.remove(); resolve(val); };
      dlg.querySelectorAll('button[data-act]').forEach(b => { b.onclick = () => finish(b.dataset.act); });
      dlg.addEventListener('cancel', e => { e.preventDefault(); finish('cancel'); });
      dlg.showModal();
    });
  }

  async function uploadFiles(fileList) {
    const files = Array.from(fileList || []).filter(f => /\.(jpe?g|png|webp)$/i.test(f.name));
    if (!files.length) { showStatus('Bitte JPG, PNG oder WebP-Bilder auswählen.', true); return; }

    showStatus('Prüfe ' + files.length + ' Bild(er) auf Duplikate…');
    const byFile = new Map(photos.map(p => [(p.file || '').toLowerCase(), p]));
    const byHash = new Map(photos.filter(p => p.sha256).map(p => [p.sha256, p]));
    const seenBatchFiles = new Set();
    const seenBatchHashes = new Set();
    const checked = [];
    for (const f of files) {
      const safeName = sanitizeUploadName(f.name);
      const hash = await sha256Hex(f);
      const existing = byFile.get(safeName) || (hash && byHash.get(hash)) || null;
      const inBatchDup = seenBatchFiles.has(safeName) || (hash && seenBatchHashes.has(hash));
      seenBatchFiles.add(safeName);
      if (hash) seenBatchHashes.add(hash);
      if (!inBatchDup) checked.push({ file: f, existing });
    }

    const dups = checked.filter(x => x.existing);
    let onDuplicate = 'reject';
    if (dups.length) {
      const action = await askDuplicateAction(dups, checked.length);
      if (action === 'cancel') { showStatus('Upload abgebrochen.'); return; }
      onDuplicate = action;
    }

    let uploaded = 0, overwritten = 0, skipped = 0;
    for (let i = 0; i < checked.length; i++) {
      const { file: f, existing } = checked[i];
      if (existing && onDuplicate === 'skip') { skipped++; continue; }
      showStatus('Lade hoch (' + (i + 1) + '/' + checked.length + '): ' + f.name + ' …');
      try {
        const [dataUrl, thumbUrl] = await Promise.all([readAsDataUrl(f), buildClientThumb(f)]);
        const res = await postApi('/api/photos/upload', {
          filename: f.name, data_b64: dataUrl, thumb_b64: thumbUrl, on_duplicate: onDuplicate
        });
        if (res.photos) photos = res.photos;
        if (res.skipped) skipped++;
        else if (res.overwritten) overwritten++;
        else uploaded++;
      } catch (err) {
        showStatus('Fehler bei ' + f.name + ': ' + err.message, true);
      }
    }
    populateFilterDropdowns();
    renderGrid();
    const parts = [];
    if (uploaded) parts.push(uploaded + ' neu hochgeladen');
    if (overwritten) parts.push(overwritten + ' überschrieben');
    if (skipped) parts.push(skipped + ' ignoriert');
    showStatus(parts.length ? parts.join(', ') + '.' : 'Keine neuen Fotos hochgeladen.');
  }

  fileInput.onchange = () => { uploadFiles(fileInput.files); fileInput.value = ''; };

  let dragDepth = 0;
  document.addEventListener('dragenter', e => {
    if (e.dataTransfer && Array.from(e.dataTransfer.types).includes('Files')) {
      dragDepth++; dropzone.classList.add('on');
    }
  });
  document.addEventListener('dragleave', () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (!dragDepth) dropzone.classList.remove('on');
  });
  document.addEventListener('dragover', e => e.preventDefault());
  document.addEventListener('drop', e => {
    e.preventDefault();
    dragDepth = 0;
    dropzone.classList.remove('on');
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
      uploadFiles(e.dataTransfer.files);
    }
  });

  document.getElementById('foto-rescan').onclick = async () => {
    try {
      const res = await postApi('/api/photos/list', {});
      photos = res.photos || [];
      populateFilterDropdowns();
      renderGrid();
      showStatus('Ordner neu eingelesen: ' + photos.length + ' Foto(s).');
    } catch (err) {
      showStatus(err.message || 'Einlesen fehlgeschlagen.', true);
    }
  };

  document.getElementById('foto-sel-all').onclick = () => {
    visibleList.forEach(p => selected.add(p.id));
    renderGrid();
  };
  selNoneBtn.onclick = () => { selected.clear(); renderGrid(); };
  bulkEditBtn.onclick = () => {
    const chosen = photos.filter(p => selected.has(p.id));
    if (chosen.length) openEditDialog(chosen);
  };
  bulkDelBtn.onclick = async () => {
    const ids = Array.from(selected);
    if (!ids.length) return;
    if (!confirm(ids.length + ' Foto(s) wirklich entfernen? (Originaldateien werden in _trash/ gesichert)')) return;
    try {
      const res = await postApi('/api/photos/delete', { ids });
      photos = res.photos || [];
      selected.clear();
      populateFilterDropdowns();
      renderGrid();
      showStatus(ids.length + ' Foto(s) in _trash/ verschoben.');
    } catch (err) {
      showStatus(err.message || 'Löschen fehlgeschlagen.', true);
    }
  };

  [searchEl, roomSel, yearSel, camSel, refSel, sortSel].forEach(el => {
    el.addEventListener(el.tagName === 'INPUT' ? 'input' : 'change', renderGrid);
  });

  populateFilterDropdowns();
  renderGrid();

  // Deep link /fotos#photo=<id>
  if (location.hash.startsWith('#photo=')) {
    const pid = decodeURIComponent(location.hash.slice(7));
    const idx = visibleList.findIndex(p => p.id === pid);
    if (idx >= 0) openLightbox(idx);
  }
})();
