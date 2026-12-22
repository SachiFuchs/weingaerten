/* Overview and editor panels (Bildschirmvorlagen 1 & 3) for /decken. */
const DeckenPanels = (() => {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num = (v, d = 2) => Number(v || 0).toFixed(d).replace('.', ',');
  const cm = v => `${num((v || 0) * 100, 1)} cm`;

  function timberMaterials(materials) {
    return Object.entries(materials || {})
      .filter(([, m]) => m && m.timber_stock && m.timber_stock.width > 0 && m.timber_stock.height > 0 && m.timber_stock.length > 0)
      .sort((a, b) => (a[1].name || a[0]).localeCompare(b[1].name || b[0], 'de'));
  }

  function concreteMaterials(materials) {
    return Object.entries(materials || {})
      .filter(([, m]) => m && m.category === 'Beton')
      .sort((a, b) => (a[1].name || a[0]).localeCompare(b[1].name || b[0], 'de'));
  }

  function allMaterials(materials) {
    return Object.entries(materials || {})
      .sort((a, b) => (a[1].name || a[0]).localeCompare(b[1].name || b[0], 'de'));
  }

  function nextHigherStorey(house, storey) {
    const elev = +(storey.elevation || 0);
    const higher = (house.storeys || []).filter(s => +(s.elevation || 0) > elev + 0.001);
    if (!higher.length) return null;
    const minE = Math.min(...higher.map(s => +(s.elevation || 0)));
    const matches = higher.filter(s => Math.abs(+(s.elevation || 0) - minE) <= 0.001);
    return matches.length === 1 ? matches[0] : null;
  }

  function renderSidebar(st) {
    const storeys = st.house.storeys || [];
    if (!storeys.length) return '<div class="dk-empty">Keine Geschosse im Modell vorhanden.</div>';
    const opts = storeys.map(s => `<option value="${esc(s.id)}"${s.id === st.storeyId ? ' selected' : ''}>${esc(s.name || s.id)}</option>`).join('');
    const ceils = st.storey ? (st.storey.ceilings || []) : [];
    const cards = ceils.length ? ceils.map(c => {
      const active = c.id === st.ceilingId ? ' on' : '';
      const asmName = (st.assemblies[c.assembly] || {}).name || c.assembly;
      return `<button type="button" class="dk-item${active}" data-ceiling="${esc(c.id)}">
        <div class="dk-item-name">${esc(c.name || c.id)}</div>
        <div class="dk-item-meta">${num(c.area)} m² · ${esc(asmName)}</div>
      </button>`;
    }).join('') : '<div class="dk-empty">In diesem Geschoss sind keine Decken angelegt.</div>';
    return `<label class="dk-field"><span>Geschoss</span><select id="dk-storey-sel">${opts}</select></label>
      <div class="dk-side-head"><span>Decken in diesem Geschoss</span><span class="dk-badge">${ceils.length}</span></div>
      <div class="dk-list">${cards}</div>`;
  }

  function renderFloorAssign(st) {
    const upper = nextHigherStorey(st.house, st.storey);
    const fref = st.ceiling.floor_ref || null;
    if (!upper) {
      return `<div class="dk-subbox"><h4>Bodenaufbau · Obergeschoss</h4>
        <p class="note">Kein eindeutig nächsthöheres Geschoss vorhanden – Zuordnung bleibt leer.</p></div>`;
    }
    const floors = upper.floors || [];
    if (!floors.length) {
      return `<div class="dk-subbox"><h4>Bodenaufbau · ${esc(upper.name || upper.id)}</h4>
        <p class="note">${esc(st.storey.name || st.storey.id)} → ${esc(upper.name || upper.id)}: Kein Fußboden im oberen Geschoss vorhanden.</p></div>`;
    }
    const curVal = fref && fref.storey === upper.id ? fref.floor : '';
    const opts = ['<option value="">Nicht zugeordnet</option>']
      .concat(floors.map(f => `<option value="${esc(f.id)}"${f.id === curVal ? ' selected' : ''}>${esc(f.name || f.id)} (${num(f.area)} m²)</option>`)).join('');
    return `<div class="dk-subbox">
      <h4>Bodenaufbau · ${esc(upper.name || upper.id)}</h4>
      <p class="note">${esc(st.storey.name || st.storey.id)} → ${esc(upper.name || upper.id)}; Zuordnung unabhängig vom Deckenentwurf</p>
      <div class="dk-row">
        <select id="dk-floor-sel" aria-label="Fußboden im oberen Geschoss">${opts}</select>
        <button type="button" class="btn2" id="dk-floor-save">Zuordnung speichern</button>
      </div>
    </div>`;
  }

  function renderOverview(st) {
    const c = st.ceiling;
    const asmName = (st.assemblies[c.assembly] || {}).name || c.assembly;
    const invalidBanner = hasInvalid(c)
      ? '<div class="dk-err">Achtung: Diese Decke enthält ungültige gespeicherte Konstruktionsdaten. Bitte prüfen und korrigieren.</div>' : '';
    const joistsTxt = c.joists ? `${c.joists.count} Balken · ${num(c.joists.length)} m · ${num(c.joists.volume, 3)} m³` : 'Keine Balkenlage';
    const concTxt = (c.concrete_areas || []).length
      ? `${c.concrete_areas.length} Betonfläche(n) · ${num(c.concrete_areas.reduce((s, x) => s + x.volume, 0), 3)} m³` : 'Kein Beton';
    const girderTxt = (c.girders || []).length ? `${c.girders.length} deckeneigene(r) Unterzug/Unterzüge` : 'Keine deckeneigenen Unterzüge';
    const structList = (st.storey.structure || []).filter(s => s.kind === 'beam');
    const structHtml = structList.length
      ? `<ul>${structList.map(s => `<li>${esc(s.name || s.id)} · ${cm(s.width)} × ${cm(s.height)} · OK ${num(s.z1)} m</li>`).join('')}</ul>`
      : '<p class="note">Keine vorhandenen Tragwerksbalken in diesem Geschoss.</p>';
    const layerRows = (c.layers || []).map((l, i) => {
      const mname = (st.materials[l.material] || {}).name || l.material;
      return `<tr><td>${i + 1}</td><td>${esc(mname)}</td><td>${cm(l.thickness)}</td><td>${esc(l.role || 'unbestimmt')}</td><td class="n">${num(l.volume, 3)} m³</td></tr>`;
    }).join('');
    return `${invalidBanner}
      <div class="dk-card">
        <div class="dk-head">
          <div><h2>${esc(c.name || c.id)}</h2>
            <p class="note">${esc(st.storey.name || st.storey.id)} · ${esc(asmName)} · Nettofläche ${num(c.area)} m² · UK ${num(c.z_bottom)} m / OK ${num(c.z_top)} m</p></div>
          <button type="button" class="btn" id="dk-edit-btn">Decke bearbeiten</button>
        </div>
        <div id="dk-msg">${st.statusMsg ? `<div class="${st.statusIsErr ? 'dk-err' : 'dk-ok'}">${esc(st.statusMsg)}</div>` : ''}</div>
        ${renderFloorAssign(st)}
        <div class="dk-grid2">
          <div class="dk-subbox"><h4>Tragwerk</h4>
            <p>${esc(joistsTxt)}</p><p>${esc(concTxt)}</p><p>${esc(girderTxt)}</p></div>
          <div class="dk-subbox"><h4>Vorhandene Tragwerksbalken</h4>${structHtml}</div>
        </div>
        <div class="dk-subbox"><h4>Deckenschichten</h4>
          <table><tr><th>#</th><th>Material</th><th>Dicke</th><th>Rolle</th><th class="n">Volumen</th></tr>${layerRows}</table>
        </div>
        ${renderSchematicSection(st, c.layers, (c.base_structure || {}).type || 'existing')}
      </div>`;
  }

  function renderEditorTop(st) {
    const d = st.draft;
    const isRem = st.activeContext === 'remainder';
    const area = isRem ? null : (d.areas || []).find(a => a.id === st.activeContext);
    const ctxTitle = isRem ? 'Tragwerk · Bestand (nicht zugeordnet)' : `Tragwerk · Bereich „${esc(area.name)}“`;
    const mode = isRem ? (d.base_structure?.type || 'existing') : area.type;
    const zVal = isRem ? d.z : area.z;
    const timbers = timberMaterials(st.materials);
    const concretes = concreteMaterials(st.materials);
    const mats = allMaterials(st.materials);

    let modeHtml = '';
    if (mode === 'concrete') {
      const curMat = isRem ? (d.base_structure?.material || (concretes[0]?.[0] || '')) : (area.concrete?.material || (concretes[0]?.[0] || ''));
      const curTh = isRem ? (d.base_structure?.thickness || 0.2) : (area.concrete?.thickness || 0.2);
      const cOpts = concretes.map(([ref, m]) => `<option value="${esc(ref)}"${ref === curMat ? ' selected' : ''}>${esc(m.name || ref)}</option>`).join('');
      modeHtml = `<div class="dk-grid2">
        <label class="dk-field"><span>Betonmaterial</span><select id="dk-conc-mat">${cOpts}</select></label>
        <label class="dk-field"><span>Plattendicke (cm)</span><input type="number" step="0.5" min="1" id="dk-conc-th" value="${(curTh * 100).toFixed(1)}"></label>
      </div>`;
    } else {
      const tOpts = ['<option value="">Katalogholz wählen …</option>']
        .concat(timbers.map(([ref, m]) => {
          const s = m.timber_stock;
          return `<option value="${esc(ref)}"${ref === st.defaultTimber ? ' selected' : ''}>${esc(m.name || ref)} (${(s.width*100).toFixed(0)}×${(s.height*100).toFixed(0)} cm, max ${s.length} m)</option>`;
        })).join('');
      const spCm = ((isRem ? d.spacing : area.spacing) * 100).toFixed(1);
      const ori = isRem ? d.orientation : area.orientation;
      const inf = isRem ? d.infill : area.infill;
      const infOn = !!inf;
      const mOpts = sel => mats.map(([ref, m]) => `<option value="${esc(ref)}"${ref === sel ? ' selected' : ''}>${esc(m.name || ref)}</option>`).join('');
      modeHtml = `<div class="dk-grid3">
          <label class="dk-field"><span>Katalogholz für neue Balken und Unterzüge</span><select id="dk-def-timber">${tOpts}</select></label>
          <label class="dk-field"><span>Soll-Achsabstand (cm)</span><input type="number" step="1" min="5" id="dk-spacing" value="${spCm}"></label>
          <label class="dk-field"><span>Balkenrichtung</span>
            <select id="dk-orient">
              <option value="longitudinal"${ori === 'longitudinal' ? ' selected' : ''}>Längs · entlang längerer Deckenachse</option>
              <option value="transverse"${ori === 'transverse' ? ' selected' : ''}>Quer · entlang kürzerer Deckenachse</option>
            </select>
          </label>
        </div>
        <div class="dk-subbox">
          <h4>Gefachfüllung · Einschub (Fehlboden)</h4>
          <label class="dk-inline"><input type="checkbox" id="dk-infill-on"${infOn ? ' checked' : ''}> Einschub mit Schüttung</label>
          ${infOn ? `<div class="dk-grid4" style="margin-top:.5rem">
            <label class="dk-field"><span>Brettermaterial</span><select id="dk-inf-boards">${mOpts(inf.boards)}</select></label>
            <label class="dk-field"><span>Schüttmaterial</span><select id="dk-inf-fill">${mOpts(inf.fill)}</select></label>
            <label class="dk-field"><span>Brettdicke (cm)</span><input type="number" step="0.5" min="0.5" id="dk-inf-bt" value="${(inf.board_thickness * 100).toFixed(1)}"></label>
            <label class="dk-field"><span>Schütthöhe (cm)</span><input type="number" step="0.5" min="0.5" id="dk-inf-ft" value="${(inf.thickness * 100).toFixed(1)}"></label>
          </div>` : ''}
          <p class="note" style="margin-top:.35rem">Hinweis: Einschubbretter liegen auf seitlichen Leisten (werden nicht automatisch erfasst). Mögliche Schadstoffe in Bestandsschüttungen fachlich prüfen.</p>
        </div>`;
    }

    const modeOpts = isRem
      ? `<option value="existing"${mode === 'existing' ? ' selected' : ''}>Unbestimmter Bestand</option>
         <option value="wood"${mode === 'wood' ? ' selected' : ''}>Holzbalkendecke</option>
         <option value="concrete"${mode === 'concrete' ? ' selected' : ''}>Betondecke</option>`
      : `<option value="wood"${mode === 'wood' ? ' selected' : ''}>Holzbalkendecke</option>
         <option value="concrete"${mode === 'concrete' ? ' selected' : ''}>Betondecke</option>`;

    return `<div class="dk-card">
      <div class="dk-head">
        <h2>Editor · ${esc(st.ceiling.name || st.ceiling.id)}</h2>
        <div class="dk-actions">
          <button type="button" class="btn2" id="dk-check-btn">Konflikte prüfen</button>
          <button type="button" class="btn" id="dk-save-btn">Decke speichern</button>
          <button type="button" class="btn2" id="dk-discard-btn">Entwurf verwerfen</button>
        </div>
      </div>
      <div class="dk-hint" role="note">
        <strong>Speicherung:</strong> Bereiche, Tragwerk, Unterzüge, Gefachfüllung, Höhe, Schichten und Aussparungen werden gespeichert. Geometrieprüfung ersetzt keinen statischen Nachweis.
      </div>
      <div id="dk-msg">${st.statusMsg ? `<div class="${st.statusIsErr ? 'dk-err' : 'dk-ok'}">${esc(st.statusMsg)}</div>` : ''}</div>
      ${renderFloorAssign(st)}
      <div class="dk-subbox">
        <h4>${ctxTitle}</h4>
        <div class="dk-grid2">
          <label class="dk-field"><span>Tragwerksart</span><select id="dk-mode-sel">${modeOpts}</select></label>
          <label class="dk-field"><span>Bezugshöhe (m)</span><input type="number" step="0.01" id="dk-z-val" value="${Number(zVal).toFixed(3)}"></label>
        </div>
        ${modeHtml}
        <p class="note" style="margin-top:.4rem">Bestandsfläche ${num(st.ceiling.area_remainder ?? st.ceiling.area)} m² · bestehende Schacht-/Aussparungsfläche ${num(st.ceiling.cutout_area || 0)} m²</p>
      </div>
    </div>`;
  }

  function renderEditorBottom(st) {
    const d = st.draft;
    const timbers = timberMaterials(st.materials);
    const mats = allMaterials(st.materials);
    const areaTabs = `<button type="button" class="btn2 dk-tab${st.activeContext === 'remainder' ? ' on' : ''}" data-ctx="remainder">Bestand (nicht zugeordnet)</button>`
      + (d.areas || []).map(a => `<span class="dk-tab-wrap">
          <button type="button" class="btn2 dk-tab${st.activeContext === a.id ? ' on' : ''}" data-ctx="${esc(a.id)}">${esc(a.name)} (${a.type === 'concrete' ? 'Beton' : 'Holz'})</button>
          <button type="button" class="btn2 dk-x" data-del-area="${esc(a.id)}" title="Bereich entfernen">×</button>
        </span>`).join('');

    const wallRows = (st.storey.walls || []).map(w => {
      const asmName = (st.assemblies[w.assembly] || {}).name || w.assembly;
      return `<div class="dk-list-row"><span><strong>${esc(w.name || w.id)}</strong> · ${esc(asmName)} · ${num(w.ref_length)} m · ${cm(w.thickness)}</span>
        <span class="note">Auflager möglich · Tragfähigkeit ungeprüft</span></div>`;
    }).join('');

    const girderRows = (d.girders || []).length ? d.girders.map((g, i) => {
      const opts = timbers.map(([ref, m]) => `<option value="${esc(ref)}"${ref === g.material ? ' selected' : ''}>${esc(m.name || ref)}</option>`).join('');
      return `<div class="dk-list-row"><span><strong>${esc(g.name || g.id)}</strong> (${g.walls.join(' ↔ ')}, OK ${num(g.z_top)} m)</span>
        <span class="dk-row"><select class="dk-girder-mat" data-gidx="${i}">${opts}</select>
        <button type="button" class="btn2" data-del-girder="${esc(g.id)}">Entfernen</button></span></div>`;
    }).join('') : '<p class="note">Keine neuen Unterzüge im Entwurf.</p>';

    const openRows = (d.openings || []).length ? d.openings.map(o => {
      const selO = st.selectedOpeningId === o.id;
      const r = DeckenGeo.rectFromPoly(o.polygon);
      const dimsTxt = r ? ` · ${num(r[2])} × ${num(r[3])} m` : '';
      let cornerTxt = '';
      if (selO && r && st.selectedOpeningCorner != null) {
        const [x0, y0, w, h] = r;
        const corners = [[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]];
        const c = corners[st.selectedOpeningCorner];
        if (c) cornerTxt = ` · Eckpunkt ${st.selectedOpeningCorner + 1}: ${num(c[0])} / ${num(c[1])} m`;
      }
      return `<div class="dk-list-row${selO ? ' on' : ''}"><span class="dk-opening-hit" data-sel-opening="${esc(o.id)}"><strong>${esc(o.id)}</strong>${dimsTxt}${cornerTxt}</span>
       <button type="button" class="btn2" data-del-opening="${esc(o.id)}">Entfernen</button></div>`;
    }).join('') : '<p class="note">Keine neuen Aussparungen im Entwurf.</p>';

    const ctxBeams = st.activeContext === 'remainder'
      ? (d.beams || []).filter(b => !DeckenSvg.areaOfBeam(d, b.id))
      : (d.beams || []).filter(b => ((d.areas || []).find(a => a.id === st.activeContext)?.beams || []).includes(b.id));

    const beamRows = ctxBeams.length ? ctxBeams.map(b => {
      const sup = b.supports || [null, null];
      const free = b.free_ends || [false, false];
      const endTxt = i => sup[i]
        ? `<span class="dk-st-green">Grün · an ${sup[i].kind === 'wall' ? 'Wand' : 'Unterzug'} ${esc(sup[i].id)}</span>`
        : (free[i] ? '<span class="dk-st-blue">Blau · als frei freigegeben</span>'
                   : '<span class="dk-st-red">Rot · nicht verbunden (unzulässig)</span>');
      const curMat = st.materials[b.material];
      const curInTimbers = timbers.some(([ref]) => ref === b.material);
      const tOpts = (!curInTimbers ? `<option value="${esc(b.material)}" selected>Bestand: ${esc(curMat?.name || b.material)} (${(b.width*100).toFixed(0)}×${(b.height*100).toFixed(0)} cm)</option>` : '')
        + timbers.map(([ref, m]) => `<option value="${esc(ref)}"${ref === b.material ? ' selected' : ''}>${esc(m.name || ref)} (${(m.timber_stock.width*100).toFixed(0)}×${(m.timber_stock.height*100).toFixed(0)} cm)</option>`).join('');
      return `<div class="dk-beam-card${st.selectedBeamId === b.id ? ' on' : ''}" data-beam-card="${esc(b.id)}">
        <div class="dk-row"><strong>${esc(b.id)}</strong>
          <label class="dk-inline">Material / Querschnitt <select class="dk-beam-mat" data-bid="${esc(b.id)}">${tOpts}</select></label></div>
        <div class="dk-grid2" style="margin-top:.3rem">
          <div>Ende 1: ${endTxt(0)}<br><label class="dk-inline"><input type="checkbox" class="dk-free-cb" data-bid="${esc(b.id)}" data-end="0"${free[0] ? ' checked' : ''}> Ende 1 als frei zulässig markieren</label></div>
          <div>Ende 2: ${endTxt(1)}<br><label class="dk-inline"><input type="checkbox" class="dk-free-cb" data-bid="${esc(b.id)}" data-end="1"${free[1] ? ' checked' : ''}> Ende 2 als frei zulässig markieren</label></div>
        </div>
      </div>`;
    }).join('') : '<p class="note">Keine Balken im aktiven Kontext.</p>';

    const layerRows = (d.layers || []).map((l, i) => {
      const mOpts = mats.map(([ref, m]) => `<option value="${esc(ref)}"${ref === l.material ? ' selected' : ''}>${esc(m.name || ref)}</option>`).join('');
      return `<tr><td>${i + 1}</td>
        <td><select class="dk-lay-mat" data-lidx="${i}">${mOpts}</select></td>
        <td><input type="number" class="dk-lay-th" data-lidx="${i}" step="0.1" min="0.1" value="${(l.thickness * 100).toFixed(1)}" style="width:80px"> cm</td>
        <td><select class="dk-lay-role" data-lidx="${i}">
          <option value=""${!l.role ? ' selected' : ''}>unbestimmt</option>
          <option value="lining"${l.role === 'lining' ? ' selected' : ''}>Bekleidung (lining)</option>
          <option value="structure"${l.role === 'structure' ? ' selected' : ''}>Tragwerk (structure)</option>
        </select></td></tr>`;
    }).join('');

    const structBeams = (st.storey.structure || []).filter(s => s.kind === 'beam');
    const tryStructHtml = structBeams.length ? structBeams.map(s =>
      `<label class="dk-list-row"><span><input type="checkbox" class="dk-try-struct" data-sid="${esc(s.id)}"${st.tryStructureIds.has(s.id) ? ' checked' : ''}> ${esc(s.name || s.id)} (${cm(s.width)}×${cm(s.height)}, OK ${num(s.z1)} m)</span><span class="note">keine neuen Mengen</span></label>`
    ).join('') : '<p class="note">Keine weiteren Tragwerksbalken in diesem Geschoss.</p>';

    return `<div class="dk-card">
        <h4>Deckenbereiche im Entwurf</h4>
        <div class="dk-tabs">${areaTabs}</div>
        <p class="note" style="margin-top:.35rem">30-cm-Wandmagnetismus: grüne Kanten liegen lückenlos an Wänden, rote Kanten sind unvollständig. Bereiche dürfen sich nicht flächig überlappen; Bestandsbalken anderer Bereiche bleiben gestrichelt erhalten.</p>
      </div>
      <div class="dk-card"><h4>Auflagerwände · ${esc(st.storey.name || st.storey.id)} (Geschoss unter der Decke)</h4>
        <div class="dk-scroll">${wallRows || '<p class="note">Keine Wände vorhanden.</p>'}</div></div>
      <div class="dk-card"><h4>Unterzüge · Entwurf für diese Decke</h4>${girderRows}</div>
      <div class="dk-card"><h4>Neue Aussparungen</h4>${openRows}</div>
      <div class="dk-card"><h4>Balkenenden · Auflagerkontakte</h4><div class="dk-scroll">${beamRows}</div></div>
      <div class="dk-card"><h4>Deckenaufbau · Bestand (lokal)</h4>
        <table><tr><th>#</th><th>Material</th><th>Dicke</th><th>Rolle</th></tr>${layerRows}</table></div>
      <div class="dk-card">${renderSchematicSection(st, d.layers, d.base_structure?.type || 'existing')}</div>
      <div class="dk-card"><h4>Weitere Tragwerksbalken · Zuordnung ausprobieren</h4>${tryStructHtml}</div>`;
  }

  function renderSchematicSection(st, layers, structType) {
    const structLabel = structType === 'concrete' ? 'Betonplatte' : (structType === 'wood' ? 'Holzbalkenlage' : 'Bestandstragwerk');
    const structCol = structType === 'concrete' ? '#94a3b8' : '#b78651';
    return `<h4>Schnitt · schematisch</h4>
      <svg viewBox="0 0 420 110" style="width:100%;max-width:460px;height:auto;border:1px solid #e2e8f0;background:#fff">
        <rect x="20" y="10" width="380" height="22" fill="#e2e8f0" stroke="#64748b"/>
        <text x="210" y="25" text-anchor="middle" font-size="11" fill="#1e293b">Fußbodenaufbau (oberes Geschoss · getrennt)</text>
        <rect x="20" y="34" width="380" height="32" fill="${structCol}" fill-opacity="0.7" stroke="#475569"/>
        <text x="210" y="54" text-anchor="middle" font-size="11" fill="#0f172a">${esc(structLabel)}</text>
        <rect x="20" y="68" width="380" height="24" fill="#f8fafc" stroke="#64748b"/>
        <text x="210" y="84" text-anchor="middle" font-size="11" fill="#334155">Deckenaufbau / Bekleidung (${(layers || []).length} Schicht(en))</text>
      </svg>
      <p class="note">Schematische Darstellung – kein maßstäblicher Schnitt und kein statischer Nachweis.</p>`;
  }

  function hasInvalid(c) {
    return !!(c.joists_invalid || c.openings_invalid || c.layer_overrides_invalid
      || c.areas_invalid || c.girders_invalid || c.infill_invalid || c.base_structure_invalid);
  }

  return { renderSidebar, renderOverview, renderEditorTop, renderEditorBottom, timberMaterials, concreteMaterials, nextHigherStorey, hasInvalid };
})();
