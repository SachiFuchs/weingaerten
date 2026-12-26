/* 2D foundation plan and schematic North-South longitudinal section SVGs for /planung/fundament. */
const FundamentSvg = (() => {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num = (v, d = 2) => Number(v || 0).toFixed(d).replace('.', ',');

  const ZONE_COLORS = {
    basement_slab: { fill: '#93c5fd', stroke: '#1d4ed8', label: 'Teilkeller-Sohle' },
    base_slab: { fill: '#cbd5e1', stroke: '#475569', label: 'Bodenplatte' },
    strip_with_slab: { fill: '#fde68a', stroke: '#b45309', label: 'Streifenfund. + Sohle' },
    crawl_space: { fill: '#fed7aa', stroke: '#c2410c', label: 'Kriechraum' },
    terrace_slab: { fill: '#d9f99d', stroke: '#4d7c0f', label: 'Terrasse' },
    transition: { fill: '#e9d5ff', stroke: '#7e22ce', label: 'Übergang' },
  };

  function polyOf(item) {
    if (Array.isArray(item.polygon) && item.polygon.length >= 3) return item.polygon;
    if (Array.isArray(item.rect) && item.rect.length === 4) {
      const [x, y, w, h] = item.rect;
      return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
    }
    return [];
  }

  function bboxOf(house, zones, footings) {
    const pts = [];
    const f = house.foundation || {};
    if (Array.isArray(f.polygon)) f.polygon.forEach(p => pts.push(p));
    (zones || []).forEach(z => polyOf(z).forEach(p => pts.push(p)));
    (footings || []).forEach(ft => polyOf(ft).forEach(p => pts.push(p)));
    if (!pts.length) return [0, 0, 10, 10];
    const xs = pts.map(p => +p[0]), ys = pts.map(p => +p[1]);
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  }

  function centroid(poly) {
    if (!poly.length) return [0, 0];
    const xs = poly.map(p => +p[0]), ys = poly.map(p => +p[1]);
    return [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
  }

  function zBottomOf(zone) {
    if (zone.z_bottom != null) return +zone.z_bottom;
    const thick = (zone.layers || []).reduce((s, l) => s + (+l.thickness || 0), 0);
    return (+zone.z_top || 0) - thick;
  }

  function renderPlan(st) {
    const src = st.editing ? st.draft : st.current;
    const zones = src.zones || [];
    const footings = src.footings || [];
    const [minX, minY, maxX, maxY] = bboxOf(st.house, zones, footings);
    const pad = 1.2;
    const w = Math.max(2, maxX - minX + pad * 2);
    const h = Math.max(2, maxY - minY + pad * 2);
    const scale = Math.min(460 / w, 460 / h);
    const svgW = Math.max(280, Math.round(w * scale));
    const svgH = Math.max(260, Math.round(h * scale));
    const sx = x => ((x - minX + pad) * scale).toFixed(1);
    const sy = y => ((y - minY + pad) * scale).toFixed(1);
    const ptsStr = poly => poly.map(p => `${sx(p[0])},${sy(p[1])}`).join(' ');

    const f = st.house.foundation || {};
    let svg = '';
    if (Array.isArray(f.polygon) && f.polygon.length >= 3) {
      svg += `<polygon points="${ptsStr(f.polygon)}" fill="#f8fafc" stroke="#94a3b8" stroke-dasharray="6 4" stroke-width="1.5"/>`;
    }
    zones.forEach(z => {
      const poly = polyOf(z);
      if (poly.length < 3) return;
      const col = ZONE_COLORS[z.kind] || ZONE_COLORS.base_slab;
      const isSel = st.selected.type === 'zone' && st.selected.id === z.id;
      const [cx, cy] = centroid(poly);
      const zb = zBottomOf(z);
      const xs = poly.map(p => +p[0]);
      const zonePxW = (Math.max(...xs) - Math.min(...xs)) * scale;
      const maxChars = Math.max(10, Math.floor((zonePxW - 10) / 5.4));
      const words = String(z.name || z.id).split(/\s+/);
      const lines = [];
      let cur = '';
      words.forEach(wd => {
        const next = cur ? `${cur} ${wd}` : wd;
        if (next.length <= maxChars || !cur) cur = next;
        else { lines.push(cur); cur = wd; }
      });
      if (cur) lines.push(cur);
      const shownLines = lines.slice(0, 2);
      const baseY = +sy(cy) - (shownLines.length - 1) * 5;
      const labelHtml = shownLines.map((ln, idx) =>
        `<text x="${sx(cx)}" y="${(baseY + idx * 11).toFixed(1)}" text-anchor="middle" font-size="9.5" font-weight="600" fill="#0f172a" paint-order="stroke" stroke="rgba(255,255,255,0.75)" stroke-width="2.5">${esc(ln)}</text>`
      ).join('');
      const metaY = (baseY + shownLines.length * 11).toFixed(1);
      svg += `<g class="fd-hit" data-sel-type="zone" data-sel-id="${esc(z.id)}">
        <polygon points="${ptsStr(poly)}" fill="${col.fill}" fill-opacity="${isSel ? '0.85' : '0.58'}"
          stroke="${isSel ? '#1c69d4' : col.stroke}" stroke-width="${isSel ? '3' : '1.5'}"/>
        ${labelHtml}
        <text x="${sx(cx)}" y="${metaY}" text-anchor="middle" font-size="8.5" fill="#334155" paint-order="stroke" stroke="rgba(255,255,255,0.75)" stroke-width="2">OK ${num(z.z_top)} / UK ${num(zb)} m</text>
      </g>`;
    });

    footings.forEach(ft => {
      const poly = polyOf(ft);
      if (poly.length < 3) return;
      const isSel = st.selected.type === 'footing' && st.selected.id === ft.id;
      const fill = ft.kind === 'pad' ? '#475569' : '#64748b';
      svg += `<g class="fd-hit" data-sel-type="footing" data-sel-id="${esc(ft.id)}">
        <polygon points="${ptsStr(poly)}" fill="${fill}" fill-opacity="${isSel ? '0.92' : '0.72'}"
          stroke="${isSel ? '#1c69d4' : '#1e293b'}" stroke-width="${isSel ? '2.8' : '1.2'}">
          <title>${esc(ft.name)} (UK ${num(ft.z_bottom)} m)</title>
        </polygon>
      </g>`;
    });

    // Light wells from basement storey
    const kg = (st.house.storeys || []).find(s => s.elevation < -0.5);
    if (kg && Array.isArray(kg.light_wells)) {
      kg.light_wells.forEach(lw => {
        (lw.parts || []).forEach(p => {
          if (p.kind === 'grating' && Array.isArray(p.footprint)) {
            svg += `<polygon points="${ptsStr(p.footprint)}" fill="#bae6fd" fill-opacity="0.7" stroke="#0284c7" stroke-width="1.2">
              <title>Lichtschacht: ${esc(lw.name || lw.id)}</title></polygon>`;
          }
        });
      });
    }

    // Compass labels
    svg += `<text x="${(svgW / 2).toFixed(0)}" y="14" text-anchor="middle" font-size="11" font-weight="700" fill="#475569">N</text>
      <text x="${(svgW / 2).toFixed(0)}" y="${svgH - 5}" text-anchor="middle" font-size="11" font-weight="700" fill="#475569">S</text>
      <text x="10" y="${(svgH / 2).toFixed(0)}" text-anchor="middle" font-size="11" font-weight="700" fill="#475569">W</text>
      <text x="${svgW - 10}" y="${(svgH / 2).toFixed(0)}" text-anchor="middle" font-size="11" font-weight="700" fill="#475569">O</text>`;

    return `<div class="dk-card">
      <div class="dk-head"><h4>2D-Gründungsplan (Draufsicht)</h4>
        <span class="note">Klick auf Zone oder Fundament zur Auswahl</span></div>
      <div class="fd-svg-row">
        <div class="dk-svg-wrap" style="text-align:center;padding:.4rem">
          <svg id="fd-plan-svg" viewBox="0 0 ${svgW} ${svgH}" style="width:100%;max-width:${svgW}px;height:auto">${svg}</svg>
        </div>
        ${renderLongitudinalSection(st)}
      </div>
      <div class="fd-legend">
        <span><i style="background:#93c5fd;border-color:#1d4ed8"></i>Teilkeller-Sohle</span>
        <span><i style="background:#fde68a;border-color:#b45309"></i>Nicht unterkellert</span>
        <span><i style="background:#d9f99d;border-color:#4d7c0f"></i>Terrasse</span>
        <span><i style="background:#64748b;border-color:#1e293b"></i>Streifen-/Einzelfundament</span>
        <span><i style="background:#bae6fd;border-color:#0284c7"></i>Lichtschacht</span>
      </div>
    </div>`;
  }

  function renderLongitudinalSection(st) {
    const src = st.editing ? st.draft : st.current;
    const site = src.site || {};
    const zones = src.zones || [];
    const footings = src.footings || [];
    const [, minY, , maxY] = bboxOf(st.house, zones, footings);
    const ySpan = Math.max(4, maxY - minY);
    const gok = Number(site.gok != null ? site.gok : -0.15);
    const frost = Number(site.frost_depth != null ? site.frost_depth : 1.0);
    const frostZ = gok - frost;
    const allZs = [0.4, gok, frostZ, -1.5];
    zones.forEach(z => { allZs.push(+z.z_top || 0, zBottomOf(z)); });
    footings.forEach(ft => { allZs.push(+ft.z_top || 0, +ft.z_bottom || 0); });
    if (site.design_water_level != null && site.design_water_level !== '') allZs.push(+site.design_water_level);
    const zMax = Math.max(...allZs) + 0.35;
    const zMin = Math.min(...allZs) - 0.4;
    const W = 540, H = 300, mL = 52, mR = 16, mT = 22, mB = 26;
    const px = y => (mL + ((y - minY) / ySpan) * (W - mL - mR)).toFixed(1);
    const pz = z => (mT + ((zMax - z) / (zMax - zMin)) * (H - mT - mB)).toFixed(1);

    let svg = `<rect x="${mL}" y="${pz(gok)}" width="${W - mL - mR}" height="${Math.max(1, (+pz(zMin) - +pz(gok))).toFixed(1)}" fill="#f3ebd9"/>`;

    // Basement air cavity + ceiling c-kg above basement_slab
    const kg = (st.house.storeys || []).find(s => s.elevation < -0.5);
    if (kg && kg.ceilings && kg.ceilings.length) {
      const c = kg.ceilings[0];
      const ys = (c.polygon || []).map(p => +p[1]);
      if (ys.length) {
        const y0 = Math.min(...ys), y1 = Math.max(...ys);
        const x0 = +px(y0), rw = Math.max(4, +px(y1) - x0);
        const zCeilTop = 0.0, zCeilBot = kg.elevation + kg.height;
        svg += `<rect x="${x0}" y="${pz(zCeilBot)}" width="${rw}" height="${Math.max(2, +pz(kg.elevation) - +pz(zCeilBot)).toFixed(1)}" fill="#ffffff" stroke="#64748b" stroke-width="1.2"/>`;
        svg += `<text x="${(x0 + rw / 2).toFixed(1)}" y="${((+pz(zCeilBot) + +pz(kg.elevation)) / 2 + 4).toFixed(1)}" text-anchor="middle" font-size="10" fill="#475569">Teilkeller (KG)</text>`;
        svg += `<rect x="${x0}" y="${pz(zCeilTop)}" width="${rw}" height="${Math.max(3, +pz(zCeilBot) - +pz(zCeilTop)).toFixed(1)}" fill="#94a3b8" stroke="#334155"/>`;
        svg += `<text x="${(x0 + rw / 2).toFixed(1)}" y="${(+pz(zCeilTop) - 4).toFixed(1)}" text-anchor="middle" font-size="9" fill="#334155">Kellerdecke (/decken)</text>`;
      }
    }

    // Footings in section
    footings.forEach(ft => {
      const poly = polyOf(ft);
      if (!poly.length) return;
      const ys = poly.map(p => +p[1]);
      const x0 = +px(Math.min(...ys)), x1 = +px(Math.max(...ys));
      const rw = Math.max(5, x1 - x0);
      const yTop = +pz(ft.z_top), yBot = +pz(ft.z_bottom);
      const tooShallow = (gok - +ft.z_bottom) + 1e-4 < frost;
      const isSel = st.selected.type === 'footing' && st.selected.id === ft.id;
      svg += `<rect class="fd-hit" data-sel-type="footing" data-sel-id="${esc(ft.id)}" x="${x0}" y="${yTop}" width="${rw}" height="${Math.max(3, yBot - yTop).toFixed(1)}"
        fill="#64748b" fill-opacity="0.78" stroke="${isSel ? '#1c69d4' : (tooShallow ? '#dc2626' : '#1e293b')}" stroke-width="${isSel || tooShallow ? '2' : '1'}">
        <title>${esc(ft.name)}: UK ${num(ft.z_bottom)} m</title></rect>`;
    });

    // Zones in section with waterproofing (blue) and insulation (yellow) indicators
    zones.forEach(z => {
      const poly = polyOf(z);
      if (!poly.length) return;
      const ys = poly.map(p => +p[1]);
      const x0 = +px(Math.min(...ys)), x1 = +px(Math.max(...ys));
      const rw = Math.max(6, x1 - x0);
      const zb = zBottomOf(z);
      const col = ZONE_COLORS[z.kind] || ZONE_COLORS.base_slab;
      const isSel = st.selected.type === 'zone' && st.selected.id === z.id;
      const yTop = +pz(z.z_top), yBot = +pz(zb);
      svg += `<g class="fd-hit" data-sel-type="zone" data-sel-id="${esc(z.id)}">
        <rect x="${x0}" y="${yTop}" width="${rw}" height="${Math.max(4, yBot - yTop).toFixed(1)}"
          fill="${col.fill}" stroke="${isSel ? '#1c69d4' : col.stroke}" stroke-width="${isSel ? '2.5' : '1.2'}"/>`;
      if (z.waterproofing && z.waterproofing.present) {
        svg += `<line x1="${x0}" y1="${yBot}" x2="${x0 + rw}" y2="${yBot}" stroke="#2563eb" stroke-width="3"/>`;
      }
      const hasIns = (z.layers || []).some(l => {
        const m = st.materials[l.material];
        const lam = l.conductivity != null ? l.conductivity : (m && m.conductivity);
        return lam != null && +lam > 0 && +lam <= 0.06;
      });
      if (hasIns) {
        svg += `<line x1="${x0}" y1="${yTop + 2}" x2="${x0 + rw}" y2="${yTop + 2}" stroke="#eab308" stroke-width="3"/>`;
      }
      svg += `<text x="${(x0 + rw / 2).toFixed(1)}" y="${(yBot + 11).toFixed(1)}" text-anchor="middle" font-size="8.5" fill="#1e293b">${esc(z.id)} (${num(zb)} m)</text></g>`;
    });

    // Reference lines: OKFF 0.0, GOK, Frosttiefe, Water level
    const refLine = (z, color, dash, label) => {
      const y = pz(z);
      return `<line x1="${mL}" y1="${y}" x2="${W - mR}" y2="${y}" stroke="${color}" stroke-width="1.3" ${dash ? `stroke-dasharray="${dash}"` : ''}/>
        <text x="${mL - 4}" y="${(+y + 3).toFixed(1)}" text-anchor="end" font-size="9" fill="${color}">${esc(label)}</text>`;
    };
    svg += refLine(0.0, '#0f172a', '2 2', '±0,00');
    svg += refLine(gok, '#15803d', '', `GOK ${num(gok)}`);
    svg += refLine(frostZ, '#dc2626', '5 3', `Frost ${num(frostZ)}`);
    if (site.design_water_level != null && site.design_water_level !== '') {
      svg += refLine(+site.design_water_level, '#0284c7', '4 2', `W ${num(site.design_water_level)}`);
    }

    svg += `<text x="${mL + 4}" y="14" font-size="10" font-weight="700" fill="#475569">Nord (y = ${num(minY)} m)</text>
      <text x="${W - mR - 4}" y="14" text-anchor="end" font-size="10" font-weight="700" fill="#475569">Süd (y = ${num(maxY)} m)</text>`;

    return `<div class="dk-svg-wrap" style="padding:.4rem;flex:1;min-width:300px">
      <div style="font-size:.85rem;font-weight:600;margin:0 0 .25rem .2rem;color:#334155">Schematischer Längsschnitt (Nord → Süd)</div>
      <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;background:#fff">${svg}</svg>
      <div class="note" style="margin-top:.25rem">Blau = Abdichtungsebene · Gelb = Dämmebene · Rot gestrichelt = Frosttiefe (${num(frost)} m unter GOK). Kein maßstäblicher Schnitt.</div>
    </div>`;
  }

  return { renderPlan, zBottomOf };
})();
