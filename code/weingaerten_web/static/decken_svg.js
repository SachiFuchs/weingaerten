/* Interactive SVG floor plan (Bildschirmvorlage 2) for /decken. */
const DeckenSvg = (() => {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const TOOLS = [
    ['move', 'Balken verschieben / Auflager setzen'],
    ['beam', 'Balken zeichnen'],
    ['girder', 'Unterzug zeichnen'],
    ['opening', 'Aussparung zeichnen'],
    ['area', 'Bereich entlang Wänden zeichnen'],
  ];

  function renderPlanBlock(st) {
    const toolBtns = TOOLS.map(([id, lbl]) =>
      `<button type="button" class="btn2 dk-tool${st.tool === id ? ' on' : ''}" data-tool="${id}">${esc(lbl)}</button>`
    ).join('');
    const newAreaType = st.newAreaType || 'wood';
    return `<div class="dk-card">
      <div class="dk-sec-head">
        <h3>Grundriss · Balken und Aussparungen</h3>
        <label class="dk-inline">Neuer Bereich · Tragwerksart
          <select id="dk-new-area-type">
            <option value="wood"${newAreaType === 'wood' ? ' selected' : ''}>Holzbalkendecke</option>
            <option value="concrete"${newAreaType === 'concrete' ? ' selected' : ''}>Betondecke</option>
          </select>
        </label>
      </div>
      <div class="dk-toolbar" role="toolbar" aria-label="Zeichenwerkzeuge">
        ${toolBtns}
        <button type="button" class="btn2 dk-del" id="dk-del-beam">Gewählten Balken löschen</button>
      </div>
      <div id="dk-svg-wrap" class="dk-svg-wrap">${buildSvg(st)}</div>
      <p class="note" style="margin-top:.4rem">Hinweis: Öffnungen und Aussparungen lösen Balken und Beton nicht automatisch konstruktiv – Wechsel und Bewehrung müssen gesondert geplant werden. Bestehende Aussparungen/Schächte sind violett dargestellt.</p>
    </div>`;
  }

  function viewBox(st) {
    const pts = [...(st.ceiling.polygon || [])];
    for (const w of st.storey.walls || []) for (const p of w.footprint || []) pts.push(p);
    if (!pts.length) return { x0: 0, y0: 0, w: 10, h: 8, flipY: y => 8 - y };
    const xs = pts.map(p => +p[0]), ys = pts.map(p => +p[1]);
    const pad = 0.5;
    const x0 = Math.min(...xs) - pad, x1 = Math.max(...xs) + pad;
    const y0 = Math.min(...ys) - pad, y1 = Math.max(...ys) + pad;
    return { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, flipY: y => y1 + y0 - y };
  }

  function polyAttr(pts, vb) {
    return (pts || []).map(p => `${(+p[0]).toFixed(4)},${vb.flipY(+p[1]).toFixed(4)}`).join(' ');
  }

  function buildScene(st) {
    const vb = viewBox(st);
    const d = st.draft;
    const parts = [];
    parts.push(`<polygon points="${polyAttr(st.ceiling.polygon, vb)}" fill="#ffffff" stroke="#334155" stroke-width="0.03"/>`);
    for (const w of st.storey.walls || []) {
      parts.push(`<polygon points="${polyAttr(w.footprint, vb)}" fill="#cbd5e1" stroke="#64748b" stroke-width="0.02"><title>${esc(w.name || w.id)}</title></polygon>`);
    }
    for (const a of d.areas || []) {
      const active = st.activeContext === a.id;
      const fill = a.type === 'concrete' ? 'rgba(148,163,184,0.35)' : 'rgba(251,191,36,0.16)';
      const stroke = active ? '#1c69d4' : '#64748b';
      parts.push(`<polygon points="${polyAttr(a.polygon, vb)}" fill="${fill}" stroke="${stroke}" stroke-width="${active ? 0.05 : 0.025}"><title>${esc(a.name)}</title></polygon>`);
    }
    for (const c of st.ceiling.cutouts || []) {
      parts.push(`<polygon points="${polyAttr(c, vb)}" fill="rgba(139,92,246,0.35)" stroke="#7c3aed" stroke-width="0.03"><title>Bestands-Aussparung / Schacht</title></polygon>`);
    }
    for (const o of d.openings || []) {
      const selO = st.selectedOpeningId === o.id;
      parts.push(`<polygon points="${polyAttr(o.polygon, vb)}" fill="${selO ? 'rgba(239,68,68,0.36)' : 'rgba(239,68,68,0.28)'}" stroke="${selO ? '#991b1b' : '#dc2626'}" stroke-width="${selO ? 0.05 : 0.03}" class="dk-opening-hit" data-opening="${esc(o.id)}"><title>Aussparung ${esc(o.id)}</title></polygon>`);
    }
    for (const s of st.storey.structure || []) {
      if (s.kind !== 'beam') continue;
      const on = st.tryStructureIds.has(s.id);
      parts.push(`<polygon points="${polyAttr(s.footprint, vb)}" fill="${on ? 'rgba(124,58,237,0.35)' : 'rgba(148,163,184,0.25)'}" stroke="#6d28d9" stroke-width="0.025" stroke-dasharray="0.12 0.08"><title>Vorhandener Träger: ${esc(s.name || s.id)}</title></polygon>`);
    }
    for (const g of d.girders || []) {
      parts.push(`<polygon points="${polyAttr(g.polygon, vb)}" fill="rgba(124,58,237,0.55)" stroke="#5b21b6" stroke-width="0.03"><title>Unterzug: ${esc(g.name || g.id)}</title></polygon>`);
    }
    const ctxBeams = new Set(st.activeContext === 'remainder'
      ? (d.beams || []).filter(b => !areaOfBeam(d, b.id)).map(b => b.id)
      : ((d.areas || []).find(a => a.id === st.activeContext)?.beams || []));
    for (const b of d.beams || []) {
      const inCtx = ctxBeams.has(b.id);
      const sel = st.selectedBeamId === b.id && inCtx;
      const fill = inCtx ? (sel ? '#93c5fd' : '#b78651') : 'rgba(183,134,81,0.28)';
      const stroke = sel ? '#1c69d4' : '#78350f';
      const dash = inCtx ? '' : ' stroke-dasharray="0.1 0.08"';
      parts.push(`<polygon points="${polyAttr(b.polygon, vb)}" fill="${fill}" stroke="${stroke}" stroke-width="${sel ? 0.045 : 0.02}"${dash} class="${inCtx ? 'dk-beam-hit' : ''}" data-beam="${esc(b.id)}"><title>${esc(b.id)}</title></polygon>`);
      if (inCtx) {
        const r = DeckenGeo.rectFromPoly(b.polygon);
        if (r) {
          const info = DeckenGeo.beamEnds(r, b.width);
          for (let ei = 0; ei < 2; ei++) {
            const [ex, ey] = info.ends[ei];
            const sup = (b.supports || [null, null])[ei];
            const free = !!(b.free_ends || [false, false])[ei];
            const col = sup ? '#16a34a' : (free ? '#2563eb' : '#dc2626');
            parts.push(`<circle cx="${ex.toFixed(4)}" cy="${vb.flipY(ey).toFixed(4)}" r="0.11" fill="${col}" stroke="#fff" stroke-width="0.025" class="dk-end-hit" data-beam="${esc(b.id)}" data-end="${ei}"/>`);
          }
        }
      }
    }
    for (const o of d.openings || []) {
      const r = DeckenGeo.rectFromPoly(o.polygon);
      if (!r) continue;
      const [x0, y0, w, h] = r;
      const corners = [[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]];
      const selO = st.selectedOpeningId === o.id;
      corners.forEach(([cx, cy], ci) => {
        const selC = selO && st.selectedOpeningCorner === ci;
        const rad = selC ? '0.11' : (selO ? '0.09' : '0.08');
        const fill = selC ? '#1c69d4' : (selO ? '#dc2626' : '#fff');
        const stroke = selC ? '#fff' : (selO ? '#fff' : '#dc2626');
        const sw = selC ? '0.03' : '0.025';
        parts.push(`<circle cx="${cx.toFixed(4)}" cy="${vb.flipY(cy).toFixed(4)}" r="${rad}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}" class="dk-opening-corner" data-opening="${esc(o.id)}" data-corner="${ci}"><title>Eckpunkt ${ci + 1} (${cx.toFixed(2)} m, ${cy.toFixed(2)} m)</title></circle>`);
      });
    }
    return parts.join('');
  }

  function buildSvg(st) {
    const vb = viewBox(st);
    return `<svg id="dk-svg" viewBox="${vb.x0.toFixed(3)} ${vb.y0.toFixed(3)} ${vb.w.toFixed(3)} ${vb.h.toFixed(3)}" preserveAspectRatio="xMidYMid meet"><g id="dk-scene">${buildScene(st)}</g><g id="dk-preview"></g></svg>`;
  }

  function refreshScene(st) {
    const scene = document.getElementById('dk-scene');
    if (scene) scene.innerHTML = buildScene(st);
  }

  function areaOfBeam(draft, bid) {
    return (draft.areas || []).find(a => (a.beams || []).includes(bid)) || null;
  }

  function bindSvgEvents(st, api) {
    const svg = document.getElementById('dk-svg');
    if (!svg) return;
    const vb = viewBox(st);
    const toWorld = ev => {
      // Use the SVG CTM so xMidYMid meet letterboxing/pillarboxing maps accurately to world coords.
      const ctm = svg.getScreenCTM();
      if (ctm) {
        const pt = svg.createSVGPoint();
        pt.x = ev.clientX;
        pt.y = ev.clientY;
        const svgPt = pt.matrixTransform(ctm.inverse());
        return [svgPt.x, vb.flipY(svgPt.y)];
      }
      const rect = svg.getBoundingClientRect();
      const scale = Math.min(rect.width / vb.w, rect.height / vb.h);
      const ox = (rect.width - vb.w * scale) / 2;
      const oy = (rect.height - vb.h * scale) / 2;
      return [vb.x0 + (ev.clientX - rect.left - ox) / scale, vb.flipY(vb.y0 + (ev.clientY - rect.top - oy) / scale)];
    };
    let drag = null;

    svg.addEventListener('pointerdown', ev => {
      const pt = toWorld(ev);
      if (st.tool === 'opening' || st.tool === 'move') {
        const cornerEl = ev.target.closest('.dk-opening-corner');
        if (cornerEl) {
          const oid = cornerEl.dataset.opening, ci = +cornerEl.dataset.corner;
          const opening = (st.draft.openings || []).find(o => o.id === oid);
          const origRect = opening ? DeckenGeo.rectFromPoly(opening.polygon) : null;
          if (origRect) {
            api.onSelectOpeningCorner(oid, ci);
            drag = { mode: 'opening-corner', oid, ci, origRect, start: pt };
            svg.setPointerCapture(ev.pointerId);
          }
          return;
        }
      }
      if (st.tool === 'move' || st.tool === 'beam') {
        const endEl = ev.target.closest('.dk-end-hit');
        if (endEl) {
          const bid = endEl.dataset.beam, ei = +endEl.dataset.end;
          const beam = st.draft.beams.find(b => b.id === bid);
          const rect = beam ? DeckenGeo.rectFromPoly(beam.polygon) : null;
          if (beam && rect) {
            const axis = DeckenGeo.beamEnds(rect, beam.width).axis;
            st.selectedBeamId = bid;
            drag = { mode: 'end', bid, ei, axis, start: pt };
            svg.setPointerCapture(ev.pointerId);
            refreshScene(st);
          }
          return;
        }
      }
      if (st.tool === 'move') {
        const beamEl = ev.target.closest('.dk-beam-hit');
        if (beamEl) {
          const bid = beamEl.dataset.beam;
          const beam = st.draft.beams.find(b => b.id === bid);
          if (beam) {
            st.selectedBeamId = bid;
            drag = { mode: 'move', bid, start: pt, origPoly: beam.polygon.map(p => [...p]) };
            svg.setPointerCapture(ev.pointerId);
            api.onSelectBeam(bid);
          }
          return;
        }
        const openEl = ev.target.closest('.dk-opening-hit');
        if (openEl) {
          api.onSelectOpening(openEl.dataset.opening);
          return;
        }
      } else {
        drag = { mode: st.tool, start: pt, cur: pt };
        svg.setPointerCapture(ev.pointerId);
      }
    });

    svg.addEventListener('pointermove', ev => {
      if (!drag) return;
      const preview = svg.querySelector('#dk-preview');
      const pt = toWorld(ev);
      drag.cur = pt;
      if (drag.mode === 'opening-corner') {
        api.dragOpeningCorner(drag.oid, drag.ci, drag.origRect, pt);
        return;
      }
      if (drag.mode === 'move') {
        api.dragBeam(drag.bid, drag.origPoly, pt[0] - drag.start[0], pt[1] - drag.start[1]);
        return;
      }
      if (drag.mode === 'end') {
        api.dragBeamEnd(drag.bid, drag.ei, pt, drag.axis);
        return;
      }
      if (drag.mode === 'area') {
        const x0 = Math.min(drag.start[0], pt[0]), x1 = Math.max(drag.start[0], pt[0]);
        const y0 = Math.min(drag.start[1], pt[1]), y1 = Math.max(drag.start[1], pt[1]);
        const mag = DeckenGeo.magneticArea([x0, y0, Math.max(0.05, x1 - x0), Math.max(0.05, y1 - y0)],
          st.ceiling.polygon, st.draft.areas, st.storey.walls);
        if (mag && preview) {
          const p = DeckenGeo.polyFromRect(mag.rect);
          const segs = [[p[0],p[1]],[p[1],p[2]],[p[2],p[3]],[p[3],p[0]]];
          preview.innerHTML = `<polygon points="${polyAttr(p, vb)}" fill="rgba(28,105,212,0.12)" stroke="none"/>`
            + segs.map((s, i) => `<line x1="${s[0][0]}" y1="${vb.flipY(s[0][1])}" x2="${s[1][0]}" y2="${vb.flipY(s[1][1])}" stroke="${mag.edges[i] ? '#16a34a' : '#dc2626'}" stroke-width="0.06"/>`).join('');
        }
        return;
      }
      if (preview) {
        if (drag.mode === 'beam') {
          const stock = (st.materials[st.defaultTimber] || {}).timber_stock;
          const isRem = st.activeContext === 'remainder';
          const area = isRem ? null : st.draft.areas.find(a => a.id === st.activeContext);
          const poly = isRem ? st.ceiling.polygon : (area ? area.polygon : st.ceiling.polygon);
          const axis = DeckenGeo.axisForOrientation(poly, isRem ? st.draft.orientation : (area ? area.orientation : 'longitudinal'));
          const w = stock ? stock.width : 0.1;
          const maxLen = stock ? stock.length : 100;
          const p0 = drag.start, p1 = pt;
          let bx, by, bw, bh;
          if (axis === 'x') {
            bw = Math.min(maxLen, Math.max(0.2, Math.abs(p1[0] - p0[0])));
            bx = p1[0] >= p0[0] ? p0[0] : p0[0] - bw;
            by = (p0[1] + p1[1]) / 2 - w / 2;
            bh = w;
          } else {
            bh = Math.min(maxLen, Math.max(0.2, Math.abs(p1[1] - p0[1])));
            bx = (p0[0] + p1[0]) / 2 - w / 2;
            by = p1[1] >= p0[1] ? p0[1] : p0[1] - bh;
            bw = w;
          }
          preview.innerHTML = `<rect x="${bx}" y="${vb.flipY(by + bh)}" width="${bw}" height="${bh}" fill="rgba(28,105,212,0.35)" stroke="#1c69d4" stroke-width="0.04"/>`;
          return;
        }
        const x0 = Math.min(drag.start[0], pt[0]), x1 = Math.max(drag.start[0], pt[0]);
        const y0 = Math.min(drag.start[1], pt[1]), y1 = Math.max(drag.start[1], pt[1]);
        preview.innerHTML = drag.mode === 'opening'
          ? `<rect x="${x0}" y="${vb.flipY(y1)}" width="${Math.max(0.02, x1 - x0)}" height="${Math.max(0.02, y1 - y0)}" fill="rgba(239,68,68,0.25)" stroke="#dc2626" stroke-width="0.04"/>`
          : `<line x1="${drag.start[0]}" y1="${vb.flipY(drag.start[1])}" x2="${pt[0]}" y2="${vb.flipY(pt[1])}" stroke="#1c69d4" stroke-width="0.06"/>`;
      }
    });

    svg.addEventListener('pointerup', ev => {
      if (!drag) return;
      const preview = svg.querySelector('#dk-preview');
      const pt = toWorld(ev);
      const finished = drag;
      drag = null;
      if (preview) preview.innerHTML = '';
      if (finished.mode === 'move' || finished.mode === 'end' || finished.mode === 'opening-corner') {
        api.finishDrag();
      } else if (finished.mode === 'beam') {
        api.createBeam(finished.start, pt);
      } else if (finished.mode === 'girder') {
        api.createGirder(finished.start, pt);
      } else if (finished.mode === 'opening') {
        api.createOpening(finished.start, pt);
      } else if (finished.mode === 'area') {
        api.createArea(finished.start, pt);
      }
    });

    svg.addEventListener('pointercancel', () => {
      const preview = svg.querySelector('#dk-preview');
      drag = null;
      if (preview) preview.innerHTML = '';
    });
  }

  return { renderPlanBlock, bindSvgEvents, refreshScene, areaOfBeam };
})();
