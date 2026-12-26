/* Main controller for /planung/fundament: state, editing, live plausibility check, saving and reload. */
(() => {
  const raw = JSON.parse(document.getElementById('fundamentdata').textContent || '{}');
  const st = {
    house: raw.house || { storeys: [] },
    bomFoundation: raw.bom_foundation || null,
    materials: raw.materials || {},
    assemblies: raw.assemblies || {},
    current: null,
    draft: null,
    checks: [],
    selected: { type: 'site', id: 'site' },
    editing: false,
    dirty: false,
    statusMsg: '',
    statusIsErr: false,
  };

  function clone(v) { return JSON.parse(JSON.stringify(v)); }

  function initFromHouse() {
    const f = st.house.foundation || {};
    st.current = {
      site: clone(f.site || {
        soil_type: '', frost_depth: 1.0, water_class: 'unknown', design_water_level: null,
        gok: -0.15, gok_sides: { north: -0.15, east: -0.15, south: -0.15, west: -0.15 },
        backflow_level: null, radon_zone: 'none', geotechnical_report: false, note: '',
      }),
      zones: clone(f.zones || []),
      footings: clone(f.footings || []),
    };
    st.checks = clone(f.checks || []);
  }

  function announce(msg, isErr = false) {
    st.statusMsg = msg;
    st.statusIsErr = isErr;
    const live = document.getElementById('fd-live');
    if (live) live.textContent = msg;
    const box = document.getElementById('fd-msg');
    if (box) box.innerHTML = msg ? `<div class="${isErr ? 'dk-err' : 'dk-ok'}">${msg.replace(/</g, '&lt;')}</div>` : '';
  }

  function nextId(prefix, list) {
    const ids = new Set((list || []).map(x => x.id));
    let n = (list || []).length + 1;
    while (ids.has(`${prefix}-${n}`)) n++;
    return `${prefix}-${n}`;
  }

  function cleanZoneForPayload(z) {
    const out = {
      id: z.id, name: z.name || z.id, kind: z.kind || 'base_slab',
      verification: z.verification || 'assumed', z_top: Number(z.z_top || 0),
      layers: (z.layers || []).map(l => {
        const entry = { material: l.material, thickness: Number(l.thickness || 0.1) };
        if (l.role) entry.role = l.role;
        return entry;
      }),
    };
    if (z.build_phase) out.build_phase = z.build_phase;
    if (z.note) out.note = z.note;
    if (z.storey_floor_ref) out.storey_floor_ref = z.storey_floor_ref;
    if (z.waterproofing) out.waterproofing = z.waterproofing;
    if (z.polygon && z.polygon.length > 4) out.polygon = z.polygon;
    else out.rect = z.rect || [0, 0, 2, 2];
    if (z.cutout_rects && z.cutout_rects.length) out.cutouts = z.cutout_rects;
    return out;
  }

  function cleanFootingForPayload(ft) {
    const out = {
      id: ft.id, name: ft.name || ft.id, kind: ft.kind || 'strip',
      verification: ft.verification || 'assumed', material: ft.material,
      z_top: Number(ft.z_top || -0.15), z_bottom: Number(ft.z_bottom || -1.15),
    };
    if (ft.note) out.note = ft.note;
    if (ft.polygon && ft.polygon.length > 4) out.polygon = ft.polygon;
    else out.rect = ft.rect || [0, 0, 0.5, 0.5];
    return out;
  }

  function buildPayload(includeExpected) {
    const d = st.draft;
    const payload = {
      site: d.site,
      zones: (d.zones || []).map(cleanZoneForPayload),
      footings: (d.footings || []).map(cleanFootingForPayload),
    };
    if (includeExpected) payload.expected = st.house.revision;
    return payload;
  }

  async function postJson(url, payload) {
    const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await res.json();
    return { ok: res.ok, data };
  }

  async function reloadData() {
    const [hRes, bRes] = await Promise.all([postJson('/api/house', {}), postJson('/api/bom', {})]);
    if (hRes.ok && hRes.data && hRes.data.storeys) {
      st.house = hRes.data;
      initFromHouse();
    }
    if (bRes.ok && bRes.data && bRes.data.foundation) {
      st.bomFoundation = bRes.data.foundation;
    }
  }

  function render() {
    const side = document.getElementById('fd-sidebar');
    const det = document.getElementById('fd-detail');
    if (side) side.innerHTML = FundamentPanels.renderSidebar(st);
    if (!det) return;
    det.innerHTML = FundamentPanels.renderHeader(st)
      + FundamentSvg.renderPlan(st)
      + FundamentPanels.renderSelectionCard(st)
      + FundamentPanels.renderChecks(st)
      + FundamentPanels.renderBomCard(st);
    bindEvents();
  }

  function activeZone() { return (st.draft.zones || []).find(x => x.id === st.selected.id); }
  function activeFooting() { return (st.draft.footings || []).find(x => x.id === st.selected.id); }
  function defaultConcrete() {
    if (st.materials['material:concrete-c25']) return 'material:concrete-c25';
    const found = Object.entries(st.materials).find(([, m]) => m && m.category === 'Beton');
    return found ? found[0] : (Object.keys(st.materials)[0] || '');
  }

  function bindEvents() {
    document.querySelectorAll('[data-sel-type]').forEach(el => {
      el.onclick = () => {
        st.selected = { type: el.dataset.selType, id: el.dataset.selId };
        render();
      };
    });
    const editBtn = document.getElementById('fd-edit-btn');
    if (editBtn) editBtn.onclick = () => {
      st.draft = clone(st.current);
      st.editing = true;
      st.dirty = false;
      st.statusMsg = '';
      render();
    };
    if (!st.editing) return;

    document.getElementById('fd-discard-btn').onclick = () => {
      if (!st.dirty || window.confirm('Ungesicherte Änderungen verwerfen?')) {
        st.editing = false; st.dirty = false; st.draft = null;
        st.checks = clone((st.house.foundation || {}).checks || []);
        st.statusMsg = '';
        render();
      }
    };
    document.getElementById('fd-check-btn').onclick = async () => {
      const { ok, data } = await postJson('/api/foundation/check', buildPayload(false));
      if (!ok) { announce(data.error || 'Prüfung fehlgeschlagen.', true); return; }
      st.checks = data.checks || [];
      if (data.valid) announce(`Entwurf technisch gültig (${data.zones} Zonen, ${data.footings} Fundamente, ${data.area} m²).`);
      else announce('Fehler im Entwurf: ' + (data.errors || []).join(' | '), true);
      render();
    };
    document.getElementById('fd-save-btn').onclick = async () => {
      const { ok, data } = await postJson('/api/foundation/save', buildPayload(true));
      if (!ok) { announce(data.error || 'Speichern fehlgeschlagen.', true); return; }
      st.editing = false; st.dirty = false; st.draft = null;
      await reloadData();
      announce('Fundamentdaten erfolgreich in house.json gespeichert.');
      render();
    };

    const addZ = document.getElementById('fd-add-zone');
    if (addZ) addZ.onclick = () => {
      const id = nextId('zone', st.draft.zones);
      st.draft.zones.push({
        id, name: `Neue Zone ${st.draft.zones.length + 1}`, kind: 'base_slab', verification: 'assumed',
        build_phase: '', rect: [1.0, 1.0, 3.0, 3.0], z_top: 0.0,
        layers: [{ material: defaultConcrete(), thickness: 0.2, role: 'slab' }],
        waterproofing: { present: false, kind: '', note: '' }, note: '',
      });
      st.selected = { type: 'zone', id };
      st.dirty = true; render();
    };
    const addF = document.getElementById('fd-add-footing');
    if (addF) addF.onclick = () => {
      const id = nextId('fundament', st.draft.footings);
      st.draft.footings.push({
        id, name: `Neues Fundament ${st.draft.footings.length + 1}`, kind: 'strip', verification: 'assumed',
        material: defaultConcrete(), rect: [0.0, 0.0, 2.0, 0.4], z_top: -0.2, z_bottom: -1.15, note: '',
      });
      st.selected = { type: 'footing', id };
      st.dirty = true; render();
    };

    bindSiteInputs();
    bindZoneInputs();
    bindFootingInputs();
  }

  function onVal(id, fn) {
    const el = document.getElementById(id);
    if (el) el.onchange = () => { fn(el); st.dirty = true; };
  }

  function bindSiteInputs() {
    if (st.selected.type !== 'site') return;
    const s = st.draft.site;
    onVal('fd-soil', el => { s.soil_type = el.value; });
    onVal('fd-water', el => { s.water_class = el.value; render(); });
    onVal('fd-frost', el => { const v = parseFloat(el.value); if (v > 0) { s.frost_depth = v; render(); } });
    onVal('fd-gok', el => { const v = parseFloat(el.value); if (Number.isFinite(v)) { s.gok = v; render(); } });
    onVal('fd-dwl', el => { s.design_water_level = el.value === '' ? null : parseFloat(el.value); render(); });
    onVal('fd-bfl', el => { s.backflow_level = el.value === '' ? null : parseFloat(el.value); });
    onVal('fd-radon', el => { s.radon_zone = el.value; });
    onVal('fd-georep', el => { s.geotechnical_report = el.checked; });
    onVal('fd-site-note', el => { s.note = el.value; });
    s.gok_sides = s.gok_sides || { north: s.gok, east: s.gok, south: s.gok, west: s.gok };
    [['fd-gok-n', 'north'], ['fd-gok-e', 'east'], ['fd-gok-s', 'south'], ['fd-gok-w', 'west']].forEach(([id, k]) => {
      onVal(id, el => { const v = parseFloat(el.value); if (Number.isFinite(v)) s.gok_sides[k] = v; });
    });
  }

  function bindZoneInputs() {
    if (st.selected.type !== 'zone') return;
    const z = activeZone();
    if (!z) return;
    const delBtn = document.getElementById('fd-del-zone');
    if (delBtn) delBtn.onclick = () => {
      st.draft.zones = st.draft.zones.filter(x => x.id !== z.id);
      st.selected = { type: 'site', id: 'site' };
      st.dirty = true; render();
    };
    onVal('fd-z-name', el => { z.name = el.value; render(); });
    onVal('fd-z-kind', el => { z.kind = el.value; render(); });
    onVal('fd-z-verif', el => { z.verification = el.value; render(); });
    onVal('fd-z-top', el => { const v = parseFloat(el.value); if (Number.isFinite(v)) { z.z_top = v; z.z_bottom = null; render(); } });
    onVal('fd-z-phase', el => { z.build_phase = el.value; });
    onVal('fd-z-note', el => { z.note = el.value; });
    z.waterproofing = z.waterproofing || { present: false, kind: '', note: '' };
    onVal('fd-z-wp', el => { z.waterproofing.present = el.checked; render(); });
    onVal('fd-z-wpkind', el => { z.waterproofing.kind = el.value; });
    onVal('fd-z-wpnote', el => { z.waterproofing.note = el.value; });
    [['fd-z-rx', 0], ['fd-z-ry', 1], ['fd-z-rw', 2], ['fd-z-rh', 3]].forEach(([id, idx]) => {
      onVal(id, el => {
        const v = parseFloat(el.value);
        if (!Number.isFinite(v) || (idx >= 2 && v <= 0)) return;
        z.rect = z.rect || [0, 0, 2, 2];
        z.rect[idx] = v;
        delete z.polygon;
        render();
      });
    });
    const addL = document.getElementById('fd-zlay-add');
    if (addL) addL.onclick = () => {
      z.layers = z.layers || [];
      z.layers.push({ material: defaultConcrete(), thickness: 0.1, role: '' });
      z.z_bottom = null; st.dirty = true; render();
    };
    document.querySelectorAll('.fd-zlay-mat').forEach(el => {
      el.onchange = () => { z.layers[+el.dataset.lidx].material = el.value; st.dirty = true; render(); };
    });
    document.querySelectorAll('.fd-zlay-th').forEach(el => {
      el.onchange = () => {
        const v = parseFloat(el.value) / 100;
        if (v > 0) { z.layers[+el.dataset.lidx].thickness = v; z.z_bottom = null; st.dirty = true; render(); }
      };
    });
    document.querySelectorAll('.fd-zlay-role').forEach(el => {
      el.onchange = () => { z.layers[+el.dataset.lidx].role = el.value; st.dirty = true; };
    });
    document.querySelectorAll('.fd-zlay-del').forEach(el => {
      el.onclick = () => {
        if ((z.layers || []).length <= 1) { announce('Mindestens eine Schicht pro Zone erforderlich.', true); return; }
        z.layers.splice(+el.dataset.lidx, 1);
        z.z_bottom = null; st.dirty = true; render();
      };
    });
  }

  function bindFootingInputs() {
    if (st.selected.type !== 'footing') return;
    const ft = activeFooting();
    if (!ft) return;
    const delBtn = document.getElementById('fd-del-footing');
    if (delBtn) delBtn.onclick = () => {
      st.draft.footings = st.draft.footings.filter(x => x.id !== ft.id);
      st.selected = { type: 'site', id: 'site' };
      st.dirty = true; render();
    };
    onVal('fd-f-name', el => { ft.name = el.value; render(); });
    onVal('fd-f-kind', el => { ft.kind = el.value; render(); });
    onVal('fd-f-verif', el => { ft.verification = el.value; render(); });
    onVal('fd-f-mat', el => { ft.material = el.value; });
    onVal('fd-f-top', el => { const v = parseFloat(el.value); if (Number.isFinite(v)) { ft.z_top = v; render(); } });
    onVal('fd-f-bot', el => { const v = parseFloat(el.value); if (Number.isFinite(v)) { ft.z_bottom = v; render(); } });
    onVal('fd-f-note', el => { ft.note = el.value; });
    [['fd-f-rx', 0], ['fd-f-ry', 1], ['fd-f-rw', 2], ['fd-f-rh', 3]].forEach(([id, idx]) => {
      onVal(id, el => {
        const v = parseFloat(el.value);
        if (!Number.isFinite(v) || (idx >= 2 && v <= 0)) return;
        ft.rect = ft.rect || [0, 0, 0.5, 0.5];
        ft.rect[idx] = v;
        delete ft.polygon;
        render();
      });
    });
  }

  window.addEventListener('beforeunload', ev => { if (st.dirty) { ev.preventDefault(); ev.returnValue = ''; } });
  initFromHouse();
  render();
})();
