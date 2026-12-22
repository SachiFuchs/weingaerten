/* Geometry, snapping (0.35 m) and wall magnetism (0.30 m) helpers for /decken. */
const DeckenGeo = (() => {
  const EPS = 1e-6;
  const CONTACT_TOL = 0.002;
  const SNAP_SUPPORT = 0.35;
  const SNAP_AREA = 0.30;

  function rectFromPoly(poly) {
    if (!Array.isArray(poly) || poly.length < 3) return null;
    const xs = poly.map(p => +p[0]), ys = poly.map(p => +p[1]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    if (x1 - x0 <= EPS || y1 - y0 <= EPS) return null;
    return [x0, y0, x1 - x0, y1 - y0];
  }

  function polyFromRect(r) {
    const [x, y, w, h] = r;
    return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
  }

  function bboxOfPoly(poly) {
    const xs = poly.map(p => +p[0]), ys = poly.map(p => +p[1]);
    return { x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) };
  }

  function axisForOrientation(poly, orientation) {
    const bb = bboxOfPoly(poly);
    const w = bb.x1 - bb.x0, h = bb.y1 - bb.y0;
    const longAxis = w >= h ? 'x' : 'y';
    if (orientation === 'transverse') return longAxis === 'x' ? 'y' : 'x';
    return longAxis;
  }

  function beamEnds(rect, width) {
    const [x, y, w, h] = rect;
    const axis = width ? (Math.abs(h - width) <= Math.abs(w - width) ? 'x' : 'y') : (w >= h ? 'x' : 'y');
    if (axis === 'x') return { axis: 'x', ends: [[x, y + h / 2], [x + w, y + h / 2]], length: w };
    return { axis: 'y', ends: [[x + w / 2, y], [x + w / 2, y + h]], length: h };
  }

  function ptSegDist(px, py, a, b) {
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const l2 = dx * dx + dy * dy;
    if (l2 <= 1e-18) return { d: Math.hypot(px - a[0], py - a[1]), x: a[0], y: a[1] };
    const t = Math.max(0, Math.min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / l2));
    const cx = a[0] + t * dx, cy = a[1] + t * dy;
    return { d: Math.hypot(px - cx, py - cy), x: cx, y: cy };
  }

  function wallSegments(walls) {
    const segs = [];
    for (const w of walls || []) {
      const fp = w.footprint || [];
      for (let i = 0; i < fp.length; i++) {
        const a = fp[i], b = fp[(i + 1) % fp.length];
        segs.push({ wall: w, a: [+a[0], +a[1]], b: [+b[0], +b[1]] });
      }
    }
    return segs;
  }

  function edgeCovered(p0, p1, segs, tol = 0.001) {
    const horiz = Math.abs(p0[1] - p1[1]) < 0.0005;
    const vert = Math.abs(p0[0] - p1[0]) < 0.0005;
    if (!horiz && !vert) return false;
    const coord = horiz ? (p0[1] + p1[1]) / 2 : (p0[0] + p1[0]) / 2;
    const lo = horiz ? Math.min(p0[0], p1[0]) : Math.min(p0[1], p1[1]);
    const hi = horiz ? Math.max(p0[0], p1[0]) : Math.max(p0[1], p1[1]);
    const ivs = [];
    for (const s of segs) {
      if (horiz && Math.abs(s.a[1] - coord) <= tol && Math.abs(s.b[1] - coord) <= tol) {
        const s0 = Math.min(s.a[0], s.b[0]), s1 = Math.max(s.a[0], s.b[0]);
        if (s1 >= lo - tol && s0 <= hi + tol) ivs.push([Math.max(lo, s0), Math.min(hi, s1)]);
      } else if (vert && Math.abs(s.a[0] - coord) <= tol && Math.abs(s.b[0] - coord) <= tol) {
        const s0 = Math.min(s.a[1], s.b[1]), s1 = Math.max(s.a[1], s.b[1]);
        if (s1 >= lo - tol && s0 <= hi + tol) ivs.push([Math.max(lo, s0), Math.min(hi, s1)]);
      }
    }
    if (!ivs.length) return false;
    ivs.sort((u, v) => u[0] - v[0]);
    let [c0, c1] = ivs[0];
    if (c0 > lo + tol) return false;
    for (let i = 1; i < ivs.length; i++) {
      if (ivs[i][0] > c1 + tol) return false;
      c1 = Math.max(c1, ivs[i][1]);
    }
    return c1 >= hi - tol;
  }

  function pointInPoly(px, py, poly) {
    let inside = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const xi = poly[i][0], yi = poly[i][1], xj = poly[j][0], yj = poly[j][1];
      if (((yi > py) !== (yj > py)) && (px < ((xj - xi) * (py - yi)) / (yj - yi) + xi)) inside = !inside;
    }
    return inside;
  }

  function rectInsidePoly(rect, poly) {
    const [x, y, w, h] = rect;
    const pts = [[x + w * 0.5, y + h * 0.5], [x + 0.005, y + 0.005], [x + w - 0.005, y + 0.005],
                 [x + w - 0.005, y + h - 0.005], [x + 0.005, y + h - 0.005]];
    return pts.every(([px, py]) => pointInPoly(px, py, poly));
  }

  function rectOverlap(a, b) {
    const w = Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0]);
    const h = Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]);
    return w > 0 && h > 0 ? w * h : 0;
  }

  function snapEndpoint(px, py, beamAxis, zBeam, walls, girders, maxDist = SNAP_SUPPORT) {
    let best = null;
    for (const w of walls || []) {
      if (zBeam < w.z0 - CONTACT_TOL || zBeam > w.z1 + CONTACT_TOL) continue;
      const fp = w.footprint || [];
      for (let i = 0; i < fp.length; i++) {
        const res = ptSegDist(px, py, fp[i], fp[(i + 1) % fp.length]);
        if (res.d <= maxDist && (!best || res.d < best.d)) {
          best = { d: res.d, x: res.x, y: res.y, support: { kind: 'wall', id: w.id } };
        }
      }
    }
    for (const g of girders || []) {
      if (Math.abs(zBeam - g.z1) > CONTACT_TOL) continue;
      const gr = rectFromPoly(g.footprint || g.polygon);
      if (!gr) continue;
      const ge = beamEnds(gr, g.width);
      if (beamAxis && ge.axis === beamAxis) continue;
      const res = ptSegDist(px, py, ge.ends[0], ge.ends[1]);
      if (res.d <= maxDist && (!best || res.d < best.d)) {
        best = { d: res.d, x: res.x, y: res.y, support: { kind: 'girder', id: g.id } };
      }
    }
    return best;
  }

  function magneticArea(rawRect, ceilingPoly, existingAreas, walls) {
    const segs = wallSegments(walls);
    const [rx0, ry0, rw, rh] = rawRect;
    const rx1 = rx0 + rw, ry1 = ry0 + rh;
    const xs = new Set([rx0, rx1]), ys = new Set([ry0, ry1]);
    for (const s of segs) {
      if (Math.abs(s.a[0] - s.b[0]) < 0.001) {
        const cx = (s.a[0] + s.b[0]) / 2;
        if (Math.abs(cx - rx0) <= SNAP_AREA) xs.add(cx);
        if (Math.abs(cx - rx1) <= SNAP_AREA) xs.add(cx);
      }
      if (Math.abs(s.a[1] - s.b[1]) < 0.001) {
        const cy = (s.a[1] + s.b[1]) / 2;
        if (Math.abs(cy - ry0) <= SNAP_AREA) ys.add(cy);
        if (Math.abs(cy - ry1) <= SNAP_AREA) ys.add(cy);
      }
    }
    const cx0 = [...xs].filter(v => Math.abs(v - rx0) <= SNAP_AREA).sort((a, b) => Math.abs(a - rx0) - Math.abs(b - rx0)).slice(0, 5);
    const cx1 = [...xs].filter(v => Math.abs(v - rx1) <= SNAP_AREA).sort((a, b) => Math.abs(a - rx1) - Math.abs(b - rx1)).slice(0, 5);
    const cy0 = [...ys].filter(v => Math.abs(v - ry0) <= SNAP_AREA).sort((a, b) => Math.abs(a - ry0) - Math.abs(b - ry0)).slice(0, 5);
    const cy1 = [...ys].filter(v => Math.abs(v - ry1) <= SNAP_AREA).sort((a, b) => Math.abs(a - ry1) - Math.abs(b - ry1)).slice(0, 5);

    const evalCandidate = (x0, y0, x1, y1) => {
      if (x1 - x0 <= 0.05 || y1 - y0 <= 0.05) return null;
      const rect = [x0, y0, x1 - x0, y1 - y0];
      const edges = [
        edgeCovered([x0, y0], [x1, y0], segs),
        edgeCovered([x1, y0], [x1, y1], segs),
        edgeCovered([x1, y1], [x0, y1], segs),
        edgeCovered([x0, y1], [x0, y0], segs),
      ];
      const inside = rectInsidePoly(rect, ceilingPoly);
      const overlaps = (existingAreas || []).some(a => {
        const ar = rectFromPoly(a.polygon);
        return ar && rectOverlap(rect, ar) > 1e-6;
      });
      const dev = Math.abs(x0 - rx0) + Math.abs(x1 - rx1) + Math.abs(y0 - ry0) + Math.abs(y1 - ry1);
      const valid = edges.every(Boolean) && inside && !overlaps;
      let reason = '';
      if (!inside) reason = 'Bereich liegt außerhalb des Deckenumrisses.';
      else if (overlaps) reason = 'Bereich überlappt einen bestehenden Bereich.';
      else if (!edges.every(Boolean)) reason = 'Nicht alle vier Kanten liegen lückenlos auf Wandflächen.';
      return { rect, edges, valid, dev, reason };
    };

    let bestValid = null, bestAny = null;
    for (const x0 of cx0) for (const x1 of cx1) for (const y0 of cy0) for (const y1 of cy1) {
      const c = evalCandidate(x0, y0, x1, y1);
      if (!c) continue;
      if (c.valid && (!bestValid || c.dev < bestValid.dev)) bestValid = c;
      if (!bestAny || (c.edges.filter(Boolean).length > bestAny.edges.filter(Boolean).length)
          || (c.edges.filter(Boolean).length === bestAny.edges.filter(Boolean).length && c.dev < bestAny.dev)) {
        bestAny = c;
      }
    }
    return bestValid || bestAny || evalCandidate(rx0, ry0, rx1, ry1);
  }

  function resizeRectCorner(rect, cornerIdx, targetPt, minSize = 0.05) {
    const [x0, y0, w, h] = rect;
    const x1 = x0 + w, y1 = y0 + h;
    if (cornerIdx === 0) {
      const nx = Math.min(targetPt[0], x1 - minSize), ny = Math.min(targetPt[1], y1 - minSize);
      return [nx, ny, x1 - nx, y1 - ny];
    }
    if (cornerIdx === 1) {
      const nx = Math.max(targetPt[0], x0 + minSize), ny = Math.min(targetPt[1], y1 - minSize);
      return [x0, ny, nx - x0, y1 - ny];
    }
    if (cornerIdx === 2) {
      const nx = Math.max(targetPt[0], x0 + minSize), ny = Math.max(targetPt[1], y0 + minSize);
      return [x0, y0, nx - x0, ny - y0];
    }
    if (cornerIdx === 3) {
      const nx = Math.min(targetPt[0], x1 - minSize), ny = Math.max(targetPt[1], y0 + minSize);
      return [nx, y0, x1 - nx, ny - y0];
    }
    return [x0, y0, w, h];
  }

  return {
    CONTACT_TOL, SNAP_SUPPORT, SNAP_AREA,
    rectFromPoly, polyFromRect, bboxOfPoly, axisForOrientation, beamEnds, resizeRectCorner,
    wallSegments, edgeCovered, rectInsidePoly, rectOverlap, snapEndpoint, magneticArea,
  };
})();
