/* Sidebar, plausibility checks, detail views and editors for /planung/fundament. */
const FundamentPanels = (() => {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num = (v, d = 2) => Number(v || 0).toFixed(d).replace('.', ',');
  const cm = v => `${num((v || 0) * 100, 1)} cm`;

  const ZONE_KINDS = {
    basement_slab: 'Teilkeller-Sohlplatte',
    base_slab: 'Bodenplatte (erdberührt)',
    strip_with_slab: 'Streifenfundament + Sohle',
    crawl_space: 'Kriechraum / Lagerhölzer',
    terrace_slab: 'Terrasse (Außenbereich)',
    transition: 'Übergangs- / Abtreppungszone',
  };
  const FOOTING_KINDS = { strip: 'Streifenfundament', pad: 'Einzelfundament', frost_apron: 'Frostschürze' };
  const VERIF_LABELS = {
    assumed: ['geschätzt', 'fd-v-assumed'],
    plan_only: ['Altplan', 'fd-v-plan'],
    probed: ['geprüft', 'fd-v-probed'],
    engineered: ['bemessen', 'fd-v-eng'],
  };
  const WATER_CLASSES = {
    unknown: 'Unbekannt (Baugrund prüfen!)',
    'W1-E': 'W1-E – Bodenfeuchte / nicht drückend',
    'W2.1-E': 'W2.1-E – Mäßig drückendes Wasser (≤ 3 m)',
    'W2.2-E': 'W2.2-E – Hoch drückendes Wasser (> 3 m)',
    'W3-E': 'W3-E – Erdüberschüttete Decke',
    'W4-E': 'W4-E – Spritzwasser am Sockel',
  };
  const RADON_LABELS = {
    none: 'Kein erhöhtes Risiko',
    elevated: 'Erhöhtes Bodenluft-Potenzial (kein Vorsorgegebiet)',
    precaution_area: 'Amtliches Radonvorsorgegebiet (§ 121 StrlSchG)',
  };

  function badgeVerif(v) {
    const [txt, cls] = VERIF_LABELS[v] || VERIF_LABELS.assumed;
    return `<span class="fd-vbadge ${cls}">${esc(txt)}</span>`;
  }

  function allMaterials(materials) {
    return Object.entries(materials || {})
      .sort((a, b) => (a[1].name || a[0]).localeCompare(b[1].name || b[0], 'de'));
  }

  function renderSidebar(st) {
    const src = st.editing ? st.draft : st.current;
    const site = src.site || {};
    const zones = src.zones || [];
    const footings = src.footings || [];
    const siteSel = st.selected.type === 'site' ? ' on' : '';

    const zCards = zones.length ? zones.map(z => {
      const on = st.selected.type === 'zone' && st.selected.id === z.id ? ' on' : '';
      const zb = FundamentSvg.zBottomOf(z);
      return `<button type="button" class="dk-item${on}" data-sel-type="zone" data-sel-id="${esc(z.id)}">
        <div class="dk-item-name">${esc(z.name)}</div>
        <div class="dk-item-meta">${num(z.area || 0)} m² · UK ${num(zb)} m · ${badgeVerif(z.verification)}</div>
      </button>`;
    }).join('') : '<div class="dk-empty">Keine Zonen angelegt (Legacy-Bodenplatte aktiv).</div>';

    const fCards = footings.length ? footings.map(ft => {
      const on = st.selected.type === 'footing' && st.selected.id === ft.id ? ' on' : '';
      return `<button type="button" class="dk-item${on}" data-sel-type="footing" data-sel-id="${esc(ft.id)}">
        <div class="dk-item-name">${esc(ft.name)}</div>
        <div class="dk-item-meta">${esc(FOOTING_KINDS[ft.kind] || ft.kind)} · UK ${num(ft.z_bottom)} m · ${badgeVerif(ft.verification)}</div>
      </button>`;
    }).join('') : '<div class="dk-empty">Keine Einzelfundamente angelegt.</div>';

    return `<div class="dk-side-head" style="margin-top:0"><span>Standort & Baugrund</span></div>
      <button type="button" class="dk-item${siteSel}" data-sel-type="site" data-sel-id="site">
        <div class="dk-item-name">Standortparameter</div>
        <div class="dk-item-meta">GOK ${num(site.gok != null ? site.gok : -0.15)} m · Frost ${num(site.frost_depth != null ? site.frost_depth : 1.0)} m · ${esc(site.water_class || 'unknown')}</div>
      </button>
      <div class="dk-side-head"><span>Gründungszonen</span><span class="dk-badge">${zones.length}</span></div>
      <div class="dk-list">${zCards}</div>
      ${st.editing ? '<button type="button" class="btn2" id="fd-add-zone" style="width:100%;margin-top:.4rem">+ Gründungszone</button>' : ''}
      <div class="dk-side-head"><span>Streifen- & Einzelfundamente</span><span class="dk-badge">${footings.length}</span></div>
      <div class="dk-list">${fCards}</div>
      ${st.editing ? '<button type="button" class="btn2" id="fd-add-footing" style="width:100%;margin-top:.4rem">+ Fundament</button>' : ''}`;
  }

  function renderHeader(st) {
    const btns = st.editing
      ? `<div class="dk-actions">
          <button type="button" class="btn2" id="fd-check-btn">Plausibilität prüfen</button>
          <button type="button" class="btn" id="fd-save-btn">Speichern</button>
          <button type="button" class="btn2" id="fd-discard-btn">Verwerfen</button>
        </div>`
      : `<button type="button" class="btn" id="fd-edit-btn">Fundament bearbeiten</button>`;
    const msg = st.statusMsg ? `<div class="${st.statusIsErr ? 'dk-err' : 'dk-ok'}">${esc(st.statusMsg)}</div>` : '';
    return `<div class="dk-card">
      <div class="dk-head">
        <div><h2>Gründung & Unterbau · ${esc(st.house.name || 'Haus')}</h2>
          <p class="note">${st.editing ? 'Bearbeitungsmodus aktiv – Änderungen erst nach „Speichern“ in house.json wirksam.' : 'Übersicht der erdberührten Zonen, Fundamente und Regelprüfungen.'}</p></div>
        ${btns}
      </div>
      <div id="fd-msg">${msg}</div>
    </div>`;
  }

  function renderChecks(st) {
    const checks = st.checks || [];
    if (!checks.length) return '';
    const rows = checks.map(c => {
      const cls = c.severity === 'error' ? 'fd-chk-err' : (c.severity === 'warning' ? 'fd-chk-warn' : (c.severity === 'ok' ? 'fd-chk-ok' : 'fd-chk-info'));
      const tag = c.severity === 'error' ? 'KRITISCH' : (c.severity === 'warning' ? 'WARNUNG' : (c.severity === 'ok' ? 'OK' : 'INFO'));
      return `<div class="fd-chk ${cls}"><strong>[${tag}] ${esc(c.title)}</strong><div>${esc(c.message)}</div></div>`;
    }).join('');
    return `<div class="dk-card"><h4>Automatische Plausibilitätsprüfungen (kein Statik-Ersatz)</h4><div class="fd-chk-list">${rows}</div></div>`;
  }

  function renderSelectionCard(st) {
    const src = st.editing ? st.draft : st.current;
    if (st.selected.type === 'site') return renderSiteCard(st, src.site || {});
    if (st.selected.type === 'zone') {
      const z = (src.zones || []).find(x => x.id === st.selected.id);
      if (z) return renderZoneCard(st, z);
    }
    if (st.selected.type === 'footing') {
      const ft = (src.footings || []).find(x => x.id === st.selected.id);
      if (ft) return renderFootingCard(st, ft);
    }
    return renderSiteCard(st, src.site || {});
  }

  function renderSiteCard(st, site) {
    const sides = site.gok_sides || {};
    if (!st.editing) {
      return `<div class="dk-card">
        <h4>Standort-, Baugrund- & Wasserdaten</h4>
        <div class="dk-grid3">
          <div><span class="note">Bodenart / Baugrund</span><div><strong>${esc(site.soil_type || 'nicht erfasst')}</strong></div></div>
          <div><span class="note">Lokale Frosttiefe</span><div><strong>${num(site.frost_depth != null ? site.frost_depth : 1.0)} m unter GOK</strong></div></div>
          <div><span class="note">Wassereinwirkungsklasse</span><div><strong>${esc(WATER_CLASSES[site.water_class] || site.water_class || 'Unbekannt')}</strong></div></div>
          <div><span class="note">Geländeoberkante (GOK)</span><div><strong>${num(site.gok != null ? site.gok : -0.15)} m</strong> (N ${num(sides.north ?? site.gok)} / O ${num(sides.east ?? site.gok)} / S ${num(sides.south ?? site.gok)} / W ${num(sides.west ?? site.gok)})</div></div>
          <div><span class="note">Radon-Status (BW)</span><div><strong>${esc(RADON_LABELS[site.radon_zone] || site.radon_zone || '–')}</strong></div></div>
          <div><span class="note">Baugrundgutachten</span><div><strong>${site.geotechnical_report ? 'Vorhanden' : 'Nicht vorhanden'}</strong></div></div>
        </div>
        ${site.note ? `<p class="note" style="margin-top:.6rem">${esc(site.note)}</p>` : ''}
      </div>`;
    }
    const wOpts = Object.entries(WATER_CLASSES).map(([k, lbl]) => `<option value="${esc(k)}"${k === (site.water_class || 'unknown') ? ' selected' : ''}>${esc(lbl)}</option>`).join('');
    const rOpts = Object.entries(RADON_LABELS).map(([k, lbl]) => `<option value="${esc(k)}"${k === (site.radon_zone || 'none') ? ' selected' : ''}>${esc(lbl)}</option>`).join('');
    return `<div class="dk-card">
      <h4>Standort-, Baugrund- & Wasserdaten bearbeiten</h4>
      <div class="dk-grid2">
        <label class="dk-field"><span>Bodenart / Baugrund</span><input type="text" id="fd-soil" value="${esc(site.soil_type || '')}"></label>
        <label class="dk-field"><span>Wassereinwirkungsklasse (DIN 18533)</span><select id="fd-water">${wOpts}</select></label>
      </div>
      <div class="dk-grid4" style="margin-top:.5rem">
        <label class="dk-field"><span>Lokale Frosttiefe (m)</span><input type="number" step="0.05" min="0.4" max="2.5" id="fd-frost" value="${Number(site.frost_depth ?? 1.0).toFixed(2)}"></label>
        <label class="dk-field"><span>GOK allgemein (m)</span><input type="number" step="0.05" id="fd-gok" value="${Number(site.gok ?? -0.15).toFixed(2)}"></label>
        <label class="dk-field"><span>Bemessungswasserstand (m)</span><input type="number" step="0.05" id="fd-dwl" placeholder="offen" value="${site.design_water_level != null ? Number(site.design_water_level).toFixed(2) : ''}"></label>
        <label class="dk-field"><span>Rückstauebene (m)</span><input type="number" step="0.05" id="fd-bfl" placeholder="offen" value="${site.backflow_level != null ? Number(site.backflow_level).toFixed(2) : ''}"></label>
      </div>
      <div class="dk-grid4" style="margin-top:.5rem">
        <label class="dk-field"><span>GOK Nord (m)</span><input type="number" step="0.05" id="fd-gok-n" value="${Number(sides.north ?? site.gok ?? -0.15).toFixed(2)}"></label>
        <label class="dk-field"><span>GOK Ost (m)</span><input type="number" step="0.05" id="fd-gok-e" value="${Number(sides.east ?? site.gok ?? -0.15).toFixed(2)}"></label>
        <label class="dk-field"><span>GOK Süd (m)</span><input type="number" step="0.05" id="fd-gok-s" value="${Number(sides.south ?? site.gok ?? -0.15).toFixed(2)}"></label>
        <label class="dk-field"><span>GOK West (m)</span><input type="number" step="0.05" id="fd-gok-w" value="${Number(sides.west ?? site.gok ?? -0.15).toFixed(2)}"></label>
      </div>
      <div class="dk-grid2" style="margin-top:.5rem">
        <label class="dk-field"><span>Radon-Status</span><select id="fd-radon">${rOpts}</select></label>
        <label class="dk-inline" style="margin-top:1.3rem"><input type="checkbox" id="fd-georep"${site.geotechnical_report ? ' checked' : ''}> Baugrundgutachten vorhanden</label>
      </div>
      <label class="dk-field" style="margin-top:.5rem"><span>Hinweis / Bemerkung</span><input type="text" id="fd-site-note" value="${esc(site.note || '')}"></label>
    </div>`;
  }

  function renderZoneCard(st, z) {
    const zb = FundamentSvg.zBottomOf(z);
    const wp = z.waterproofing || {};
    const uTxt = z.u_value != null ? `${num(z.u_value, 2)} W/(m²·K) (GEG ≤ 0,30 / BEG ≤ 0,25)` : 'nicht berechenbar (λ-Werte fehlen)';
    if (!st.editing) {
      const lRows = (z.layers || []).map((l, i) => {
        const m = st.materials[l.material] || {};
        return `<tr><td>${i + 1}</td><td>${esc(m.name || l.material)}</td><td>${cm(l.thickness)}</td><td>${esc(l.role || '–')}</td><td class="n">${num(l.volume || 0, 3)} m³</td></tr>`;
      }).join('');
      return `<div class="dk-card">
        <div class="dk-head"><div><h4>Zone: ${esc(z.name)}</h4>
          <p class="note">${esc(ZONE_KINDS[z.kind] || z.kind)} · ${badgeVerif(z.verification)} · Fläche ${num(z.area || 0)} m² · OK ${num(z.z_top)} m / UK ${num(zb)} m</p></div></div>
        <div class="dk-grid3" style="margin:.4rem 0">
          <div><span class="note">Abdichtung gegen Erdreich</span><div><strong>${wp.present ? `Ja (${esc(wp.kind || 'dokumentiert')})` : 'Nicht nachgewiesen'}</strong></div></div>
          <div><span class="note">U-Wert überschlägig</span><div><strong>${esc(uTxt)}</strong></div></div>
          <div><span class="note">Bauphase / Verknüpfung</span><div><strong>${esc(z.build_phase || '–')}${z.storey_floor_ref ? ` · verknüpft mit ${esc(z.storey_floor_ref.storey)}.${esc(z.storey_floor_ref.floor)}` : ''}</strong></div></div>
        </div>
        ${wp.note ? `<p class="note">${esc(wp.note)}</p>` : ''}
        <div class="dk-subbox"><h4>Schichtenaufbau (von oben nach unten)</h4>
          <table><tr><th>#</th><th>Material</th><th>Dicke</th><th>Funktion</th><th class="n">Volumen</th></tr>${lRows}</table></div>
        ${z.note ? `<p class="note" style="margin-top:.5rem">${esc(z.note)}</p>` : ''}
      </div>`;
    }
    const mats = allMaterials(st.materials);
    const kOpts = Object.entries(ZONE_KINDS).map(([k, v]) => `<option value="${esc(k)}"${k === z.kind ? ' selected' : ''}>${esc(v)}</option>`).join('');
    const vOpts = Object.entries(VERIF_LABELS).map(([k, [v]]) => `<option value="${esc(k)}"${k === (z.verification || 'assumed') ? ' selected' : ''}>${esc(v)}</option>`).join('');
    const mOpts = sel => mats.map(([ref, m]) => `<option value="${esc(ref)}"${ref === sel ? ' selected' : ''}>${esc(m.name || ref)}</option>`).join('');
    const lRows = (z.layers || []).map((l, i) => `<tr><td>${i + 1}</td>
      <td><select class="fd-zlay-mat" data-lidx="${i}">${mOpts(l.material)}</select></td>
      <td><input type="number" class="fd-zlay-th" data-lidx="${i}" step="0.5" min="0.5" value="${((+l.thickness || 0.1) * 100).toFixed(1)}" style="width:76px"> cm</td>
      <td><input type="text" class="fd-zlay-role" data-lidx="${i}" value="${esc(l.role || '')}" placeholder="slab / insulation" style="width:115px"></td>
      <td><button type="button" class="btn2 fd-zlay-del" data-lidx="${i}" title="Schicht entfernen">×</button></td></tr>`).join('');
    const rect = z.rect || [0, 0, 2, 2];
    const isRectOnly = !z.polygon || z.polygon.length === 4;
    return `<div class="dk-card">
      <div class="dk-head"><h4>Zone bearbeiten · <code>${esc(z.id)}</code></h4>
        <button type="button" class="btn2" id="fd-del-zone">Zone entfernen</button></div>
      <div class="dk-grid3">
        <label class="dk-field"><span>Bezeichnung</span><input type="text" id="fd-z-name" value="${esc(z.name)}"></label>
        <label class="dk-field"><span>Zonenart</span><select id="fd-z-kind">${kOpts}</select></label>
        <label class="dk-field"><span>Verifizierung</span><select id="fd-z-verif">${vOpts}</select></label>
      </div>
      <div class="dk-grid3" style="margin-top:.5rem">
        <label class="dk-field"><span>OK Zone z_top (m)</span><input type="number" step="0.05" id="fd-z-top" value="${Number(z.z_top).toFixed(2)}"></label>
        <label class="dk-field"><span>Bauphase</span><input type="text" id="fd-z-phase" value="${esc(z.build_phase || '')}"></label>
        <label class="dk-inline" style="margin-top:1.3rem"><input type="checkbox" id="fd-z-wp"${wp.present ? ' checked' : ''}> Abdichtung dokumentiert</label>
      </div>
      <div class="dk-grid2" style="margin-top:.5rem">
        <label class="dk-field"><span>Abdichtungsart</span><input type="text" id="fd-z-wpkind" value="${esc(wp.kind || '')}" placeholder="z. B. Bitumenbahn / PMBC / WU-Beton"></label>
        <label class="dk-field"><span>Abdichtungshinweis</span><input type="text" id="fd-z-wpnote" value="${esc(wp.note || '')}"></label>
      </div>
      ${isRectOnly ? `<div class="dk-grid4" style="margin-top:.5rem">
        <label class="dk-field"><span>x (m)</span><input type="number" step="0.05" id="fd-z-rx" value="${Number(rect[0]).toFixed(3)}"></label>
        <label class="dk-field"><span>y (m)</span><input type="number" step="0.05" id="fd-z-ry" value="${Number(rect[1]).toFixed(3)}"></label>
        <label class="dk-field"><span>Breite dx (m)</span><input type="number" step="0.05" min="0.1" id="fd-z-rw" value="${Number(rect[2]).toFixed(3)}"></label>
        <label class="dk-field"><span>Länge dy (m)</span><input type="number" step="0.05" min="0.1" id="fd-z-rh" value="${Number(rect[3]).toFixed(3)}"></label>
      </div>` : '<p class="note" style="margin-top:.5rem">Freies Polygon mit ' + z.polygon.length + ' Eckpunkten (Koordinaten bleiben erhalten).</p>'}
      <div class="dk-subbox">
        <div class="dk-head"><h4>Schichten (von oben nach unten)</h4><button type="button" class="btn2" id="fd-zlay-add">+ Schicht</button></div>
        <table><tr><th>#</th><th>Material</th><th>Dicke</th><th>Funktion</th><th></th></tr>${lRows}</table>
      </div>
      <label class="dk-field" style="margin-top:.5rem"><span>Bemerkung</span><input type="text" id="fd-z-note" value="${esc(z.note || '')}"></label>
    </div>`;
  }

  function renderFootingCard(st, ft) {
    const src = st.editing ? st.draft : st.current;
    const gok = Number((src.site || {}).gok ?? -0.15);
    const frost = Number((src.site || {}).frost_depth ?? 1.0);
    const depth = gok - Number(ft.z_bottom);
    const frostOk = depth + 1e-4 >= frost;
    if (!st.editing) {
      const mat = st.materials[ft.material] || {};
      return `<div class="dk-card">
        <div class="dk-head"><div><h4>Fundament: ${esc(ft.name)}</h4>
          <p class="note">${esc(FOOTING_KINDS[ft.kind] || ft.kind)} · ${badgeVerif(ft.verification)} · Material: ${esc(mat.name || ft.material)}</p></div></div>
        <div class="dk-grid4" style="margin:.4rem 0">
          <div><span class="note">OK / UK</span><div><strong>${num(ft.z_top)} / ${num(ft.z_bottom)} m</strong></div></div>
          <div><span class="note">Gründungstiefe unter GOK</span><div><strong class="${frostOk ? 'dk-st-green' : 'dk-st-red'}">${num(depth)} m (${frostOk ? 'frostfrei' : '< ' + num(frost) + ' m!'})</strong></div></div>
          <div><span class="note">Abmessung b × l × h</span><div><strong>${num(ft.width)} × ${num(ft.length)} × ${num(ft.height)} m</strong></div></div>
          <div><span class="note">Volumen</span><div><strong>${num(ft.volume, 3)} m³</strong></div></div>
        </div>
        ${ft.note ? `<p class="note">${esc(ft.note)}</p>` : ''}
      </div>`;
    }
    const mats = allMaterials(st.materials);
    const kOpts = Object.entries(FOOTING_KINDS).map(([k, v]) => `<option value="${esc(k)}"${k === ft.kind ? ' selected' : ''}>${esc(v)}</option>`).join('');
    const vOpts = Object.entries(VERIF_LABELS).map(([k, [v]]) => `<option value="${esc(k)}"${k === (ft.verification || 'assumed') ? ' selected' : ''}>${esc(v)}</option>`).join('');
    const mOpts = mats.map(([ref, m]) => `<option value="${esc(ref)}"${ref === ft.material ? ' selected' : ''}>${esc(m.name || ref)}</option>`).join('');
    const rect = ft.rect || [0, 0, 0.5, 0.5];
    return `<div class="dk-card">
      <div class="dk-head"><h4>Fundament bearbeiten · <code>${esc(ft.id)}</code></h4>
        <button type="button" class="btn2" id="fd-del-footing">Fundament entfernen</button></div>
      <div class="dk-grid3">
        <label class="dk-field"><span>Bezeichnung</span><input type="text" id="fd-f-name" value="${esc(ft.name)}"></label>
        <label class="dk-field"><span>Fundamentart</span><select id="fd-f-kind">${kOpts}</select></label>
        <label class="dk-field"><span>Verifizierung</span><select id="fd-f-verif">${vOpts}</select></label>
      </div>
      <div class="dk-grid3" style="margin-top:.5rem">
        <label class="dk-field"><span>Material</span><select id="fd-f-mat">${mOpts}</select></label>
        <label class="dk-field"><span>OK z_top (m)</span><input type="number" step="0.05" id="fd-f-top" value="${Number(ft.z_top).toFixed(2)}"></label>
        <label class="dk-field"><span>UK z_bottom (m)</span><input type="number" step="0.05" id="fd-f-bot" value="${Number(ft.z_bottom).toFixed(2)}"></label>
      </div>
      <div class="dk-grid4" style="margin-top:.5rem">
        <label class="dk-field"><span>x (m)</span><input type="number" step="0.05" id="fd-f-rx" value="${Number(rect[0]).toFixed(3)}"></label>
        <label class="dk-field"><span>y (m)</span><input type="number" step="0.05" id="fd-f-ry" value="${Number(rect[1]).toFixed(3)}"></label>
        <label class="dk-field"><span>Breite dx (m)</span><input type="number" step="0.05" min="0.1" id="fd-f-rw" value="${Number(rect[2]).toFixed(3)}"></label>
        <label class="dk-field"><span>Länge dy (m)</span><input type="number" step="0.05" min="0.1" id="fd-f-rh" value="${Number(rect[3]).toFixed(3)}"></label>
      </div>
      <label class="dk-field" style="margin-top:.5rem"><span>Bemerkung</span><input type="text" id="fd-f-note" value="${esc(ft.note || '')}"></label>
    </div>`;
  }

  function renderBomCard(st) {
    const bom = st.bomFoundation;
    if (!bom) return '';
    const zRows = (bom.zones || []).map(z => `<tr><td>${esc(z.name)}</td><td>${esc(ZONE_KINDS[z.kind] || z.kind)}</td>
      <td class="n">${num(z.area)} m²</td><td class="n">${num(z.z_bottom)} m</td>
      <td class="n">${z.linked_floor ? `<span class="note">über f-kg (${num(z.gross_volume, 3)} m³)</span>` : `${num(z.volume, 3)} m³`}</td></tr>`).join('');
    const fRows = (bom.footings || []).map(f => `<tr><td>${esc(f.name)}</td><td>${esc(FOOTING_KINDS[f.kind] || f.kind)}</td>
      <td class="n">${num(f.width)} × ${num(f.length)} m</td><td class="n">${num(f.z_bottom)} m</td><td class="n">${num(f.volume, 3)} m³</td></tr>`).join('');
    return `<div class="dk-card"><h4>Mengenübersicht Gründung (DIN 276 KG 320)</h4>
      <table><tr><th>Bauteil</th><th>Art</th><th class="n">Fläche / Maß</th><th class="n">UK Sohle</th><th class="n">Volumen</th></tr>
      ${zRows}${fRows}
      <tr class="sum"><td colspan="2">Summe KG 320 (ohne Doppelzählung)</td><td class="n">${num(bom.total_area || 0)} m²</td><td></td><td class="n">${num(bom.total_volume || 0, 3)} m³</td></tr></table></div>`;
  }

  return { renderSidebar, renderHeader, renderChecks, renderSelectionCard, renderBomCard };
})();
