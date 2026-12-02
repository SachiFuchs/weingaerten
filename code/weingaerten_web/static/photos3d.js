// /haus3d: Compact translucent 3D camera markers for geolocated house photos (manual vs. AI vs. active).
const Photos3d = (function () {
  const KINDS = ['photo_cam'];

  function roundedRectShape(THREE, w, h, r) {
    const s = new THREE.Shape();
    const hw = w / 2, hh = h / 2;
    s.moveTo(-hw + r, -hh);
    s.lineTo(hw - r, -hh);
    s.quadraticCurveTo(hw, -hh, hw, -hh + r);
    s.lineTo(hw, hh - r);
    s.quadraticCurveTo(hw, hh, hw - r, hh);
    s.lineTo(-hw + r, hh);
    s.quadraticCurveTo(-hw, hh, -hw, hh - r);
    s.lineTo(-hw, -hh + r);
    s.quadraticCurveTo(-hw, -hh, -hw + r, -hh);
    return s;
  }

  function build(THREE, parentGroup, pick, photos, activeId, visible) {
    if (!visible || !Array.isArray(photos) || !photos.length) return;
    const up = new THREE.Vector3(0, 1, 0);

    // Compact rounded camera silhouette (~8.4 x 5.6 x 3.2 cm)
    const bodyShape = roundedRectShape(THREE, 0.084, 0.056, 0.011);
    const bodyGeoTemplate = new THREE.ExtrudeGeometry(bodyShape, {
      depth: 0.026, bevelEnabled: true, bevelThickness: 0.004, bevelSize: 0.004, bevelSegments: 3
    });
    bodyGeoTemplate.center();

    photos.forEach(p => {
      const c = p && p.camera;
      if (!c || !Array.isArray(c.pos) || !Array.isArray(c.focus)) return;
      const pos = new THREE.Vector3(c.pos[0], c.pos[1], c.pos[2]);
      const foc = new THREE.Vector3(c.focus[0], c.focus[1], c.focus[2]);
      if (pos.distanceTo(foc) <= 1e-4) return;
      const isActive = !!(activeId && p.id === activeId);
      const color = isActive ? '#E53935' : (c.source === 'ai' ? '#D97706' : '#1C69D4');
      const accentColor = isActive ? '#FFCDD2' : (c.source === 'ai' ? '#FDE68A' : '#BFDBFE');
      const bodyOp = isActive ? 0.80 : 0.44;
      const accentOp = isActive ? 0.86 : 0.56;
      const uData = { kind: 'photo_cam', photo: p, color };

      const grp = new THREE.Group();
      grp.position.copy(pos);
      const m = new THREE.Matrix4().lookAt(pos, foc, up);
      grp.quaternion.setFromRotationMatrix(m);

      // Rounded translucent camera body
      const bodyMat = new THREE.MeshStandardMaterial({
        color, roughness: 0.35, metalness: 0.15, transparent: true, opacity: bodyOp, depthWrite: false
      });
      const body = new THREE.Mesh(bodyGeoTemplate.clone(), bodyMat);
      body.userData = uData;
      grp.add(body);
      pick.push(body);

      // Accent material for outer lens ring, shutter button, hotshoe & front dot
      const accMat = new THREE.MeshStandardMaterial({
        color: accentColor, roughness: 0.35, metalness: 0.2, transparent: true, opacity: accentOp, depthWrite: false
      });

      // Outer lens collar pointing along -Z (Three.js lookAt forward)
      const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.020, 0.021, 0.008, 18), accMat);
      ring.rotation.x = Math.PI / 2;
      ring.position.set(0, -0.002, -0.019);
      ring.userData = uData;
      grp.add(ring);
      pick.push(ring);

      // Inner lens barrel
      const barrelMat = new THREE.MeshStandardMaterial({
        color, roughness: 0.3, metalness: 0.25, transparent: true, opacity: Math.min(0.9, bodyOp + 0.12), depthWrite: false
      });
      const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.016, 0.014, 18), barrelMat);
      barrel.rotation.x = Math.PI / 2;
      barrel.position.set(0, -0.002, -0.026);
      barrel.userData = uData;
      grp.add(barrel);
      pick.push(barrel);

      // Dark translucent glass lens front
      const glassMat = new THREE.MeshStandardMaterial({
        color: '#1E293B', roughness: 0.1, metalness: 0.6, transparent: true, opacity: isActive ? 0.85 : 0.58, depthWrite: false
      });
      const glass = new THREE.Mesh(new THREE.CylinderGeometry(0.0115, 0.0115, 0.003, 16), glassMat);
      glass.rotation.x = Math.PI / 2;
      glass.position.set(0, -0.002, -0.0325);
      glass.userData = uData;
      grp.add(glass);

      // Top shutter button
      const shutter = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.0075, 0.007, 14), accMat);
      shutter.position.set(-0.023, 0.033, -0.002);
      shutter.userData = uData;
      grp.add(shutter);

      // Top flash / viewfinder block
      const flash = new THREE.Mesh(new THREE.BoxGeometry(0.020, 0.008, 0.013), accMat);
      flash.position.set(0.014, 0.033, 0.0);
      flash.userData = uData;
      grp.add(flash);

      // Small front indicator dot
      const dot = new THREE.Mesh(new THREE.SphereGeometry(0.0035, 10, 10), accMat);
      dot.position.set(-0.028, 0.011, -0.017);
      dot.userData = uData;
      grp.add(dot);

      // Compact, very subtle view-direction frustum + fine wireframe edges
      const coneGeo = new THREE.ConeGeometry(0.062, 0.15, 4, 1, true);
      const coneMat = new THREE.MeshBasicMaterial({
        color, transparent: true, opacity: isActive ? 0.14 : 0.05, side: THREE.DoubleSide, depthWrite: false
      });
      const cone = new THREE.Mesh(coneGeo, coneMat);
      cone.rotation.x = Math.PI / 2;
      cone.rotation.y = Math.PI / 4;
      cone.position.set(0, 0, -0.105);
      grp.add(cone);

      const edges = new THREE.LineSegments(
        new THREE.EdgesGeometry(coneGeo),
        new THREE.LineBasicMaterial({ color, transparent: true, opacity: isActive ? 0.55 : 0.22, depthWrite: false })
      );
      edges.rotation.copy(cone.rotation);
      edges.position.copy(cone.position);
      grp.add(edges);

      parentGroup.add(grp);
    });
    bodyGeoTemplate.dispose();
  }

  function tip(u) {
    const p = u.photo || {};
    const c = p.camera || {};
    const title = p.title || (p.file || '').split('/').pop() || p.id;
    const src = c.source === 'ai'
      ? ('Kamera: KI-Schätzung' + (c.confidence != null ? ' (' + Math.round(c.confidence * 100) + ' %)' : ''))
      : 'Kamera: Manuell';
    const lines = ['Foto: ' + title];
    if (p.taken_at) lines.push('Aufgenommen: ' + p.taken_at.replace('T', ' ').slice(0, 16));
    if (p.comment) lines.push(p.comment.length > 90 ? p.comment.slice(0, 90) + '…' : p.comment);
    lines.push(src);
    lines.push('Klick: Foto in Details anzeigen · Doppelklick: Perspektive');
    return [lines, u.color || '#1C69D4'];
  }

  return { KINDS, build, tip };
})();
