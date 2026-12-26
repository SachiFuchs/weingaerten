// /haus3d: Right-side "Fotos" tab panel (filter, jump to 3D camera, save current 3D view, ref links, lightbox).
const PhotoPanel3d = (function () {
  let photos = [], refs = {}, viewpoints = [], hooks = null;
  let activePhotoId = '', pane = null, countEl = null, lbDlg = null, listWrapEl = null;
  let searchQ = '', roomFilter = '', camFilter = '', loadLayers = true, saveLayers = true;
  let onlyVisibleCam = false, thumbSize = 'sm', camMoveTimer = 0;

  const roomLabel = new Map(), areaLabel = new Map(), tradeLabel = new Map(), refName = new Map();

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function fmtDate(iso) {
    if (!iso) return '';
    const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}:\d{2}))?/.exec(iso);
    if (!m) return iso;
    return m[3] + '.' + m[2] + '.' + m[1] + (m[4] ? (' ' + m[4]) : '');
  }

  function fmtBytes(n) {
    if (!n || n <= 0) return '';
    if (n >= 1048576) return (n / 1048576).toFixed(1).replace('.', ',') + ' MB';
    return Math.round(n / 1024) + ' KB';
  }

  function photoUrl(p, thumb) {
    const q = p.sha256 ? ('?v=' + p.sha256.slice(0, 8)) : '';
    return '/house-photo/' + encodeURIComponent(p.id) + (thumb ? '/thumb' : '') + q;
  }

  function embedUrl(ref) {
    const enc = encodeURIComponent(ref);
    if (ref.startsWith('material:')) return '/katalog/materialien?embed=1#' + enc;
    if (ref.startsWith('company:')) return '/katalog/firmen?embed=1#' + enc;
    if (ref.startsWith('component:')) return '/katalog/bauteile?embed=1#' + enc;
    if (ref.startsWith('tga-component:')) return '/katalog/tga?embed=1#' + enc;
    if (ref.startsWith('document:')) return '/katalog/dokumente?embed=1#' + enc;
    return '';
  }

  async function postApi(url, payload) {
    const r = await fetch(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload || {})
    });
    const j = await r.json().catch(() => ({ error: 'Ungültige Serverantwort' }));
    if (!r.ok) throw new Error(j.error || ('HTTP ' + r.status));
    return j;
  }

  function buildLookups() {
    roomLabel.clear(); areaLabel.clear(); tradeLabel.clear(); refName.clear();
    (refs.rooms || []).forEach(r => roomLabel.set(r.key, r.label));
    (refs.areas || []).forEach(a => areaLabel.set(a.id, a.label));
    (refs.tga_trades || []).forEach(t => tradeLabel.set(t.id, t.label));
    const cat = refs.catalog || {};
    ['materials', 'companies', 'components', 'tga_components', 'documents'].forEach(k => {
      (cat[k] || []).forEach(it => refName.set(it.ref, it.name));
    });
    (refs.tga_instances || []).forEach(it => refName.set(it.ref, it.name));
  }

  function openLightbox(p) {
    if (!lbDlg) {
      lbDlg = document.createElement('dialog');
      lbDlg.className = 'foto-lightbox';
      document.body.appendChild(lbDlg);
    }
    lbDlg.innerHTML = '<div class="lb-wrap lb-compact">'
      + '<div class="lb-stage"><img src="/house-photo/' + encodeURIComponent(p.id) + '" alt="' + esc(p.title || p.file) + '"></div>'
      + '<aside class="lb-side">'
      + '<div class="lb-top"><strong>' + esc(p.title || p.file.split('/').pop()) + '</strong>'
      + '<button type="button" class="btn2 btn-sm" id="lb3d-close">✕</button></div>'
      + '<div class="lb-info"><div><b>Datei:</b> <code>' + esc(p.file) + '</code></div>'
      + (p.taken_at ? '<div><b>Datum:</b> ' + esc(fmtDate(p.taken_at)) + '</div>' : '') + '</div>'
      + (p.comment ? '<div class="lb-comment">' + esc(p.comment).replace(/\n/g, '<br>') + '</div>' : '')
      + '<div class="lb-actions"><button type="button" class="btn btn-sm" id="lb3d-view">Perspektive in 3D zeigen</button>'
      + '<a class="btn2 btn-sm" href="/fotos#photo=' + encodeURIComponent(p.id) + '">Auf /fotos bearbeiten</a></div>'
      + '</aside></div>';
    lbDlg.querySelector('#lb3d-close').onclick = () => lbDlg.close();
    lbDlg.querySelector('#lb3d-view').onclick = () => { lbDlg.close(); showPerspective(p); };
    lbDlg.showModal();
  }

  function showPerspective(p) {
    activePhotoId = p.id;
    if (p.camera && Array.isArray(p.camera.pos) && Array.isArray(p.camera.focus)) {
      if (loadLayers && p.camera.layers && hooks.applyLayerState) {
        hooks.applyLayerState(p.camera.layers);
      }
      hooks.setView(p.camera.pos, p.camera.focus, p.camera.zoom || 1.0);
      hooks.toast('Kamera: ' + (p.title || p.file.split('/').pop()));
    } else if ((p.rooms || []).length && hooks.flyToRoom && hooks.flyToRoom(p.rooms[0])) {
      hooks.toast('Raum-Ansicht (noch keine exakte Kameraposition gespeichert)');
    } else {
      hooks.toast('Noch keine 3D-Kamera oder Raumzuordnung vorhanden');
    }
    if (hooks.onPhotosChanged) hooks.onPhotosChanged(photos, activePhotoId);
    render();
  }

  async function saveCurrentView(p) {
    const view = hooks.getView();
    const cam = { pos: view.pos, focus: view.focus, zoom: view.zoom, source: 'manual', note: '' };
    if (saveLayers && hooks.getLayerState) cam.layers = hooks.getLayerState();
    try {
      const res = await postApi('/api/photos/camera', { id: p.id, camera: cam });
      photos = res.photos || photos;
      activePhotoId = p.id;
      if (hooks.onPhotosChanged) hooks.onPhotosChanged(photos, activePhotoId);
      hooks.toast('3D-Perspektive für Foto gespeichert');
      render();
    } catch (err) {
      alert(err.message || 'Kamera konnte nicht gespeichert werden.');
    }
  }

  async function assignViewpoint(p, vpId) {
    const vp = (viewpoints || []).find(v => v.id === vpId);
    if (!vp) return;
    const cam = { pos: vp.pos, focus: vp.focus, zoom: vp.zoom, source: 'manual', note: 'Standort: ' + vp.name };
    if (saveLayers && hooks.getLayerState) cam.layers = hooks.getLayerState();
    try {
      const res = await postApi('/api/photos/camera', { id: p.id, camera: cam });
      photos = res.photos || photos;
      activePhotoId = p.id;
      if (hooks.onPhotosChanged) hooks.onPhotosChanged(photos, activePhotoId);
      hooks.toast('Standort „' + vp.name + '“ übernommen');
      render();
    } catch (err) {
      alert(err.message || 'Übernahme fehlgeschlagen.');
    }
  }

  async function clearCamera(p) {
    if (!confirm('Gespeicherte 3D-Kamera für dieses Foto entfernen?')) return;
    try {
      const res = await postApi('/api/photos/camera', { id: p.id, camera: null });
      photos = res.photos || photos;
      if (hooks.onPhotosChanged) hooks.onPhotosChanged(photos, activePhotoId);
      hooks.toast('3D-Kamera entfernt');
      render();
    } catch (err) {
      alert(err.message || 'Entfernen fehlgeschlagen.');
    }
  }

  function filtered() {
    const q = searchQ.trim().toLowerCase();
    return photos.filter(p => {
      if (q) {
        const hay = [p.title, p.comment, p.file, ...(p.rooms || []).map(r => roomLabel.get(r) || r)].join(' ').toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (roomFilter.startsWith('area:')) {
        if (!(p.areas || []).includes(roomFilter.slice(5))) return false;
      } else if (roomFilter && !(p.rooms || []).includes(roomFilter)) return false;
      if (camFilter === 'with' && !p.camera) return false;
      if (camFilter === 'without' && p.camera) return false;
      if (onlyVisibleCam && hooks && typeof hooks.isPhotoVisible === 'function' && !hooks.isPhotoVisible(p)) return false;
      return true;
    }).sort((a, b) => (b.taken_at || '').localeCompare(a.taken_at || ''));
  }

  function render() {
    if (!pane) return;
    if (countEl) countEl.textContent = photos.length ? ('(' + photos.length + ')') : '';
    const list = filtered();
    pane.innerHTML = '';

    const bar = document.createElement('div');
    bar.className = 'pp3d-bar';
    bar.innerHTML = '<div class="pp3d-row">'
      + '<input type="search" id="pp3d-q" placeholder="Fotos filtern…" value="' + esc(searchQ) + '">'
      + '<a class="btn2 btn-sm" href="/fotos" title="Alle Fotos verwalten & hochladen">Verwalten</a>'
      + '</div><div class="pp3d-row">'
      + '<select id="pp3d-room"><option value="">Alle Räume / Bereiche</option></select>'
      + '<select id="pp3d-cam"><option value="">Alle</option><option value="with">Mit 3D-Kamera</option><option value="without">Ohne Kamera</option></select>'
      + '</div><div class="pp3d-tools">'
      + '<button type="button" class="btn2 btn-sm' + (onlyVisibleCam ? ' on' : '') + '" id="pp3d-vis-cam" title="Zeigt nur Fotos, deren Kamera-Marker im aktuellen 3D-Bildausschnitt sichtbar ist">Nur Sichtbare Kamera-Marker</button>'
      + '<span class="pp3d-size-grp" role="group" aria-label="Foto-Grösse">'
      + '<button type="button" class="btn2 btn-sm' + (thumbSize === 'sm' ? ' on' : '') + '" data-size="sm" title="Klein (Standard)">Klein</button>'
      + '<button type="button" class="btn2 btn-sm' + (thumbSize === 'md' ? ' on' : '') + '" data-size="md" title="Mittel (doppelte Grösse)">Mittel</button>'
      + '<button type="button" class="btn2 btn-sm' + (thumbSize === 'lg' ? ' on' : '') + '" data-size="lg" title="Gross (achtfache Grösse)">Gross</button>'
      + '</span>'
      + '</div><div class="pp3d-checks">'
      + '<label><input type="checkbox" id="pp3d-load-l"' + (loadLayers ? ' checked' : '') + '> Layer mit laden</label>'
      + '<label><input type="checkbox" id="pp3d-save-l"' + (saveLayers ? ' checked' : '') + '> Layer mitspeichern</label>'
      + '</div>';
    pane.appendChild(bar);

    const rSel = bar.querySelector('#pp3d-room');
    (refs.areas || []).forEach(a => { const o = document.createElement('option'); o.value = 'area:' + a.id; o.textContent = a.label; rSel.appendChild(o); });
    (refs.rooms || []).forEach(r => { const o = document.createElement('option'); o.value = r.key; o.textContent = r.label; rSel.appendChild(o); });
    rSel.value = roomFilter;
    const cSel = bar.querySelector('#pp3d-cam'); cSel.value = camFilter;

    bar.querySelector('#pp3d-q').oninput = e => { searchQ = e.target.value; renderList(listWrap); };
    rSel.onchange = () => { roomFilter = rSel.value; renderList(listWrap); };
    cSel.onchange = () => { camFilter = cSel.value; renderList(listWrap); };
    const visBtn = bar.querySelector('#pp3d-vis-cam');
    visBtn.onclick = () => {
      onlyVisibleCam = !onlyVisibleCam;
      visBtn.classList.toggle('on', onlyVisibleCam);
      renderList(listWrap);
    };
    const sizeBtns = bar.querySelectorAll('.pp3d-size-grp button');
    sizeBtns.forEach(btn => {
      btn.onclick = () => {
        thumbSize = btn.dataset.size || 'sm';
        sizeBtns.forEach(b => b.classList.toggle('on', b === btn));
        listWrap.className = 'pp3d-list size-' + thumbSize;
      };
    });
    bar.querySelector('#pp3d-load-l').onchange = e => { loadLayers = e.target.checked; };
    bar.querySelector('#pp3d-save-l').onchange = e => { saveLayers = e.target.checked; };

    const listWrap = document.createElement('div');
    listWrap.className = 'pp3d-list size-' + thumbSize;
    listWrapEl = listWrap;
    pane.appendChild(listWrap);
    renderList(listWrap, list);
  }

  function renderList(wrap, preFiltered) {
    const list = preFiltered || filtered();
    wrap.innerHTML = '';
    if (!list.length) {
      wrap.innerHTML = '<div class="pp3d-empty">Keine Fotos vorhanden.<br><a href="/fotos">Fotos unter Katalog → Fotos hinzufügen</a></div>';
      return;
    }
    list.forEach(p => {
      const card = document.createElement('div');
      card.className = 'pp3d-card' + (p.id === activePhotoId ? ' active' : '');
      card.dataset.id = p.id;

      const top = document.createElement('div');
      top.className = 'pp3d-top';
      const img = document.createElement('img');
      img.className = 'pp3d-thumb';
      img.loading = 'lazy';
      img.src = '/house-photo/' + encodeURIComponent(p.id) + '/thumb' + (p.sha256 ? ('?v=' + p.sha256.slice(0, 8)) : '');
      img.alt = p.title || p.file;
      img.title = 'Klick: Großansicht';
      img.onclick = () => openLightbox(p);
      top.appendChild(img);

      const info = document.createElement('div');
      info.className = 'pp3d-info';
      const badgeCls = p.camera ? (p.camera.source === 'ai' ? 'ai' : 'man') : 'none';
      const badgeTxt = p.camera ? (p.camera.source === 'ai' ? 'KI' : 'Manuell') : 'Ohne 3D';
      info.innerHTML = '<div class="pp3d-title">' + esc(p.title || p.file.split('/').pop())
        + ' <span class="foto-cam-badge inline ' + badgeCls + '">' + badgeTxt + '</span></div>'
        + (p.taken_at ? '<div class="pp3d-date">' + esc(fmtDate(p.taken_at)) + '</div>' : '')
        + (p.comment ? '<div class="pp3d-comment">' + esc(p.comment) + '</div>' : '');

      const tags = document.createElement('div');
      tags.className = 'foto-tags';
      (p.rooms || []).forEach(rk => { const s = document.createElement('span'); s.className = 'foto-tag room'; s.textContent = roomLabel.get(rk) || rk; tags.appendChild(s); });
      (p.areas || []).forEach(ak => { const s = document.createElement('span'); s.className = 'foto-tag area'; s.textContent = areaLabel.get(ak) || ak; tags.appendChild(s); });
      if (tags.childNodes.length) info.appendChild(tags);
      top.appendChild(info);
      card.appendChild(top);

      // Reference links -> open directly in Details tab!
      const rf = p.refs || {};
      const allRefs = [].concat(rf.materials || [], rf.companies || [], rf.components || [],
        rf.tga_components || [], rf.documents || []);
      if (allRefs.length) {
        const refRow = document.createElement('div');
        refRow.className = 'pp3d-refs';
        allRefs.slice(0, 6).forEach(r => {
          const url = embedUrl(r);
          if (!url) return;
          const a = document.createElement('a');
          a.className = 'foto-ref-chip';
          a.href = url;
          a.textContent = refName.get(r) || r;
          a.onclick = e => { e.preventDefault(); Detail3d.open(url); };
          refRow.appendChild(a);
        });
        card.appendChild(refRow);
      }

      const acts = document.createElement('div');
      acts.className = 'pp3d-acts';
      const showBtn = document.createElement('button');
      showBtn.type = 'button';
      showBtn.className = 'btn btn-sm';
      showBtn.textContent = p.camera ? 'Perspektive zeigen' : 'Raum zeigen';
      showBtn.disabled = !p.camera && !(p.rooms || []).length;
      showBtn.onclick = () => showPerspective(p);
      acts.appendChild(showBtn);

      const saveBtn = document.createElement('button');
      saveBtn.type = 'button';
      saveBtn.className = 'btn2 btn-sm';
      saveBtn.textContent = p.camera ? 'Sicht aktualisieren' : '3D-Sicht speichern';
      saveBtn.title = 'Aktuelle 3D-Kameraposition auf dieses Foto übernehmen';
      saveBtn.onclick = () => saveCurrentView(p);
      acts.appendChild(saveBtn);

      if (viewpoints && viewpoints.length) {
        const vpSel = document.createElement('select');
        vpSel.className = 'pp3d-vpsel';
        vpSel.title = 'Gespeicherten Standort als Fotoperspektive übernehmen';
        vpSel.innerHTML = '<option value="">Standort…</option>'
          + viewpoints.map(v => '<option value="' + esc(v.id) + '">' + esc(v.name) + '</option>').join('');
        vpSel.onchange = () => { if (vpSel.value) { assignViewpoint(p, vpSel.value); vpSel.value = ''; } };
        acts.appendChild(vpSel);
      }

      if (p.camera) {
        const clrBtn = document.createElement('button');
        clrBtn.type = 'button';
        clrBtn.className = 'btn2 btn-sm';
        clrBtn.textContent = '× 3D';
        clrBtn.title = 'Gespeicherte 3D-Kamera entfernen';
        clrBtn.onclick = () => clearCamera(p);
        acts.appendChild(clrBtn);
      }
      card.appendChild(acts);
      wrap.appendChild(card);
    });
  }

  function renderPhotoDetail(container, p) {
    container.innerHTML = '';
    const title = p.title || (p.file || '').split('/').pop() || p.id;
    const cam = p.camera || null;
    const badgeCls = cam ? (cam.source === 'ai' ? 'ai' : 'man') : 'none';
    const badgeTxt = cam
      ? (cam.source === 'ai'
        ? ('KI' + (cam.confidence != null ? ' (' + Math.round(cam.confidence * 100) + ' %)' : ''))
        : 'Manuell')
      : 'Ohne 3D';

    // Large photo preview (click for fullscreen lightbox)
    const stage = document.createElement('div');
    stage.className = 'pd3d-stage';
    stage.title = 'Klick für Vollbild-Lightbox';
    const img = document.createElement('img');
    img.src = photoUrl(p, false);
    img.alt = title;
    stage.onclick = () => openLightbox(p);
    stage.appendChild(img);
    container.appendChild(stage);

    const body = document.createElement('div');
    body.className = 'pd3d-body';

    // Header + badge
    const head = document.createElement('div');
    head.className = 'pd3d-head';
    head.innerHTML = '<h3>' + esc(title) + '</h3>'
      + '<span class="foto-cam-badge inline ' + badgeCls + '">' + esc(badgeTxt) + '</span>';
    body.appendChild(head);

    // Quick actions
    const acts = document.createElement('div');
    acts.className = 'pd3d-acts';
    const viewBtn = document.createElement('button');
    viewBtn.type = 'button';
    viewBtn.className = 'btn btn-sm';
    viewBtn.textContent = cam ? 'Perspektive in 3D zeigen' : 'Raum zeigen';
    viewBtn.disabled = !cam && !(p.rooms || []).length;
    viewBtn.onclick = () => showPerspective(p);
    acts.appendChild(viewBtn);

    const lbBtn = document.createElement('button');
    lbBtn.type = 'button';
    lbBtn.className = 'btn2 btn-sm';
    lbBtn.textContent = 'Vollbild';
    lbBtn.onclick = () => openLightbox(p);
    acts.appendChild(lbBtn);

    const tabBtn = document.createElement('button');
    tabBtn.type = 'button';
    tabBtn.className = 'btn2 btn-sm';
    tabBtn.textContent = 'In Foto-Liste';
    tabBtn.onclick = () => selectPhoto(p.id, false);
    acts.appendChild(tabBtn);

    const editLink = document.createElement('a');
    editLink.className = 'btn2 btn-sm';
    editLink.href = '/fotos#photo=' + encodeURIComponent(p.id);
    editLink.textContent = 'Auf /fotos bearbeiten';
    acts.appendChild(editLink);
    body.appendChild(acts);

    // Comment
    if (p.comment) {
      const cDiv = document.createElement('div');
      cDiv.className = 'pd3d-comment';
      cDiv.innerHTML = esc(p.comment).replace(/\n/g, '<br>');
      body.appendChild(cDiv);
    }

    // Rooms, areas & TGA trades
    const rf = p.refs || {};
    const hasTags = (p.rooms || []).length || (p.areas || []).length || (rf.tga_trades || []).length;
    if (hasTags) {
      const sec = document.createElement('div');
      sec.innerHTML = '<div class="pd3d-sec-title">Räume &amp; Bereiche</div>';
      const tags = document.createElement('div');
      tags.className = 'foto-tags';
      (p.rooms || []).forEach(rk => {
        const s = document.createElement('span'); s.className = 'foto-tag room';
        s.textContent = roomLabel.get(rk) || rk; tags.appendChild(s);
      });
      (p.areas || []).forEach(ak => {
        const s = document.createElement('span'); s.className = 'foto-tag area';
        s.textContent = areaLabel.get(ak) || ak; tags.appendChild(s);
      });
      (rf.tga_trades || []).forEach(tk => {
        const s = document.createElement('span'); s.className = 'foto-tag trade';
        s.textContent = tradeLabel.get(tk) || tk; tags.appendChild(s);
      });
      sec.appendChild(tags);
      body.appendChild(sec);
    }

    // Catalog & TGA references (clickable -> opens catalog item in Details iframe)
    const linkRefs = [].concat(rf.materials || [], rf.companies || [], rf.components || [],
      rf.tga_components || [], rf.documents || []);
    const instRefs = rf.tga_instances || [];
    if (linkRefs.length || instRefs.length) {
      const sec = document.createElement('div');
      sec.innerHTML = '<div class="pd3d-sec-title">Verknüpfungen</div>';
      const chips = document.createElement('div');
      chips.className = 'pd3d-chips';
      linkRefs.forEach(r => {
        const url = embedUrl(r);
        if (!url) return;
        const a = document.createElement('a');
        a.className = 'foto-ref-chip';
        a.href = url;
        a.textContent = refName.get(r) || r;
        a.onclick = e => { e.preventDefault(); Detail3d.open(url); };
        chips.appendChild(a);
      });
      instRefs.forEach(r => {
        const s = document.createElement('span');
        s.className = 'foto-tag';
        s.textContent = refName.get(r) || r;
        chips.appendChild(s);
      });
      sec.appendChild(chips);
      body.appendChild(sec);
    }

    // Metadata table
    const rows = [];
    if (p.taken_at) rows.push(['Aufgenommen', esc(fmtDate(p.taken_at))]);
    if (p.file) rows.push(['Datei', '<code>' + esc(p.file) + '</code>']);
    if (p.width && p.height) {
      const sz = fmtBytes(p.size_bytes);
      rows.push(['Bildgröße', esc(p.width + ' × ' + p.height + ' px' + (sz ? (' · ' + sz) : ''))]);
    }
    if (cam) {
      const srcTxt = cam.source === 'ai'
        ? ('KI-Schätzung' + (cam.confidence != null ? ' (' + Math.round(cam.confidence * 100) + ' %)' : ''))
        : 'Manuell';
      rows.push(['3D-Kamera', esc(srcTxt)]);
      if (cam.note) rows.push(['Kamera-Notiz', esc(cam.note)]);
      if (Array.isArray(cam.pos) && cam.pos.length === 3) {
        rows.push(['Position (m)', esc(cam.pos.map(v => Number(v).toFixed(2).replace('.', ',')).join(' / '))]);
      }
    }
    if (p.added_at) rows.push(['Erfasst', esc(fmtDate(p.added_at))]);

    if (rows.length) {
      const tbl = document.createElement('table');
      tbl.className = 'pd3d-meta';
      tbl.innerHTML = rows.map(([k, v]) => '<tr><th>' + k + '</th><td>' + v + '</td></tr>').join('');
      body.appendChild(tbl);
    }

    container.appendChild(body);
    container.scrollTop = 0;
  }

  function showPhotoDetail(id, fly) {
    const p = photos.find(x => x.id === id);
    if (!p) return;
    activePhotoId = id;
    if (fly) showPerspective(p);
    else {
      if (hooks.onPhotosChanged) hooks.onPhotosChanged(photos, activePhotoId);
      render();
    }
    Detail3d.openPhoto(container => renderPhotoDetail(container, p));
  }

  function selectPhoto(id, fly) {
    const p = photos.find(x => x.id === id);
    if (!p) return;
    activePhotoId = id;
    Detail3d.setTab('photos');
    if (fly) showPerspective(p);
    else {
      if (hooks.onPhotosChanged) hooks.onPhotosChanged(photos, activePhotoId);
      render();
    }
    const card = pane && pane.querySelector('.pp3d-card[data-id="' + CSS.escape(id) + '"]');
    if (card) card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function init(cfg) {
    photos = cfg.photos || [];
    refs = cfg.refs || {};
    viewpoints = cfg.viewpoints || [];
    hooks = cfg.hooks || {};
    pane = document.getElementById('photopane3d');
    countEl = document.getElementById('photocnt3d');
    buildLookups();
    render();
  }

  function setViewpoints(vps) { viewpoints = vps || []; render(); }
  function getPhotos() { return photos; }
  function getActiveId() { return activePhotoId; }

  function onCameraMoved() {
    if (!onlyVisibleCam || !listWrapEl) return;
    if (camMoveTimer) clearTimeout(camMoveTimer);
    camMoveTimer = setTimeout(() => {
      camMoveTimer = 0;
      if (onlyVisibleCam && listWrapEl) renderList(listWrapEl);
    }, 150);
  }

  return { init, selectPhoto, showPhotoDetail, setViewpoints, getPhotos, getActiveId, onCameraMoved };
})();
