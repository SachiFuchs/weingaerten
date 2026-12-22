/* Main controller for /decken: state, editing, snapping, validation, saving and reload. */
(() => {
  const STORAGE_TIMBER = 'weingaerten.decken.defaultTimber';
  const raw = JSON.parse(document.getElementById('deckendata').textContent || '{}');
  const st = {
    house: raw.house || { storeys: [] },
    materials: raw.materials || {},
    assemblies: raw.assemblies || {},
    storeyId: null,
    ceilingId: null,
    storey: null,
    ceiling: null,
    editing: false,
    dirty: false,
    tool: 'move',
    newAreaType: 'wood',
    activeContext: 'remainder',
    selectedBeamId: null,
    selectedOpeningId: null,
    selectedOpeningCorner: null,
    defaultTimber: '',
    tryStructureIds: new Set(),
    draft: null,
    savedWoodDraft: null,
    savedConcreteDraft: null,
    statusMsg: '',
    statusIsErr: false,
  };

  function announce(msg, isErr = false) {
    st.statusMsg = msg;
    st.statusIsErr = isErr;
    const live = document.getElementById('dk-live');
    if (live) live.textContent = msg;
    const box = document.getElementById('dk-msg');
    if (box) box.innerHTML = msg ? `<div class="${isErr ? 'dk-err' : 'dk-ok'}">${msg.replace(/</g, '&lt;')}</div>` : '';
  }

  function loadDefaultTimber() {
    const timbers = DeckenPanels.timberMaterials(st.materials);
    const saved = localStorage.getItem(STORAGE_TIMBER) || '';
    if (saved && timbers.some(([ref]) => ref === saved)) { st.defaultTimber = saved; return; }
    st.defaultTimber = timbers.length ? timbers[0][0] : '';
  }

  function saveDefaultTimber(ref) {
    st.defaultTimber = ref;
    if (ref && DeckenPanels.timberMaterials(st.materials).some(([r]) => r === ref)) {
      localStorage.setItem(STORAGE_TIMBER, ref);
    }
  }

  function selectStorey(sid, preferredCeilingId = null) {
    const storeys = st.house.storeys || [];
    st.storey = storeys.find(s => s.id === sid) || storeys[0] || null;
    st.storeyId = st.storey ? st.storey.id : null;
    const ceils = st.storey ? (st.storey.ceilings || []) : [];
    st.ceiling = (preferredCeilingId && ceils.find(c => c.id === preferredCeilingId)) || ceils[0] || null;
    st.ceilingId = st.ceiling ? st.ceiling.id : null;
    st.editing = false;
    st.dirty = false;
    st.draft = null;
    st.selectedOpeningId = null;
    st.selectedOpeningCorner = null;
    st.statusMsg = '';
  }

  function initDraft() {
    const c = st.ceiling;
    const j = c.joists;
    const beams = [];
    if (j && Array.isArray(j.beams)) {
      j.beams.forEach((b, idx) => {
        beams.push({
          id: b.id || `balken-${idx + 1}`,
          polygon: b.polygon.map(p => [...p]),
          material: b.material || j.material,
          width: b.width || j.width,
          height: b.height || j.height,
          z_offset: b.z_offset || 0,
          estimated: !!b.estimated,
          supports: b.supports ? b.supports.map(s => s ? { ...s } : null) : [null, null],
          free_ends: b.free_ends ? [...b.free_ends] : [false, false],
        });
      });
    }
    const layers = (c.layers || []).map(l => ({
      material: l.material,
      thickness: l.thickness,
      ...(l.role ? { role: l.role } : {}),
    }));
    st.draft = {
      z: c.z != null ? c.z : (st.storey.height || 2.75),
      hadJoists: !!j,
      spacing: j ? j.spacing : 0.8,
      orientation: (j && j.direction === 'south_north') ? 'transverse' : 'longitudinal',
      base_structure: c.base_structure ? { ...c.base_structure } : { type: 'existing' },
      beams,
      areas: (c.areas || []).map(a => ({ ...a, polygon: a.polygon.map(p => [...p]), beams: [...(a.beams || [])],
        concrete: a.concrete ? { ...a.concrete } : undefined, infill: a.infill ? { ...a.infill } : undefined })),
      openings: (c.openings || []).map(o => ({ ...o, polygon: o.polygon.map(p => [...p]) })),
      girders: (c.girders || []).map(g => ({ ...g, polygon: (g.footprint || g.polygon).map(p => [...p]), walls: [...g.walls] })),
      infill: c.infill_source ? { ...c.infill_source } : null,
      layers,
    };
    st.activeContext = 'remainder';
    st.selectedBeamId = beams.length ? beams[0].id : null;
    st.selectedOpeningId = null;
    st.selectedOpeningCorner = null;
    st.tool = 'move';
    st.dirty = false;
    st.savedWoodDraft = null;
    st.savedConcreteDraft = null;
    st.statusMsg = '';
    if (DeckenPanels.hasInvalid(c)) {
      announce('Gespeicherte Deckenkonstruktion enthält Fehler – bitte korrigieren.', true);
    }
  }

  function confirmDiscard() {
    if (!st.dirty) return true;
    return window.confirm('Ungesicherte Änderungen im Deckenentwurf verwerfen?');
  }

  function activeGirders() {
    const out = (st.draft.girders || []).map(g => ({
      ...g, footprint: g.polygon, z1: (st.storey.elevation || 0) + g.z_top,
    }));
    for (const s of st.storey.structure || []) {
      if (s.kind === 'beam' && st.tryStructureIds.has(s.id)) out.push(s);
    }
    return out;
  }

  function nextId(prefix, existing) {
    const ids = new Set(existing.map(x => x.id));
    let n = existing.length + 1;
    while (ids.has(`${prefix}-${n}`)) n++;
    return `${prefix}-${n}`;
  }

  function activeZ() {
    if (st.activeContext === 'remainder') return (st.storey.elevation || 0) + st.draft.z;
    const area = st.draft.areas.find(a => a.id === st.activeContext);
    return (st.storey.elevation || 0) + (area ? area.z : st.draft.z);
  }

  function revalidateContacts() {
    const zBase = (st.storey.elevation || 0) + st.draft.z;
    const girders = activeGirders();
    for (const b of st.draft.beams) {
      const r = DeckenGeo.rectFromPoly(b.polygon);
      if (!r) continue;
      const info = DeckenGeo.beamEnds(r, b.width);
      const zBeam = zBase + (b.z_offset || 0);
      for (let ei = 0; ei < 2; ei++) {
        const sup = (b.supports || [null, null])[ei];
        if (!sup) continue;
        const snap = DeckenGeo.snapEndpoint(info.ends[ei][0], info.ends[ei][1], info.axis, zBeam, st.storey.walls, girders, DeckenGeo.CONTACT_TOL);
        if (!snap || snap.support.kind !== sup.kind || snap.support.id !== sup.id) {
          b.supports[ei] = null;
        }
      }
    }
  }

  function render() {
    const side = document.getElementById('dk-sidebar');
    const det = document.getElementById('dk-detail');
    if (side) side.innerHTML = DeckenPanels.renderSidebar(st);
    if (!det) return;
    if (!st.storey || !st.ceiling) {
      det.innerHTML = '<div class="dk-card"><div class="dk-empty">Keine Decke ausgewählt. Wähle ein Geschoss mit vorhandener Decke.</div></div>';
    } else if (!st.editing) {
      det.innerHTML = DeckenPanels.renderOverview(st);
    } else {
      det.innerHTML = DeckenPanels.renderEditorTop(st) + DeckenSvg.renderPlanBlock(st) + DeckenPanels.renderEditorBottom(st);
      DeckenSvg.bindSvgEvents(st, svgApi);
    }
    bindDomEvents();
  }

  const svgApi = {
    onSelectBeam(bid) { st.selectedBeamId = bid; DeckenSvg.refreshScene(st); },
    onSelectOpening(oid) { st.selectedOpeningId = oid; st.selectedOpeningCorner = null; render(); },
    onSelectOpeningCorner(oid, ci) {
      st.selectedOpeningId = oid;
      st.selectedOpeningCorner = ci;
      DeckenSvg.refreshScene(st);
    },
    dragOpeningCorner(oid, ci, origRect, pt) {
      const o = st.draft.openings.find(x => x.id === oid);
      if (!o) return;
      const next = DeckenGeo.resizeRectCorner(origRect, ci, pt);
      o.polygon = DeckenGeo.polyFromRect(next);
      st.dirty = true;
      DeckenSvg.refreshScene(st);
    },
    dragBeam(bid, origPoly, dx, dy) {
      const b = st.draft.beams.find(x => x.id === bid);
      if (!b) return;
      b.polygon = origPoly.map(p => [p[0] + dx, p[1] + dy]);
      st.dirty = true;
      DeckenSvg.refreshScene(st);
    },
    dragBeamEnd(bid, ei, pt, fixedAxis) {
      const b = st.draft.beams.find(x => x.id === bid);
      if (!b) return;
      const r = DeckenGeo.rectFromPoly(b.polygon);
      if (!r) return;
      const info = DeckenGeo.beamEnds(r, b.width);
      const axis = fixedAxis || info.axis;
      const minLen = Math.max(0.15, (b.width || 0.1) + 0.02);
      const zBeam = (st.storey.elevation || 0) + st.draft.z + (b.z_offset || 0);
      const snap = DeckenGeo.snapEndpoint(pt[0], pt[1], axis, zBeam, st.storey.walls, activeGirders());
      const tx = snap ? snap.x : pt[0], ty = snap ? snap.y : pt[1];
      let [x, y, w, h] = r;
      if (axis === 'x') {
        const x0 = ei === 0 ? Math.min(tx, x + w - minLen) : x;
        const x1 = ei === 1 ? Math.max(tx, x + minLen) : x + w;
        b.polygon = DeckenGeo.polyFromRect([x0, y, x1 - x0, h]);
      } else {
        const y0 = ei === 0 ? Math.min(ty, y + h - minLen) : y;
        const y1 = ei === 1 ? Math.max(ty, y + minLen) : y + h;
        b.polygon = DeckenGeo.polyFromRect([x, y0, w, y1 - y0]);
      }
      b.supports = b.supports || [null, null];
      b.free_ends = b.free_ends || [false, false];
      b.supports[ei] = snap ? snap.support : null;
      if (snap) b.free_ends[ei] = false;
      st.dirty = true;
      DeckenSvg.refreshScene(st);
    },
    finishDrag() { revalidateContacts(); render(); },
    createBeam(p0, p1) {
      const mat = st.materials[st.defaultTimber];
      if (!mat || !mat.timber_stock) { announce('Bitte zuerst ein gültiges Katalogholz wählen.', true); return; }
      const stock = mat.timber_stock;
      const isRem = st.activeContext === 'remainder';
      const area = isRem ? null : st.draft.areas.find(a => a.id === st.activeContext);
      const poly = isRem ? st.ceiling.polygon : area.polygon;
      const axis = DeckenGeo.axisForOrientation(poly, isRem ? st.draft.orientation : area.orientation);
      const w = stock.width;
      let rect;
      if (axis === 'x') {
        const len = Math.min(stock.length, Math.max(0.2, Math.abs(p1[0] - p0[0])));
        const x0 = p1[0] >= p0[0] ? p0[0] : p0[0] - len;
        rect = [x0, (p0[1] + p1[1]) / 2 - w / 2, len, w];
      } else {
        const len = Math.min(stock.length, Math.max(0.2, Math.abs(p1[1] - p0[1])));
        const y0 = p1[1] >= p0[1] ? p0[1] : p0[1] - len;
        rect = [(p0[0] + p1[0]) / 2 - w / 2, y0, w, len];
      }
      const id = nextId('balken', st.draft.beams);
      const zOff = isRem ? 0 : (area.z - st.draft.z);
      st.draft.beams.push({
        id, polygon: DeckenGeo.polyFromRect(rect), material: st.defaultTimber,
        width: stock.width, height: stock.height, z_offset: zOff,
        supports: [null, null], free_ends: [false, false],
      });
      if (area) area.beams.push(id);
      st.selectedBeamId = id;
      st.dirty = true;
      announce(`Balken ${id} angelegt – Enden anschließen oder freigeben.`);
      render();
    },
    createGirder(p0, p1) {
      const mat = st.materials[st.defaultTimber];
      if (!mat || !mat.timber_stock) { announce('Bitte zuerst ein gültiges Katalogholz für den Unterzug wählen.', true); return; }
      const stock = mat.timber_stock;
      const beamAxis = DeckenGeo.axisForOrientation(st.ceiling.polygon, st.draft.orientation);
      const gAxis = beamAxis === 'x' ? 'y' : 'x';
      const zTop = st.draft.z;
      const zAbs = (st.storey.elevation || 0) + zTop;
      const s0 = DeckenGeo.snapEndpoint(p0[0], p0[1], null, zAbs, st.storey.walls, []);
      const s1 = DeckenGeo.snapEndpoint(p1[0], p1[1], null, zAbs, st.storey.walls, []);
      if (!s0 || !s1 || s0.support.id === s1.support.id) {
        announce('Unterzug benötigt zwei verschiedene Wandauflager (Einrasten bis 35 cm).', true); return;
      }
      const w = stock.width;
      const rect = gAxis === 'x'
        ? [Math.min(s0.x, s1.x), (s0.y + s1.y) / 2 - w / 2, Math.abs(s1.x - s0.x), w]
        : [(s0.x + s1.x) / 2 - w / 2, Math.min(s0.y, s1.y), w, Math.abs(s1.y - s0.y)];
      const len = gAxis === 'x' ? rect[2] : rect[3];
      if (len < 0.1 || len > stock.length + 1e-4) {
        announce('Unterzuglänge überschreitet Katalogholz-Maximallänge oder ist zu kurz.', true); return;
      }
      const orderedWalls = (gAxis === 'x' ? s0.x <= s1.x : s0.y <= s1.y)
        ? [s0.support.id, s1.support.id] : [s1.support.id, s0.support.id];
      const id = nextId('unterzug', st.draft.girders);
      st.draft.girders.push({
        id, name: `Unterzug ${st.draft.girders.length + 1}`, polygon: DeckenGeo.polyFromRect(rect),
        material: st.defaultTimber, width: stock.width, height: stock.height, z_top: zTop, walls: orderedWalls,
      });
      st.dirty = true;
      announce(`Unterzug ${id} angelegt.`);
      render();
    },
    createOpening(p0, p1) {
      const x0 = Math.min(p0[0], p1[0]), x1 = Math.max(p0[0], p1[0]);
      const y0 = Math.min(p0[1], p1[1]), y1 = Math.max(p0[1], p1[1]);
      if (x1 - x0 < 0.05 || y1 - y0 < 0.05) return;
      const id = nextId('aussparung', st.draft.openings);
      const entry = { id, polygon: DeckenGeo.polyFromRect([x0, y0, x1 - x0, y1 - y0]) };
      if (st.activeContext !== 'remainder') entry.area = st.activeContext;
      st.draft.openings.push(entry);
      st.selectedOpeningId = id;
      st.selectedOpeningCorner = null;
      st.dirty = true;
      announce(`Aussparung ${id} angelegt.`);
      render();
    },
    createArea(p0, p1) {
      const x0 = Math.min(p0[0], p1[0]), x1 = Math.max(p0[0], p1[0]);
      const y0 = Math.min(p0[1], p1[1]), y1 = Math.max(p0[1], p1[1]);
      const mag = DeckenGeo.magneticArea([x0, y0, Math.max(0.05, x1 - x0), Math.max(0.05, y1 - y0)],
        st.ceiling.polygon, st.draft.areas, st.storey.walls);
      if (!mag || !mag.valid) {
        announce((mag && mag.reason) || 'Bereich konnte nicht angelegt werden.', true); return;
      }
      const id = nextId('bereich', st.draft.areas);
      const concretes = DeckenPanels.concreteMaterials(st.materials);
      const area = {
        id, name: `Bereich ${st.draft.areas.length + 1}`, polygon: DeckenGeo.polyFromRect(mag.rect),
        type: st.newAreaType, z: st.draft.z, beams: [], spacing: 0.8, orientation: 'longitudinal',
      };
      if (st.newAreaType === 'concrete') {
        area.concrete = { material: concretes[0]?.[0] || '', thickness: 0.2 };
      }
      st.draft.areas.push(area);
      st.activeContext = id;
      st.dirty = true;
      announce(`Bereich ${area.name} angelegt.`);
      render();
    },
  };

  async function postJson(url, payload) {
    const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await res.json();
    return { ok: res.ok, data };
  }

  async function reloadHouse() {
    const { ok, data } = await postJson('/api/house', {});
    if (ok && data && data.storeys) {
      st.house = data;
      selectStorey(st.storeyId, st.ceilingId);
    }
  }

  function buildSavePayload() {
    const d = st.draft;
    const axis = DeckenGeo.axisForOrientation(st.ceiling.polygon, d.orientation);
    const direction = axis === 'x' ? 'west_east' : 'south_north';
    const defMat = st.defaultTimber || (d.beams[0]?.material) || (st.ceiling.joists?.material) || '';
    const stock = st.materials[defMat]?.timber_stock;
    const joists = (d.hadJoists || d.beams.length > 0 || d.base_structure?.type === 'wood')
      ? {
          material: defMat,
          width: stock ? stock.width : (st.ceiling.joists?.width || 0.1),
          height: stock ? stock.height : (st.ceiling.joists?.height || 0.2),
          spacing: d.spacing,
          direction,
          beams: d.beams.map(b => ({
            id: b.id, polygon: b.polygon, material: b.material, width: b.width, height: b.height,
            z_offset: b.z_offset || 0, supports: b.supports || [null, null], free_ends: b.free_ends || [false, false],
          })),
        }
      : null;
    const payload = {
      storey: st.storeyId,
      ceiling: st.ceilingId,
      expected: st.house.revision,
      joists,
      z: d.z,
      openings: d.openings,
      layers: d.layers,
      areas: d.areas.map(a => {
        const out = { id: a.id, name: a.name, polygon: a.polygon, type: a.type, z: a.z, beams: a.beams, spacing: a.spacing, orientation: a.orientation };
        if (a.type === 'concrete' && a.concrete) out.concrete = a.concrete;
        if (a.type === 'wood' && a.infill) out.infill = a.infill;
        return out;
      }),
      girders: d.girders,
      infill: d.infill || null,
      base_structure: d.base_structure && d.base_structure.type !== 'existing' ? d.base_structure : null,
    };
    return payload;
  }

  function bindDomEvents() {
    const sSel = document.getElementById('dk-storey-sel');
    if (sSel) sSel.onchange = () => { if (!confirmDiscard()) { sSel.value = st.storeyId; return; } selectStorey(sSel.value); render(); };
    document.querySelectorAll('[data-ceiling]').forEach(btn => {
      btn.onclick = () => { if (btn.dataset.ceiling === st.ceilingId || !confirmDiscard()) return; selectStorey(st.storeyId, btn.dataset.ceiling); render(); };
    });
    const flBtn = document.getElementById('dk-floor-save');
    if (flBtn) flBtn.onclick = async () => {
      const upper = DeckenPanels.nextHigherStorey(st.house, st.storey);
      const val = document.getElementById('dk-floor-sel')?.value || '';
      const floorRef = (upper && val) ? { storey: upper.id, floor: val } : null;
      const { ok, data } = await postJson('/api/ceiling/floor', {
        storey: st.storeyId, ceiling: st.ceilingId, expected: st.ceiling.floor_ref || null, floor_ref: floorRef,
      });
      if (!ok) { announce(data.error || 'Zuordnung fehlgeschlagen.', true); return; }
      st.ceiling.floor_ref = data.floor_ref || null;
      announce('Fußbodenzuordnung gespeichert.');
      if (!st.editing) { await reloadHouse(); render(); }
    };
    const editBtn = document.getElementById('dk-edit-btn');
    if (editBtn) editBtn.onclick = () => { initDraft(); st.editing = true; render(); };
    if (!st.editing) return;

    document.getElementById('dk-discard-btn').onclick = () => { if (confirmDiscard()) { st.editing = false; st.dirty = false; render(); } };
    document.getElementById('dk-check-btn').onclick = async () => {
      const { ok, data } = await postJson('/api/ceiling/check', {
        storey: st.storeyId, ceiling: st.ceilingId,
        areas: st.draft.areas, beams: st.draft.beams, openings: st.draft.openings,
      });
      if (!ok) { announce(data.error || 'Prüfung fehlgeschlagen.', true); return; }
      if (data.valid) announce(`Keine Konflikte: Nettofläche ${data.area_net} m², Restfläche ${data.area_remainder} m² (ersetzt keine Statik).`);
      else announce('Konflikte: ' + (data.errors || []).join(' | '), true);
    };
    document.getElementById('dk-save-btn').onclick = async () => {
      const { ok, data } = await postJson('/api/ceiling/joists', buildSavePayload());
      if (!ok) { announce(data.error || 'Speichern fehlgeschlagen.', true); return; }
      st.dirty = false;
      await reloadHouse();
      announce('Decke erfolgreich gespeichert.');
      render();
    };
    document.querySelectorAll('[data-tool]').forEach(b => { b.onclick = () => { st.tool = b.dataset.tool; render(); }; });
    const nat = document.getElementById('dk-new-area-type');
    if (nat) nat.onchange = () => { st.newAreaType = nat.value; };
    document.getElementById('dk-del-beam').onclick = () => {
      if (!st.selectedBeamId) { announce('Bitte zuerst einen Balken im Grundriss auswählen.', true); return; }
      const bid = st.selectedBeamId;
      st.draft.beams = st.draft.beams.filter(b => b.id !== bid);
      for (const a of st.draft.areas) a.beams = (a.beams || []).filter(id => id !== bid);
      st.selectedBeamId = null;
      st.dirty = true;
      announce(`Balken ${bid} entfernt.`);
      render();
    };
    const modeSel = document.getElementById('dk-mode-sel');
    if (modeSel) modeSel.onchange = () => {
      const val = modeSel.value;
      const concretes = DeckenPanels.concreteMaterials(st.materials);
      if (st.activeContext === 'remainder') {
        if (st.draft.base_structure?.type === 'concrete') st.savedConcreteDraft = { ...st.draft.base_structure };
        if (val === 'concrete') st.draft.base_structure = st.savedConcreteDraft || { type: 'concrete', material: concretes[0]?.[0] || '', thickness: 0.2 };
        else st.draft.base_structure = { type: val };
      } else {
        const area = st.draft.areas.find(a => a.id === st.activeContext);
        if (area) {
          area.type = val;
          if (val === 'concrete') { area.concrete = area.concrete || { material: concretes[0]?.[0] || '', thickness: 0.2 }; area.infill = undefined; }
          else { area.concrete = undefined; }
        }
      }
      st.dirty = true; render();
    };
    const zIn = document.getElementById('dk-z-val');
    if (zIn) zIn.onchange = () => {
      const v = parseFloat(zIn.value);
      if (!Number.isFinite(v)) return;
      if (st.activeContext === 'remainder') st.draft.z = v;
      else { const a = st.draft.areas.find(x => x.id === st.activeContext); if (a) a.z = v; }
      st.dirty = true;
    };
    const dt = document.getElementById('dk-def-timber');
    if (dt) dt.onchange = () => saveDefaultTimber(dt.value);
    const sp = document.getElementById('dk-spacing');
    if (sp) sp.onchange = () => {
      const v = parseFloat(sp.value) / 100;
      if (!(v > 0)) return;
      if (st.activeContext === 'remainder') st.draft.spacing = v;
      else { const a = st.draft.areas.find(x => x.id === st.activeContext); if (a) a.spacing = v; }
      st.dirty = true;
    };
    const ori = document.getElementById('dk-orient');
    if (ori) ori.onchange = () => {
      if (st.activeContext === 'remainder') st.draft.orientation = ori.value;
      else { const a = st.draft.areas.find(x => x.id === st.activeContext); if (a) a.orientation = ori.value; }
      st.dirty = true;
    };
    const cm = document.getElementById('dk-conc-mat');
    if (cm) cm.onchange = () => {
      if (st.activeContext === 'remainder') st.draft.base_structure.material = cm.value;
      else { const a = st.draft.areas.find(x => x.id === st.activeContext); if (a && a.concrete) a.concrete.material = cm.value; }
      st.dirty = true;
    };
    const ct = document.getElementById('dk-conc-th');
    if (ct) ct.onchange = () => {
      const v = parseFloat(ct.value) / 100;
      if (!(v > 0)) return;
      if (st.activeContext === 'remainder') st.draft.base_structure.thickness = v;
      else { const a = st.draft.areas.find(x => x.id === st.activeContext); if (a && a.concrete) a.concrete.thickness = v; }
      st.dirty = true;
    };
    const infOn = document.getElementById('dk-infill-on');
    if (infOn) infOn.onchange = () => {
      const mats = Object.keys(st.materials);
      const val = infOn.checked ? { boards: mats[0] || '', fill: mats[0] || '', board_thickness: 0.02, thickness: 0.05 } : null;
      if (st.activeContext === 'remainder') st.draft.infill = val;
      else { const a = st.draft.areas.find(x => x.id === st.activeContext); if (a) a.infill = val || undefined; }
      st.dirty = true; render();
    };
    for (const [id, key, scale] of [['dk-inf-boards','boards',1],['dk-inf-fill','fill',1],['dk-inf-bt','board_thickness',0.01],['dk-inf-ft','thickness',0.01]]) {
      const el = document.getElementById(id);
      if (el) el.onchange = () => {
        const target = st.activeContext === 'remainder' ? st.draft.infill : st.draft.areas.find(x => x.id === st.activeContext)?.infill;
        if (!target) return;
        target[key] = scale === 1 ? el.value : parseFloat(el.value) * scale;
        st.dirty = true;
      };
    }
    document.querySelectorAll('[data-ctx]').forEach(b => { b.onclick = () => { st.activeContext = b.dataset.ctx; st.selectedBeamId = null; render(); }; });
    document.querySelectorAll('[data-del-area]').forEach(b => {
      b.onclick = () => {
        const aid = b.dataset.delArea;
        st.draft.areas = st.draft.areas.filter(a => a.id !== aid);
        if (st.activeContext === aid) st.activeContext = 'remainder';
        st.dirty = true; render();
      };
    });
    document.querySelectorAll('[data-del-girder]').forEach(b => {
      b.onclick = () => {
        const gid = b.dataset.delGirder;
        st.draft.girders = st.draft.girders.filter(g => g.id !== gid);
        for (const bm of st.draft.beams) {
          if (bm.supports) bm.supports = bm.supports.map(s => (s && s.kind === 'girder' && s.id === gid) ? null : s);
        }
        st.dirty = true; render();
      };
    });
    document.querySelectorAll('.dk-girder-mat').forEach(sel => {
      sel.onchange = () => {
        const g = st.draft.girders[+sel.dataset.gidx];
        const m = st.materials[sel.value];
        if (g && m?.timber_stock) { g.material = sel.value; g.width = m.timber_stock.width; g.height = m.timber_stock.height; st.dirty = true; }
      };
    });
    document.querySelectorAll('[data-sel-opening]').forEach(el => {
      el.onclick = () => { st.selectedOpeningId = el.dataset.selOpening; st.selectedOpeningCorner = null; render(); };
    });
    document.querySelectorAll('[data-del-opening]').forEach(b => {
      b.onclick = () => {
        const oid = b.dataset.delOpening;
        st.draft.openings = st.draft.openings.filter(o => o.id !== oid);
        if (st.selectedOpeningId === oid) { st.selectedOpeningId = null; st.selectedOpeningCorner = null; }
        st.dirty = true; render();
      };
    });
    document.querySelectorAll('.dk-free-cb').forEach(cb => {
      cb.onchange = () => {
        const b = st.draft.beams.find(x => x.id === cb.dataset.bid);
        const ei = +cb.dataset.end;
        if (!b) return;
        b.free_ends = b.free_ends || [false, false];
        b.supports = b.supports || [null, null];
        b.free_ends[ei] = cb.checked;
        if (cb.checked) b.supports[ei] = null;
        st.dirty = true; render();
      };
    });
    document.querySelectorAll('.dk-beam-mat').forEach(sel => {
      sel.onchange = () => {
        const b = st.draft.beams.find(x => x.id === sel.dataset.bid);
        const m = st.materials[sel.value];
        if (b && m?.timber_stock) {
          b.material = sel.value; b.width = m.timber_stock.width; b.height = m.timber_stock.height;
          saveDefaultTimber(sel.value);
          st.dirty = true; render();
        }
      };
    });
    document.querySelectorAll('.dk-lay-mat').forEach(el => { el.onchange = () => { st.draft.layers[+el.dataset.lidx].material = el.value; st.dirty = true; }; });
    document.querySelectorAll('.dk-lay-th').forEach(el => { el.onchange = () => { const v = parseFloat(el.value) / 100; if (v > 0) { st.draft.layers[+el.dataset.lidx].thickness = v; st.dirty = true; } }; });
    document.querySelectorAll('.dk-lay-role').forEach(el => {
      el.onchange = () => {
        const l = st.draft.layers[+el.dataset.lidx];
        if (el.value) l.role = el.value; else delete l.role;
        st.dirty = true;
      };
    });
    document.querySelectorAll('.dk-try-struct').forEach(cb => {
      cb.onchange = () => {
        if (cb.checked) st.tryStructureIds.add(cb.dataset.sid);
        else st.tryStructureIds.delete(cb.dataset.sid);
        render();
      };
    });
  }

  window.addEventListener('beforeunload', ev => { if (st.dirty) { ev.preventDefault(); ev.returnValue = ''; } });
  loadDefaultTimber();
  selectStorey(raw.initial_storey);
  render();
})();
